"""The window, first with an invented engine, then with the real engine and the simulated NAS, used with real mouse clicks."""
import os,sys,tempfile,time,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'app'),str(Path(__file__).resolve().parents[1]/'app/nas')]
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gui
answers=[]
class Engine:
    find_nas=staticmethod(lambda folder:'192.168.1.50');has_backup=staticmethod(lambda folder:False);last_copy=staticmethod(lambda folder:None)
    @staticmethod
    def run(task,folder,address,password,ui):
        if task=='backup':raise RuntimeError('No NAS')
        ui.plan(['Reading LincOS','Starting LincOS']);ui.step(1,2,'Reading LincOS','Note');ui.progress(.5,'Half');ui.measure('Copying',1,2);answers.append((address,password,ui.ask('erase','Replace?','Text')))
        ui.step(2,2,'Starting LincOS','');return dict(text='Ready.\n\nHealth of your disks:\nDisk /dev/sda (serial A): WARNING, 1\n\nBye.',copy={'User':'admin'},open=('Open','http://x/'))
class Window(unittest.TestCase):
    def test_tasks(self):
        gui.keep_awake=lambda on:None;qt,app,qml,problems=gui.create(Engine,'test',Path('somewhere'))
        def until(check):
            end=time.time()+20
            while not check():self.assertLess(time.time(),end);qt.processEvents();time.sleep(.005)
        app.choose('install');app.connectPage();until(lambda:app.search=='found');app.start(' 192.168.1.50 ','secret');until(lambda:app.question=='erase')
        self.assertEqual((app.page,app.running,app.stepCount,app.detail,app.fraction),('working',True,2,'Half',.5));app.go('home');self.assertEqual(app.page,'working')
        # Trying to close, then keeping the work, must bring the first question back.
        window=qml.rootObjects()[0];self.assertFalse(window.close());self.assertTrue(window.isVisible());self.assertEqual(app.question,'leave');app.answer(False);self.assertEqual((app.question,answers),('erase',[]))
        app.answer(True);until(lambda:app.page=='result');self.assertEqual(answers,[('192.168.1.50','secret',True)])
        self.assertEqual((app.ok,app.running,app.message,app.link,app.values,len(app.disks)),(True,False,'Ready.\n\nBye.','Open',[dict(name='User',value='admin')],1));self.assertTrue(app.disks[0]['bad'])
        app.go('home');app.choose('backup');app.start('x','');until(lambda:app.page=='result');self.assertFalse(app.ok);self.assertTrue(app.message.startswith('No NAS'));self.assertEqual(problems,[])
@unittest.skipIf(os.name!='posix','The simulated NAS needs Linux or macOS')
class RealEngine(unittest.TestCase):
    def test_everything_by_mouse(self):
        from PySide6.QtCore import QPoint,Qt
        from PySide6.QtQuick import QQuickItem,QQuickWindow
        from PySide6.QtTest import QTest
        import engine
        from fake_nas import world
        from unittest.mock import patch
        sys.path.insert(0,str(Path(__file__).resolve().parent));gui.keep_awake=lambda on:None;pictures=os.environ.get('E1_PICTURES')
        with tempfile.TemporaryDirectory() as t,world(Path(t)) as (nas,_,folder),patch.object(engine,'find_nas',lambda f:'192.0.2.1'):
            qt,app,qml,problems=gui.create(engine,'test',folder,still=True);window=qml.rootObjects()[0];number=0
            def pause(seconds=.05):
                end=time.time()+seconds
                while time.time()<end:qt.processEvents();time.sleep(.002)
            def until(check,what):
                end=time.time()+30
                while not check():self.assertLess(time.time(),end,what);pause(.01)
                pause()
            def items(item):
                for child in item.childItems():
                    if child.isVisible() and child.isEnabled():yield child;yield from items(child)
            def named(name):return [i for i in items(window.contentItem()) if i.metaObject().className().startswith(('Btn','Card','Field')) and name in (i.property('text'),(i.property('modelData') or {}).get('title') if isinstance(i.property('modelData'),dict) else None)]
            def click(name):
                until(lambda:named(name),'no '+name);i=named(name)[0];c=i.mapToScene(i.boundingRect().center()).toPoint();self.assertTrue(window.contentItem().boundingRect().contains(c),name+' is outside the window');QTest.mouseClick(window,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,c);pause()
            def picture(name):
                nonlocal number
                if pictures:number+=1;window.grabWindow().save(f'{pictures}/{number:02}-{name}.png')
            def keys(text):
                for c in text:QTest.keyClick(window,Qt.Key(ord(c.upper())))
            def password():
                # The second field of the page.
                f=[i for i in items(window.contentItem()) if i.metaObject().className().startswith('Field')][1];QTest.mouseClick(window,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,f.mapToScene(f.boundingRect().center()).toPoint());keys('secret');pause()
            def task(card,erase):
                click('Home') if app.page=='result' else None;picture('home');click(card);click('Everything is ready');until(lambda:app.search=='found','NAS not found');password();picture('connect');click('Start')
                if erase:
                    until(lambda:app.question=='erase','no question');click('Erase and continue') if named('Erase and continue') else None;self.assertEqual(app.question,'erase','the button works without ERASE')
                    window.requestActivate();keys('erase');pause();picture('question');click('Erase and continue')
                until(lambda:app.page=='result',card+' did not end');picture('result');self.assertTrue(app.ok,app.message)
            task('Back up LincOS',False);self.assertEqual(nas.mode,'stock')
            # The second task asks whether the first backup may be used.
            click('Home');click('Install OpenMediaVault');click('Everything is ready');until(lambda:app.search=='found','NAS not found');password();click('Start');until(lambda:app.question=='yesno','no question about the backup');picture('question');click('Yes')
            until(lambda:app.question=='erase','no question');keys('ERASE');pause();click('Erase and continue');until(lambda:app.page=='result','no end');picture('result')
            self.assertTrue(app.ok,app.message);self.assertEqual(nas.mode,'installed');self.assertEqual(app.values[0]['value'],'admin')
            task('Go back to LincOS',True);self.assertEqual(nas.mode,'stock');self.assertEqual({k for k,v in nas.state().items() if v!=nas.stock[k]},set());self.assertEqual(problems,[])
if __name__=='__main__':unittest.main()

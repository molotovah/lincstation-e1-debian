"""The window, first with an invented engine, then with the real engine and the simulated NAS, used with real mouse clicks."""
import os,sys,tempfile,threading,time,unittest,unittest.mock
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'app'),str(Path(__file__).resolve().parents[1]/'app/nas')]
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gui
answers=[]
class Engine:
    find_nas=staticmethod(lambda folder,tell:(tell(dict(net='192.168.1',done=180,total=254)),tell(dict(system='stock')),'192.168.1.50')[2]);has_backup=staticmethod(lambda folder:False);last_copy=staticmethod(lambda folder:None)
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
        app.go('credits');app.go('credits');self.assertEqual((app.page,app.running),('credits',True));app.closeCredits();self.assertEqual(app.page,'working')
        # Trying to close, then keeping the work, must bring the first question back.
        window=qml.rootObjects()[0];self.assertFalse(window.close());self.assertTrue(window.isVisible());self.assertEqual(app.question,'leave');app.answer(False);self.assertEqual((app.question,answers),('erase',[]))
        app.answer(True);until(lambda:app.page=='result');self.assertEqual(answers,[('192.168.1.50','secret',True)])
        self.assertEqual((app.ok,app.running,app.message,app.notes,app.link,app.values,len(app.disks)),(True,False,'Ready.',[dict(text='Bye.',bad=False)],'Open',[dict(name='User',value='admin')],1));self.assertTrue(app.disks[0]['bad'])
        app.go('home');app.choose('backup');app.start('x','');until(lambda:app.page=='result');self.assertFalse(app.ok);self.assertTrue(app.message.startswith('No NAS'));opened=[];app.open=opened.append;app.report();self.assertIn('/issues/new?title=Stopped%3A+No+NAS',opened[0]);self.assertEqual(problems,[])
def visible(item):
    for child in item.childItems():
        if child.isVisible() and child.width()>0 and child.height()>0:yield child;yield from visible(child)
def level(item):
    """The height at which the eye sees a part: the middle of the capitals for one line of text, the middle of the box for the rest."""
    top=item.mapToScene(item.boundingRect().topLeft()).y();lines=item.property('lineCount')
    if lines is None or item.property('font') is None:return top+item.height()/2 if item.metaObject().className().startswith(('Icon','QQuickRectangle','Btn')) else None
    return top+item.property('baselineOffset')-.3636*item.property('font').pixelSize() if lines==1 and item.property('text') else None
class Alignment(unittest.TestCase):
    def test_rows_are_level(self):
        import queue
        from PySide6.QtQuick import QQuickWindow # Gives the window its contentItem function.
        gui.keep_awake=lambda on:None;qt,app,qml,problems=gui.create(Engine,'v1.0',Path('somewhere'),still=True);window=qml.rootObjects()[0];wrong=[];checked=0
        def check(page):
            nonlocal checked
            end=time.time()+.3
            while time.time()<end:qt.processEvents();time.sleep(.005)
            for row in visible(window.contentItem()):
                if row.metaObject().className().startswith('QQuickRow'):
                    seen=[(level(i),str(i.property('text') or i.metaObject().className())) for i in row.childItems() if i.isVisible() and i.width()>0 and i.height()>0];seen=[s for s in seen if s[0] is not None]
                    if len(seen)>1:
                        checked+=1
                        if max(seen)[0]-min(seen)[0]>1:wrong.append((page,seen))
        check('home');app.choose('install');check('before');app.connectPage();check('connect');app.start('x','');app.on_plan(['One','Two']);app.on_step(1,2,'One','Note');check('working')
        app.on_ask('erase','Title','Text',queue.Queue());check('question');app.answer(False);app.on_done(dict(text='Ready.\nDisk /dev/sda: good',copy={'User':'admin'},open=('Open','http://x/')));check('result');app.go('credits');check('credits')
        self.assertGreater(checked,12);self.assertEqual(wrong,[]);self.assertEqual(problems,[])
class NothingCut(unittest.TestCase):
    maxDiff=None
    """The simulation (--demo) at high speed: on every page, in both sizes, each text is complete and inside the window."""
    def test_pages(self):
        import demo
        from PySide6.QtQuick import QQuickWindow
        gui.keep_awake=lambda on:None;wrong=set();pages=set();seen=threading.Semaphore(0)
        class Waiting(demo.Demo):
            def steps(self,ui,items):super().steps(ui,[(title,note,lambda act=act:(seen.acquire(),act())) for title,note,act in items]) # each step waits until it was looked at
        with unittest.mock.patch.object(demo,'FAST',1500),tempfile.TemporaryDirectory() as t:
            qt,app,qml,problems=gui.create(Waiting('lost'),'Simulation, no NAS is used',Path(t),still=True);window=qml.rootObjects()[0]
            def pause(seconds):
                end=time.time()+seconds
                while time.time()<end:qt.processEvents();time.sleep(.002)
            def check(name):
                for size in ((1040,720),(940,660)):
                    window.resize(*size);pause(.06);pages.add(name);area=window.contentItem().mapRectToScene(window.contentItem().boundingRect())
                    for i in visible(window.contentItem()):
                        if not i.property('text') or i.property('lineCount') is None or i.metaObject().className().startswith('Field'):continue
                        box=i.mapRectToScene(i.boundingRect());place=i;scrolls=False
                        if i.property('truncated') and not (os.sep in i.property('text')):wrong.add((name,size,'shortened',i.property('text')[:60]))
                        while place:
                            if 'Flickable' in place.metaObject().className():scrolls=True
                            elif place.property('clip') and not scrolls and not place.mapRectToScene(place.boundingRect()).adjusted(-1,-3,1,3).contains(box):wrong.add((name,size,'cut',i.property('text')[:60]))
                            place=place.parentItem()
                        if not scrolls and not area.contains(box):wrong.add((name,size,'outside',i.property('text')[:60]))
                        if i.property('contentWidth')>i.width()+1.5:wrong.add((name,size,'too wide',i.property('text')[:60]))
                    if name.startswith('end') and size[0]==1040:
                        for i in visible(window.contentItem()):
                            if 'ScrollView' in i.metaObject().className() and i.property('contentHeight')>i.height()+1:wrong.add((name,size,'needs scrolling',''))
            def until(test,name=''):
                end=time.time()+40;last=None
                while not test():
                    self.assertLess(time.time(),end,name+' '+app.page+' '+app.heading);pause(.02)
                    if name and (app.heading,bool(app.chart),app.nasMap.get('power'))!=last:
                        new=last is None or last[0]!=app.heading;last=(app.heading,bool(app.chart),app.nasMap.get('power'));check(name+': '+app.heading)
                        if new and app.count:seen.release()
            check('home');app.go('credits');check('credits');app.closeCredits()
            app.choose('backup');check('checklist');app.connectPage();until(lambda:app.search=='none');check('not found');app.searchAgain();until(lambda:app.search=='found');check('found')
            for task,questions in (('backup',''),('install','ye'),('restore','e'),('install','yey')):
                app.choose(task);app.start('192.168.1.50','')
                for kind in questions:until(lambda:app.question,task);self.assertEqual(app.question[0],kind);check(task+' question');app.answer(True)
                until(lambda:app.page=='result',task);self.assertTrue(app.ok,app.message);check('end of '+task);app.go('home')
            app.on_failed('The NAS does not answer at 192.168.1.50. Check that it is switched on, and check the address.');check('end, stopped')
            self.assertEqual(problems,[]);self.assertGreater(len(pages),30);self.assertEqual(sorted(wrong),[])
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
        with tempfile.TemporaryDirectory() as t,world(Path(t)) as (nas,_,folder),patch.object(engine,'find_nas',lambda f,tell:'192.0.2.1'),patch.object(engine,'LOCK',0):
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

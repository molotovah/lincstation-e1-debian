"""The window with an invented engine: messages from the working thread, questions, results."""
import os,sys,time,unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'app'),str(Path(__file__).resolve().parents[1]/'app/nas')]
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
if __name__=='__main__':unittest.main()

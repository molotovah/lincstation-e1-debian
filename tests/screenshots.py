"""Make the pictures of the guide, with invented data: python tests/screenshots.py OUTPUT_FOLDER [dark]"""
import math,os,queue,sys,time
from pathlib import Path
os.environ.setdefault('PYTHONDONTWRITEBYTECODE','1')
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'app'),str(Path(__file__).resolve().parents[1]/'app/nas')]
import gui
from PySide6.QtQuick import QQuickWindow # Gives the window its grabWindow function.
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True);backup=False
class Engine:
    find_nas=staticmethod(lambda folder,tell:(tell(dict(net='192.168.1',done=180,total=254)),tell(dict(system='stock')),'192.168.1.50')[2]);has_backup=staticmethod(lambda folder:backup);last_copy=staticmethod(lambda folder:None);run=staticmethod(lambda *a:time.sleep(3600))
qt,app,qml,problems=gui.create(Engine,'v1.0',r'C:\Users\Marie\LincStation-E1',still=True,dark=len(sys.argv)>2);w=qml.rootObjects()[0]
def shot(name):
    end=time.time()+.9
    while time.time()<end:qt.processEvents();time.sleep(.01)
    image=w.grabWindow();assert not image.isNull();image.save(str(out/(name+'.png')))
shot('app-1-home');app.choose('install');shot('app-2-checklist');app.connectPage();shot('app-3-connect');app.search='looking';app.searchShare=.42;app.searchNote='Network 192.168.1.x, 107 of 254 addresses';shot('app-3-looking');app.on_found(app.searches,'');shot('app-3-none')
# An invented task, 11 minutes old: the clock of the tracker is moved by hand.
gui.keep_awake=lambda on:None;app.start('192.168.1.50','x');now=[0.0];app.track=gui.Tracker(lambda:now[0]);names=['Reading LincOS','Preparing Linux','Starting the recovery system','Copying LincOS to this PC','Preparing the safety net','Writing Linux to the NAS','Installing OpenMediaVault'];app.on_plan(names)
for number,seconds in enumerate((88,62,99),1):app.on_step(number,7,names[number-1],'');now[0]+=seconds
app.on_step(4,7,names[3],'This is the longest part. You can leave the PC, but do not switch it off.');done=0;total=62537072640
for second in range(390):
    now[0]+=1;done+=int(68e6+14e6*math.sin(second/50)+5e6*math.sin(second/9)+(34e6 if 230<second<300 else 0));app.on_measure('Copying',done,total)
app.on_progress(done/total,f'Copying: {done*100//total}%  ({done/1e9:.1f} GB of 62.5 GB)');app.refresh();shot('app-4-working')
slot=lambda holds,used=0,**k:dict(dict(holds=holds,running=False,next=False,busy=False,used=used,size=157286400),**k)
def nas(a,b,**k):app.on_nas(dict(dict(a=a,b=b,main='stock',mainBusy=False,size=50600000000,power='on'),**k))
nas(slot('recovery',61e6,running=True),slot('stock'));shot('app-4-working')
chart=app.chart;app.chart=[];app.timer.stop();app.on_step(5,7,names[4],'The recovery system stays on the NAS, in case Linux does not start.');app.on_progress(None,'Restarting the NAS');nas(slot('recovery',61e6),slot('recovery',61e6,next=True),power='restarting');shot('app-4-restart')
nas(slot('recovery',61e6),slot('recovery',61e6,running=True),main='installed',mainBusy=True);shot('app-4-writing')
app.on_ask('erase','Replace LincOS?',"The assistant replaces LincOS with OpenMediaVault.\n\nThis erases LincOS, its settings, its apps, and files kept in the internal memory of the NAS. The assistant does not write to your hard disks, but OpenMediaVault may not be able to read them. Copy important files elsewhere first.\n\nA checked copy of LincOS on this PC lets you go back. Restoring worked on the test NAS, but it is not rehearsed on yours.",queue.Queue());shot('app-5-erase');app.answer(False)
backup=True
app.on_done(dict(text='OpenMediaVault is ready. Log in with the user and password below. They are also in LOGIN.txt, in your backup folder.\n\nHealth of your disks:\nDisk /dev/sda (serial EXAMPLE1), 2.1 years of use: no bad sectors reported\nDisk /dev/sdb (serial EXAMPLE2), 6.3 years of use: WARNING, 355 reallocated sectors. Copy your files elsewhere and plan to replace it.\n\nEasy address: http://lincstation.local/\n\nYour OpenMediaVault settings are back.\n\nWe advise a second copy of the backup, on a USB disk, a network share or in the cloud.\n\nOpenMediaVault now watches the health of your disks and installs security updates by itself.',copy={'User':'admin','Password':'example-only'},open=('Open OpenMediaVault','http://192.168.1.50/')));shot('app-6-finished')
app.go('home');shot('app-7-copy');app.go('credits');shot('app-8-credits');import PySide6.QtQuick;from PySide6.QtCore import QMetaObject;QMetaObject.invokeMethod(w,'showSupport');shot('app-10-support');app.on_failed('The NAS does not answer at 192.168.1.50. Check that it is switched on, and check the address.');shot('app-9-stopped')
if problems:raise SystemExit('\n'.join(problems))
os._exit(0)

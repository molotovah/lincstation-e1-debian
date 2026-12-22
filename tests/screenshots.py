"""Make the pictures of the guide on Windows, with invented data: python tests/screenshots.py OUTPUT_FOLDER"""
import sys,time
from pathlib import Path
from PIL import ImageGrab
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'app'),str(Path(__file__).resolve().parents[1]/'app/nas')]
import gui
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
class Engine:
    find_nas=staticmethod(lambda folder:'192.168.1.50')
    run=staticmethod(lambda *a:time.sleep(3600));has_backup=staticmethod(lambda folder:shown);last_copy=staticmethod(lambda folder:None)
shown=False
w=gui.Window(Engine,'v1.0',r'C:\Users\Marie\LincStation-E1');w.geometry('+60+40');w.attributes('-topmost',True)
def shot(name,target=None):
    end=time.time()+.8
    while time.time()<end:w.update();time.sleep(.02)
    t=target or w;x,y=t.winfo_rootx(),t.winfo_rooty();ImageGrab.grab((x,y,x+t.winfo_width(),y+t.winfo_height())).save(out/(name+'.png'))
    for child in w.body.winfo_children():
        if child.winfo_y()+child.winfo_height()>w.body.winfo_height():raise SystemExit(name+': the page does not fit in the window')
shot('app-1-home');w.before('install');shot('app-2-checklist');w.connect('install');w.password.insert(0,'xxxxxxxxxxxx');shot('app-3-connect');w.start('install')
# An invented task, 21 minutes old: the clock of the tracker is moved by hand.
import math
now=[0.0];w.track=t=gui.Tracker(lambda:now[0])
w.on_plan(['Reading LincOS','Preparing Linux','Starting the recovery system','Copying LincOS to this PC','Preparing the safety net','Writing Linux to the NAS','Installing OpenMediaVault'])
for number,(title,seconds) in enumerate((('Reading LincOS',41),('Preparing Linux',95),('Starting the recovery system',148)),1):w.on_step(number,7,title,'');now[0]+=seconds
w.on_step(4,7,'Copying LincOS to this PC','This is the longest part: about 30 minutes. You can leave the PC, but do not switch it off.');done=0
for second in range(960):
    now[0]+=1;done+=int(27e6+9e6*math.sin(second/70)+3e6*math.sin(second/9)+(26e6 if 300<second<420 else 0));w.on_measure('Copying',done,62537072640)
w.on_progress(done/62537072640,f'Copying: {done*100//62537072640}%  ({done/1e9:.1f} GB of 62.5 GB)');shot('app-4-working')
import queue
w.on_ask('erase','Replace LincOS?',"The assistant replaces LincOS with OpenMediaVault.\n\nThis erases LincOS, its settings, its apps, and files kept in the internal memory of the NAS. The assistant does not write to your hard disks, but OpenMediaVault may not be able to read them. Copy important files elsewhere first.\n\nA checked copy of LincOS on this PC lets you go back. Restoring worked on the test NAS, but it is not rehearsed on yours.",queue.Queue())
top=[c for c in w.winfo_children() if c.winfo_class()=='Toplevel'][0];top.geometry('+100+80');top.attributes('-topmost',True);shot('app-5-erase',top);top.destroy()
shown=True
w.on_done(dict(text='OpenMediaVault is ready. Log in with the user and password below. They are also in LOGIN.txt, in your backup folder.\n\nHealth of your disks:\nDisk /dev/sda (serial EXAMPLE1), 2.1 years of use: no bad sectors reported\nDisk /dev/sdb (serial EXAMPLE2), 6.3 years of use: WARNING, 355 reallocated sectors. Copy your files elsewhere and plan to replace it.\n\nKeep a second copy of the backup folder on a USB disk.',copy={'User':'admin','Password':'example-only'},open=('Open OpenMediaVault','http://192.168.1.50/')));shot('app-6-finished')
w.home();shot('app-7-copy');w.destroy()

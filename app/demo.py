"""A simulation of the three tasks, to see every page of the window: LincStation-E1-Assistant --demo [stop|lost]

It takes the place of engine.py. It never opens a connection and writes only to a new temporary folder.
The steps last as long as on a real NAS (measured on 2026-12-23), but the clock runs 30 times faster."""
import math,time
FAST=30
GB=62537072640
SLOT=157286400
TITLES=['Reading LincOS','Preparing Linux','Starting the recovery system','Copying LincOS to this PC','Preparing the safety net','Writing Linux to the NAS','Installing OpenMediaVault','Putting your settings back']
def clock():return time.monotonic()*FAST
def wait(seconds):time.sleep(seconds/FAST)
class Demo:
    """story 'stop': the first task stops halfway, the next one goes on. 'lost': the first search finds nothing."""
    clock=staticmethod(clock)
    def __init__(self,story=''):self.story=story;self.mode='stock';self.saved=False;self.settings=False;self.copied=None;self.map={}
    # ---- what the window asks
    def has_backup(self,folder):return self.saved
    def last_copy(self,folder):return self.copied
    def find_nas(self,folder,tell):
        for n in range(1,255):
            tell(dict(net='192.168.1',done=n,total=254));time.sleep(.016)
            if n==180 and self.story!='lost':break
        if self.story=='lost':self.story='';return ''
        tell(dict(system=self.mode));return '192.168.1.50'
    def copy_backup(self,folder,destination,ui):
        ui.plan(['Copying the backup']);ui.step(1,1,'Copying the backup','Every file is read again and compared.')
        self.move(ui,'Copying the backup',21e9,130);self.move(ui,'Checking the copy',21e9,60);self.copied=time.strftime('%Y-%m-%d');return dict(text='The second copy is ready. Every file was compared.')
    def run(self,task,folder,address,password,ui):
        ui.plan(['Connecting to the NAS']);ui.step(1,1,'Connecting to the NAS','');wait(60)
        return getattr(self,task)(ui)
    # ---- parts of a task
    def move(self,ui,label,total,seconds):
        begin=clock();done=0
        while done<total:
            time.sleep(.1);t=min((clock()-begin)/seconds,1);done=int(total*min(1,max(0,t+.035*math.sin(t*23)*(1-t)))) if t<1 else int(total)
            ui.measure(label,done,int(total));ui.progress(done/total,f'{label}: {done*100//int(total)}%  ({done/1e9:.1f} GB of {total/1e9:.1f} GB)')
    def draw(self,ui,**change):
        self.map.update(change);m=self.map;slot=lambda s:dict(holds=m[s],running=m['on']==s and m['power']=='on',next=m['next']==s,busy=m['busy']==s,used=0 if m[s] in ('stock','unknown') else 151e6,size=SLOT)
        ui.nas(dict(a=slot('a'),b=slot('b'),main=m['main'],mainBusy=m['busy']=='main',size=GB,power=m['power']))
    def restart(self,ui,slot,seconds=65):
        ui.progress(None,'Restarting the NAS');self.draw(ui,power='restarting',next=slot)
        for s in range(0,seconds,5):wait(5);ui.progress(None,f'Waiting for the NAS ({s} s). This usually takes 1 to 3 minutes.')
        self.draw(ui,power='on',on=slot,next=None)
    def put(self,ui,slot,what,seconds=15):self.draw(ui,busy=slot,**{slot:'unknown'});ui.progress(None,'Writing the start-up slot '+slot.upper());wait(seconds);self.draw(ui,busy='',**{slot:what})
    def steps(self,ui,items):
        ui.plan([i[0] for i in items])
        for n,(title,note,act) in enumerate(items,1):ui.step(n,len(items),title,note);act()
    def start(self,ui):
        if not self.map:self.map=dict(a='stock',b='stock',main='stock',on='b',next=None,busy='',power='on')
        self.draw(ui)
    def copy(self,ui):
        self.move(ui,'Copying',GB,750);self.move(ui,'Checking the copy',GB,82)
        if self.story=='stop':self.story='';raise RuntimeError('The connection to the NAS was lost.')
        self.saved=True
    def first(self,ui):
        return [(TITLES[0],'Copying the start-up parts of the NAS.',lambda:wait(88)),(TITLES[1],'Downloading and adapting Linux for your NAS.',lambda:(self.move(ui,'Downloading Linux',620e6,40),wait(20))),
            (TITLES[2],'The NAS restarts. LincOS stays in place.',lambda:(self.put(ui,'a','recovery',30),self.restart(ui,'a')))]
    # ---- the tasks
    def backup(self,ui):
        self.start(ui);self.steps(ui,self.first(ui)+[(TITLES[3],'This is the longest part. You can leave the PC, but do not switch it off.',lambda:self.copy(ui)),('Starting LincOS again','The NAS restarts and gets its original settings back.',lambda:(self.restart(ui,'b',120),self.put(ui,'a','stock',30)))])
        return dict(text='LincOS is saved on this PC and runs on your NAS as before.\n\nWe advise a second copy of the backup, on a USB disk, a network share or in the cloud.')
    def install(self,ui):
        self.start(ui);old=self.saved and ui.ask('yesno','A backup already exists','Use the backup you already have?\n\nChoose No if you changed LincOS settings since then: the assistant makes a new one and keeps the old one.')
        if not ui.ask('erase','Replace LincOS?','The assistant replaces LincOS with OpenMediaVault.\n\nThis erases LincOS, its settings, its apps, and files kept in the internal memory of the NAS. The assistant does not write to your hard disks, but OpenMediaVault may not be able to read them. Copy important files elsewhere first.\n\nA checked copy of LincOS on this PC lets you go back. Restoring worked on the test NAS, but it is not rehearsed on yours.'):raise RuntimeError('Nothing was erased. You cancelled the installation.')
        back=self.settings and ui.ask('yesno','Put your settings back?','This PC has the OpenMediaVault settings that were saved before you went back to LincOS: shared folders, users and network.')
        def write():self.draw(ui,busy='main',a='unknown',main='unknown');self.move(ui,'Sending Linux to the NAS',620e6,30);wait(10);self.put(ui,'a','installed',10);self.draw(ui,main='installed');self.restart(ui,'a')
        def setup():
            for n in range(240):wait(2);ui.progress(n/300,f'Installing package {n} of 300')
            ui.progress(None,'Configuring OpenMediaVault. This takes about 5 minutes.');wait(300)
        self.steps(ui,self.first(ui)+([] if old else [(TITLES[3],'This is the longest part. You can leave the PC, but do not switch it off.',lambda:self.copy(ui))])+[(TITLES[4],'The recovery system stays on the NAS, in case Linux does not start.',lambda:(self.put(ui,'b','recovery'),self.restart(ui,'b'))),
            (TITLES[5],'LincOS is erased now. The backup stays on this PC.',write),(TITLES[6],'Downloading and setting up the NAS software.',setup)]+([(TITLES[7],'Shared folders, users and network.',lambda:(ui.progress(None,'OpenMediaVault applies your settings'),wait(165)))] if back else []))
        self.mode='installed'
        return dict(text='OpenMediaVault is ready. Log in with the user and password below. They are also in LOGIN.txt, in your backup folder.\n\nEasy address: http://lincstation.local/'+('\n\nYour OpenMediaVault settings are back.' if back else '')+'\n\nHealth of your disks:\nDisk /dev/sda (serial EXAMPLE1), 2.1 years of use: no bad sectors reported\nDisk /dev/sdb (serial EXAMPLE2), 6.3 years of use: WARNING, 355 reallocated sectors. Copy your files elsewhere and plan to replace it.\n\nWe advise a second copy of the backup, on a USB disk, a network share or in the cloud.\n\nOpenMediaVault now watches the health of your disks and installs security updates by itself.',
            copy={'User':'admin','Password':'example-only'},open=('Open OpenMediaVault','https://www.openmediavault.org'))
    def restore(self,ui):
        if self.mode!='installed':self.mode='installed';self.map=dict(a='installed',b='recovery',main='installed',on='a',next=None,busy='',power='on')
        self.start(ui)
        if not ui.ask('erase','Go back to LincOS?','The assistant puts LincOS back as it was on the day of the backup.\n\nThis erases OpenMediaVault and files kept in the internal memory of the NAS. A copy of the OpenMediaVault settings is saved on this PC first. The assistant does not write to your hard disks.'):raise RuntimeError('Nothing was erased. You cancelled.')
        def write():self.draw(ui,busy='main',main='unknown');self.move(ui,'Writing LincOS',GB,560);self.move(ui,'Checking the memory of the NAS',GB,700);self.draw(ui,main='stock');self.put(ui,'b','stock')
        self.steps(ui,[('Saving your settings','Copying the OpenMediaVault settings to this PC.',lambda:wait(6)),(TITLES[2],'The NAS restarts.',lambda:self.restart(ui,'b')),(TITLES[4],'The NAS restarts once more.',lambda:(self.put(ui,'a','recovery'),self.restart(ui,'a'))),
            ('Checking the backup','Reading the whole backup and comparing it. Nothing is erased yet.',lambda:self.move(ui,'Checking the backup',GB,80)),('Writing LincOS to the NAS','OpenMediaVault is erased now. Do not switch anything off.',write),('Starting LincOS','The NAS restarts and gets its original settings back.',lambda:(self.restart(ui,'b',120),self.put(ui,'a','stock',30)))])
        self.mode='stock';self.saved=self.settings=True;return dict(text='LincOS is back on your NAS, as it was on the day of the backup.',open=('Open LincOS','https://github.com/molotovah/lincstation-e1-debian'))

"""The window of the assistant, for Windows and Linux. ui/Main.qml draws it; all NAS work happens in engine.py, on a second thread."""
import json,os,queue,shutil,subprocess,sys,threading,time
from pathlib import Path
from PySide6.QtCore import Property,QObject,QPointF,Qt,QTimer,QUrl,Signal,Slot
from PySide6.QtGui import QDesktopServices,QFontDatabase,QGuiApplication,QIcon
from PySide6.QtQml import QQmlApplicationEngine
from progress import duration
import report
from tracker import Tracker,clock_text
HOME='https://github.com/molotovah/lincstation-e1-debian'
SUPPORT=[dict(name='PayPal',url='https://paypal.me/molotovah'),dict(name='Patreon',url='https://www.patreon.com/molotovah')]
UI=Path(__file__).resolve().parent/'ui'
TASKS=[
    dict(key='backup',title='Back up LincOS',text='Makes a copy of the NAS system on this PC. Nothing is erased.',time='About 25 min'),
    dict(key='install',title='Install OpenMediaVault',text='Makes a backup first if there is none, then replaces LincOS.',time='About 40 min'),
    dict(key='restore',title='Go back to LincOS',text='Puts LincOS back from your backup. OpenMediaVault is erased.',time='About 30 min')]
CREDITS=[dict(name=n,text=t,url=u) for n,t,u in (
    ('bourbonicfisky','Made Debian run on the LincStation E1 first.','https://github.com/bourbonicfisky/lincstation-e1-debian'),
    ('OpenMediaVault','The NAS system installed by the assistant.','https://www.openmediavault.org'),
    ('Debian and Linux','The base system, its kernel and its packages.','https://www.debian.org'),
    ('Python, Paramiko, Cryptography','The language, and secure connections to the NAS.','https://www.paramiko.org'),
    ('Qt and Inter','The window toolkit, and the typeface by Rasmus Andersson.','https://www.qt.io'))]
inhibitor=None
def keep_awake(on):
    """Stop the PC from sleeping during long copies."""
    global inhibitor
    if os.name=='nt':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
        return
    if inhibitor:inhibitor.terminate();inhibitor.wait();inhibitor=None
    if on and shutil.which('systemd-inhibit'):
        # It ends with this program: "cat" stops when its input closes.
        inhibitor=subprocess.Popen(['systemd-inhibit','--what=idle:sleep','--who=LincStation E1 Assistant','--why=Working on the NAS','cat'],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def shown(body,kind,**starts):
    """Add values that the window reads to a class body: Qt properties with a change signal."""
    for name,start in starts.items():
        signal=body[name+'Changed']=Signal()
        def get(self,name=name,start=start):return self._values.get(name,start)
        def put(self,value,name=name,get=get):
            if get(self)!=value:self._values[name]=value;getattr(self,name+'Changed').emit()
        body[name]=Property(kind,get,put,notify=signal)
class Bridge(QObject):
    found=Signal(str);event=Signal(object)
    shown(vars(),bool,show=True,still=False,dark=False,running=False,leaving=False,hasBackup=False,needPassword=True,ok=True)
    shown(vars(),float,share=0.0,fraction=-1.0,searchShare=0.0)
    shown(vars(),int,stepCount=0)
    shown(vars(),'QVariantList',tasks=TASKS,credits=CREDITS,support=SUPPORT,points=[],steps=[],chart=[],notes=[],values=[],disks=[])
    shown(vars(),'QVariantMap',nasMap={})
    shown(vars(),str,flow='',version='',page='home',home=HOME,licences=HOME+'/blob/main/THIRD-PARTY.md',folder='',lastCopy='',search='looking',searchNote='',foundSystem='',count='',heading='',note='',detail='',warning='',spent='0:00',left='-',speed='-',chartNote='',message='',link='',question='',questionTitle='',questionText='')
    def __init__(self,engine,version,folder):
        super().__init__();self._values={};self.engine=engine;self.version=version;self.task='';self.reply=None;self.target='';self.track=Tracker();self.place(Path(folder))
        # Signals carry the messages of the working thread to the thread of the window.
        self.event.connect(self.handle,Qt.ConnectionType.QueuedConnection);self.timer=QTimer(self);self.timer.setInterval(500);self.timer.timeout.connect(self.refresh)
    def place(self,folder):self.where=folder;self.folder=str(folder);self.look()
    def look(self):self.hasBackup=bool(self.engine.has_backup(self.where));self.lastCopy=str(self.engine.last_copy(self.where) or '') if self.hasBackup else ''
    # ---- called by the window
    @Slot(str)
    def go(self,page):
        if page=='credits':
            if self.page!=page:self.before,self.page=self.page,page # Also during a task, which continues.
        elif not self.running:self.look();self.page=page
    before='home'
    @Slot()
    def closeCredits(self):self.page=self.before
    @Slot(str)
    def choose(self,task):
        self.task=task;points=['The NAS is switched on and connected to your internet box with a network cable.','This PC is plugged into the mains and connected to the same internet box. If it is a laptop, keep it open.','Nobody is using the NAS. Its files will be unavailable for a while.','You can reach the power cable of the NAS.']
        self.points=points+([] if task=='restore' else ['This PC has at least 30 GB of free space.']);self.page='before'
    @Slot()
    def connectPage(self):
        self.needPassword=self.task!='restore';self.page='connect';self.searchAgain()
    searches=0
    @Slot()
    def searchAgain(self):
        self.search='looking';self.searchNote=self.foundSystem='';self.searchShare=0.0;self.searches+=1;me,folder=self.searches,self.where
        threading.Thread(target=lambda:self.event.emit(('found',me,self.engine.find_nas(folder,lambda state:self.event.emit(('looking',me,state))))),daemon=True).start()
    @Slot(str,str)
    def start(self,address,password):
        task,folder=self.task,self.where;self.work(lambda ui:self.engine.run(task,folder,address.strip(),password.strip(),ui),'Do not switch off the NAS or this PC.')
    @Slot(QUrl)
    def setFolder(self,url):
        # Accept both the backup folder itself and the place that contains it.
        chosen=Path(url.toLocalFile());self.place(chosen if (chosen/'plan.json').is_file() or chosen.name=='LincStation-E1' else chosen/'LincStation-E1')
    @Slot(QUrl)
    def copyTo(self,url):
        folder,name=self.where,url.toLocalFile();self.work(lambda ui:self.engine.copy_backup(folder,name,ui),'Do not unplug the disk and do not switch off this PC.')
    @Slot()
    def help(self):self.open(HOME+'#readme')
    @Slot(str)
    def open(self,url):QDesktopServices.openUrl(QUrl(url))
    @Slot()
    def openLink(self):self.open(self.target)
    @Slot()
    def openFolder(self):QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.where)))
    @Slot(str)
    def clip(self,text):QGuiApplication.clipboard().setText(text)
    @Slot()
    def report(self):
        """Open a GitHub page that is already filled in, with the cleaned log in the clipboard. The user decides whether to send it."""
        link,text=report.issue(HOME,self.where,self.version,'' if self.ok else self.message);self.clip(text);self.open(link)
    @Slot(bool)
    def answer(self,value):
        kind,self.question=self.question,''
        if kind=='leave':
            if self.waiting:self.pose(*self.waiting) # A question of the engine was open: show it again.
            if value:self.leaving=True;QGuiApplication.quit()
        elif self.reply:self.track.skip(self.track.clock()-self.asked);reply,self.reply,self.waiting=self.reply,None,None;reply.put(value)
    waiting=None
    @Slot()
    def askLeave(self):
        if self.question!='leave':self.pose('leave','Work in progress','The assistant is still working on your NAS. Closing now interrupts it, and the NAS may not start until you open the assistant again and finish the same task.')
    def closing_session(self,session):
        """The PC is about to switch off or log out: ask the system to wait."""
        if self.running and not self.leaving:session.cancel();self.askLeave()
    def pose(self,kind,title,text):self.questionTitle=title;self.questionText=text;self.question=kind
    # ---- the work, on its own thread
    def work(self,job,warning):
        self.track=Tracker(getattr(self.engine,'clock',time.monotonic),memory=self.recall());self.warning=warning;self.heading='Getting ready';self.count=self.note=self.detail='';self.fraction=-1.0;self.steps=[];self.stepCount=0;self.share=0.0;self.nasMap={}
        self.running=True;self.page='working';keep_awake(True);self.refresh();self.timer.start()
        def go():
            try:self.event.emit(('done',job(self)))
            except Exception as e:self.event.emit(('failed',str(e) or type(e).__name__))
        threading.Thread(target=go,daemon=True).start()
    # The lengths of earlier runs, so that the next estimates fit this PC and this NAS.
    def recall(self):
        try:
            known=json.loads((self.where/'timings.json').read_text(encoding='utf-8'));return {k:v for k,v in known.items() if v['seconds']>0 and all(len(p['curve'])==21 and p['end']>p['start'] for p in v['parts'])}
        except (OSError,ValueError,KeyError,TypeError,AttributeError):return {}
    def remember(self):
        try:
            if self.track.memory and self.where.is_dir():(self.where/'timings.json').write_text(json.dumps(self.track.memory),encoding='utf-8')
        except OSError:pass # Only the estimates suffer.
    def plan(self,titles):self.event.emit(('plan',titles))
    def step(self,number,total,title,note):self.event.emit(('step',number,total,title,note))
    def progress(self,fraction,text):self.event.emit(('progress',fraction,text))
    def measure(self,label,done,total):self.event.emit(('measure',label,done,total))
    def nas(self,state):self.event.emit(('nas',state))
    def ask(self,kind,title,text):
        """kind 'erase' needs the word ERASE; 'retry' and 'yesno' are simple questions."""
        answer=queue.Queue();self.event.emit(('ask',kind,title,text,answer));return answer.get()
    # ---- messages, on the thread of the window
    def handle(self,event):getattr(self,'on_'+event[0])(*event[1:])
    def on_looking(self,number,state):
        if number!=self.searches:return # an older search
        if 'system' in state:self.foundSystem=state['system']
        else:self.searchShare=state['done']/state['total'];self.searchNote=f"Network {state['net']}.x, {state['done']} of {state['total']} addresses"
    def on_found(self,number,address):
        if number!=self.searches:return
        self.search='found' if address else 'none';self.searchNote=address or 'Switch the NAS on and check its network cable, or type the address you use in your browser.';self.found.emit(address or '')
    def on_plan(self,titles):self.track.plan(titles);self.refresh()
    def on_step(self,number,total,title,note):
        self.track.step(number,total,title);self.remember();self.count=f'Step {number} of {total}' if self.track.known() else '';self.heading=title;self.note=note;self.detail='';self.fraction=-1.0;self.refresh()
    def on_progress(self,fraction,text):self.track.rest() if fraction is None else None;self.fraction=-1.0 if fraction is None else float(fraction);self.detail=text.split('  -  ')[0] # The time left has its own place.
    def on_nas(self,state):self.nasMap=state
    def on_measure(self,label,done,total):
        self.flow={'Copying':'in','Writing LincOS':'out','Sending Linux to the NAS':'out','Downloading Linux':'web'}.get(label,'check');self.track.transfer(label,done,total)
    def on_ask(self,kind,title,text,answer):self.asked=self.track.clock();self.reply=answer;self.waiting=(kind,title,text);self.pose(kind,title,text)
    def end(self):self.running=False;self.timer.stop();self.refresh();keep_awake(False);self.look()
    def on_done(self,result):
        if self.track.starts:self.track.learn();self.remember()
        self.end();lines=result['text'].split('\n');disks=[l for l in lines if l.startswith('Disk /dev/')]
        self.disks=[dict(text=l,bad='WARNING' in l) for l in disks];self.message='\n'.join(l for l in lines if l not in disks and l!='Health of your disks:').replace('\n\n\n','\n\n').replace('\n\n\n','\n\n').strip()
        self.message,*rest=self.message.split('\n\n');self.notes=[dict(text=n,bad='could NOT' in n) for n in rest if n.strip()]
        self.values=[dict(name=k,value=v) for k,v in result.get('copy',{}).items()];self.link,self.target=result.get('open') or ('','');self.ok=True;self.page='result'
    def on_failed(self,text):
        self.end();self.disks=[];self.notes=[];self.values=[];self.link='';self.ok=False
        self.message=text+'\n\nLeave the NAS as it is, then choose the same task again: the assistant continues the work.\n\nIf it stops again at the same place, use Report a problem. It opens a GitHub page with a description of the problem, without your passwords, addresses and serial numbers. The page is public: read it before you send it.';self.page='result'
    def refresh(self):
        """Twice per second: times, speeds, steps and chart."""
        t=self.track;known=t.known();self.share=t.overall() if known else 0.0;self.spent=clock_text(t.elapsed());self.left=duration(t.left()).replace('about ','').replace('less than a minute','under 1 min') if known else '-'
        self.steps=[dict(title=x,state='done' if i<t.current else 'now' if i==t.current else 'todo',time=clock_text(t.lengths[i]) if i<t.current and i<len(t.lengths) else clock_text(t.step_elapsed()) if i==t.current else duration(t.usual(i)).replace('about ','~')) for i,x in enumerate(t.titles)] if known else [];self.stepCount=len(self.steps)
        points,peak=t.curve(120);self.chart=[QPointF(x,y) for x,y in points];mb=lambda v:f'{v/1e6:.0f} MB/s'
        self.speed=mb(t.speed(5)) if points else '-';self.chartNote=f'Average {mb(t.average())}    Highest {mb(peak)}' if points else ''
def create(engine,version,folder,show=True,still=False,dark=None):
    """Load the window. still stops the animations, for pictures."""
    os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic');qt=QGuiApplication.instance() or QGuiApplication(sys.argv[:1]);qt.setApplicationName('LincStation E1 Assistant');qt.setWindowIcon(QIcon(str(UI/'icon.png')))
    [QFontDatabase.addApplicationFont(str(f)) for f in sorted(UI.glob('*.ttf'))];app=Bridge(engine,version,folder);app.show=show;qt.commitDataRequest.connect(app.closing_session,Qt.ConnectionType.DirectConnection);app.still=still;hints=qt.styleHints()
    scheme=lambda:hints.colorScheme()==Qt.ColorScheme.Dark
    app.dark=scheme() if dark is None else dark
    if dark is None:hints.colorSchemeChanged.connect(lambda _:setattr(app,'dark',scheme()))
    qml=QQmlApplicationEngine();problems=[];qml.warnings.connect(lambda w:problems.extend(x.toString() for x in w));qml.rootContext().setContextProperty('app',app);qml.load(QUrl.fromLocalFile(str(UI/'Main.qml')))
    if not qml.rootObjects():raise RuntimeError('The window could not be opened.\n'+'\n'.join(problems))
    return qt,app,qml,problems
def run(engine,version,folder):
    qt,app,qml,_=create(engine,version,folder);code=qt.exec();keep_awake(False);del qml
    if app.running:os._exit(code) # The working thread must not keep the program alive.
    return code

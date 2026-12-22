"""The window of the assistant, for Windows and Linux: one question per screen. All NAS work happens in engine.py, on a second thread."""
import os,queue,shutil,subprocess,threading,tkinter as tk,webbrowser
from pathlib import Path
from tkinter import filedialog,font as tkfont,messagebox,ttk
from progress import duration
from tracker import Tracker,clock_text
HELP='https://github.com/molotovah/lincstation-e1-debian#readme'
TASKS=[
('backup','Back up LincOS','Makes a copy of the NAS system on this PC. Nothing is erased. About 45 minutes.'),
('install','Install OpenMediaVault','Makes a backup first if there is none, then replaces LincOS. About 1 h 15.'),
('restore','Go back to LincOS','Puts LincOS back from your backup. OpenMediaVault is erased. About 40 minutes.'),
]
def fonts(family):
    global BIG,TEXT,BUTTON,HEAD,SMALL
    BIG=(family,20,'bold');TEXT=(family,12);BUTTON=(family,13,'bold');HEAD=(family,16,'bold');SMALL=(family,10)
fonts('Segoe UI')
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
class Window(tk.Tk):
    def __init__(self,engine,version,folder):
        super().__init__();self.engine,self.version,self.folder=engine,version,Path(folder);self.events=queue.Queue();self.running=False;self.log=[]
        self.title('LincStation E1 Assistant '+version);self.geometry('920x660');self.minsize(860,640);self.configure(bg='white')
        style=ttk.Style(self)
        if os.name!='nt':
            known=set(tkfont.families(self));fonts(next((f for f in ('Noto Sans','Ubuntu','Cantarell','Liberation Sans') if f in known),'DejaVu Sans'))
            self.tk.call('tk','scaling',96/72);style.theme_use('clam');style.configure('TProgressbar',background='#06b025',troughcolor='#e6e6e6')
        style.configure('TProgressbar',thickness=26)
        self.protocol('WM_DELETE_WINDOW',self.leave);self.home();self.after(100,self.pump)
    # ---- building blocks
    def page(self,title,text=''):
        for w in self.winfo_children():w.destroy()
        self.body=tk.Frame(self,bg='white',padx=36,pady=26);self.body.pack(fill='both',expand=True)
        tk.Label(self.body,text=title,font=BIG,bg='white',anchor='w',justify='left',wraplength=720).pack(fill='x')
        if text:self.label(text)
    def label(self,text,color='#333333',side='top'):
        w=tk.Label(self.body,text=text,font=TEXT,bg='white',fg=color,anchor='w',justify='left',wraplength=720);w.pack(fill='x',pady=(10,0),side=side);return w
    def button(self,text,command,main=True,parent=None,side='top'):
        w=tk.Button(parent or self.body,text=text,command=command,font=BUTTON,relief='flat',padx=18,pady=8,cursor='hand2',bg='#1565c0' if main else '#e0e0e0',fg='white' if main else '#222222')
        w.pack(side=side,anchor='w',pady=(14,0),padx=(0,12));return w
    # ---- screens
    def home(self):
        self.page('What would you like to do?')
        for key,title,text in TASKS:
            self.button(title,lambda k=key:self.before(k));self.label(text)
        row=tk.Frame(self.body,bg='white');row.pack(fill='x',side='bottom')
        if self.engine.has_backup(self.folder):self.button('Copy the backup',self.copy,False,row,'left')
        self.button('Help',lambda:webbrowser.open(HELP),False,row,'left');self.button('Change folder',self.choose,False,row,'left')
        self.label('Your backup and passwords are kept in:\n'+str(self.folder),'#666666',side='bottom')
        self.copy_note()
    def copy_note(self):
        """A reminder only: a second copy is never required."""
        if self.engine.has_backup(self.folder):
            date=self.engine.last_copy(self.folder);self.label('Second copy of the backup: '+date if date else 'No second copy yet. If this PC breaks, you lose your LincOS backup.','#2e7d32' if date else '#b26a00',side='bottom')
    def copy(self):
        name=filedialog.askdirectory(title='Choose a USB disk, a network folder or a cloud folder (OneDrive, Google Drive...)',mustexist=True)
        if name:self.working(lambda ui:self.engine.copy_backup(self.folder,name,ui),'Do not unplug the disk and do not switch off this PC.')
    def choose(self):
        name=filedialog.askdirectory(title='Where should the backup be kept?',initialdir=str(self.folder.parent))
        if not name:return
        # Accept both the backup folder itself and the place that contains it.
        chosen=Path(name);self.folder=chosen if (chosen/'plan.json').is_file() or chosen.name=='LincStation-E1' else chosen/'LincStation-E1';self.home()
    def before(self,task):
        self.page('Before you start','Please check these points:')
        points=['The NAS is switched on and connected to your internet box with a network cable.','This PC is plugged into the mains and connected to the same internet box.','Nobody is using the NAS. Its files will be unavailable for a while.','You can reach the power cable of the NAS.']
        if task!='restore':points.append('This PC has at least 30 GB of free space.')
        for p in points:self.label('•  '+p)
        self.button('Everything is ready',lambda:self.connect(task));self.button('Back',self.home,False)
    def connect(self,task):
        self.page('Connect to the NAS')
        self.label('Address of the NAS');self.address=tk.Entry(self.body,font=TEXT,width=30);self.address.pack(anchor='w',pady=4)
        self.found=self.label('Looking for the NAS...','#666666')
        self.label('Console password (user "lincos")');self.password=tk.Entry(self.body,font=TEXT,width=30);self.password.pack(anchor='w',pady=4)
        self.label('In LincOS, open the menu at the top left, then Console, and switch on Service Status. LincOS shows the password only once.'+(' You can leave this empty: the assistant remembers it.' if task=='restore' else ''),'#666666')
        self.button('Start',lambda:self.start(task));self.button('Show me how',lambda:webbrowser.open(HELP),False);self.button('Back',self.home,False)
        threading.Thread(target=lambda:self.events.put(('found',self.engine.find_nas(self.folder))),daemon=True).start()
    def start(self,task):
        address,password=self.address.get().strip(),self.password.get().strip()
        if not address:messagebox.showinfo('Address needed','Type the address you use to open the NAS in your browser, for example 192.168.1.50.');return
        self.working(lambda ui:self.engine.run(task,self.folder,address,password,ui),'Do not switch off the NAS or this PC.')
    def working(self,job,warning):
        self.page('Working...');self.track=Tracker();self.shown=None
        self.label(warning,'#b00020',side='bottom')
        total=tk.Frame(self.body,bg='white');total.pack(side='bottom',fill='x',pady=(14,0))
        self.overall_text=tk.Label(total,font=BUTTON,bg='white',anchor='w');self.overall_text.pack(fill='x')
        self.overall=ttk.Progressbar(total,maximum=1000);self.overall.pack(fill='x',pady=(4,4))
        self.times=tk.Label(total,font=TEXT,bg='white',fg='#333333',anchor='w');self.times.pack(fill='x')
        area=tk.Frame(self.body,bg='white');area.pack(fill='both',expand=True,pady=(12,0))
        self.steps=tk.Frame(area,bg='white',width=290);self.steps.pack(side='left',fill='y',padx=(0,24));self.steps.pack_propagate(False)
        right=tk.Frame(area,bg='white');right.pack(side='left',fill='both',expand=True)
        def line(font=TEXT,color='#333333'):
            w=tk.Label(right,font=font,bg='white',fg=color,anchor='w',justify='left',wraplength=480);w.pack(fill='x',pady=(0,6));return w
        self.count=line(color='#666666');self.heading=line(HEAD);self.note=line()
        self.bar=ttk.Progressbar(right,mode='indeterminate');self.bar.pack(fill='x',pady=(8,6));self.bar.start(12);self.detail=line(color='#666666')
        self.graph=tk.Canvas(right,height=130,bg='white',highlightthickness=0);self.graph.pack(fill='x',pady=(4,0))
        self.running=True;keep_awake(True);self.refresh()
        threading.Thread(target=self.work,args=(job,),daemon=True).start()
    def refresh(self):
        """Twice per second: times, speeds, list of steps and graph."""
        if not self.running or not self.overall.winfo_exists():return
        t=self.track;share=t.overall();self.overall.config(value=int(share*1000) if t.known() else 0);self.overall_text.config(text='Whole task: '+(f'{int(share*100)}%' if t.known() else 'starting'))
        text='Time spent: '+clock_text(t.elapsed())
        if t.known():text+='      Time left: '+duration(t.left())+' (estimate)'
        self.times.config(text=text);self.draw_steps();self.draw_graph();self.timer=self.after(500,self.refresh)
    def draw_steps(self):
        t=self.track;state=(tuple(t.titles),t.current)
        if state!=self.shown:
            self.shown=state;self.lines=[]
            for w in self.steps.winfo_children():w.destroy()
            for i,title in enumerate(t.titles):
                color,font=('#2e7d32',TEXT) if i<t.current else ('#1565c0',BUTTON) if i==t.current else ('#767676',TEXT)
                row=tk.Frame(self.steps,bg='white');row.pack(fill='x',pady=(0,8));tk.Label(row,text='\u2713' if i<t.current else '\u25b6' if i==t.current else '\u25cb',font=font,bg='white',fg=color,width=2).pack(side='left',anchor='n')
                box=tk.Frame(row,bg='white');box.pack(side='left',fill='x');tk.Label(box,text=title,font=font,bg='white',fg=color,anchor='w',justify='left',wraplength=250).pack(fill='x')
                w=tk.Label(box,font=SMALL,bg='white',fg='#666666',anchor='w');w.pack(fill='x');self.lines.append(w)
        for i,w in enumerate(self.lines):
            w.config(text='Done in '+clock_text(t.lengths[i]) if i<t.current and i<len(t.lengths) else 'In progress: '+clock_text(t.step_elapsed()) if i==t.current else 'Usually '+duration(t.usual(i)))
    def draw_graph(self):
        t,c=self.track,self.graph;c.delete('all')
        if len(t.speeds)<2:return
        w,h=max(c.winfo_width(),200),130;top,bottom=24,h-20;points=t.speeds;last=points[-1][0]
        # At most one value per two pixels: the average of the values that fall there.
        n=max(w//2,1);cells={}
        for at,speed in points:cells.setdefault(min(int(at/last*n),n-1),[]).append(speed)
        values=[(k*w/n,sum(v)/len(v)) for k,v in sorted(cells.items())];peak=max(v for _,v in values) or 1
        y=lambda v:bottom-(bottom-top)*v/peak
        line=[p for x,v in values for p in (x,y(v))]
        if len(values)<2:return
        c.create_polygon(line[0],bottom,*line,line[-2],bottom,fill='#d6e6f8',outline='');c.create_line(*line,fill='#1565c0',width=2);c.create_line(0,bottom,w,bottom,fill='#bbbbbb')
        average=t.average();c.create_line(0,y(min(average,peak)),w,y(min(average,peak)),fill='#b26a00',dash=(4,3))
        mb=lambda v:f'{v/1e6:.1f} MB/s'
        c.create_text(0,8,anchor='w',font=SMALL,fill='#1565c0',text='Speed now: '+mb(t.speed(5)));c.create_text(w/2,8,anchor='center',font=SMALL,fill='#b26a00',text='Average: '+mb(average));c.create_text(w,8,anchor='e',font=SMALL,fill='#666666',text='Highest: '+mb(peak))
        c.create_text(0,h-8,anchor='w',font=SMALL,fill='#666666',text='0:00');c.create_text(w,h-8,anchor='e',font=SMALL,fill='#666666',text=clock_text(last))
    def work(self,job):
        try:self.events.put(('done',job(self)))
        except Exception as e:self.events.put(('failed',str(e) or type(e).__name__))
    # ---- called by the engine, from its own thread
    def step(self,number,total,title,note):self.events.put(('step',number,total,title,note))
    def progress(self,fraction,text):self.events.put(('progress',fraction,text))
    def plan(self,titles):self.events.put(('plan',titles))
    def measure(self,label,done,total):self.events.put(('measure',label,done,total))
    def say(self,text):self.events.put(('say',text))
    def ask(self,kind,title,text):
        """kind 'erase' needs the word ERASE; 'retry' and 'yesno' are simple questions."""
        answer=queue.Queue();self.events.put(('ask',kind,title,text,answer));return answer.get()
    # ---- event loop of the window
    def pump(self):
        while not self.events.empty():
            event=self.events.get();getattr(self,'on_'+event[0])(*event[1:])
        self.after(100,self.pump)
    def on_found(self,address):
        if self.found.winfo_exists():
            if address and not self.address.get():self.address.insert(0,address)
            self.found.config(text='The assistant found your NAS.' if address else 'NAS not found automatically. Type the address you use in your browser, without "http://" and without ":50080".')
    def on_plan(self,titles):self.track.plan(titles)
    def on_measure(self,label,done,total):self.track.transfer(label,done,total)
    def on_step(self,number,total,title,note):
        self.track.step(number,total,title)
        self.count.config(text=f'Step {number} of {total}');self.heading.config(text=title);self.note.config(text=note);self.detail.config(text='')
        self.bar.config(mode='indeterminate');self.bar.start(12)
    def on_progress(self,fraction,text):
        if fraction is not None:self.bar.stop();self.bar.config(mode='determinate',maximum=1000,value=int(fraction*1000))
        self.detail.config(text=text)
    def on_say(self,text):self.log.append(text);self.detail.config(text=text)
    def on_ask(self,kind,title,text,answer):
        if kind=='yesno':answer.put(messagebox.askyesno(title,text));return
        if kind=='retry':answer.put(messagebox.askretrycancel(title,text));return
        top=tk.Toplevel(self,bg='white',padx=28,pady=22);top.title(title);top.transient(self);top.wait_visibility();top.grab_set()
        tk.Label(top,text=text,font=TEXT,bg='white',justify='left',wraplength=520).pack(anchor='w')
        tk.Label(top,text='To continue, type ERASE:',font=BUTTON,bg='white',fg='#b00020').pack(anchor='w',pady=(16,4))
        entry=tk.Entry(top,font=TEXT);entry.pack(anchor='w');entry.focus()
        def close(value):answer.put(value);top.destroy()
        row=tk.Frame(top,bg='white');row.pack(anchor='w')
        go=self.button('Continue',lambda:close(True),True,row,'left');go.config(state='disabled');self.button('Cancel',lambda:close(False),False,row,'left')
        entry.bind('<KeyRelease>',lambda _:go.config(state='normal' if entry.get().strip().upper()=='ERASE' else 'disabled'));top.protocol('WM_DELETE_WINDOW',lambda:close(False))
    def on_done(self,result):
        self.running=False;keep_awake(False);self.page('Finished',result['text']);self.label('Total time: '+clock_text(self.track.elapsed()),'#666666')
        for name,value in result.get('copy',{}).items():
            row=tk.Frame(self.body,bg='white');row.pack(anchor='w',pady=(12,0));tk.Label(row,text=name+':',font=TEXT,bg='white').pack(side='left')
            field=tk.Entry(row,font=TEXT,width=32);field.insert(0,value);field.config(state='readonly');field.pack(side='left',padx=8)
        if result.get('open'):self.button(result['open'][0],lambda:webbrowser.open(result['open'][1]))
        row=tk.Frame(self.body,bg='white');row.pack(anchor='w')
        if self.engine.has_backup(self.folder):self.button('Copy the backup',self.copy,not result.get('open'),row,'left')
        self.button('Open the backup folder',lambda:os.startfile(self.folder) if os.name=='nt' else webbrowser.open(self.folder.as_uri()),False,row,'left');self.button('Home',self.home,False,row,'left')
    def on_failed(self,text):
        self.running=False;keep_awake(False);self.page('The assistant stopped',text)
        self.label('Leave the NAS as it is, then choose the same task again: the assistant continues the work. If it stops again at the same place, use Help.')
        self.button('Home',self.home);self.button('Help',lambda:webbrowser.open(HELP),False)
    def leave(self):
        if not self.running or messagebox.askyesno('Work in progress','The assistant is still working. Closing now interrupts it.\n\nClose anyway?',default='no',icon='warning'):self.destroy()

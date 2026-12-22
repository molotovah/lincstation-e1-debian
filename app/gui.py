"""Windows assistant: one question per screen. All NAS work happens in engine.py, on a second thread."""
import os,queue,threading,tkinter as tk,webbrowser
from pathlib import Path
from tkinter import filedialog,messagebox,ttk
HELP='https://github.com/molotovah/lincstation-e1-debian#readme'
TASKS=[
('backup','Back up LincOS','Makes a copy of the NAS system on this PC. Nothing is erased. About 45 minutes.'),
('install','Install OpenMediaVault','Makes a backup first if there is none, then replaces LincOS. About 1 h 15.'),
('restore','Go back to LincOS','Puts LincOS back from your backup. OpenMediaVault is erased. About 40 minutes.'),
]
BIG=('Segoe UI',20,'bold');TEXT=('Segoe UI',12);BUTTON=('Segoe UI',13,'bold')
def keep_awake(on):
    """Stop Windows from sleeping during long copies."""
    if os.name=='nt':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
class Window(tk.Tk):
    def __init__(self,engine,version,folder):
        super().__init__();self.engine,self.version,self.folder=engine,version,Path(folder);self.events=queue.Queue();self.running=False;self.log=[]
        self.title('LincStation E1 Assistant '+version);self.geometry('820x660');self.minsize(720,600);self.configure(bg='white')
        ttk.Style(self).configure('TProgressbar',thickness=26)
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
            date=self.engine.last_copy(self.folder);self.label('Second copy of the backup: '+date if date else 'No second copy of the backup yet. If this PC breaks, it is your only way to get your LincOS back.','#2e7d32' if date else '#b26a00',side='bottom')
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
        self.page('Working...');self.count=self.label('','#666666')
        self.heading=tk.Label(self.body,font=BIG,bg='white',anchor='w',justify='left',wraplength=720);self.heading.pack(fill='x',pady=(8,0))
        self.note=self.label('');self.bar=ttk.Progressbar(self.body,mode='indeterminate');self.bar.pack(fill='x',pady=(24,6));self.bar.start(12);self.detail=self.label('','#666666')
        self.label(warning,'#b00020');self.running=True;keep_awake(True)
        threading.Thread(target=self.work,args=(job,),daemon=True).start()
    def work(self,job):
        try:self.events.put(('done',job(self)))
        except Exception as e:self.events.put(('failed',str(e) or type(e).__name__))
    # ---- called by the engine, from its own thread
    def step(self,number,total,title,note):self.events.put(('step',number,total,title,note))
    def progress(self,fraction,text):self.events.put(('progress',fraction,text))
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
    def on_step(self,number,total,title,note):
        self.count.config(text=f'Step {number} of {total}');self.heading.config(text=title);self.note.config(text=note);self.detail.config(text='')
        self.bar.config(mode='indeterminate');self.bar.start(12)
    def on_progress(self,fraction,text):
        if fraction is not None:self.bar.stop();self.bar.config(mode='determinate',maximum=1000,value=int(fraction*1000))
        self.detail.config(text=text)
    def on_say(self,text):self.log.append(text);self.detail.config(text=text)
    def on_ask(self,kind,title,text,answer):
        if kind=='yesno':answer.put(messagebox.askyesno(title,text));return
        if kind=='retry':answer.put(messagebox.askretrycancel(title,text));return
        top=tk.Toplevel(self,bg='white',padx=28,pady=22);top.title(title);top.transient(self);top.grab_set()
        tk.Label(top,text=text,font=TEXT,bg='white',justify='left',wraplength=520).pack(anchor='w')
        tk.Label(top,text='To continue, type ERASE:',font=BUTTON,bg='white',fg='#b00020').pack(anchor='w',pady=(16,4))
        entry=tk.Entry(top,font=TEXT);entry.pack(anchor='w');entry.focus()
        def close(value):answer.put(value);top.destroy()
        row=tk.Frame(top,bg='white');row.pack(anchor='w')
        go=self.button('Continue',lambda:close(True),True,row,'left');go.config(state='disabled');self.button('Cancel',lambda:close(False),False,row,'left')
        entry.bind('<KeyRelease>',lambda _:go.config(state='normal' if entry.get().strip().upper()=='ERASE' else 'disabled'));top.protocol('WM_DELETE_WINDOW',lambda:close(False))
    def on_done(self,result):
        self.running=False;keep_awake(False);self.page('Finished',result['text'])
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

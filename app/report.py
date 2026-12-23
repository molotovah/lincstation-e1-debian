"""The log of the assistant, and the problem report made from it.

Private values are removed before a line is written, so assistant.log can be shown to anyone. Nothing is sent from here:
the window opens a GitHub page that is already filled in, and the user reads it and decides."""
import json,platform,re,time,traceback
from pathlib import Path
from urllib.parse import urlencode
NAME='assistant.log'
LIMIT=1000000 # bytes; the older half goes away beyond that
LINK=1900 # Windows cuts longer addresses
COMMON={'admin','administrator','root','user','nas','home','public','users','debian','linux','windows','lincstation'}
PATTERNS=[(re.compile(p),r) for p,r in (
    (r'-----BEGIN [^-]+-----.*?(?:-----END [^-]+-----|\Z)','<key>'),
    (r'(ssh-ed25519|ssh-rsa) [A-Za-z0-9+/=]+',r'\1 <key>'),
    (r'\$(?:y|1|5|6|2[aby]|7|gy)\$\S+','<password>'),
    (r'(?i)\b(pass(?:word|wd|phrase)?|psk|token|secret)\b(["\' ]*[:=]["\' ]*)(?!<)\S+',r'\1\2<hidden>'),
    (r'(?i)\b(serial(?: number)?)\b([ :=(]+)(?!<)[^\s),;]+',r'\1\2<hidden>'),
    (r'\b(?:\d{1,3}\.){3}\d{1,3}\b','<address>'),
    (r'(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b','<hardware address>'),
    (r'(?i)(?<![\w:])(?=[0-9a-f:]*(?:::|(?:[0-9a-f]+:){5}))[0-9a-f:]{6,}','<address>'),
    (r'(?i)\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b','<id>'),
    (r'(?i)\b[0-9a-f]{24,}\b','<id>'),
    (r'[\w.+-]+@[\w-]+\.[\w.]+','<e-mail>'),
    (r'(?i)([a-z]:[\\/]+users[\\/]+|/home/|/Users/)[^\\/\s"\':]+',r'\1<user>'),
    (r'\\\\[^\s"\']+','<network place>'))]
def private_values(folder,extra=()):
    """Everything in the private folder that must never leave this PC."""
    found={str(e) for e in extra if e}
    def load(name):
        try:return json.loads((folder/name).read_text(encoding='utf-8'))
        except (OSError,ValueError):return {}
    found.update(str(v) for v in load('credentials.json').values());plan=load('plan.json')
    found.update(str(plan[k]) for k in ('nas_ip','gateway','dns','run_id','emmc_cid','factory_mac','root_uuid','root_partition_partuuid') if plan.get(k))
    try:found.add((folder/'console-password.txt').read_text(encoding='utf-8').strip())
    except (OSError,ValueError):pass
    found.update(u['name'] for u in load('omv-settings.json').get('users',[]));found.add(Path.home().name)
    return sorted({v for v in found if len(v)>2 and v.lower() not in COMMON},key=len,reverse=True)
def clean(text,private=()):
    for value in private:text=re.sub(r'(?<!\w)'+re.escape(value)+r'(?!\w)','<private>',text,flags=re.I)
    for pattern,put in PATTERNS:text=pattern.sub(put,text)
    return text
class Log:
    def __init__(self,folder,extra=()):self.folder,self.extra=Path(folder),extra
    def write(self,text):
        try:
            f=self.folder/NAME;stamp=time.strftime('%Y-%m-%d %H:%M:%S ');lines=clean(str(text),private_values(self.folder,self.extra)).splitlines()
            if f.is_file() and f.stat().st_size>LIMIT:f.write_text('\n'.join(f.read_text(encoding='utf-8',errors='replace')[-LIMIT//2:].splitlines()[1:])+'\n',encoding='utf-8')
            with f.open('a',encoding='utf-8',newline='\n') as out:out.write(''.join(stamp+l+'\n' for l in lines))
        except OSError:pass # A full disk must not stop a task because of its log.
class Recorder:
    """Stands between a task and the window, and writes down what passes."""
    def __init__(self,ui,log):self.ui,self.log,self.last=ui,log,None
    def __getattr__(self,name):return getattr(self.ui,name)
    def step(self,number,total,title,note):self.log.write(f'Step {number} of {total}: {title}');self.ui.step(number,total,title,note)
    def progress(self,fraction,text):
        if fraction is None and text!=self.last and not text.startswith('Waiting for the NAS ('):self.log.write('  '+text)
        if fraction is None:self.last=text
        self.ui.progress(fraction,text)
    def ask(self,kind,title,text):
        answer=self.ui.ask(kind,title,text);self.log.write('  Question: '+title+' Answer: '+('yes' if answer else 'no'));return answer
def installer_errors(folder):
    """Only recognised error lines: the rest of install.log can contain settings."""
    try:lines=(Path(folder)/'install.log').read_text(encoding='utf-8',errors='replace')[-200000:].splitlines()
    except OSError:return []
    return [l[:300] for l in lines if re.match(r'(E: |Err:|dpkg: error|RuntimeError: |Failed to fetch |Settings not restored: )',l)][-12:]
def record(folder,task,version,ui,work,extra=()):
    """Run work(ui) and log it, with the details of a failure."""
    log=Log(folder,extra);begin=time.time();log.write(f'==== {task}, assistant {version}, {platform.platform()}')
    try:result=work(Recorder(ui,log))
    except Exception as e:
        log.write('STOPPED: '+(str(e) or type(e).__name__));seen=e
        while seen:
            if getattr(seen,'detail',None):log.write('Message of the NAS:\n'+seen.detail)
            seen=seen.__cause__ or seen.__context__
        log.write(''.join(traceback.format_exception(e)))
        if task=='install':log.write('\n'.join(['Installer:']+errors) if (errors:=installer_errors(folder)) else '')
        raise
    log.write(f'Finished after {int(time.time()-begin)} s');return result
def last_run(folder):
    try:lines=(Path(folder)/NAME).read_text(encoding='utf-8',errors='replace').splitlines()
    except OSError:return []
    starts=[i for i,l in enumerate(lines) if l[20:].startswith('====')];return lines[starts[-1]:] if starts else lines[-200:]
def issue(home,folder,version,problem=''):
    """Return (address of the filled-in GitHub page, complete text for the clipboard)."""
    private=private_values(Path(folder));lines=[clean(l,private) for l in last_run(folder)];problem=clean(problem.split('\n')[0],private)[:300]
    head='**What happened?** Please describe it here.\n\n\n'+('**Message:** '+problem+'\n' if problem else '')+f'**Assistant:** {version} on {platform.system()} {platform.release()}\n\n**Log:** the complete log is in your clipboard. Select the lines below and paste it over them (Ctrl+V).\n'
    title=('Stopped: '+problem)[:90] if problem else ''
    link=lambda some:home+'/issues/new?'+urlencode(dict(title=title,body=head+'```\n'+'\n'.join(some)+'\n```'))
    # The end of the log says most. Drop the traceback before the steps when the address becomes too long.
    short=[l[11:160] for l in lines if not re.match(r'.{20}(Traceback|  File |    |\s*[\^~]|The above|During handling|$)',l)];count=len(short)
    while count and len(link(short[-count:]))>LINK:count-=1
    return link(short[-count:] if count else []),'```\n'+'\n'.join(lines)[-50000:]+'\n```'

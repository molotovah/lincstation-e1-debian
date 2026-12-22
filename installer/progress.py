"""Progress display for the helper computer: live bar in a terminal, one line every 15 seconds in a log."""
import json,sys,time
from pathlib import Path
MARK='@progress '
SHOW_FROM=300*10**6 # smaller transfers finish before a bar is useful
# (command that completes the step, title, what happens, what an interruption means, minutes measured on one mostly empty E1)
STEPS=[
('root','Open temporary access to LincOS','Logs in to LincOS and identifies the NAS. Nothing is written to its partitions.','Safe: repeat the command.','under 1'),
('backup','Back up LincOS','Copies the internal eMMC to this computer. LincOS keeps running.','Safe: nothing is written to the NAS.',None),
('build','Build the Linux images','Runs on this computer only.','Safe: the NAS is not involved.','10 on a PC, more on a slow one'),
('verify-a','Test the recovery Linux','Writes the recovery to boot slot A. LincOS stays in slot B.','The NAS should start LincOS again.','3'),
('backup-offline','Back up LincOS while it is stopped','Reads the whole eMMC. LincOS and your shares are unavailable meanwhile.','Safe: nothing is written to the NAS.','26'),
('verify-stock','Return to LincOS','Selects slot B again and checks that LincOS starts.','The NAS starts LincOS or the recovery.','2'),
('verify-restore','Prove that LincOS can be restored','Writes the offline backup back to the eMMC. SATA disks are not touched.','The recovery stays selected: repeat the command.','25'),
('verify-b','Put the recovery in slot B','Replaces the LincOS boot image. Recovery A stays as fallback.','The NAS should start recovery A.','3'),
('install','Install Debian','ERASES LincOS from the eMMC. SATA disks are not touched.','The recovery stays available: repeat the command.','2'),
('verify-debian','Start Debian','Checks the new system.','The NAS should start recovery B.','2'),
('finish','Install OpenMediaVault','Downloads and configures OMV. Your shares are not set up yet.','Repeat the command.',None),
]
PART_OF={'stage-a':'verify-a','return-stock':'verify-stock','restore-stock':'verify-restore','stage-b':'verify-b'}
def size(n):return f'{n/1e9:.1f} GB' if n>=1e9 else f'{n/1e6:.0f} MB'
def duration(seconds):
    return 'less than a minute' if seconds<60 else f'about {round(seconds/60)} min' if seconds<5400 else f'about {seconds/3600:.1f} h'
class Progress:
    def __init__(self,label,total,out=None,clock=time.time):
        self.label,self.total,self.out,self.clock=label,total,out or sys.stdout,clock
        self.live=self.out.isatty();self.start=self.shown=clock();self.samples=[(self.start,0)];self.done=0
    def text(self):
        # Rate over the last 30 seconds: compressed and empty areas run at very different speeds.
        then,before=self.samples[0];now,done=self.samples[-1];rate=(done-before)/(now-then) if now>then else 0
        line=f'  {self.label}: {self.done*100//max(self.total,1)}%  {size(self.done)} of {size(self.total)}'
        return line+(f'  {rate/1e6:.0f} MB/s  {duration((self.total-self.done)/rate)} left at this speed' if rate>0 and self.done<self.total else '')
    def update(self,done):
        now=self.clock();self.done=done
        if now-self.samples[-1][0]>=1:self.samples.append((now,done))
        while len(self.samples)>2 and now-self.samples[0][0]>30:self.samples.pop(0)
        if now-self.shown>=(1 if self.live else 15):
            self.shown=now;print(('\r\033[K' if self.live else '')+self.text(),end='' if self.live else '\n',file=self.out,flush=True)
    def close(self):
        if self.total>=SHOW_FROM and self.done>=self.total:print(('\r\033[K' if self.live else '')+f'  {self.label}: done, {size(self.total)} in {duration(self.clock()-self.start)}',file=self.out,flush=True)
        elif self.live and self.shown>self.start:print(file=self.out,flush=True)
class Reporter:
    """Hook for e1lib.HOOK: one bar per label."""
    def __init__(self):self.bar=None
    def __call__(self,label,done,total):
        if total<SHOW_FROM:return
        if self.bar is None or self.bar.label!=label or done<self.bar.done:self.bar=Progress(label,total)
        self.bar.update(done)
        if done>=total:self.bar.close();self.bar=None
def nas_hook():
    """Runs on the NAS: send at most one progress line per second to the helper."""
    last=[0.0]
    def hook(label,done,total):
        if total>=SHOW_FROM and (done>=total or time.monotonic()-last[0]>=1):
            last[0]=time.monotonic();print(MARK+json.dumps([label,done,total]),file=sys.stderr,flush=True)
    return hook
def relay(stream,hook):
    """Show progress lines coming from the NAS; return the other lines."""
    other=[]
    for raw in stream:
        line=raw.decode(errors='replace') if isinstance(raw,bytes) else raw
        if line.startswith(MARK):
            try:hook(*json.loads(line[len(MARK):]))
            except (ValueError,TypeError):pass
        else:other.append(line)
    return other
def step(command):
    target=PART_OF.get(command,command)
    return next((n for n,s in enumerate(STEPS,1) if s[0]==target),None)
def banner(command,work=None):
    n=step(command)
    # Later rounds, such as going back to LincOS, reuse the verify commands: do not describe the first round again.
    if n is None or (work and command.startswith('verify-') and completed(work)[command]):return
    _,title,what,cut,minutes=STEPS[n-1]
    print(f'\nStep {n} of {len(STEPS)}: {title}\n  {what}\n  If power or network is cut: {cut}'+(f'\n  Usual time for the whole step: {minutes} min' if minutes else ''),flush=True)
def completed(work):
    work=Path(work);manifest=work/'backup/manifest.json';offline=manifest.is_file() and 'offline' in json.loads(manifest.read_text())
    has=lambda name:(work/name).is_file()
    return dict(zip([s[0] for s in STEPS],[has('plan.json'),manifest.is_file(),has('build/manifest.json'),has('verified-a.json'),offline,has('verified-stock-roundtrip.json'),has('verified-restore.json'),has('verified-b.json'),has('staged-install.json'),has('verified-debian.json'),has('LOGIN.txt')]))
def checklist(work):
    done=completed(work);print()
    for n,s in enumerate(STEPS,1):print(f"  [{'x' if done[s[0]] else ' '}] {n:2}  {s[1]}")
    print(f'\n{sum(done.values())} of {len(STEPS)} steps have been completed at least once.')
class AptWatch:
    """Turn the output of the OMV installation into short progress messages."""
    def __init__(self,out=None,clock=time.time):self.total=self.ready=0;self.out=out or sys.stdout;self.clock=clock;self.start=self.shown=clock();self.last=''
    def line(self,text):
        words=text.split();now=self.clock();message=None
        if ' newly installed, ' in text and words[0].isdigit():
            self.total=int(words[0])+int(words[2]);self.ready=0
            if self.total:message=f'Installing {self.total} packages'
        elif text.startswith('Need to get '):message='Downloading '+text[12:].split(' of archives')[0].split('/')[0].strip()
        elif text.startswith('Setting up ') and len(words)>3 and words[3].startswith('('):self.ready+=1;self.last=f'{min(self.ready,self.total)} of {self.total} packages configured' if self.total else ''
        elif text.startswith(('Setting up ','Running script ','Creating configuration ')):self.last='Configuring OMV: '+text.strip().rstrip('. ')
        if message:self.last=message
        if message or now-self.shown>=15:self.tick(now)
    def tick(self,now=None):
        now=now or self.clock();self.shown=now
        if self.last:print(f'  [{int(now-self.start)//60:2d}:{int(now-self.start)%60:02d}] {self.last}',file=self.out,flush=True)
def disks_report(text):
    """Summarise smartctl output. Raw counters matter more than SMART's overall PASSED."""
    out=[]
    for block in text.split('DISK ')[1:]:
        lines=block.splitlines();serial=next((l.split(':',1)[1].strip() for l in lines if l.startswith('Serial Number:')),'unknown');values={}
        for l in lines:
            w=l.split()
            if len(w)>=10 and w[0].isdigit() and w[9].isdigit():values[int(w[0])]=int(w[9])
        bad=[f'{values[n]} {name}' for n,name in ((5,'reallocated sectors'),(197,'unreadable sectors waiting'),(198,'uncorrectable sectors')) if values.get(n)]
        if not values:out.append(f'Disk {lines[0]} (serial {serial}): no SMART data');continue
        age=f", {values[9]/8766:.1f} years of use" if 9 in values else ''
        out.append(f"Disk {lines[0]} (serial {serial}){age}: "+('WARNING, '+', '.join(bad)+'. Copy your files elsewhere and plan to replace it.' if bad else 'no bad sectors reported'))
    return out

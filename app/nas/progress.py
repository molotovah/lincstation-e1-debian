"""Progress messages, shared by the app and the programs it runs on the NAS."""
import json,sys,time
MARK='@progress '
SHOW_FROM=300*10**6 # smaller transfers finish before a bar is useful
def size(n):return f'{n/1e9:.1f} GB' if n>=1e9 else f'{n/1e6:.0f} MB'
def duration(seconds):
    return 'less than a minute' if seconds<60 else f'about {round(seconds/60)} min' if seconds<5400 else f'about {seconds/3600:.1f} h'
class Progress:
    """Percentage, speed and remaining time of one long operation."""
    def __init__(self,label,total,clock=time.time):self.label,self.total,self.clock=label,total,clock;self.samples=[(clock(),0)];self.done=0
    def update(self,done):
        now=self.clock();self.done=done
        if now-self.samples[-1][0]>=1:self.samples.append((now,done))
        while len(self.samples)>2 and now-self.samples[0][0]>30:self.samples.pop(0)
    def text(self):
        # Rate over the last 30 seconds: compressed and empty areas run at very different speeds.
        then,before=self.samples[0];now,done=self.samples[-1];rate=(done-before)/(now-then) if now>then else 0
        line=f'{self.label}: {self.done*100//max(self.total,1)}%  ({size(self.done)} of {size(self.total)})'
        return line+(f'  -  {duration((self.total-self.done)/rate)} left' if rate>0 and self.done<self.total else '')
class Reporter:
    """Hook for e1lib.HOOK: show(fraction, text), at most four times per second. measure also receives the exact byte counts."""
    def __init__(self,show,clock=time.time,measure=None):self.show,self.clock,self.measure=show,clock,measure;self.bar=None;self.last=0
    def __call__(self,label,done,total):
        if total<SHOW_FROM:return
        if self.bar is None or self.bar.label!=label or done<self.bar.done:self.bar=Progress(label,total,self.clock);self.last=0
        self.bar.update(done);now=self.clock()
        if done>=total or now-self.last>=.25:
            self.last=now;self.show(done/total,self.bar.text())
            if self.measure:self.measure(label,done,total)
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
class AptWatch:
    """Turn the output of the OMV installation into (fraction, text) messages."""
    def __init__(self,show):self.total=self.ready=0;self.show=show
    def line(self,text):
        words=text.split()
        if ' newly installed, ' in text and words[0].isdigit():
            self.total=int(words[0])+int(words[2]);self.ready=0
            if self.total:self.show(0,f'Installing {self.total} packages')
        elif text.startswith('Need to get '):self.show(0,'Downloading '+text[12:].split(' of archives')[0].split('/')[0].strip())
        elif text.startswith('Setting up ') and len(words)>3 and words[3].startswith('('):
            self.ready+=1
            if self.total:self.show(min(self.ready/self.total,1),f'{min(self.ready,self.total)} of {self.total} packages installed')
        elif text.startswith(('Setting up ','Running script ','Creating configuration ')):self.show(None,'Configuring OpenMediaVault. This takes about 5 minutes.')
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

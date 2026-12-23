"""Times, speeds and overall progress of a task. No window here, so that tests can check the numbers."""
import time
# Minutes measured on the test NAS, for steps that this PC has not done yet.
USUAL={'Reading LincOS':1.5,'Preparing Linux':2,'Starting the recovery system':1.7,'Copying LincOS to this PC':14,'Starting LincOS again':3,'Preparing the safety net':1.3,'Writing Linux to the NAS':2,
    'Installing OpenMediaVault':13,'Checking the backup':1.5,'Writing LincOS to the NAS':14,'Starting LincOS':3,'Finishing':2,'Copying the backup':4,'Saving your settings':.1,'Putting your settings back':3}
MARKS=20 # points kept of the progress curve of a transfer
def clock_text(seconds):
    s=int(max(seconds,0));return f'{s//3600}:{s//60%60:02}:{s%60:02}' if s>=3600 else f'{s//60}:{s%60:02}'
class Tracker:
    def __init__(self,clock=time.monotonic,memory=None):
        self.memory={} if memory is None else memory;self.parts=[];self.clock=clock;self.begin=clock();self.titles=[];self.current=-1;self.starts=[];self.lengths=[];self.highest=0;self.no_transfer()
    def no_transfer(self):self.label=None;self.samples=[];self.speeds=[];self.done=self.total=0
    def skip(self,seconds):
        """Time spent waiting for an answer of the user is not work."""
        self.begin+=seconds;self.samples=[(t+seconds,n) for t,n in self.samples]
        if self.starts:self.starts[-1]+=seconds
    def rest(self):
        """A complete transfer is over, and something else runs now: its speed must not stay on the screen."""
        if self.samples and self.done>=self.total:self.close_part();self.no_transfer()
    def plan(self,titles):self.titles=list(titles);self.current=-1;self.starts=[];self.lengths=[];self.highest=0
    def step(self,number,total,title):
        now=self.clock()
        if len(self.titles)!=total or self.titles[number-1]!=title:self.plan([title] if total==1 else ['']*(number-1)+[title]+['']*(total-number))
        if self.starts:self.lengths.append(now-self.starts[-1]);self.learn()
        self.starts.append(now);self.current=number-1;self.parts=[];self.no_transfer()
    def transfer(self,label,done,total):
        now=self.clock()
        if label!=self.label or done<self.done or total!=self.total:self.close_part();self.no_transfer();self.label,self.total=label,total;self.samples=[(now,done)]
        self.done=done
        if now-self.samples[-1][0]>=1 or done>=total and done>self.samples[-1][1] and now>self.samples[-1][0]:
            self.samples.append((now,done));self.speeds.append((now-self.samples[0][0],self.speed(5)))
    def speed(self,window):
        """Bytes per second over the last seconds."""
        now,done=self.samples[-1];old=self.samples[0]
        for s in reversed(self.samples):
            if now-s[0]>=window:old=s;break
        return (done-old[1])/(now-old[0]) if now>old[0] else 0
    def average(self):return self.speed(float('inf')) if self.samples else 0
    def elapsed(self):return self.clock()-self.begin
    def step_elapsed(self):return self.clock()-self.starts[-1] if self.starts else 0
    def known(self):return bool(self.starts) and self.titles!=['Connecting to the NAS']
    # ---- what earlier runs teach. memory: {step: {'seconds': n, 'parts': [{'label','start','end','curve'}]}}
    def usual(self,i):known=self.memory.get(self.titles[i]);return known['seconds'] if known else USUAL.get(self.titles[i],3)*60
    def close_part(self):
        """Keep the transfer that ends: when it ran in this step, and the share of its time spent at each twentieth of its bytes."""
        if len(self.samples)<2 or not self.starts:return
        begin,end=self.samples[0][0],self.samples[-1][0];first=self.samples[0][1];size=self.samples[-1][1]-first;curve=[];k=0
        for m in range(MARKS+1):
            while self.samples[k][1]-first<size*m/MARKS:k+=1
            curve.append(round((self.samples[k][0]-begin)/(end-begin),4))
        self.parts.append(dict(label=self.label,start=begin-self.starts[-1],end=end-self.starts[-1],curve=curve,whole=self.done>=self.total))
    def learn(self):
        """The running step ended well: remember it, unless its length is absurd (a PC that slept, a step that was nearly done before)."""
        self.close_part();title=self.titles[self.current];seconds=self.step_elapsed();normal=USUAL.get(title)
        if normal and normal*60/6<seconds<normal*60*6 and all(p['whole'] for p in self.parts):self.memory[title]=dict(seconds=round(seconds,1),parts=[dict(label=p['label'],start=round(p['start'],1),end=round(p['end'],1),curve=p['curve']) for p in self.parts])
    def step_left(self):
        """Seconds left in the running step. An overrun keeps a small rest, because the step is visibly not finished."""
        if not self.starts:return 0
        spent=self.step_elapsed();known=self.memory.get(self.titles[self.current]);parts=known['parts'] if known else [];running=bool(self.samples) and self.done<self.total;index=len(self.parts)
        before=parts[index] if running and index<len(parts) and parts[index]['label']==self.label else None
        if running:
            now=self.clock();curve=before['curve'] if before else [m/MARKS for m in range(MARKS+1)]
            def part(done):
                x=done/self.total*MARKS;k=min(int(x),MARKS-1);return curve[k]+(curve[k+1]-curve[k])*(x-k)
            share=part(self.done);measured=share-part(self.samples[0][1]);took=now-self.samples[0][0];expected=before['end']-before['start'] if before else 0
            # The speed of this run counts more and more, and alone after a quarter of the usual time.
            whole=took/measured if measured>0 and took>0 else expected;trust=min(share*4,1) if before else 1;rest=(whole*trust+expected*(1-trust))*(1-share)
            if before:return rest+max(known['seconds']-before['end'],0)
            return max(rest,self.usual(self.current)-spent) if not known else rest
        # Between two transfers: count from the end of the last one that also ran the other time.
        finished=self.parts+([dict(label=self.label,end=self.samples[-1][0]-self.starts[-1])] if self.samples and not running else []);k=len(finished)
        if k and k<=len(parts) and parts[k-1]['label']==finished[-1]['label']:rest=known['seconds']-parts[k-1]['end']-(spent-finished[-1]['end'])
        else:rest=self.usual(self.current)-spent
        return max(rest,spent*.05)
    def left(self):return self.step_left()+sum(self.usual(i) for i in range(self.current+1,len(self.titles)))
    def overall(self):
        """Share of the task that is done, from 0 to 1. It never goes back."""
        if not self.starts:return 0
        spent=self.clock()-self.starts[0];self.highest=max(self.highest,min(spent/max(spent+self.left(),1),.99));return self.highest
    def curve(self,cells):
        """The speeds of the running transfer as at most `cells` points between 0 and 1, and the highest speed."""
        if len(self.speeds)<2:return [],0
        first,last=self.speeds[0][0],self.speeds[-1][0];groups={}
        for at,speed in self.speeds:groups.setdefault(int((at-first)/(last-first)*(cells-1)),[]).append(speed)
        values=[(k/(cells-1),sum(v)/len(v)) for k,v in sorted(groups.items())];peak=max(v for _,v in values)
        return [(x,v/(peak or 1)) for x,v in values],peak

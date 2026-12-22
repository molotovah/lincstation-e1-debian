"""Times, speeds and overall progress of a task. No window here, so that tests can check the numbers."""
import time
# Minutes measured on the test NAS. They only weigh the steps that have not started yet.
USUAL={'Reading LincOS':1,'Preparing Linux':2,'Starting the recovery system':3,'Copying LincOS to this PC':29,'Starting LincOS again':3,'Preparing the safety net':3,'Writing Linux to the NAS':4,
    'Installing OpenMediaVault':15,'Checking the backup':8,'Writing LincOS to the NAS':19,'Starting LincOS':3,'Finishing':2,'Copying the backup':4}
def clock_text(seconds):
    s=int(max(seconds,0));return f'{s//3600}:{s//60%60:02}:{s%60:02}' if s>=3600 else f'{s//60}:{s%60:02}'
class Tracker:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.begin=clock();self.titles=[];self.current=-1;self.starts=[];self.lengths=[];self.highest=0;self.no_transfer()
    def no_transfer(self):self.label=None;self.samples=[];self.speeds=[];self.done=self.total=0
    def plan(self,titles):self.titles=list(titles);self.current=-1;self.starts=[];self.lengths=[];self.highest=0
    def step(self,number,total,title):
        now=self.clock()
        if len(self.titles)!=total or self.titles[number-1]!=title:self.plan([title] if total==1 else ['']*(number-1)+[title]+['']*(total-number))
        if self.starts:self.lengths.append(now-self.starts[-1])
        self.starts.append(now);self.current=number-1;self.no_transfer()
    def transfer(self,label,done,total):
        now=self.clock()
        if label!=self.label or done<self.done or total!=self.total:self.no_transfer();self.label,self.total=label,total;self.samples=[(now,done)]
        self.done=done
        if now-self.samples[-1][0]>=1:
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
    def usual(self,i):return USUAL.get(self.titles[i],3)*60
    def step_left(self):
        """The larger of two estimates: the running transfer at its recent speed, and the usual length of the step."""
        if not self.starts:return 0
        speed=self.speed(60) if self.samples else 0
        return max((self.total-self.done)/speed if speed else 0,self.usual(self.current)-self.step_elapsed(),0)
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

"""LincStation E1 Assistant. Starts the window, or a text version with --cli."""
import argparse,os,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/'nas')]
if getattr(sys,'frozen',False) and os.name!='nt':
    # The finished program carries its own libraries. The browser and file manager that it opens must not use them.
    old=os.environ.pop('LD_LIBRARY_PATH_ORIG',None)
    if old:os.environ['LD_LIBRARY_PATH']=old
    else:os.environ.pop('LD_LIBRARY_PATH',None)
import engine
class Console:
    def __init__(self):self.last=None
    def step(self,number,total,title,note):print(f'\n[{number}/{total}] {title}\n    {note}',flush=True)
    def progress(self,fraction,text):
        import time
        if time.time()-(self.last or 0)>=15:self.last=time.time();print('    '+text,flush=True)
    def ask(self,kind,title,text):
        print(f'\n{title}\n{text}')
        if kind=='erase':return input('Type ERASE to continue: ').strip().upper()=='ERASE'
        return input('Continue? [y/n] ').strip().lower().startswith('y')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cli',choices=['backup','install','restore','copy'],help='run one task as text, without a window')
    p.add_argument('--to',type=Path,help='destination of copy')
    p.add_argument('--folder',type=Path,default=Path.home()/'LincStation-E1',help='private folder for the backup and passwords');p.add_argument('--nas',help='address of the NAS');p.add_argument('--demo',nargs='?',const='ok',choices=['ok','stop','lost'],help='a simulation of the three tasks: no NAS is used');p.add_argument('--self-test',action='store_true',help=argparse.SUPPRESS)
    a=p.parse_args();os.umask(0o077)
    if a.self_test:
        # Run by GitHub on the finished program: every module and data file must be inside.
        import demo,gui,tzlocal;engine.release_info();assert tzlocal.get_localzone_name()
        assert all((engine.NAS/n).is_file() for n in ('device.py','copy_emmc.py','e1lib.py','progress.py','finish_omv.py','omv_settings.py'));import report;engine.remote.new_key('test');
        problems=gui.create(engine,'test',a.folder,show=False)[3];assert not problems,problems;return
    if a.cli=='copy':
        try:print(engine.copy_backup(a.folder,a.to or p.error('copy needs --to'),Console())['text']);return
        except RuntimeError as e:raise SystemExit('Stopped: '+str(e))
    if a.cli:
        import getpass
        address=a.nas or engine.find_nas(a.folder) or input('Address of the NAS: ').strip();password=os.environ.get('LINCOS_PASSWORD') or (getpass.getpass('Console password (empty if already saved): ') if sys.stdin.isatty() else '')
        try:result=engine.run(a.cli,a.folder,address,password,Console())
        except RuntimeError as e:raise SystemExit('\nStopped: '+str(e))
        print('\n'+result['text']);[print(k+': '+v) for k,v in result.get('copy',{}).items()];return
    import gui
    if a.demo:
        import tempfile
        from demo import Demo
        with tempfile.TemporaryDirectory(prefix='LincStation-E1-demo-') as t:code=gui.run(Demo(a.demo),'Simulation, no NAS is used',t)
        raise SystemExit(code)
    raise SystemExit(gui.run(engine,engine.version(),a.folder))
if __name__=='__main__':main()

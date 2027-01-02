"""A simulated LincStation E1: the real device.py works on plain files, with a model of the A/B bootloader.

Cut(n) stops the program at the n-th operation, also in the middle of a partition write."""
import contextlib,gzip,hashlib,io,json,os,re,shutil,struct,sys,tarfile,uuid,zipfile,zlib
from pathlib import Path
from unittest.mock import patch
APP=Path(__file__).resolve().parents[1]/'app';sys.path[:0]=[str(APP),str(APP/'nas')]
import bootimg,device,e1lib,engine,personalise,remote
NAMES=['security','uboot_a','uboot_b','trust_a','trust_b','misc','dtbo_a','dtbo_b','vbmeta_a','vbmeta_b','boot_a','boot_b','backup','cache','metadata','baseparameter','extswap','super','userdata']
CID='ab'*16;BOOT=128*1024;SIZES={11:BOOT,12:BOOT,15:16384,19:9*1024*1024};ROOT=str(uuid.UUID(int=19))
digest=lambda b:hashlib.sha256(b).hexdigest()
class Cut(Exception):pass
def misc(a,b):
    s=bytearray(8192);s[2048:2053]=b'\0AB0\x01';s[2056:2060]=bytes(a);s[2060:2064]=bytes(b);s[2076:2080]=struct.pack('>I',zlib.crc32(s[2048:2076]));return bytes(s)
LOGO,DTBO=b'logo'*100,b'dtbo'*50
def stock_boot(seed):
    data=bootimg.pack(b'android kernel '+seed,b'android ramdisk',bootimg.resource_pack({'rk-kernel.dtb':b'old','logo.bmp':LOGO,'logo_kernel.bmp':LOGO}),DTBO,b'old','stock');return data.ljust(BOOT,b'\0')
def disk(home='b'):
    parts={};table=b'';offset=1<<20;image=bytearray(offset);places={}
    for i,name in enumerate(NAMES,1):
        size=SIZES.get(i,8192);data=misc(*([15,0,1,0],[14,0,1,0])[::1 if home=='a' else -1]) if i==6 else stock_boot(name.encode()) if i in (11,12) else hashlib.sha256(name.encode()).digest()*(size//32)
        if i==19:data=data[:4<<20]+bytes(4<<20)+data[8<<20:]
        table+=uuid.UUID(int=99).bytes_le+uuid.UUID(int=i).bytes_le+struct.pack('<QQQ',offset//512,(offset+size)//512-1,0)+name.encode('utf-16-le').ljust(72,b'\0');parts[i]=data;places[i]=offset;image+=data;offset+=size
    table=table.ljust(128*128,b'\0');header=bytearray(struct.pack('<8sIIIIQQQQ16sQIII',b'EFI PART',0x10000,92,0,0,1,0,34,0,bytes(16),2,128,128,zlib.crc32(table)));header[16:20]=struct.pack('<I',zlib.crc32(header))
    image[512:604]=header;image[1024:1024+len(table)]=table;return image,parts,places
def small_tar(files):
    raw=io.BytesIO()
    with tarfile.open(fileobj=raw,mode='w:gz') as t:
        for name,data in files.items():i=tarfile.TarInfo('./'+name);i.size=len(data);t.addfile(i,io.BytesIO(data))
    return raw.getvalue()
def package(path,version='test'):
    files={'kernel':b'debian kernel','board.dtb':b'debian dtb','ramdisk-base.cpio.gz':gzip.compress(b'BASE'),'rootfs.tar.gz':small_tar({'usr/lib/systemd/systemd':b'x'})}
    for n in ('recovery-init','installed-init','lincstation-readme.md'):files[n]=next((APP.parent/'system').glob('*/'+n)).read_bytes()
    info={'version':version,'kernel':e1lib.KERNEL,'files':{n:{'sha256':digest(d),'bytes':len(d)} for n,d in files.items()}}
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('manifest.json',json.dumps(info))
        for n,d in files.items():z.writestr(n,d)
    return {'version':version,'sha256':digest(path.read_bytes()),'bytes':path.stat().st_size}
class Nas:
    def __init__(self,directory,home='b'):
        self.dir=directory;self.home=home;(directory/'emmc').mkdir(parents=True);self.image,self.stock,self.places=disk(home)
        # The LincOS of each slot, with the names of slot B as in e1lib.FIRMWARES.
        self.firmwares={s:{'boot_b.img':digest(self.stock[e1lib.BOOT[s]]),'uboot_b.img':digest(self.stock[e1lib.UBOOT[s]]),'dtbo_b.img':digest(self.stock[e1lib.DTBO[s]])} for s in 'ab'}
        for i,data in self.stock.items():self.part(i).write_bytes(data)
        self.boots=0;self.events=0;self.cut=None;self.log=[];self.images={};self.boot()
    def part(self,n):return self.dir/'emmc'/f'p{n}'
    def state(self):return {i:self.part(i).read_bytes() for i in self.stock}
    def slots(self):return e1lib.read_ab(self.part(6).read_bytes()[2048:2560])
    def set_slots(self,a,b):e1lib.write_ab(self.part(6),a,b)
    def event(self,name):
        self.events+=1;self.log.append(name)
        if self.events==self.cut:raise Cut(name)
    def boot(self):
        """The bootloader: highest priority that is successful or has tries left; each try is counted."""
        self.tmp=self.dir/f'tmp{self.boots}';self.tmp.mkdir();self.boots+=1
        while True:
            slots=dict(zip('ab',self.slots()));usable=[(s[0],n) for n,s in slots.items() if s[0] and (s[1] or s[2])]
            assert usable,'BRICKED: no bootable slot';name=max(usable)[1]
            if not slots[name][2]:slots[name][1]-=1;self.set_slots(slots['a'],slots['b'])
            self.slot=name;content=self.part({'a':11,'b':12}[name]).read_bytes();kind=self.kind(content)
            if kind=='installed' and self.part(19).read_bytes()[:6]!=b'debian':kind=None
            if kind=='stock' and (self.part(19).read_bytes()!=self.stock[19] or self.part(15).read_bytes()!=self.stock[15]):kind=None
            if kind:break
            assert not slots[name][2],'BRICKED: slot '+name+' is marked successful but does not start'
        self.mode=kind
        if kind=='stock':slots=self.slots();slots['ab'.index(name)][1:3]=[0,1];self.set_slots(*slots)
        if kind=='installed':self.set_slots([15,0,1,0],[14,*self.slots()[1][1:]])
    def kind(self,content):
        if content==self.stock[e1lib.BOOT[self.home]]:return 'stock'
        if content in (self.stock[11],self.stock[12]):return None # The older LincOS: its system files were replaced by the update.
        head=content[:2048]
        try:bootimg.unpack(content);complete=content in self.written
        except ValueError:complete=False
        return None if not complete else 'recovery' if b' ro panic=15' in head else 'installed'
    written=();settings=None;internet=dict(dns='192.0.2.254',online=True);finish_code=0;refuse=False;flaps=0;worn=None # number of a partition that does not keep what is written
    def probe(self):
        a,b=self.slots();return dict(stock=self.mode=='stock',device='/dev/mmcblk0',emmc_cid=CID,emmc_size=len(self.image),root_size=SIZES[19],root_partuuid=ROOT,factory_mac='02:00:00:00:00:01',boot_id='boot'+str(self.boots),cmdline='androidboot.slot_suffix=_'+self.slot,slot_a=a,slot_b=b)
    # ---- commands
    def local(self,p):
        p=str(p);m=re.fullmatch(r'/dev/mmcblk0p(\d+)',p)
        return self.part(int(m[1])) if m else self.tmp/p[5:] if re.fullmatch('/tmp/[^/]+',p) else p
    def device(self,args,stdin):
        nas=self;real_open=open;real_sha=e1lib.sha;real_padded=e1lib.padded_image;real_ab=e1lib.write_ab
        def run(*a,**k):
            if a[0]=='blockdev':return str(os.stat(nas.local(a[2])).st_size)
            if a[0]=='blkid':return json.loads(nas.request)['plan']['root_uuid']
            raise AssertionError(a)
        def write_ab(path,a,b):nas.event('slots');real_ab(nas.local(path),a,b)
        def write_image(path,image,record):
            data=real_padded(nas.local(image));assert digest(data)==record['padded_sha256'];nas.written=(*nas.written,data);target=nas.local(path);old=target.read_bytes()
            target.write_bytes(data[:4096]+old[4096:]);nas.event('half image');target.write_bytes(data)
        def process(cmd,**k):
            if cmd[0]=='mkfs.ext4':nas.event('mkfs');nas.settings=None;nas.part(19).write_bytes(b'garbage!'*(SIZES[19]//8));shutil.rmtree(nas.dir/'mnt',ignore_errors=True);(nas.dir/'mnt').mkdir()
            elif cmd[0]=='tar':
                with tarfile.open(nas.local(cmd[cmd.index('-xzf')+1])) as t:t.extractall(nas.dir/'mnt',filter='tar')
            elif cmd[0]=='e2fsck':nas.part(19).write_bytes(b'debian!!'*(SIZES[19]//8))
            else:assert cmd[0] in ('mount','umount','date'),cmd
        def ioctl(f,request,arg):offset,length=struct.unpack('=QQ',arg);os.pwrite(f.fileno(),bytes(length),offset)
        def verify(request):
            assert nas.mode==request['mode'] and nas.slot==request['slot'] and request['previous_boot_id']!='boot'+str(nas.boots);print(json.dumps(nas.probe()))
        class P(type(Path())):
            def __new__(cls,*a):return Path(nas.dir/'mnt') if a==('/mnt/debian',) else Path(*a)
        out,err=io.StringIO(),io.StringIO();self.request=stdin.split(b'\n')[0]
        with contextlib.ExitStack() as s:
            for target,name,value in [(device,'probe',nas.probe),(device,'Path',P),(device,'run',run),(device,'sha',lambda p:real_sha(nas.local(p))),(device,'write_ab',write_ab),(device,'write_image',write_image),(device.subprocess,'run',process),(device.fcntl,'ioctl',ioctl),(device.os,'sync',lambda:None),
                (device,'require_recovery',lambda p,plan,slot=None:e1lib.require(not p['stock'] and nas.mode=='recovery' and (not slot or nas.slot==slot),'Expected RAM recovery'))]:s.enter_context(patch.object(target,name,value))
            s.enter_context(patch.object(device,'open',lambda p,*a,**k:real_open(nas.local(p),*a,**k),create=True));s.enter_context(contextlib.redirect_stdout(out));s.enter_context(patch.object(sys,'stdin',io.TextIOWrapper(io.BytesIO(stdin))))
            request=json.loads(self.request)
            if args:
                device.restore_partition();n=request['partition']
                if n==self.worn:d=bytearray(self.part(n).read_bytes());d[len(d)//2]^=1;self.part(n).write_bytes(d)
            elif request['action']=='verify':verify(request)
            else:device.operate()
        return out.getvalue().encode()
    def command(self,command,stdin):
        if m:=re.fullmatch(r'cat > (\S+)',command):Path(self.local(m[1]) if m[1].count('/')==2 else self.dir/'finish').write_bytes(stdin);return b'',''
        if command.startswith('python3 /tmp/device.py'):return self.device(command.split()[2:],stdin),''
        if m:=re.fullmatch(r'(dd if=|sha256sum )/dev/block/(?:by-name/)?(\w+)( bs=4M status=none)?',command):
            data=self.part(NAMES.index(m[2])+1).read_bytes() if m[2] in NAMES else m[2].encode()*100;return (data if m[1]=='dd if=' else digest(data).encode()+b'  -\n'),''
        if '/dev/mmcblk0' in command and 'copy_emmc.py' in command:
            assert self.mode=='recovery';data=bytearray(self.image)
            for i,o in self.places.items():p=self.part(i).read_bytes();data[o:o+len(p)]=p
            import copy_emmc,tempfile
            with tempfile.NamedTemporaryFile() as disk:disk.write(data);disk.flush();out=io.BytesIO();result=copy_emmc.copy(disk.name,len(data),out,lambda *a:None);return out.getvalue(),json.dumps(result)
        if command=='lincstation-update-kernel --recovery':assert self.mode=='installed';self.set_slots([14,0,1,0],[15,0,1,0]);return b'',''
        if 'reboot' in command:self.boot();return b'',''
        if m:=re.search(r'omv_settings.py (save|load)',command):
            assert self.mode=='installed'
            if m[1]=='save':return json.dumps(self.settings and dict(emmc_cid=CID,config=self.settings,plugins=[])).encode(),'log'
            if self.refuse:return json.dumps(dict(ok=False,reason='test')).encode(),'log'
            self.settings=json.loads(stdin)['config'];return b'{"ok": true}','log'
        if command=='python3 /tmp/netcheck.py':return json.dumps(self.internet).encode()+b'\n',''
        if 'finish_omv.py' in command:self.finish_feed=json.loads(stdin)
        if 'finish_omv.py' in command:self.settings=self.settings or 'new'
        if 'finish_omv.py' in command:assert self.mode=='installed';return b'Setting up openmediavault\n',''
        if command.startswith(('umask','sfdisk','python3 -c','for d in')):return b'',''
        raise AssertionError(command)
class Session:
    nas=None
    def __init__(self,host,mode,private,expected):self.boot=self.nas.boots;e1lib.require(mode==self.nas.mode,'wrong port')
    def close(self):pass
    def run(self,command,feed=None,out=None,hook=None,check=True):
        if self.nas.boots!=self.boot:raise EOFError
        if self.nas.flaps and self.nas.mode=='stock' and command.startswith(self.nas.flap_at):self.nas.flaps-=1;raise OSError('Socket is closed')
        stdin=feed if isinstance(feed,bytes) else b''.join(feed or []);self.nas.event(command[:40]);data,text=self.nas.command(command,stdin)
        if out:out(data);data=b''
        return self.nas.finish_code if 'python3 -u' in command else 0,data,text
    def put(self,data,dest):self.run('cat > '+dest,feed=data)
class Ui:
    def __init__(self,**answers):self.answers=answers;self.asked=[];self.steps=[];self.maps=[]
    def step(self,*a):self.steps.append(a)
    def progress(self,*a):pass
    def nas(self,state):self.maps.append(state)
    def ask(self,kind,title,text):self.asked.append(title);return self.answers.get(kind,True)
@contextlib.contextmanager
def world(directory,home='b'):
    """Everything patched: yields (nas, run) where run(task, **answers) behaves like the app."""
    directory=Path(directory);directory.mkdir(exist_ok=True);folder=directory/'folder';folder.mkdir();real_nas=Nas(directory/'nas',home);info=package(folder/'e1-images-test.zip');Session.nas=real_nas
    def run(task,**answers):
        ui=Ui(**answers);job=engine.Job(folder,'192.0.2.1','secret',ui);result=getattr(job,task)();return result,ui
    with contextlib.ExitStack() as s:
        clock=[0.0]
        class Time:
            time=staticmethod(lambda:clock[0]);strftime=staticmethod(lambda f:f'{real_nas.events}')
            @staticmethod
            def sleep(n):clock[0]+=n
        for target,name,value in [(e1lib,'BOOT_SIZE',BOOT),(device,'BOOT_SIZE',BOOT),(personalise,'STOCK_PARTS',{'recovery_dtbo':digest(DTBO),'logo.bmp':digest(LOGO),'logo_kernel.bmp':digest(LOGO)}),(engine,'detect',lambda h:real_nas.mode),(engine,'time',Time),(engine,'release_info',lambda:info),
            (remote,'Session',Session),(remote,'open_lincos',lambda host,password,run_id,public:('ssh-ed25519 KEY','192.0.2.1/24','192.0.2.254')),(engine,'FREE',0)]:s.enter_context(patch.object(target,name,value))
        s.enter_context(patch.dict(e1lib.FIRMWARES,{'test-'+s:f for s,f in real_nas.firmwares.items()}));yield real_nas,run,folder

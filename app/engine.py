"""The three tasks: back up LincOS, install OpenMediaVault, go back to LincOS.

Nothing relies on remembered progress. Each run looks at what the NAS is running now and continues from there:
  stock      LincOS, started from boot slot A or B: each system update of LincOS changes the slot
  recovery   our Linux system running in memory only, from slot A or B; no disk is in use, so the eMMC can be copied or written
  installed  Debian with OpenMediaVault, started from slot A, with recovery in slot B
With LincOS in B, recovery goes to A, then also to B, then Debian to A. With LincOS in A, recovery goes to B and stays there, then Debian to A.
Every write to the NAS goes through nas/device.py, which checks the device, the images and the slots again."""
import concurrent.futures,gzip,hashlib,json,os,re,secrets,shlex,shutil,socket,sys,time,urllib.request,uuid,zipfile
from pathlib import Path
import e1lib,remote
from e1lib import BOOT,identify_firmware,read_ab,report,require,save,sha,stock_hashes,stock_slot
from personalise import personalise
from report import record
from progress import AptWatch,Reporter,disks_report
from stockimage import frames,open_full,read_gpt,region_sha,verify_full
NAS=Path(__file__).resolve().parent/'nas'
REPO='https://github.com/molotovah/lincstation-e1-debian'
CRITICAL=['security','uboot_a','uboot_b','trust_a','trust_b','misc','dtbo_a','dtbo_b','vbmeta_a','vbmeta_b','boot_a','boot_b','backup','baseparameter']
STATIC=[2,3,4,5,7,8,9,10] # U-Boot, trust, DTBO and vbmeta: never written by this project
MODES={'stock':'LincOS','recovery':'the recovery system','installed':'OpenMediaVault'}
FREE=30*10**9
# What each write puts in which boot slot, for the picture of the NAS. s: the slot of LincOS, o: the other one.
PUTS={'first-recovery':('o','recovery'),'stage-b':('b','recovery'),'recovery-a':('a','recovery'),'install':('a','installed'),'restore-boot':('s','stock'),'finish-restore':('o','stock')}
LOCK=47653 # port held while a task runs
UNPLUG='''The NAS has not come back yet. It sometimes hangs when it restarts.

1. Unplug the power cable of the NAS. The front button is not enough.
2. Wait 10 seconds.
3. Plug the cable in again and switch the NAS on.
4. Click Retry.

This is safe.'''
def detect(host):
    for port,mode in ((2223,'recovery'),(50080,'stock'),(29922,'stock'),(22,'installed')):
        if remote.port_open(host,port):return mode
def local_networks():
    found=set()
    try:found.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:pass
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        try:s.connect(('192.0.2.1',9));found.add(s.getsockname()[0]) # Sends nothing; tells which address is used.
        except OSError:pass
    return {ip.rsplit('.',1)[0] for ip in found if re.match(r'(10|192\.168|172\.(1[6-9]|2\d|3[01]))\.',ip)}
def scan(tell=lambda state:None):
    """Addresses that answer on the LincOS web port. tell hears how far the search is."""
    nets=sorted(local_networks());hosts=[f'{net}.{n}' for net in nets for n in range(1,255)];found=[]
    with concurrent.futures.ThreadPoolExecutor(64) as pool:
        for done,(host,ok) in enumerate(zip(hosts,pool.map(lambda h:remote.port_open(h,50080,1),hosts)),1):
            if ok:found.append(host)
            tell(dict(net=host.rsplit('.',1)[0],done=done,total=len(hosts)))
    return found
def find_nas(folder,tell=lambda state:None):
    """The address of the NAS, or ''. tell also hears which system runs on it."""
    try:
        ip=json.loads((Path(folder)/'plan.json').read_text())['nas_ip'];mode=detect(ip)
        if mode:tell(dict(system=mode));return ip
    except (OSError,ValueError,KeyError):pass
    found=scan(tell)
    if found:tell(dict(system='stock'))
    return found[0] if found else ''
def release_info():
    f=Path(__file__).resolve().parent/'release.json'
    require(f.is_file(),'This copy of the assistant was not built by GitHub. Download it from '+REPO+'/releases');return json.loads(f.read_text())
def version():
    try:return release_info()['version']
    except RuntimeError:return '(development)'
def run(task,folder,address,password,ui):
    Path(folder).mkdir(parents=True,exist_ok=True);return record(folder,task,version(),ui,lambda ui:perform(task,folder,address,password,ui),(password,address))
def perform(task,folder,address,password,ui):
    # One assistant at a time on this PC.
    with socket.socket() as lock:
        try:lock.bind(('127.0.0.1',LOCK))
        except OSError:raise RuntimeError('The assistant is already running in another window.')
        folder=Path(folder);job=Job(folder,address,password,ui)
        e1lib.HOOK=Reporter(ui.progress,measure=getattr(ui,'measure',None))
        try:return getattr(job,task)()
        except OSError as e:
            raise RuntimeError('This PC has no space left. Free some space, then try again.' if e.errno==28 else 'Connection or file problem: '+str(e)) from e
        except (EOFError,remote.paramiko.SSHException) as e:raise RuntimeError('The connection to the NAS was lost.') from e
        finally:e1lib.HOOK=None;job.close()
def has_backup(folder):return (Path(folder)/'backup/emmc-full-offline.img.gz').is_file() and (Path(folder)/'plan.json').is_file()
SETTINGS='omv-settings.json'
def last_copy(folder):
    """Date of the last checked copy of the present backup, or None."""
    try:
        note=json.loads((Path(folder)/'second-copy.json').read_text(encoding='utf-8'));return note['date'] if note['backup']==sha(Path(folder)/'backup/manifest.json') else None
    except (OSError,ValueError,KeyError):return None
def copy_backup(folder,destination,ui):return record(folder,'copy',version(),ui,lambda ui:copy_files(folder,destination,ui),(destination,))
def copy_files(folder,destination,ui):
    """Copy what a restore needs to a USB disk, a network share or a synchronised cloud folder, then read it again.

    A folder already copied there is brought up to date; nothing is deleted."""
    folder=Path(folder).resolve();destination=Path(destination);require(has_backup(folder),'There is no complete LincOS backup in this folder yet.')
    target=destination if destination.name.startswith('LincStation-E1') else destination/('LincStation-E1-copy');place=target.resolve()
    require(place!=folder and folder not in place.parents and place not in folder.parents,'Choose a place outside the backup folder.')
    if (target/'plan.json').is_file():require(json.loads((target/'plan.json').read_text(encoding='utf-8'))['emmc_cid']==json.loads((folder/'plan.json').read_text(encoding='utf-8'))['emmc_cid'],'That place already contains the backup of another NAS. Choose another one.')
    # The Linux download, unfinished files and replaced backups are not needed to go back to LincOS.
    skip=lambda f:f.name.startswith('e1-images-') or f.name in ('second-copy.json','operation.lock') or any(p.endswith('.partial') or '-old-' in p for p in f.relative_to(folder).parts)
    files=[f for f in sorted(folder.rglob('*')) if f.is_file() and not skip(f)];total=sum(f.stat().st_size for f in files);done=0;hook=Reporter(ui.progress,measure=getattr(ui,'measure',None))
    try:
        ui.step(1,1,'Copying the backup','To: '+str(target));target.mkdir(parents=True,exist_ok=True)
        for f in files:
            copy=target/f.relative_to(folder);copy.parent.mkdir(parents=True,exist_ok=True);partial=copy.with_name(copy.name+'.partial');before=hashlib.sha256();after=hashlib.sha256()
            with f.open('rb') as a,partial.open('wb') as b:
                while data:=a.read(4<<20):b.write(data);before.update(data);done+=len(data);hook('Copying and checking',done,2*total)
                b.flush();os.fsync(b.fileno())
            with partial.open('rb') as b:
                while data:=b.read(4<<20):after.update(data);done+=len(data);hook('Copying and checking',done,2*total)
            require(before.digest()==after.digest(),'The copy is damaged: '+f.name+'. Try another disk or place.');partial.replace(copy)
    except OSError as e:raise RuntimeError('There is not enough space there. Choose another place.' if e.errno==28 else 'Could not write to '+str(target)+': '+(e.strerror or str(e))) from e
    save(folder/'second-copy.json',{'date':time.strftime('%Y-%m-%d'),'place':str(target),'backup':sha(folder/'backup/manifest.json')})
    return dict(text='The copy is complete and checked:\n'+str(target)+'\n\nIt contains your passwords: keep it private. For a cloud folder, wait until your cloud program has finished sending it.')
class Job:
    def __init__(self,folder,address,password,ui):
        self.folder,self.host,self.password,self.ui=folder,address,password,ui;self.session=None;self.mode=None;self.probe=None;self.holds={};self.main=None;self.next=None
        self.backups=folder/'backup';self.images=folder/'build'
    # ---- files in the private folder
    def read(self,name):return json.loads((self.folder/name).read_text(encoding='utf-8'))
    @property
    def plan(self):return self.read('plan.json')
    @property
    def manifest(self):return self.read('build/manifest.json')
    @property
    def record(self):return self.read('backup/manifest.json') if (self.backups/'manifest.json').is_file() else {}
    def private(self,name,text):
        f=self.folder/name;f.write_text(text,encoding='utf-8',newline='\n');f.chmod(0o600)
    def owner_key(self):
        if not (self.folder/'owner-key').is_file():
            private,public=remote.new_key('lincstation-owner');self.private('owner-key.pub',public+'\n');self.private('owner-key',private)
        return (self.folder/'owner-key').read_text(),(self.folder/'owner-key.pub').read_text().strip()
    def server_key(self,mode):
        if (self.images/'hosts.json').is_file() and mode!='stock':return self.read('build/hosts.json')[mode]
        f=self.folder/(mode+'-known_hosts');require(f.is_file(),'This folder does not belong to the system now on the NAS. Choose the folder used for the installation.')
        return ' '.join(f.read_text().split()[1:3])
    def full(self):
        """The verified copy of the whole eMMC. The folder may have moved since it was made."""
        found=self.record.get('offline')
        if not found:return None
        local=self.backups/re.split(r'[\\/]',found['file'])[-1]
        return dict(found,file=str(local) if local.is_file() else found['file'])
    # ---- picture of the NAS: what the two boot slots and the internal memory hold
    def look_inside(self):
        """Find out what the slot that is not running holds. The running one is known."""
        running=self.slot;other='b' if running=='a' else 'a';self.holds={running:self.mode,other:'unknown'};self.main={'stock':'stock','installed':'installed'}.get(self.mode)
        if (self.folder/'plan.json').is_file() and self.record.get('critical'):
            found=self.hashes(BOOT[other])[BOOT[other]];known={self.record['critical']['boot_'+other+'.img']['sha256']:'stock'}
            if (self.images/'manifest.json').is_file():m=self.manifest;known.update({m[k]['padded_sha256']:k for k in ('recovery','installed') if k in m})
            self.holds[other]=known.get(found,'unknown')
        elif self.mode=='stock':self.holds[other]='stock'
        if self.mode=='recovery' and self.holds[other]=='stock' and (other=='b' or self.probe['slot_a']!=[0,0,0,0]):self.main='stock'
        self.show()
    def show(self,busy='',power='on'):
        draw=getattr(self.ui,'nas',None)
        if not draw or not self.probe:return
        sizes={}
        if (self.images/'manifest.json').is_file():sizes={k:self.manifest[k].get('bytes',0) for k in ('recovery','installed') if k in self.manifest}
        slot=lambda s:dict(holds=self.holds.get(s,'unknown'),running=power=='on' and s==self.slot,next=s==self.next,busy=busy==s,used=sizes.get(self.holds.get(s),0),size=e1lib.BOOT_SIZE)
        draw(dict(a=slot('a'),b=slot('b'),main=self.main or 'unknown',mainBusy=busy=='main',size=self.probe['root_size'],power=power))
    # ---- connection
    def close(self):
        if self.session:self.session.close();self.session=None
    def open(self,mode):
        self.close();private,public=self.owner_key()
        if mode=='stock':
            known=self.folder/'console-password.txt';password=self.password or (known.read_text().strip() if known.is_file() else '')
            require(password,'Type the Console password shown by LincOS.')
            run_id=self.plan['run_id'] if (self.folder/'plan.json').is_file() else uuid.uuid4().hex[:12]
            key,self.network,self.gateway=remote.open_lincos(self.host,password,run_id,public);self.run_id=run_id
            self.private('console-password.txt',password+'\n');self.private('stock-known_hosts',f"[{self.host}]:{remote.PORTS['stock']} {key}\n");time.sleep(1)
        self.session=remote.Session(self.host,mode,private,self.server_key(mode));self.mode=mode
        for name in ('e1lib.py','progress.py','device.py'):self.session.put((NAS/name).read_bytes(),'/tmp/'+name)
        self.probe=self.device('probe')
        if (self.folder/'plan.json').is_file():require(self.probe['emmc_cid']==self.plan['emmc_cid'],'This folder belongs to another NAS. Choose another folder.')
    def device(self,action,**request):
        if action not in ('probe','identify'):request['plan']=self.plan
        output=self.session.run('python3 /tmp/device.py',feed=json.dumps(dict(request,action=action)).encode(),hook=e1lib.HOOK)[1]
        return json.loads(output.splitlines()[-1])
    def write(self,action,**request):
        slot,system=PUTS.get(action,('',''));slot={'s':self.home,'o':self.other}.get(slot,slot)
        if action=='install':self.main='installed'
        self.show('main' if action=='install' else slot);result=self.device(action,manifest=self.manifest,backup=self.record,**request)
        if slot:self.holds[slot]=system
        self.next=None if action=='finish-restore' else slot or self.home;self.show();return result
    def hashes(self,*numbers):return {int(k):v for k,v in self.device('hash-partitions',partitions=list(numbers)).items()}
    @property
    def slot(self):return re.search(r'androidboot\.slot_suffix=_([ab])',self.probe['cmdline']).group(1)
    @property
    def home(self):return stock_slot(self.plan) # the slot of LincOS
    @property
    def other(self):return 'b' if self.home=='a' else 'a'
    def lincos_intact(self):
        """In the recovery system: is LincOS still complete? With LincOS in A, the installation marks A unusable before it erases LincOS."""
        return self.slot==self.other and (self.home=='b' or self.probe['slot_a']!=[0,0,0,0]) and self.hashes(BOOT[self.home])[BOOT[self.home]]==self.record['critical']['boot_'+self.home+'.img']['sha256']
    def start(self):
        self.ui.step(1,1,'Connecting to the NAS','');mode=detect(self.host)
        require(mode,'The NAS does not answer at '+self.host+'. Check that it is switched on, and check the address.')
        self.open(mode);log=getattr(self.ui,'log',None)
        self.look_inside()
        if log:log.write('  The NAS runs '+MODES[mode]+', slot '+self.slot+(', backup of '+str(self.plan['firmware']) if (self.folder/'plan.json').is_file() else ''))
        return mode
    def restart(self,expected,slot=None):
        """Restart the NAS and wait until the expected system answers."""
        old,source=self.probe['boot_id'],self.mode
        command={'stock':'chroot /proc/1/root /system/bin/reboot','recovery':'/bin/busybox reboot -f','installed':'systemctl reboot'}[source]
        self.next=slot or self.home;self.ui.progress(None,'Restarting the NAS');self.show(power='restarting')
        try:self.session.run(command,check=False)
        except (RuntimeError,OSError,EOFError,remote.paramiko.SSHException):pass # The connection ends with the restart.
        self.close();time.sleep(15);begin=time.time();deadline=begin+300;problem=None
        while True:
            if time.time()>deadline:
                require(self.ui.ask('retry','The NAS has not come back',UNPLUG),'The NAS did not come back.'+(' '+str(problem) if problem else ''));deadline=time.time()+300
            self.ui.progress(None,f'Waiting for the NAS ({int(time.time()-begin)} s). This usually takes 1 to 3 minutes.')
            mode=detect(self.host)
            if not mode and expected=='stock' and time.time()-begin>120:
                # LincOS may ask the internet box for another address. The device identity is checked after the connection.
                found=scan()
                if found:self.host=found[0];mode='stock'
            if mode:
                try:self.open(mode)
                except (OSError,EOFError,RuntimeError,remote.paramiko.SSHException) as e:problem=e;self.close()
                else:
                    if self.probe['boot_id']!=old:self.next=None;self.show();break
            time.sleep(5)
        require(mode==expected and (slot is None or self.slot==slot),'The NAS started '+MODES[mode]+' instead of '+MODES[expected]+'. This is its safety net: nothing is lost.')
        if expected!='stock':
            for attempt in range(12):
                try:self.device('verify',mode=expected,slot=slot,previous_boot_id=old);return
                except RuntimeError:
                    if attempt==11:raise
                    time.sleep(10)
    # ---- running the phases
    def phases(self,items):
        items=[i for i in items if i]
        if hasattr(self.ui,'plan'):self.ui.plan([i[0] for i in items])
        for number,(title,note,action) in enumerate(items,1):self.ui.step(number,len(items),title,note);action()
    def set_aside(self,*names):
        stamp=time.strftime('%Y%m%d-%H%M%S')
        for name in names:
            if (self.folder/name).exists():(self.folder/name).rename(self.folder/(name+'-old-'+stamp))
    def prepare_stock(self):
        """Read the identity of the NAS. Refuses unknown LincOS versions."""
        found=self.device('identify');slot=found['stock_slot'];firmware=identify_firmware(found['hashes'],slot)
        require(found['slot_'+slot][2]==1,'LincOS did not start normally. Restart the NAS, wait 5 minutes, then try again.')
        if (self.folder/'plan.json').is_file():
            if self.plan['firmware']==firmware and self.home==slot:return
            self.set_aside('plan.json','backup','build') # LincOS was updated: the old backup no longer matches.
        require(self.gateway,'The NAS has no internet access through its network cable.')
        import tzlocal
        ip,prefix=self.network.split('/')
        self.private('plan.json',json.dumps(dict(nas_ip=ip,prefix=int(prefix),gateway=self.gateway,dns=self.gateway,timezone=tzlocal.get_localzone_name(),user='nas',run_id=self.run_id,emmc_cid=found['emmc_cid'],factory_mac=found['factory_mac'],root_uuid=str(uuid.uuid4()),
            firmware=firmware,stock_slot=slot,emmc_size=found['emmc_size'],root_partition_partuuid=found['root_partuuid'],root_partition_size=found['root_size'],root_partition_number=19,root_label='debian-root'),indent=2)+'\n')
    def check_internet(self):
        """Before anything is erased: the new system downloads OpenMediaVault by itself, so the NAS needs a DNS server that answers."""
        plan=self.plan;self.ui.progress(None,'Checking the internet access of the NAS');self.session.put((NAS/'netcheck.py').read_bytes(),'/tmp/netcheck.py')
        code,out,_=self.session.run('python3 /tmp/netcheck.py',feed=json.dumps(dict(servers=[plan['dns'],plan['gateway']])).encode(),check=False)
        found=json.loads(out.splitlines()[-1]) if code==0 else dict(dns=None,online=False);log=getattr(self.ui,'log',None)
        if log:log.write('  Internet access: '+('yes' if found['online'] else 'no')+', DNS server: '+('none' if not found['dns'] else 'internet box' if found['dns']==plan['gateway'] else 'another one'))
        save(self.folder/'internet.json',found) # not in plan.json: the images made from that plan must match it exactly
        if not found['online']:
            why='The NAS cannot open the download page of OpenMediaVault' if found['dns'] else 'The NAS cannot find internet addresses: no DNS server answers'
            require(self.ui.ask('yesno','Continue without internet access?',why+'. The installation needs it, and would stop after LincOS is erased.\n\nCheck that your internet box, your ad blocker or your firewall does not block the NAS. We advise No.'),'The NAS has no internet access. Nothing was erased.')
    # ---- phases
    def copy_critical(self):
        require(shutil.disk_usage(self.folder).free>=FREE,'This PC needs at least 30 GB of free space.')
        if self.record:return
        partial=self.folder/'backup.partial';shutil.rmtree(partial,ignore_errors=True);partial.mkdir();records={}
        names=CRITICAL+['mmcblk2boot0','mmcblk2boot1']
        for number,name in enumerate(names):
            self.ui.progress(number/len(names),f'Part {number+1} of {len(names)}');dev='/dev/block/by-name/'+name if name in CRITICAL else '/dev/block/'+name;target=partial/(name+'.img')
            with target.open('wb') as f:self.session.run('dd if='+dev+' bs=4M status=none',out=f.write)
            digest=self.session.run('sha256sum '+dev)[1].split()[0].decode();require(sha(target)==digest,'The copy differs from the NAS: '+name);records[target.name]={'sha256':digest,'bytes':target.stat().st_size}
        require(identify_firmware({k:v['sha256'] for k,v in records.items()},self.home)==self.plan['firmware'],'LincOS changed during the copy.')
        require(b'rdinit=/init' not in (partial/('boot_'+self.other+'.img')).read_bytes()[:2048],'The NAS was already changed by this assistant. Choose the folder used the first time.')
        with (partial/'partition-table.txt').open('wb') as f:self.session.run('sfdisk --dump /dev/block/mmcblk2',out=f.write)
        save(partial/'manifest.json',dict(emmc_cid=self.plan['emmc_cid'],critical=records));partial.rename(self.backups)
    def package(self,version=None):
        """The Linux images made together with this app, downloaded once and checked."""
        info=release_info();target=self.folder/('e1-images-'+(version or info['version'])+'.zip')
        if version and version!=info['version']:require(target.is_file(),'This installation was started with version '+version+' of the assistant. Use that version to finish it.');return target
        if target.is_file() and sha(target)==info['sha256']:return target
        partial=target.with_suffix('.partial');done=0
        with urllib.request.urlopen(REPO+'/releases/download/'+info['version']+'/e1-images.zip',timeout=60) as source,partial.open('wb') as f:
            while data:=source.read(1<<20):f.write(data);done+=len(data);report('Downloading Linux',done,info['bytes'])
        require(sha(partial)==info['sha256'],'The download is damaged. Try again.');partial.replace(target);return target
    def make_images(self):
        version=release_info()['version']
        if self.images.is_dir():
            old=self.manifest;current=old.get('version')==version and 'overlay' in old and old['root_uuid']==self.plan['root_uuid']
            # Keep the images already written to the NAS by an interrupted run.
            if 'overlay' in old and (current or self.hashes(BOOT[self.other])[BOOT[self.other]]==old['recovery']['padded_sha256']):return
        self.verify_critical();package=self.package();partial=self.folder/'build.partial';shutil.rmtree(partial,ignore_errors=True)
        hosts=personalise(package,self.plan,self.backups,partial,self.owner_key()[1],lambda text:self.ui.progress(None,text));save(partial/'hosts.json',hosts)
        self.set_aside('build');partial.rename(self.images)
    def verify_critical(self):
        record=self.record;require(record.get('emmc_cid')==self.plan['emmc_cid'],'The backup does not belong to this NAS.')
        for name,item in record['critical'].items():require(sha(self.backups/name)==item['sha256'],'Damaged backup file: '+name)
        for name,expected in stock_hashes(self.plan).items():require(record['critical'][name]['sha256']==expected,'Unexpected backup file: '+name)
    def send_image(self,name='recovery.img'):self.session.put((self.images/name).read_bytes(),'/tmp/e1-'+name)
    def start_recovery(self):self.verify_critical();self.send_image();self.write('first-recovery');self.restart('recovery',self.other)
    def copy_all(self):
        """Copy the whole eMMC while no disk is in use, then read the file again and compare."""
        plan,record=self.plan,self.record;self.verify_critical();require(self.lincos_intact(),'LincOS is no longer complete on the NAS.')
        self.session.put((NAS/'copy_emmc.py').read_bytes(),'/tmp/copy_emmc.py')
        final=self.backups/'emmc-full-offline.img.gz';partial=self.backups/'emmc-full-offline.partial'
        with partial.open('wb') as f:
            errors=self.session.run(f"python3 /tmp/copy_emmc.py /dev/mmcblk0 {plan['emmc_size']}",out=f.write,hook=e1lib.HOOK)[2];f.flush();os.fsync(f.fileno())
        source=json.loads(errors.splitlines()[-1]);h=hashlib.sha256();n=0
        with gzip.open(partial,'rb') as f:
            while b:=f.read(8388608):h.update(b);n+=len(b);report('Checking the copy',n,plan['emmc_size'])
        require(n==plan['emmc_size']==source['bytes'] and h.hexdigest()==source['sha256'],'The copy is damaged. Try again.')
        full=dict(verified=True,file=str(final),raw=False,raw_bytes=n,raw_sha256=h.hexdigest(),compressed_sha256=sha(partial))
        with gzip.open(partial,'rb') as f:
            for n,(name,offset,size,_) in sorted(read_gpt(f).items()):
                # The recovery system uses misc and the other boot slot now. Everything else must still be LincOS.
                if name in CRITICAL and name not in ('misc','boot_'+self.other):require(region_sha(f,offset,size)==record['critical'][name+'.img']['sha256'],'The copy differs from LincOS: '+name)
        partial.replace(final);record['offline']=full;save(self.backups/'manifest.json',record)
    def leave_recovery(self):self.write('return-stock');self.restart('stock');self.original_slots()
    def original_slots(self):
        """LincOS restarts its network while it finishes its start, which can cut the connection: connect again and repeat."""
        deadline=time.time()+300
        while True:
            try:return self.put_slots_back()
            except (OSError,EOFError,remote.paramiko.SSHException,remote.Lost) as e:
                if time.time()>deadline or getattr(e,'filename',None) or getattr(e,'errno',None)==28:raise # A problem with a file of this PC is not a lost connection.
            while True:
                self.ui.progress(None,'LincOS is finishing its start');time.sleep(10)
                try:self.open('stock');break
                except (OSError,EOFError,RuntimeError,remote.paramiko.SSHException):
                    if time.time()>deadline:raise
    def put_slots_back(self):
        """LincOS runs again: put the original image of the other boot slot back."""
        for attempt in range(20):
            self.probe=self.device('probe')
            if self.probe['slot_'+self.home][2]==1:break
            self.ui.progress(None,'LincOS is finishing its start');time.sleep(15)
        self.verify_critical();other=self.other;name='boot_'+other+'.img'
        if self.probe['slot_'+other]!=[0,0,0,0] and self.hashes(BOOT[other])[BOOT[other]]==self.record['critical'][name]['sha256']:return
        self.session.put((self.backups/name).read_bytes(),'/tmp/e1-boot-'+other+'.img')
        with (self.backups/'misc.img').open('rb') as f:f.seek(2048);slots=read_ab(f.read(512))
        self.write('finish-restore',slots=slots)
    def read_backup(self):self.verify_critical();verify_full(self.full())
    def second_recovery(self):self.verify_critical();verify_full(self.full());self.send_image();self.write('stage-b');self.restart('recovery','b')
    def write_linux(self):
        manifest=self.manifest;[(self.folder/n).unlink(missing_ok=True) for n in ('LOGIN.txt','omv-settings-done.json')]
        with zipfile.ZipFile(self.package(manifest['version'])) as z,z.open('rootfs.tar.gz') as f:
            def parts():
                done=0
                while data:=f.read(1<<20):done+=len(data);report('Sending Linux to the NAS',done,manifest['rootfs']['bytes']);yield data
            self.session.run('cat > /tmp/e1-rootfs.tar.gz',feed=parts())
        self.send_image('installed.img');self.send_image('overlay.tar.gz');self.ui.progress(None,'Writing Linux. This takes about a minute.')
        self.write('install',erase_cid=self.plan['emmc_cid'],epoch=int(time.time()));self.restart('installed','a')
    def install_omv(self):
        plan=self.plan
        if not (self.folder/'credentials.json').is_file():
            letters='abcdefghijkmnopqrstuvwxyz23456789';word=lambda n:''.join(secrets.choice(letters) for _ in range(n))
            save(self.folder/'credentials.json',dict(console=word(10),admin='-'.join(word(5) for _ in range(4))))
        secret=json.dumps(self.read('credentials.json')).encode();where='/tmp/e1-finish-'+plan['run_id'];self.session.run('umask 077; mkdir -p '+where)
        for name in ('finish_omv.py','e1lib.py','netcheck.py'):self.session.put((NAS/name).read_bytes(),where+'/'+name)
        watch=AptWatch(self.ui.progress);rest=b''
        with (self.folder/'install.log').open('ab') as log:
            def lines(data):
                nonlocal rest
                log.write(data);log.flush();*full,rest=(rest+data).split(b'\n')
                for line in full:watch.line(line.decode(errors='replace'))
            code=self.session.run('python3 -u '+where+'/finish_omv.py 2>&1',feed=json.dumps(dict(self.read('credentials.json'),dns=self.read('internet.json')['dns'] if (self.folder/'internet.json').is_file() else None)).encode(),out=lines,check=False)[0]
        require(code!=3,'The NAS has no internet access: no DNS server answers. Check that your internet box, your ad blocker or your firewall does not block the NAS. Then choose the same task again.') # NO_INTERNET in finish_omv.py
        require(code==0,'OpenMediaVault could not be installed. The end of install.log, in your backup folder, says why.')
        # Log in from the NAS itself, so that the password does not cross the network.
        check="""import json,sys,urllib.request
c=json.load(sys.stdin);body=json.dumps({'service':'Session','method':'login','params':{'username':'admin','password':c['admin']}}).encode()
r=json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1/rpc.php',body,{'Content-Type':'application/json'}),timeout=20))
if r.get('error') or (r.get('response') or {}).get('status')!='authenticated':raise RuntimeError('OpenMediaVault refused its new password')
"""
        self.session.run('python3 -c '+shlex.quote(check),feed=secret);c=self.read('credentials.json')
        self.private('LOGIN.txt',f"OpenMediaVault on your LincStation E1\n\nAddress:  http://{plan['nas_ip']}/\nOr:       http://lincstation.local/ (easier, works on most PCs)\nUser:     admin\nPassword: {c['admin']}\n\nConsole and SSH user: {plan['user']}\nPassword: {c['console']}\nSSH key:  {self.folder/'owner-key'}\n")
    # ---- the settings of OpenMediaVault
    def settings_tool(self,action,feed=None):
        where='/tmp/e1-settings-'+self.plan['run_id'];self.session.run('umask 077; mkdir -p '+where)
        for name in ('omv_settings.py','finish_omv.py','e1lib.py','netcheck.py'):self.session.put((NAS/name).read_bytes(),where+'/'+name)
        code,out,errors=self.session.run('python3 '+where+'/omv_settings.py '+action,feed=feed,check=False)
        with (self.folder/'install.log').open('a',encoding='utf-8') as log:log.write(errors+'\n')
        require(code==0,(errors.splitlines() or ['The NAS reported an error.'])[-1]);return json.loads(out.splitlines()[-1])
    def save_settings(self):
        try:
            found=self.settings_tool('save')
            if found is None:return # OpenMediaVault was not completely installed.
            require(found['emmc_cid']==self.plan['emmc_cid'] and found['config'],'The copy is not complete.')
        except (RuntimeError,ValueError,KeyError,IndexError) as e:
            require(self.ui.ask('yesno','The settings could not be saved','Reason: '+str(e)+'\n\nGo back to LincOS without a copy of the OpenMediaVault settings?'),'Nothing was erased. You cancelled.');return
        text=json.dumps(dict(found,date=time.strftime('%Y-%m-%d')),indent=1)+'\n';self.private(SETTINGS+'.partial',text)
        require(json.loads((self.folder/(SETTINGS+'.partial')).read_text(encoding='utf-8'))['config']==found['config'],'The settings were not written correctly on this PC.')
        self.set_aside(SETTINGS);(self.folder/(SETTINGS+'.partial')).rename(self.folder/SETTINGS)
    def want_settings(self):
        """Ask once for each installation."""
        if not (self.folder/SETTINGS).is_file():return False
        found=self.read(SETTINGS);text='The assistant saved the settings of OpenMediaVault on '+found['date']+'.\n\nPut them back after the installation? This covers shared folders, users with their passwords, network and scheduled tasks. It does not cover plugins and files that you changed by hand.'
        if found.get('plugins'):text+='\n\nPlugins to install again yourself: '+', '.join(found['plugins'])
        return self.ui.ask('yesno','Put your settings back?',text)
    def load_settings(self):
        self.ui.progress(None,'OpenMediaVault applies your settings');result=self.settings_tool('load',(self.folder/SETTINGS).read_bytes())
        log=getattr(self.ui,'log',None)
        if log:log.write('  Settings: '+json.dumps(result))
        if result['ok']:
            self.settings_note='Your OpenMediaVault settings are back.';self.settings_done('restored')
            if result.get('failed'):self.settings_note+=' These parts could not be applied, check them in OpenMediaVault: '+', '.join(result['failed'])+'.'
        else:self.settings_note='Your settings could NOT be put back: '+result['reason']+'. OpenMediaVault has its default settings. Your copy is still in the backup folder: choose the same task again to retry.'
    settings_note=''
    def settings_done(self,answer):save(self.folder/'omv-settings-done.json',dict(answer=answer))
    def select_recovery(self):self.session.run('lincstation-update-kernel --recovery');self.restart('recovery','b')
    def recovery_in_a(self):self.verify_critical();verify_full(self.full());self.send_image();self.write('recovery-a');self.restart('recovery','a')
    def check_backup(self):
        plan,record,full=self.plan,self.record,self.full();self.verify_critical();verify_full(full);self.restored={}
        with open_full(full) as f:
            parts=read_gpt(f);require(parts[15][0]=='metadata' and parts[19][0]=='userdata' and parts[19][2]==plan['root_partition_size'] and parts[19][3]==plan['root_partition_partuuid'],'The backup has another layout.')
            for n in (15,19):self.restored[n]=dict(offset=parts[n][1],bytes=parts[n][2],sha256=region_sha(f,*parts[n][1:3]))
        for n,value in self.hashes(*STATIC).items():require(value==record['critical'][parts[n][0]+'.img']['sha256'],'A part of the NAS that this assistant never writes has changed: '+parts[n][0])
    def write_lincos(self):
        plan=self.plan;self.main='stock';self.show('main')
        with open_full(self.full()) as f:
            for n,part in sorted(self.restored.items()):
                def feed():
                    yield json.dumps(dict(plan=plan,partition=n,bytes=part['bytes'],sha256=part['sha256'],erase_cid=plan['emmc_cid'])).encode()+b'\n';sent=0
                    for frame in frames(f,part['offset'],part['bytes']):yield frame;sent=min(sent+4194304,part['bytes']);report('Writing LincOS',sent,part['bytes'])
                output=self.session.run('python3 /tmp/device.py restore-partition',feed=feed(),hook=e1lib.HOOK)[1];done=json.loads(output);require(done['complete'] and done['bytes']==part['bytes'],'LincOS was not written completely. Try again.')
        self.session.put((self.backups/('boot_'+self.home+'.img')).read_bytes(),'/tmp/e1-boot-'+self.home+'.img');self.write('restore-boot',restored={str(n):v['sha256'] for n,v in self.restored.items()})
    def start_lincos(self):self.restart('stock');self.original_slots()
    # ---- tasks
    COPY=('Copying LincOS to this PC','This is the longest part. You can leave the PC, but do not switch it off.')
    def backup_phases(self):
        return [('Reading LincOS','Copying the start-up parts of the NAS.',self.copy_critical),('Preparing Linux','Downloading and adapting Linux for your NAS.',self.make_images),('Starting the recovery system','The NAS restarts. LincOS stays in place.',self.start_recovery)]
    def backup(self):
        mode=self.start();require(mode!='installed','LincOS is no longer on this NAS, so it cannot be backed up.')
        back=('Starting LincOS again','The NAS restarts and gets its original settings back.',self.leave_recovery);copy=(*self.COPY,self.copy_all)
        if mode=='stock':
            self.prepare_stock()
            if self.full():
                if not self.ui.ask('yesno','A backup already exists','Make a new backup? The old one is kept too.'):return self.saved()
                self.original_slots();self.set_aside('backup','build')
            self.phases(self.backup_phases()+[copy,back])
        else:
            require(self.slot=='a' if self.home=='b' else self.lincos_intact(),'LincOS is no longer complete on this NAS. Choose "Go back to LincOS".')
            self.phases([None if self.full() else copy,back])
        return self.saved()
    def saved(self):return dict(text='LincOS is saved on this PC and runs on your NAS as before.\n\nWe advise a second copy of the backup, on a USB disk, a network share or in the cloud.')
    def install(self):
        mode=self.start();fresh=False;finished=mode=='installed' and (self.folder/'LOGIN.txt').is_file()
        if mode=='stock':
            self.prepare_stock()
            if self.full():
                fresh=not self.ui.ask('yesno','A backup already exists','Use the backup you already have?\n\nChoose No if you changed LincOS settings since then: the assistant makes a new one and keeps the old one.')
        if mode!='installed':
            self.check_internet()
            text='The assistant replaces LincOS with OpenMediaVault.\n\nThis erases LincOS, its settings, its apps, and files kept in the internal memory of the NAS. '
            text+='The assistant does not write to your hard disks, but OpenMediaVault may not be able to read them. Copy important files elsewhere first.\n\nA checked copy of LincOS on this PC lets you go back. Restoring worked on the test NAS, but it is not rehearsed on yours.'
            require(self.ui.ask('erase','Replace LincOS?',text),'Nothing was erased. You cancelled the installation.')
        wanted=not (finished and (self.folder/'omv-settings-done.json').is_file()) and self.want_settings()
        if fresh:self.original_slots();self.set_aside('backup','build')
        copy=None if self.full() else (*self.COPY,self.copy_all)
        last=[('Writing Linux to the NAS','LincOS is erased now. The backup stays on this PC.',self.write_linux),('Installing OpenMediaVault','Downloading and setting up the NAS software.',self.install_omv)]
        second=('Preparing the safety net','The recovery system stays on the NAS, in case Linux does not start.',self.second_recovery)
        # With LincOS in A, the first recovery system is already in B, its final place.
        if self.home=='a':second=('Checking the backup','Reading the whole backup and comparing it. Nothing is erased yet.',self.read_backup)
        if mode=='stock':todo=self.backup_phases()+[copy,second]+last
        elif mode=='installed':todo=[] if finished else last[1:]
        elif self.slot=='a' or (self.home=='a' and self.lincos_intact()):
            # Without a full copy, only an untouched LincOS may be copied: copy_all checks that.
            todo=[copy,second]+last
        else:require(self.full(),'No backup of LincOS in this folder. Choose the folder used the first time.');todo=last
        if wanted:todo=todo+[('Putting your settings back','Shared folders, users and network.',self.load_settings)]
        self.phases(todo)
        if not wanted and not (self.folder/'omv-settings-done.json').is_file():self.settings_done('new')
        c=self.read('credentials.json');ip=self.plan['nas_ip'];text='OpenMediaVault is ready. Log in with the user and password below. They are also in LOGIN.txt, in your backup folder.\n\nEasy address: http://lincstation.local/'
        disks=self.session.run('for d in /dev/sd?; do [ -b $d ] && { echo "DISK $d"; smartctl -i -A $d; }; done',check=False)[1].decode(errors='replace');lines=disks_report(disks)
        if self.settings_note:text+='\n\n'+self.settings_note
        if lines:text+='\n\nHealth of your disks:\n'+'\n'.join(lines)
        text+='\n\nWe advise a second copy of the backup, on a USB disk, a network share or in the cloud.'
        text+='\n\nOpenMediaVault now watches the health of your disks and installs security updates by itself.' if lines else '';return dict(text=text,copy={'User':'admin','Password':c['admin']},open=('Open OpenMediaVault','http://'+ip+'/'))
    def restore(self):
        require(self.full(),'No complete LincOS backup in this folder:\n'+str(self.folder)+'\n\nUse "Change folder" on the first page to choose the folder that contains it.')
        mode=self.start();back=('Starting LincOS','The NAS restarts and gets its original settings back.',self.start_lincos)
        write=[('Checking the backup','Reading the whole backup and comparing it. Nothing is erased yet.',self.check_backup),('Writing LincOS to the NAS','OpenMediaVault is erased now. Do not switch anything off.',self.write_lincos),back]
        if mode=='stock':self.phases([('Finishing','LincOS is already running. Checking its original settings.',self.original_slots)])
        elif mode=='recovery' and self.lincos_intact():
            self.phases([(back[0],back[1],self.leave_recovery)]) # LincOS was not erased yet, or is already written back.
        else:
            require(self.ui.ask('erase','Go back to LincOS?','The assistant puts LincOS back as it was on the day of the backup.\n\nThis erases OpenMediaVault and files kept in the internal memory of the NAS. A copy of the OpenMediaVault settings is saved on this PC first. The assistant does not write to your hard disks.'),'Nothing was erased. You cancelled.')
            keep=('Saving your settings','Copying the OpenMediaVault settings to this PC.',self.save_settings) if mode=='installed' else None
            first=('Starting the recovery system','The NAS restarts.',self.select_recovery) if mode=='installed' else None
            second=('Preparing the safety net','The NAS restarts once more.',self.recovery_in_a) if self.home=='b' and (mode=='installed' or self.slot=='b') else None
            self.phases([keep,first,second]+write)
        return dict(text='LincOS is back on your NAS, as it was on the day of the backup.',open=('Open LincOS','http://'+self.host+':50080/'))

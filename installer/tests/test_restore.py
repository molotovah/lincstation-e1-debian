"""Backup and restore tests on a fake eMMC. A fake `ssh` runs the real device.py against plain files."""
import contextlib,hashlib,importlib.util,io,json,os,struct,sys,tempfile,unittest,uuid,zlib
from pathlib import Path
from unittest.mock import patch
BASE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(BASE))
import e1lib as lib
import stockimage
NAMES=['security','uboot_a','uboot_b','trust_a','trust_b','misc','dtbo_a','dtbo_b','vbmeta_a','vbmeta_b','boot_a','boot_b','backup','cache','metadata','baseparameter','extswap','super','userdata']
CID='ab'*16;BOOT=8192;SIZES={11:BOOT,12:BOOT,15:16384,19:9*1024*1024}
FAKE_SSH='''#!{python}
import fcntl,io,json,os,re,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,{base!r});D=Path({dir!r});cfg=json.loads((D/'fake.json').read_text())
import e1lib,device
command=sys.argv[-1];(D/'log').open('a').write(command.split('\\n')[0][:80]+'\\n')
def local(p):return str(D/'emmc'/p.rsplit('/',1)[1]) if p.startswith('/dev/') else str(D/'tmp'/p[5:]) if re.fullmatch('/tmp/[^/]+',p) else p
if command.startswith('cat > '):Path(local(command[6:])).write_bytes(sys.stdin.buffer.read());sys.exit()
if not command.startswith('python3 /tmp/device.py'):sys.exit('unexpected: '+command)
e1lib.BOOT_SIZE={boot};e1lib.FIRMWARES['test']=cfg['firmware'];real_open=open
def fake_run(*a,**k):
    if a[:2]==('blockdev','--getsize64'):return str(os.stat(local(a[2])).st_size)
    raise RuntimeError(a)
def ioctl(f,request,arg):
    if request!=0x127f:raise RuntimeError('ioctl')
    offset,length=struct.unpack('=QQ',arg);os.pwrite(f.fileno(),bytes(length),offset)
real_sha=e1lib.sha;fake_open=lambda p,*a,**k:real_open(local(str(p)),*a,**k)
for m in (e1lib,device):
    m.run=fake_run;m.sha=lambda p:real_sha(local(str(p)));m.open=fake_open
real_padded=e1lib.padded_image
e1lib.padded_image=lambda p:real_padded(local(str(p)));device.fcntl.ioctl=ioctl
def probe():
    with real_open(D/'emmc/mmcblk0p6','rb') as f:f.seek(2048);a,b=e1lib.read_ab(f.read(512))
    return dict(cfg['probe'],slot_a=a,slot_b=b)
device.probe=probe;device.require_recovery=lambda p,plan,slot=None:e1lib.require(not p['stock'] and (not slot or '_suffix=_'+slot in p['cmdline']),'Expected RAM recovery')
sys.argv=['device.py']+command.split()[2:]
if cfg.get('cut') and 'restore-partition' in command:sys.stdin=io.TextIOWrapper(io.BytesIO(sys.stdin.buffer.read(cfg['cut'])))
device.restore_partition() if sys.argv[1:]==['restore-partition'] else device.operate()
'''
def misc(a,b):
    s=bytearray(8192);s[2048:2053]=b'\0AB0\x01';s[2056:2060]=bytes(a);s[2060:2064]=bytes(b);s[2076:2080]=struct.pack('>I',zlib.crc32(s[2048:2076]));return bytes(s)
def android(seed):
    b=bytearray(hashlib.sha256(seed).digest()*(BOOT//32));b[:8]=b'ANDROID!';struct.pack_into('<I',b,40,2);return bytes(b)
def disk():
    """A small GPT image shaped like the E1 eMMC."""
    parts=[];offset=1<<20;table=b''
    for i,name in enumerate(NAMES,1):
        size=SIZES.get(i,8192);data=misc([14,0,1,0],[15,0,1,0]) if i==6 else android(name.encode()) if i in (11,12) else hashlib.sha256(name.encode()).digest()*(size//32)
        if i==19:data=data[:4<<20]+bytes(4<<20)+data[8<<20:] # one zero chunk in the middle
        parts.append((i,offset,data));guid=uuid.UUID(int=i)
        table+=uuid.UUID(int=99).bytes_le+guid.bytes_le+struct.pack('<QQQ',offset//512,(offset+size)//512-1,0)+name.encode('utf-16-le').ljust(72,b'\0');offset+=size
    table=table.ljust(128*128,b'\0');header=bytearray(struct.pack('<8sIIIIQQQQ16sQIII',b'EFI PART',0x10000,92,0,0,1,0,34,0,bytes(16),2,128,128,zlib.crc32(table)))
    header[16:20]=struct.pack('<I',zlib.crc32(header));image=bytearray(offset);image[512:604]=header;image[1024:1024+len(table)]=table
    for _,o,data in parts:image[o:o+len(data)]=data
    return bytes(image),{i:data for i,_,data in parts}
class Restore(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=d=Path(t.name);self.work=w=d/'work'
        for p in (w/'backup',w/'build',d/'emmc',d/'tmp',d/'bin'):p.mkdir(parents=True)
        image,self.parts=disk();digest=lambda b:hashlib.sha256(b).hexdigest();self.image=image
        self.recovery=android(b'recovery');record=dict(sha256=digest(self.recovery),bytes=BOOT,padded_sha256=digest(self.recovery))
        firmware={'boot_b.img':digest(self.parts[12]),'uboot_b.img':digest(self.parts[3]),'dtbo_b.img':digest(self.parts[8])}
        plan=dict(emmc_cid=CID,firmware='test',emmc_size=len(image),root_partition_size=SIZES[19],root_partition_partuuid=str(uuid.UUID(int=19)),root_uuid='r')
        critical={}
        for i,name in enumerate(NAMES,1):
            if name in ('cache','metadata','extswap','super','userdata'):continue
            (w/'backup'/(name+'.img')).write_bytes(self.parts[i]);critical[name+'.img']=dict(sha256=digest(self.parts[i]),bytes=len(self.parts[i]))
        (w/'backup/off.img').write_bytes(image);full=dict(verified=True,file=str(w/'backup/off.img'),raw=True,raw_bytes=len(image),raw_sha256=digest(image))
        lib.save(w/'backup/manifest.json',dict(emmc_cid=CID,critical=critical,full=full,offline=full))
        lib.save(w/'config.json',dict(nas_ip='192.0.2.1'));lib.save(w/'plan.json',plan);lib.save(w/'build/manifest.json',dict(recovery=record,installed={}));lib.save(w/'verified-a.json',dict(boot_id='boot1'))
        # Current NAS state: recovery in A and B, Debian in userdata, changed metadata.
        for i,data in self.parts.items():
            state={6:misc([15,0,1,0],[14,0,1,0]),11:self.recovery,12:self.recovery,15:b'x'*SIZES[15],19:b'debian!!'*(SIZES[19]//8)}.get(i,data)
            (d/'emmc'/('mmcblk0p'+str(i))).write_bytes(state)
        self.fake=dict(firmware=firmware,probe=dict(stock=False,device='/dev/mmcblk0',emmc_cid=CID,emmc_size=len(image),root_size=SIZES[19],root_partuuid=str(uuid.UUID(int=19)),boot_id='boot1',cmdline='androidboot.slot_suffix=_a'))
        self.configure();ssh=d/'bin/ssh';ssh.write_text(FAKE_SSH.format(python=sys.executable,base=str(BASE),dir=str(d),boot=BOOT));ssh.chmod(0o755)
        for p in (patch.dict(lib.FIRMWARES,{'test':firmware}),patch.dict(os.environ,{'PATH':str(d/'bin')+':'+os.environ['PATH']})):p.start();self.addCleanup(p.stop)
        spec=importlib.util.spec_from_file_location('migrate',BASE/'e1-migrate.py');self.cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.cli)
    def configure(self,**probe):self.fake['probe'].update(probe);(self.dir/'fake.json').write_text(json.dumps(self.fake))
    def run_cli(self,*args):
        with patch.object(sys,'argv',['e1-migrate.py','--work',str(self.work),*args]),contextlib.redirect_stdout(io.StringIO()) as out:self.cli.main()
        return out.getvalue()
    def emmc(self):return {i:(self.dir/'emmc'/('mmcblk0p'+str(i))).read_bytes() for i in self.parts}
    def slots(self):return lib.read_ab(self.emmc()[6][2048:2560])
    def refused(self,message,*args):
        before=self.emmc()
        with self.assertRaisesRegex(RuntimeError,message):self.run_cli(*args)
        self.assertEqual(before,self.emmc())
    WRITE=('restore-stock','--write','--erase-emmc-userdata',CID)
    def test_full_restore(self):
        before=self.emmc();self.run_cli('restore-stock','--dry-run');self.assertEqual(before,self.emmc())
        self.run_cli(*self.WRITE);after=self.emmc()
        for i in (12,15,19):self.assertEqual(after[i],self.parts[i],i)
        self.assertEqual(after[11],self.recovery);self.assertEqual(self.slots(),([14,0,1,0],[15,2,0,0]))
        for i in set(self.parts)-{6,11,12,15,19}:self.assertEqual(after[i],before[i],i)
    def test_write_needs_dry_run_and_cid(self):
        self.refused('--dry-run first',*self.WRITE);self.run_cli('restore-stock','--dry-run')
        self.refused('Erase CID','restore-stock','--write');self.refused('Choose','restore-stock')
    def test_wrong_nas_or_slot_refused(self):
        self.run_cli('restore-stock','--dry-run')
        self.configure(boot_id='boot2');self.refused('Boot changed',*self.WRITE)
        self.configure(boot_id='boot1',cmdline='androidboot.slot_suffix=_b')
        with self.assertRaises(RuntimeError):self.run_cli(*self.WRITE)
        self.assertEqual(self.emmc()[19][:8],b'debian!!')
    def test_changed_backup_refused(self):
        self.run_cli('restore-stock','--dry-run');f=self.work/'backup/off.img';b=bytearray(f.read_bytes());b[-1]^=1;f.write_bytes(b)
        self.refused('Full backup changed',*self.WRITE)
    def test_changed_static_partition_refused(self):
        (self.dir/'emmc/mmcblk0p2').write_bytes(b'?'*8192);self.refused('never writes has changed: uboot_a','restore-stock','--dry-run')
    def test_interrupted_restore_keeps_recovery_and_can_repeat(self):
        self.run_cli('restore-stock','--dry-run');self.fake['cut']=5000;self.configure();slots=self.slots()
        with self.assertRaisesRegex(RuntimeError,'Recovery A is still selected'):self.run_cli(*self.WRITE)
        self.assertEqual(self.slots(),slots);self.assertEqual(self.emmc()[12],self.recovery)
        del self.fake['cut'];self.configure();self.run_cli(*self.WRITE);self.assertEqual(self.emmc()[19],self.parts[19])
    def test_replacing_stock_b_needs_a_proven_restore(self):
        (self.work/'verified-stock-roundtrip.json').write_text('{}');(self.dir/'emmc/mmcblk0p12').write_bytes(self.parts[12])
        self.refused('Prove the way back first','stage-b','--write')
        (self.work/'verified-restore.json').write_text('{}');(self.work/'build/recovery.img').write_bytes(self.recovery)
        self.run_cli('stage-b','--write');self.assertEqual(self.emmc()[12],self.recovery);self.assertEqual(self.slots(),([14,0,1,0],[15,2,0,0]))
    def test_recovery_a_from_installed_debian(self):
        (self.dir/'emmc/mmcblk0p11').write_bytes(android(b'debian'));(self.work/'build/recovery.img').write_bytes(self.recovery)
        lib.save(self.work/'verified-b.json',dict(boot_id='boot1'));self.configure(cmdline='androidboot.slot_suffix=_b')
        self.run_cli('recovery-a','--write');self.assertEqual(self.emmc()[11],self.recovery);self.assertEqual(self.slots(),([15,2,0,0],[14,0,1,0]))
    def test_verify_and_finish_restore(self):
        self.run_cli('restore-stock','--dry-run');self.run_cli(*self.WRITE)
        self.configure(stock=True,boot_id='boot2',cmdline='androidboot.slot_suffix=_b');self.refused('not marked its slot','verify-restore')
        (self.dir/'emmc/mmcblk0p6').write_bytes(misc([14,0,1,0],[15,0,1,0]));self.run_cli('verify-restore');self.run_cli('finish-restore','--write')
        self.assertEqual(self.emmc()[11],self.parts[11]);self.assertEqual(self.emmc()[6],self.parts[6])
class Lincos(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location('root_lincos',BASE/'root-lincos.py');self.m=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.m)
    def test_setup_script_survives_the_terminal(self):
        import base64,subprocess
        script=self.m.setup_script(dict(run_id='abc',stock_port=443,nas_ip='192.0.2.1'),'ssh-ed25519 AAAA me@pc');lines=self.m.typed_lines(script,'t')
        self.assertLess(max(map(len,lines)),1000);self.assertEqual(base64.b64decode(''.join(l.split()[1] for l in lines if l.startswith(' echo '))).decode(),script)
        self.assertNotIn('E1KEY',''.join(lines));subprocess.run(['sh','-n'],input=script,text=True,check=True);self.assertIn('PasswordAuthentication no',script)
    def test_password_is_asked_unless_askpass_is_given(self):
        base=dict(lincos_port=29922,lincos_user='lincos',nas_ip='192.0.2.1');_,ask=self.m.ssh_command(Path('/w'),base)
        self.assertNotIn('SSH_ASKPASS_REQUIRE',set(_)-set(os.environ));self.assertIn('StrictHostKeyChecking=accept-new',ask);self.assertIn('UserKnownHostsFile=/w/lincos-known_hosts',ask)
        env,auto=self.m.ssh_command(Path('/w'),dict(base,lincos_askpass='/p'));self.assertEqual(env['SSH_ASKPASS'],'/p')
    def test_host_key_required(self):
        self.assertEqual(self.m.host_key('x\r\nE1KEY ssh-ed25519 AAAA+/= E1END\r\n'),'ssh-ed25519 AAAA+/=')
        with self.assertRaisesRegex(RuntimeError,'bootstrap failed'):self.m.host_key('Permission denied')
class Firmware(unittest.TestCase):
    def test_known_and_unknown(self):
        for name,hashes in lib.FIRMWARES.items():self.assertEqual(lib.identify_firmware(hashes),name)
        with self.assertRaisesRegex(RuntimeError,'Unsupported'):lib.identify_firmware(dict(lib.STOCK,**{'uboot_b.img':'0'}))
if __name__=='__main__':unittest.main()

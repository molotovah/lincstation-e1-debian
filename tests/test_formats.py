"""Formats, guards and personalised images. These tests also run on Windows."""
import gzip,hashlib,io,json,os,stat,struct,subprocess,sys,tarfile,tempfile,unittest,zlib
from pathlib import Path
from unittest.mock import patch
APP=Path(__file__).resolve().parents[1]/'app';sys.path[:0]=[str(APP),str(APP/'nas')]
import bootimg,e1lib as lib,personalise,progress,remote,tracker
def cpio_entries(data):
    i=0;entries={}
    while True:
        assert data[i:i+6]==b'070701',i;f=[int(data[i+6+n*8:i+14+n*8],16) for n in range(13)];name=data[i+110:i+109+f[11]].decode();p=(i+113+f[11])&~3
        if name=='TRAILER!!!':return entries
        entries[name]=(f[1],data[p:p+f[6]],f[9:11]);i=(p+f[6]+3)&~3
class Formats(unittest.TestCase):
    def setUp(self):t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def sector(self):
        b=bytearray(512);b[:5]=b'\0AB0\x01';b[12:16]=bytes([15,0,1,0]);b[28:32]=struct.pack('>I',zlib.crc32(b[:28]));b[32:]=os.urandom(480);return bytes(b)
    def test_watch_disks(self):
        import finish_omv
        calls=[];state=dict(getList=dict(data=[dict(uuid='u',devicefile='/dev/disk/by-id/a',canonicaldevicefile='/dev/sda',monitor=False),dict(uuid='v',devicefile='/dev/disk/by-id/b',canonicaldevicefile='/dev/sdb',monitor=True)]),getScheduleList=dict(data=[dict(devicefile='/dev/sdb')]),getSettings=dict(enable=False,interval=1800,powermode='never',tempdiff=0,tempmax=0))
        def call(service,method,params):calls.append((method,params));return state.get(method)
        self.assertEqual(finish_omv.watch_disks(call),1);written={m:p for m,p in calls if m.startswith(('set','apply'))}
        self.assertEqual((written['setDeviceSettings']['devicefile'],written['setScheduledTest']['devicefile'],written['setSettings']['enable'],written['applyChanges']['modules']),('/dev/disk/by-id/a','/dev/disk/by-id/a',True,['smartmontools']))
    def test_wifi_module(self):
        images=APP.parent/'images';module=(images/'e1_sdio_1v8.ko').read_bytes();self.assertEqual(hashlib.sha256(module).hexdigest(),lib.WIFI_SHA)
        self.assertIn(b'vermagic='+lib.KERNEL.encode()+b' ',module)
        units=[p.name for p in (images/'templates').iterdir() if p.name.startswith(('lincstation-wifi','lincstation-disks')) and p.suffix in ('.service','.timer')];self.assertEqual(len(units),4)
        for script in (images/'build.py',APP.parent/'sources/wifi/install.sh'):
            text=script.read_text(encoding='utf-8')
            for unit in units:self.assertIn(unit,text)
    def test_leds_service(self):
        images=APP.parent/'images';text=(images/'build.py').read_text(encoding='utf-8')
        for name in ('lincstation-leds','lincstation-leds.service'):self.assertIn("'"+name+"'" if '.' in name else 'templates/'+name,text)
        for setting in ('AllowSuspend=no','AllowHibernation=no'):self.assertIn(setting,text)
        compile((images/'templates/lincstation-leds').read_text(encoding='utf-8'),'lincstation-leds','exec')
    def test_cable_before_wifi(self):
        import finish_omv
        for script in (APP.parent/'images/build.py',APP.parent/'sources/wifi/install.sh'):
            text=script.read_text(encoding='utf-8')
            for name in ('lincstation-net','lincstation-net.service','lincstation-net.conf'):self.assertIn(name,text)
        smb={'extraoptions':''};self.assertTrue(finish_omv.one_connection(smb));self.assertEqual(smb['extraoptions'],'server multi channel support = no')
        self.assertFalse(finish_omv.one_connection(smb))
        smb={'extraoptions':'workgroup = HOME\n'};finish_omv.one_connection(smb);self.assertEqual(smb['extraoptions'],'workgroup = HOME\nserver multi channel support = no')
    def test_settings_keep_the_cable_address(self):
        import omv_settings;make=lambda *i:'<config><system><network><interfaces>'+''.join(f'<interface><devicename>{n}</devicename><address>{a}</address></interface>' for n,a in i)+'</interfaces></network><fstab><mntent><fsname>/dev/disk/by-uuid/none</fsname></mntent></fstab></system><modules><!-- none --></modules></config>'
        text=omv_settings.merge(make(('eth0','old'),('wlan0','wifi')),make(('eth0','new')));self.assertNotIn('old',text);self.assertIn('<!-- none -->',text);self.assertLess(text.index('new'),text.index('wifi'));self.assertEqual(omv_settings.missing_disks(text),['/dev/disk/by-uuid/none'])
        with self.assertRaises(RuntimeError):omv_settings.merge('<config/>',make(('eth0','new')))
    def test_tracker(self):
        now=[0.0];t=tracker.Tracker(lambda:now[0]);t.plan(['Reading LincOS','Copying LincOS to this PC','Starting LincOS again']);t.step(1,3,'Reading LincOS');now[0]=60
        t.step(2,3,'Copying LincOS to this PC');self.assertEqual(t.lengths,[60]);self.assertEqual(t.left(),32*60);shares=[]
        for second in range(1,1001):
            now[0]+=1;t.transfer('Copying',second*20*10**6,60*10**9);shares.append(t.overall())
        self.assertAlmostEqual(t.speed(5),20e6);self.assertAlmostEqual(t.average(),20e6);self.assertEqual(shares,sorted(shares))
        self.assertAlmostEqual(t.left(),(60e9-20e9)/20e6+180);self.assertAlmostEqual(t.elapsed(),1060);self.assertAlmostEqual(t.step_elapsed(),1000)
        t.transfer('Checking the copy',0,60*10**9);self.assertEqual((t.speeds,t.average()),([],0));self.assertGreaterEqual(t.overall(),shares[-1])
        t.step(3,3,'Starting LincOS again');now[0]+=9999;self.assertAlmostEqual(t.left(),9999*.05);self.assertLess(t.overall(),1)
        self.assertEqual([tracker.clock_text(n) for n in (5,65,3725)],['0:05','1:05','1:02:05'])
    def test_estimates_learn(self):
        """A step with two transfers of uneven speed, then a wait. The second run is a third slower."""
        now=[0.0];memory={};errors=[]
        def run(slow,judge):
            t=tracker.Tracker(lambda:now[0],memory);t.plan(['Checking the backup','Starting LincOS']);t.step(1,2,'Checking the backup');begin=now[0];whole=(100+200+60)*slow
            def tick(seconds,label=None,rate=0,done=0):
                for _ in range(round(seconds*slow)):
                    now[0]+=1;done+=rate/slow
                    if label:t.transfer(label,min(round(done),10**10),10**10)
                    if judge:errors.append(abs(t.step_left()-(whole-(now[0]-begin)))/whole)
                return done
            tick(100,'Reading',1e8);middle=tick(150,'Comparing',2e7);tick(50,'Comparing',1.4e8,middle);t.transfer('Comparing',10**10,10**10);tick(60);t.step(2,2,'Starting LincOS');return t
        run(1,False);self.assertAlmostEqual(memory['Checking the backup']['seconds'],360,delta=1);self.assertEqual([p['label'] for p in memory['Checking the backup']['parts']],['Reading','Comparing'])
        run(1,True);self.assertLess(max(errors),.06);errors.clear();t=run(1.33,True);self.assertLess(max(errors),.27);self.assertAlmostEqual(memory['Checking the backup']['seconds'],479,delta=4)
        # A step that ends far too soon was nearly done before: it teaches nothing.
        t=tracker.Tracker(lambda:now[0],memory);t.plan(['Checking the backup','x']);t.step(1,2,'Checking the backup');now[0]+=5;t.step(2,2,'x');self.assertGreater(memory['Checking the backup']['seconds'],400)
    def test_slot_change_keeps_the_rest(self):
        old=self.sector();new=lib.update_ab(old,[15,2,0,0],[14,0,1,0]);self.assertEqual(new[32:],old[32:]);self.assertEqual(lib.read_ab(new),([15,2,0,0],[14,0,1,0]))
    def test_bad_crc_refused(self):
        b=bytearray(self.sector());b[8]^=1
        with self.assertRaises(RuntimeError):lib.update_ab(b,[15,2,0,0],[14,0,1,0])
    def test_slots_write_only_one_sector(self):
        f=self.dir/'misc';old=os.urandom(2048)+self.sector()+os.urandom(1000);f.write_bytes(old);lib.write_ab(f,[15,2,0,0],[14,0,1,0]);new=f.read_bytes();self.assertEqual((new[:2048],new[2560:]),(old[:2048],old[2560:]))
    def test_oversized_or_wrong_image_refused(self):
        f=self.dir/'boot';f.write_bytes(b'ANDROID!'+bytes(100))
        with self.assertRaises(RuntimeError):lib.padded_image(f)
        b=bytearray(100);b[:8]=b'ANDROID!';struct.pack_into('<I',b,40,2);f.write_bytes(b)
        with patch.object(lib,'BOOT_SIZE',80),self.assertRaises(RuntimeError):lib.padded_image(f)
    def test_boot_image_round_trip(self):
        parts=dict(kernel=b'k'*5000,ramdisk=b'r'*2048,second=b's',recovery_dtbo=b'o'*10,dtb=b'd'*3000);self.assertEqual(bootimg.unpack(bootimg.pack(*parts.values(),'console=x')),parts)
        files={'rk-kernel.dtb':b'a'*600,'logo.bmp':b'b','logo_kernel.bmp':b'c'*512};self.assertEqual(bootimg.resource_unpack(bootimg.resource_pack(files)),files)
    def test_personalised_images(self):
        templates=APP.parent/'images/templates';logo,dtbo=b'logo'*10,b'dtbo';backup=self.dir/'backup';backup.mkdir()
        (backup/'boot_b.img').write_bytes(bootimg.pack(b'k',b'r',bootimg.resource_pack({'rk-kernel.dtb':b'x','logo.bmp':logo,'logo_kernel.bmp':logo}),dtbo,b'd','c'))
        base=b''.join(lib.cpio_records([('bin',stat.S_IFDIR|0o755,b'',0,0),('bin/busybox',stat.S_IFREG|0o755,b'bb',0,0)]));files={'kernel':b'K','board.dtb':b'D','ramdisk-base.cpio.gz':gzip.compress(base),'rootfs.tar.gz':b'R'}
        for n in ('recovery-init','installed-init','lincstation-readme.md'):files[n]=(templates/n).read_bytes()
        import zipfile;package=self.dir/'p.zip'
        with zipfile.ZipFile(package,'w') as z:
            z.writestr('manifest.json',json.dumps({'version':'v','kernel':lib.KERNEL,'files':{n:{'sha256':hashlib.sha256(d).hexdigest(),'bytes':len(d)} for n,d in files.items()}}))
            for n,d in files.items():z.writestr(n,d)
        plan=dict(factory_mac='02:00:00:00:00:01',nas_ip='192.0.2.5',prefix=24,gateway='192.0.2.1',dns='192.0.2.1',root_uuid='UUID-1',emmc_cid='cid',user='nas');h=lambda b:hashlib.sha256(b).hexdigest()
        with patch.object(personalise,'STOCK_PARTS',{'recovery_dtbo':h(dtbo),'logo.bmp':h(logo),'logo_kernel.bmp':h(logo)}):hosts=personalise.personalise(package,plan,backup,self.dir/'out','ssh-ed25519 OWNER')
        for kind in ('recovery','installed'):
            entries=cpio_entries(gzip.decompress(bootimg.unpack((self.dir/'out'/(kind+'.img')).read_bytes())['ramdisk']));self.assertEqual(entries['bin/busybox'][1],b'bb');self.assertEqual(entries['init'][0],stat.S_IFREG|0o755)
            self.assertNotRegex(entries['init'][1],rb'@[A-Z_]+@');self.assertEqual(entries['etc/e1-recovery'][1],b'UUID-1\n');self.assertEqual(entries['root/.ssh/authorized_keys'][1],b'ssh-ed25519 OWNER\n');self.assertEqual(entries['dev/console'][2],[5,1])
            self.assertTrue(entries['etc/ssh/ssh_host_ed25519_key.pub'][1].decode().startswith(hosts['recovery']));self.assertNotIn(b'\r',entries['init'][1])
        with tarfile.open(self.dir/'out/overlay.tar.gz') as t:
            self.assertEqual({(m.uid,m.gid) for m in t.getmembers()},{(0,0)});self.assertEqual(json.load(t.extractfile('./etc/lincstation-install.json')),plan);self.assertNotRegex(t.extractfile('./usr/local/share/doc/lincstation/README.md').read(),rb'@[A-Z_]+@')
            self.assertEqual(t.getmember('./etc/ssh/ssh_host_ed25519_key').mode,0o600)
            links=[Path(n).name for n in t.getnames() if n.endswith('.link')];self.assertEqual(len(links),1);self.assertTrue('10-netplan-eth0.link'<links[0]<'99-default.link',links)
    def test_new_keys_are_usable(self):
        private,line=remote.new_key('me');key=remote.paramiko.Ed25519Key.from_private_key(io.StringIO(private));self.assertEqual(line,'ssh-ed25519 '+key.get_base64()+' me')
    def test_other_server_key_is_refused(self):
        _,line=remote.new_key('x');key=remote.paramiko.Ed25519Key.from_private_key(io.StringIO(remote.new_key('y')[0]))
        with self.assertRaisesRegex(RuntimeError,'Another device'):remote.Pinned(' '.join(line.split()[:2])).missing_host_key(None,'h',key)
    @unittest.skipIf(os.name!='posix','needs sh')
    def test_setup_script_arrives_intact(self):
        script=remote.setup_script('test','ssh-ed25519 OWNER e1');lines=remote.typed_lines(script,'e1-unit-'+str(os.getpid()));self.assertTrue(all(len(l)<1000 for l in lines))
        typed='\n'.join(lines).replace('| sh; rm','| cat; rm');self.assertEqual(subprocess.run(['sh'],input=typed,capture_output=True,text=True).stdout,script);subprocess.run(['sh','-n'],input=script,text=True,check=True)
class ProgressTests(unittest.TestCase):
    def test_bar_shows_recent_speed(self):
        now=[0.0];seen=[];r=progress.Reporter(lambda *a:seen.append(a),lambda:now[0]);done=0
        for i in range(200):now[0]+=1;done+=10**7 if i<100 else 10**8;r('Copying',done,2*10**10)
        self.assertEqual(seen[-1],(.55,'Copying: 55%  (11.0 GB of 20.0 GB)  -  about 2 min left'))
    def test_nas_lines_are_separated_from_errors(self):
        seen=[];rest=progress.relay([progress.MARK+json.dumps(['x',1,2])+'\n','boom\n',b'last\n',progress.MARK+'garbage\n'],lambda *a:seen.append(a));self.assertEqual((seen,rest),([('x',1,2)],['boom\n','last\n']))
    def test_apt_output(self):
        seen=[];w=progress.AptWatch(lambda *a:seen.append(a))
        for l in ['3 upgraded, 217 newly installed, 1 to remove and 5 not upgraded.','Setting up php-common (2:96) ...',"Running script '60nfs.sh' ..."]:w.line(l)
        self.assertEqual(seen[0],(0,'Installing 220 packages'));self.assertEqual(seen[1][1],'1 of 220 packages installed');self.assertIsNone(seen[2][0])
    def test_worn_disk_is_flagged_even_if_smart_passes(self):
        row=lambda n,v:f'{n:3} Name 0x0033 158 158 140 Pre-fail Always - {v}'
        good,worn=progress.disks_report('DISK /dev/sda\nSerial Number:    GOOD\n'+row(5,0)+'\nDISK /dev/sdb\nSerial Number:    WORN\n'+row(5,355)+'\n'+row(9,54843)+'\n'+row(197,7)+'\n');self.assertIn('no bad sectors',good);self.assertIn('WARNING, 355 reallocated sectors, 7 unreadable',worn)
if __name__=='__main__':unittest.main()

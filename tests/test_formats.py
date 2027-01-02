"""Formats, guards and personalised images. These tests also run on Windows."""
import gzip,hashlib,io,json,os,re,stat,struct,subprocess,sys,tarfile,tempfile,unittest,zlib
from pathlib import Path
from unittest.mock import patch
APP=Path(__file__).resolve().parents[1]/'app';sys.path[:0]=[str(APP),str(APP/'nas')]
from unittest import mock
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
    def test_dns_servers(self):
        import netcheck as n,socket,struct,threading
        text='NetworkAgentInfo{ lp{{InterfaceName: wlan0 DnsAddresses: [ /192.0.2.9 ] Routes: [ ]}} }\nlp{{InterfaceName: eth0 LinkAddresses: [ 192.0.2.5/24 ] DnsAddresses: [ /fe80::1%eth0,/192.0.2.53,/127.0.0.1,/192.0.2.54 ] Domains: lan}}'
        self.assertEqual(n.lincos_servers(text),['192.0.2.53','192.0.2.54']);self.assertEqual(n.lincos_servers('nothing'),[])
        def answer(q,*records,code=0):return q[:2]+struct.pack('>5H',0x8180|code,1,len(records),0,0)+q[12:]+b''.join(b'\xc0\x0c'+struct.pack('>2HIH',kind,1,60,len(d))+d for kind,d in records)
        q=n.question('a.example',7);good=answer(q,(5,b'\x01b\xc0\x0e'),(1,bytes([192,0,2,80])));self.assertEqual(n.addresses(good,7),['192.0.2.80'])
        for bad in (answer(q,code=3),answer(q,(1,bytes(4))),good[:-2],b'',q):self.assertEqual(n.addresses(bad,7),[])
        self.assertEqual(n.addresses(good,8),[])
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s: # a real exchange
            s.bind(('127.0.0.1',0));s.settimeout(5)
            def serve():q,who=s.recvfrom(512);s.sendto(answer(q,(1,bytes([192,0,2,81]))),who)
            t=threading.Thread(target=serve);t.start()
            with mock.patch.object(n,'on_cable'):self.assertEqual(n.lookup('127.0.0.1','a.example',s.getsockname()[1]),['192.0.2.81'])
            t.join()
        known={'box':[],'adblock':['192.0.2.80'],'half':['192.0.2.80']};asked=[]
        def lookup(server,name):asked.append(server);return [] if server=='half' and name==n.HOSTS[1] else known[server]
        with mock.patch.object(n,'lookup',lookup),mock.patch.object(n,'reach',lambda a:True):
            self.assertEqual(n.find([None,'box','half','box','adblock']),dict(dns='adblock',online=True));self.assertEqual(asked.count('box'),1);self.assertEqual(n.find(['box']),dict(dns=None,online=False))
            with mock.patch.object(n,'reach',lambda a:False):self.assertEqual(n.find(['box','adblock']),dict(dns='adblock',online=False))
    def test_name_server_is_written(self):
        import finish_omv as f
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b';a.write_text('[Network]\nGateway=192.0.2.1\nDNS=192.0.2.1\n');b.write_text('iface eth0\n    gateway 192.0.2.1\n    dns-nameservers 192.0.2.1\n')
            files=tuple((p,*rest) for p,(_,*rest) in zip((a,b),f.NETWORK));plan=dict(dns='192.0.2.1',gateway='192.0.2.1')
            with mock.patch.object(f,'NETWORK',files),mock.patch('builtins.print'):
                with mock.patch.object(f.netcheck,'find',return_value=dict(dns=None,online=False)):self.assertIsNone(f.name_server(plan))
                self.assertIn('DNS=192.0.2.1\n',a.read_text())
                with mock.patch.object(f.netcheck,'find',return_value=dict(dns='192.0.2.53',online=True)) as find:self.assertEqual(f.name_server(plan,'192.0.2.53'),'192.0.2.53');self.assertEqual(find.call_args[0][0][0],'192.0.2.53')
            self.assertEqual(a.read_text(),'[Network]\nGateway=192.0.2.1\nDNS=192.0.2.53\n');self.assertEqual(b.read_text(),'iface eth0\n    gateway 192.0.2.1\n    dns-nameservers 192.0.2.53\n')
    def test_wifi_module(self):
        system=APP.parent/'system';module=(system/'wifi/e1_sdio_1v8.ko').read_bytes();self.assertEqual(hashlib.sha256(module).hexdigest(),lib.WIFI_SHA)
        self.assertIn(b'vermagic='+lib.KERNEL.encode()+b' ',module)
        units=[p.name for p in system.glob('*/*') if p.name.startswith(('lincstation-wifi','lincstation-disks')) and p.suffix in ('.service','.timer')];self.assertEqual(len(units),4)
        for script in (system/'build.py',system/'wifi/install.sh'):
            text=script.read_text(encoding='utf-8')
            for unit in units:self.assertIn(unit,text)
    def test_leds_service(self):
        system=APP.parent/'system';text=(system/'build.py').read_text(encoding='utf-8')
        for name in ('lincstation-leds','lincstation-leds.service'):self.assertIn("'"+name+"'" if '.' in name else f"part('{name}')",text)
        for setting in ('AllowSuspend=no','AllowHibernation=no'):self.assertIn(setting,text)
        compile((system/'lights/lincstation-leds').read_text(encoding='utf-8'),'lincstation-leds','exec')
    def test_cable_before_wifi(self):
        import finish_omv
        for script in (APP.parent/'system/build.py',APP.parent/'system/wifi/install.sh'):
            text=script.read_text(encoding='utf-8')
            for name in ('lincstation-net','lincstation-net.service','lincstation-net.conf'):self.assertIn(name,text)
        smb={'extraoptions':''};self.assertTrue(finish_omv.one_connection(smb));self.assertEqual(smb['extraoptions'],'server multi channel support = no')
        self.assertFalse(finish_omv.one_connection(smb))
        smb={'extraoptions':'workgroup = HOME\n'};finish_omv.one_connection(smb);self.assertEqual(smb['extraoptions'],'workgroup = HOME\nserver multi channel support = no')
    def test_settings_keep_the_cable_address(self):
        import omv_settings;make=lambda *i:'<config><system><network><interfaces>'+''.join(f'<interface><devicename>{n}</devicename><address>{a}</address></interface>' for n,a in i)+'</interfaces></network><fstab><mntent><fsname>/dev/disk/by-uuid/none</fsname></mntent></fstab></system><modules><!-- none --></modules></config>'
        text=omv_settings.merge(make(('eth0','old'),('wlan0','wifi')),make(('eth0','new')));self.assertNotIn('old',text);self.assertIn('<!-- none -->',text);self.assertLess(text.index('new'),text.index('wifi'));self.assertEqual(omv_settings.missing_disks(text),['/dev/disk/by-uuid/none'])
        with self.assertRaises(RuntimeError):omv_settings.merge('<config/>',make(('eth0','new')))
        wake=lambda text,on:text.replace('<devicename>eth0</devicename>',f'<devicename>eth0</devicename><wol>{on}</wol>')
        self.assertIn('<wol>1</wol><address>new',omv_settings.merge(wake(make(('eth0','old')),1),wake(make(('eth0','new')),0)))
    def test_log_is_private_and_report_fits(self):
        import json,report
        from urllib.parse import parse_qs,urlparse
        f=self.dir;secret=dict(console='kq7mwz2abc',admin='abcde-fghij-kmnpq-rstuv');(f/'credentials.json').write_text(json.dumps(secret));(f/'console-password.txt').write_text('Xy9!pw$1\n')
        plan=dict(nas_ip='192.168.7.31',gateway='192.168.7.1',emmc_cid='1501004241',factory_mac='02:11:22:33:44:55',run_id='run1234567',root_uuid='0b8f7c1e-1111-4222-8333-444455556666');(f/'plan.json').write_text(json.dumps(plan));(f/'omv-settings.json').write_text(json.dumps(dict(users=[dict(name='marie')])))
        leaks=list(secret.values())+['Xy9!pw$1','typed-by-hand','marie','$y$j9T$abc','fe80::1c2d:3e4f:5a6b:7c8d','me@example.org']+[plan[k] for k in plan]
        def work(ui):
            ui.step(1,2,'Writing Linux to the NAS','');ui.ask('erase','Replace LincOS?','x');error=RuntimeError('Failed for '+' '.join(leaks[:6]));error.detail='C:\\Users\\Dupont\\x \\\\homeserver\\share serial WD-WX12345 psk="hello-wifi" user '+' '.join(leaks[6:])+' ssh-ed25519 AAAAC3Nzabc';raise error
        class Ui:
            step=progress=lambda *a:None
            ask=lambda *a:True
        for _ in range(3):
            with self.assertRaises(RuntimeError):report.record(f,'install','v9',Ui(),work,('typed-by-hand',))
        text=(f/report.NAME).read_text();link,full=report.issue('https://github.com/a/b',f,'v9','Failed for '+secret['admin']+'\n\nMore');body=parse_qs(urlparse(link).query)['body'][0]
        for leak in leaks+['WD-WX12345','AAAAC3Nz','hello-wifi','Dupont','homeserver']:
            for where in (text,full,body):self.assertNotIn(leak,where)
        self.assertIn('Step 1 of 2: Writing Linux to the NAS',body);self.assertIn('Traceback',full);self.assertNotIn('Traceback',body);self.assertEqual(full.count('===='),1);self.assertLessEqual(len(link),report.LINK);self.assertIn('Answer: yes',text)
        (f/report.NAME).write_text('2026-01-01 00:00:00 ==== x\n'+'2026-01-01 00:00:00 éé &&&& line\n'*3000);self.assertLessEqual(len(report.issue('https://github.com/a/b',f,'v9')[0]),report.LINK)
        self.assertEqual(report.clean('LincOS refused the Console password. Copy it again'),'LincOS refused the Console password. Copy it again');self.assertEqual(report.clean('OpenMediaVault 8.9.4-1, step 3 of 7, 62.5 GB, mmcblk0p19, 16:22:20'),'OpenMediaVault 8.9.4-1, step 3 of 7, 62.5 GB, mmcblk0p19, 16:22:20')
        (f/report.NAME).unlink();self.assertIn('/issues/new?',report.issue('https://github.com/a/b',f,'v9')[0])
    @unittest.skipIf(os.name!='posix','The NAS runs Linux')
    def test_copy_on_all_cores(self):
        import copy_emmc,gzip,hashlib,io
        f=self.dir/'disk';data=os.urandom(5<<20)+bytes(9<<20)+b'end'*1000;f.write_bytes(data);out=io.BytesIO();seen=[]
        result=copy_emmc.copy(str(f),len(data),out,lambda *a:seen.append(a));self.assertEqual(result,dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest()));self.assertEqual(gzip.decompress(out.getvalue()),data);self.assertLess(len(out.getvalue()),5.1*2**20);self.assertEqual(seen[-1],('Copying',len(data),len(data)))
        # An error in any thread must stop the copy, not block it or end it early.
        for name in ('member','blocks'):
            with patch.object(copy_emmc,name,side_effect=OSError('broken')),self.assertRaises(OSError):copy_emmc.copy(str(f),len(data),io.BytesIO(),lambda *a:None)
    @unittest.skipIf(os.name!='posix','The NAS runs Linux')
    def test_read_ahead_sum(self):
        import hashlib
        f=self.dir/'part';data=os.urandom((13<<20)+4096);f.write_bytes(data);n=os.open(f,os.O_RDONLY)
        try:
            self.assertEqual(lib.sha_ahead(n,len(data)),hashlib.sha256(data).hexdigest());os.lseek(n,0,os.SEEK_SET)
            with self.assertRaises(RuntimeError):lib.sha_ahead(n,len(data)+512)
            with patch.object(lib.os,'readv',side_effect=OSError('bad sector')),self.assertRaises(OSError):lib.sha_ahead(n,len(data))
        finally:os.close(n)
    def test_services_after_packages(self):
        import finish_omv as f
        from unittest import mock
        self.assertEqual(f.service_names('nginx.service cron\nnginx.service\nx.timer\n'),['nginx.service','cron.service','x.timer'])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);conf=d/'initrd.conf';conf.write_text('# x\nupdate_initramfs=yes\n');done=[];ran=[]
            answer=lambda a,**k:(ran.append(a),mock.Mock(stdout={'nfs-other.service':'nfs.service'}.get(a[-1],a[-1]) if 'show' in a else 'disabled' if 'nfs.service' in a else 'enabled'))[1]
            with mock.patch.multiple(f,FAST=d/'fast',POLICY=d/'policy',INITRD=conf),mock.patch.object(f.subprocess,'run',answer),mock.patch('builtins.print'):
                with self.assertRaises(OSError),f.no_initrd(),f.services_later(lambda *a:done.append(a)):
                    self.assertIn('=no',conf.read_text());self.assertIn('e1-fast',f.POLICY.read_text());(f.FAST/'later').write_text('nginx.service\n');raise OSError
                self.assertFalse(f.POLICY.exists());self.assertIn('=yes',conf.read_text());self.assertEqual(done,[]) # nothing blocked after an error, and the list is kept
                with f.services_later(lambda *a:done.append(a)):
                    with open(f.FAST/'later','a') as later:later.write('nfs-other.service\ncron.service\n')
                self.assertEqual(ran[-1],['systemctl','restart','nginx.service','cron.service']);self.assertFalse(f.FAST.exists())
    def test_window_of_the_connection(self):self.assertLessEqual(remote.WINDOW,8<<20) # with 16 MB or more, sshd can get stuck at 3 MB/s
    def test_files_of_the_images(self):
        """Every file that build.py takes by its name exists once, and every service is switched on or started by another one."""
        system=APP.parent/'system';text=(system/'build.py').read_text(encoding='utf-8');names=set(re.findall(r"part\('([^']+)'\)",text))|set(re.findall(r"'(lincstation-[\w-]+\.(?:service|timer))'",text));self.assertGreater(len(names),20)
        for name in names:self.assertEqual(len(list(system.glob('*/'+name))),1,name)
        enabled=text[text.index("chroot('systemctl','enable'"):].split('\n')[0]
        for unit in system.glob('*/*.*'):
            if unit.suffix in ('.service','.timer') and '[Install]' in unit.read_text(encoding='utf-8'):self.assertIn("'"+(unit.name if unit.suffix=='.timer' else unit.stem)+"'",enabled)
    def test_damaged_packages(self):
        import finish_omv;self.assertEqual(finish_omv.damaged('??5?????? c /etc/a.conf\n??5??????   /usr/bin/curl\nmissing     /usr/share/doc/x\n??5??????   /var/x\n'),['/usr/bin/curl'])
    def test_tracker(self):
        now=[0.0];t=tracker.Tracker(lambda:now[0]);t.plan(['Reading LincOS','Copying LincOS to this PC','Starting LincOS again']);t.step(1,3,'Reading LincOS');now[0]=60
        t.step(2,3,'Copying LincOS to this PC');self.assertEqual(t.lengths,[60]);self.assertEqual(t.left(),60*(tracker.USUAL['Copying LincOS to this PC']+tracker.USUAL['Starting LincOS again']));shares=[]
        for second in range(1,1001):
            now[0]+=1;t.transfer('Copying',second*20*10**6,60*10**9);shares.append(t.overall())
        self.assertAlmostEqual(t.speed(5),20e6);self.assertAlmostEqual(t.average(),20e6);self.assertEqual(shares,sorted(shares))
        self.assertAlmostEqual(t.left(),(60e9-20e9)/20e6+180);self.assertAlmostEqual(t.elapsed(),1060);self.assertAlmostEqual(t.step_elapsed(),1000)
        t.transfer('Checking the copy',0,60*10**9);self.assertEqual((t.speeds,t.average()),([],0));self.assertGreaterEqual(t.overall(),shares[-1])
        t.step(3,3,'Starting LincOS again');now[0]+=9999;self.assertAlmostEqual(t.left(),9999*.05);self.assertLess(t.overall(),1)
        self.assertEqual([tracker.clock_text(n) for n in (5,65,3725)],['0:05','1:05','1:02:05'])
    def test_waiting_and_restarts(self):
        now=[0.0];t=tracker.Tracker(lambda:now[0]);t.plan(['Writing Linux to the NAS','x']);t.step(1,2,'Writing Linux to the NAS');now[0]=10;t.skip(4);self.assertEqual((t.elapsed(),t.step_elapsed()),(6,6)) # 4 s in front of a question
        for n in range(1,11):
            now[0]+=1;t.transfer('Sending',n,10)
            if n==5:t.rest();self.assertTrue(t.samples)
        t.rest();self.assertEqual((t.samples,t.average(),len(t.parts)),([],0,1));now[0]+=30;t.step(2,2,'x');self.assertEqual(len(t.memory['Writing Linux to the NAS']['parts']),1)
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
        logo,dtbo=b'logo'*10,b'dtbo';backup=self.dir/'backup';backup.mkdir()
        (backup/'boot_b.img').write_bytes(bootimg.pack(b'k',b'r',bootimg.resource_pack({'rk-kernel.dtb':b'x','logo.bmp':logo,'logo_kernel.bmp':logo}),dtbo,b'd','c'))
        base=b''.join(lib.cpio_records([('bin',stat.S_IFDIR|0o755,b'',0,0),('bin/busybox',stat.S_IFREG|0o755,b'bb',0,0)]));files={'kernel':b'K','board.dtb':b'D','ramdisk-base.cpio.gz':gzip.compress(base),'rootfs.tar.gz':b'R'}
        for n in ('recovery-init','installed-init','lincstation-readme.md'):files[n]=next((APP.parent/'system').glob('*/'+n)).read_bytes()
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

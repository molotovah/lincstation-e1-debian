"""The three tasks on a simulated NAS, also with interruptions at every operation."""
import os,shutil,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
if os.name=='posix':from fake_nas import CID,Cut,world
@unittest.skipIf(os.name!='posix','The simulated NAS needs Linux or macOS')
class Tasks(unittest.TestCase):
    home='b' # the slot that runs LincOS
    def world(self,directory):return world(directory,self.home)
    def setUp(self):
        # GitHub runs the two slots on two computers. Without E1_TASKS, everything runs.
        if os.environ.get('E1_TASKS',self.home)!=self.home:self.skipTest('Runs in another job')
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def original(self,nas):
        self.assertEqual(nas.mode,'stock');now=nas.state();self.assertEqual({i:d for i,d in now.items() if d!=nas.stock[i]},{});self.assertEqual(nas.slots(),([15,0,1,0],[14,0,1,0]) if self.home=='a' else ([14,0,1,0],[15,0,1,0]))
    def test_backup_leaves_lincos_unchanged(self):
        with self.world(self.dir) as (nas,run,folder):
            run('backup');self.original(nas);self.assertTrue((folder/'backup/emmc-full-offline.img.gz').is_file())
    def test_install_then_restore(self):
        with self.world(self.dir) as (nas,run,folder):
            result,ui=run('install');self.assertEqual((nas.mode,nas.slot),('installed','a'));self.assertIn('Password',result['copy']);self.assertIn(result['copy']['Password'],(folder/'LOGIN.txt').read_text())
            self.assertEqual([s[:2] for s in ui.steps[1:]],[(i,7) for i in range(1,8)])
            run('restore');self.original(nas)
            # A second installation must work with the same folder and backup.
            run('install');self.assertEqual(nas.mode,'installed')
    def test_picture_of_the_nas(self):
        def told(ui):
            out=[]
            for m in ui.maps:
                x=(m['a']['holds'],m['b']['holds'],m['main'],'restart' if m['power']!='on' else 'a' if m['a']['running'] else 'b')
                if not out or out[-1]!=x:out.append(x)
            return out
        with self.world(self.dir) as (nas,run,folder):
            _,ui=run('install');s,r,i=('stock','recovery','installed');seen=told(ui);self.assertEqual((seen[0],seen[-1]),((s,s,s,self.home),(i,r,i,'a')))
            self.assertEqual([x for x in seen if x[3]=='restart'],[(s,r,s,'restart'),(i,r,i,'restart')] if self.home=='a' else [(r,s,s,'restart'),(r,r,s,'restart'),(i,r,i,'restart')])
            _,ui=run('restore');seen=told(ui);self.assertEqual((seen[0],seen[-1]),((i,r,i,'a'),(s,s,s,self.home)))
    def test_settings_come_back(self):
        with self.world(self.dir) as (nas,run,folder):
            result,ui=run('install');self.assertEqual(nas.settings,'new');self.assertNotIn('Put your settings back?',ui.asked);nas.settings='mine'
            run('install');self.assertEqual(nas.settings,'mine') # Nothing to do: the settings in use stay.
            run('restore');self.original(nas);result,ui=run('install');self.assertIn('Put your settings back?',ui.asked);self.assertEqual(nas.settings,'mine');self.assertIn('settings are back',result['text'])
            nas.settings='later';_,ui=run('install');self.assertEqual((nas.settings,ui.asked),('later',[]))
            # The latest settings are saved, and the older copy is kept.
            run('restore');self.assertEqual(len(list(folder.glob('omv-settings.json-old-*'))),1);run('install');self.assertEqual(nas.settings,'later')
    def test_settings_refused_or_failed(self):
        with self.world(self.dir) as (nas,run,folder):
            run('install');nas.settings='mine';run('restore');nas.refuse=True;result,_=run('install');self.assertEqual(nas.settings,'new');self.assertIn('could NOT',result['text']);self.assertIn('Password',result['copy'])
            nas.refuse=False;result,_=run('install');self.assertEqual(nas.settings,'mine') # The same task tries again.
    def test_folder_can_be_moved(self):
        with self.world(self.dir) as (nas,run,folder):
            run('install');import json;f=folder/'backup/manifest.json';d=json.loads(f.read_text());d['offline']['file']='C:\\Users\\Someone\\backup\\emmc-full-offline.img.gz';f.write_text(json.dumps(d));run('restore');self.original(nas)
    def test_refusing_erases_nothing(self):
        with self.world(self.dir) as (nas,run,folder):
            with self.assertRaisesRegex(RuntimeError,'Nothing was erased'):run('install',erase=False)
            self.original(nas);run('install');before=nas.state()
            with self.assertRaisesRegex(RuntimeError,'Nothing was erased'):run('restore',erase=False)
            self.assertEqual(before,nas.state())
    def test_no_internet_erases_nothing(self):
        with self.world(self.dir) as (nas,run,folder):
            for nas.internet in (dict(dns=None,online=False),dict(dns='192.0.2.254',online=False)):
                with self.assertRaisesRegex(RuntimeError,'no internet access. Nothing was erased'):run('install',yesno=False)
                self.original(nas)
            _,ui=run('install');self.assertIn('Continue without internet access?',ui.asked);self.assertEqual(nas.mode,'installed')
    def test_dns_server_that_is_not_the_internet_box(self):
        with self.world(self.dir) as (nas,run,folder):
            run('backup');plan=(folder/'plan.json').read_text();nas.internet=dict(dns='192.0.2.53',online=True);nas.finish_code=3 # a plan made before this check, as in issue 1
            with self.assertRaisesRegex(RuntimeError,'no DNS server answers'):run('install')
            self.assertEqual(nas.finish_feed['dns'],'192.0.2.53');self.assertEqual(plan,(folder/'plan.json').read_text())
            nas.finish_code=0;run('install');self.assertEqual(nas.mode,'installed');run('restore');self.original(nas)
    def test_restore_without_backup_touches_nothing(self):
        with self.world(self.dir) as (nas,run,folder):
            with self.assertRaisesRegex(RuntimeError,'No complete LincOS backup'):run('restore')
            self.assertEqual(nas.events,0)
    def test_damaged_backup_is_refused_before_any_write(self):
        with self.world(self.dir) as (nas,run,folder):
            run('install');f=folder/'backup/emmc-full-offline.img.gz';data=bytearray(f.read_bytes());data[len(data)//2]^=1;f.write_bytes(data);disk=nas.part(19).read_bytes()
            with self.assertRaisesRegex(RuntimeError,'Full backup changed'):run('restore')
            self.assertEqual(disk,nas.part(19).read_bytes())
    def test_bad_flash_never_starts_lincos(self):
        with self.world(self.dir) as (nas,run,folder):
            for nas.worn in (15,19):
                run('install');boots=nas.boots
                with self.assertRaisesRegex(RuntimeError,'does not match the backup'):run('restore')
                # Only the restarts into recovery happened. Recovery still starts, and LincOS is not armed.
                self.assertEqual((nas.mode,nas.slot,nas.boots),('recovery',*(('b',boots+1) if self.home=='a' else ('a',boots+2))));self.assertNotIn([15,2,0,0],nas.slots());nas.worn=None;run('restore');self.original(nas)
    def test_lincos_cuts_the_connection_while_it_starts(self):
        with self.world(self.dir) as (nas,run,folder):
            for nas.flap_at in ('python3 /tmp/device.py','cat > /tmp/e1-boot-'+('b' if self.home=='a' else 'a')+'.img'):
                run('install');nas.flaps=3;run('restore');self.assertEqual(nas.flaps,0);self.original(nas)
            run('install');nas.flaps=10**6
            with self.assertRaisesRegex(OSError,'closed'):run('restore')
            nas.flaps=0;run('restore');self.original(nas)
    def test_unknown_lincos_is_refused(self):
        with self.world(self.dir) as (nas,run,folder):
            n=11 if self.home=='a' else 12;nas.part(n).write_bytes(nas.stock[n][:-1]+b'x');before=nas.state()
            with self.assertRaisesRegex(RuntimeError,'Unsupported stock firmware'):run('install')
            self.assertEqual(before,nas.state())
    def test_second_copy_can_restore(self):
        with self.world(self.dir) as (nas,run,folder):
            import engine,fake_nas,shutil;usb=self.dir/'usb';usb.mkdir()
            with self.assertRaisesRegex(RuntimeError,'no complete'):engine.copy_backup(folder,usb,fake_nas.Ui())
            run('install');self.assertIsNone(engine.last_copy(folder))
            with self.assertRaisesRegex(RuntimeError,'outside'):engine.copy_backup(folder,folder/'backup',fake_nas.Ui())
            for _ in range(2):engine.copy_backup(folder,usb,fake_nas.Ui())
            copy=usb/'LincStation-E1-copy';self.assertTrue(engine.last_copy(folder));self.assertFalse(list(copy.glob('e1-images*'))+list(copy.rglob('*.partial')))
            # The PC is lost: only the copy remains.
            shutil.rmtree(folder);shutil.copytree(copy,folder);run('restore');self.original(nas)
    def interrupted(self,task,prepare,check):
        """Stop at every operation, with and without a power cut, then simply start the same task again."""
        with self.world(self.dir/'count') as (nas,run,folder):
            for t in prepare:run(t)
            first=nas.events;run(task);total=nas.events-first
        for power_cut in (False,True):
            for n in range(1,total+1):
                with self.subTest(task=task,operation=n,power_cut=power_cut),self.world(self.dir/f'{power_cut}{n}') as (nas,run,folder):
                    for t in prepare:run(t)
                    nas.cut=nas.events+n
                    try:run(task)
                    except (Cut,RuntimeError):pass
                    where=nas.log[-1];nas.cut=None
                    if power_cut:nas.boot()
                    try:run(task)
                    except Exception as e:raise AssertionError(f'after a stop at {where!r}: {type(e).__name__} {e}') from e
                    check(nas)
                shutil.rmtree(self.dir/f'{power_cut}{n}',ignore_errors=True)
    def installed(self,nas):self.assertEqual((nas.mode,nas.slot),('installed','a'))
    def test_interrupted_backup(self):self.interrupted('backup',[],self.original)
    def test_interrupted_install(self):self.interrupted('install',[],self.installed)
    def test_interrupted_second_install(self):
        def check(nas):self.installed(nas);self.assertEqual(nas.settings,'new')
        self.interrupted('install',['install','restore'],check)
    def test_interrupted_restore(self):self.interrupted('restore',['install'],self.original)
class TasksFromSlotA(Tasks):
    """The same, on a NAS where an update moved LincOS to slot A (issue 1)."""
    home='a'
    def test_unknown_uboot_in_slot_b_is_refused(self):
        with self.world(self.dir) as (nas,run,folder):
            nas.part(3).write_bytes(b'x'*8192);before=nas.state()
            with self.assertRaisesRegex(RuntimeError,'Unknown U-Boot in slot B'):run('install')
            self.assertEqual(before,nas.state())
    def test_backup_after_the_erase_never_starts_lincos(self):
        with self.world(self.dir/'count') as (nas,run,folder):run('install');mkfs=nas.log.index('mkfs')+1
        for n in range(mkfs-1,mkfs+4):
            with self.subTest(operation=n),self.world(self.dir/str(n)) as (nas,run,folder):
                nas.cut=n
                with self.assertRaises(Cut):run('install')
                nas.cut=None;nas.boot();self.assertEqual((nas.mode,nas.slot),('recovery','b'))
                if nas.slots()[0]==[0,0,0,0]:
                    with self.assertRaisesRegex(RuntimeError,'no longer complete'):run('backup')
                    run('restore')
                else:run('backup')
                self.original(nas)
    def test_update_that_changes_the_slot_needs_a_new_backup(self):
        import json
        with self.world(self.dir) as (nas,run,folder):
            run('backup');f=folder/'plan.json';plan=json.loads(f.read_text());self.assertEqual(plan['stock_slot'],'a');del plan['stock_slot'];f.write_text(json.dumps(plan))
            run('backup');self.original(nas);self.assertEqual(json.loads(f.read_text())['stock_slot'],'a');self.assertEqual(len(list(folder.glob('backup-old-*'))),1)
if __name__=='__main__':unittest.main()

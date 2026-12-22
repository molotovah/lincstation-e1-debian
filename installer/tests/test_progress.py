import io,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import e1lib,progress
class Clock:
    now=0.0
    def __call__(self):return self.now
class ProgressTests(unittest.TestCase):
    def test_log_shows_percent_rate_and_time_left(self):
        c=Clock();out=io.StringIO();bar=progress.Progress('Copying',10**10,out,c)
        for i in range(1,31):c.now=float(i);bar.update(i*10**8)
        lines=out.getvalue().splitlines();self.assertEqual(len(lines),2)
        self.assertIn('30%  3.0 GB of 10.0 GB  100 MB/s  about 1 min left',lines[1])
    def test_rate_follows_recent_speed(self):
        c=Clock();bar=progress.Progress('Copying',10**11,io.StringIO(),c);done=0
        for i in range(200):c.now+=1;done+=10**7 if i<100 else 10**8;bar.update(done)
        self.assertIn(' 100 MB/s',bar.text())
    def test_nas_lines_are_separated_from_errors(self):
        seen=[];rest=progress.relay([progress.MARK+json.dumps(['x',1,2])+'\n','boom\n',b'last\n',progress.MARK+'garbage\n'],lambda *a:seen.append(a))
        self.assertEqual((seen,rest),([('x',1,2)],['boom\n','last\n']))
    def test_hash_reports_every_byte_and_is_unchanged(self):
        with tempfile.NamedTemporaryFile() as f:
            f.write(b'a'*9000000);f.flush();plain=e1lib.sha(f.name);seen=[];e1lib.HOOK=lambda *a:seen.append(a)
            try:self.assertEqual(e1lib.sha(f.name),plain)
            finally:e1lib.HOOK=None
        self.assertEqual(seen[-1][1:],(9000000,9000000))
    def test_steps_cover_real_commands(self):
        source=(Path(progress.__file__).parent/'e1-migrate.py').read_text()
        for name in [s[0] for s in progress.STEPS]+list(progress.PART_OF):self.assertIn("'"+name+"'",source)
        self.assertEqual(progress.step('stage-b'),progress.step('verify-b'))
    def test_apt_output(self):
        out=io.StringIO();c=Clock();w=progress.AptWatch(out,c)
        for l in ['3 upgraded, 220 newly installed, 1 to remove and 5 not upgraded.','Setting up php-common (2:96) ...']:w.line(l)
        c.now=60.0;w.line("Running script '60nfs.sh' ...");text=out.getvalue()
        self.assertIn('Installing 223 packages',text);self.assertIn("[ 1:00] Configuring OMV: Running script '60nfs.sh'",text)
    def test_worn_disk_is_flagged_even_if_smart_passes(self):
        row=lambda n,v:f'{n:3} Name 0x0033 158 158 140 Pre-fail Always - {v}'
        text='DISK /dev/sda\nSerial Number:    GOOD\n'+row(5,0)+'\n'+row(197,0)+'\nDISK /dev/sdb\nSerial Number:    WORN\n'+row(5,355)+'\n'+row(9,54843)+'\n'+row(197,7)+'\n'
        good,worn=progress.disks_report(text);self.assertIn('no bad sectors',good);self.assertIn('WARNING, 355 reallocated sectors, 7 unreadable',worn);self.assertIn('6.3 years',worn)
if __name__=='__main__':unittest.main()

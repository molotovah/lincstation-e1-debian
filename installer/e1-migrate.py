#!/usr/bin/env python3
"""Staged E1 migration. Run on a macOS or Debian 13 (ARM64/x86-64) helper, not on the NAS."""
import argparse,fcntl,gzip,hashlib,ipaddress,json,os,re,shlex,shutil,socket,subprocess,sys,threading,time,uuid
from pathlib import Path
import e1lib
from e1lib import *
from progress import MARK,Reporter,banner,checklist,relay
from stockimage import open_full,verify_full,read_gpt,region_sha,extract,frames
BASE=Path(__file__).resolve().parent
CRITICAL=['security','uboot_a','uboot_b','trust_a','trust_b','misc','dtbo_a','dtbo_b','vbmeta_a','vbmeta_b','boot_a','boot_b','backup','baseparameter']
# Partitions that no stage writes, in GPT numbers: U-Boot, trust, DTBO and vbmeta.
STATIC=[2,3,4,5,7,8,9,10]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True,help='Private state directory OUTSIDE the shareable toolkit')
    sub=p.add_subparsers(dest='command',required=True)
    def software_flags(q):
        q.add_argument('--desktop',action=argparse.BooleanOptionalAction,help='Install the LXDE desktop (--no-desktop for a headless NAS)')
        q.add_argument('--apps',metavar='LIST',help='Desktop app groups: comma-separated '+', '.join(APP_GROUPS)+', or all/none')
        q.add_argument('--vnc',action=argparse.BooleanOptionalAction,help='Install tunneled VNC for the desktop')
        q.add_argument('--autologin',action=argparse.BooleanOptionalAction,help='Log in to the desktop automatically on the HDMI console at boot')
    q=sub.add_parser('init');q.add_argument('--nas',required=True,help='Reserved static IPv4 address/prefix, e.g. 192.168.1.50/24');q.add_argument('--gateway',required=True);q.add_argument('--dns');q.add_argument('--timezone',default='Etc/UTC');q.add_argument('--user',default='nas');q.add_argument('--adb-serial',help='Default NAS_IP:5555')
    q.add_argument('--lincos-ssh',action='store_true',help='Use the LincOS SSH service (LincOS menu: Console) instead of ADB; root asks for its password');q.add_argument('--lincos-askpass',type=Path,help='Optional, for unattended use: program that prints the LincOS SSH password')
    q.add_argument('--lincos-user',default='lincos');q.add_argument('--lincos-port',type=int,default=29922);q.add_argument('--stock-port',type=int,default=443,help='Free port allowed by the LincOS firewall for the temporary key-only SSH server')
    software_flags(q)
    for name in ('root','probe','build','verify-a','verify-b','verify-debian','verify-stock','verify-restore'):sub.add_parser(name)
    q=sub.add_parser('backup');q.add_argument('--from-image',type=Path,help='Import an existing verified raw eMMC image (with its manifest.json) instead of copying again')
    sub.add_parser('backup-offline',help='From RAM recovery A: consistent full eMMC backup with Android stopped')
    q=sub.add_parser('restore-stock',help='From RAM recovery A: put LincOS back (userdata, metadata and boot B)')
    q.add_argument('--dry-run',action='store_true',help='Check everything and write nothing (required once before --write)');q.add_argument('--write',action='store_true')
    q.add_argument('--erase-emmc-userdata',metavar='CID');q.add_argument('--source',choices=['offline','live'],default='offline',help='live was copied while Android was running; use it only if there is no offline backup')
    software_flags(sub.add_parser('finish',help='Install OMV and the chosen extras; software flags override the choices made at init'))
    for name in ('stage-a','return-stock','stage-b','install','recovery-a','finish-restore'):
        q=sub.add_parser(name);q.add_argument('--write',action='store_true',help='Permit the named boot-partition/metadata operation')
        if name=='install':q.add_argument('--erase-emmc-userdata',metavar='CID',required=True)
    q=sub.add_parser('status',help='Show which steps are done');q.add_argument('--details',action='store_true',help='Also print the recorded data')
    q=sub.add_parser('reboot');q.add_argument('--from',dest='source',choices=['stock','recovery','installed'],required=True)
    q.add_argument('--timeout',type=int,default=300,help='Seconds to wait before asking for a power cycle (default 300)');q.add_argument('--no-wait',action='store_true',help='Return immediately after requesting the reboot')
    a=p.parse_args();work=a.work.expanduser().resolve()
    def software(current,prompt):
        current=dict(DEFAULT_SOFTWARE,**current)
        flags=getattr(a,'desktop',None),getattr(a,'apps',None),getattr(a,'vnc',None),getattr(a,'autologin',None)
        if flags==(None,None,None,None):return choose_software(current) if prompt and sys.stdin.isatty() else software_options(**current)
        desktop=current['desktop'] if a.desktop is None else a.desktop
        if not desktop and (a.apps or a.vnc or a.autologin):print('No desktop selected; ignoring app groups, VNC and autologin.')
        return software_options(desktop,current['apps'] if a.apps is None else parse_apps(a.apps),current['vnc'] if a.vnc is None else a.vnc,current['autologin'] if a.autologin is None else a.autologin)
    require(BASE!=work and BASE not in work.parents,'Keep private work outside the shareable toolkit')
    os.umask(0o077)
    if a.command=='init':
        require(not work.exists(),'Choose a new work directory')
        network=ipaddress.IPv4Interface(a.nas);gateway=ipaddress.IPv4Address(a.gateway);dns=ipaddress.IPv4Address(a.dns or a.gateway)
        require(gateway in network.network,'Gateway must be in the NAS subnet')
        require(re.fullmatch('[a-z_][a-z0-9_-]*',a.user) and a.user not in ('root','sshd','nobody'),'Choose a normal user name')
        require(not a.timezone.startswith('/') and Path('/usr/share/zoneinfo',a.timezone).is_file() and '..' not in a.timezone,'Unknown timezone')
        lincos={}
        if a.lincos_ssh or a.lincos_askpass:
            require(re.fullmatch('[a-z_][a-z0-9_-]*',a.lincos_user) and all(0<x<65536 for x in (a.lincos_port,a.stock_port)),'Invalid LincOS SSH user or port')
            lincos=dict(lincos_user=a.lincos_user,lincos_port=a.lincos_port,stock_port=a.stock_port)
            if a.lincos_askpass:
                askpass=a.lincos_askpass.expanduser().resolve()
                require(askpass.is_file() and os.access(askpass,os.X_OK),'--lincos-askpass must be an executable file')
                lincos.update(lincos_askpass=str(askpass))
        sw=software(DEFAULT_SOFTWARE,prompt=True)
        work.mkdir(mode=0o700,parents=True)
        save(work/'config.json',dict(nas_ip=str(network.ip),prefix=network.network.prefixlen,gateway=str(gateway),dns=str(dns),timezone=a.timezone,user=a.user,adb_serial=a.adb_serial or str(network.ip)+':5555',run_id=uuid.uuid4().hex[:12],software=sw,**lincos))
        print('Extras: '+(', '.join(['desktop']+sw['apps']+(['vnc'] if sw['vnc'] else [])+(['autologin'] if sw['autologin'] else [])) if sw['desktop'] else 'none (headless OMV)')+'. Change them later with finish --desktop/--no-desktop, --apps and --vnc/--no-vnc and --autologin/--no-autologin.')
        subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',str(work/'owner-key')],check=True)
        print('Created private work directory and a fresh migration SSH key. Keep this directory private.');return
    require((work/'config.json').is_file(),'Run init first')
    lock=(work/'operation.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    config=json.loads((work/'config.json').read_text());e1lib.HOOK=Reporter();banner(a.command,work);started=time.time()
    def ssh(mode):
        lincos='lincos_port' in config
        port=(config['stock_port'] if lincos else 22222) if mode=='stock' else 2223 if mode=='recovery' else 22
        host='127.0.0.1' if mode=='stock' and not lincos else config['nas_ip']
        return ['ssh','-o','BatchMode=yes','-o','ConnectTimeout=5','-o','ServerAliveInterval=15','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(work/(mode+'-known_hosts')),'-i',str(work/'owner-key'),'-p',str(port),'root@'+host]
    def remote(mode,command,**kw):return subprocess.run(ssh(mode)+[command],check=True,**kw)
    def send(mode,local,dest):
        with open(local,'rb') as f:remote(mode,'cat > '+shlex.quote(dest),stdin=f)
    def device(mode,request):
        for name in ('e1lib.py','progress.py','device.py'):send(mode,BASE/name,'/tmp/'+name)
        proc=subprocess.Popen(ssh(mode)+['python3 /tmp/device.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        output,errors=exchange(proc,lambda f:f.write(json.dumps(request)))
        require(proc.returncode==0,'NAS refused or failed '+request['action']+': '+(''.join(errors).strip().splitlines() or ['no message'])[-1])
        lines=output.splitlines()
        for line in lines[:-1]:print(line,flush=True)
        return json.loads(lines[-1])
    def exchange(proc,feed):
        # Read both outputs while sending, so that neither side can block the other.
        output,errors=[],[]
        readers=[threading.Thread(target=lambda:output.append(proc.stdout.read())),threading.Thread(target=lambda:errors.extend(relay(proc.stderr,e1lib.HOOK)))]
        for t in readers:t.start()
        try:feed(proc.stdin);proc.stdin.close()
        except BrokenPipeError:pass
        finally:
            for t in readers:t.join()
            proc.wait()
        return output[0],errors
    def plan():return json.loads((work/'plan.json').read_text())
    def manifest():return json.loads((work/'build/manifest.json').read_text())
    def backup_guard():
        b=json.loads((work/'backup/manifest.json').read_text());require(b['emmc_cid']==plan()['emmc_cid'] and b['full']['verified'],'Backup does not match this device')
        verify_full(b['full'])
        for name,expected in stock_hashes(plan()).items():require(sha(work/'backup'/name)==expected,'Unsupported or damaged stock '+name)
    def backup_manifest():return json.loads((work/'backup/manifest.json').read_text())
    def require_proof(name):
        # The recovery that was verified must still be the running one.
        current=device('recovery',{'action':'probe'});proof=json.loads((work/name).read_text())
        require(current['boot_id']==proof['boot_id'],'Boot changed since verification; run the appropriate verify command again')
    def stream_full(mode,dev,final):
        # Compress on the NAS while hashing the exact uncompressed stream. Re-read the stored gzip locally.
        code="""import gzip,hashlib,json,sys,time
h=hashlib.sha256();n=0
t=time.time()
with open('@DEV@','rb') as f,gzip.GzipFile(fileobj=sys.stdout.buffer,mode='wb',compresslevel=1,mtime=0) as z:
 while True:
  b=f.read(4194304)
  if not b:break
  z.write(b);h.update(b);n+=len(b)
  if time.time()-t>=1:t=time.time();print('@MARK@'+json.dumps(['Copying the eMMC',n,@TOTAL@]),file=sys.stderr,flush=True)
print(json.dumps({'bytes':n,'sha256':h.hexdigest()}),file=sys.stderr)
""".replace('@DEV@',dev).replace('@MARK@',MARK).replace('@TOTAL@',str(plan()['emmc_size']))
        partial=final.with_name(final.name+'.partial');require(not partial.exists(),'Partial full backup exists')
        print('Copying the eMMC, compressed by the NAS. The first part is the slowest; empty areas go faster.',flush=True)
        with partial.open('xb') as f:
            proc=subprocess.Popen(ssh(mode)+['python3 -c '+shlex.quote(code)],stdout=f,stderr=subprocess.PIPE)
            errors=relay(proc.stderr,e1lib.HOOK);proc.wait();require(proc.returncode==0,'Backup stream failed: '+''.join(errors));f.flush();os.fsync(f.fileno())
        source=json.loads(errors[-1]);h=hashlib.sha256();n=0
        with gzip.open(partial,'rb') as f:
            while b:=f.read(8388608):h.update(b);n+=len(b);e1lib.report('Checking the saved copy',n,plan()['emmc_size'])
        require(n==plan()['emmc_size']==source['bytes'] and h.hexdigest()==source['sha256'],'Full backup verification failed')
        partial.rename(final);return dict(verified=True,file=str(final),raw=False,raw_bytes=n,raw_sha256=h.hexdigest(),compressed_sha256=sha(final))
    if a.command=='root':
        subprocess.run([sys.executable,str(BASE/('root-lincos.py' if 'lincos_port' in config else 'root-stock.py')),str(work)],check=True)
        probe=device('stock',{'action':'identify'});firmware=identify_firmware(probe['hashes'])
        require(probe['stock'] and 'androidboot.slot_suffix=_b' in probe['cmdline'] and probe['slot_b'][2]==1,'Supported start is successful stock slot B; do not force an untested slot')
        if (work/'plan.json').exists():
            require(plan()['emmc_cid']==probe['emmc_cid'],'This work directory belongs to another NAS')
            require(plan()['firmware']==firmware,'Stock firmware changed since this work directory was created; start again with a new one and a new backup')
        else:
            require(re.fullmatch('[0-9a-f]{32}',probe['emmc_cid']),'Unexpected CID')
            require(re.fullmatch('(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',probe['factory_mac']),'Unexpected MAC')
            save(work/'plan.json',dict(config,emmc_cid=probe['emmc_cid'],factory_mac=probe['factory_mac'],root_uuid=str(uuid.uuid4()),firmware=firmware,emmc_size=probe['emmc_size'],root_partition_partuuid=probe['root_partuuid'],root_partition_size=probe['root_size'],root_partition_number=19,root_label='debian-root'))
        save(work/'stock-probe.json',probe);print(json.dumps(probe,indent=2))
    elif a.command=='probe':print(json.dumps(device('stock',{'action':'probe'}),indent=2))
    elif a.command=='backup' and a.from_image:
        image=a.from_image.expanduser().resolve();source=json.loads((image.parent/'manifest.json').read_text());dest=work/'backup'
        require(source['cid']==plan()['emmc_cid'],'Image belongs to another NAS');require(not dest.exists(),'Backup already exists; do not overwrite')
        full=dict(verified=True,file=str(image),raw=True,raw_bytes=image.stat().st_size,raw_sha256=source['images']['mmcblk2']['sha256'])
        require(full['raw_bytes']==plan()['emmc_size'],'Image size differs from the eMMC');print('Checking the full image...',flush=True);verify_full(full)
        tmp=work/'backup.partial';require(not tmp.exists(),'Partial backup exists: inspect and move it before retrying');tmp.mkdir();records={}
        with image.open('rb') as f:
            parts=read_gpt(f);require(parts[19][2]==plan()['root_partition_size'] and parts[19][3]==plan()['root_partition_partuuid'],'Image has another partition layout')
            numbers=[n for n,part in sorted(parts.items()) if part[0] in CRITICAL]
            require({parts[n][0] for n in numbers}==set(CRITICAL),'Image lacks a critical partition')
            live=device('stock',{'action':'hash-partitions','plan':plan(),'partitions':numbers})
            for n in numbers:
                name,offset,size,_=parts[n];target=tmp/(name+'.img');extract(f,offset,size,target);digest=sha(target)
                require(digest==live[str(n)],'The NAS changed since this image was made: '+name);records[target.name]={'sha256':digest,'bytes':size};print('Imported and compared with the NAS: '+name,flush=True)
        for name in ('mmcblk2boot0','mmcblk2boot1'):
            target=tmp/(name+'.img');shutil.copyfile(image.parent/target.name,target);digest=sha(target)
            require(digest==source['images'][name]['sha256']==remote('stock','sha256sum /dev/block/'+name,capture_output=True,text=True).stdout.split()[0],'Boot area mismatch: '+name)
            records[target.name]={'sha256':digest,'bytes':target.stat().st_size}
        require(identify_firmware({k:v['sha256'] for k,v in records.items()})==plan()['firmware'],'Image has another firmware');template_boot(tmp)
        save(tmp/'manifest.json',dict(emmc_cid=plan()['emmc_cid'],critical=records,full=full,note='Live mounted stock eMMC, not an offline filesystem-consistent snapshot'));tmp.rename(dest)
        print('Backup imported. The full image stays at '+str(image)+'; keep it there.')
    elif a.command=='backup-offline':
        backup_guard();require((work/'verified-a.json').is_file(),'Verify RAM A first');require_proof('verified-a.json')
        b=backup_manifest();require('offline' not in b,'Offline backup already completed; do not overwrite')
        require(shutil.disk_usage(work).free>=80*1024**3,'At least 80 GiB free required for conservative full-backup capacity')
        full=stream_full('recovery','/dev/mmcblk0',work/'backup/emmc-full-offline.img.gz')
        with open_full(full) as f:
            for n,(name,offset,size,_) in sorted(read_gpt(f).items()):
                # misc and boot A hold the recovery trial at this point; everything else must still be stock.
                if name in CRITICAL and name not in ('misc','boot_a'):require(region_sha(f,offset,size)==b['critical'][name+'.img']['sha256'],'Offline backup differs from the stock backup: '+name)
        b['offline']=full;save(work/'backup/manifest.json',b);print('Offline backup stored, verified and matched with the stock partitions.')
    elif a.command=='restore-stock':
        require(a.write!=a.dry_run,'Choose --dry-run or --write');backup_guard();b=backup_manifest();source=b['full'] if a.source=='live' else b.get('offline')
        require(source,'No offline backup. Run backup-offline, or accept the live copy with --source live')
        require((work/'verified-a.json').is_file(),'Verify RAM A first');require_proof('verified-a.json')
        report=work/'restore-dry-run.json'
        if a.dry_run:
            verify_full(source);restored={}
            with open_full(source) as f:
                parts=read_gpt(f);require(parts[15][0]=='metadata' and parts[19][0]=='userdata' and parts[19][2]==plan()['root_partition_size'] and parts[19][3]==plan()['root_partition_partuuid'],'Backup has another partition layout')
                for n in (15,19):print('Hashing '+parts[n][0]+' in the backup...',flush=True);restored[str(n)]=dict(offset=parts[n][1],bytes=parts[n][2],sha256=region_sha(f,*parts[n][1:3]))
            current=device('recovery',{'action':'hash-partitions','plan':plan(),'partitions':STATIC})
            for n in STATIC:require(current[str(n)]==b['critical'][parts[n][0]+'.img']['sha256'],'A partition this tool never writes has changed: '+parts[n][0])
            save(report,dict(source=a.source,raw_sha256=source['raw_sha256'],emmc_cid=plan()['emmc_cid'],restored=restored))
            print('Dry run passed; nothing was written. --write will replace userdata (p19), metadata (p15), boot B and the A/B fields.\nEverything now in eMMC userdata will be lost. CID: '+plan()['emmc_cid']);return
        require(report.is_file(),'Run restore-stock --dry-run first');checked=json.loads(report.read_text())
        require(checked['source']==a.source and checked['raw_sha256']==source['raw_sha256'] and checked['emmc_cid']==plan()['emmc_cid'],'Dry run does not match; run it again')
        require(a.erase_emmc_userdata==plan()['emmc_cid'],'Erase CID does not match');verify_full(source)
        for name in ('e1lib.py','progress.py','device.py'):send('recovery',BASE/name,'/tmp/'+name)
        with open_full(source) as f:
            for n in (15,19):
                part=checked['restored'][str(n)];label='Writing '+{15:'metadata',19:'userdata'}[n];print('Restoring p'+str(n)+'...',flush=True)
                proc=subprocess.Popen(ssh('recovery')+['python3 /tmp/device.py restore-partition'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                def feed(pipe):
                    pipe.write(json.dumps(dict(plan=plan(),partition=n,bytes=part['bytes'],sha256=part['sha256'],erase_cid=a.erase_emmc_userdata)).encode()+b'\n');sent=0
                    for frame in frames(f,part['offset'],part['bytes']):pipe.write(frame);sent=min(sent+4194304,part['bytes']);e1lib.report(label,sent,part['bytes'])
                output,errors=exchange(proc,feed)
                require(proc.returncode==0 and json.loads(output)['sha256']==part['sha256'],'Restore of p'+str(n)+' failed: '+(''.join(errors).strip().splitlines() or ['no message'])[-1]+'. Recovery A is still selected: fix the cause and repeat the same command')
        print('The NAS now checks the written data a second time, then writes boot B.',flush=True)
        send('recovery',work/'backup/boot_b.img','/tmp/e1-boot-b.img')
        result=device('recovery',dict(action='restore-boot',plan=plan(),manifest=manifest(),restored={n:v['sha256'] for n,v in checked['restored'].items()}))
        save(work/'staged-restore-stock.json',result);print(json.dumps(result,indent=2));print('LincOS restored; B has two tries and recovery A stays as fallback. No automatic reboot. Use the explicit reboot command next.')
    elif a.command=='backup':
        require(shutil.disk_usage(work).free>=80*1024**3,'At least 80 GiB free required for conservative full-backup capacity')
        probe=device('stock',{'action':'probe'});require(probe['emmc_cid']==plan()['emmc_cid'] and probe['stock'],'Unexpected device')
        dest=work/'backup';dest.mkdir(exist_ok=True);require(not (dest/'manifest.json').exists(),'Backup already completed; do not overwrite')
        records={}
        parts=CRITICAL+['mmcblk2boot0','mmcblk2boot1']
        for name in parts:
            dev='/dev/block/by-name/'+name;target=dest/(name+'.img');require(not target.exists(),'Partial backup exists: inspect and move it before retrying')
            size=int(remote('stock','blockdev --getsize64 '+dev,capture_output=True,text=True).stdout);require(0<size<=512*1024*1024,'Unexpected critical partition size')
            with target.open('xb') as f:remote('stock','dd if='+dev+' bs=4M status=none',stdout=f)
            digest=remote('stock','sha256sum '+dev,capture_output=True,text=True).stdout.split()[0]
            require(target.stat().st_size==size and sha(target)==digest,'Critical backup mismatch: '+name)
            records[target.name]={'sha256':digest,'bytes':size};print('Backed up and verified '+name,flush=True)
        require(identify_firmware({k:v['sha256'] for k,v in records.items()})==plan()['firmware'],'Stock firmware changed; stopped before any partition write')
        remote('stock','sfdisk --dump /dev/block/mmcblk2',stdout=(dest/'partition-table.txt').open('w'))
        full=stream_full('stock','/dev/block/mmcblk2',dest/'emmc-full-live.img.gz')
        save(dest/'manifest.json',dict(emmc_cid=plan()['emmc_cid'],critical=records,full=full,note='Live mounted stock eMMC, not an offline filesystem-consistent snapshot'))
        print('Full backup stored and decompression/hash verified.')
    elif a.command=='build':
        backup_guard()
        if sys.platform=='darwin' or 'VERSION_ID="13"' not in Path('/etc/os-release').read_text():container_build(work)
        else:subprocess.run(['sudo',sys.executable,str(BASE/'build.py'),str(work)],check=True)
    elif a.command in ('stage-a','stage-b','install','return-stock','recovery-a','finish-restore'):
        require(a.write,'No write performed. Review the README, then repeat this explicit stage with --write.')
        backup_guard();mode='stock' if a.command in ('stage-a','finish-restore') else 'recovery';request=dict(action=a.command,plan=plan(),manifest=manifest(),backup=json.loads((work/'backup/manifest.json').read_text()))
        if a.command=='stage-b':
            require((work/'verified-a.json').is_file() and (work/'verified-stock-roundtrip.json').is_file(),'Verify RAM A and its normal reboot to stock before replacing B')
            require('offline' in backup_manifest() and (work/'verified-restore.json').is_file(),'Prove the way back first: backup-offline, restore-stock, then verify-restore')
        if a.command=='recovery-a':require((work/'verified-b.json').is_file(),'Verify recovery B boot first')
        if a.command=='finish-restore':
            require((work/'verified-restore.json').is_file(),'Run verify-restore first');send(mode,work/'backup/boot_a.img','/tmp/e1-boot-a.img')
            with (work/'backup/misc.img').open('rb') as f:f.seek(2048);request['slots']=read_ab(f.read(512))
        if a.command=='install':
            require((work/'verified-b.json').is_file(),'Verify recovery B boot first')
            request.update(erase_cid=a.erase_emmc_userdata,epoch=int(time.time()))
            require(a.erase_emmc_userdata==plan()['emmc_cid'],'Erase CID does not match')
            for name,dest in [('rootfs.tar.gz','/tmp/e1-rootfs.tar.gz'),('installed.img','/tmp/e1-installed.img')]:send(mode,work/'build'/name,dest)
        elif a.command in ('stage-a','stage-b','recovery-a'):send(mode,work/'build/recovery.img','/tmp/e1-recovery.img')
        if a.command in ('stage-b','install','recovery-a'):
            current=device(mode,{'action':'probe'});proof=json.loads((work/('verified-a.json' if a.command=='stage-b' else 'verified-b.json')).read_text())
            require(current['boot_id']==proof['boot_id'],'Boot changed since verification; run the appropriate verify command again')
        result=device(mode,request);save(work/('staged-'+a.command+'.json'),result);print(json.dumps(result,indent=2));print('No automatic reboot. Use the explicit reboot command next.')
    elif a.command=='reboot':
        mode=a.source;probe=device(mode,{'action':'probe'});require(probe['emmc_cid']==plan()['emmc_cid'],'Wrong NAS')
        save(work/'last-reboot.json',dict(previous_boot_id=probe['boot_id'],source=mode,time=int(time.time())))
        cmd='chroot /proc/1/root /system/bin/reboot' if mode=='stock' else '/bin/busybox reboot -f' if mode=='recovery' else 'systemctl reboot'
        result=subprocess.run(ssh(mode)+[cmd]);require(result.returncode in (0,255),'Reboot command failed')
        if a.no_wait:print('Reboot requested. Run the matching verify command once the NAS is back.')
        else:wait_after_reboot(work,config['nas_ip'],mode,a.timeout)
    elif a.command=='verify-stock':
        old=json.loads((work/'staged-return-stock.json').read_text())['previous_boot_id'];current=device('stock',{'action':'probe'})
        require(current['boot_id']!=old and current['emmc_cid']==plan()['emmc_cid'] and current['stock'] and 'androidboot.slot_suffix=_b' in current['cmdline'],'Stock roundtrip not verified')
        save(work/'verified-stock-roundtrip.json',current);print('Normal recovery-A to stock-B roundtrip verified.')
    elif a.command=='verify-restore':
        old=json.loads((work/'staged-restore-stock.json').read_text())['previous_boot_id'];current=device('stock',{'action':'probe'})
        require(current['boot_id']!=old and current['emmc_cid']==plan()['emmc_cid'] and current['stock'] and 'androidboot.slot_suffix=_b' in current['cmdline'],'Restored LincOS not verified')
        require(current['slot_b'][2]==1,'LincOS runs but has not marked its slot successful yet; wait a few minutes and repeat')
        save(work/'verified-restore.json',current);print('LincOS restored from backup and booted. Check your settings and shares in its web interface too.')
    elif a.command.startswith('verify-'):
        mode='installed' if a.command=='verify-debian' else 'recovery';slot='b' if a.command=='verify-b' else 'a'
        previous=json.loads((work/'last-reboot.json').read_text())['previous_boot_id']
        result=device(mode,dict(action='verify',plan=plan(),mode=mode,slot=slot,previous_boot_id=previous))
        save(work/('verified-'+('debian' if mode=='installed' else slot)+'.json'),result);print(json.dumps(result,indent=2))
    elif a.command=='finish':
        require((work/'verified-debian.json').is_file(),'Verify installed Debian boot first')
        sw=software(config.get('software',DEFAULT_SOFTWARE),prompt=False)
        if sw!=config.get('software'):config['software']=sw;save(work/'config.json',config)
        subprocess.run([sys.executable,str(BASE/'finish.py'),str(work),json.dumps(sw)],check=True)
    elif a.command=='status':
        checklist(work)
        if a.details:
            for name in sorted(work.glob('*.json')):
                if name.name!='credentials.json':print(name.name+': '+name.read_text())
    if a.command not in ('status','probe'):print(f'Finished in {int(time.time()-started)//60} min {int(time.time()-started)%60} s.')
# Each environment answers on its own port: RAM recovery SSH, stock ADB / LincOS web UI, installed Debian SSH.
ENVIRONMENTS=[(2223,'recovery','RAM recovery'),(5555,'stock','stock Android'),(50080,'stock','stock Android'),(22,'installed','installed Debian')]
NEXT={'recovery':'verify-a (or verify-b if you just ran stage-b)','stock':'root (to reopen root SSH; with ADB, re-enable Wireless debugging on the NAS first if it cannot connect), then verify-stock','installed':'verify-debian'}
EXPECTED={'recovery-a':('recovery','verify-a'),'restore-stock':('stock','root, then verify-restore'),'stage-a':('recovery','verify-a'),'return-stock':('stock','root (with ADB, re-enable Wireless debugging on the NAS first if it cannot connect), then verify-stock'),'stage-b':('recovery','verify-b'),'install':('installed','verify-debian')}
def detect(ip):
    for port,mode,label in ENVIRONMENTS:
        try:socket.create_connection((ip,port),timeout=2).close();return mode,label
        except OSError:pass
def wait_after_reboot(work,ip,source,timeout):
    staged=sorted(work.glob('staged-*.json'),key=lambda f:f.stat().st_mtime)
    expected=EXPECTED.get(staged[-1].stem[7:]) if staged and source!='installed' else None
    # Let the old environment shut down first, so it isn't mistaken for the new one.
    print('Reboot requested. Waiting for the NAS to shut down...',flush=True);time.sleep(15)
    gone=time.time()+60
    while time.time()<gone and (old:=detect(ip)) and old[0]==source:time.sleep(3)
    while True:
        print(f'Waiting up to {timeout//60} minutes for the NAS to come back...',flush=True)
        deadline=time.time()+timeout;note=time.time()+30
        while time.time()<deadline:
            found=detect(ip)
            if found:
                mode,label=found;print('The NAS is back in '+label+'.')
                if expected and mode!=expected[0]:
                    print('Note: this stage expected '+dict((m,l) for _,m,l in ENVIRONMENTS)[expected[0]]+'. The bootloader fell back to the other slot, which is the safety net working. Nothing was lost; check the stage output before retrying.')
                print('Next: python3 e1-migrate.py --work "'+str(work)+'" '+(expected[1] if expected and mode==expected[0] else NEXT[mode]));return
            if time.time()>=note:print(f'  still waiting ({int(deadline-time.time())}s left)',flush=True);note+=30
            time.sleep(5)
        print('''
  ========================================================================
   The NAS hasn't come back. The E1 sometimes hangs on a software restart.

   1. Unplug the NAS's power cable. The front button does NOT fully
      cut power.
   2. Wait 10 seconds.
   3. Plug it back in and switch it on.

   A power cycle is safe at every stage: the bootloader starts either
   the new boot slot or the known-good slot B, and this tool will tell
   you which one came back.
  ========================================================================''')
        if not sys.stdin.isatty():raise SystemExit('Power-cycle the NAS, then run the matching verify command.')
        input('Press Enter once the NAS is plugged back in and switched on... ')
def container_build(work):
    """macOS, or Linux other than Debian 13: build.py needs Debian 13, so run it in a throwaway privileged Debian 13 ARM64 container.
    Only the public key, plan and three stock boot images go in; only the transport artifacts come out."""
    require(shutil.which('docker'),'Building on this helper needs Docker (on macOS: Docker Desktop, OrbStack or Colima)')
    require(subprocess.run(['docker','info'],capture_output=True).returncode==0,'Start Docker (or OrbStack/Colima) before building')
    out=work/'build';require(not out.exists(),'Build directory exists; preserve it and choose a fresh work build directory before retrying')
    stage=work/'container-build';require(not stage.exists(),'Leftover container-build directory; inspect and remove it before retrying')
    (stage/'in/backup').mkdir(parents=True);(stage/'out').mkdir()
    for name in ('plan.json','owner-key.pub'):shutil.copy2(work/name,stage/'in'/name)
    for name in {*STOCK,'boot_a.img'}:shutil.copy2(work/'backup'/name,stage/'in/backup'/name)
    # The build root stays on the container's own Linux filesystem: macOS file sharing cannot hold its ownership, device nodes or xattrs.
    script=('set -eu; apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3 >/dev/null; '
        'mkdir -m 700 /work; cp -a /stage/in/. /work/; python3 /toolkit/build.py /work; '
        'cp /work/build/manifest.json /work/build/recovery.img /work/build/installed.img /work/build/rootfs.tar.gz /work/installed-known_hosts /work/recovery-known_hosts /stage/out/; chown -R '+str(os.getuid())+':'+str(os.getgid())+' /stage/out')
    # An x86-64 Linux helper runs an x86-64 container and emulates only the ARM64 build root, through the host's QEMU handler (read-only).
    binfmt='/proc/sys/fs/binfmt_misc';native=sys.platform!='darwin' and os.uname().machine=='x86_64'
    if native:require(Path(binfmt,'qemu-aarch64').is_file(),'ARM64 emulation is missing on this helper: sudo apt install qemu-user-binfmt')
    options=['--platform','linux/amd64' if native else 'linux/arm64']
    if native:script='mount -t binfmt_misc binfmt_misc '+binfmt+' && mount -o remount,bind,ro '+binfmt+' && '+script
    print('Building inside a temporary Debian 13 container.',flush=True)
    subprocess.run(['docker','run','--rm','--privileged',*options,'-v',str(BASE)+':/toolkit:ro','-v',str(stage)+':/stage','debian:trixie','sh','-c',script],check=True)
    record=json.loads((stage/'out/manifest.json').read_text())
    for name,expected in (('recovery.img',record['recovery']),('installed.img',record['installed'])):require(image_record(stage/'out'/name)==expected,'Copied '+name+' does not match the build manifest')
    require(sha(stage/'out/rootfs.tar.gz')==record['rootfs']['sha256'],'Copied rootfs.tar.gz does not match the build manifest')
    out.mkdir(mode=0o700)
    for name in ('manifest.json','recovery.img','installed.img','rootfs.tar.gz'):(stage/'out'/name).rename(out/name)
    for name in ('installed-known_hosts','recovery-known_hosts'):(stage/'out'/name).rename(work/name)
    shutil.rmtree(stage);print('Build artifacts verified and copied into '+str(out)+'. No NAS partitions were written.')
if __name__=='__main__':main()

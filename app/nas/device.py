#!/usr/bin/env python3
"""Internal remote helper. Writes only the fixed E1 partition targets after guards."""
import fcntl,json,os,struct,subprocess,sys,time
from pathlib import Path
import e1lib
from e1lib import *
from progress import nas_hook
def probe():
    stock=Path('/dev/block/mmcblk2').exists()
    dev='/dev/block/mmcblk2' if stock else '/dev/mmcblk0'
    sysdev='mmcblk2' if stock else 'mmcblk0'
    require(os.geteuid()==0,'Root required')
    require(b'tvd8322r' in Path('/sys/firmware/devicetree/base/compatible').read_bytes().lower(),'Unsupported board')
    emmc_size=int(run('blockdev','--getsize64',dev));root_size=int(run('blockdev','--getsize64',dev+'p19'))
    require(EMMC_RANGE[0]<=emmc_size<=EMMC_RANGE[1],'Unsupported eMMC capacity')
    for n,name in PARTITIONS.items():
        require('PARTNAME='+name in Path('/sys/class/block/'+sysdev+'p'+str(n)+'/uevent').read_text().splitlines(),'Unsupported partition layout: p'+str(n)+' is not '+name)
    root_partuuid=run('blkid','-s','PARTUUID','-o','value',dev+'p19').lower()
    for n in (11,12):require(int(run('blockdev','--getsize64',dev+'p'+str(n)))==BOOT_SIZE,'Unsupported boot partition')
    with open(dev+'p6','rb') as f:f.seek(2048);a,b=read_ab(f.read(512))
    return dict(stock=stock,device=dev,emmc_size=emmc_size,root_size=root_size,root_partuuid=root_partuuid,emmc_cid=Path('/sys/block/'+sysdev+'/device/cid').read_text().strip(),factory_mac=Path('/sys/class/net/eth0/address').read_text().strip(),cmdline=Path('/proc/cmdline').read_text().strip(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),slot_a=a,slot_b=b,root_source=run('findmnt','-n','-o','SOURCE','/') if not stock and Path('/usr/bin/findmnt').exists() else None)
def check_identity(p,plan):
    require(p['emmc_cid']==plan['emmc_cid'],'eMMC identity mismatch')
    for key,planned in (('emmc_size','emmc_size'),('root_size','root_partition_size'),('root_partuuid','root_partition_partuuid')):
        require(p[key]==plan[planned],'Partition geometry changed: '+key)
def require_recovery(p,plan,slot=None):
    require(not p['stock'],'Expected Linux recovery')
    require(Path('/etc/e1-recovery').read_text().strip()==plan['root_uuid'],'Not expected RAM recovery')
    require(not any(x.split()[0].startswith('/dev/') for x in Path('/proc/mounts').read_text().splitlines()),'Recovery must not have disks mounted')
    if slot:require('androidboot.slot_suffix=_'+slot in p['cmdline'],'Expected RAM recovery in slot '+slot.upper())
def operate():
    request=json.load(sys.stdin);action=request['action'];p=probe()
    if action=='probe': print(json.dumps(p));return
    if action=='identify':
        require(p['stock'],'Expected stock Android')
        print(json.dumps(dict(p,hashes={'boot_b.img':sha(p['device']+'p12'),'uboot_b.img':sha(p['device']+'p3'),'dtbo_b.img':sha(p['device']+'p8')})));return
    plan=request['plan'];check_identity(p,plan)
    if action=='hash-partitions':
        print(json.dumps({str(n):sha(p['device']+'p'+str(int(n))) for n in request['partitions']}));return
    if action=='verify':
        mode=request['mode'];require(not p['stock'],'Expected Linux')
        require('androidboot.slot_suffix=_'+request['slot'] in p['cmdline'],'Wrong boot slot')
        require(p['boot_id']!=request['previous_boot_id'],'No new boot observed')
        require(Path('/sys/firmware/devicetree/base/compatible').read_bytes().startswith(b'techvision,tvd8322r\0'),'Wrong board DT')
        if mode=='installed':
            require(run('findmnt','-n','-o','UUID','/')==plan['root_uuid'],'Wrong root UUID')
            subprocess.run(['systemctl','is-active','--quiet','ssh','lincstation-boot-success'],check=True)
        else:
            require(Path('/etc/e1-recovery').read_text().strip()==plan['root_uuid'],'Not the expected RAM recovery')
            require(not any(x.split()[0].startswith('/dev/') for x in Path('/proc/mounts').read_text().splitlines()),'A disk is mounted in recovery')
        print(json.dumps(p));return
    stock=stock_hashes(plan);manifest=request['manifest'];dev=p['device'];misc=dev+'p6';aa=dev+'p11';bb=dev+'p12';recovery=manifest['recovery'];image=manifest['installed']
    if action=='stage-a':
        require(p['stock'] and 'androidboot.slot_suffix=_b' in p['cmdline'],'Start from stock slot B')
        require(p['slot_b'][2]==1,'Stock B is not successful')
        require(sha(bb)==stock['boot_b.img'],'Unknown stock boot B')
        require(sha(dev+'p3')==stock['uboot_b.img'],'Unknown stock U-Boot B')
        require(sha(dev+'p8')==stock['dtbo_b.img'],'Unknown stock DTBO B')
        # [0,0,0,0] is the mark this program puts on A before writing it: an interrupted write may be repeated.
        require(p['slot_a']==[0,0,0,0] or sha(aa) in (request['backup']['critical']['boot_a.img']['sha256'],recovery['padded_sha256']),'Boot A changed since backup')
        write_ab(misc,[0,0,0,0],[15,0,1,0]);write_image(aa,'/tmp/e1-recovery.img',recovery)
        write_ab(misc,[15,2,0,0],[14,0,1,0])
    elif action=='finish-restore':
        # Stock is running again: put the original boot A and slot fields back.
        require(p['stock'] and 'androidboot.slot_suffix=_b' in p['cmdline'],'Start from restored stock slot B')
        require(p['slot_b'][2]==1,'Stock B has not marked itself successful yet')
        require(sha(bb)==stock['boot_b.img'],'Unknown stock boot B')
        record=request['backup']['critical']['boot_a.img'];require(sha('/tmp/e1-boot-a.img')==record['sha256'],'Boot A backup mismatch')
        write_ab(misc,[0,0,0,0],[15,0,1,0])
        write_image(aa,'/tmp/e1-boot-a.img',dict(record,padded_sha256=record['sha256']))
        write_ab(misc,*request['slots'])
    else:
        require_recovery(p,plan)
        if action=='return-stock':
            require('androidboot.slot_suffix=_a' in p['cmdline'],'Expected RAM A')
            require(sha(bb)==stock['boot_b.img'],'Stock B changed')
            write_ab(misc,[0,0,0,0],[15,0,1,0])
        elif action=='stage-b':
            require('androidboot.slot_suffix=_a' in p['cmdline'],'Expected RAM A')
            require(sha(aa)==recovery['padded_sha256'],'Recovery A changed')
            # An interrupted earlier attempt leaves B half written and marked unusable: writing it again is the way out.
            # B may also hold the complete recovery already, if the restart did not happen.
            require(p['slot_b']==[0,0,0,0] or sha(bb) in (stock['boot_b.img'],recovery['padded_sha256']),'B is no longer original stock; stop for inspection')
            # The running, verified recovery A remains the fallback while B is written.
            write_ab(misc,[15,0,1,0],[0,0,0,0]);write_image(bb,'/tmp/e1-recovery.img',recovery)
            write_ab(misc,[14,0,1,0],[15,2,0,0])
        elif action=='recovery-a':
            # From RAM B (Debian installed): put recovery in A, so that B can be given back to stock.
            require('androidboot.slot_suffix=_b' in p['cmdline'],'Expected RAM B')
            require(sha(bb)==recovery['padded_sha256'],'Recovery B changed')
            write_ab(misc,[0,0,0,0],[15,0,1,0]);write_image(aa,'/tmp/e1-recovery.img',recovery)
            write_ab(misc,[15,2,0,0],[14,0,1,0])
        elif action=='restore-boot':
            require('androidboot.slot_suffix=_a' in p['cmdline'],'Expected RAM A')
            require(sha(aa)==recovery['padded_sha256'],'Recovery A changed')
            require(sha('/tmp/e1-boot-b.img')==stock['boot_b.img'],'Stock boot B backup mismatch')
            for n,expected in request['restored'].items():
                require(n in ('15','19') and sha(dev+'p'+n)==expected,'Restored partition p'+n+' does not match the backup')
            write_ab(misc,[15,0,1,0],[0,0,0,0])
            write_image(bb,'/tmp/e1-boot-b.img',dict(sha256=stock['boot_b.img'],padded_sha256=stock['boot_b.img']))
            # Stock gets two tries; the running recovery stays bootable if it fails.
            write_ab(misc,[14,0,1,0],[15,2,0,0])
        elif action=='install':
            require(request.get('erase_cid')==plan['emmc_cid'],'Explicit matching erase CID required')
            require('androidboot.slot_suffix=_b' in p['cmdline'],'Install only from RAM B')
            # An attempt interrupted at the very end leaves A complete, or half written and marked unusable. B is the running system.
            require(sha(bb)==recovery['padded_sha256'] and (sha(aa) in (recovery['padded_sha256'],image['padded_sha256']) or p['slot_a']==[0,0,0,0]),'Both recovery slots must verify')
            require(sha('/tmp/e1-rootfs.tar.gz')==manifest['rootfs']['sha256'],'Root archive mismatch')
            require(sha('/tmp/e1-installed.img')==image['sha256'],'Installed image mismatch')
            require(sha('/tmp/e1-overlay.tar.gz')==manifest['overlay']['sha256'],'Settings archive mismatch')
            rootdev=dev+'p19'
            subprocess.run(['umount','/mnt/debian'],stderr=subprocess.DEVNULL)
            write_ab(misc,[14,0,1,0],[15,0,1,0])
            subprocess.run(['date','-u','-s','@'+str(request['epoch'])],check=True)
            subprocess.run(['mkfs.ext4','-F','-m','1','-L','debian-root','-U',plan['root_uuid'],rootdev],check=True)
            mount=Path('/mnt/debian');mount.mkdir(exist_ok=True)
            subprocess.run(['mount','-t','ext4',rootdev,str(mount)],check=True)
            try:
                subprocess.run(['tar','--numeric-owner','--acls','--xattrs','-xzf','/tmp/e1-rootfs.tar.gz','-C',str(mount)],check=True)
                subprocess.run(['tar','--numeric-owner','-xzf','/tmp/e1-overlay.tar.gz','-C',str(mount)],check=True)
                require(json.loads((mount/'etc/lincstation-install.json').read_text())==plan,'Wrong extracted plan')
                require((mount/'usr/lib/systemd/systemd').is_file(),'Missing systemd')
                require((mount/'root/.ssh/authorized_keys').stat().st_size>40,'Missing authorized key')
                require(run('blkid','-s','UUID','-o','value',rootdev)==plan['root_uuid'],'Root UUID mismatch');os.sync()
            finally:subprocess.run(['umount',str(mount)],check=True)
            subprocess.run(['e2fsck','-fn',rootdev],check=True)
            write_ab(misc,[0,0,0,0],[15,0,1,0]);write_image(aa,'/tmp/e1-installed.img',image)
            require(sha(bb)==recovery['padded_sha256'],'Recovery B changed')
            write_ab(misc,[15,2,0,0],[14,0,1,0])
        else:raise RuntimeError('Unknown action')
    os.sync();print(json.dumps({'action':action,'complete':True,'previous_boot_id':p['boot_id'],'reboot_required':True}))
def restore_partition():
    """stdin: one JSON line, then frames (offset, length, is_zero) + data. Writes only metadata (p15) or userdata (p19)."""
    f=sys.stdin.buffer;request=json.loads(f.readline());plan=request['plan'];p=probe();check_identity(p,plan);require_recovery(p,plan,'a')
    n=request['partition'];require(n in (15,19),'Refusing to restore this partition')
    require(request.get('erase_cid')==plan['emmc_cid'],'Explicit matching erase CID required')
    path=p['device']+'p'+str(n);size=int(run('blockdev','--getsize64',path));require(size==request['bytes'],'Partition size differs from the backup')
    def read(count):
        data=f.read(count);require(len(data)==count,'Restore stream was cut');return data
    position=0
    with open(path,'r+b',buffering=0) as out:
        while position<size:
            offset,length,zero=struct.unpack('>QIB',read(13))
            require(offset==position and 0<length<=4194304 and offset+length<=size,'Invalid restore frame')
            if zero:fcntl.ioctl(out,0x127f,struct.pack('=QQ',offset,length)) # BLKZEROOUT
            else:
                data=read(length);out.seek(offset);require(out.write(data)==length,'Short restore write')
            position+=length
        os.fsync(out.fileno())
    # restore-boot reads the whole partition back from the flash and compares it, before it lets LincOS start.
    print(json.dumps({'partition':n,'bytes':position,'complete':True}))
def main():
    e1lib.HOOK=nas_hook()
    with open('/tmp/e1-partition-operation.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        restore_partition() if sys.argv[1:]==['restore-partition'] else operate()
if __name__=='__main__':main()

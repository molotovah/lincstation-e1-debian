"""Turn the generic Linux images into images for one NAS, on the owner's PC."""
import gzip,hashlib,io,json,stat,tarfile,time,zipfile
from pathlib import Path
import bootimg
from e1lib import CPIO_END,KERNEL,STOCK_PARTS,cpio_records,image_record,require,save,sha
from remote import new_key
def digest(data):return hashlib.sha256(data).hexdigest()
def expand(text,plan):
    values={'@MAC@':plan['factory_mac'],'@ADDRESS@':plan['nas_ip']+'/'+str(plan['prefix']),'@GATEWAY@':plan['gateway'],'@ROOT_UUID@':plan['root_uuid'],'@CID@':plan['emmc_cid'],'@EPOCH@':str(int(time.time())),'@NAS_IP@':plan['nas_ip'],'@USER@':plan['user']}
    for token,value in values.items():text=text.replace(token,value)
    return text
def stock_parts(backup):
    """Logos and device-tree overlay from the owner's own LincOS backup."""
    for name in ('boot_b.img','boot_a.img'):
        try:parts=bootimg.unpack((Path(backup)/name).read_bytes());files=bootimg.resource_unpack(parts['second']);files['recovery_dtbo']=parts['recovery_dtbo']
        except (OSError,ValueError):continue
        if all(digest(files.get(k,b''))==v for k,v in STOCK_PARTS.items()):return files
    raise RuntimeError('This LincOS version is not supported: its boot image is unknown.')
def tar_gz(entries):
    """entries: (name, mode, bytes). Everything belongs to root."""
    raw=io.BytesIO()
    with tarfile.open(fileobj=raw,mode='w:gz',format=tarfile.PAX_FORMAT) as t:
        for name,mode,data in entries:
            i=tarfile.TarInfo('./'+name);i.mode=stat.S_IMODE(mode);i.mtime=int(time.time())
            if stat.S_ISDIR(mode):i.type=tarfile.DIRTYPE;t.addfile(i)
            else:i.size=len(data);t.addfile(i,io.BytesIO(data))
    return raw.getvalue()
F,X,P,D=(stat.S_IFREG|0o644),(stat.S_IFREG|0o755),(stat.S_IFREG|0o600),(stat.S_IFDIR|0o700)
def personalise(package,plan,backup,out,public,say=lambda text:None):
    """Write recovery.img, installed.img, overlay.tar.gz and manifest.json to a new folder; return the host keys."""
    out=Path(out);out.mkdir(parents=True);hosts={}
    with zipfile.ZipFile(package) as z:
        info=json.loads(z.read('manifest.json'));require(info['kernel']==KERNEL,'The Linux images do not match this app version')
        def part(name):
            data=z.read(name);require(digest(data)==info['files'][name]['sha256'],'Damaged Linux image: '+name);return data
        say('Reading the Linux images');stock=stock_parts(backup);kernel,dtb=part('kernel'),part('board.dtb');base=gzip.decompress(part('ramdisk-base.cpio.gz'))
        resource=bootimg.resource_pack({'rk-kernel.dtb':dtb,'logo.bmp':stock['logo.bmp'],'logo_kernel.bmp':stock['logo_kernel.bmp']})
        inits={kind:expand(part(kind+'-init').decode(),plan).encode() for kind in ('recovery','installed')}
        guide=expand(part('lincstation-readme.md').decode(),plan).encode()
    keys={}
    for mode in ('recovery','installed'):
        private,line=new_key('lincstation-'+mode);keys[mode]=(private.encode(),(line+'\n').encode());hosts[mode]=' '.join(line.split()[:2])
    device=[('etc/e1-recovery',F,(plan['root_uuid']+'\n').encode()),('etc/resolv.conf',F,('nameserver '+plan['dns']+'\n').encode()),('root/.ssh/authorized_keys',P,(public+'\n').encode()),
        ('etc/ssh/ssh_host_ed25519_key',P,keys['recovery'][0]),('etc/ssh/ssh_host_ed25519_key.pub',F,keys['recovery'][1])]
    record={'version':info['version'],'kernel':KERNEL,'emmc_cid':plan['emmc_cid'],'root_uuid':plan['root_uuid'],'rootfs':info['files']['rootfs.tar.gz']}
    for kind in ('recovery','installed'):
        say('Preparing the '+('recovery system' if kind=='recovery' else 'installed system'))
        extra=b''.join(cpio_records([(n,m,d,0,0) for n,m,d in [('init',X,inits[kind])]+device]+CPIO_END,first=1000000))
        ramdisk=gzip.compress(base+extra,compresslevel=1,mtime=0)
        line='console=ttyS2,1500000n8 earlycon=uart8250,mmio32,0xfe660000 '+('rdinit=/init init=/init ro panic=15 net.ifnames=0' if kind=='recovery' else 'root=UUID='+plan['root_uuid']+' rootfstype=ext4 rootwait rw panic=15 net.ifnames=0 rdinit=/init init=/sbin/init')
        (out/(kind+'.img')).write_bytes(bootimg.pack(kernel,ramdisk,resource,stock['recovery_dtbo'],dtb,line));record[kind]=image_record(out/(kind+'.img'))
    net=plan['nas_ip']+'/'+str(plan['prefix']);lib='usr/local/lib/lincstation/'
    text=lambda name,value,mode=F:(name,mode,value.encode())
    overlay=[text('etc/fstab','UUID='+plan['root_uuid']+' / ext4 defaults,noatime 0 1\n'),text('etc/lincstation-install.json',json.dumps(plan,indent=2)+'\n',P),
        ('root/.ssh',D,b''),('root/.ssh/authorized_keys',P,(public+'\n').encode()),('etc/ssh/ssh_host_ed25519_key',P,keys['installed'][0]),('etc/ssh/ssh_host_ed25519_key.pub',F,keys['installed'][1]),
        # After OpenMediaVault's own 10-netplan-eth0.link: only the first matching file counts.
        text('etc/systemd/network/50-lincstation.link','[Match]\nDriver=r8169\n[Link]\nNamePolicy=\nName=eth0\nMACAddressPolicy=none\nMACAddress='+plan['factory_mac']+'\n'),
        text('etc/systemd/network/80-lincstation.network','[Match]\nName=eth0\n[Network]\nAddress='+net+'\nGateway='+plan['gateway']+'\nDNS='+plan['dns']+'\n'),
        text('etc/network/interfaces','auto lo\niface lo inet loopback\n\nauto eth0\niface eth0 inet static\n    address '+net+'\n    gateway '+plan['gateway']+'\n    dns-nameservers '+plan['dns']+'\n'),
        ('usr/local/share/doc/lincstation/README.md',F,guide),(lib+'resource.img',F,resource),(lib+'recovery_dtbo',F,stock['recovery_dtbo']),(lib+'init',X,inits['installed']),
        (lib+'initramfs-device.tar.gz',P,tar_gz(device)),text(lib+'boot-manifest.json',json.dumps({k:record[k] for k in ('kernel','recovery','installed','emmc_cid','root_uuid')},indent=2)+'\n',P)]
    (out/'overlay.tar.gz').write_bytes(tar_gz(overlay));record['overlay']={'sha256':sha(out/'overlay.tar.gz'),'bytes':(out/'overlay.tar.gz').stat().st_size}
    save(out/'manifest.json',record);return hosts

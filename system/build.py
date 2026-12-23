#!/usr/bin/env python3
"""Build the generic Linux images: no address, key, password or other per-device data goes in.

Runs as root in a Debian 13 container (see .github/workflows/release.yml). The app adds the owner's data later."""
import gzip,json,os,re,shutil,stat,subprocess,sys,zipfile
from pathlib import Path
BASE=Path(__file__).resolve().parent;REPO=BASE.parent
def part(name):
    """A file of this folder, by its name: system/fan/lincstation-fan for 'lincstation-fan'."""
    return next(BASE.glob('*/'+name))
sys.path.insert(0,str(REPO/'app/nas'))
from e1lib import *

def build(out,version):
    machine=os.uname().machine;emulated=machine!='aarch64'
    require(os.geteuid()==0,'Build as root in a Debian 13 container')
    require(machine in ('aarch64','x86_64'),'Unsupported architecture '+machine)
    require('VERSION_ID="13"' in Path('/etc/os-release').read_text(),'Debian 13 required')
    require(not out.exists(),'Choose a new output directory')
    require(sha(part('board.dtb'))==DTB_SHA,'Tested device tree mismatch')
    require(sha(part('e1_sdio_1v8.ko'))==WIFI_SHA,'Tested Wi-Fi module mismatch')
    out.mkdir(parents=True);root=out/'rootfs';ram=out/'ram'
    env=dict(os.environ,DEBIAN_FRONTEND='noninteractive',LC_ALL='C')
    subprocess.run(['apt-get','update'],env=env,check=True)
    subprocess.run(['apt-get','-y','--no-install-recommends','install','ca-certificates','debootstrap','binutils','kmod',*(['qemu-user','qemu-user-binfmt','gcc-aarch64-linux-gnu','libc6-dev-arm64-cross'] if emulated else ['gcc','libc6-dev'])],env=env,check=True)
    if emulated:
        # x86-64 helper: the kernel hands ARM64 binaries to QEMU. The F (fix-binary) flag lets
        # chrooted ARM64 programs run without copying the emulator into the target root.
        handler=Path('/proc/sys/fs/binfmt_misc/qemu-aarch64')
        if not handler.is_file():subprocess.run(['systemctl','restart','systemd-binfmt'],check=False)
        require(handler.is_file(),'QEMU aarch64 binfmt handler missing; is binfmt_misc mounted? (containers and WSL may need host setup)')
        info=handler.read_text();flags=re.search(r'^flags:\s*(\S*)',info,re.M)
        require(info.startswith('enabled') and flags and 'F' in flags.group(1),'QEMU aarch64 binfmt handler must be enabled with the F flag')
        print('x86-64 helper: building the ARM64 root through QEMU user emulation; this is slower than a native ARM64 build.')
    subprocess.run(['debootstrap','--arch=arm64','--variant=minbase','--include=ca-certificates','trixie',str(root),'https://deb.debian.org/debian'],env=env,check=True)
    require(run('chroot',root,'/usr/bin/uname','-m')=='aarch64','ARM64 programs do not run in the build root')
    def put(path,text,mode=0o644):
        f=root/path;f.parent.mkdir(parents=True,exist_ok=True)
        if f.is_symlink():f.unlink()
        f.write_text(text);f.chmod(mode)
    def chroot(*args):subprocess.run(['chroot',str(root),'/usr/bin/env','DEBIAN_FRONTEND=noninteractive','LC_ALL=C',*args],check=True)
    put('usr/sbin/policy-rc.d','#!/bin/sh\nexit 101\n',0o755)
    put('etc/apt/sources.list','deb https://deb.debian.org/debian trixie main non-free-firmware\ndeb https://deb.debian.org/debian trixie-updates main non-free-firmware\ndeb https://security.debian.org/debian-security trixie-security main non-free-firmware\n')
    # Resolve through the helper's DNS while building; the NAS's own DNS server may not be reachable from here.
    put('etc/resolv.conf',Path('/etc/resolv.conf').read_text())
    # No helper /dev bind mount: debootstrap supplies device nodes. No services start in the chroot.
    chroot('apt-get','update')
    chroot('apt-get','-y','--no-install-recommends','install','linux-image-'+KERNEL,'busybox-static','kmod','openssh-server','systemd-sysv','udev','python3','iproute2','e2fsprogs','tar','curl','sudo','systemd-resolved','systemd-timesyncd','firmware-realtek','wireless-regdb','iw','bluez','ethtool','btrfs-progs','smartmontools','initramfs-tools','gnupg','psmisc')
    chroot('apt-mark','manual','linux-image-'+KERNEL)
    put('etc/hostname','lincstation\n');put('etc/hosts','127.0.0.1 localhost\n127.0.1.1 lincstation\n::1 localhost ip6-localhost ip6-loopback\n')
    (root/'root').chmod(0o700)
    put('etc/ssh/sshd_config.d/10-lincstation.conf','PermitRootLogin prohibit-password\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nPubkeyAuthentication yes\n')
    chroot('passwd','-l','root')
    put('usr/local/sbin/lincstation-boot-success',part('lincstation-boot-success').read_text(),0o755)
    put('etc/systemd/system/lincstation-boot-success.service',part('lincstation-boot-success.service').read_text())
    put('usr/local/sbin/lincstation-fan',part('lincstation-fan').read_text(),0o755)
    put('etc/systemd/system/lincstation-fan.service',part('lincstation-fan.service').read_text())
    for unit in ('lincstation-fan-drives.service','lincstation-fan-drives.timer'):put('etc/systemd/system/'+unit,part(unit).read_text())
    put('etc/default/lincstation-fan',part('lincstation-fan.default').read_text())
    # Standby freezes the E1 with this kernel. This blocks the sleep key of a keyboard and the standby modes of OpenMediaVault.
    put('etc/systemd/sleep.conf.d/50-lincstation.conf','[Sleep]\nAllowSuspend=no\nAllowHibernation=no\nAllowHybridSleep=no\nAllowSuspendThenHibernate=no\n')
    # The cable before Wi-Fi; see docs/WIFI.md.
    put('usr/local/sbin/lincstation-net',part('lincstation-net').read_text(),0o755)
    put('etc/systemd/system/lincstation-net.service',part('lincstation-net.service').read_text())
    put('etc/sysctl.d/50-lincstation-net.conf',part('lincstation-net.conf').read_text())
    # The Wi-Fi fix; see docs/WIFI.md.
    module=root/'lib/modules'/KERNEL/'updates/e1_sdio_1v8.ko';module.parent.mkdir(exist_ok=True);shutil.copy2(part('e1_sdio_1v8.ko'),module);module.chmod(0o644)
    chroot('depmod',KERNEL);require(run('chroot',root,'modinfo','-k',KERNEL,'-F','vermagic','e1_sdio_1v8').split()[0]==KERNEL,'The Wi-Fi module is for another kernel')
    put('usr/local/sbin/lincstation-wifi',part('lincstation-wifi').read_text(),0o755)
    put('usr/local/sbin/lincstation-leds',part('lincstation-leds').read_text(),0o755)
    for name in ('lincstation-disks.service','lincstation-leds.service','lincstation-wifi.service','lincstation-wifi-roam.service','lincstation-wifi-roam.timer'):put('etc/systemd/system/'+name,part(name).read_text())
    # Wake-on-LAN; see wake/standby.c.
    (root/'usr/local/lib/lincstation').mkdir(parents=True,exist_ok=True);standby=root/'usr/local/lib/lincstation/standby'
    subprocess.run(['aarch64-linux-gnu-gcc' if emulated else 'gcc','-static','-Os','-s','-Wall','-Werror','-o',str(standby),str(part('standby.c'))],check=True);standby.chmod(0o755)
    put('usr/local/sbin/lincstation-wake',part('lincstation-wake').read_text(),0o755);put('etc/systemd/system/lincstation-wake.service',part('lincstation-wake.service').read_text())
    put('usr/local/bin/lincstation-help',part('lincstation-help').read_text(),0o755)
    put('etc/update-motd.d/90-lincstation',part('lincstation-motd').read_text(),0o755)
    chroot('systemctl','enable','ssh','systemd-networkd','systemd-resolved','systemd-timesyncd','lincstation-boot-success','lincstation-fan','lincstation-fan-drives.timer','lincstation-wake','lincstation-disks','lincstation-leds','lincstation-wifi','lincstation-wifi-roam.timer','lincstation-net')
    (root/'run/sshd').mkdir(exist_ok=True)
    # Check the SSH configuration, then remove the host keys: the app gives every NAS its own.
    chroot('ssh-keygen','-A');chroot('/usr/sbin/sshd','-t')
    for directory in ['bin','sbin','usr/bin','usr/sbin','proc','sys','dev/pts','run/sshd','tmp','www','etc/ssh','root/.ssh','lib/modules','lib/firmware','mnt']:(ram/directory).mkdir(parents=True,exist_ok=True)
    for d in ram.rglob('*'):
        if d.is_dir():d.chmod(0o755)
    (ram/'tmp').chmod(0o1777);(ram/'root').chmod(0o700);(ram/'root/.ssh').chmod(0o700)
    def copyfile(name,dest=None):
        src=root/name.lstrip('/');dst=ram/(dest or name).lstrip('/');dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst,follow_symlinks=True)
    # Resolve shared libraries by reading ELF headers with readelf, not by running ldd:
    # ldd executes target code, which can crash under QEMU emulation (x86-64 helpers, Intel Macs).
    libdirs=['lib/aarch64-linux-gnu','usr/lib/aarch64-linux-gnu','lib','usr/lib'];copied=set()
    def binary(name,dest=None):
        copyfile(name,dest);queue=[name]
        while queue:
            current=queue.pop();info=run('readelf','-dlW',root/current.lstrip('/'))
            for interp in re.findall(r'program interpreter: (/[^\]]+)\]',info):
                if interp not in copied:copied.add(interp);copyfile(interp)
            for lib in re.findall(r'\(NEEDED\)\s+Shared library: \[([^\]]+)\]',info):
                found=next(('/'+d+'/'+lib for d in libdirs if (root/d/lib).is_file()),None)
                require(found,'Shared library '+lib+' needed by '+current+' is missing from the build root')
                if found not in copied:copied.add(found);copyfile(found);queue.append(found)
    binary('/usr/bin/busybox','/bin/busybox');binary('/usr/bin/kmod','/sbin/modprobe')
    for name in ['/usr/sbin/sshd','/usr/lib/openssh/sshd-auth','/usr/lib/openssh/sshd-session','/usr/sbin/e2fsck','/usr/sbin/mkfs.ext4','/usr/sbin/blkid','/usr/sbin/blockdev','/usr/bin/python3.13','/usr/bin/tar']:binary(name)
    shutil.copytree(root/'usr/lib/python3.13',ram/'usr/lib/python3.13',symlinks=True)
    if (root/'etc/python3.13').exists():shutil.copytree(root/'etc/python3.13',ram/'etc/python3.13')
    for so in (root/'usr/lib/python3.13').rglob('*.so'):binary('/'+str(so.relative_to(root)))
    (ram/'usr/bin/python3').symlink_to('python3.13')
    for name in ['sh','false']:(ram/'bin'/name).symlink_to('busybox')
    shutil.copytree(root/'lib/modules'/KERNEL,ram/'lib/modules'/KERNEL,symlinks=True)
    shutil.copytree(root/'lib/firmware/rtl_nic',ram/'lib/firmware/rtl_nic',symlinks=True)
    # Wi-Fi and Bluetooth drivers load during early boot, before the installed root is mounted.
    for name in ['rtw88/rtw8822c_fw.bin','rtw88/rtw8822c_wow_fw.bin','rtl_bt/rtl8822cs_fw.bin','rtl_bt/rtl8822cs_config.bin']:
        require((root/'lib/firmware'/name).is_file(),'Missing RTL8822CS firmware '+name)
        (ram/'lib/firmware'/name).parent.mkdir(exist_ok=True);shutil.copy2(root/'lib/firmware'/name,ram/'lib/firmware'/name)
    subprocess.run(['depmod','-b',str(ram),KERNEL],check=True)
    for f in (ram/'lib/modules'/KERNEL).glob('modules.*'):f.chmod(0o644)
    def rput(path,text,mode=0o644):f=ram/path;f.write_text(text);f.chmod(mode)
    rput('etc/passwd','root:x:0:0:root:/root:/bin/sh\nsshd:x:100:65534:sshd:/run/sshd:/bin/false\n')
    rput('etc/group','root:x:0:\nnogroup:x:65534:\n');rput('etc/shadow','root:NP:20000:0:99999:7:::\nsshd:!:20000:0:99999:7:::\n',0o600)
    rput('etc/nsswitch.conf','passwd: files\ngroup: files\nshadow: files\nhosts: files dns\n');rput('etc/hosts','127.0.0.1 localhost\n')
    rput('etc/ssh/sshd_config','Port 2223\nHostKey /etc/ssh/ssh_host_ed25519_key\nPidFile /run/sshd.pid\nAuthorizedKeysFile /root/.ssh/authorized_keys\nPermitRootLogin prohibit-password\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nPubkeyAuthentication yes\nUsePAM no\nAllowUsers root\nAllowTcpForwarding no\nX11Forwarding no\nPermitTunnel no\nSubsystem sftp internal-sftp\n')
    os.mknod(ram/'dev/null',stat.S_IFCHR|0o666,os.makedev(1,3))
    shutil.copy2(root/'etc/ssh/ssh_host_ed25519_key',ram/'etc/ssh/ssh_host_ed25519_key')
    subprocess.run(['chroot',str(ram),'/usr/sbin/sshd','-t'],check=True)
    for d in (root,ram):
        for f in (d/'etc/ssh').glob('ssh_host_*'):f.unlink()
    subprocess.run(['chroot',str(ram),'/usr/bin/python3','-c','import json,hashlib,zlib,subprocess;print("RAM Python validated")'],check=True)
    for name in ('recovery-init','installed-init','lincstation-wifi'):subprocess.run([str(ram/'bin/busybox'),'sh','-n',str(part(name))],check=True)
    for d in ram.rglob('*'):
        if d.is_dir() and not d.is_symlink():d.chmod(0o755)
    (ram/'root').chmod(0o700);(ram/'root/.ssh').chmod(0o700);(ram/'tmp').chmod(0o1777)
    ramdisk=out/'ramdisk-base.cpio.gz';cpio_base(ram,ramdisk)
    # Used on the NAS to rebuild the boot image after a kernel update. The app adds the per-device parts.
    maintenance=root/'usr/local/lib/lincstation';maintenance.mkdir(parents=True,exist_ok=True)
    shutil.copy2(part('board.dtb'),maintenance/'board.dtb');shutil.copy2(REPO/'app/nas/bootimg.py',root/'usr/local/sbin/bootimg.py')
    subprocess.run(['tar','--numeric-owner','--exclude=./lib/modules','--exclude=./www/*','-czf',str(maintenance/'initramfs-base.tar.gz'),'-C',str(ram),'.'],check=True)
    maintenance.chmod(0o700)
    put('usr/local/sbin/lincstation-update-kernel',part('lincstation-update-kernel').read_text(),0o755)
    shutil.copy2(REPO/'app/nas/e1lib.py',root/'usr/local/sbin/e1lib.py')
    (root/'usr/sbin/policy-rc.d').unlink();chroot('apt-get','clean');put('etc/machine-id','')
    if not (root/'etc/resolv.conf').is_symlink():(root/'etc/resolv.conf').unlink();(root/'etc/resolv.conf').symlink_to('/run/systemd/resolve/stub-resolv.conf')
    for f in (root/'var/log').rglob('*'):
        if f.is_file() and not f.is_symlink():f.write_bytes(b'')
    # Each NAS creates its own machine identity at its first start.
    (root/'etc/machine-id').write_text('')
    dbus=root/'var/lib/dbus/machine-id'
    if dbus.exists() or dbus.is_symlink():dbus.unlink();dbus.symlink_to('/etc/machine-id')
    archive=out/'rootfs.tar.gz';subprocess.run(['tar','--numeric-owner','--acls','--xattrs','-czf',str(archive),'-C',str(root),'.'],check=True)
    shutil.copy2(root/'boot'/('vmlinuz-'+KERNEL),out/'kernel');shutil.copy2(part('board.dtb'),out/'board.dtb')
    for name in ('recovery-init','installed-init','lincstation-readme.md'):shutil.copy2(part(name),out/name)
    # Exact package versions: Debian keeps their sources at https://snapshot.debian.org.
    (out/'packages.txt').write_text(run('chroot',root,'dpkg-query','-W','-f=${source:Package} ${source:Version} ${Package} ${Version}\\n')+'\n')
    names=['kernel','board.dtb','ramdisk-base.cpio.gz','rootfs.tar.gz','recovery-init','installed-init','lincstation-readme.md','packages.txt']
    save(out/'manifest.json',{'version':version,'kernel':KERNEL,'files':{n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in names}})
    package=out/'e1-images.zip'
    with zipfile.ZipFile(package,'w',zipfile.ZIP_STORED) as z:
        for n in ['manifest.json',*names]:z.write(out/n,n)
    package.chmod(0o644);print(json.dumps({'file':package.name,'sha256':sha(package),'bytes':package.stat().st_size}))
if __name__=='__main__':build(Path(sys.argv[1]).resolve(),sys.argv[2])

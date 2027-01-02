#!/usr/bin/env python3
"""Runs on the new Debian system: install OpenMediaVault and create the console user."""
import contextlib,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
import netcheck
from e1lib import require,run

NEW='fa4b1c66-ef79-11e5-87a0-0002b3a176b4' # OpenMediaVault's mark for "a new object"
def watch_disks(call):
    """Check the health of every disk all the time, and run a short self-test each Sunday night. Returns the number of disks added."""
    disks=call('Smart','getList',dict(start=0,limit=None))['data'];tested={j['devicefile'] for j in call('Smart','getScheduleList',dict(start=0,limit=None))['data']};added=0
    for d in disks:
        if not d['monitor']:call('Smart','setDeviceSettings',dict(uuid=d['uuid'],devicefile=d['devicefile'],enable=True));added+=1
        if not tested&{d['devicefile'],d['canonicaldevicefile']}:call('Smart','setScheduledTest',dict(uuid=NEW,enable=True,devicefile=d['devicefile'],comment='Weekly short test',type='S',hour='03',month='*',dayofmonth='*',dayofweek='7'))
    settings=call('Smart','getSettings',None)
    # "standby": a sleeping disk is left asleep.
    if not settings['enable']:call('Smart','setSettings',dict(settings,enable=True,powermode='standby'))
    call('Config','applyChanges',dict(modules=['smartmontools'],force=True));return added
def one_connection(smb):
    """Stop Windows from adding a second, slower connection over Wi-Fi to a copy that uses the cable. Returns True if the settings changed."""
    if 'multi channel' in smb['extraoptions']:return False
    smb['extraoptions']=(smb['extraoptions'].rstrip()+'\nserver multi channel support = no').lstrip();return True
MARK=Path('/var/lib/lincstation-installing') # exists while packages are being installed
KEEP=['--option','DPkg::Options::=--force-confdef','--option','DPkg::Options::=--force-confold']
BEGIN=time.monotonic()
def phase(name):print(f'[{time.monotonic()-BEGIN:.0f} s] {name}',flush=True)
def damaged(report):
    """Program files of 'dpkg --verify' whose contents differ. Settings (marked c) may differ."""
    return [m[1] for l in report.splitlines() if (m:=re.match(r'..5......   (/(?:usr|bin|sbin|lib)/.*)',l))]
FAST=Path('/var/lib/lincstation-fast');POLICY=Path('/usr/sbin/policy-rc.d');INITRD=Path('/etc/initramfs-tools/update-initramfs.conf') # not under /run: programs cannot be started from there
# Measured on the NAS: systemd read its files again 166 times, for 1.25 s each. Do it only before a service really starts.
SYSTEMCTL="""#!/bin/sh
for a in "$@"; do case "$a" in
daemon-reload) : > /var/lib/lincstation-fast/wanted; exit 0;;
start|stop|restart|reload|try-restart|reload-or-restart|try-reload-or-restart|--now) if [ -e /var/lib/lincstation-fast/wanted ]; then rm -f /var/lib/lincstation-fast/wanted; /usr/bin/systemctl daemon-reload; fi;;
esac; done
exec /usr/bin/systemctl "$@"
"""
# Packages ask this file before they start a service. Stops are allowed; starts are written down for later.
LATER="""#!/bin/sh
# e1-fast
case "$2" in *start*|*reload*) echo "$1" >> /var/lib/lincstation-fast/later; exit 101;; esac
exit 0
"""
@contextlib.contextmanager
def no_initrd():
    """Do not build /boot/initrd.img again and again (40 s each): this NAS starts with its own image, never with that file."""
    old=INITRD.read_text() if INITRD.is_file() else None
    if old:INITRD.write_text(re.sub(r'(?m)^update_initramfs=.*','update_initramfs=no',old))
    try:yield
    finally:
        if old:INITRD.write_text(re.sub(r'(?m)^update_initramfs=.*','update_initramfs=yes',old))
def service_names(text):
    """The services that packages wanted to start, once each, in order."""
    return list(dict.fromkeys(n if '.' in n else n+'.service' for n in text.split()))
@contextlib.contextmanager
def services_later(cmd):
    """Start the services once, after all packages, instead of several times each. (One of them took 90 s to stop again.)"""
    FAST.mkdir(exist_ok=True) # after a power cut, the list of services to start is still there
    (FAST/'systemctl').write_text(SYSTEMCTL);(FAST/'systemctl').chmod(0o755);(FAST/'later').touch()
    mine=not POLICY.exists() or 'e1-fast' in POLICY.read_text()
    if mine:POLICY.write_text(LATER);POLICY.chmod(0o755)
    try:yield ['--option','DPkg::Path=/var/lib/lincstation-fast:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin']
    finally:
        if mine:POLICY.unlink(missing_ok=True) # after an error the list stays, for the next attempt
    names=service_names((FAST/'later').read_text());phase('Starting the services');cmd('systemctl','daemon-reload');subprocess.run(['systemctl','reload','dbus.service'])
    ask=lambda *a:subprocess.run(['systemctl',*a],capture_output=True,text=True).stdout.strip()
    names=dict.fromkeys(ask('show','-p','Id','--value',n) or n for n in names) # nfs-kernel-server is another name of nfs-server
    names=[n for n in names if ask('is-enabled',n) in ('enabled','generated')] # the others start when a service needs them; file sharing over NFS must stay off
    # A service that cannot start does not stop the installation; the important ones are checked at the end.
    if names:subprocess.run(['systemctl','restart',*names])
    shutil.rmtree(FAST)
NO_INTERNET=3 # exit code, known to engine.py
NETWORK=((Path('/etc/systemd/network/80-lincstation.network'),r'(?m)^DNS=.*$','DNS='),(Path('/etc/network/interfaces'),r'(?m)^( *)dns-nameservers .*$',r'\g<1>dns-nameservers ')) # OpenMediaVault reads its first settings from here
def name_server(plan,first=None):
    """Choose a DNS server that answers, and write it to the network settings. Returns None if no server answers."""
    found=netcheck.find([first,plan['dns'],plan['gateway'],*netcheck.PUBLIC]);server=found['dns']
    if not server:return None
    print('DNS server: '+('the internet box' if server==plan['gateway'] else 'a public one' if server in netcheck.PUBLIC else 'the one of this network')+('' if found['online'] else ', but no connection to '+netcheck.HOSTS[0]),flush=True)
    for f,line,put in NETWORK:
        if f.is_file():f.write_text(re.sub(line,put+server,f.read_text()))
    return server
def install_packages(cmd):
    with no_initrd(),services_later(cmd) as quick:
        if MARK.exists():
            # The power went off during an earlier attempt: finish what dpkg had started, and replace files that were not written completely.
            phase('Repairing the interrupted installation');cmd('dpkg','--configure','-a','--force-confdef','--force-confold')
            files=damaged(subprocess.run(['dpkg','--verify'],capture_output=True,text=True).stdout)
            owners=sorted({l.split(':')[0] for f in files for l in subprocess.run(['dpkg-query','-S',f],capture_output=True,text=True).stdout.splitlines() if not l.startswith('diversion ')})
            if owners:cmd('apt-get','update');cmd('apt-get','-y',*KEEP,'--reinstall','install',*owners)
        MARK.touch();os.sync();phase('Reading the package lists')
        cmd('curl','-fsSL','--retry','3','https://packages.openmediavault.io/archive.key','-o','/tmp/e1-omv-archive.key')
        cmd('gpg','--dearmor','--yes','--output','/usr/share/keyrings/openmediavault-archive-keyring.gpg','/tmp/e1-omv-archive.key')
        Path('/etc/apt/sources.list.d/openmediavault.list').write_text('deb [signed-by=/usr/share/keyrings/openmediavault-archive-keyring.gpg] https://packages.openmediavault.io/ synchrony main\n')
        cmd('apt-get','update');phase('Installing the packages')
        # Without this option dpkg waits for the slow flash memory after every file. One sync at the end does the same, and MARK covers a power cut.
        cmd('apt-get','-y','--no-install-recommends','--option','Acquire::Retries=3',*KEEP,*quick,'--option','DPkg::Options::=--force-unsafe-io','install','psmisc','openmediavault')
    os.sync();MARK.unlink()
def main():
    import pwd # exists on Linux only; the tests also load this file on Windows
    require(os.geteuid()==0,'Root required');plan=json.loads(Path('/etc/lincstation-install.json').read_text());creds=json.load(sys.stdin)
    require(run('findmnt','-n','-o','UUID','/')==plan['root_uuid'],'Wrong root filesystem')
    require(Path('/sys/block/mmcblk0/device/cid').read_text().strip()==plan['emmc_cid'],'Wrong eMMC')
    env=dict(os.environ,DEBIAN_FRONTEND= 'noninteractive',LANG='C.UTF-8',APT_LISTCHANGES_FRONTEND='none')
    def cmd(*args,**kw):return subprocess.run(args,check=True,env=env,**kw)
    cmd('ssh-keygen','-A') # adds the key types that are missing; existing keys stay
    cmd('systemctl','enable','--now','systemd-resolved.service');server=name_server(plan,creds.get('dns'))
    if not server:print('No DNS server answers: the NAS has no internet access, or the network blocks it.',flush=True);sys.exit(NO_INTERNET)
    cmd('resolvectl','dns','eth0',server)
    if subprocess.run(['dpkg-query','-W','-f=${db:Status-Status}','openmediavault'],capture_output=True,text=True).stdout.strip()!='installed':
        install_packages(cmd)
        cmd('omv-confdbadm','populate')
    def read(model):return json.loads(run('omv-confdbadm','read',model))
    def update(model,value):cmd('omv-confdbadm','update',model,'-',input=json.dumps(value),text=True)
    phase('Setting up OpenMediaVault');networks=read('conf.system.network.interface');matches=[n for n in networks if n['devicename']=='eth0']
    require(len(matches)==1 and matches[0]['address']==plan['nas_ip'],'OMV did not import expected static eth0; use omv-firstaid before continuing')
    net=matches[0];net['altmacaddress']=plan['factory_mac'];net['dnsnameservers']=server;update('conf.system.network.interface',net)
    ssh=read('conf.service.ssh');ssh.update(enable=True,passwordauthentication=False,permitrootlogin=True,pubkeyauthentication=True);update('conf.service.ssh',ssh)
    smb=read('conf.service.smb')
    if one_connection(smb):update('conf.service.smb',smb) # used when the owner switches file sharing on
    tm=read('conf.system.time');tm['timezone']=plan['timezone'];update('conf.system.time',tm)
    user=plan['user']
    try:u=pwd.getpwnam(user)
    except KeyError:cmd('useradd','--create-home','--shell','/bin/bash',user);u=pwd.getpwnam(user)
    require(u.pw_uid>=1000,'Expected normal console user')
    cmd('usermod','-aG','sudo,_ssh',user)
    home=Path(u.pw_dir);keys=home/'.ssh';keys.mkdir(mode=0o700,exist_ok=True);keys.chmod(0o700);os.chown(keys,u.pw_uid,u.pw_gid)
    auth=keys/'authorized_keys';auth.write_bytes(Path('/root/.ssh/authorized_keys').read_bytes());auth.chmod(0o600);os.chown(auth,u.pw_uid,u.pw_gid)
    cmd('chpasswd',input=user+':'+creds['console']+'\n',text=True)
    import openmediavault.rpc
    openmediavault.rpc.call('UserMgmt','setPasswordByContext',{'password':creds['admin']})
    cmd('omv-salt','deploy','run','systemd-networkd','ssh','timezone')
    old=Path('/etc/systemd/network/80-lincstation.network')
    if old.exists():old.rename('/usr/local/lib/lincstation/original-static.network')
    try:print('Disks watched:',watch_disks(openmediavault.rpc.call))
    except Exception as e:print('The health check of the disks could not be switched on:',e) # The NAS works without it.
    cmd('networkctl','reload');cmd('networkctl','reconfigure','eth0')
    guide=Path('/usr/local/share/doc/lincstation/README.md')
    if guide.is_file():
        copy=home/'LINCSTATION-README.md';shutil.copy2(guide,copy);copy.chmod(0o644);os.chown(copy,u.pw_uid,u.pw_gid)
    phase('Installing the latest updates')
    # OMV adds package sources while it configures itself. Its Updates page shows an error until the lists are read again.
    cmd('apt-get','update')
    with no_initrd():cmd('apt-get','-y',*KEEP,'upgrade')
    cmd('omv-rpc','-u','admin','Apt','enumerateUpgraded',stdout=subprocess.DEVNULL)
    cmd('systemctl','is-active','--quiet','ssh','nginx','openmediavault-engined','lincstation-boot-success')
    require(not run('dpkg','--audit'),'Package audit requires attention')
    phase('OpenMediaVault installed.')
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Runs on the new Debian system: install OpenMediaVault and create the console user."""
import json,os,shutil,subprocess,sys
from pathlib import Path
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
def main():
    import pwd # exists on Linux only; the tests also load this file on Windows
    require(os.geteuid()==0,'Root required');plan=json.loads(Path('/etc/lincstation-install.json').read_text());creds=json.load(sys.stdin)
    require(run('findmnt','-n','-o','UUID','/')==plan['root_uuid'],'Wrong root filesystem')
    require(Path('/sys/block/mmcblk0/device/cid').read_text().strip()==plan['emmc_cid'],'Wrong eMMC')
    env=dict(os.environ,DEBIAN_FRONTEND= 'noninteractive',LANG='C.UTF-8',APT_LISTCHANGES_FRONTEND='none')
    def cmd(*args,**kw):return subprocess.run(args,check=True,env=env,**kw)
    cmd('ssh-keygen','-A') # adds the key types that are missing; existing keys stay
    cmd('systemctl','enable','--now','systemd-resolved.service');cmd('resolvectl','dns','eth0',plan['dns'])
    if subprocess.run(['dpkg-query','-W','-f=${db:Status-Status}','openmediavault'],capture_output=True,text=True).stdout.strip()!='installed':
        cmd('apt-get','update');cmd('apt-get','-y','--no-install-recommends','install','gnupg','curl','psmisc')
        cmd('curl','-fsSL','https://packages.openmediavault.io/archive.key','-o','/tmp/e1-omv-archive.key')
        cmd('gpg','--dearmor','--yes','--output','/usr/share/keyrings/openmediavault-archive-keyring.gpg','/tmp/e1-omv-archive.key')
        Path('/etc/apt/sources.list.d/openmediavault.list').write_text('deb [signed-by=/usr/share/keyrings/openmediavault-archive-keyring.gpg] https://packages.openmediavault.io/ synchrony main\n')
        cmd('apt-get','update');cmd('apt-get','-y','--no-install-recommends','--option','DPkg::Options::=--force-confdef','--option','DPkg::Options::=--force-confold','install','openmediavault')
        cmd('omv-confdbadm','populate')
    def read(model):return json.loads(run('omv-confdbadm','read',model))
    def update(model,value):cmd('omv-confdbadm','update',model,'-',input=json.dumps(value),text=True)
    networks=read('conf.system.network.interface');matches=[n for n in networks if n['devicename']=='eth0']
    require(len(matches)==1 and matches[0]['address']==plan['nas_ip'],'OMV did not import expected static eth0; use omv-firstaid before continuing')
    net=matches[0];net['altmacaddress']=plan['factory_mac'];update('conf.system.network.interface',net)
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
    # OMV adds package sources while it configures itself. Its Updates page shows an error until the lists are read again.
    cmd('apt-get','update');cmd('apt-get','-y','--option','DPkg::Options::=--force-confdef','--option','DPkg::Options::=--force-confold','upgrade')
    cmd('omv-rpc','-u','admin','Apt','enumerateUpgraded',stdout=subprocess.DEVNULL)
    cmd('systemctl','is-active','--quiet','ssh','nginx','openmediavault-engined','lincstation-boot-success')
    require(not run('dpkg','--audit'),'Package audit requires attention')
    print('OpenMediaVault installed.')
if __name__=='__main__':main()

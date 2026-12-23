#!/usr/bin/env python3
"""Runs on OpenMediaVault as root.
  save   print the settings as JSON (they contain passwords)
  load   read that JSON, put the settings on a new installation, and print {"ok": true} or {"ok": false, "reason": ...}
If load fails, it puts the new installation back as it was."""
import json,os,subprocess,sys,tempfile
try:import grp,pwd
except ImportError:grp=pwd=None # Windows, which only runs the tests
import xml.etree.ElementTree as ET
from pathlib import Path
from e1lib import require
CONFIG=Path('/etc/openmediavault/config.xml');CID=Path('/sys/block/mmcblk0/device/cid');SHADOW=Path('/etc/shadow')
OWN={'openmediavault','openmediavault-keyring','openmediavault-salt'}
ESSENTIAL={'fstab','nginx','phpfpm','samba','ssh','systemd-networkd'}
FORMAT=1
person=lambda n:1000<=n<60000
def output(*args,feed=None):return subprocess.run(args,input=feed,capture_output=True,text=True,check=True).stdout
def quiet(*args):
    """Run a command that prints a lot. Its output goes to the log on the PC, through standard error."""
    require(subprocess.run(args,stdout=sys.stderr,stderr=sys.stderr).returncode==0,'"'+' '.join(args)+'" did not succeed')
def packages():
    text=output('dpkg-query','-W','-f','${db:Status-Status} ${Package} ${Version}\n','openmediavault*');return {p:v for s,p,v in (l.split(' ',2) for l in text.splitlines() if l.count(' ')==2) if s=='installed'}
def save():
    if not CONFIG.is_file():return None # Debian without OpenMediaVault: an installation that was not finished.
    found=packages();require('openmediavault' in found,'OpenMediaVault is not completely installed');ET.fromstring(CONFIG.read_text())
    hashes=dict(l.split(':')[:2] for l in SHADOW.read_text().splitlines());member=lambda u:[g.gr_name for g in grp.getgrall() if u in g.gr_mem]
    return dict(format=FORMAT,emmc_cid=CID.read_text().strip(),version=found['openmediavault'],plugins=sorted(set(found)-OWN),config=CONFIG.read_text(),
        groups=[dict(name=g.gr_name,gid=g.gr_gid) for g in grp.getgrall() if person(g.gr_gid)],
        users=[dict(name=u.pw_name,uid=u.pw_uid,group=grp.getgrgid(u.pw_gid).gr_name,comment=u.pw_gecos,home=u.pw_dir,shell=u.pw_shell,password=hashes[u.pw_name],groups=member(u.pw_name)) for u in pwd.getpwall() if person(u.pw_uid)],
        samba=output('pdbedit','-L','-w'),samba_sid=output('net','getlocalsid').split()[-1])
def parse(text):
    """Keep the comments: OpenMediaVault cannot read an empty list that has lost its comment."""
    return ET.fromstring(text,ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
def merge(saved,fresh):
    """The saved settings, with the cable connection of the new installation: the assistant must still find the NAS."""
    a,b=parse(saved),parse(fresh);old,new=a.find('./system/network/interfaces'),b.find('./system/network/interfaces')
    require(a.tag==b.tag and old is not None and new is not None,'The saved settings are not complete');cable=[i for i in new if i.findtext('devicename')=='eth0'];require(len(cable)==1,'The new installation has no cable connection')
    for i in [i for i in old if i.findtext('devicename')=='eth0']:
        # Wake-on-LAN and the note of the user cannot break the connection.
        for tag in ('wol','comment'):
            if i.find(tag) is not None and cable[0].find(tag) is not None:cable[0].find(tag).text=i.findtext(tag)
        old.remove(i)
    old.insert(0,cable[0]);return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'+ET.tostring(a,encoding='unicode')+'\n'
def missing_disks(config):
    names=[e.findtext('fsname') or '' for e in ET.fromstring(config).iterfind('./system/fstab/mntent')];return [n for n in names if n.startswith('/dev/') and not Path(n).exists()]
def check(data,installed):
    require(data.get('format')==FORMAT,'They were saved by a newer version of the assistant');require(data['emmc_cid']==CID.read_text().strip(),'They belong to another NAS')
    require(data['version'].split('.')[0]==installed.split('.')[0],'They come from OpenMediaVault '+data['version']+', and this is '+installed)
    require(subprocess.run(['dpkg','--compare-versions',data['version'],'le',installed]).returncode==0,'They come from a newer OpenMediaVault, '+data['version'])
    require(not missing_disks(data['config']),'A disk that they use is not connected')
def deploy():
    """Apply all settings. Returns the less important parts that did not work; an important one is an error."""
    quiet('systemctl','restart','openmediavault-engined');quiet('omv-salt','stage','run','--quiet','prepare');failed=[]
    try:quiet('omv-salt','stage','run','--quiet','deploy')
    except RuntimeError:
        # One part that fails makes the whole command fail: find out which.
        for part in output('omv-salt','deploy','list').split():
            try:quiet('omv-salt','deploy','run','--quiet',part)
            except RuntimeError:failed.append(part)
        bad=[p for p in failed if p in ESSENTIAL];require(not bad,'OpenMediaVault could not apply: '+', '.join(bad))
    Path('/var/lib/openmediavault/dirtymodules.json').write_text('[]')
    for name in ('openmediavault-engined','nginx','ssh'):quiet('systemctl','is-active','--quiet',name)
    return failed
def add_people(data,undo):
    for g in data['groups']:
        try:require(grp.getgrnam(g['name']).gr_gid==g['gid'],'The group '+g['name']+' has another number now')
        except KeyError:quiet('groupadd','--gid',str(g['gid']),g['name']);undo.append(['groupdel',g['name']])
    for u in data['users']:
        try:require(pwd.getpwnam(u['name']).pw_uid==u['uid'],'The user '+u['name']+' has another number now')
        except KeyError:
            # A home on a data disk already exists there.
            home=['--create-home'] if u['home'].startswith('/home/') else ['--no-create-home']
            quiet('useradd','--uid',str(u['uid']),'--gid',u['group'],'--comment',u['comment'],'--home-dir',u['home'],'--shell',u['shell'],*home,u['name']);undo.append(['userdel',u['name']])
            output('chpasswd','--encrypted',feed=u['name']+':'+u['password']+'\n')
        known=[g for g in u['groups'] if any(g==x.gr_name for x in grp.getgrall())]
        if known:quiet('usermod','--append','--groups',','.join(known),u['name'])
def add_samba(data):
    if not data['samba'].strip():return
    quiet('net','setlocalsid',data['samba_sid'])
    with tempfile.NamedTemporaryFile('w') as f:f.write(data['samba']);f.flush();quiet('pdbedit','--import=smbpasswd:'+f.name)
def load(data):
    from finish_omv import one_connection
    fresh=CONFIG.read_text();undo=[]
    try:
        check(data,packages()['openmediavault']);merged=merge(data['config'],fresh)
        add_people(data,undo);CONFIG.write_text(merged);quiet('omv-confdbadm','migrate','conf',data['version'])
        smb=json.loads(output('omv-confdbadm','read','conf.service.smb'))
        if one_connection(smb):output('omv-confdbadm','update','conf.service.smb','-',feed=json.dumps(smb))
        add_samba(data);return dict(ok=True,failed=deploy())
    except Exception as e:
        reason=str(e);print('Settings not restored:',reason,file=sys.stderr)
        if CONFIG.read_text()!=fresh or undo:
            CONFIG.write_text(fresh)
            for command in reversed(undo):
                if command[0]=='userdel':subprocess.run(['pdbedit','-x',command[1]],capture_output=True)
                subprocess.run(command,capture_output=True)
            try:deploy()
            except Exception as e:reason+='. The default settings also need a check: '+str(e)
        return dict(ok=False,reason=reason)
def main():
    require(os.geteuid()==0,'Root required')
    print(json.dumps(save() if sys.argv[1]=='save' else load(json.load(sys.stdin))))
if __name__=='__main__':main()

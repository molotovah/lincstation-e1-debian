#!/usr/bin/env python3
"""Root SSH bootstrap through the official LincOS terminal service (LincOS v2.00.10 and later). No ADB needed.

The LincOS SSH server offers only an interactive shell: no exec, forwarding or file transfer. This script types a
small setup file into that shell, which starts a temporary key-only OpenSSH server on a port the stock firewall allows.
It lasts until the next reboot."""
import base64,json,os,re,subprocess,sys,time
from pathlib import Path
from e1lib import require

def setup_script(config,pub):
    directory='/root/e1-migrate-'+config['run_id']
    return f'''#!/bin/sh
set -eu
umask 077
D={directory}
mkdir -p "$D" /run/sshd
chmod 700 "$D"
printf '%s\\n' '{pub}' > "$D/authorized_keys"
[ -f "$D/ssh_host_ed25519_key" ] || ssh-keygen -q -t ed25519 -N '' -f "$D/ssh_host_ed25519_key"
cat > "$D/sshd_config" <<'CONF'
Port {config['stock_port']}
ListenAddress {config['nas_ip']}
HostKey {directory}/ssh_host_ed25519_key
PidFile {directory}/sshd.pid
AuthorizedKeysFile {directory}/authorized_keys
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
UsePAM yes
AllowUsers root
AllowTcpForwarding no
X11Forwarding no
PermitTunnel no
CONF
/usr/sbin/sshd -t -f "$D/sshd_config"
if ! ss -ltn 2>/dev/null | grep -q '{config['nas_ip']}:{config['stock_port']} '; then /usr/sbin/sshd -f "$D/sshd_config" -E "$D/sshd.log"; fi
echo "E1KEY $(cut -d' ' -f1,2 "$D/ssh_host_ed25519_key.pub") E1END"
'''
def typed_lines(script,name):
    # Short lines: a terminal in canonical mode drops input beyond 4096 bytes.
    data=base64.b64encode(script.encode()).decode();f='/tmp/'+name
    lines=[' umask 077; : > '+f]+[' echo '+data[i:i+700]+' >> '+f for i in range(0,len(data),700)]
    return lines+[' base64 -d '+f+' | sh; rm -f '+f+'; exit']
def ssh_command(work,config):
    # LincOS creates a new SSH host key at every start, so an old one cannot be pinned: use a fresh file each time.
    # The identity checks are our own SSH server key (kept on the NAS between restarts) and the eMMC CID.
    unattended='lincos_askpass' in config
    env=dict(os.environ,SSH_ASKPASS=config['lincos_askpass'],SSH_ASKPASS_REQUIRE='force') if unattended else dict(os.environ)
    hosts=str(work/'lincos-known_hosts')
    return env,['ssh','-tt','-p',str(config['lincos_port']),'-o','ConnectTimeout=8','-o','StrictHostKeyChecking=accept-new','-o','UserKnownHostsFile='+hosts,
        '-o','PubkeyAuthentication=no','-o','NumberOfPasswordPrompts='+('1' if unattended else '3'),config['lincos_user']+'@'+config['nas_ip']]
def host_key(output):
    match=re.search(r'E1KEY (ssh-ed25519 [A-Za-z0-9+/=]+) E1END',output.replace('\r',''))
    require(match,'LincOS SSH bootstrap failed; no boot partitions have been written');return match.group(1)
def bootstrap(work,config):
    pub=(work/'owner-key.pub').read_text().strip()
    require(re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+( [\w.@-]+)?',pub),'Expected generated Ed25519 key')
    (work/'lincos-known_hosts').unlink(missing_ok=True);env,command=ssh_command(work,config)
    if 'lincos_askpass' not in config:
        require(sys.stdin.isatty(),'Run this in a terminal: the LincOS SSH password is asked for')
        # Log in once first, so that a question or a typing mistake cannot mix with the setup lines.
        print('Enter the password shown by the LincOS Console page.',flush=True)
        control='/tmp/e1-lincos-'+config['run_id'];command[1:1]=['-o','ControlMaster=auto','-o','ControlPath='+control,'-o','ControlPersist=60']
        login=subprocess.run([command[0],'-fN',*[x for x in command[1:] if x!='-tt']]);require(login.returncode==0,'LincOS SSH login failed; check the password and the Console page')
    pinned=work/'stock-known_hosts';previous=pinned.read_text().split()[1:3] if pinned.is_file() else None
    shell=subprocess.Popen(command,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    try:
        for line in typed_lines(setup_script(config,pub),'e1-setup-'+config['run_id']):
            try:shell.stdin.write(line.encode()+b'\r');shell.stdin.flush()
            except BrokenPipeError:break
            time.sleep(.05)
        # Keep stdin open until the remote shell exits: an early EOF closes the session.
        deadline=time.time()+45
        while shell.poll() is None and time.time()<deadline:time.sleep(.2)
        if shell.poll() is None:shell.kill()
        output=shell.stdout.read().decode(errors='replace')
    finally:
        if shell.poll() is None:shell.kill()
    try:key=host_key(output)
    except RuntimeError:print(output[-1500:],file=sys.stderr);raise
    if previous and previous!=key.split():print('Note: the temporary SSH server on the NAS has a new key. This is expected only after LincOS was reset or restored.')
    (work/'stock-known_hosts').write_text(f"[{config['nas_ip']}]:{config['stock_port']} {key}\n")
    print('Stock root SSH established; host key pinned from the authenticated LincOS session.')
if __name__=='__main__':
    work=Path(sys.argv[1]).resolve();bootstrap(work,json.loads((work/'config.json').read_text()))

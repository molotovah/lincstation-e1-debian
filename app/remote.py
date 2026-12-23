"""SSH connections to the NAS, without any external program."""
import base64,io,re,shlex,socket,threading,time
import paramiko
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from e1lib import require
from progress import relay
PORTS={'stock':443,'recovery':2223,'installed':22}
def new_key(comment):
    """Return (private key in OpenSSH format, public key line)."""
    key=Ed25519PrivateKey.generate()
    private=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.OpenSSH,serialization.NoEncryption()).decode()
    return private,key.public_key().public_bytes(serialization.Encoding.OpenSSH,serialization.PublicFormat.OpenSSH).decode()+' '+comment
def port_open(host,port,timeout=2):
    try:socket.create_connection((host,port),timeout=timeout).close();return True
    except OSError:return False
# How much the NAS may send before the PC has read it. sshd keeps up to 16 MB waiting for a slow PC; when that is full, it moves all of it
# for every 32 KB it sends, and the copy stays at 3 MB/s. A smaller window never fills it, and is still far more than a home network needs.
WINDOW=4*1024*1024
class Lost(RuntimeError):pass # The connection ended in the middle of a command.
class Pinned(paramiko.MissingHostKeyPolicy):
    def __init__(self,expected):self.expected=expected
    def missing_host_key(self,client,hostname,key):
        require(key.get_name()+' '+key.get_base64()==self.expected,'Another device answered at the address of the NAS. Nothing was sent to it.')
class Session:
    """Key-only connection. The server key must be the one recorded for this NAS."""
    def __init__(self,host,mode,private,expected):
        self.client=paramiko.SSHClient();self.client.set_missing_host_key_policy(Pinned(expected))
        self.client.connect(host,PORTS[mode],'root',pkey=paramiko.Ed25519Key.from_private_key(io.StringIO(private)),allow_agent=False,look_for_keys=False,timeout=15,banner_timeout=30,auth_timeout=30)
        t=self.client.get_transport();t.set_keepalive(15);t.default_window_size=WINDOW
    def close(self):self.client.close()
    def run(self,command,feed=None,out=None,hook=None,check=True):
        """feed: bytes or iterator of bytes. out: function receiving output chunks. Returns (code, output, error text)."""
        channel=self.client.get_transport().open_session();channel.exec_command(command);chunks=[];errors=[];problem=[]
        def send():
            try:
                for data in ([feed] if isinstance(feed,bytes) else feed or []):channel.sendall(data)
            except OSError:pass # The remote program stopped reading; its exit code tells why.
            except Exception as e:problem.append(e)
            finally:channel.shutdown_write()
        def read_errors():errors.extend(relay(channel.makefile_stderr('rb'),hook or (lambda *a:None)))
        threads=[threading.Thread(target=f,daemon=True) for f in (send,read_errors)]
        for t in threads:t.start()
        while data:=channel.recv(1<<20):(out or chunks.append)(data)
        for t in threads:t.join()
        code=channel.recv_exit_status();channel.close()
        if problem:raise problem[0]
        text=''.join(errors).strip()
        if code==-1:raise Lost('The connection to the NAS was lost.')
        if check and code:error=RuntimeError((text.splitlines() or ['The NAS reported an error.'])[-1]);error.detail=text[-4000:];raise error
        return code,b''.join(chunks),text
    def put(self,data,dest):
        # Small pieces: paramiko copies everything that is left again for each packet.
        self.run('cat > '+shlex.quote(dest),feed=(data[i:i+262144] for i in range(0,len(data),262144)))
def setup_script(run_id,public):
    directory='/root/e1-migrate-'+run_id
    return f'''#!/bin/sh
set -eu
umask 077
D={directory}
IP=$(ip -4 -o addr show dev eth0 scope global | awk '{{print $4; exit}}')
[ -n "$IP" ] || {{ echo "E1ERR cable E1END"; exit 1; }}
GW=$(ip -4 route show table all | awk '/^default/ && / dev eth0/ {{for(i=1;i<NF;i++) if($i=="via") {{print $(i+1); exit}}}}')
mkdir -p "$D" /run/sshd
chmod 700 "$D"
printf '%s\\n' '{public}' > "$D/authorized_keys"
[ -f "$D/ssh_host_ed25519_key" ] || ssh-keygen -q -t ed25519 -N '' -f "$D/ssh_host_ed25519_key"
cat > "$D/sshd_config" <<CONF
Port {PORTS['stock']}
ListenAddress ${{IP%/*}}
HostKey $D/ssh_host_ed25519_key
PidFile $D/sshd.pid
AuthorizedKeysFile $D/authorized_keys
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
for p in /root/e1-migrate-*/sshd.pid; do [ -f "$p" ] && kill "$(cat "$p")" 2>/dev/null && sleep 1 || true; done
/usr/sbin/sshd -f "$D/sshd_config" -E "$D/sshd.log"
echo "E1NET $IP ${{GW:-none}} E1END"
echo "E1KEY $(cut -d' ' -f1,2 "$D/ssh_host_ed25519_key.pub") E1END"
'''
def typed_lines(script,name):
    # Short lines: a terminal in canonical mode drops input beyond 4096 bytes.
    data=base64.b64encode(script.encode()).decode();f='/tmp/'+name
    return [' umask 077; : > '+f]+[' echo '+data[i:i+700]+' >> '+f for i in range(0,len(data),700)]+[' base64 -d '+f+' | sh; rm -f '+f+'; exit']
def open_lincos(host,password,run_id,public,port=29922):
    """Log in to the LincOS Console service and start a temporary key-only SSH server, until the next restart.

    The Console service offers only an interactive shell, and LincOS gives it a new host key at every start. So the key
    cannot be checked here: use a trusted home network. Later connections use our own server, whose key is recorded.
    Returns (server key, address/prefix, gateway or None)."""
    client=paramiko.SSHClient();client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:client.connect(host,port,'lincos',password,allow_agent=False,look_for_keys=False,timeout=15,banner_timeout=30,auth_timeout=30)
    except paramiko.AuthenticationException:raise RuntimeError('LincOS refused the Console password. Copy it again, or press Reset on the Console page to get a new one.')
    try:
        shell=client.invoke_shell(width=1000);output=b'';deadline=time.time()+60
        for line in typed_lines(setup_script(run_id,public),'e1-setup-'+run_id):shell.sendall(line.encode()+b'\r');time.sleep(.05)
        shell.settimeout(2)
        while time.time()<deadline and not shell.closed:
            try:data=shell.recv(65536)
            except socket.timeout:continue
            if not data:break
            output+=data
    finally:client.close()
    text=output.decode(errors='replace').replace('\r','')
    require('E1ERR cable E1END' not in text.replace('echo "E1ERR',''),'The NAS has no network cable connection. Connect it to your internet box with a cable: Wi-Fi is not enough.')
    key=re.search(r'E1KEY (ssh-ed25519 [A-Za-z0-9+/=]+) E1END',text);net=re.search(r'E1NET ([0-9.]+/[0-9]+) ([0-9.]+|none) E1END',text)
    require(key and net,'LincOS did not accept the setup. Nothing was changed on the NAS.')
    return key.group(1),net.group(1),None if net.group(2)=='none' else net.group(2)

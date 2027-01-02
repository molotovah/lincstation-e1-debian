"""Runs on the NAS, in each of its three systems: find a DNS server that answers, and check that the servers of Debian and OpenMediaVault can be reached.

The internet box is often the DNS server of a home network, but not always: some networks use Pi-hole or AdGuard Home instead (issue 1).
DNS is asked directly, without the settings of the running system, so that the answer is also true for the system installed later."""
import json,os,re,socket,struct,subprocess,sys
CARD='eth0' # the installation uses the cable only
HOSTS=('packages.openmediavault.io','deb.debian.org')
PUBLIC=('9.9.9.9','1.1.1.1') # the last resort: Quad9 and Cloudflare
def on_cable(s):
    try:s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,CARD.encode()+b'\0')
    except OSError:pass
def question(name,number):return struct.pack('>6H',number,0x100,1,0,0,0)+b''.join(bytes([len(p)])+p.encode() for p in name.split('.'))+b'\0'+struct.pack('>2H',1,1)
def addresses(answer,number):
    """The IPv4 addresses in an answer. A blocked name (0.0.0.0 or 127.x) counts as no answer."""
    def skip(at):
        while (n:=answer[at]):
            if n>=192:return at+2
            at+=n+1
        return at+1
    found=[]
    try:
        got,flags,questions,answers=struct.unpack_from('>4H',answer);at=12
        if got!=number or not flags&0x8000 or flags&15:return []
        for _ in range(questions):at=skip(at)+4
        for _ in range(answers):
            at=skip(at);kind,_,_,size=struct.unpack_from('>2HIH',answer,at);at+=10
            if kind==1 and size==4 and len(answer)>=at+4:found.append('.'.join(map(str,answer[at:at+4])))
            at+=size
    except (IndexError,struct.error):return []
    return [a for a in found if not a.startswith(('0.','127.'))]
def lookup(server,name,port=53,wait=3):
    for _ in range(2):
        number=int.from_bytes(os.urandom(2),'big')
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
                on_cable(s);s.settimeout(wait);s.connect((server,port));s.send(question(name,number))
                if found:=addresses(s.recv(4096),number):return found
        except OSError:pass
    return []
def reach(address,port=443):
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:on_cable(s);s.settimeout(5);s.connect((address,port));return True
    except OSError:return False
def lincos_servers(text):
    """The DNS servers that the network gave to LincOS, from 'dumpsys connectivity' of Android."""
    found=[]
    for part in re.split(r'(?=InterfaceName: )',text):
        if re.match(r'InterfaceName: '+CARD+r'\b',part) and (m:=re.search(r'DnsAddresses: \[([^\]]*)\]',part)):found+=re.findall(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])',m[1])
    return [a for a in dict.fromkeys(found) if not a.startswith(('0.','127.'))]
def known_servers():
    if not os.path.exists('/dev/block/mmcblk2'):return [] # not LincOS
    try:return lincos_servers(subprocess.run(['chroot','/proc/1/root','/system/bin/dumpsys','connectivity'],capture_output=True,text=True,errors='replace',timeout=20).stdout)
    except (OSError,subprocess.SubprocessError):return []
def find(servers):
    """The first DNS server that knows both hosts. 'online': the server of OpenMediaVault also accepts a connection."""
    first=None
    for server in dict.fromkeys(s for s in servers if s):
        found=[lookup(server,HOSTS[0])]
        if found[0]:found.append(lookup(server,HOSTS[1]))
        if all(found):
            if any(reach(a) for a in found[0][:3]):return dict(dns=server,online=True)
            first=first or server
    return dict(dns=first,online=False)
if __name__=='__main__':print(json.dumps(find([*known_servers(),*json.load(sys.stdin)['servers'],*PUBLIC])))

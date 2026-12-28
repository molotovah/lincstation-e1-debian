"""Common E1 formats and guards. No device-specific credentials are distributed."""
import gzip,hashlib,json,mmap,os,queue,stat,struct,subprocess,threading,zlib
from pathlib import Path
BOOT_SIZE=157286400
# eMMC capacity and GPT identifiers differ between units: they are recorded in plan.json, then enforced.
EMMC_RANGE=(62*10**9,63*10**9)
PARTITIONS={2:'uboot_a',3:'uboot_b',6:'misc',7:'dtbo_a',8:'dtbo_b',11:'boot_a',12:'boot_b',15:'metadata',19:'userdata'}
# Partition numbers of the start-up parts of each slot.
BOOT,UBOOT,DTBO={'a':11,'b':12},{'a':2,'b':3},{'a':7,'b':8}
KERNEL='6.12.113+deb13-arm64'
STOCK={'boot_b.img':'78e4ceaac9c714a68859f00a4aaee1c3bd18d435eb935ed22198243d46b753da','dtbo_b.img':'59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d','uboot_b.img':'fa9a48ed3b4ff7032b96511c4dbc4d80b076873f1051e61eda3687124e369f56'}
# STOCK is the boot chain the Linux images were developed on. The template boot image must match it.
# The slot that runs LincOS must match one known firmware before anything is written. The names say slot B, where the first test NAS had it;
# system updates change the slot, so the same files may be in slot A.
FIRMWARES={'tested-original':STOCK,'v2.00.10-1.20261211':dict(STOCK,**{'boot_b.img':'b8dea0825b7cb988db600bc774c64a1c78fb3e60550fac5bf001cda839f093a3','uboot_b.img':'5256d5a597d70b28d9a334c241645ebe94868da7d8d519088080f6ad6499b459'})}
# Parts of the stock boot image that the Linux images reuse. They come from the owner's own backup.
STOCK_PARTS={'recovery_dtbo':'4a4e27375c097c52ae6a5d503fa11cd8be1cd4bb749c804474148bdd838ceb20','logo.bmp':'d9ba21d1c208075e1388b84b0c183d1d1e7a24d7b739abb2a47567cdd50d72b0','logo_kernel.bmp':'d9ba21d1c208075e1388b84b0c183d1d1e7a24d7b739abb2a47567cdd50d72b0'}
DTB_SHA='1fce124bfe67804135ad04f40756754aa7b149fab9794a9dfc3f2716848da933'
WIFI_SHA='70fbae17ec8563ccf9b87b9f94bf74283732d11e5d16854c027a04b58e7a4753' # system/wifi/e1_sdio_1v8.ko
def require(ok,message):
    if not ok:raise RuntimeError(message)
def run(*args,**kw):return subprocess.check_output(list(map(str,args)),text=True,**kw).strip()
# Optional progress callback: HOOK(label, bytes done, bytes total).
HOOK=None
def report(label,done,total):
    if HOOK and total:HOOK(label,done,total)
def sha_device(path):
    # O_DIRECT: partition and whole-disk nodes have separate page caches, and a stale one hides the real flash contents.
    f=os.open(path,os.O_RDONLY|os.O_DIRECT)
    try:
        total=os.lseek(f,0,os.SEEK_END);os.lseek(f,0,os.SEEK_SET);return sha_ahead(f,total)
    finally:os.close(f)
def sha_ahead(f,total):
    """SHA-256 of an open file. A second thread reads the next block while this one is summed."""
    h=hashlib.sha256();done=0;free=queue.Queue();full=queue.Queue()
    for _ in range(3):free.put(mmap.mmap(-1,4194304))
    def read():
        try:
            while (buf:=free.get()) is not None:
                n=os.readv(f,[buf]);full.put((buf,n))
                if not n:return
        except BaseException as e:full.put((None,e))
    reader=threading.Thread(target=read,daemon=True);reader.start()
    try:
        while True:
            buf,n=full.get()
            if buf is None:raise n
            if not n:break
            with memoryview(buf) as view,view[:n] as part:h.update(part)
            free.put(buf);done+=n;report('Checking the memory of the NAS',done,total)
    finally:free.put(None);reader.join()
    require(done==total,'The memory of the NAS could not be read completely');return h.hexdigest()
def sha(path):
    if stat.S_ISBLK(os.stat(path).st_mode):return sha_device(path)
    h=hashlib.sha256();done=0;total=os.stat(path).st_size
    with open(path,'rb') as f:
        while block:=f.read(4194304):h.update(block);done+=len(block);report('Checking '+Path(path).name,done,total)
    return h.hexdigest()
def in_slot(hashes,slot):return {k.replace('_b.img','_'+slot+'.img'):v for k,v in hashes.items()}
def identify_firmware(hashes,slot):
    for name,expected in FIRMWARES.items():
        if all(hashes.get(k)==v for k,v in in_slot(expected,slot).items()):return name
    raise RuntimeError('Unsupported stock firmware in slot '+slot.upper()+'; nothing was written')
def stock_slot(plan):
    """The slot that runs LincOS on this NAS. Plans made before v1.1.1 do not name it: it was always B."""
    slot=plan.get('stock_slot','b');require(slot in ('a','b'),'Unknown LincOS slot');return slot
def stock_hashes(plan):
    require(plan.get('firmware') in FIRMWARES,'Unknown firmware');return in_slot(FIRMWARES[plan['firmware']],stock_slot(plan))
def save(path,value):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8');tmp.chmod(0o600);tmp.replace(path)
def read_ab(sector):
    require(len(sector)==512,'Incomplete A/B sector')
    data=sector[:32]
    require(data[:4]==b'\0AB0' and data[4]==1,'Unsupported A/B metadata')
    require(zlib.crc32(data[:28])==struct.unpack('>I',data[28:])[0],'Invalid A/B CRC')
    return list(data[8:12]),list(data[12:16])
def update_ab(sector,a,b):
    read_ab(sector)
    for slot in (a,b):
        require(len(slot)==4 and 0<=slot[0]<=15 and 0<=slot[1]<=7 and slot[2] in (0,1) and slot[3]==0,'Invalid slot fields')
    data=bytearray(sector);data[8:12]=bytes(a);data[12:16]=bytes(b);data[28:32]=struct.pack('>I',zlib.crc32(data[:28]));return bytes(data)
def write_ab(path,a,b):
    with open(path,'r+b',buffering=0) as f:
        f.seek(2048);new=update_ab(f.read(512),a,b);f.seek(2048)
        require(f.write(new)==512,'Short A/B write');os.fsync(f.fileno());f.seek(2048);require(f.read(512)==new,'A/B readback mismatch')
def padded_image(path):
    data=Path(path).read_bytes()
    require(data[:8]==b'ANDROID!' and len(data)<=BOOT_SIZE,'Invalid or oversized Android image')
    require(struct.unpack_from('<I',data,40)[0]==2,'Expected Android header v2')
    return data+b'\0'*(BOOT_SIZE-len(data))
def image_record(path):return {'sha256':sha(path),'bytes':Path(path).stat().st_size,'padded_sha256':hashlib.sha256(padded_image(path)).hexdigest()}
def write_image(path,image,record):
    require(sha(image)==record['sha256'],'Payload hash mismatch')
    data=padded_image(image);require(hashlib.sha256(data).hexdigest()==record['padded_sha256'],'Padded hash mismatch')
    require(int(run('blockdev','--getsize64',path))==BOOT_SIZE,'Unexpected boot partition size')
    with open(path,'r+b',buffering=0) as f:require(f.write(data)==len(data),'Short boot write');os.fsync(f.fileno())
    require(sha(path)==record['padded_sha256'],'Boot partition readback mismatch')
def cpio_records(entries,first=1):
    """newc archive records for (name, mode, data, major, minor)."""
    for ino,(name,mode,data,major,minor) in enumerate(entries,first):
        nb=name.encode()+b'\0';fields=[ino,mode,0,0,2 if stat.S_ISDIR(mode) else 1,0,len(data),0,0,major,minor,len(nb),0]
        header=b'070701'+b''.join(f'{v:08x}'.encode() for v in fields)+nb
        yield header+b'\0'*(-len(header)%4)+data+b'\0'*(-len(data)%4)
CPIO_END=[('dev/console',stat.S_IFCHR|0o600,b'',5,1),('dev/null',stat.S_IFCHR|0o666,b'',1,3),('TRAILER!!!',0,b'',0,0)]
def cpio_base(root,out):
    """Generic RAM disk without its end marker: the app appends /init, keys and addresses, then CPIO_END."""
    root=Path(root);entries=[]
    require((root/'bin/busybox').is_file() and os.access(root/'bin/busybox',os.X_OK),'Missing executable init interpreter')
    for f in sorted(root.rglob('*')):
        name=f.relative_to(root).as_posix();st=f.lstat()
        if name in ('dev/null','dev/console'):continue
        require(stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode),'Unexpected special file: '+name)
        entries.append((name,st.st_mode,os.readlink(f).encode() if f.is_symlink() else f.read_bytes() if f.is_file() else b'',0,0))
    with open(out,'wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',compresslevel=9,mtime=0) as z:
        for record in cpio_records(entries):z.write(record)

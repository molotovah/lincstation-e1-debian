"""Host-side access to full-eMMC backup images: raw or gzip, read by GPT partition."""
import gzip,hashlib,struct,zlib
from pathlib import Path
from e1lib import report,require,sha
CHUNK=4194304
def open_full(record):return open(record['file'],'rb') if record.get('raw') else gzip.open(record['file'],'rb')
def verify_full(record):
    require(Path(record['file']).is_file(),'Full backup is missing: '+record['file'])
    require(sha(record['file'])==(record['raw_sha256'] if record.get('raw') else record['compressed_sha256']),'Full backup changed: '+record['file'])
def read_gpt(f):
    """Return {number: (name, byte offset, byte size, PARTUUID)}."""
    f.seek(512);header=bytearray(f.read(92));require(header[:8]==b'EFI PART','No GPT in the backup image')
    crc=struct.unpack_from('<I',header,16)[0];header[16:20]=bytes(4);require(zlib.crc32(header)==crc,'Invalid GPT header CRC')
    lba,count,size,entries_crc=struct.unpack_from('<QIII',header,72);require(size==128 and count<=128,'Unexpected GPT entries')
    f.seek(lba*512);table=f.read(count*size);require(zlib.crc32(table)==entries_crc,'Invalid GPT entries CRC')
    parts={}
    for i in range(count):
        e=table[i*size:(i+1)*size]
        if any(e[:16]):
            first,last=struct.unpack_from('<QQ',e,32);a,b,c=struct.unpack_from('<IHH',e,16)
            uuid=f'{a:08x}-{b:04x}-{c:04x}-{e[24:26].hex()}-{e[26:32].hex()}'
            parts[i+1]=(e[56:].decode('utf-16-le').split('\0')[0],first*512,(last-first+1)*512,uuid)
    return parts
def chunks(f,offset,size):
    f.seek(offset);done=0
    while done<size:
        data=f.read(min(CHUNK,size-done));require(data,'Backup image is truncated');yield done,data;done+=len(data)
def region_sha(f,offset,size):
    h=hashlib.sha256()
    for done,data in chunks(f,offset,size):h.update(data);report('Reading the backup',done+len(data),size)
    return h.hexdigest()
def extract(f,offset,size,target):
    require(not target.exists(),'Backup file already exists: '+str(target))
    with target.open('xb') as out:
        for _,data in chunks(f,offset,size):out.write(data)
def frames(f,offset,size):
    """Restore stream understood by device.py restore-partition. Zero blocks carry no data."""
    blank=bytes(CHUNK)
    for position,data in chunks(f,offset,size):
        zero=data==blank[:len(data)];yield struct.pack('>QIB',position,len(data),zero)+(b'' if zero else data)

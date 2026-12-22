"""Android boot image (header version 2) and Rockchip resource image, in plain Python."""
import hashlib,struct
PAGE=2048
def _pad(data,size):return data+b'\0'*(-len(data)%size)
def unpack(image):
    """Return the parts of a header v2 boot image."""
    if image[:8]!=b'ANDROID!' or struct.unpack_from('<I',image,40)[0]!=2:raise ValueError('Expected an Android header v2 image')
    kernel,_,ramdisk,_,second,_,_,page=struct.unpack_from('<8I',image,8);dtbo,_,header=struct.unpack_from('<IQI',image,1632);dtb=struct.unpack_from('<I',image,1648)[0]
    if page!=PAGE or header!=1660:raise ValueError('Unexpected boot image layout')
    parts={};offset=PAGE
    for name,size in (('kernel',kernel),('ramdisk',ramdisk),('second',second),('recovery_dtbo',dtbo),('dtb',dtb)):
        parts[name]=image[offset:offset+size];offset+=-(-size//PAGE)*PAGE
        if len(parts[name])!=size:raise ValueError('Truncated boot image')
    return parts
def pack(kernel,ramdisk,second,recovery_dtbo,dtb,cmdline):
    base=0x10000000;digest=hashlib.sha1()
    for part in (kernel,ramdisk,second,recovery_dtbo,dtb):digest.update(part);digest.update(struct.pack('<I',len(part)))
    pages=lambda *parts:sum(-(-len(p)//PAGE) for p in parts);line=cmdline.encode()
    if len(line)>=512:raise ValueError('Kernel command line is too long')
    os_version=((12<<14)<<11)|((2022-2000)<<4)|7
    header=b'ANDROID!'+struct.pack('<10I',len(kernel),base+0x8000,len(ramdisk),base+0x01000000,len(second),base+0x00f00000,base+0x100,PAGE,2,os_version)
    header+=bytes(16)+line.ljust(512,b'\0')+digest.digest().ljust(32,b'\0')+bytes(1024)
    header+=struct.pack('<IQI',len(recovery_dtbo),PAGE*(1+pages(kernel,ramdisk,second)) if recovery_dtbo else 0,1660)+struct.pack('<IQ',len(dtb),base+0x01f00000)
    return b''.join(_pad(p,PAGE) for p in (header,kernel,ramdisk,second,recovery_dtbo,dtb))
def resource_unpack(data):
    if data[:4]!=b'RSCE':raise ValueError('Expected a Rockchip resource image')
    table,entry_size,count=data[9],data[10],struct.unpack_from('<I',data,12)[0];files={}
    for i in range(count):
        entry=data[(table+i*entry_size)*512:][:512]
        if entry[:4]!=b'ENTR':raise ValueError('Invalid resource entry')
        offset,size=struct.unpack_from('<II',entry,260);files[entry[4:224].split(b'\0')[0].decode()]=data[offset*512:offset*512+size]
    return files
def resource_pack(files):
    offset=1+len(files);entries=b'';body=b''
    for name,data in files.items():
        entries+=(b'ENTR'+name.encode().ljust(220,b'\0')+hashlib.sha1(data).digest().ljust(32,b'\0')+struct.pack('<III',20,offset,len(data))).ljust(512,b'\0')
        body+=_pad(data,512);offset+=-(-len(data)//512)
    return (b'RSCE'+struct.pack('<HHBBBxI',0,0,1,1,1,len(files))).ljust(512,b'\0')+entries+body

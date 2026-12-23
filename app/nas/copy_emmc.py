"""Runs in the recovery system: send the whole eMMC to standard output as gzip, using all processor cores.

One thread reads, one computes SHA-256, and the others compress. Each block is a separate gzip member with its own CRC,
which every gzip program reads as one file. The last line of standard error gives the size and SHA-256 of the contents."""
import hashlib,json,mmap,os,queue,sys,threading,time,zlib
from progress import nas_hook
BLOCK=4194304
def member(data):
    # Apps and pictures are compressed already. A small sample tells: such a block is stored as it is, which is much faster.
    sample=b''.join(data[i*len(data)//8:][:8192] for i in range(8));level=0 if len(zlib.compress(sample,1))>.95*len(sample) else 1
    z=zlib.compressobj(level,zlib.DEFLATED,31);return z.compress(data)+z.flush()
def blocks(path):
    # O_DIRECT gives what the flash really holds and leaves the memory of the NAS free.
    f=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECT',0) if path.startswith('/dev/') else os.O_RDONLY)
    try:
        with mmap.mmap(-1,BLOCK) as buffer:
            while n:=os.readv(f,[buffer]):yield buffer[:n]
    finally:os.close(f)
def copy(path,total,out,hook,workers=None):
    workers=workers or max(os.cpu_count() or 1,2);jobs=queue.Queue(workers*2);ordered=queue.Queue(workers*4);hashing=queue.Queue(workers*2);failed=[];stop=threading.Event();digest=hashlib.sha256();blank=bytes(BLOCK);empty=member(blank)
    def put(where,item):
        while not stop.is_set():
            try:where.put(item,timeout=.5);return
            except queue.Full:pass
        raise RuntimeError('stopped')
    def guard(action):
        def run():
            try:action()
            except BaseException as e:failed.append(e);stop.set()
        t=threading.Thread(target=run,daemon=True);t.start();return t
    def take(where):
        while not stop.is_set():
            try:return where.get(timeout=.5)
            except queue.Empty:pass
        raise RuntimeError('stopped')
    def read():
        for data in blocks(path):
            result=queue.Queue(1);put(hashing,data);put(ordered,(len(data),result))
            if data==blank:result.put(empty)
            else:put(jobs,(data,result))
        put(hashing,None);put(ordered,None)
        for _ in range(workers):put(jobs,None)
    def compress():
        while item:=take(jobs):item[1].put(member(item[0]))
    def sum_up():
        while (data:=take(hashing)) is not None:digest.update(data)
    threads=[guard(sum_up)]+[guard(compress) for _ in range(workers)]+[guard(read)];done=0
    try:
        while item:=take(ordered):out.write(take(item[1]));done+=item[0];hook('Copying',done,total)
        out.flush()
        for t in threads:t.join()
    except RuntimeError:pass
    finally:stop.set()
    if failed:raise failed[0]
    return dict(bytes=done,sha256=digest.hexdigest())
if __name__=='__main__':
    print(json.dumps(copy(sys.argv[1],int(sys.argv[2]),sys.stdout.buffer,nas_hook())),file=sys.stderr)

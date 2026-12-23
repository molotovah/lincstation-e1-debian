#!/bin/sh
# Compile system/wifi/e1_sdio_1v8.ko again, for the kernel version in app/nas/e1lib.py. From the repository folder:
#   docker run --rm -v "$PWD:/repo:ro" -v "$PWD/system/wifi:/out" debian:trixie sh /repo/system/wifi/driver/rebuild.sh
# The Debian packages come from snapshot.debian.org, because the archive keeps only the newest kernels.
set -eu
V=6.12.113; K=$V+deb13; CROSS=
apt-get update -qq
if [ "$(uname -m)" = aarch64 ]; then
    apt-get install -y -qq --no-install-recommends gcc-14 make ca-certificates python3 >/dev/null
    ln -sf gcc-14 /usr/bin/gcc
else
    apt-get install -y -qq --no-install-recommends gcc-14-aarch64-linux-gnu make ca-certificates python3 >/dev/null
    ln -sf aarch64-linux-gnu-gcc-14 /usr/bin/aarch64-linux-gnu-gcc; CROSS=aarch64-linux-gnu-
fi
mkdir /build; cd /build; cp /repo/system/wifi/driver/e1_sdio_1v8.c /repo/system/wifi/driver/Makefile .
python3 - "$V-1" "$K" "$(dpkg --print-architecture)" <<'X'
import hashlib,json,sys,urllib.request
version,kernel,arch=sys.argv[1:];site='https://snapshot.debian.org'
get=lambda path:urllib.request.urlopen(site+path,timeout=60).read()
for name,wanted in (('linux-headers-'+kernel+'-arm64','arm64'),('linux-headers-'+kernel+'-common','all'),('linux-kbuild-'+kernel,arch)):
    digest=next(f['hash'] for f in json.loads(get(f'/mr/binary/{name}/{version}/binfiles'))['result'] if f['architecture']==wanted)
    data=get('/file/'+digest);assert hashlib.sha1(data).hexdigest()==digest;open(name+'.deb','wb').write(data)
X
for d in *.deb; do dpkg-deb -x "$d" /; done
H=/usr/src/linux-headers-$K-arm64
rm -f "$H/vmlinux" # used only for debug data
make -C "$H" M=/build ARCH=arm64 CROSS_COMPILE=$CROSS modules
"${CROSS}strip" --strip-debug e1_sdio_1v8.ko
cp e1_sdio_1v8.ko /out/; sha256sum e1_sdio_1v8.ko

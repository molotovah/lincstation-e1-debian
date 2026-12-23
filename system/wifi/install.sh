#!/bin/sh
# Add the Wi-Fi fix and the priority of the cable to a NAS installed with v1.0.3 or older. Run as root on the NAS, from a copy of this repository.
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run with sudo." >&2; exit 1; }
grep -q 'LincStation E1' /proc/device-tree/model || { echo "This is not a LincStation E1." >&2; exit 1; }
K=$(uname -r)
[ "$(modinfo -F vermagic ./e1_sdio_1v8.ko | cut -d' ' -f1)" = "$K" ] || { echo "The module is not for kernel $K. See driver/rebuild.sh." >&2; exit 1; }
install -D -m 644 e1_sdio_1v8.ko "/lib/modules/$K/updates/e1_sdio_1v8.ko"; depmod "$K"
install -m 755 lincstation-wifi /usr/local/sbin/lincstation-wifi
install -m 755 ../network/lincstation-net /usr/local/sbin/lincstation-net
install -m 644 ../network/lincstation-net.conf /etc/sysctl.d/50-lincstation-net.conf
for u in ../network/lincstation-net.service ../disks/lincstation-disks.service lincstation-wifi.service lincstation-wifi-roam.service lincstation-wifi-roam.timer; do install -m 644 "$u" "/etc/systemd/system/${u##*/}"; done
systemctl daemon-reload; systemctl enable lincstation-net.service lincstation-disks.service lincstation-wifi.service lincstation-wifi-roam.timer
echo "Installed. Restart the NAS, then check with: lincstation-wifi status"

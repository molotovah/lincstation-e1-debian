# Slow Wi-Fi on the LincStation E1

## The problem

With the plain Debian kernel, Wi-Fi works but is slow, even with a strong signal: about 2 MB/s from the NAS and 5 MB/s to the NAS. This comes with the change to Debian and OpenMediaVault. We did not measure the speed under LincOS.

**The cause.** The Wi-Fi card (Realtek RTL8822CS) is connected to the processor by an SDIO bus whose signals are wired to a fixed 1.8 V supply.

1. A card that is already at 1.8 V should say so when it starts (`S18A = 0`). This card asks for a change of voltage instead (`S18A = 1`).
2. The kernel sends the command for the change (CMD11). It fails: `Unexpected CMD11 timeout` in the kernel log.
3. The kernel falls back to the slow mode of the bus: 50 MHz instead of 200 MHz.

Describing the 1.8 V supply in the device tree (`vqmmc-supply`) does not help: the kernel still sends CMD11.

## The fix

| Part | What it does |
| --- | --- |
| `e1_sdio_1v8.ko` | Small kernel module. For this bus only, it corrects the answer of the card, so the kernel skips CMD11 and uses the fast mode (SDR104) |
| `lincstation-wifi.service` | At start-up: loads the module, restarts the Wi-Fi card once, before the network services start, and switches off its power saving |
| `lincstation-wifi-roam.timer` | Every five minutes: if the signal is weak, changes to a clearly stronger access point of the same network |
| `lincstation-disks.service` | Checks again the disks of a Btrfs mirror that were not ready. See below |

If the module is missing, or does not match the kernel, Wi-Fi still works in the slow mode.

The kernel of the NAS stays at the tested version, so the module keeps working after normal updates. For another kernel, compile it with `system/wifi/driver/rebuild.sh`.

**About the disks.** In one test, the volume of a Btrfs mirror was not mounted after a restart. The Wi-Fi card had been restarted while the disks were being detected. udev has a known weak point here: it can look at one disk just before the other is known. We could not prove that the Wi-Fi restart was the trigger. The Wi-Fi service now waits for the disks, and `lincstation-disks.service` repairs that state. No data was lost.

## Results

Raw network speed (TCP) on 5 GHz, signal about -57 dBm:

| | From the NAS | To the NAS |
| --- | --- | --- |
| Before | 2.2 MB/s | 5.3 MB/s |
| With the fix | 4.4 MB/s | 16.6 MB/s |
| With the fix and the `performance` governor | 8.1 MB/s | 15.5 MB/s |

Copy of a 157 MB file with Windows to a shared folder, Ethernet off, with the fix and the `performance` governor: 13.0 MB/s to the NAS and 7.3 MB/s from the NAS. The data came back identical.

The final version was checked over five restarts in a row: fast mode, volume mounted, and no failed service each time. The change to a stronger access point has not been seen working yet, because the NAS always chose the strong one.

Sending stays slower than receiving, because the Linux driver sends packets one by one. For the best speed, choose the `performance` governor in OpenMediaVault, in **System**, then **Power Management**. The NAS then uses a little more power. The installer leaves the default setting.

## Cable and Wi-Fi together

Up to v1.0.3, a NAS with both connections on the same network could use Wi-Fi although the cable was plugged in, without any message.

| Cause | Fix |
| --- | --- |
| Linux used the card that was connected first. After the cable was unplugged and plugged in again, that was Wi-Fi, until the next restart | `lincstation-net.service` puts the local routes of Wi-Fi after those of the cable |
| Each card also answered for the address of the other one, so a PC could reach the cable address through Wi-Fi | `/etc/sysctl.d/50-lincstation-net.conf`: each card answers only for its own address |
| Windows added a second connection over Wi-Fi to the same copy (SMB multichannel) | `server multi channel support = no`, in the extra options of SMB in OpenMediaVault |

Copy of a 5.92 GB file with Windows to a shared folder, after the cable had been unplugged and plugged in again (2026-12-23). The data came back identical each time:

| | Time | Average | Card used |
| --- | ---: | ---: | --- |
| Before | about 4 min | about 23 MB/s | 1.4 GB by cable, the rest by Wi-Fi |
| Cable first | 116 s | 51 MB/s | Wi-Fi for the first minute, because Windows remembered the old path, then both |
| Cable first, without multichannel | 89 s | 66 MB/s | Cable only |

The cable was then unplugged for 31 seconds: the NAS used it again as soon as it was back. After a restart, the three settings were active and the cable was still first.

## Add the fix to a NAS that is already installed

For a NAS installed with v1.0.3 or older. Step 2 adds the fast Wi-Fi mode and the priority of the cable. For the last part, open **Services**, **SMB/CIFS**, **Settings** in OpenMediaVault, and add `server multi channel support = no` to the extra options.

1. Connect to the NAS with SSH. The command is in `LOGIN.txt`, in the backup folder on your PC.
2. Run:

   ```sh
   curl -L https://github.com/molotovah/lincstation-e1-debian/archive/refs/heads/main.tar.gz | tar xz
   sudo sh lincstation-e1-debian-main/system/wifi/install.sh
   sudo reboot
   ```

3. After the restart, `sudo lincstation-wifi status` must show `200000000 Hz`.

To remove it:

```sh
sudo systemctl disable lincstation-wifi.service lincstation-wifi-roam.timer lincstation-net.service
sudo rm /etc/sysctl.d/50-lincstation-net.conf
sudo reboot
```

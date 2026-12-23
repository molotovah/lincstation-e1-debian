# What was tested

Two LincStation E1 units were used: the original author's (October 2026) and a second one with LincOS v2.00.10-1.20261211 (December 2026).

## The assistant

- **Simulated NAS:** backup, installation and restore pass. Each task was also stopped at every operation, with and without a power cut, then started again: each one finished correctly.
- **Real NAS:** the three tasks passed one after the other on 2026-12-22, on the second E1, with v1.0.0-beta.1. They ran from the command line on a Linux PC, without a power cycle:

| Task | Result | Time |
| --- | --- | ---: |
| `restore`, from installed OpenMediaVault | LincOS booted with its original boot images and slot fields | 36 min |
| `backup`, into an empty folder | Copy checked; LincOS booted again | 37 min |
| `install`, with that backup | OMV 8.9.4-1, login verified | 25 min |

- **Copy of the backup:** the Windows program of v1.0.0-beta.2, run with `--cli copy`, copied 6.4 GB to a network folder and checked it in 2 minutes.
- **Window of the Windows program:** on the same day and NAS, `Back up LincOS` with v1.0.0-beta.4 (28 min), then `Install OpenMediaVault` with v1.0.0-beta.5 and an existing backup (18 min). Both passed.
- **Since then** the window was drawn again with Qt. On Linux, a test uses it with real mouse clicks: backup, installation and restore all pass with the real engine and the simulated NAS. On Windows, v1.0.0-beta.7 found the real NAS, but no task was started: **the new window has not run a task on a real NAS yet**. The Linux program has not been tried on a desktop PC yet.
- **Disk monitoring** was applied to the installed OpenMediaVault on the real NAS, twice in a row: both disks are watched, with one weekly test each. It has not run as part of a full installation yet.

## LincOS without the full backup

Tried once on the second E1, on 2026-12-22, with a development version. The assistant does not offer it yet. The stock boot B image was written back, and the `metadata` and `userdata` partitions were filled with zeros. LincOS itself is in the `super` partition, which this project never writes. It started as a new device on v2.00.10-1.20261211: creating an account, logging in and switching on the Console all worked. Settings, apps and files from before are lost this way, and the stock boot B image is still needed.

## Not tested

- Interrupting a task on a real NAS.
- A newer Linux kernel than 6.12.113.
- Repair through Rockchip maskrom mode, if both boot slots are lost.
- Other LincOS versions, other E1 board revisions, NVMe disks.
- Sound from the NAS to Bluetooth headphones or speakers, and Bluetooth keyboards and mice.
- USB devices other than a storage stick.
- A desktop and 3D graphics on the second E1.
- HDMI in 4K at 60 Hz, and surround sound.
- The 2.5 Gbit/s link on the second E1: its network runs at 1 Gbit/s.

## Command-line version on a second E1

Run on 2026-12-22 on a second E1 with LincOS v2.00.10-1.20261211, from Ubuntu in WSL 2 on an x86-64 Windows PC. This was the command-line version that came before the assistant (commit `5a0839d`). The assistant uses the same on-device program and image format.

| Step | Result | Time |
| --- | --- | ---: |
| `build` (Docker, emulated ARM64 root) | Artifacts matched the manifest | under 10 min |
| Recovery in slot A, then back to LincOS | Passed | about 3 min each way |
| `backup-offline` | Hash verified; stock partitions matched | 26 min |
| `restore-stock` from recovery, LincOS still installed | Hashes matched twice; LincOS booted, web page and SMB answered | 22 min |
| `stage-b`, `install`, first Debian boot | Passed | 9 min |
| `finish` (OMV 8.9.4-1) | OMV login verified | 11 to 13 min |
| Return to LincOS from installed Debian, including `finish-restore` | LincOS booted twice, with its original boot A and slot fields | 31 min |
| Second OMV installation | Passed | 21 min |

All restarts worked without a power cycle.

## Power-off

`systemctl poweroff` dropped the NAS off the network about 8 seconds after the command, and it stayed off. The previous boot's journal ends with filesystem sync and "System Power Off". With the PMIC's `system-power-controller` property removed, Linux powers off through PSCI. Pressing the front power button brought it back into installed slot A in about 30–40 seconds. Wi-Fi, Bluetooth and the `balanced` fan profile were all active after that boot, with no failed units. A second `systemctl poweroff` was checked by eye: the board powered off completely, with no lights, the fan stopped and the hard drives spun down.

## Fan curve

The upstream device tree's fan trips are at 25, 35 and 45 °C. On the migrated E1 the CPU idled at 36–37 °C, so the fan ran at pwm 170/255, about 2,230 RPM. Moving the trips to 25, 50 and 60 °C at runtime gave these results:

| Time | CPU | Fan | Drives (sda/sdb) |
| --- | --- | --- | --- |
| Before | 37 °C | pwm 170, 2,226 RPM | 33/33 °C |
| +1 min | 34 °C | pwm 50, 1,259 RPM | 33/33 °C |
| +2 min | 34 °C | pwm 90, 1,348 RPM | 33/34 °C |
| +3 min | 35 °C | pwm 90, 1,378 RPM | 34/34 °C |

The drives are WD Red Plus 4 TB (WD40EFPX, 5,400 RPM). The `lincstation-fan` service replaced deliberately restored upstream trips with the configured ones. An invalid config (medium at 80 °C) was rejected, and the trips were left unchanged. After about two hours idle on the 25/50/60 °C curve (now the `quiet` profile), the drives had settled at 38 °C, with the CPU at 38–41 °C and the fan at 1,000–1,300 RPM. That led to the three profiles. `balanced` (25/45/55 °C) is the default, and `performance` keeps the upstream curve. Switching between all three profiles applied the expected trips and saved the choice, and a service restart reapplied the saved profile. An unknown profile name was rejected, and an older config file without `FAN_PROFILE` was treated as `custom`.

These were idle measurements. Drive temperatures under sustained load with the quieter curve haven't been measured yet.

## Wi-Fi and Bluetooth

The E1 uses a Realtek **RTL8822CS** module: Wi-Fi over SDIO (`mmc1`, ID `024c:c822`) and Bluetooth over `uart1` with the H5 protocol. The stock Android device tree identifies it as `rtl8822cs`.

**What was wrong.** The upstream E1 device tree used the module's `vcc_wl` and `vccio_wl` GPIO regulators as switchable `vmmc`/`vqmmc` SDIO supplies. In that setup the card timed out during initialisation (`error -110`, then `Unexpected CMD11 timeout`), so Wi-Fi never appeared. The stock firmware keeps both supplies always on and doesn't attach them to the SDIO controller. Two more problems followed: the drivers load in the early boot environment, which only carried Ethernet firmware, and SDIO start-up occasionally failed at boot.

**Changes:**

- The device tree marks `vcc_wl` and `vccio_wl` `regulator-always-on`/`regulator-boot-on`, and drops `vmmc-supply`/`vqmmc-supply` from `sdmmc1`. A structural comparison of the binaries shows exactly these six property changes from the previous tested DTB. Stock DTBO overlays still apply, and the PMIC `system-power-controller` removal is intact. The new DTB SHA-256 is `1fce124bfe67804135ad04f40756754aa7b149fab9794a9dfc3f2716848da933`.
- The early boot environment includes `rtw88/rtw8822c_fw.bin`, `rtw88/rtw8822c_wow_fw.bin`, `rtl_bt/rtl8822cs_fw.bin` and `rtl_bt/rtl8822cs_config.bin`.
- If no SDIO card has appeared by the end of early boot, the init script re-probes the SDIO controller up to three times.
- `iw`, `bluez` and `wireless-regdb` are now in the base system.

**Results on the migrated E1:**

- Re-probing the SDIO controller succeeded 6 times out of 6. Each time the link settled at 50 MHz high speed; SDR104 wasn't reached. This is fixed since: see [Slow Wi-Fi](WIFI.md).
- Across three consecutive reboots with all changes in place, `wlan0` and `hci0` came up automatically every time. Each boot took about 55–60 seconds, with no failed systemd units.
- Wi-Fi firmware 9.9.15 loaded. A scan found 29 networks on both 2.4 GHz and 5 GHz, with signals up to −21 dBm.
- Bluetooth firmware `0xb5d66dcb` and its config loaded. The controller `hci0` powered on, and a 12-second scan found 15 devices.
- Bluetooth pairing and audio were not tested on this unit.

**Results on the second E1** (2026-12-23, OMV 8.9.4, 5 GHz network at about -57 dBm, Ethernet switched off):

- Joining a WPA2 network from the OpenMediaVault web page worked, with a fixed address. The connection came back by itself after a restart.
- Speed over SSH with v1.0.1: about 3 MB/s from the NAS and 6.5 MB/s to the NAS. The cause was found and fixed on this NAS: see [Slow Wi-Fi](WIFI.md) for the cause, the fix and the results. The new images that include the fix have not been installed on a real NAS yet. Ethernet is much faster: 92 MB/s when writing to a shared folder.
- Bluetooth: the NAS found an iPhone and paired with it through `bluetoothctl`, with a code to confirm. The iPhone disconnected just after, because the NAS offered no service that it could use.
- Bluetooth sound: with the packages `bluez-alsa-utils` and `alsa-utils` added, the iPhone connected to the NAS as to a speaker (SBC, 44.1 kHz, 328 kbit/s), and the NAS played its music on a TV over HDMI. The sound, the volume control and the pause button were checked by the user, and the logs showed no error. The recorded playback was short, about 35 seconds. The packages were then removed.
- The kernel logged one `rtw88` warning, "firmware failed to ack driver for entering Deep Power mode". No loss of connection was seen.

## Wake-on-LAN and the clock

Tested on the second E1 on 2026-12-23, from power-off:

- Magic packets to the Ethernet address, then to the Wi-Fi address, did not start the NAS. Wake-up was switched on for both cards, and packets sent before the power-off had reached the NAS.
- The reason: the network card has no link while the NAS is off. With wake-up on, the port of the router went down at power-off and stayed down until the clock started the NAS again, about 220 seconds later. The card cannot receive a magic packet in that state.
- Suspend is not an alternative with this kernel. A simulated suspend (`pm_test` set to `devices`, s2idle) froze the NAS, and the watchdog restarted it. Do not use the standby modes of OpenMediaVault.
- The clock did start it: `rtcwake -d rtc0 -m no -s 330`, then `systemctl poweroff`.
- In v1.0.0, a file of this project hid the Wake-on-LAN setting of OpenMediaVault for Ethernet. This is fixed in v1.0.1. The new file order was checked on the running NAS, without a restart or a new installation.

## Front lights

Tested on the second E1 on 2026-12-23. In v1.0.2 and older, the network light stayed off, and both disk lights blinked together for any disk.

- `lincstation-leds.service` ties the white network light to the Ethernet link, and gives each bay its own light. The light blinks while its disk works, and is off when the disk is idle.
- Reading one disk made only one light blink, and reading the other disk only the other light. These are the states reported by Linux. The network light and S1 were also seen working. The serial numbers confirmed the order: the disk in bay 1 has the light S1, and the disk in bay 2 has S2.
- The service uses less than 1% of one processor core and about 10 MB of memory. It started by itself after two restarts.

## Hardware check

Run on the second E1 on 2026-12-23, with OpenMediaVault 8.9.4-1:

| Part | Result |
| --- | --- |
| Processor | Four cores at full load for 25 seconds: 50 °C, full speed, no calculation error |
| Memory | 1.5 GB written and read back without error. This is not a full memory test |
| Internal memory (eMMC) | 185 MB/s reading, 149 MB/s writing |
| Disk bays | Two disks, with links of 6 and 3 Gbit/s. The slower disk is limited to 3 Gbit/s by design |
| Fan | 879, 1,759 and 2,961 RPM for three requested speeds |
| Wi-Fi and Bluetooth | Networks found on 2.4 and 5 GHz, and four Bluetooth devices found |
| Graphics and video decoder | Recognised by Linux. Not used in this check |

## USB ports

Tested on the second E1 on 2026-12-23, with OpenMediaVault 8.9.4-1 and one SanDisk Extreme 64 GB stick, moved from port to port while the NAS was running. The read speeds were measured directly from the device:

| Port | Link | Read | Speed |
| --- | --- | ---: | ---: |
| Rear, top (USB 2.0) | 480 Mbit/s | 1 GiB | 37.8 MB/s |
| Rear, bottom (USB 2.0) | 480 Mbit/s | 256 MiB | 37.7 MB/s |
| Front, blue (USB 3) | 5 Gbit/s | 1 GiB | 241 MB/s |

Writing was tested on the front port, on the NTFS partition of the stick: a 512 MiB file was written at 57 MB/s, including the final flush. The partition was then unmounted and mounted again, and the file was read back at 201 MB/s with the same SHA-256. The same test with 256 MiB on the rear ports gave 26 MB/s (top) and 28 MB/s (bottom) when writing, and 34 MB/s on both when reading, also with the same SHA-256.

No error was seen. On the first try, the stick was not detected in the bottom rear port. It was detected after it was taken out and pushed in again.

## HDMI picture and sound

Tested on the second E1 on 2026-12-23, with OpenMediaVault 8.9.4-1 and a Hisense 4K TV. The TV was plugged in while the NAS was running, and Linux detected it. The test tools `modetest` (package `libdrm-tests`) and `speaker-test` (package `alsa-utils`) were added for this test.

| Mode | Picture, checked by eye | Sound, checked by ear |
| --- | --- | --- |
| 1920x1080 at 60 Hz | Sharp colour bars | Left and right voices on the correct side |
| 3840x2160 at 30 Hz | Sharp pattern | Left and right voices on the correct side |

With this TV, Linux offers 4K at 24, 25 and 30 Hz, but not at 60 Hz. This test shows still pictures. For video, see [Hardware video decoding](#hardware-video-decoding).

## Power button and power cut

Tested on the second E1 on 2026-12-23, with OpenMediaVault and a Btrfs mirror:

- One short press shut the NAS down cleanly: the shared volume was unmounted before the power-off, about 4 seconds after the press.
- When the power supply was plugged in again, the NAS started by itself.
- The clock used at start-up (`rtc0`) lost the time while the NAS was unplugged. The network time service corrected it about 5 seconds after it started. Without internet, the time would stay wrong after a power cut.
- Both disks had been taken out and put back in the same bays. The mirror came back complete, and a check of its data found no error.

## Hardware video decoding

Tested on the migrated E1 (Debian kernel 6.12.113, GStreamer 1.26), after installing `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-good`, `gstreamer1.0-libav`, `gstreamer1.0-tools` and `v4l-utils`. The APT dry run removed nothing.

The kernel's `hantro_vpu` driver exposes the decoder as `/dev/video0`, the encoder as `/dev/video1`, and the RGA 2D block as `/dev/video2`. The decoder reports:

| Codec | Max resolution |
| --- | --- |
| H.264 | 1920×1088 |
| MPEG-2 | 1920×1088 |
| VP8 | 3840×2160 |

It outputs NV12. The board's device tree has no `rkvdec` node, so there's no hardware HEVC/H.265 or VP9 decoding, and no H.264 above 1080p.

A 20-second 1080p30 H.264 High-profile clip (600 frames), decoded to `fakesink`:

| Test | Hardware (`v4l2slh264dec`) | Software (`avdec_h264`) |
| --- | --- | --- |
| Fastest possible decode | 38 fps, 21% of total CPU | 79 fps, 80% of total CPU |
| Real-time playback at 30 fps | 17% of total CPU | 33% of total CPU |

- All 600 hardware-decoded frames were bit-identical to the software decode (SHA-1 per frame after conversion to I420).
- The hardware decoder halves CPU use during normal playback, but it's slower than four-core software decoding at full speed. Here it was enough for 1080p30, not 1080p60.
- GStreamer ranks `v4l2slh264dec` (primary + 1) above `avdec_h264` (primary), and `playbin` chose the hardware decoder automatically.
- VLC and mpv decode through Debian's FFmpeg, which supports only stateful V4L2 decoders, so they can't use this one.
- Parole was installed (4 packages, nothing removed), but it wasn't launched against a display. Its automatic decoder choice comes from the `playbin` test above.

**Results on the second E1** (2026-12-23, OpenMediaVault 8.9.4-1, kernel 6.12.113, GStreamer 1.26.2, `performance` governor), with synthetic 20-second H.264 High clips at about 10 Mbit/s:

| Test | Hardware (`v4l2slh264dec`) | Software (`avdec_h264`) |
| --- | --- | --- |
| 1080p30 clip, fastest possible decode | 35 fps, 21% of total CPU | 48 fps, 88% of total CPU |
| 1080p60 clip, fastest possible decode | 35 fps, 20% of total CPU | Not measured |

- All 600 frames of the 1080p30 clip were identical with both decoders (SHA-1 per frame, in I420).
- The 1080p30 clip played on a TV over HDMI at 30 fps, with no dropped frame reported and 18% of total CPU. By eye, the movement was smooth and the picture was clean.
- That playback used the RGA block to convert the picture, and set the TV to 1080p: `v4l2slh264dec ! v4l2convert ! video/x-raw,format=BGRx,width=1920,height=1080 ! queue ! kmssink driver-name=rockchip connector-id=70 force-modesetting=true`.
- Sending the decoded picture directly to `kmssink`, with the TV in 4K, failed with "drmModeSetPlane failed: No space left on device". The cause was not investigated.

**H.265, VP9 and 4K H.264** (sources read on 2026-12-23, nothing tried on an E1): these need the other decoder of the RK3568, called VDPU346. The official Linux sources, up to version 7.4, have no support for it in the `rkvdec` driver and no node for it in the device tree. A newer Debian kernel alone would therefore not help. Patches were [posted in January 2026](https://lkml.org/lkml/2026/1/10/140) for H.264 and HEVC, but are not in those sources. Using them means building and maintaining a modified kernel.

# What was tested

✅ works · 🟡 works with limits · ❌ does not work · ❔ not tested

| | Unit 1 | Unit 2 |
| --- | --- | --- |
| **Owner** | Original author | Maintainer of this project |
| **Tested** | October 2026 | December 2026 |
| **LincOS before** | Not recorded here | v2.00.10-1.20261211 |

## Summary

| | Part | Unit | Result |
| :-: | --- | :-: | --- |
| ✅ | [The three tasks](#the-assistant) | 2 | Backup, installation and return to LincOS |
| ✅ | [The new window](#the-assistant) | 2 | Return to LincOS and installation on a real NAS, from Windows |
| ✅ | [OpenMediaVault settings put back](#the-assistant) | 2 | After a return to LincOS and a new installation |
| ✅ | [Processor, memory, disk bays](#hardware-check) | 2 | No error |
| ✅ | [USB ports](#usb-ports) | 2 | Reading and writing on all three, and a wireless keyboard |
| ✅ | [Wi-Fi](#wi-fi) | 1, 2 | 2.4 and 5 GHz. [Speed fixed](WIFI.md) in v1.0.2 |
| ✅ | [Cable and Wi-Fi together](#wi-fi) | 2 | The cable is used first, since v1.0.4 |
| 🟡 | [Bluetooth](#bluetooth) | 2 | Pairing and sound, with extra software |
| 🟡 | [HDMI](#hdmi-picture-and-sound) | 2 | Up to 4K at 30 Hz, with stereo sound |
| 🟡 | [Video decoding](#hardware-video-decoding) | 1, 2 | H.264 in 1080p at 30 fps. No H.265 |
| ✅ | [Fan](#fan) | 1, 2 | Three profiles, and faster when a hard disk is hot |
| ✅ | [Front lights](#front-lights) | 2 | Network light, and one light for each disk |
| ✅ | [Power button, power cut](#power) | 2 | Clean shutdown, automatic restart |
| ✅ | [Start at a set time](#wake-up-and-standby) | 2 | The clock starts the NAS |
| ✅ | [Wake-on-LAN with network standby](#wake-up-and-standby) | 2 | Started by a magic packet, by the front button and by the clock |
| ❌ | [Wake-on-LAN after a power-off, normal standby](#wake-up-and-standby) | 2 | Network card off, and a freeze |

### Not tested

| Area | ❔ |
| --- | --- |
| **Installation** | installation and return with LincOS running from slot A: simulated NAS only · Interrupting a task on purpose on a real NAS · the Linux program on a real NAS · a complete cycle with the [last two corrections](#how-long-it-takes) of v1.1.0 · a return to LincOS from the second copy, on another PC |
| **System** | Linux newer than 6.12.113 · other LincOS versions · other E1 board revisions · repair through Rockchip maskrom mode, if both boot slots are lost |
| **Disks and USB** | NVMe disks · other USB devices than a stick and a keyboard |
| **Network** | 2.5 Gbit/s on unit 2: its network runs at 1 Gbit/s |
| **Screen and sound** | A desktop and 3D graphics on unit 2 · 4K at 60 Hz · surround sound |
| **Bluetooth** | Keyboards and mice |
| **Fan** | Disk temperatures under a long load with the quieter curve |

---

## The assistant

**Real NAS**, unit 2, 2026-12-22:

| | Task | Version | Result | Time |
| :-: | --- | --- | --- | ---: |
| ✅ | `restore`, from installed OpenMediaVault | beta.1, command line | LincOS booted with its original boot images and slot fields | 36 min |
| ✅ | `backup`, into an empty folder | beta.1, command line | Copy checked, LincOS booted again | 37 min |
| ✅ | `install`, with that backup | beta.1, command line | OMV 8.9.4-1, login verified | 25 min |
| ✅ | `Back up LincOS` | beta.4, first Windows window | Passed | 28 min |
| ✅ | `Install OpenMediaVault`, with a backup | beta.5, first Windows window | Passed | 18 min |
| ✅ | `--cli copy`, 6.4 GB to a network folder | beta.2, Windows program | Copied and checked | 2 min |
| ✅ | `Go back to LincOS`, settings saved first | v1.1.0-beta.1, new window | LincOS fully back. The assistant stopped in the last step, see below | about 30 min |
| ✅ | `Install OpenMediaVault`, with a new backup and the settings | after v1.1.0-beta.4, new window | Shared folders, user, network and tasks came back | 37 min |
| ✅ | `Go back to LincOS`, settings saved first | v1.1.0-beta.6 | Passed without a stop | 13 min |
| ✅ | `Install OpenMediaVault`, with a new backup and the settings | v1.1.0-beta.6 | Everything came back, except the Wake-on-LAN choice, see below | 40 min |

**LincOS in slot A**, on the NAS of a user, 2026-12-29: `Back up LincOS` with v1.1.1-beta.1 passed in 19 min. LincOS started again, and the start-up partitions and slot fields were the same as before ([issue 1](https://github.com/molotovah/lincstation-e1-debian/issues/1)).

On 2026-12-31, `Install OpenMediaVault` with the same version started Debian on that NAS, then stopped: no internet name could be found. The user reports that they went back to LincOS. The assistant now looks for a DNS server that answers before it erases LincOS, and again before it downloads the packages. This has automatic tests, and has not been tried on a real NAS.

On unit 2, the last four ran on 2026-12-23, without a power cycle. At the end of the first return, LincOS restarted its network and the assistant lost the connection. Starting the task again finished it in 36 seconds. The assistant now connects again by itself, and the second return finished without help.

The Wake-on-LAN choice is now put back with the other settings. This correction has an automatic test, and has not been tried on a real NAS.

The other versions are v1.0.0 betas. The first three tasks ran one after the other from a Linux PC, without a power cycle.

**Simulated NAS:**

| | Test | Result |
| :-: | --- | --- |
| ✅ | The three tasks | Passed |
| ✅ | Each task stopped at every operation, with and without a power cut, then started again | Finished correctly each time |
| ✅ | The new Qt window, with real mouse clicks, on Linux | The three tasks passed with the real engine |

> [!NOTE]
> The Linux program has not been tried on a desktop PC.

**Disk monitoring** was applied twice in a row to the installed OpenMediaVault: both disks are watched, with one weekly test each.

**OpenMediaVault settings**, saved before a return to LincOS and put back after a new installation (2026-12-23, new in v1.1.0):

| | Test | Result |
| :-: | --- | --- |
| ✅ | Saving, on unit 2 | Shared folders, users, network and tasks were in the copy. The NAS was only read |
| ✅ | Putting them back, on unit 2 | Four shared folders, a user, cable and Wi-Fi came back in 2 min 45 s |
| ✅ | Putting them back, on OMV 8.9.4-1 in a container on a PC | Four shared folders, a user with the same passwords, SMB, mounts and tasks came back |
| ✅ | Settings of another NAS, or a missing disk | Refused, nothing changed |
| ✅ | A provoked failure of SMB | The previous settings came back, and the new user was removed |
| ✅ | Interruptions, on the simulated NAS | Finished correctly each time |

In the container, `cpupower` and `smartmontools` could not start, because it has no such hardware. The assistant reports such parts and keeps the rest.

### How long it takes

Unit 2, internal memory of 62.5 GB, Windows PC on a network cable at 1 Gbit/s. "Before" is what the assistant took up to v1.0.4.

| Step | Before | v1.1.0-beta.4 | v1.1.0-beta.6 | Why it is faster |
| --- | ---: | ---: | ---: | --- |
| Copy of LincOS to the PC, and its check | 29 min | **14 min** | 22 min, see below | The four cores of the NAS compress; reading does not wait for them |
| Preparing and starting the recovery system | 3 min | 2 min | 2 min | |
| Writing Linux | 4 min | 2 min | 2 min | |
| Installing OpenMediaVault | 15 min | 13 min | **9 min** | Services start once, after all packages. A start-up file that the E1 does not use is not built |
| Putting the settings back | | 3 min | 3 min | New |
| **Whole installation, with a new backup** | | **37 min** | **40 min** | |
| **Return to LincOS** | | | **12.5 min** | LincOS is read back once after writing, not twice |

Both cycles were made on 2026-12-23.

**What limits each step**, measured every 2 seconds in the second cycle:

| Step | Limit |
| --- | --- |
| Copy: parts with data | The four cores of the NAS, which compress |
| Copy: empty parts | The internal memory, up to 122 MB/s |
| Check of the backup | One core of the PC. The NAS waits |
| Return: reading back what was written | The internal memory, busy 97 %, at 173 MB/s |
| OpenMediaVault | One core of the NAS: the installation of packages does one thing at a time |

The processor of the NAS stayed at 48 °C or less.

**The slow copy of beta 6.** The copy fell to 3 MB/s several times and lost about 8 minutes. The program for the connection on the NAS (`sshd`) keeps up to 16 MB waiting when the PC is late. When that was full, it used a whole core to move it again and again. Newer versions let the NAS send 4 MB in advance, not 64 MB. The same data was then read from the NAS with a pause of the PC: 2 to 3 MB/s before the correction, 12 to 22 MB/s after it.

A power cut while packages are installed was tried in the container: programs were stopped and one file emptied. The next run repaired it, with no damaged file left.

<details>
<summary><b>Details: the command-line version that came before</b></summary>

Unit 2, 2026-12-22, commit `5a0839d`, from Ubuntu in WSL 2 on an x86-64 Windows PC. The assistant uses the same on-device program and image format. All restarts worked without a power cycle.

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

</details>

<details>
<summary><b>Details: LincOS without the full backup (not offered yet)</b></summary>

Tried once on unit 2, on 2026-12-22, with a development version.

| | |
| --- | --- |
| **Method** | Stock boot B image written back; `metadata` and `userdata` filled with zeros |
| **Why it works** | LincOS itself is in the `super` partition, which this project never writes |
| **Result** | Started as a new device on v2.00.10-1.20261211. Creating an account, logging in and switching on the Console worked |
| **Lost** | Settings, apps and files from before |
| **Still needed** | The stock boot B image |

</details>

---

## Hardware check

Unit 2, 2026-12-23, OpenMediaVault 8.9.4-1:

| | Part | Result |
| :-: | --- | --- |
| ✅ | Processor | Four cores at full load for 25 seconds: 50 °C, full speed, no calculation error |
| ✅ | Memory | 1.5 GB written and read back without error. This is not a full memory test |
| ✅ | Internal memory (eMMC) | 185 MB/s reading, 149 MB/s writing |
| ✅ | Disk bays | Two disks, with links of 6 and 3 Gbit/s. The slower disk is limited to 3 Gbit/s by design |
| ✅ | Network cable | 92 MB/s when writing to a shared folder, at 1 Gbit/s |
| ✅ | Fan | 879, 1,759 and 2,961 RPM for three requested speeds |

## USB ports

Unit 2, 2026-12-23, OpenMediaVault 8.9.4-1, one SanDisk Extreme 64 GB stick moved from port to port while the NAS was running:

| | Port | Link | Read, whole device | Write, file | Read, file |
| :-: | --- | --- | ---: | ---: | ---: |
| ✅ | **Front**, blue (USB 3) | 5 Gbit/s | 241 MB/s | 57 MB/s | 201 MB/s |
| ✅ | **Rear, top** (USB 2.0) | 480 Mbit/s | 37.8 MB/s | 26 MB/s | 34 MB/s |
| ✅ | **Rear, bottom** (USB 2.0) | 480 Mbit/s | 37.7 MB/s | 28 MB/s | 34 MB/s |

No error was seen, and every file had the same SHA-256 when read back.

| | Other device | Port | Result |
| :-: | --- | --- | --- |
| ✅ | Logitech K400 Plus wireless keyboard, with its USB receiver | Front | Keys, touchpad, two clicks and scrolling were received. The letters appeared on the TV |

<details>
<summary><b>Details: method</b></summary>

- **Device reads:** 1 GiB on the front and top rear ports, 256 MiB on the bottom rear port.
- **Files:** on the NTFS partition of the stick, 512 MiB on the front port and 256 MiB on the rear ports. The write time includes the final flush. The partition was unmounted and mounted again before the file was read back.
- **One failed detection:** on the first try, the stick was not detected in the bottom rear port. It was detected after it was taken out and pushed in again.

</details>

---

## Wi-Fi

| | Test | Unit | Result |
| :-: | --- | :-: | --- |
| ✅ | Start-up | 1 | `wlan0` came up by itself at three restarts out of three |
| ✅ | Networks | 1, 2 | Found on 2.4 and 5 GHz |
| ✅ | Joining a WPA2 network from the OpenMediaVault page | 2 | Worked with a fixed address, and came back after a restart |
| ✅ | Speed | 2 | Slow with v1.0.1, fixed in v1.0.2: see [Slow Wi-Fi](WIFI.md) |
| ✅ | Cable unplugged for 31 seconds, with Wi-Fi on | 2 | The NAS used the cable again, with the [fix of v1.0.4](WIFI.md#cable-and-wi-fi-together) |

After an installation with the images of v1.1.0-beta.6, on 2026-12-23, the Wi-Fi card was in the fast mode and the cable was used first, without any change by hand.

<details>
<summary><b>Details: measurements</b></summary>

**Unit 1**

- Wi-Fi firmware 9.9.15 loaded. A scan found 29 networks, with signals up to −21 dBm.
- Re-probing the SDIO controller succeeded 6 times out of 6. Each time the link settled at 50 MHz high speed; SDR104 was not reached. This is [fixed since](WIFI.md).
- Each boot took about 55 to 60 seconds, with no failed systemd units.

**Unit 2** (2026-12-23, OMV 8.9.4, 5 GHz network at about −57 dBm, Ethernet switched off)

- Speed over SSH with v1.0.1: about 3 MB/s from the NAS and 6.5 MB/s to the NAS.
- The kernel logged one `rtw88` warning, "firmware failed to ack driver for entering Deep Power mode". No loss of connection was seen.

</details>

<details>
<summary><b>Details: why Wi-Fi was missing at first, and the changes</b></summary>

The E1 uses a Realtek **RTL8822CS** module (`rtl8822cs` in the stock Android device tree):

| Part | Connection |
| --- | --- |
| Wi-Fi | SDIO (`mmc1`, ID `024c:c822`) |
| Bluetooth | `uart1`, H5 protocol |

| Problem | Change |
| --- | --- |
| The upstream E1 device tree used the GPIO regulators `vcc_wl` and `vccio_wl` as switchable `vmmc`/`vqmmc` SDIO supplies. The card timed out (`error -110`, then `Unexpected CMD11 timeout`). The stock firmware keeps both always on, and does not attach them to the SDIO controller | Both are marked `regulator-always-on`/`regulator-boot-on`, and `vmmc-supply`/`vqmmc-supply` are dropped from `sdmmc1` |
| The drivers load in the early boot environment, which only carried Ethernet firmware | It now includes `rtw88/rtw8822c_fw.bin`, `rtw88/rtw8822c_wow_fw.bin`, `rtl_bt/rtl8822cs_fw.bin` and `rtl_bt/rtl8822cs_config.bin` |
| SDIO start-up occasionally failed at boot | If no SDIO card has appeared by the end of early boot, the init script re-probes the controller up to three times |

- `iw`, `bluez` and `wireless-regdb` are now in the base system.
- A structural comparison of the device tree binaries shows exactly these six property changes from the previous tested DTB. Stock DTBO overlays still apply, and the PMIC `system-power-controller` removal is intact.
- SHA-256 of that DTB: `1fce124bfe67804135ad04f40756754aa7b149fab9794a9dfc3f2716848da933`

</details>

## Bluetooth

| | Test | Unit | Result |
| :-: | --- | :-: | --- |
| ✅ | Start-up | 1 | `hci0` came up by itself at three restarts out of three |
| ✅ | Finding devices | 1, 2 | 15 devices in 12 seconds on unit 1, four on unit 2 |
| ✅ | Pairing with an iPhone | 2 | Passed, with a code to confirm |
| 🟡 | Music from the iPhone, played on a TV by the NAS | 2 | Sound, volume and pause worked, with extra software |
| 🟡 | Sound from the NAS to headphones | 2 | 23 min 30 s without interruption, with extra software |

<details>
<summary><b>Details</b></summary>

- **Firmware:** `0xb5d66dcb` and its config loaded on unit 1.
- **Pairing** (2026-12-23): done through `bluetoothctl`. Without sound software, the iPhone disconnected just after, because the NAS offered no service that it could use.
- **Music** (2026-12-23): the packages `bluez-alsa-utils` and `alsa-utils` were added, then removed. The iPhone used the NAS as a speaker (SBC, 44.1 kHz, 328 kbit/s), and the NAS sent the sound to the TV over HDMI. The user checked it by ear, and the logs showed no error. The recorded playback was short, about 35 seconds.
- **Headphones** (2026-12-23): SteelSeries Arctis Nova Pro Wireless, with the same packages (SBC, 44.1 kHz, 328 kbit/s). The NAS played a loop of soft notes. The link was up in all 94 checks, one every 15 seconds, and no underrun was logged. During this time, a 5.92 GB copy to the NAS used the cable and Wi-Fi, and the user heard no interruption. These headphones have no volume control for Bluetooth.

</details>

---

## HDMI picture and sound

Unit 2, 2026-12-23, OpenMediaVault 8.9.4-1, Hisense 4K TV plugged in while the NAS was running:

| | Mode | Picture, by eye | Sound, by ear |
| :-: | --- | --- | --- |
| ✅ | 1920x1080 at 60 Hz | Sharp colour bars | Left and right voices on the correct side |
| ✅ | 3840x2160 at 30 Hz | Sharp pattern | Left and right voices on the correct side |

With this TV, Linux offers 4K at 24, 25 and 30 Hz, but not at 60 Hz. The pictures came from `modetest` (package `libdrm-tests`) and the voices from `speaker-test` (package `alsa-utils`), both added for this test.

## Hardware video decoding

| | Format | Largest size | Result |
| :-: | --- | --- | --- |
| ✅ | **H.264** at 30 fps | 1920×1088 | Same images as the software decoder, on both units |
| ❌ | **H.264** at 60 fps | 1920×1088 | Too slow: 35 to 38 fps |
| ❔ | **MPEG-2** | 1920×1088 | Listed by the decoder, not tested |
| ❔ | **VP8** | 3840×2160 | Listed by the decoder, not tested |
| ❌ | **H.265, VP9, 4K H.264** | | [Not supported by Linux yet](#why-h265-is-missing) |

**Speed**, with 20-second H.264 High clips in 1080p. The percentages are shares of the whole processor:

| Test | Unit | Hardware (`v4l2slh264dec`) | Software (`avdec_h264`) |
| --- | :-: | --- | --- |
| 30 fps clip, as fast as possible | 1 | 38 fps, 21% | 79 fps, 80% |
| 30 fps clip, as fast as possible | 2 | 35 fps, 21% | 48 fps, 88% |
| 60 fps clip, as fast as possible | 2 | 35 fps, 20% | Not measured |
| 30 fps clip, normal playback, no display | 1 | 17% | 33% |
| 30 fps clip, normal playback on a TV | 2 | 18%, no dropped frame reported | Not measured |

On the TV, the movement was smooth and the picture was clean, by eye.

> [!NOTE]
> VLC and mpv cannot use this decoder: Debian's FFmpeg supports only stateful V4L2 decoders. GStreamer can.

<details>
<summary><b>Details: drivers and method</b></summary>

| Device | Role |
| --- | --- |
| `/dev/video0` | Decoder (`hantro_vpu`), NV12 output |
| `/dev/video1` | Encoder (`hantro_vpu`) |
| `/dev/video2` | RGA 2D block |

- **Unit 1:** Debian kernel 6.12.113, GStreamer 1.26, with `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-good`, `gstreamer1.0-libav`, `gstreamer1.0-tools` and `v4l-utils`. The APT dry run removed nothing.
- **Unit 2:** 2026-12-23, OpenMediaVault 8.9.4-1, kernel 6.12.113, GStreamer 1.26.2, `performance` governor, synthetic clips at about 10 Mbit/s.
- **Speed as fast as possible:** decoded to `fakesink`.
- **Same images:** on both units, all 600 frames of the 30 fps clip had the same SHA-1 with both decoders, after conversion to I420.
- **Automatic choice:** GStreamer ranks `v4l2slh264dec` (primary + 1) above `avdec_h264` (primary), and `playbin` chose the hardware decoder. Parole was installed (4 packages, nothing removed), but it was not launched against a display.

</details>

<details>
<summary><b>Details: playback on a TV without a desktop</b></summary>

This GStreamer pipeline converts the picture with the RGA block and sets the TV to 1080p:

```
v4l2slh264dec ! v4l2convert ! video/x-raw,format=BGRx,width=1920,height=1080 ! queue ! kmssink driver-name=rockchip connector-id=70 force-modesetting=true
```

Sending the decoded picture directly to `kmssink`, with the TV in 4K, failed with "drmModeSetPlane failed: No space left on device". The cause was not investigated.

</details>

### Why H.265 is missing

H.265, VP9 and 4K H.264 need the other decoder of the RK3568, called VDPU346. Sources read on 2026-12-23, nothing tried on an E1:

| Question | Answer |
| --- | --- |
| Is it in Linux? | No, up to version 7.4: no support in the `rkvdec` driver, and no node in the device tree |
| Would a newer Debian kernel help? | Not alone |
| Do patches exist? | Yes, [posted in January 2026](https://lkml.org/lkml/2026/1/10/140) for H.264 and HEVC. They are not in those sources |
| What would it take? | Building and maintaining a modified kernel |

---

## Fan

| Profile | Steps | |
| --- | --- | --- |
| `quiet` | 25 / 50 / 60 °C | Disks at 38 °C after about two hours idle |
| `balanced` | 25 / 45 / 55 °C | Default |
| `performance` | 25 / 35 / 45 °C | The original curve, with a faster fan |

These temperatures are those of the processor. All measurements were made idle.

**Hard disks**, since v1.1.0: the fan also runs at the medium step from 45 °C, and at the full step from 50 °C, for the hottest disk. A step ends 3 °C lower than it starts. Sleeping disks are not woken up. Checked on unit 2 with lower limits, disks at 35 and 39 °C:

| Limits (medium / full) | Step | Fan |
| --- | --- | ---: |
| 45 / 50 °C, the default | Normal | 850 RPM |
| 38 / 60 °C | Medium | 2,228 RPM |
| 38 / 39 °C | Full | 2,756 RPM |
| 41 / 50 °C, just after full | Medium, as expected | 2,197 RPM |

<details>
<summary><b>Details: measurements and checks on unit 1</b></summary>

Drives: WD Red Plus 4 TB (WD40EFPX, 5,400 RPM). With the original curve, the processor idled at 36 to 37 °C and the fan ran at about 2,230 RPM (pwm 170/255). After the change to 25/50/60 °C at runtime:

| Time | CPU | Fan | Drives (sda/sdb) |
| --- | --- | --- | --- |
| Before | 37 °C | pwm 170, 2,226 RPM | 33/33 °C |
| +1 min | 34 °C | pwm 50, 1,259 RPM | 33/33 °C |
| +2 min | 34 °C | pwm 90, 1,348 RPM | 33/34 °C |
| +3 min | 35 °C | pwm 90, 1,378 RPM | 34/34 °C |
| About 2 hours | 38–41 °C | 1,000–1,300 RPM | 38 °C |

| Check of the `lincstation-fan` service | Result |
| --- | --- |
| Original steps restored on purpose | Replaced with the configured ones |
| Switching between the three profiles | Expected steps applied, choice saved |
| Service restart | Saved profile applied again |
| Invalid config (medium at 80 °C) | Rejected, steps unchanged |
| Unknown profile name | Rejected |
| Older config file without `FAN_PROFILE` | Treated as `custom` |

</details>

## Front lights

Unit 2, 2026-12-23, with `lincstation-leds.service` (v1.0.3 or newer):

| | Light | Behaviour |
| :-: | --- | --- |
| ✅ | **Network**, white | On when the cable has a link |
| ✅ | **S1** | Blinks when the disk in bay 1 works, off when it is idle |
| ✅ | **S2** | Blinks when the disk in bay 2 works, off when it is idle |

In v1.0.2 and older, the network light stayed off, and both disk lights blinked together for any disk.

<details>
<summary><b>Details</b></summary>

- Reading one disk made only its own light blink. These are the states reported by Linux; the network light and S1 were also seen working. The serial numbers confirmed the order of the bays.
- The service uses less than 1% of one processor core and about 10 MB of memory. It started by itself after two restarts.

</details>

---

## Power

Unit 2, 2026-12-23, OpenMediaVault with a Btrfs mirror:

| | Test | Result |
| :-: | --- | --- |
| ✅ | One short press on the button | Clean shutdown: the shared volume was unmounted before the power-off, about 4 seconds after the press |
| ✅ | Power supply plugged in again | The NAS started by itself |
| ✅ | Disks taken out and put back in the same bays | The mirror came back complete, and a check of its data found no error |
| 🟡 | Clock after a power cut | `rtc0` lost the time. The network time service corrected it about 5 seconds after it started. Without internet, the time would stay wrong |

<details>
<summary><b>Details: <code>systemctl poweroff</code></b></summary>

- The NAS left the network about 8 seconds after the command, and stayed off. The journal of that boot ends with filesystem sync and "System Power Off".
- With the PMIC's `system-power-controller` property removed, Linux powers off through PSCI.
- The front button started it again into installed slot A in about 30 to 40 seconds. Wi-Fi, Bluetooth and the `balanced` fan profile were active, with no failed units.
- A second power-off was checked by eye: no lights, fan stopped, hard drives spun down.

</details>

## Wake-up and standby

Unit 2, 2026-12-23:

| | Test | Result |
| :-: | --- | --- |
| ✅ | Start with the clock | `rtcwake -d rtc0 -m no -s 330`, then `systemctl poweroff`: the NAS started again |
| ❌ | Wake-on-LAN after a real power-off, Ethernet and Wi-Fi | Magic packets did not start the NAS |
| ❌ | Standby | A simulated suspend froze the NAS, and the watchdog restarted it |

> [!WARNING]
> Up to v1.0.3, do not use the standby modes of OpenMediaVault or the sleep key of a keyboard connected to the NAS. Newer versions block them.

<details>
<summary><b>Details</b></summary>

- **Network standby, new in v1.1.0:** in place of a power-off, `system/wake/standby.c` stays alone in memory and waits for the magic packet. Its detection was tested on a PC: a broadcast packet, a raw packet (type 0x0842) and a packet with other data before it were recognised; another address and an incomplete packet were not. On the second unit, switched on in the page of OpenMediaVault, the standby started after a normal power-off. A magic packet started the NAS again, twice. The clock alarm did it once, after about three minutes of standby. The disks and the mirror had no error afterwards. With the images of v1.1.0-beta.6, the owner checked that the fan and the disks were stopped, and one short press on the front button started the NAS again. The power use is not measured.
- **Why Wake-on-LAN fails when the NAS is off:** the device tree shows that a pin of the processor switches the supply of the network card (`vcc3v3_lan`). It falls when the processor is off. In LincOS v2.00.10-1.20261211, no program or page mentions Wake-on-LAN, and the power-off is an ordinary one. Seen from outside, the network card has no link while the NAS is off, so it cannot receive a magic packet. With wake-up on, the port of the router went down at power-off and stayed down until the clock started the NAS again, about 220 seconds later.
- **Checks:** wake-up was switched on for both cards, and packets sent before the power-off had reached the NAS.
- **Standby test:** `pm_test` set to `devices`, s2idle.
- **Standby blocked since v1.0.4:** Linux was set to go to standby with the sleep key of a keyboard (`HandleSuspendKey=suspend`). The new images have a file, `/etc/systemd/sleep.conf.d/50-lincstation.conf`, with `AllowSuspend=no`, `AllowHibernation=no`, `AllowHybridSleep=no` and `AllowSuspendThenHibernate=no` under `[Sleep]`. With this file on the running NAS, `CanSuspend` and `CanHibernate` answered `no`, while power-off and restart stayed possible. The answers were the same after a restart. They were also the same after an installation with the images of v1.1.0-beta.6. The sleep key itself was not pressed.
- **Setting hidden in v1.0.0:** a file of this project hid the Wake-on-LAN setting of OpenMediaVault for Ethernet. This is fixed in v1.0.1. The new file is in place after an installation with the images of v1.1.0-beta.6, and the Wake-on-LAN setting works.

</details>

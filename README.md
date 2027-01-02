<div align="center">

<img src="app/ui/icon.png" width="96" alt="">

# LincStation E1 Assistant

**Replace LincOS with OpenMediaVault 8 on your LincStation E1, and go back when you want.**<br>Everything happens in a window: no commands to type.

<a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest"><img src="https://img.shields.io/github/v/release/molotovah/lincstation-e1-debian?label=version&color=0b7a66" alt="Latest version"></a> <a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest"><img src="https://img.shields.io/github/release-date/molotovah/lincstation-e1-debian?label=released&color=0b7a66" alt="Date of the latest version"></a> <a href="https://github.com/molotovah/lincstation-e1-debian/actions/workflows/build.yml"><img src="https://img.shields.io/github/actions/workflow/status/molotovah/lincstation-e1-debian/build.yml?branch=main&label=build%20and%20tests" alt="Build and tests"></a> <a href="https://github.com/molotovah/lincstation-e1-debian/commits/main"><img src="https://img.shields.io/github/last-commit/molotovah/lincstation-e1-debian/main?label=updated&color=0b7a66" alt="Last change"></a> <a href="https://github.com/molotovah/lincstation-e1-debian/issues"><img src="https://img.shields.io/github/issues/molotovah/lincstation-e1-debian?label=open%20issues&color=0b7a66" alt="Open issues"></a> <a href="LICENSE"><img src="https://img.shields.io/github/license/molotovah/lincstation-e1-debian?color=0b7a66" alt="Licence"></a><br><a href="https://www.openmediavault.org"><img src="https://img.shields.io/badge/OpenMediaVault-8-0b7a66?logo=openmediavault&logoColor=white" alt="OpenMediaVault 8"></a> <a href="https://www.debian.org"><img src="https://img.shields.io/badge/Debian-13-0b7a66?logo=debian&logoColor=white" alt="Debian 13"></a>

<a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest/download/LincStation-E1-Assistant.exe"><img src="https://img.shields.io/github/v/release/molotovah/lincstation-e1-debian?style=for-the-badge&label=Download%20for%20Windows&labelColor=0b7a66&color=07584a" alt="Download for Windows"></a> <a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest/download/LincStation-E1-Assistant-Linux.tar.gz"><img src="https://img.shields.io/github/v/release/molotovah/lincstation-e1-debian?style=for-the-badge&label=Download%20for%20Linux&logo=linux&logoColor=white&labelColor=0b7a66&color=07584a" alt="Download for Linux"></a>

**[What works](#what-works)** · **[Download](#download)** · **[Guide](#guide)** · **[Problems](#problems)** · **[Questions](#questions)** · **[Documents](#documents)**

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-1-home.png"><img src="docs/pictures/app-1-home.png" width="720" alt="The assistant: Back up LincOS, Install OpenMediaVault, Go back to LincOS"></picture>

</div>

> [!WARNING]
> This is an experimental project made by volunteers, not by LincStation. It was tested on very few devices, and a mistake can make the NAS unusable. Continue only if you accept that risk.

## What works

Checked on real LincStation E1 units, with OpenMediaVault installed.

✅ works · 🟡 works with limits · ❌ does not work · ❔ not tested

| | Feature | Result |
| :-: | --- | --- |
| ✅ | **Both disk bays** | Two disks in a mirror, checked without error |
| ✅ | **Network cable** | 92 MB/s to a shared folder on a 1 Gbit/s network. The first unit also ran at 2.5 Gbit/s |
| ✅ | **USB ports** | All three read a USB stick: 241 MB/s on the blue front port (USB 3), and 38 MB/s on the two rear ports (USB 2.0). Writing was checked on all three. A wireless keyboard with a touchpad also works |
| ✅ | **Wi-Fi**, 2.4 and 5 GHz | 13 MB/s to the NAS and 7 MB/s from the NAS, with a Windows copy on 5 GHz and the [best settings](#questions) |
| ✅ | **Fan control** | Follows the temperature of the processor and of the hard disks, with three profiles: quiet, balanced and performance |
| ✅ | **Front lights** | One light for each disk, and one for the network cable |
| ✅ | **Power button** | One short press shuts the NAS down cleanly |
| ✅ | **Power cut** | The NAS starts again by itself when the power comes back |
| ✅ | **Start at a set time** | The internal clock can start the NAS when it is off |
| ✅ | **Return to LincOS** | LincOS came back from its backup, on the same NAS |

### With extra software or limits

| | Feature | Limit |
| :-: | --- | --- |
| 🟡 | **HDMI picture and sound** | Clean picture on a 4K TV, in 1080p at 60 Hz and in 4K at 30 Hz, with stereo sound. The assistant installs no desktop and no video player |
| 🟡 | **Hardware video decoding** | H.264 in 1080p at 30 images per second, checked on both units, in programs that support it. It is too slow for 60 images per second. The decoder also lists MPEG-2 and VP8 |
| 🟡 | **Bluetooth** | Paired with an iPhone, and played its music on a TV through the NAS. This needs extra software that the assistant does not install. It also played 23 minutes of sound to Bluetooth headphones, without interruption |
| 🟡 | **Start from the network** (Wake-on-LAN) | New in v1.1.0, with the network cable only. The network card has no power when the NAS is really off, so a [network standby](#questions) takes the place of the power-off. Started with a magic packet and with the front button |

### Not working, or not tested

| | Feature | Why |
| :-: | --- | --- |
| ❌ | **Standby** | The NAS froze in our test. Up to v1.0.3, do not use the standby modes of OpenMediaVault or the sleep key of a keyboard. Newer versions block them |
| ❌ | **Hardware decoding of H.265, VP9 and 4K H.264** | The E1 has a second decoder for them, but Linux does not support it yet, even in version 7.4 |
| ❔ | **NVMe disks** | Not tested yet |

All results, with their conditions: [What was tested](docs/VALIDATION.md). The Wi-Fi speed needs v1.0.2 or newer, and the lights need v1.0.3 or newer. Wake-on-LAN and the fan that follows the hard disks need v1.1.0.

## Download

| Your PC | Download |
| --- | --- |
| **Windows** 10 or 11 | <a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest/download/LincStation-E1-Assistant.exe"><img src="https://img.shields.io/github/v/release/molotovah/lincstation-e1-debian?style=for-the-badge&label=Download%20for%20Windows&labelColor=0b7a66&color=07584a" alt="Download for Windows"></a> |
| **Linux** (64-bit Intel or AMD) | <a href="https://github.com/molotovah/lincstation-e1-debian/releases/latest/download/LincStation-E1-Assistant-Linux.tar.gz"><img src="https://img.shields.io/github/v/release/molotovah/lincstation-e1-debian?style=for-the-badge&label=Download%20for%20Linux&logo=linux&logoColor=white&labelColor=0b7a66&color=07584a" alt="Download for Linux"></a> |

You need only this one file. The assistant downloads the rest by itself.

## Guide

| | I want to… | Time | What is erased |
| :-: | --- | --- | --- |
| **1** | [Get ready](#1-get-ready) (always first) | 10 min | Nothing |
| **2** | [Back up LincOS](#2-back-up-lincos) | about 25 min | Nothing |
| **3** | [Install OpenMediaVault](#3-install-openmediavault) | about 40 min, with its backup | LincOS |
| **4** | [Go back to LincOS](#4-go-back-to-lincos) | about 15 min | OpenMediaVault |
| **?** | [Solve a problem](#problems) | | |

The assistant never writes to your hard disks. It keeps the PC awake while it works, but keep a laptop open. The times were [measured on a real NAS](docs/VALIDATION.md#how-long-it-takes).

---

## 1. Get ready

### 1.1 Check what you need

- [ ] A **LincStation E1**, connected to your internet box with a **network cable**. Wi-Fi is not enough for the installation.
- [ ] A **PC** connected to the same internet box, with **30 GB** of free space.
- [ ] A **copy of your important files** somewhere other than the NAS.
- [ ] If possible, a **USB disk**, a **network folder** or a **cloud folder**, for a second copy of the backup.

### 1.2 Check the LincOS version

Open the NAS web page as usual, then look in **System Upgrade**.

<img src="docs/pictures/ssh-0-version.png" width="480" alt="LincOS version page">

The version must be **v2.00.10-1.20261211**. The assistant refuses other versions and changes nothing. Do not update LincOS until you have finished.

### 1.3 Get the Console password

The assistant needs this password to talk to the NAS.

| | Do this | Picture |
| :-: | --- | --- |
| **1** | Open the LincOS menu | <img src="docs/pictures/ssh-1-app-menu.png" width="360" alt="Opening the LincOS menu"> |
| **2** | Click **Console** | <img src="docs/pictures/ssh-2-console-icon.png" width="360" alt="The Console icon in the menu"> |
| **3** | Switch on **Service Status** | <img src="docs/pictures/ssh-3-console-page.png" width="220" alt="The Service Status switch"> |
| **4** | **Write the password down now** | LincOS shows it only once. If you missed it, click **Reset** |

This password gives full control of the NAS. Do not share it.

### 1.4 Open the assistant

**On Windows**

1. Double-click `LincStation-E1-Assistant.exe`.
2. If a blue window says "Windows protected your PC", click **More info**, then **Run anyway**. It appears because the program has no paid signature.

**On Linux** (Ubuntu 22.04, Debian 12, or a system of the same age or newer)

1. Right-click `LincStation-E1-Assistant-Linux.tar.gz`, then choose **Extract here**.
2. Right-click `LincStation-E1-Assistant`, then choose **Run as a program**. On some systems, double-click it instead.

---

## 2. Back up LincOS

> [!TIP]
> Going straight to OpenMediaVault? Skip to [part 3](#3-install-openmediavault): it makes the backup too.

1. Click **Back up LincOS**.
2. Check the list, then click **Everything is ready**.
3. Wait until your NAS is found. If it is not, type the address you use in your browser, for example `192.168.1.50`.
4. Type the Console password, then click **Start**.

   <picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-3-connect.png"><img src="docs/pictures/app-3-connect.png" width="560" alt="Page with the NAS address and the Console password"></picture>

5. Wait. The NAS restarts twice by itself. The window shows the steps, the speed and the time left.

   <picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-4-working.png"><img src="docs/pictures/app-4-working.png" width="560" alt="List of steps, progress, speed graph and times"></picture>

6. Click **Copy the backup** and choose a USB disk, a network folder or a cloud folder. You can also do this later, from the first page.

**Result:** LincOS works as before, and your PC has a checked backup.

> [!IMPORTANT]
> If you lose every copy of the backup, the assistant cannot put your LincOS back. Keep two copies in two different places. The backup contains your passwords: do not share it.

---

## 3. Install OpenMediaVault

> [!CAUTION]
> This erases LincOS, its settings, its apps, and files kept in the internal memory of the NAS. Your hard disks are not erased, but OpenMediaVault may not be able to read them. Copy your important files elsewhere first.

### 3.1 Install

1. Click **Install OpenMediaVault**.
2. Check the list, then click **Everything is ready**.
3. Check the address, type the Console password, then click **Start**.
4. Read the warning, type `ERASE`, then click **Erase and continue**.

   <picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-5-erase.png"><img src="docs/pictures/app-5-erase.png" width="420" alt="Warning with the box to type ERASE"></picture>

5. If your backup folder has OpenMediaVault settings from before, choose if you want them back.
6. Wait. If there is no backup yet, the assistant makes it first. Leave the PC and the NAS on.

### 3.2 Log in

1. The last page shows your **user name** and **password**. They are also in `LOGIN.txt`, in the backup folder.

   <picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-6-finished.png"><img src="docs/pictures/app-6-finished.png" width="560" alt="Last page with the user name and password"></picture>

2. Click **Open OpenMediaVault** and log in. On most networks, `http://lincstation.local` also works.

   <img src="docs/pictures/omv-login.png" width="480" alt="OpenMediaVault login page">

3. Click **Copy the backup** if you do not have a second copy yet.

### 3.3 After the installation

| Already done for you | Left for you to do |
| --- | --- |
| Security updates install by themselves | Create your shared folders and users, with the [official guide](https://docs.openmediavault.org/en/stable/) |
| The health of the disks present is watched, with a short test every Sunday | If a disk shows **WARNING** on the last page, replace it |
| The front lights work, and the fan follows the processor and the hard disks | Set your internet box to always give the NAS the same address ("DHCP reservation" or "static lease") |

> [!WARNING]
> Do not open the NAS to the internet. Its Linux kernel, the heart of the system, stays at the version tested on the E1 and gets no security fixes.

---

## 4. Go back to LincOS

> [!CAUTION]
> This erases OpenMediaVault and files kept in the internal memory of the NAS. LincOS comes back as it was on the day of the backup.

The assistant first saves the OpenMediaVault settings in your backup folder. If you install OpenMediaVault again later, it offers to put them back.

| Comes back | Does not come back |
| --- | --- |
| Shared folders, users and their passwords, network and Wi-Fi, disk checks, scheduled tasks. Wake-on-LAN too, when v1.1.0 or newer saved and restored them | Plugins, apps, and files that you changed by hand |

The `admin` password is always the one in `LOGIN.txt`. The disks must be connected when the settings come back.

1. Open the assistant on a PC that has your backup folder. If the folder is not in its usual place, click **Change folder**.
2. Click **Go back to LincOS**.
3. Check the list, then click **Everything is ready**.
4. Leave the password empty, then click **Start**.
5. Type `ERASE`, then click **Erase and continue**.
6. Wait until the last page, then click **Open LincOS**.

---

## Problems

In most cases: open the assistant and choose **the same task** again. It continues where it stopped.

### The NAS

| What you see | What to do |
| --- | --- |
| It does not come back after 5 minutes | Unplug its **power cable**, wait 10 seconds, and plug it in again. If it does not start by itself, press the front button. Then click **Retry** |
| The assistant cannot find it | Check the network cable. Type the address you use in your browser, without `http://` and without `:50080` |
| LincOS refuses the password | On the Console page, click **Reset** and use the new password |

### The assistant

| What you see | What to do |
| --- | --- |
| It stopped, you closed it, or the power went out | Switch everything on, open it and choose **the same task** again. The NAS may not start until the task is finished |
| "Unsupported stock firmware" | Your LincOS version is not known yet, and nothing was changed. [Tell us your version](https://github.com/molotovah/lincstation-e1-debian/issues) |
| "The NAS has no internet access" | Your network blocks the NAS, or no DNS server answers it. Look in your internet box, ad blocker (Pi-hole, AdGuard Home) or firewall, then choose the same task again |
| "This PC has no space left" | Delete some files on the PC, then choose the same task again |
| It stops again at the same place | Click **Report a problem**: it prepares a report without private values, and you send it yourself. Or [open an issue](https://github.com/molotovah/lincstation-e1-debian/issues) and copy the message. **Never send your backup folder** |

## Questions

<details>
<summary><b>How does it protect my NAS?</b></summary>

```mermaid
flowchart LR
    A[LincOS] --> B[Recovery system<br>in the memory of the NAS]
    B --> C[Copy of LincOS<br>on your PC, checked]
    C --> D[OpenMediaVault]
    D -. Go back to LincOS .-> A
```

The assistant starts a small recovery system in the memory of the NAS, copies the whole internal memory to your PC, and checks the copy. It recognises your NAS and your LincOS version before each change. It never writes to the bootloader, the partition table or your hard disks. It does not rehearse the restore on your NAS before installing.

The NAS has two start-up slots. While one is written, the other one can still start. The window shows both:

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark/app-4-restart.png"><img src="docs/pictures/app-4-restart.png" width="560" alt="The two start-up slots during a restart"></picture>

</details>

<details>
<summary><b>How do I use Wi-Fi?</b></summary>

Set it up in OpenMediaVault, in **Network**, then **Interfaces**. For the best speed, also choose the `performance` governor in **System**, then **Power Management**. Use a network cable for large copies and 4K films: it is much faster.

With v1.0.1 or older, Wi-Fi is about two to three times slower. Up to v1.0.3, the NAS can also stay on Wi-Fi after the cable was unplugged and plugged in again: restart it, or use only one of the two. You can [add the fixes](docs/WIFI.md#add-the-fix-to-a-nas-that-is-already-installed) without installing again.

</details>

<details>
<summary><b>How do I start the NAS from the network (Wake-on-LAN)?</b></summary>

In OpenMediaVault, open **Network**, then **Interfaces**, choose `eth0`, switch on **Wake-on-LAN**, and apply. This works with the network cable only.

A power-off then becomes a *network standby*: all services stop, the hard disks and the fan stop, and an orange light stays on. The NAS starts again with a magic packet, or with its front button. It uses more power than when it is off.

For a complete power-off, once: `sudo lincstation-wake poweroff`.

</details>

<details>
<summary><b>Can I look at the assistant without a NAS?</b></summary>

Yes. Start it from a terminal with `--demo`: `LincStation-E1-Assistant.exe --demo`. It shows a simulation of the three tasks, 30 times faster, and connects to nothing.

</details>

<details>
<summary><b>Can I use a Mac?</b></summary>

There is no ready-made program. With Python 3.13, run `pip install -r app/requirements.txt`, then `python app/main.py --cli backup`, `install` or `restore`.

</details>

<details>
<summary><b>Where does the program come from?</b></summary>

GitHub builds it from the source code on this page. `SHA256SUMS.txt`, on the [release page](https://github.com/molotovah/lincstation-e1-debian/releases/latest), lets you check the files.

</details>

## Documents

| Document | Content |
| --- | --- |
| [What was tested](docs/VALIDATION.md) | Results on real devices, and what is not tested |
| [Slow Wi-Fi](docs/WIFI.md) | The causes, the fixes and the results, also with cable and Wi-Fi together |
| [CONTRIBUTING.md](CONTRIBUTING.md) | For developers: where everything is, rules, tests and releases |
| [THIRD-PARTY.md](THIRD-PARTY.md) | Parts made by others, and their licences |

## Credits

This project continues [bourbonicfisky/lincstation-e1-debian](https://github.com/bourbonicfisky/lincstation-e1-debian), which made Debian run on the E1. Licence: [MIT](LICENSE), except the parts listed in [THIRD-PARTY.md](THIRD-PARTY.md). LincStation and OpenMediaVault belong to their owners, who do not take part in this project.

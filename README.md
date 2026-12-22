# LincStation E1 → Debian 13 + OpenMediaVault

Replace the stock Android/LincOS firmware on a **LincStation E1** NAS (Rockchip RK3568, 4 GB RAM, 64 GB eMMC) with plain **Debian 13 ARM64** and **OpenMediaVault 8**. You can keep it headless or add a lightweight LXDE desktop, a choice of app groups, and VNC.

**[Beginner guide for Windows](docs/BEGINNERS.md)** · **[Full step-by-step installation guide](docs/INSTALL.md)** · [What you need](#what-you-need) · [Turning on SSH](#before-you-start-turn-on-ssh-on-the-nas) · [Going back to LincOS](docs/RESTORE.md) · [Quick start](#quick-start) · [What was tested](docs/VALIDATION.md)

> **Status: experimental.** The original process worked on one E1. This fork's installer, including the way back to LincOS, was then run end to end on a second E1 ([results](docs/VALIDATION.md#second-e1-install-and-return-to-lincos)). Read [docs/INSTALL.md](docs/INSTALL.md) completely before touching your NAS, and keep your backups.

This is a fork of [bourbonicfisky/lincstation-e1-debian](https://github.com/bourbonicfisky/lincstation-e1-debian), which did the original port. It adds a tested return to LincOS, access through the LincOS SSH service, building on Windows through WSL 2, support for LincOS v2.00.10, and progress display.

## How the original author did it

1. **Enabled developer mode and connected through ADB.**
   This gave me an Android shell with limited permissions.

2. **Used the bundled download service to gain root.**
   The ADB shell could read the authentication secret for aria2, a download service inside the NAS's Linux environment. I used its authenticated API to download a small scheduled-task file into a privileged directory. The scheduler then ran that task as root.

3. **Established root SSH access and backed up the device.**
   That task started a temporary, key-only SSH server. I could then inspect the hardware and make verified backups of the original firmware and eMMC.

4. **Built Linux images that the existing bootloader understood.**
   The bootloader was already unlocked, so I didn't need to defeat signature verification. I packaged Debian's ARM64 kernel and drivers into Android-style boot images, with a device tree describing the E1's hardware.

5. **Tested Linux in RAM before installing it.**
   I initially preserved Android in the other boot slot. The main obstacle was restarting reliably: a device-tree change made Linux use the firmware's restart mechanism instead of the problematic PMIC restart handler.

6. **Installed Debian and kept a recovery boot slot.**
   Once those tests passed, I replaced the eMMC userdata filesystem with Debian, configured the custom startup process, and added OMV, LXDE, apps and VNC.

The key ingredients were the aria2-to-root opening, an already-unlocked bootloader, and getting the board-specific Linux boot details right.

## What works

| Feature | Status |
| --- | --- |
| Debian 13, official `6.12` ARM64 kernel | Working; boots from eMMC |
| Normal reboot | Working after the device-tree restart fix |
| 2.5 GbE Ethernet (RTL8125B) | Working at 2.5 Gbps, factory MAC restored |
| Both SATA bays | Working with 6 Gbps links |
| Power-off and power-button start | Working; shuts down cleanly and starts again from the front button |
| Automatic desktop login | Optional, like a Raspberry Pi; `sudo lincstation-autologin on USER` |
| Power monitoring | Not available. The board has no power or current sensor, so measure total draw with a plug-in power meter |
| Fan control | Working, with `quiet`, `balanced` (default) and `performance` profiles plus a custom curve. Switch with `sudo lincstation-fan performance`; see [Fan curve](docs/INSTALL.md#fan-curve) |
| OpenMediaVault 8 web UI | Working |
| HDMI desktop (LXDE), Mali-G52 GPU rendering | Working at 1080p60 with Panfrost/Mesa |
| VNC (over an SSH tunnel) | Working |
| Kernel updates through `apt` | Working; a hook rebuilds the boot image |
| RAM recovery boot slot with SSH | Working |
| CPU performance | Geekbench 6: 230 single-core, 605 multi-core. Full result: [browser.geekbench.com/v6/cpu/19377989](https://browser.geekbench.com/v6/cpu/19377989) |
| Hardware video decoding | H.264 and MPEG-2 up to 1080p, VP8 up to 4K, through GStreamer players such as Parole, after a one-line install the installer shows you (see [VALIDATION](docs/VALIDATION.md#hardware-video-decoding)). VLC and mpv decode on the CPU. |
| HEVC/H.265, VP9, 4K H.264 | No hardware decoder with this kernel; CPU only |
| Wi-Fi (RTL8822CS, 2.4 and 5 GHz) | Working; scans both bands. Joining a network not yet tested. The SDIO link runs at 50 MHz high speed, not SDR104 |
| Bluetooth (RTL8822CS) | Working; controller up and scanning. Pairing not yet tested |
| NVMe slots | Not tested (empty on the test unit) |

## What you need

- A LincStation E1 running its stock firmware, with physical access to its power cable
- A wired LAN, and a static IP address reserved for the NAS in your router
- A **helper computer** on the same network, with about 80 GB free for the full eMMC backup

The helper does the backup, builds the Debian images and drives every step over the network. Any of these will work:

| Helper | How the build runs | Tested |
| --- | --- | --- |
| Debian 13 on ARM64 (e.g. Raspberry Pi) | Natively | Yes, the original migration used a Pi |
| Debian 13 on x86-64 | Through QEMU ARM64 emulation; slower | Not yet |
| Windows with WSL 2, or other Linux | In a temporary Debian container, through Docker and QEMU emulation | Yes, Ubuntu in WSL 2: build in about 10 minutes, then a full install |
| macOS on Apple Silicon | In a temporary Debian ARM64 container | Not yet |
| macOS on Intel | In a temporary Debian container under Docker's ARM64 emulation; slowest | Build tested (about 50 minutes); not yet used for a real install |

On Debian, install `openssh-client` and `python3`. On a Mac, install Docker Desktop, OrbStack or Colima. On Ubuntu, including Ubuntu in WSL, run `sudo apt install docker.io qemu-user-binfmt openssh-client python3 && sudo usermod -aG docker "$USER"`, then close the terminal and open a new one. `adb` is only needed for [older LincOS versions](docs/ADB.md). A Windows assistant that needs neither WSL nor Docker is planned but does not exist yet.

## Before you start: turn on SSH on the NAS

SSH lets the installer talk to the NAS. You only need a web browser: no monitor, no keyboard, no opening the case.

**1. Check your LincOS version.** Open `http://NAS_IP:50080` in a browser (replace `NAS_IP` with the address of your NAS, for example `192.168.1.50`) and log in with the main account. Open **System Upgrade**. This guide was written for **v2.00.10-1.20261211**.

<img src="docs/images/ssh-0-version.png" width="300" alt="System Upgrade page showing version LincStation-E1_OS_v2.00.10-1.20261211">

- Older version? SSH does not exist there. Update LincOS, or use [ADB](docs/ADB.md).
- Newer version? The installer stops before writing anything, because it does not know that firmware yet.
- Once you have started, **do not update LincOS** until you have finished.

**2. Open the app menu**, the grid icon at the top left.

<img src="docs/images/ssh-1-app-menu.png" width="480" alt="LincOS desktop with the grid icon at the top left highlighted">

**3. Open Console.** It is not called SSH.

<img src="docs/images/ssh-2-console-icon.png" width="640" alt="LincOS app menu with the Console icon highlighted">

**4. Turn on Service Status.**

<img src="docs/images/ssh-3-console-page.png" width="300" alt="Console page with the Service Status switch highlighted">

**5. Copy the password straight away and keep it safe.** LincOS shows it only once. If you lose it, **Reset** on the same page creates a new one, and the old one stops working.

The account is always `lincos`. This password gives full control of the NAS: never share it, and never open ports 29922 or 29923 on your internet router.

## Quick start

```sh
git clone https://github.com/molotovah/lincstation-e1-debian.git
cd lincstation-e1-debian/installer
WORK="$HOME/e1-private"          # private state; never commit or share this
python3 e1-migrate.py --work "$WORK" init \
  --nas 192.168.1.50/24 --gateway 192.168.1.1 \
  --timezone America/Los_Angeles --user nas --lincos-ssh
python3 e1-migrate.py --work "$WORK" root      # asks for the Console password
python3 e1-migrate.py --work "$WORK" backup
python3 e1-migrate.py --work "$WORK" build
```

`init` asks what to install on top of OpenMediaVault:

```
OpenMediaVault is always installed. Choose the extras:
  [x] 1  Desktop (LXDE on HDMI, started with startx)
  [x] 2    Web browser (Firefox ESR)
  [x] 3    Media players (VLC, mpv, FFmpeg, ALSA tools)
  [x] 4    Utilities (text editor, image viewer, archives, calculator, screenshots, htop)
  [x] 5    Remote desktop (VNC through an SSH tunnel)
  [ ] 6    Log in to the desktop automatically at boot, like a Raspberry Pi
Numbers to toggle (e.g. "3 5"), or Enter to accept:
```

Turn off item 1 for a headless NAS. Item 6 boots straight into the desktop on the HDMI screen, like Raspberry Pi OS. That's handy during setup, and it means VNC works without anyone logging in at the console. You can also skip the checklist with flags: `--no-desktop`, `--apps web,media` (or `all` / `none`), `--no-vnc` and `--autologin`. To change your mind later, pass the same flags to the final `finish` step.

Every step that writes to the NAS needs an explicit `--write`, and the steps pause at each reboot so you can check them. After each reboot, the installer waits for the NAS and tells you which system came back. If the NAS hangs, it tells you when to unplug and replug the power cable. The full procedure, including the recovery tests you must pass before erasing anything, is in **[docs/INSTALL.md](docs/INSTALL.md)**.

## On the NAS after installing

The installer leaves a guide on the NAS itself, covering everyday use, fan profiles, Wi-Fi and Bluetooth, video playback, updates and what to do if something goes wrong. It has the NAS's own address and user name filled in. Open it with `lincstation-help`, find it at `~/LINCSTATION-README.md`, or use the **LincStation Guide** desktop icon. The login message points to it too.

## Using an AI coding agent

The original author and this fork both worked with AI coding agents, and the repository contains everything an agent needs to run the installer for you: the staged CLI, the full guide in [docs/INSTALL.md](docs/INSTALL.md), and agent-specific rules in [AGENTS.md](AGENTS.md). Open the repository in an agent such as Claude Code or Codex on your helper computer and ask it to follow AGENTS.md.

Some steps still need you. The agent should stop and ask you to turn on SSH in the LincOS Console page, to power-cycle the NAS if it hangs, to pick your software extras, and to confirm before anything is erased. Don't let an agent bypass the installer's safety checks.

## Safety notes

- **Back up first.** The `backup` step saves the whole eMMC. Keep that image somewhere safe.
- The installer **erases only the eMMC's Android userdata partition**. It never touches the bootloader, the partition table or your SATA drives.
- It refuses to run on firmware or partition layouts that don't match the tested unit. Don't remove those guards.
- If a reboot hangs, **unplug the power cable for 10 seconds**. The front button doesn't fully cut power.
- Your private work directory holds SSH keys, passwords and device-specific images. **Never commit or share it.**

## Repository layout

```
installer/        the migration toolkit (run on the helper machine)
  e1-migrate.py     staged migration CLI: init → root → backup → build → test → install → finish
  root-lincos.py    temporary root access through the LincOS SSH service
  root-stock.py     root access through ADB and the stock aria2 service, for older LincOS
  stockimage.py     reads partitions from the full eMMC backup
  progress.py       step numbers, progress bars and disk health report
  build.py          builds the recovery and installed boot images plus the Debian root
  device.py         guarded on-device checks and writes
  finish*.py        installs OMV and the chosen extras on the new system
  install-desktop.sh, configure-desktop.py   LXDE desktop and app groups
  setup-vnc.py, connect-vnc.sh              tunneled VNC
  templates/        early-boot init scripts, boot-success service, kernel update hook
  assets/           E1 device tree, tested DTB, AOSP mkbootimg, Rockchip resource tool
  tests/            non-device guard tests
docs/
  BEGINNERS.md      beginner guide, for Windows
  INSTALL.md        full step-by-step guide
  RESTORE.md        backups and going back to LincOS
  ADB.md            access on older LincOS versions
  VALIDATION.md     what was measured and what wasn't
  images/           screenshots for the README
```

Documentation:

- **[docs/BEGINNERS.md](docs/BEGINNERS.md)**: beginner guide, for Windows
- **[docs/INSTALL.md](docs/INSTALL.md)**: the full step-by-step installation guide
- **[docs/RESTORE.md](docs/RESTORE.md)**: backups and going back to LincOS
- [docs/ADB.md](docs/ADB.md): access on older LincOS versions, without the Console page
- [docs/VALIDATION.md](docs/VALIDATION.md): what was measured on real hardware, and what wasn't
- [AGENTS.md](AGENTS.md): instructions for AI coding agents running the installer

Run the tests with `cd installer && python3 -m unittest discover -s tests -v`.

## License

The migration scripts are MIT licensed ([LICENSE](LICENSE)). The bundled AOSP tools are Apache-2.0, and the Rockchip resource tool and Linux device-tree sources are GPL-2.0. See [THIRD-PARTY.md](THIRD-PARTY.md).

This project isn't affiliated with LincPlus or Techvision. It comes with no warranty: you can brick your NAS, so use it at your own risk.

# OpenMediaVault on the LincStation E1

A program for Windows and Linux that replaces LincOS with **OpenMediaVault 8** on a LincStation E1, and can put **LincOS back**. No commands to type.

**[⬇ Download the assistant](https://github.com/molotovah/lincstation-e1-debian/releases)** and open it. This guide shows Windows; the [Linux steps](#on-linux) differ only when you open the program.

| I want to… | Go to | Time |
| --- | --- | --- |
| Get ready (always first) | [Step 1](#step-1-get-ready) | 10 min |
| Save LincOS on my PC | [Step 2](#step-2-back-up-lincos) | about 45 min |
| Install OpenMediaVault | [Step 3](#step-3-install-openmediavault) | about 30 min after the backup |
| Go back to LincOS | [Step 4](#step-4-go-back-to-lincos) | about 40 min |
| Fix a problem | [Problems](#problems) | |

> **Please read this first.** This is an experimental project made by volunteers, not by LincStation. It was tested on very few devices. A mistake can make the NAS unusable. Only continue if you accept that risk.

## Step 1: Get ready

### Check that you have

- a **LincStation E1**;
- a PC with **Windows 10 or 11**, or a recent **Linux**, and **30 GB of free space** or more;
- a **network cable** between the NAS and your internet box. Wi-Fi is not enough;
- if possible, a **USB disk**, a **network folder** or a **cloud folder** for a second copy of the backup;
- a copy of your important files somewhere other than the NAS.

### Check the LincOS version

1. Open the NAS web page as you usually do.
2. Look for the version in **System Upgrade**.

<img src="docs/images/ssh-0-version.png" width="480" alt="LincOS version page">

It must be **v2.00.10-1.20261211**. The assistant refuses versions it does not know, and changes nothing. Do not update LincOS until you have finished.

### Get the Console password

The assistant needs this password to talk to the NAS.

1. Open the LincOS menu.

   <img src="docs/images/ssh-1-app-menu.png" width="480" alt="Opening the LincOS menu">

2. Click **Console**.

   <img src="docs/images/ssh-2-console-icon.png" width="480" alt="The Console icon in the menu">

3. Switch on **Service Status**.

   <img src="docs/images/ssh-3-console-page.png" width="260" alt="The Service Status switch">

4. **Write the password down now.** LincOS shows it only once. If you do not see it, or if you lose it, click **Reset** to get a new one.

This password gives full control of the NAS. Do not share it.

### Open the assistant

1. [Download](https://github.com/molotovah/lincstation-e1-debian/releases) `LincStation-E1-Assistant.exe`. You only need this file.
2. Double-click it.
3. Windows may show a blue window, "Windows protected your PC", because the program has no paid signature. Click **More info**, then **Run anyway**.

#### On Linux

You need a 64-bit Intel or AMD PC with Ubuntu 22.04, Debian 12, or a system of the same age or newer.

1. [Download](https://github.com/molotovah/lincstation-e1-debian/releases) `LincStation-E1-Assistant-Linux.tar.gz`.
2. Right-click it, then choose **Extract here**.
3. Right-click `LincStation-E1-Assistant`, then choose **Run as a program**. On some systems, double-click it instead.

#### The first page

You now see three buttons. Each one starts with a short list of things to check.

<img src="docs/images/app-1-home.png" width="480" alt="The three buttons of the assistant">

## Step 2: Back up LincOS

You can skip this step: the installation makes a backup too. Use it to have a backup without installing anything.

1. Click **Back up LincOS**.
2. Check the list, then click **Everything is ready**.
3. The assistant looks for your NAS. If it does not find it, type the address you use in your browser, for example `192.168.1.50`.
4. Type the Console password, then click **Start**.

   <img src="docs/images/app-3-connect.png" width="480" alt="Page with the NAS address and the Console password">

5. Wait. The NAS restarts twice by itself. LincOS works as before at the end. The window shows each step, the copy speed, the time spent and an estimate of the time left.

   <img src="docs/images/app-4-working.png" width="480" alt="List of steps, progress bars, speed graph and times">

6. Click **Copy the backup** and choose a **USB disk**, a **network folder**, or a **cloud folder** such as OneDrive or Google Drive. The assistant checks the copy. You can also do this later, from the first page.

**If you lose every copy, the assistant cannot put your LincOS back.** Keep two copies in two different places. The backup also contains your passwords: do not share it.

## Step 3: Install OpenMediaVault

**This erases** LincOS, its settings, its apps, and files kept in the internal memory of the NAS. The assistant does not write to your hard disks, but OpenMediaVault may not be able to read them. Copy your important files elsewhere first.

1. Click **Install OpenMediaVault**.
2. Check the list, then click **Everything is ready**.
3. Check the address, type the Console password, then click **Start**.
4. Read the warning. Type `ERASE` to agree, then click **Continue**.

   <img src="docs/images/app-5-erase.png" width="360" alt="Warning with the box to type ERASE">

5. Wait. The assistant makes the backup if there is none, then installs everything. Leave the PC and the NAS on.
6. The last page shows your **user name** and **password**. They are also in `LOGIN.txt`, in the backup folder.

   <img src="docs/images/app-6-finished.png" width="480" alt="Last page with the user name and password">

7. Click **Open OpenMediaVault** and log in.

   <img src="docs/images/omv-login.png" width="480" alt="OpenMediaVault login page">

8. Click **Copy the backup** if you do not have a second copy yet.

The last page also shows the health of your hard disks. If it says **WARNING** for a disk, replace that disk.

Your NAS is ready, but empty: create your shared folders and users in OpenMediaVault. Its [official guide](https://docs.openmediavault.org/en/stable/) explains how. Also set your internet box to always give the NAS the same address ("DHCP reservation" or "static lease").

Install updates from the **Update Management** page of OpenMediaVault. They do not change the Linux kernel, the heart of the system: it stays at the version tested on the E1, so it gets no security fixes. Do not open the NAS to the internet.

## Step 4: Go back to LincOS

**This erases** OpenMediaVault, its settings, and files kept in the internal memory of the NAS. LincOS comes back as it was on the day of the backup. The assistant does not write to your hard disks.

1. Open the assistant on a PC that has your backup folder. If the folder is not in its usual place, click **Change folder**.
2. Click **Go back to LincOS**.
3. Check the list, then click **Everything is ready**.
4. Leave the password empty, then click **Start**.
5. Type `ERASE` to agree, then click **Continue**.
6. Wait until the last page, then click **Open LincOS**.

## Problems

| What you see | What to do |
| --- | --- |
| The NAS does not come back after 5 minutes | Unplug its **power cable**, wait 10 seconds, plug it in and switch it on. The front button is not enough. Then click **Retry** |
| The assistant stopped, or the power went out | Switch everything on, open the assistant and choose **the same task** again. It continues where it stopped |
| The assistant cannot find the NAS | Check the network cable. Type the address you use in your browser, without `http://` and without `:50080` |
| LincOS refuses the password | On the Console page, click **Reset** and use the new password |
| "Unsupported stock firmware" | Your LincOS version is not known yet. Nothing was changed. [Tell us your version](https://github.com/molotovah/lincstation-e1-debian/issues) |
| "This PC has no space left" | Delete some files on the PC, then choose the same task again |
| You closed the assistant while it was working | Open it again and choose **the same task**. It asks before closing, because the NAS may not start until the task is finished |
| It stops again at the same place | [Open an issue](https://github.com/molotovah/lincstation-e1-debian/issues) and copy the message. **Never send your backup folder** |

## Good to know

- **How it stays safe.** The assistant starts a small recovery system in the memory of the NAS, copies the whole internal memory to your PC, and checks the copy. It recognises your NAS and your LincOS version before each change. It never writes to the bootloader, the partition table or your hard disks.
- **What is not guaranteed.** The backup, the installation and the restore all worked on the test NAS, but the assistant does not rehearse it on yours before installing. See [what was tested](docs/VALIDATION.md).
- **Mac.** There is no ready-made program. With Python 3.13: `pip install -r app/requirements.txt`, then `python app/main.py --cli backup`, `install` or `restore`.
- **Where the program comes from.** GitHub builds it from the source code on this page. `SHA256SUMS.txt`, next to each download, lets you check the files.
- **Developers.** See [AGENTS.md](AGENTS.md).

## Credits

This project continues [bourbonicfisky/lincstation-e1-debian](https://github.com/bourbonicfisky/lincstation-e1-debian), which made Debian run on the E1. Licence: [MIT](LICENSE), except the parts listed in [THIRD-PARTY.md](THIRD-PARTY.md). LincStation and OpenMediaVault belong to their owners, who do not take part in this project.

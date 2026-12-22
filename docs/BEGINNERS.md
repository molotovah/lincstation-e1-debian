# Install OpenMediaVault on a LincStation E1: beginner guide (Windows)

This guide replaces LincOS with Debian 13 and OpenMediaVault (OMV) 8, then explains how to **go back to LincOS**. You don't need to know Linux: copy the commands one at a time.

> **Experimental project.** It has been tested on very few devices. A mistake can make the NAS unusable. Only start if you accept that risk.

## Before you start

You need:

- a LincStation E1 running LincOS **v2.00.10-1.20261211** (see **System Upgrade**). The installer refuses versions it does not know;
- a Windows 10 or 11 PC on the same network, with **80 GB free**;
- the NAS connected by **Ethernet cable**: Wi-Fi is not enough;
- physical access to the NAS power cable;
- an external disk for a copy of the backup.

Good to know:

- **Installing erases LincOS from the internal storage.** Your hard drives are not changed, but you will have to recreate shares, accounts and apps in OMV. Back up your important files first.
- **Do not update LincOS** until you have finished.
- Turn off sleep mode on the PC.
- In your router, reserve a fixed IP address for the NAS.

A version without WSL, with a Windows assistant, is planned but does not exist yet.

## 1. Prepare the PC

WSL runs Linux inside Windows. It is an official Microsoft component.

1. Open the Start menu, type `PowerShell`, right-click it and choose **Run as administrator**.
2. Type `wsl --install -d Ubuntu`, then restart the PC.
3. Open **Ubuntu** from the Start menu. Choose a user name and password. Nothing appears while you type the password: this is normal.
4. In Ubuntu, paste these lines (right-click to paste):

```sh
sudo apt update
sudo apt install -y git docker.io qemu-user-binfmt openssh-client python3
sudo usermod -aG docker "$USER"
```

5. Close the Ubuntu window, then open it again.

## 2. Turn on SSH on the NAS

Follow the five illustrated steps in the [README](../README.md#before-you-start-turn-on-ssh-on-the-nas). LincOS calls this feature **Console**. Write the password down: it is shown only once.

## 3. Back up LincOS and build the images

Replace the two addresses with those of your NAS and your router. Set your own [timezone](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) too:

```sh
git clone https://github.com/molotovah/lincstation-e1-debian.git
cd lincstation-e1-debian/installer
WORK="$HOME/e1-private"
python3 e1-migrate.py --work "$WORK" init --lincos-ssh --no-desktop \
  --nas 192.168.1.50/24 --gateway 192.168.1.1 \
  --timezone Europe/London --user nas
python3 e1-migrate.py --work "$WORK" root
python3 e1-migrate.py --work "$WORK" backup
python3 e1-migrate.py --work "$WORK" build
```

`root` asks for the Console password. The boot slots and LincOS are not changed at this point.

If you close the window, type the `cd` and `WORK=` lines again before you continue. This command shows how far you got:

```sh
python3 e1-migrate.py --work "$WORK" status
```

## 4. Test the recovery Linux and the restore

This part is long, but it proves that you can go back. The installer refuses to continue without it. Run the commands **one at a time** and stop at the first error.

Start the recovery Linux and make the reference backup:

```sh
python3 e1-migrate.py --work "$WORK" stage-a --write
python3 e1-migrate.py --work "$WORK" reboot --from stock
python3 e1-migrate.py --work "$WORK" verify-a
python3 e1-migrate.py --work "$WORK" backup-offline
```

Go back to LincOS:

```sh
python3 e1-migrate.py --work "$WORK" return-stock --write
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" root
python3 e1-migrate.py --work "$WORK" verify-stock
```

Test the restore. Replace `YOUR_CID` with the `CID` value printed by `--dry-run`:

```sh
python3 e1-migrate.py --work "$WORK" stage-a --write
python3 e1-migrate.py --work "$WORK" reboot --from stock
python3 e1-migrate.py --work "$WORK" verify-a
python3 e1-migrate.py --work "$WORK" restore-stock --dry-run
python3 e1-migrate.py --work "$WORK" restore-stock --write --erase-emmc-userdata YOUR_CID
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" root
python3 e1-migrate.py --work "$WORK" verify-restore
```

Then open the LincOS web page and check your settings and shares.

**Now copy the backup to another disk.** In Windows File Explorer, type `\\wsl.localhost\Ubuntu\home` in the address bar, open your folder, then copy `e1-private`. It contains your access keys: never share it.

## 5. Install OpenMediaVault

`install` **erases LincOS** from the internal storage:

```sh
python3 e1-migrate.py --work "$WORK" stage-a --write
python3 e1-migrate.py --work "$WORK" reboot --from stock
python3 e1-migrate.py --work "$WORK" verify-a
python3 e1-migrate.py --work "$WORK" stage-b --write
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" verify-b
python3 e1-migrate.py --work "$WORK" install --write --erase-emmc-userdata YOUR_CID
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" verify-debian
python3 e1-migrate.py --work "$WORK" finish
```

At the end, the installer shows the OMV address and the condition of your disks. The user name is `admin`. The password is in `LOGIN.txt`, in the `e1-private` folder.

Open `http://NAS_IP/` in a browser. You should see this page:

<img src="images/omv-login.png" width="480" alt="OpenMediaVault login page">

## 6. Go back to LincOS

You need the complete `e1-private` folder. Settings return to their state at the time of the backup. **OMV is erased**; the hard drives are not changed.

Start the recovery Linux (use your NAS address in the first command):

```sh
ssh -i "$WORK/owner-key" -o UserKnownHostsFile="$WORK/installed-known_hosts" \
  root@192.168.1.50 lincstation-update-kernel --recovery
python3 e1-migrate.py --work "$WORK" reboot --from installed
python3 e1-migrate.py --work "$WORK" verify-b
python3 e1-migrate.py --work "$WORK" recovery-a --write
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" verify-a
```

Restore LincOS:

```sh
python3 e1-migrate.py --work "$WORK" restore-stock --dry-run
python3 e1-migrate.py --work "$WORK" restore-stock --write --erase-emmc-userdata YOUR_CID
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" root
python3 e1-migrate.py --work "$WORK" verify-restore
python3 e1-migrate.py --work "$WORK" finish-restore --write
python3 e1-migrate.py --work "$WORK" reboot --from stock
```

## If something goes wrong

| Problem | What to do |
| --- | --- |
| The NAS does not come back after 5 minutes | Unplug its power cable for 10 seconds, plug it back in and switch it on. The front button is not enough |
| `root` cannot connect | Check that **Console** is on in LincOS and that you use the most recent password |
| `Unknown firmware` or `Unsupported` | Stop. Your version or device is not recognised |
| `permission denied` with Docker | Close every Ubuntu window, then open a new one |
| Power or network cut during a step | Run `status`, then read the message shown at the start of the step |
| The installer reports a disk with bad sectors | Copy your files elsewhere and replace that disk |

Never repeat a step with `--write` before you understand its error message. When you ask for help, copy the message, but **never** the contents of `e1-private`.

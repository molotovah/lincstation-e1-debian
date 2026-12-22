# Going back to LincOS

> **Status:** run on one real NAS with LincOS v2.00.10, both before installing Debian and [from installed Debian](VALIDATION.md#second-e1-install-and-return-to-lincos). An interrupted restore and maskrom mode are not tested.

## Access to the NAS

[Turn on SSH](../README.md#before-you-start-turn-on-ssh-on-the-nas) in the LincOS **Console** page, then pass `--lincos-ssh` to `init`. `root` asks for the password and starts a temporary, key-only SSH server on NAS port 443 (`--stock-port`), which the stock firewall allows. It lasts until the next reboot, so run `root` again each time you are back in LincOS.

To test the service by hand: `ssh lincos@NAS_IP -p 29922` opens a root shell in the LincOS Debian environment, and port 29923 one on the Android host. Port 22 stays closed, and `ssh host command` is refused. For unattended use, `init` also accepts `--lincos-askpass`, a program that prints the password.

LincOS creates a new SSH host key each time it starts, so `ssh` may warn that the host identification has changed after a restart. Use the installer only on a network you trust.

## What is supported

The stock slot B images must match a known firmware in `FIRMWARES` (`installer/e1lib.py`). The Linux images reuse parts of the boot image they were developed with; the installer finds it in either backed-up slot. eMMC size and partition IDs vary between units, so they are recorded in `plan.json` and enforced afterwards.

**Do not update LincOS during the procedure.** `root` refuses a changed firmware.

## Backups

| Command | When | Content |
| --- | --- | --- |
| `backup` | LincOS running | Full eMMC and critical partitions. Userdata may be slightly inconsistent |
| `backup --from-image FILE` | LincOS running | Imports an existing raw image and compares it with the NAS |
| `backup-offline` | RAM recovery A | Full eMMC with Android stopped. This is the restore source |

LincOS userdata is encrypted. Expect a backup to work only on the NAS it came from. Keep a copy on another disk.

## Prove it before installing

This replaces LincOS userdata on the eMMC with the offline backup, so settings changed since then are lost. SATA disks are not touched.

```sh
# In RAM recovery A, after verify-a:
python3 e1-migrate.py --work "$WORK" backup-offline
# ... return-stock, reboot, root, verify-stock, stage-a, reboot, verify-a as in INSTALL.md, then:
python3 e1-migrate.py --work "$WORK" restore-stock --dry-run
python3 e1-migrate.py --work "$WORK" restore-stock --write --erase-emmc-userdata YOUR_EXACT_EMMC_CID
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" root
python3 e1-migrate.py --work "$WORK" verify-restore
```

Check your LincOS settings and shares too: the tool only proves that LincOS boots.

## Restore after Debian is installed

```sh
sudo lincstation-update-kernel --recovery        # on the NAS
python3 e1-migrate.py --work "$WORK" reboot --from installed
python3 e1-migrate.py --work "$WORK" verify-b
python3 e1-migrate.py --work "$WORK" recovery-a --write
python3 e1-migrate.py --work "$WORK" reboot --from recovery
python3 e1-migrate.py --work "$WORK" verify-a
```

Then run `restore-stock` as above, `reboot`, `root` and `verify-restore`. Finally, `finish-restore --write` puts the original boot A and slot fields back. Until then, slot A keeps the recovery.

## Safety

- `restore-stock` writes only userdata (p19), metadata (p15), boot B and the A/B fields. It refuses if U-Boot, trust, DTBO or vbmeta changed.
- Recovery A stays selected until every partition has been read back and verified. After an interruption, repeat the same command.
- Restored LincOS gets two boot tries. If both fail, the bootloader should return to recovery A.
- If neither slot boots, the remaining route is Rockchip maskrom mode over USB. It is untested here.

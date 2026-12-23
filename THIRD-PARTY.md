# Third-party software

## In this repository

- `system/device-tree/e1-board.dts`: E1 device tree from the Linux commit named in `system/device-tree/SOURCES.json`, adapted to Linux 6.12.113 (stock DTBO compatibility, power-off, always-on Wi-Fi supplies). GPL-2.0-or-later OR MIT; distributed here under the GPL. `system/device-tree/board.dtb` is the tested compiled version. `system/device-tree/rebuild.sh` compiles it again.
- `system/device-tree/kernel-tree/`: the Linux include files needed to compile it. Their notices are kept; `dependency-sources.json` gives the exact origin. GPL v2 text: `docs/licences/GPL-2`.
- `system/wifi/driver/e1_sdio_1v8.c`: a small Linux kernel module written for this project, GPL-2.0. `system/wifi/e1_sdio_1v8.ko` is the tested compiled version. `system/wifi/driver/rebuild.sh` compiles it again.
- `app/ui/Inter-*.ttf`: the [Inter](https://github.com/rsms/inter) typeface, reduced to European characters. Copyright 2020 The Inter Project Authors, SIL Open Font License 1.1: `docs/licences/OFL-1.1`.
- Everything else is under the MIT licence in `LICENSE`.

## In the downloads

- `e1-images.zip` contains unmodified Debian 13 packages, each under its own licence (see `/usr/share/doc/*/copyright` on the NAS). This includes the Linux kernel and BusyBox (GPL-2.0) and redistributable Realtek firmware. `packages.txt`, next to it, lists every package and source version. Debian keeps the sources at <https://snapshot.debian.org>.
- The assistant, for Windows and for Linux, contains Python, [paramiko](https://github.com/paramiko/paramiko) (LGPL-2.1), [cryptography](https://github.com/pyca/cryptography) (Apache-2.0 or BSD), tzlocal (MIT), [Qt and PySide6](https://doc.qt.io/qtforpython-6/) (LGPL-3.0) and the PyInstaller loader. You can build it with another version of paramiko or Qt: change `app/requirements.txt` and follow `.github/workflows/build.yml`.

The NAS downloads OpenMediaVault from its own repository. LincOS, its logos, backups and personal keys are never part of the downloads: the assistant takes the logos from the owner's own backup.

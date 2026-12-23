# Third-party software

## In this repository

- `sources/e1-board.dts`: E1 device tree from the Linux commit named in `sources/SOURCES.json`, adapted to Linux 6.12.113 (stock DTBO compatibility, power-off, always-on Wi-Fi supplies). GPL-2.0-or-later OR MIT; distributed here under the GPL. `images/board.dtb` is the tested compiled version. `sources/rebuild-dtb.sh` compiles it again.
- `sources/kernel-tree/`: the Linux include files needed to compile it. Their notices are kept; `dependency-sources.json` gives the exact origin. GPL v2 text: `LICENSES/GPL-2`.
- `sources/wifi/e1_sdio_1v8.c`: a small Linux kernel module written for this project, GPL-2.0. `images/e1_sdio_1v8.ko` is the tested compiled version. `sources/wifi/rebuild.sh` compiles it again.
- `app/ui/Inter-*.ttf`: the [Inter](https://github.com/rsms/inter) typeface, reduced to European characters. Copyright 2020 The Inter Project Authors, SIL Open Font License 1.1: `LICENSES/OFL-1.1`.
- Everything else is under the MIT licence in `LICENSE`.

## In the downloads

- `e1-images.zip` contains unmodified Debian 13 packages, each under its own licence (see `/usr/share/doc/*/copyright` on the NAS). This includes the Linux kernel and BusyBox (GPL-2.0) and redistributable Realtek firmware. `packages.txt`, next to it, lists every package and source version. Debian keeps the sources at <https://snapshot.debian.org>.
- The assistant, for Windows and for Linux, contains Python, [paramiko](https://github.com/paramiko/paramiko) (LGPL-2.1), [cryptography](https://github.com/pyca/cryptography) (Apache-2.0 or BSD), tzlocal (MIT), [Qt and PySide6](https://doc.qt.io/qtforpython-6/) (LGPL-3.0) and the PyInstaller loader. You can build it with another version of paramiko or Qt: change `app/requirements.txt` and follow `.github/workflows/build.yml`.

The NAS downloads OpenMediaVault from its own repository. LincOS, its logos, backups and personal keys are never part of the downloads: the assistant takes the logos from the owner's own backup.

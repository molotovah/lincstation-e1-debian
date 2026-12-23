# Notes for developers and coding agents

## Layout

```
app/main.py         starts the window, or a text version with --cli
app/gui.py          connects the window and the engine
app/ui/Main.qml     draws the window (Qt Quick), one question per page
app/engine.py       the three tasks; detects what the NAS runs and continues from there
app/personalise.py  adds keys, addresses and the owner's stock logos to the generic Linux images
app/remote.py       SSH (paramiko), including the LincOS Console service
app/tracker.py      times, speeds and overall progress shown in the window
app/report.py       writes assistant.log without private values, and prepares a GitHub problem report
app/stockimage.py   reads partitions from a full eMMC backup
app/nas/            programs sent to the NAS; device.py is the only one that writes partitions
images/build.py     builds the generic Linux images (Debian 13 container, root)
images/templates/   files placed in those images
sources/            sources of images/board.dtb and of images/e1_sdio_1v8.ko (Wi-Fi, see docs/WIFI.md)
tests/              unit tests, and the three tasks on a simulated NAS
```

## How an installation works

| The NAS runs | Slot A | Slot B | Next action |
| --- | --- | --- | --- |
| LincOS | original | LincOS | copy the start-up partitions, write recovery to A, restart |
| Recovery from A | recovery | LincOS | copy the whole eMMC, write recovery to B, restart |
| Recovery from B | recovery | recovery | write Debian to `userdata`, its boot image to A, restart |
| Debian from A | Debian | recovery | install OpenMediaVault |

Going back runs the same way in reverse. A slot being written is first marked unusable, so an interrupted write is repeated by choosing the task again.

## Rules

- Do not remove or weaken the checks in `app/nas/device.py`: firmware hashes, eMMC identity, partition layout, running slot, readback.
- Arm a new boot slot with **two** tries. This bootloader never starts a slot armed with one.
- Never write the bootloader, trust, GPT, DTBO or vbmeta partitions, or the SATA disks.
- Never commit, print or upload anything from a backup folder: keys, passwords, backups, personalised images.
- Ask the owner before any task that erases, and before a power cycle.

## Test and release

There is one branch, `main`. Every push to it is tested and built.

```sh
pip install -r app/requirements.txt
python -m unittest discover -s tests
```

`tests/test_tasks.py` stops each task at every operation, with and without a power cut, then starts it again.

GitHub Actions tests every push, builds the Linux images on ARM64, and builds the Windows and Linux programs. A `v*` tag publishes both: as a pre-release if it has a suffix (`v1.1.0-beta.1`), as the latest release otherwise (`v1.1.0`). Record what was tested on a real NAS in `docs/VALIDATION.md` first. The programs accept only the images built with them (SHA-256).

To support another LincOS version, add its hashes to `FIRMWARES` in `app/nas/e1lib.py`, after a check on a device that runs it.

# For developers

## Layout

| Folder | What is in it |
| --- | --- |
| `app/` | The assistant for Windows and Linux |
| `system/` | The Linux that is installed on the NAS, one folder for each subject |
| `docs/` | Test results, Wi-Fi notes, pictures and licences |
| `tests/` | Unit tests, and the three tasks on a simulated NAS |

```
app/main.py              starts the window, a text version (--cli) or a simulation (--demo)
app/gui.py               connects the window and the engine
app/ui/Main.qml          draws the window (Qt Quick), one question per page
app/engine.py            the three tasks; detects what the NAS runs and continues from there
app/demo.py              the simulation: same pages, no connection
app/personalise.py       adds keys, addresses and the owner's stock logos to the generic Linux images
app/remote.py            SSH (paramiko), including the LincOS Console service
app/tracker.py           times, speeds and overall progress shown in the window
app/report.py            writes assistant.log without private values, and prepares a GitHub problem report
app/stockimage.py        reads partitions from a full eMMC backup
app/nas/                 programs sent to the NAS; of these, only device.py writes partitions
app/nas/netcheck.py      finds a DNS server that answers, before LincOS is erased and again before the packages

system/build.py          builds the generic Linux images (Debian 13 container, root)
system/boot/             start of the two Linux systems, and kernel updates, which write slot A and its start-up flags
system/device-tree/      description of the E1 board for Linux, its source, and how to compile it
system/fan/              fan steps, for the processor and the hard disks
system/lights/           front lights
system/network/          cable before Wi-Fi
system/wake/             Wake-on-LAN: network standby instead of power-off
system/wifi/             Wi-Fi speed fix; driver/ has its source
system/disks/            waits for all disks of a mirror
system/welcome/          texts shown on the NAS
```

`system/build.py` finds a file by its name, so a file can move to another folder of `system/` without other changes.

## How an installation works

| The NAS runs | Slot A | Slot B | Next action |
| --- | --- | --- | --- |
| LincOS | original | LincOS | copy the start-up partitions, write recovery to A, restart |
| Recovery from A | recovery | LincOS | copy the whole eMMC, write recovery to B, restart |
| Recovery from B | recovery | recovery | write Debian to `userdata`, its boot image to A, restart |
| Debian from A | Debian | recovery | install OpenMediaVault, then put the saved settings back |

System updates of LincOS change its slot. When LincOS runs from slot A, the assistant needs one step less, and ends with the same layout:

| The NAS runs | Slot A | Slot B | Next action |
| --- | --- | --- | --- |
| LincOS | LincOS | original | copy the start-up partitions, write recovery to B, restart |
| Recovery from B | LincOS | recovery | copy the whole eMMC, mark A unusable, write Debian to `userdata`, its boot image to A, restart |
| Debian from A | Debian | recovery | install OpenMediaVault, then put the saved settings back |

Going back runs the same way in reverse. A slot being written is first marked unusable, so an interrupted write is repeated by choosing the task again.

## Rules

- Do not remove or weaken the checks in `app/nas/device.py`: firmware hashes, eMMC identity, partition layout, running slot, readback.
- Arm a new boot slot with **two** tries. This bootloader never starts a slot armed with one.
- Never write the bootloader, trust, GPT, DTBO or vbmeta partitions, or the SATA disks.
- Never commit, print or upload anything from a backup folder: keys, passwords, backups, personalised images.
- Ask the owner before any task that erases, and before a power cycle.

## Test and release

There is one branch, `main`. Every push to it is tested and built. Use Python 3.13.

```sh
pip install -r app/requirements.txt
python -m unittest discover -s tests
```

`python app/main.py --demo` shows every page with a simulated NAS, 30 times faster; `--demo stop` stops the first task halfway, `--demo lost` finds no NAS at first. `tests/test_window.py` goes through these pages and fails if a text is cut.

`tests/test_tasks.py` stops each task at every operation, with and without a power cut, then starts it again. `tests/screenshots.py` makes the pictures of the README, and with `dark` at the end those of `docs/pictures/dark/`; run it again after a change of the window.

GitHub Actions tests every push, builds the Linux images on ARM64, and builds the Windows and Linux programs. A `v*` tag publishes both: as a pre-release if it has a suffix (`v1.1.0-beta.1`), as the latest release otherwise (`v1.1.0`). Record what was tested on a real NAS in `docs/VALIDATION.md` first. The programs accept only the images built with them (SHA-256).

To support another LincOS version, add its hashes to `FIRMWARES` in `app/nas/e1lib.py`, after a check on a device that runs it.

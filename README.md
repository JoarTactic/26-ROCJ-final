# Retro Video Game Console on a Custom Embedded Linux Distribution

**Course:** Fundamentals of Embedded Systems — Facultad de Ingeniería, UNAM  
**Author:** Romero Cervantes Jorge Arturo  
**License:** MIT (see [LICENSE](LICENSE))

---

## Deliverable Links

- **Demonstration Video (YouTube, >= 720p with audio):** https://youtu.be/RzBgtK28cUE
- **Public Source Code & Configuration Repository (GitHub):** https://github.com/JoarTactic/26-ROCJ-final
- **Complete Written Tutorial (PDF):** [`doc/main.pdf`](doc/main.pdf)
- **Prebuilt balenaEtcher-Ready Image (`sdcard.img.xz`):** [`img/sdcard.img.xz`](img/sdcard.img.xz)

---

## Project Overview

This project implements a dedicated retro video game console on a **Raspberry Pi 3 Model B** running a minimal, purpose-built 64-bit Linux distribution built with **Buildroot 2025.02** (no desktop environment, no X11/Wayland, no prepackaged retro OS).

Key features:
- **Custom Startup Animation with Audio:** plays `oiia.mp4` via `ffplay` directly over KMS/DRM + ALSA (`vc4hdmi`) during boot (`S30splash`).
- **Direct Boot to Windowless Title Gallery:** launches straight into a 720p `curses` console menu (`menu.py`) running on `tty1` with no login prompt, keyboard, or mouse required.
- **Custom RP2040 USB HID Gamepad:** Raspberry Pi Pico + *JoyStick Shield* programmed in MicroPython (`src/RP2040/main.py`) exposing a standard 2-axis, 6-button USB HID descriptor with deadzone + hysteresis and an `E + F` maintenance safe mode.
- **Multi-System 8-, 16-, and 32-bit Emulation:** custom Buildroot package for **Mednafen 1.32.1** (`NES`, `Sega Master System`, `Game Gear`, `PC Engine`, and `Game Boy Advance`) rendered via SDL2 `kmsdrm` + `softfb` with 7 preloaded uncompressed ROMs.
- **Hot-Plug USB ROM Importer without Duplicates:** `eudev` rule (`99-rom-importer.rules`) + `usb-importer.sh` + `import_roms.py` safely terminates Mednafen (triggering `-autosave 1`), deduplicates ROMs by SHA-256 hash, and presents an interactive resume/gallery menu.

---

## Cloning the Repository

```bash
git clone https://github.com/JoarTactic/26-ROCJ-final.git ~/26-ROCJ-final
cd ~/26-ROCJ-final
```

---

## Automated Distribution Build (`sdcard.img`)

On a Debian/Ubuntu Linux host (or WSL2 on a native `ext4` directory such as `$HOME`, with at least 20 GiB of free space):

```bash
sudo apt update && sudo apt install -y git bc bison flex libssl-dev make gcc g++ patch perl cpio unzip rsync file wget python3
chmod +x src/build_distro.sh
./src/build_distro.sh
```

The script automatically downloads **Buildroot 2025.02**, registers the custom Mednafen 1.32.1 package, applies the Buildroot `.config`, trimmed Linux kernel `linux_defconfig` (without bundling Linux kernel source code), board files, `rootfs-overlay`, Python/shell modules, startup video, and ROMs, and produces the balenaEtcher-compatible image at:

```text
~/rpi3-console/buildroot-2025.02/output/images/sdcard.img
```

Flash `sdcard.img` (or the prebuilt [`img/sdcard.img.xz`](img/sdcard.img.xz) image directly, without decompressing) to a microSD card (8 GB Class 10 or higher) using **balenaEtcher** or `dd`.

---

## RP2040 Gamepad Setup

1. Flash **MicroPython v1.23+** (tested on v1.29) onto the Raspberry Pi Pico in `BOOTSEL` mode.
2. Install the `usb-device-hid` package via Thonny IDE or `mpremote mip install usb-device-hid`.
3. Copy [`src/RP2040/main.py`](src/RP2040/main.py) to the root of the Pico as `main.py` and reboot.

---

## Directory Structure

```text
26-ROCJ-final/
├── doc/                         # Written tutorial (main.pdf) and JoyStick Shield datasheet
├── img/
│   └── sdcard.img.xz            # Prebuilt balenaEtcher-compatible distribution image (~53 MB)
├── src/
│   ├── menu.py                  # Main curses gallery controller
│   ├── console_models.py        # Domain models, button mappings, and IPC constants
│   ├── gamepad_input.py         # Non-blocking /dev/input/js* reader
│   ├── screen_renderer.py       # Windowless 720p console UI renderer
│   ├── emulator_session.py      # Fullscreen Mednafen launcher & E+F exit monitor
│   ├── usb_import_coordinator.py# IPC coordination between udev importer and UI
│   ├── import_roms.py           # SHA-256 deduplicating USB ROM importer
│   ├── usb-importer.sh          # eudev-triggered mount/pause/import handler
│   ├── build_distro.sh          # Automated Buildroot 2025.02 build script
│   ├── oiia.mp4                 # Custom boot animation with audio
│   ├── RP2040/main.py           # MicroPython USB HID gamepad firmware
│   ├── ROMs/                    # Uncompressed preloaded ROMs (8-, 16-, 32-bit)
│   └── buildroot/               # Buildroot .config, kernel defconfig, Mednafen pkg & overlay
├── vid/
│   └── video_url.txt            # Direct link to YouTube demonstration video
├── LICENSE                      # MIT License
└── README.md
```

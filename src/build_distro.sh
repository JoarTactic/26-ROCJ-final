#!/usr/bin/env bash
# ==============================================================================
# Automated Buildroot 2025.02 Build Script — Retro Video Game Console (RPi 3B)
# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
# ==============================================================================
# Downloads Buildroot 2025.02, applies the custom Mednafen 1.32.1 package,
# trimmed Linux kernel defconfig, board configuration, rootfs overlay, console
# Python/shell modules, startup splash video, and uncompressed ROMs, then builds
# the balenaEtcher-ready output/images/sdcard.img image.
#
# Usage (Debian/Ubuntu Linux or WSL2 on a native ext4 directory):
#   chmod +x src/build_distro.sh
#   ./src/build_distro.sh [BUILD_WORKDIR]
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BR_VER="2025.02"
BR_TARBALL="buildroot-${BR_VER}.tar.xz"
BR_URL="https://buildroot.org/downloads/${BR_TARBALL}"
WORKDIR="${1:-$HOME/rpi3-console}"
BR_DIR="$WORKDIR/buildroot-${BR_VER}"
BOARD_DIR="$BR_DIR/board/raspberrypi3-64"
OVERLAY_DIR="$BOARD_DIR/rootfs-overlay"

# Buildroot rejects PATH entries containing spaces (common under WSL2)
CLEAN_PATH="$(printf '%s' "$PATH" | tr ':' '\n' | grep -v ' ' | paste -sd ':' -)"
export PATH="$CLEAN_PATH"

echo "[1/6] Checking required host tools..."
for cmd in make gcc g++ patch perl tar cpio unzip rsync bc wget python3; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "ERROR: Missing host tool '$cmd'. Install prerequisites with:"
        echo "  sudo apt update && sudo apt install -y git bc bison flex libssl-dev make gcc g++ patch perl cpio unzip rsync file wget python3"
        exit 1
    fi
done

echo "[2/6] Preparing Buildroot ${BR_VER} in $WORKDIR..."
mkdir -p "$WORKDIR"
if [ ! -d "$BR_DIR" ]; then
    if [ ! -f "$WORKDIR/$BR_TARBALL" ]; then
        wget -O "$WORKDIR/$BR_TARBALL" "$BR_URL"
    fi
    tar -xf "$WORKDIR/$BR_TARBALL" -C "$WORKDIR"
fi

echo "[3/6] Installing custom Mednafen 1.32.1 Buildroot package..."
mkdir -p "$BR_DIR/package/mednafen"
cp "$SCRIPT_DIR/buildroot/package/mednafen/"* "$BR_DIR/package/mednafen/"
if ! grep -q 'package/mednafen/Config.in' "$BR_DIR/package/Config.in"; then
    awk '/menu "Games"/ { print; print "\tsource \"package/mednafen/Config.in\""; next } { print }' \
        "$BR_DIR/package/Config.in" > "$BR_DIR/package/Config.in.tmp" && \
        mv "$BR_DIR/package/Config.in.tmp" "$BR_DIR/package/Config.in"
fi

echo "[4/6] Applying Buildroot .config, kernel defconfig, board files, and overlay..."
cp "$SCRIPT_DIR/buildroot/buildroot.config" "$BR_DIR/.config"
cp "$SCRIPT_DIR/buildroot/board/raspberrypi3-64/"{linux_defconfig,config_3_64bit.txt,cmdline.txt,users.txt,post-build.sh,post-image.sh,genimage.cfg.in} "$BOARD_DIR/"
mkdir -p "$OVERLAY_DIR/etc/init.d" \
         "$OVERLAY_DIR/etc/udev/rules.d" \
         "$OVERLAY_DIR/home/pi/.mednafen" \
         "$OVERLAY_DIR/home/pi/roms" \
         "$OVERLAY_DIR/opt/console"

cp "$SCRIPT_DIR/buildroot/board/raspberrypi3-64/rootfs-overlay/etc/init.d/"S* "$OVERLAY_DIR/etc/init.d/"
cp "$SCRIPT_DIR/buildroot/board/raspberrypi3-64/rootfs-overlay/etc/udev/rules.d/99-rom-importer.rules" "$OVERLAY_DIR/etc/udev/rules.d/"
cp "$SCRIPT_DIR/buildroot/board/raspberrypi3-64/rootfs-overlay/home/pi/start.sh" "$OVERLAY_DIR/home/pi/"
cp "$SCRIPT_DIR/buildroot/board/raspberrypi3-64/rootfs-overlay/home/pi/.mednafen/mednafen.cfg" "$OVERLAY_DIR/home/pi/.mednafen/"

echo "[5/6] Copying console software modules, startup video, and ROMs..."
cp "$SCRIPT_DIR/"{menu.py,console_models.py,gamepad_input.py,screen_renderer.py,emulator_session.py,usb_import_coordinator.py,import_roms.py,usb-importer.sh,oiia.mp4} \
   "$OVERLAY_DIR/opt/console/"
shopt -s nullglob
for rom in "$SCRIPT_DIR/ROMs/"*.{nes,sms,gg,pce,sgx,gba}; do
    cp "$rom" "$OVERLAY_DIR/home/pi/roms/"
done
shopt -u nullglob

chmod +x "$BOARD_DIR/post-build.sh" \
         "$BOARD_DIR/post-image.sh" \
         "$OVERLAY_DIR/etc/init.d/S20perms" \
         "$OVERLAY_DIR/etc/init.d/S30splash" \
         "$OVERLAY_DIR/etc/init.d/S99autostart" \
         "$OVERLAY_DIR/home/pi/start.sh" \
         "$OVERLAY_DIR/opt/console/menu.py" \
         "$OVERLAY_DIR/opt/console/import_roms.py" \
         "$OVERLAY_DIR/opt/console/usb-importer.sh"

echo "[6/6] Compiling custom Linux distribution (this may take 30-90 minutes)..."
cd "$BR_DIR"
make olddefconfig
make

echo "=============================================================================="
echo "Build complete! Flashable image generated at:"
echo "  $BR_DIR/output/images/sdcard.img"
echo "Flash it to a microSD card using balenaEtcher or dd."
echo "=============================================================================="

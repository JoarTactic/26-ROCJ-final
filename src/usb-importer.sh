#!/bin/sh
# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
DEV="$1"
MNT="/mnt/usb"
IPC="/tmp/console_ipc"
LOCK="/tmp/usb_import.lock"
PID_FILE="/tmp/mednafen.pid"

[ -b "$DEV" ] || exit 0

# Evita ejecuciones simultaneas si la USB tiene varias particiones
TRIES=0
while ! mkdir "$LOCK" 2>/dev/null; do
    TRIES=$((TRIES + 1))
    [ $TRIES -ge 20 ] && exit 0
    sleep 0.25
done
trap 'umount "$MNT" 2>/dev/null; rmdir "$LOCK" 2>/dev/null' EXIT

mkdir -p "$MNT" "$IPC"
chown pi:pi "$IPC" 2>/dev/null

# Intenta montar primero en solo lectura; si no tiene FS valido, sale sin molestar
if ! mount -o ro,utf8 "$DEV" "$MNT" 2>/dev/null; then
    if ! mount -o ro "$DEV" "$MNT" 2>/dev/null; then
        exit 0
    fi
fi

# Bandera para que menu.py muestre "Importando..."
touch "$IPC/usb_importing"
chown pi:pi "$IPC/usb_importing" 2>/dev/null

# Si Mednafen esta corriendo, cerrarlo limpiamente (SIGTERM guarda estado con -autosave 1)
WAS_PLAYING=0
if [ -f "$PID_FILE" ]; then
    MPID=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$MPID" ] && kill -0 "$MPID" 2>/dev/null; then
        WAS_PLAYING=1
        kill -TERM "$MPID" 2>/dev/null
        i=0
        while kill -0 "$MPID" 2>/dev/null && [ $i -lt 50 ]; do
            sleep 0.1
            i=$((i + 1))
        done
    fi
fi

# Importacion con deduplicacion SHA-256
python3 /opt/console/import_roms.py "$MNT" /home/pi/roms "$IPC/usb_result.json" "$WAS_PLAYING"

# Desmontaje seguro inmediato para poder retirar la USB sin corromper datos
sync
umount "$MNT" 2>/dev/null

rm -f "$IPC/usb_importing"
touch "$IPC/usb_done"
chown pi:pi "$IPC/usb_done" 2>/dev/null

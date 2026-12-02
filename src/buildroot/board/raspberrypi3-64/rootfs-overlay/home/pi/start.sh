#!/bin/sh
export TERM=linux
export HOME=/home/pi
export SDL_VIDEODRIVER=kmsdrm
export SDL_AUDIODRIVER=alsa

clear
printf '\033[?25l\033[?1c'

while true; do
    python3 /opt/console/menu.py
    sleep 1
done

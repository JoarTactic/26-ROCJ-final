################################################################################
#
# mednafen
#
################################################################################

MEDNAFEN_VERSION = 1.32.1
MEDNAFEN_SOURCE = mednafen-$(MEDNAFEN_VERSION).tar.xz
MEDNAFEN_SITE = https://mednafen.github.io/releases/files
MEDNAFEN_LICENSE = GPL-2.0+
MEDNAFEN_LICENSE_FILES = COPYING

MEDNAFEN_DEPENDENCIES = host-pkgconf sdl2 alsa-lib flac zlib

# Fuerza a configure a usar sdl2-config del sysroot ARM64 y no el de tu PC
MEDNAFEN_CONF_ENV = \
	SDL2_CONFIG="$(STAGING_DIR)/usr/bin/sdl2-config" \
	ac_cv_path_SDL2_CONFIG="$(STAGING_DIR)/usr/bin/sdl2-config"

MEDNAFEN_CONF_OPTS = \
	--enable-alsa \
	--disable-jack \
	--disable-debugger \
	--enable-nes \
	--enable-sms \
	--enable-pce-fast \
	--enable-gba \
	--disable-apple2 \
	--disable-gb \
	--disable-lynx \
	--disable-md \
	--disable-ngp \
	--disable-pce \
	--disable-pcfx \
	--disable-psx \
	--disable-sasplay \
	--disable-snes \
	--disable-snes-faust \
	--disable-ss \
	--disable-ssfplay \
	--disable-vb \
	--disable-wswan


$(eval $(autotools-package))

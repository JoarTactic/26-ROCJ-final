# Consola de Videojuegos Retro sobre una Distribución Linux Embebida

**Asignatura:** Fundamentos de Sistemas Embebidos — Facultad de Ingeniería, UNAM  
**Autor:** Romero Cervantes Jorge Arturo  
**Licencia:** MIT (ver [LICENSE](LICENSE))

---

## Enlaces de Entregables

- **Video demostrativo (YouTube, >= 720p con audio):** https://youtu.be/RzBgtK28cUE
- **Repositorio público de código fuente y configuración (GitHub):** https://github.com/JoarTactic/26-ROCJ-final
- **Tutorial escrito completo (PDF):** [`doc/26-ROCJ-final.pdf`](doc/26-ROCJ-final.pdf)
- **Imagen precompilada lista para balenaEtcher (`sdcard.img.xz`):** [`img/sdcard.img.xz`](img/sdcard.img.xz)

---

## Descripción General del Proyecto

Este proyecto implementa una consola de videojuegos retro dedicada sobre una **Raspberry Pi 3 Model B**, ejecutando una distribución Linux mínima de 64 bits de propósito específico construida con **Buildroot 2025.02** (sin entorno de escritorio, sin X11/Wayland y sin sistemas preempaquetados de emulación).

Características principales:
- **Animación personalizada con audio al arranque**
- **Arranque directo a galería de títulos sin ventanas**
- **Mando USB HID propio basado en RP2040:** Raspberry Pi Pico + *JoyStick Shield* programado en MicroPython (`src/RP2040/main.py`)
- **Emulación multisistema de 8, 16 y 32 bits:** paquete personalizado de Buildroot para **Mednafen 1.32.1** (`NES`, `Sega Master System`, `Game Gear`, `PC Engine` y `Game Boy Advance`) con 7 ROMs precargadas sin comprimir.
- **Importación en caliente desde USB sin duplicados**

---

## Descarga del Repositorio

```bash
git clone https://github.com/JoarTactic/26-ROCJ-final.git ~/26-ROCJ-final
cd ~/26-ROCJ-final
```

---

## Compilación Automatizada de la Distribución (`sdcard.img`)

En un equipo con Linux Debian/Ubuntu (o WSL2 dentro de un directorio `ext4` nativo como `$HOME`, con al menos 20 GiB de espacio libre):

```bash
sudo apt update && sudo apt install -y git bc bison flex libssl-dev make gcc g++ patch perl cpio unzip rsync file wget python3
chmod +x src/build_distro.sh
./src/build_distro.sh
```

El script descarga automáticamente **Buildroot 2025.02**, registra el paquete personalizado de Mednafen 1.32.1, aplica el archivo `.config` de Buildroot, la configuración recortada del kernel `linux_defconfig` (sin incluir el código fuente base de Linux), los archivos de placa, el `rootfs-overlay`, los módulos en Python/shell, el video de arranque y las ROMs, generando la imagen compatible con balenaEtcher en:

```text
~/rpi3-console/buildroot-2025.02/output/images/sdcard.img
```

Graba `sdcard.img` (o directamente la imagen precompilada [`img/sdcard.img.xz`](img/sdcard.img.xz), sin necesidad de descomprimirla) en una tarjeta microSD (8 GB Clase 10 o superior) usando **balenaEtcher** o `dd`.

---

## Configuración del Mando RP2040

1. Instala **MicroPython v1.23 o superior** (probado en v1.29) en la Raspberry Pi Pico en modo `BOOTSEL`.
2. Instala el paquete `usb-device-hid` desde Thonny IDE o ejecutando `mpremote mip install usb-device-hid`.
3. Copia [`src/RP2040/main.py`](src/RP2040/main.py) en la raíz de la Pico con el nombre `main.py` y reinicia la tarjeta.


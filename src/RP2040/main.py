# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
from machine import Pin, ADC
import struct
import time
import usb.device
from usb.device.hid import HIDInterface

# Descriptor HID estándar: Gamepad con 2 ejes (-127..127) y 6 botones + 2 bits de relleno (3 bytes)
_GAMEPAD_REPORT_DESC = bytes((
    0x05, 0x01,  # Usage Page (Generic Desktop)
    0x09, 0x05,  # Usage (Game Pad)
    0xA1, 0x01,  # Collection (Application)
    0x05, 0x01,  #   Usage Page (Generic Desktop)
    0x09, 0x30,  #   Usage (X)
    0x09, 0x31,  #   Usage (Y)
    0x15, 0x81,  #   Logical Minimum (-127)
    0x25, 0x7F,  #   Logical Maximum (127)
    0x75, 0x08,  #   Report Size (8)
    0x95, 0x02,  #   Report Count (2)
    0x81, 0x02,  #   Input (Data, Var, Abs)
    0x05, 0x09,  #   Usage Page (Button)
    0x19, 0x01,  #   Usage Minimum (1)
    0x29, 0x06,  #   Usage Maximum (6)
    0x15, 0x00,  #   Logical Minimum (0)
    0x25, 0x01,  #   Logical Maximum (1)
    0x75, 0x01,  #   Report Size (1)
    0x95, 0x06,  #   Report Count (6)
    0x81, 0x02,  #   Input (Data, Var, Abs)
    0x75, 0x01,  #   Report Size (1)
    0x95, 0x02,  #   Report Count (2)
    0x81, 0x03,  #   Input (Const, Var, Abs) - 2 bits de relleno para completar 1 byte
    0xC0,        # End Collection
))


class GamepadInterface(HIDInterface):
    def __init__(self):
        super().__init__(
            _GAMEPAD_REPORT_DESC,
            protocol=0,
            interface_str="RP2040 Gamepad",
        )


# Pines de los 6 botones en orden fijo: A(0), B(1), C(2), D(3), E/START(4), F/SELECT(5)
PINES_BOTONES = (
    Pin(2, Pin.IN, Pin.PULL_UP),  # Bit 0: A (superior)
    Pin(3, Pin.IN, Pin.PULL_UP),  # Bit 1: B (derecho)
    Pin(4, Pin.IN, Pin.PULL_UP),  # Bit 2: C (inferior)
    Pin(5, Pin.IN, Pin.PULL_UP),  # Bit 3: D (izquierdo)
    Pin(6, Pin.IN, Pin.PULL_UP),  # Bit 4: E (central derecho - START)
    Pin(7, Pin.IN, Pin.PULL_UP),  # Bit 5: F (central izquierdo - SELECT)
)

time.sleep_ms(10)  # Pequeña espera para estabilizar resistencias PULL_UP

# Modo seguro para mantenimiento en Thonny: mantener E + F (Start + Select) al conectar el USB
if PINES_BOTONES[4].value() == 0 and PINES_BOTONES[5].value() == 0:
    print("Modo seguro activado (E+F presionados). Gamepad HID pausado.")
    raise SystemExit

# Ejes del joystick: A0 -> GP26, A1 -> GP27
eje_x = ADC(Pin(26))
eje_y = ADC(Pin(27))

# Valores fijos calibrados a partir de tus mediciones
CENTRO_X = 32040
CENTRO_Y = 33000
ZONA_MUERTA = 5000
HISTERESIS = 1200
DEBOUNCE_MS = 25


def leer_eje_hid(valor, centro, estado_actual, invertir=False):
    diff = valor - centro
    if invertir:
        diff = -diff

    if estado_actual == 0:
        if diff < -ZONA_MUERTA:
            return -127
        if diff > ZONA_MUERTA:
            return 127
    elif estado_actual == -127:
        if diff > -(ZONA_MUERTA - HISTERESIS):
            return 0
    elif estado_actual == 127:
        if diff < (ZONA_MUERTA - HISTERESIS):
            return 0
    return estado_actual


# Inicializar interfaz USB HID manteniendo el puerto serie REPL de Thonny (builtin_driver=True)
gamepad = GamepadInterface()
usb.device.get().init(gamepad, builtin_driver=True)

# Estados iniciales para antirebote y envío bajo demanda
estado_botones = [1] * len(PINES_BOTONES)  # 1 = suelto (PULL_UP), 0 = presionado
ultimo_cambio = [time.ticks_ms()] * len(PINES_BOTONES)
hid_x = 0
hid_y = 0
ultimo_reporte = b""

while True:
    ahora = time.ticks_ms()

    # 1. Leer 6 botones con antirebote y armar máscara de 6 bits
    mascara_botones = 0
    for i, pin in enumerate(PINES_BOTONES):
        lectura = pin.value()
        if lectura != estado_botones[i]:
            if time.ticks_diff(ahora, ultimo_cambio[i]) >= DEBOUNCE_MS:
                estado_botones[i] = lectura
                ultimo_cambio[i] = ahora
        if estado_botones[i] == 0:
            mascara_botones |= (1 << i)

    # 2. Leer joystick (Y invertido: ARRIBA=-127, ABAJO=+127)
    hid_x = leer_eje_hid(eje_x.read_u16(), CENTRO_X, hid_x, invertir=False)
    hid_y = leer_eje_hid(eje_y.read_u16(), CENTRO_Y, hid_y, invertir=True)

    # 3. Empaquetar y enviar solo cuando haya cambios y el host USB esté listo
    if gamepad.is_open():
        reporte = struct.pack("<bbB", hid_x, hid_y, mascara_botones)
        if reporte != ultimo_reporte:
            if gamepad.send_report(reporte):
                ultimo_reporte = reporte
    else:
        ultimo_reporte = b""

    time.sleep_ms(8)  # ~125 Hz de sondeo
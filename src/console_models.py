# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Configuracion, modelos de dominio y utilidades basicas para la consola retro."""

from __future__ import annotations

import curses
import json
import os
import struct
import time
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Iterable, Optional

# ---------------------------------------------------------------------------
# Identidad comercial de la consola (edita este nombre si deseas personalizarla)
# ---------------------------------------------------------------------------
CONSOLE_BRAND_NAME = "RETRO STATION"

# ---------------------------------------------------------------------------
# Rutas del sistema y archivos de sincronizacion con el importador USB
# ---------------------------------------------------------------------------
ROMS_DIRECTORY = "/home/pi/roms"
PREFERRED_JOYSTICK_PATH = "/dev/input/js0"
INPUT_DEVICES_DIRECTORY = "/dev/input"
JOYSTICK_DEVICE_NAME_PREFIX = "js"
EMULATOR_PROCESS_ID_FILE = "/tmp/mednafen.pid"

USB_SYNC_DIRECTORY = "/tmp/console_ipc"
USB_IMPORT_IN_PROGRESS_FILE = os.path.join(USB_SYNC_DIRECTORY, "usb_importing")
USB_IMPORT_COMPLETED_FILE = os.path.join(USB_SYNC_DIRECTORY, "usb_done")
USB_IMPORT_SUMMARY_FILE = os.path.join(USB_SYNC_DIRECTORY, "usb_result.json")

# ---------------------------------------------------------------------------
# Plataformas compatibles y nombres amigables para el jugador
# ---------------------------------------------------------------------------
SUPPORTED_PLATFORMS_BY_EXTENSION: dict[str, tuple[str, str]] = {
    ".nes": ("NES", "8-bit"),
    ".sms": ("SMS", "8-bit"),
    ".gg": ("GG", "8-bit"),
    ".pce": ("PCE", "16-bit"),
    ".sgx": ("PCE", "16-bit"),
    ".gba": ("GBA", "32-bit"),
}
AVAILABLE_SYSTEM_FILTERS: tuple[str, ...] = ("TODAS", "NES", "SMS", "GG", "PCE", "GBA")
ALL_SYSTEMS_FILTER = AVAILABLE_SYSTEM_FILTERS[0]

SYSTEM_DISPLAY_NAMES: dict[str, str] = {
    "TODAS": "Todas las consolas",
    "NES": "Nintendo (NES)",
    "SMS": "Master System",
    "GG": "Game Gear",
    "PCE": "PC Engine",
    "GBA": "Game Boy Advance",
}

# ---------------------------------------------------------------------------
# Protocolo binario de Linux para joysticks (/dev/input/js*) y temporizacion
# ---------------------------------------------------------------------------
JOYSTICK_BINARY_EVENT_FORMAT = "<IhBB"
JOYSTICK_BINARY_EVENT_SIZE = struct.calcsize(JOYSTICK_BINARY_EVENT_FORMAT)
JOYSTICK_BUTTON_EVENT_TYPE = 0x01
JOYSTICK_AXIS_EVENT_TYPE = 0x02
JOYSTICK_INITIAL_STATE_FLAG = 0x80

VERTICAL_AXIS_NUMBER = 1
JOYSTICK_AXIS_DEADZONE = 16000
DEVICE_RECONNECT_INTERVAL_SECONDS = 0.5
JOYSTICK_REPEAT_INITIAL_DELAY_SECONDS = 0.35
JOYSTICK_REPEAT_INTERVAL_SECONDS = 0.12

EXIT_COMBINATION_HOLD_SECONDS = 0.8
EMULATOR_MONITOR_INTERVAL_SECONDS = 0.05
EMULATOR_SHUTDOWN_TIMEOUT_SECONDS = 3.0
DISPLAY_RELEASE_DELAY_SECONDS = 0.3
MENU_REFRESH_INTERVAL_SECONDS = 0.03
USB_WAIT_REFRESH_INTERVAL_SECONDS = 0.1
USB_STATUS_DISPLAY_SECONDS = 3.5
RELOAD_STATUS_DISPLAY_SECONDS = 2.5

# ---------------------------------------------------------------------------
# Configuracion de terminal, interfaz y ejecucion de Mednafen
# ---------------------------------------------------------------------------
STANDARD_OUTPUT_DESCRIPTOR = 1
# Oculta el cursor tanto en terminales VT100 (?25l) como en el framebuffer de Linux (?1c)
CLEAR_AND_HIDE_CURSOR_ESCAPE_SEQUENCE = b"\033[2J\033[H\033[?25l\033[?1c"

GAME_LIST_FIRST_ROW = 4
FOOTER_RESERVED_ROWS = 5
MINIMUM_VISIBLE_GAME_ROWS = 1

CONFIRM_KEYBOARD_KEYS: tuple[int, ...] = (10, 13, curses.KEY_ENTER)
RELOAD_KEYBOARD_KEYS: tuple[int, ...] = (ord("r"), ord("R"))

MEDNAFEN_BASE_COMMAND: tuple[str, ...] = (
    "mednafen",
    "-video.driver", "softfb",
    "-video.fs", "1",
    "-sound.device", "sexyal-literal-default",
    "-autosave", "1",
)
MEDNAFEN_ENVIRONMENT_VARIABLES: dict[str, str] = {
    "HOME": "/home/pi",
    "SDL_VIDEODRIVER": "kmsdrm",
    "SDL_AUDIODRIVER": "alsa",
}


class GamepadButton(IntEnum):
    """Numeros fisicos de boton que reporta el control USB."""

    NEXT_SYSTEM = 1      # Boton B (derecho)
    PREVIOUS_SYSTEM = 3  # Boton D (izquierdo)
    START_CONFIRM = 4    # Boton E (Start)
    SELECT_RELOAD = 5    # Boton F (Select)


class NavigationAction(Enum):
    """Acciones de usuario independientes de si provienen del mando o del teclado."""

    MOVE_UP = "MOVE_UP"
    MOVE_DOWN = "MOVE_DOWN"
    PREVIOUS_SYSTEM = "PREVIOUS_SYSTEM"
    NEXT_SYSTEM = "NEXT_SYSTEM"
    CONFIRM = "CONFIRM"
    RELOAD_LIBRARY = "RELOAD_LIBRARY"


class ColorPairIdentifier(IntEnum):
    """Identificadores de combinaciones de color usadas en la interfaz."""

    HEADER_BANNER = 1
    HIGHLIGHTED_ITEM = 2
    ACCENT_TEXT = 3
    SECONDARY_TEXT = 4
    ALERT_BANNER = 5


BUTTON_TO_NAVIGATION_ACTION: dict[int, NavigationAction] = {
    GamepadButton.START_CONFIRM: NavigationAction.CONFIRM,
    GamepadButton.PREVIOUS_SYSTEM: NavigationAction.PREVIOUS_SYSTEM,
    GamepadButton.NEXT_SYSTEM: NavigationAction.NEXT_SYSTEM,
    GamepadButton.SELECT_RELOAD: NavigationAction.RELOAD_LIBRARY,
}


@dataclass(frozen=True)
class GameRom:
    """Representa un juego valido encontrado en la biblioteca local."""

    title: str
    file_path: str
    system_name: str
    architecture_bits: str

    def format_menu_line(self, is_selected: bool) -> str:
        selection_marker = " > " if is_selected else "   "
        return f"{selection_marker}[{self.system_name:3s} | {self.architecture_bits:6s}]  {self.title}"


@dataclass(frozen=True)
class JoystickHardwareEvent:
    """Evento individual leido del dispositivo /dev/input/js*."""

    value: int
    event_type: int
    control_number: int
    is_initial_state: bool

    @classmethod
    def decode_from_bytes(cls, event_bytes: bytes) -> JoystickHardwareEvent:
        _, value, raw_event_type, control_number = struct.unpack(
            JOYSTICK_BINARY_EVENT_FORMAT,
            event_bytes,
        )
        return cls(
            value=value,
            event_type=raw_event_type & ~JOYSTICK_INITIAL_STATE_FLAG,
            control_number=control_number,
            is_initial_state=bool(raw_event_type & JOYSTICK_INITIAL_STATE_FLAG),
        )


@dataclass(frozen=True)
class UsbImportSummary:
    """Resumen de resultados generado por el importador USB en segundo plano."""

    imported_count: int = 0
    duplicate_count: int = 0
    error_count: int = 0
    was_playing_game: bool = False
    imported_filenames: tuple[str, ...] = ()

    @classmethod
    def load_from_json_file(cls, file_path: str) -> UsbImportSummary:
        if not os.path.exists(file_path):
            return cls()
        try:
            with open(file_path, "r", encoding="utf-8") as summary_file:
                raw_data = json.load(summary_file)
        except (OSError, ValueError):
            return cls()

        return cls(
            imported_count=int(raw_data.get("imported", 0)),
            duplicate_count=int(raw_data.get("duplicates", 0)),
            error_count=int(raw_data.get("errors", 0)),
            was_playing_game=bool(raw_data.get("was_playing", False)),
            imported_filenames=tuple(raw_data.get("files", ())),
        )


@dataclass(frozen=True)
class ScreenColorPalette:
    """Estilos de texto preconfigurados para dibujar todas las pantallas."""

    header_banner: int
    highlighted_item: int
    accent_text: int
    secondary_text: int
    alert_banner: int

    @classmethod
    def create_default_palette(cls) -> ScreenColorPalette:
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(ColorPairIdentifier.HEADER_BANNER, curses.COLOR_BLACK, curses.COLOR_CYAN)
        curses.init_pair(ColorPairIdentifier.HIGHLIGHTED_ITEM, curses.COLOR_BLACK, curses.COLOR_YELLOW)
        curses.init_pair(ColorPairIdentifier.ACCENT_TEXT, curses.COLOR_GREEN, -1)
        curses.init_pair(ColorPairIdentifier.SECONDARY_TEXT, curses.COLOR_WHITE, -1)
        curses.init_pair(ColorPairIdentifier.ALERT_BANNER, curses.COLOR_WHITE, curses.COLOR_RED)

        return cls(
            header_banner=curses.color_pair(ColorPairIdentifier.HEADER_BANNER) | curses.A_BOLD,
            highlighted_item=curses.color_pair(ColorPairIdentifier.HIGHLIGHTED_ITEM) | curses.A_BOLD,
            accent_text=curses.color_pair(ColorPairIdentifier.ACCENT_TEXT) | curses.A_BOLD,
            secondary_text=curses.color_pair(ColorPairIdentifier.SECONDARY_TEXT),
            alert_banner=curses.color_pair(ColorPairIdentifier.ALERT_BANNER) | curses.A_BOLD,
        )


@dataclass
class GalleryState:
    """Estado actual de la galeria: biblioteca cargada, filtro, seleccion y aviso."""

    all_games: list[GameRom] = field(default_factory=list)
    active_filter_index: int = 0
    selected_game_index: int = 0
    first_visible_index: int = 0
    status_message: str = ""
    status_expiration_time: float = 0.0

    @property
    def active_system_filter(self) -> str:
        return AVAILABLE_SYSTEM_FILTERS[self.active_filter_index]

    @property
    def active_system_display_name(self) -> str:
        return SYSTEM_DISPLAY_NAMES.get(self.active_system_filter, self.active_system_filter)

    def games_matching_active_filter(self) -> list[GameRom]:
        if self.active_system_filter == ALL_SYSTEMS_FILTER:
            return self.all_games
        return [
            game for game in self.all_games if game.system_name == self.active_system_filter
        ]

    def reset_selection_to_top(self) -> None:
        self.selected_game_index = 0
        self.first_visible_index = 0

    def show_temporary_status(self, message: str, duration_seconds: float) -> None:
        self.status_message = message
        self.status_expiration_time = time.monotonic() + duration_seconds

    def clear_status_if_expired(self, current_time: float) -> None:
        if self.status_message and current_time > self.status_expiration_time:
            self.status_message = ""

    def keep_selection_within_visible_rows(self, total_games: int, visible_row_count: int) -> None:
        if total_games == 0:
            self.reset_selection_to_top()
            return

        last_valid_index = total_games - 1
        self.selected_game_index = max(0, min(self.selected_game_index, last_valid_index))

        if self.selected_game_index < self.first_visible_index:
            self.first_visible_index = self.selected_game_index
        elif self.selected_game_index >= self.first_visible_index + visible_row_count:
            self.first_visible_index = self.selected_game_index - visible_row_count + 1


@dataclass
class ExitCombinationTracker:
    """Detecta cuando Start (E) y Select (F) se mantienen presionados juntos."""

    is_start_pressed: bool = False
    is_select_pressed: bool = False
    hold_started_at: Optional[float] = None

    def reset(self) -> None:
        self.is_start_pressed = False
        self.is_select_pressed = False
        self.hold_started_at = None

    def update_from_events(self, events: Iterable[JoystickHardwareEvent]) -> None:
        for event in events:
            if event.event_type != JOYSTICK_BUTTON_EVENT_TYPE:
                continue
            if event.control_number == GamepadButton.START_CONFIRM:
                self.is_start_pressed = event.value == 1
            elif event.control_number == GamepadButton.SELECT_RELOAD:
                self.is_select_pressed = event.value == 1

    def has_reached_exit_threshold(self, current_time: float) -> bool:
        both_buttons_are_pressed = self.is_start_pressed and self.is_select_pressed
        if not both_buttons_are_pressed:
            self.hold_started_at = None
            return False

        if self.hold_started_at is None:
            self.hold_started_at = current_time
            return False

        elapsed_seconds = current_time - self.hold_started_at
        return elapsed_seconds >= EXIT_COMBINATION_HOLD_SECONDS


def format_game_count(count: int) -> str:
    """Devuelve el conteo en singular o plural para mensajes de interfaz."""
    unit = "juego" if count == 1 else "juegos"
    return f"{count} {unit}"


def delete_file_if_present(file_path: str) -> None:
    if not os.path.exists(file_path):
        return
    try:
        os.remove(file_path)
    except OSError:
        pass


def close_file_descriptor_safely(file_descriptor: Optional[int]) -> None:
    if file_descriptor is None:
        return
    try:
        os.close(file_descriptor)
    except OSError:
        pass


def clear_terminal_and_hide_cursor() -> None:
    """Limpia la pantalla de tty1 y oculta el cursor al entrar o salir de Mednafen."""
    try:
        os.write(STANDARD_OUTPUT_DESCRIPTOR, CLEAR_AND_HIDE_CURSOR_ESCAPE_SEQUENCE)
    except OSError:
        pass


def discover_local_games(roms_directory: str = ROMS_DIRECTORY) -> list[GameRom]:
    """Escanea la carpeta de ROMs y devuelve la lista ordenada de juegos compatibles."""
    if not os.path.isdir(roms_directory):
        return []

    discovered_games: list[GameRom] = []
    for filename in sorted(os.listdir(roms_directory), key=str.lower):
        full_path = os.path.join(roms_directory, filename)
        if not os.path.isfile(full_path):
            continue

        title, extension = os.path.splitext(filename)
        platform_details = SUPPORTED_PLATFORMS_BY_EXTENSION.get(extension.lower())
        if platform_details is None:
            continue

        system_name, architecture_bits = platform_details
        discovered_games.append(
            GameRom(
                title=title,
                file_path=full_path,
                system_name=system_name,
                architecture_bits=architecture_bits,
            )
        )

    return discovered_games

# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Ejecucion de Mednafen en pantalla completa y vigilancia del atajo Start + Select."""

from __future__ import annotations

import curses
import os
import subprocess
import time

from console_models import (
    DISPLAY_RELEASE_DELAY_SECONDS,
    EMULATOR_MONITOR_INTERVAL_SECONDS,
    EMULATOR_PROCESS_ID_FILE,
    EMULATOR_SHUTDOWN_TIMEOUT_SECONDS,
    MEDNAFEN_BASE_COMMAND,
    MEDNAFEN_ENVIRONMENT_VARIABLES,
    ExitCombinationTracker,
    GameRom,
    clear_terminal_and_hide_cursor,
    delete_file_if_present,
)
from gamepad_input import GamepadReader
from usb_import_coordinator import UsbImportCoordinator


def stop_process_gracefully(process: subprocess.Popen[bytes]) -> None:
    """Envia SIGTERM para activar el autoguardado (-autosave 1) antes de forzar el cierre."""
    process.terminate()
    try:
        process.wait(timeout=EMULATOR_SHUTDOWN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


class EmulatorSessionManager:
    """Lanza Mednafen en pantalla completa y administra el regreso limpio a la galeria."""

    def __init__(
        self,
        screen: curses.window,
        gamepad: GamepadReader,
        usb_coordinator: UsbImportCoordinator,
    ) -> None:
        self._screen = screen
        self._gamepad = gamepad
        self._usb_coordinator = usb_coordinator

    def play_game(self, game: GameRom) -> bool:
        """Inicia la ROM; devuelve True si la sesion termino por una importacion USB."""
        while True:
            self._run_single_emulation_session(game.file_path)
            if not self._usb_coordinator.has_pending_import_event():
                return False

            user_chose_to_resume = self._usb_coordinator.handle_import_event(
                can_resume_interrupted_game=True
            )
            if not user_chose_to_resume:
                return True

    def _run_single_emulation_session(self, rom_file_path: str) -> None:
        self._release_screen_and_gamepad()
        try:
            self._start_emulator_and_wait(rom_file_path)
        finally:
            self._restore_gallery_screen()

    def _release_screen_and_gamepad(self) -> None:
        self._gamepad.disconnect()
        curses.endwin()
        clear_terminal_and_hide_cursor()

    def _restore_gallery_screen(self) -> None:
        clear_terminal_and_hide_cursor()
        # Espera breve para que KMS/DRM libere la pantalla antes de redibujar curses
        time.sleep(DISPLAY_RELEASE_DELAY_SECONDS)
        self._screen.clear()
        curses.curs_set(0)
        curses.flushinp()
        self._screen.refresh()

    def _start_emulator_and_wait(self, rom_file_path: str) -> None:
        emulator_environment = os.environ.copy()
        emulator_environment.update(MEDNAFEN_ENVIRONMENT_VARIABLES)
        command = [*MEDNAFEN_BASE_COMMAND, rom_file_path]

        try:
            emulator_process = subprocess.Popen(
                command,
                env=emulator_environment,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._save_running_process_id(emulator_process.pid)
            self._wait_until_emulator_exits_or_shortcut_held(emulator_process)
        finally:
            delete_file_if_present(EMULATOR_PROCESS_ID_FILE)

    @staticmethod
    def _save_running_process_id(process_id: int) -> None:
        with open(EMULATOR_PROCESS_ID_FILE, "w", encoding="utf-8") as process_id_file:
            process_id_file.write(str(process_id))

    @staticmethod
    def _wait_until_emulator_exits_or_shortcut_held(
        emulator_process: subprocess.Popen[bytes],
    ) -> None:
        """Espera a Mednafen y lo cierra limpiamente si se mantiene E + F por 0.8s."""
        background_gamepad = GamepadReader()
        exit_combination_tracker = ExitCombinationTracker()

        try:
            while emulator_process.poll() is None:
                hardware_events = background_gamepad.read_pending_hardware_events()
                if not background_gamepad.is_connected:
                    exit_combination_tracker.reset()
                else:
                    exit_combination_tracker.update_from_events(hardware_events)

                if exit_combination_tracker.has_reached_exit_threshold(time.monotonic()):
                    stop_process_gracefully(emulator_process)
                    return

                time.sleep(EMULATOR_MONITOR_INTERVAL_SECONDS)
        finally:
            background_gamepad.disconnect()

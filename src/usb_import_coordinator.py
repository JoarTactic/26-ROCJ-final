# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Coordinacion con el servicio udev que importa juegos desde memorias USB."""

from __future__ import annotations

import curses
import os
import time

from console_models import (
    MENU_REFRESH_INTERVAL_SECONDS,
    USB_IMPORT_COMPLETED_FILE,
    USB_IMPORT_IN_PROGRESS_FILE,
    USB_IMPORT_SUMMARY_FILE,
    USB_WAIT_REFRESH_INTERVAL_SECONDS,
    NavigationAction,
    UsbImportSummary,
    delete_file_if_present,
)
from gamepad_input import GamepadReader, read_keyboard_navigation_actions
from screen_renderer import ConsoleScreenRenderer


class UsbImportCoordinator:
    """Espera el fin de la copia USB, lee el resumen y pregunta al usuario como continuar."""

    def __init__(
        self,
        screen: curses.window,
        renderer: ConsoleScreenRenderer,
        gamepad: GamepadReader,
    ) -> None:
        self._screen = screen
        self._renderer = renderer
        self._gamepad = gamepad

    @staticmethod
    def has_pending_import_event() -> bool:
        return (
            os.path.exists(USB_IMPORT_IN_PROGRESS_FILE)
            or os.path.exists(USB_IMPORT_COMPLETED_FILE)
        )

    def handle_import_event(self, can_resume_interrupted_game: bool) -> bool:
        """Muestra progreso y resumen USB; devuelve True si el usuario elige continuar jugando."""
        self._wait_until_background_import_finishes()
        summary = self._read_and_clear_import_summary()
        return self._ask_user_next_step(summary, can_resume_interrupted_game)

    def _wait_until_background_import_finishes(self) -> None:
        while (
            os.path.exists(USB_IMPORT_IN_PROGRESS_FILE)
            and not os.path.exists(USB_IMPORT_COMPLETED_FILE)
        ):
            self._renderer.draw_usb_import_in_progress()
            time.sleep(USB_WAIT_REFRESH_INTERVAL_SECONDS)

    @staticmethod
    def _read_and_clear_import_summary() -> UsbImportSummary:
        summary = UsbImportSummary.load_from_json_file(USB_IMPORT_SUMMARY_FILE)
        delete_file_if_present(USB_IMPORT_SUMMARY_FILE)
        delete_file_if_present(USB_IMPORT_COMPLETED_FILE)
        return summary

    def _ask_user_next_step(
        self,
        summary: UsbImportSummary,
        can_resume_interrupted_game: bool,
    ) -> bool:
        choice_labels = (
            (
                "Continuar mi partida (seguir exactamente donde me quede)",
                "Ir a la biblioteca de juegos (ver los titulos disponibles)",
            )
            if can_resume_interrupted_game
            else ("Volver a la biblioteca de juegos",)
        )
        selected_choice_index = 0

        self._gamepad.discard_pending_events()
        curses.flushinp()

        while True:
            self._renderer.draw_usb_import_summary(
                summary=summary,
                choice_labels=choice_labels,
                selected_choice_index=selected_choice_index,
                can_resume_interrupted_game=can_resume_interrupted_game,
            )
            actions = self._collect_dialog_actions()

            for action in actions:
                if action == NavigationAction.MOVE_UP and len(choice_labels) > 1:
                    selected_choice_index = (selected_choice_index - 1) % len(choice_labels)
                elif action == NavigationAction.MOVE_DOWN and len(choice_labels) > 1:
                    selected_choice_index = (selected_choice_index + 1) % len(choice_labels)
                elif action == NavigationAction.CONFIRM:
                    chose_resume = selected_choice_index == 0
                    return can_resume_interrupted_game and chose_resume

            time.sleep(MENU_REFRESH_INTERVAL_SECONDS)

    def _collect_dialog_actions(self) -> list[NavigationAction]:
        actions = self._gamepad.read_navigation_actions()
        actions.extend(read_keyboard_navigation_actions(self._screen, allow_gallery_shortcuts=False))
        return actions

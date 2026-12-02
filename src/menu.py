#!/usr/bin/env python3
# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Punto de entrada y controlador principal de la biblioteca de juegos."""

from __future__ import annotations

import curses
import time

from console_models import (
    AVAILABLE_SYSTEM_FILTERS,
    MENU_REFRESH_INTERVAL_SECONDS,
    RELOAD_STATUS_DISPLAY_SECONDS,
    USB_STATUS_DISPLAY_SECONDS,
    GalleryState,
    GameRom,
    NavigationAction,
    ScreenColorPalette,
    discover_local_games,
    format_game_count,
)
from emulator_session import EmulatorSessionManager
from gamepad_input import GamepadReader, read_keyboard_navigation_actions
from screen_renderer import ConsoleScreenRenderer
from usb_import_coordinator import UsbImportCoordinator


class RetroConsoleMenuApplication:
    """Orquesta el ciclo de vida completo de la biblioteca de juegos."""

    def __init__(self, screen: curses.window) -> None:
        self._screen = screen
        self._configure_terminal_mode()
        self._palette = ScreenColorPalette.create_default_palette()
        self._gamepad = GamepadReader()
        self._renderer = ConsoleScreenRenderer(screen, self._palette)
        self._usb_coordinator = UsbImportCoordinator(screen, self._renderer, self._gamepad)
        self._emulator = EmulatorSessionManager(screen, self._gamepad, self._usb_coordinator)
        self._state = GalleryState(all_games=discover_local_games())

    def _configure_terminal_mode(self) -> None:
        curses.curs_set(0)
        self._screen.nodelay(True)
        self._screen.keypad(True)

    def run_forever(self) -> None:
        try:
            while True:
                self._run_single_cycle()
                time.sleep(MENU_REFRESH_INTERVAL_SECONDS)
        finally:
            self._gamepad.disconnect()

    def _run_single_cycle(self) -> None:
        self._state.clear_status_if_expired(time.monotonic())
        self._handle_usb_import_if_pending()

        visible_games = self._state.games_matching_active_filter()
        self._state.keep_selection_within_visible_rows(
            total_games=len(visible_games),
            visible_row_count=self._renderer.count_visible_game_rows(),
        )
        self._renderer.draw_game_gallery(visible_games, self._state, self._gamepad.is_connected)

        for action in self._collect_gallery_actions():
            launched_game = self._apply_navigation_action(action, visible_games)
            if launched_game:
                break

    def _handle_usb_import_if_pending(self) -> None:
        if not self._usb_coordinator.has_pending_import_event():
            return

        self._usb_coordinator.handle_import_event(can_resume_interrupted_game=False)
        self._reload_game_library(
            status_prefix=" Biblioteca actualizada:",
            duration_seconds=USB_STATUS_DISPLAY_SECONDS,
        )

    def _collect_gallery_actions(self) -> list[NavigationAction]:
        actions = self._gamepad.read_navigation_actions()
        actions.extend(read_keyboard_navigation_actions(self._screen, allow_gallery_shortcuts=True))
        return actions

    def _apply_navigation_action(
        self,
        action: NavigationAction,
        visible_games: list[GameRom],
    ) -> bool:
        if action == NavigationAction.MOVE_UP and visible_games:
            self._move_selection(step=-1, total_games=len(visible_games))
        elif action == NavigationAction.MOVE_DOWN and visible_games:
            self._move_selection(step=1, total_games=len(visible_games))
        elif action == NavigationAction.PREVIOUS_SYSTEM:
            self._change_system_filter(step=-1)
        elif action == NavigationAction.NEXT_SYSTEM:
            self._change_system_filter(step=1)
        elif action == NavigationAction.RELOAD_LIBRARY:
            self._reload_game_library(
                status_prefix=" Lista actualizada:",
                duration_seconds=RELOAD_STATUS_DISPLAY_SECONDS,
            )
        elif action == NavigationAction.CONFIRM and visible_games:
            selected_game = visible_games[self._state.selected_game_index]
            self._launch_selected_game(selected_game)
            return True

        return False

    def _move_selection(self, step: int, total_games: int) -> None:
        self._state.selected_game_index = (self._state.selected_game_index + step) % total_games

    def _change_system_filter(self, step: int) -> None:
        total_filters = len(AVAILABLE_SYSTEM_FILTERS)
        self._state.active_filter_index = (self._state.active_filter_index + step) % total_filters
        self._state.reset_selection_to_top()

    def _reload_game_library(self, status_prefix: str, duration_seconds: float) -> None:
        self._state.all_games = discover_local_games()
        self._state.reset_selection_to_top()
        count_label = format_game_count(len(self._state.all_games))
        self._state.show_temporary_status(
            message=f"{status_prefix} {count_label} disponibles.",
            duration_seconds=duration_seconds,
        )

    def _launch_selected_game(self, game: GameRom) -> None:
        library_was_updated_by_usb = self._emulator.play_game(game)
        self._state.all_games = discover_local_games()
        if library_was_updated_by_usb:
            count_label = format_game_count(len(self._state.all_games))
            self._state.show_temporary_status(
                message=f" Biblioteca actualizada: {count_label} disponibles.",
                duration_seconds=USB_STATUS_DISPLAY_SECONDS,
            )


def run_menu(screen: curses.window) -> None:
    RetroConsoleMenuApplication(screen).run_forever()


if __name__ == "__main__":
    try:
        curses.wrapper(run_menu)
    except KeyboardInterrupt:
        pass

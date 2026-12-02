# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Renderizado en curses de la biblioteca de juegos y pantallas guiadas de USB."""

from __future__ import annotations

import curses
from typing import Iterable

from console_models import (
    CONSOLE_BRAND_NAME,
    FOOTER_RESERVED_ROWS,
    GAME_LIST_FIRST_ROW,
    MINIMUM_VISIBLE_GAME_ROWS,
    GalleryState,
    GameRom,
    ScreenColorPalette,
    UsbImportSummary,
    format_game_count,
)


def write_clipped_text(
    screen: curses.window,
    row: int,
    column: int,
    text: str,
    maximum_width: int,
    text_style: int = 0,
) -> None:
    """Escribe texto recortado a los bordes de la pantalla sin provocar errores de curses."""
    screen_height, screen_width = screen.getmaxyx()
    is_outside_bounds = (
        row < 0 or row >= screen_height or column >= screen_width or maximum_width <= 0
    )
    if is_outside_bounds:
        return

    available_characters = min(maximum_width, screen_width - column - 1)
    if available_characters <= 0:
        return

    try:
        screen.addnstr(row, column, text, available_characters, text_style)
    except curses.error:
        pass


def write_full_width_banner(screen: curses.window, title: str, text_style: int) -> None:
    """Dibuja una barra superior de ancho completo con el titulo centrado."""
    _, screen_width = screen.getmaxyx()
    usable_width = max(0, screen_width - 1)
    centered_banner = title.center(usable_width)
    write_clipped_text(screen, 0, 0, centered_banner, screen_width, text_style)


def write_horizontal_divider(screen: curses.window, row: int, text_style: int) -> None:
    _, screen_width = screen.getmaxyx()
    divider_line = "-" * max(0, screen_width - 1)
    write_clipped_text(screen, row, 0, divider_line, screen_width, text_style)


class ConsoleScreenRenderer:
    """Dibuja la biblioteca principal y las pantallas informativas de importacion USB."""

    def __init__(self, screen: curses.window, palette: ScreenColorPalette) -> None:
        self._screen = screen
        self._palette = palette

    def count_visible_game_rows(self) -> int:
        screen_height, _ = self._screen.getmaxyx()
        available_rows = (screen_height - FOOTER_RESERVED_ROWS) - GAME_LIST_FIRST_ROW
        return max(MINIMUM_VISIBLE_GAME_ROWS, available_rows)

    def draw_game_gallery(
        self,
        visible_games: list[GameRom],
        state: GalleryState,
        is_gamepad_connected: bool,
    ) -> None:
        self._screen.erase()
        screen_height, screen_width = self._screen.getmaxyx()

        banner_title = f"{CONSOLE_BRAND_NAME}  |  BIBLIOTECA DE JUEGOS"
        write_full_width_banner(self._screen, banner_title, self._palette.header_banner)

        self._draw_gallery_guidance_line(is_gamepad_connected, screen_width)
        self._draw_gallery_status_bar(
            game_count=len(visible_games),
            system_display_name=state.active_system_display_name,
            is_gamepad_connected=is_gamepad_connected,
            screen_width=screen_width,
        )
        self._draw_game_list(visible_games, state, screen_width)
        self._draw_gallery_footer(state.status_message, screen_height, screen_width)

        self._screen.refresh()

    def draw_usb_import_in_progress(self) -> None:
        self._screen.erase()
        screen_height, screen_width = self._screen.getmaxyx()

        write_full_width_banner(
            self._screen,
            f"{CONSOLE_BRAND_NAME}  |  AGREGANDO JUEGOS DESDE USB",
            self._palette.header_banner,
        )

        center_row = max(4, screen_height // 2 - 3)
        self._draw_centered_line(
            center_row,
            "Buscando y copiando juegos nuevos a tu consola...",
            screen_width,
            self._palette.accent_text,
        )
        self._draw_centered_line(
            center_row + 2,
            "Los juegos que ya tienes instalados se omiten automaticamente.",
            screen_width,
            self._palette.secondary_text,
        )
        self._draw_centered_line(
            center_row + 4,
            " POR FAVOR ESPERA: NO DESCONECTES LA MEMORIA USB TODAVIA ",
            screen_width,
            self._palette.alert_banner,
        )
        self._screen.refresh()

    def draw_usb_import_summary(
        self,
        summary: UsbImportSummary,
        choice_labels: Iterable[str],
        selected_choice_index: int,
        can_resume_interrupted_game: bool,
    ) -> None:
        self._screen.erase()
        screen_height, screen_width = self._screen.getmaxyx()

        write_full_width_banner(
            self._screen,
            f"{CONSOLE_BRAND_NAME}  |  BIBLIOTECA ACTUALIZADA",
            self._palette.header_banner,
        )
        next_section_row = self._draw_usb_summary_counters(summary, screen_width)

        prompt_message = (
            "Tu partida se guardo automaticamente. Elige que deseas hacer:"
            if can_resume_interrupted_game
            else "Tu biblioteca esta lista. Presiona [E] Start para continuar:"
        )
        prompt_row = min(screen_height - 7, next_section_row)
        self._draw_usb_choice_section(
            prompt_message=prompt_message,
            choice_labels=choice_labels,
            selected_choice_index=selected_choice_index,
            section_row=prompt_row,
            screen_width=screen_width,
        )

        self._draw_usb_dialog_footer(
            has_multiple_choices=can_resume_interrupted_game,
            screen_height=screen_height,
            screen_width=screen_width,
        )
        self._screen.refresh()

    def _draw_gallery_guidance_line(
        self,
        is_gamepad_connected: bool,
        screen_width: int,
    ) -> None:
        if is_gamepad_connected:
            guidance = " Elige un juego de la lista y presiona [E] Start para comenzar."
            style = self._palette.secondary_text
        else:
            guidance = " AVISO: Conecta el control USB a la consola para navegar y jugar."
            style = self._palette.alert_banner

        write_clipped_text(self._screen, 1, 0, guidance, screen_width, style)

    def _draw_gallery_status_bar(
        self,
        game_count: int,
        system_display_name: str,
        is_gamepad_connected: bool,
        screen_width: int,
    ) -> None:
        count_label = format_game_count(game_count)
        left_info = f" Viendo: {system_display_name} ({count_label})"
        controller_status = "Control: Listo" if is_gamepad_connected else "Control: Desconectado"

        write_clipped_text(self._screen, 2, 0, left_info, screen_width, self._palette.accent_text)

        right_column = screen_width - len(controller_status) - 2
        if right_column > len(left_info) + 2:
            status_style = (
                self._palette.accent_text if is_gamepad_connected else self._palette.alert_banner
            )
            write_clipped_text(
                self._screen,
                2,
                right_column,
                f" {controller_status} ",
                len(controller_status) + 2,
                status_style,
            )

        write_horizontal_divider(self._screen, 3, self._palette.secondary_text)

    def _draw_centered_line(
        self,
        row: int,
        message: str,
        screen_width: int,
        text_style: int = 0,
    ) -> None:
        start_column = max(1, (screen_width - len(message)) // 2)
        write_clipped_text(self._screen, row, start_column, message, screen_width - 2, text_style)

    def _draw_usb_summary_counters(self, summary: UsbImportSummary, screen_width: int) -> int:
        current_row = 2
        content_width = screen_width - 4

        write_clipped_text(
            self._screen,
            current_row,
            2,
            "Se termino de revisar tu memoria USB:",
            content_width,
            self._palette.secondary_text,
        )
        write_clipped_text(
            self._screen,
            current_row + 2,
            2,
            f"Juegos nuevos agregados:   {summary.imported_count}",
            content_width,
            self._palette.accent_text,
        )
        write_clipped_text(
            self._screen,
            current_row + 3,
            2,
            f"Juegos repetidos omitidos: {summary.duplicate_count}",
            content_width,
        )
        if summary.error_count > 0:
            write_clipped_text(
                self._screen,
                current_row + 4,
                2,
                f"Archivos con error:        {summary.error_count}",
                content_width,
                self._palette.highlighted_item,
            )
            current_row += 1

        write_clipped_text(
            self._screen,
            current_row + 5,
            2,
            "Ya puedes retirar tu memoria USB con total seguridad.",
            content_width,
            self._palette.accent_text,
        )
        return current_row + 7

    def _draw_usb_choice_section(
        self,
        prompt_message: str,
        choice_labels: Iterable[str],
        selected_choice_index: int,
        section_row: int,
        screen_width: int,
    ) -> None:
        write_horizontal_divider(self._screen, section_row, self._palette.secondary_text)
        content_width = screen_width - 4
        write_clipped_text(
            self._screen,
            section_row + 1,
            2,
            prompt_message,
            content_width,
            self._palette.secondary_text,
        )

        options_first_row = section_row + 3
        for choice_index, label in enumerate(choice_labels):
            is_selected = choice_index == selected_choice_index
            marker = " > " if is_selected else "   "
            self._draw_selectable_row(
                row=options_first_row + choice_index,
                column=2,
                line=f"{marker}{label}",
                maximum_width=content_width,
                is_selected=is_selected,
            )

    def _draw_usb_dialog_footer(
        self,
        has_multiple_choices: bool,
        screen_height: int,
        screen_width: int,
    ) -> None:
        write_horizontal_divider(self._screen, screen_height - 2, self._palette.secondary_text)
        hint = (
            " [Palanca Arriba/Abajo] Elegir opcion  |  [E] Start: Confirmar"
            if has_multiple_choices
            else " Presiona [E] Start para volver a la biblioteca de juegos"
        )
        write_clipped_text(
            self._screen,
            screen_height - 1,
            0,
            hint,
            screen_width,
            self._palette.secondary_text,
        )

    def _draw_game_list(
        self,
        visible_games: list[GameRom],
        state: GalleryState,
        screen_width: int,
    ) -> None:
        if not visible_games:
            self._draw_empty_gallery_notice(state.active_system_display_name, screen_width)
            return

        visible_row_count = self.count_visible_game_rows()
        row_width = screen_width - 2

        for row_offset in range(visible_row_count):
            game_index = state.first_visible_index + row_offset
            if game_index >= len(visible_games):
                break

            is_selected = game_index == state.selected_game_index
            formatted_line = visible_games[game_index].format_menu_line(is_selected)
            self._draw_selectable_row(
                row=GAME_LIST_FIRST_ROW + row_offset,
                column=1,
                line=formatted_line,
                maximum_width=row_width,
                is_selected=is_selected,
            )

    def _draw_empty_gallery_notice(self, system_display_name: str, screen_width: int) -> None:
        content_width = screen_width - 4
        write_clipped_text(
            self._screen,
            GAME_LIST_FIRST_ROW + 1,
            2,
            f"No hay juegos instalados para {system_display_name}.",
            content_width,
            self._palette.highlighted_item,
        )
        write_clipped_text(
            self._screen,
            GAME_LIST_FIRST_ROW + 3,
            2,
            "- Pulsa [D] o [B] para cambiar a otra consola.",
            content_width,
            self._palette.secondary_text,
        )
        write_clipped_text(
            self._screen,
            GAME_LIST_FIRST_ROW + 4,
            2,
            "- Conecta una memoria USB para copiar juegos nuevos.",
            content_width,
            self._palette.secondary_text,
        )

    def _draw_selectable_row(
        self,
        row: int,
        column: int,
        line: str,
        maximum_width: int,
        is_selected: bool,
    ) -> None:
        if is_selected:
            padded_line = line.ljust(max(0, maximum_width))
            write_clipped_text(
                self._screen,
                row,
                column,
                padded_line,
                maximum_width,
                self._palette.highlighted_item,
            )
            return

        write_clipped_text(self._screen, row, column, line, maximum_width)

    def _draw_gallery_footer(
        self,
        status_message: str,
        screen_height: int,
        screen_width: int,
    ) -> None:
        write_horizontal_divider(self._screen, screen_height - 5, self._palette.secondary_text)

        if status_message:
            write_clipped_text(
                self._screen,
                screen_height - 4,
                1,
                status_message,
                screen_width - 2,
                self._palette.accent_text,
            )
        else:
            usb_tip = " Consejo: Conecta una memoria USB en cualquier momento para agregar juegos."
            write_clipped_text(
                self._screen,
                screen_height - 4,
                0,
                usb_tip,
                screen_width,
                self._palette.accent_text,
            )

        write_clipped_text(
            self._screen,
            screen_height - 3,
            0,
            " [Palanca Arriba/Abajo] Elegir juego  |  [E] Start: Iniciar juego",
            screen_width,
            self._palette.secondary_text,
        )
        write_clipped_text(
            self._screen,
            screen_height - 2,
            0,
            " [D / B] Cambiar consola              |  [F] Select: Actualizar lista",
            screen_width,
            self._palette.secondary_text,
        )
        write_clipped_text(
            self._screen,
            screen_height - 1,
            0,
            " Mientras juegas: manten [E + F] 1 segundo para regresar a este menu",
            screen_width,
            self._palette.secondary_text,
        )

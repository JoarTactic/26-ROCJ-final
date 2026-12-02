# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
"""Lectura no bloqueante del mando RP2040 (/dev/input/js*) y teclado de respaldo."""

from __future__ import annotations

import curses
import os
import time
from typing import Optional

from console_models import (
    BUTTON_TO_NAVIGATION_ACTION,
    CONFIRM_KEYBOARD_KEYS,
    DEVICE_RECONNECT_INTERVAL_SECONDS,
    INPUT_DEVICES_DIRECTORY,
    JOYSTICK_AXIS_DEADZONE,
    JOYSTICK_AXIS_EVENT_TYPE,
    JOYSTICK_BINARY_EVENT_SIZE,
    JOYSTICK_BUTTON_EVENT_TYPE,
    JOYSTICK_DEVICE_NAME_PREFIX,
    JOYSTICK_REPEAT_INITIAL_DELAY_SECONDS,
    JOYSTICK_REPEAT_INTERVAL_SECONDS,
    PREFERRED_JOYSTICK_PATH,
    RELOAD_KEYBOARD_KEYS,
    VERTICAL_AXIS_NUMBER,
    JoystickHardwareEvent,
    NavigationAction,
    close_file_descriptor_safely,
)


def find_connected_joystick_path(preferred_path: str = PREFERRED_JOYSTICK_PATH) -> Optional[str]:
    """Localiza el primer dispositivo joystick disponible priorizando /dev/input/js0."""
    if os.path.exists(preferred_path):
        return preferred_path

    try:
        joystick_names = sorted(
            device_name
            for device_name in os.listdir(INPUT_DEVICES_DIRECTORY)
            if device_name.startswith(JOYSTICK_DEVICE_NAME_PREFIX)
        )
    except OSError:
        return None

    if not joystick_names:
        return None
    return os.path.join(INPUT_DEVICES_DIRECTORY, joystick_names[0])


def convert_axis_value_to_direction(axis_value: int) -> int:
    if axis_value < -JOYSTICK_AXIS_DEADZONE:
        return -1
    if axis_value > JOYSTICK_AXIS_DEADZONE:
        return 1
    return 0


class GamepadReader:
    """Administra la conexion no bloqueante y la lectura de acciones del mando."""

    def __init__(self, preferred_device_path: str = PREFERRED_JOYSTICK_PATH) -> None:
        self._preferred_device_path = preferred_device_path
        self._device_file_descriptor: Optional[int] = None
        self._held_vertical_direction = 0
        self._next_repeat_time = 0.0
        self._last_reconnect_attempt_time = 0.0

    @property
    def is_connected(self) -> bool:
        return self._device_file_descriptor is not None

    def disconnect(self) -> None:
        close_file_descriptor_safely(self._device_file_descriptor)
        self._device_file_descriptor = None
        self._held_vertical_direction = 0

    def connect_if_available(self) -> bool:
        if self._device_file_descriptor is not None:
            return True

        current_time = time.monotonic()
        seconds_since_last_attempt = current_time - self._last_reconnect_attempt_time
        if seconds_since_last_attempt < DEVICE_RECONNECT_INTERVAL_SECONDS:
            return False

        self._last_reconnect_attempt_time = current_time
        device_path = find_connected_joystick_path(self._preferred_device_path)
        if device_path is None:
            return False

        try:
            self._device_file_descriptor = os.open(device_path, os.O_RDONLY | os.O_NONBLOCK)
            return True
        except OSError:
            self._device_file_descriptor = None
            return False

    def read_pending_hardware_events(self) -> list[JoystickHardwareEvent]:
        """Lee todos los eventos disponibles; desconecta el mando si ocurre un error."""
        if not self.connect_if_available() or self._device_file_descriptor is None:
            return []

        pending_events: list[JoystickHardwareEvent] = []
        try:
            while True:
                event_bytes = os.read(self._device_file_descriptor, JOYSTICK_BINARY_EVENT_SIZE)
                if len(event_bytes) < JOYSTICK_BINARY_EVENT_SIZE:
                    break
                pending_events.append(JoystickHardwareEvent.decode_from_bytes(event_bytes))
        except BlockingIOError:
            pass
        except OSError:
            self.disconnect()

        return pending_events

    def discard_pending_events(self) -> None:
        self.read_pending_hardware_events()
        self._held_vertical_direction = 0

    def read_navigation_actions(self) -> list[NavigationAction]:
        """Convierte los eventos del mando en acciones del menu con repeticion suave."""
        hardware_events = self.read_pending_hardware_events()
        if not self.is_connected:
            return []

        current_time = time.monotonic()
        navigation_actions: list[NavigationAction] = []

        for event in hardware_events:
            if event.is_initial_state:
                continue
            translated_action = self._translate_hardware_event(event, current_time)
            if translated_action is not None:
                navigation_actions.append(translated_action)

        repeated_action = self._generate_held_axis_repeat_action(current_time)
        if repeated_action is not None:
            navigation_actions.append(repeated_action)

        return navigation_actions

    def _translate_hardware_event(
        self,
        event: JoystickHardwareEvent,
        current_time: float,
    ) -> Optional[NavigationAction]:
        is_button_press = event.event_type == JOYSTICK_BUTTON_EVENT_TYPE and event.value == 1
        if is_button_press:
            return BUTTON_TO_NAVIGATION_ACTION.get(event.control_number)

        is_vertical_axis = (
            event.event_type == JOYSTICK_AXIS_EVENT_TYPE
            and event.control_number == VERTICAL_AXIS_NUMBER
        )
        if is_vertical_axis:
            return self._update_vertical_axis_direction(event.value, current_time)

        return None

    def _update_vertical_axis_direction(
        self,
        axis_value: int,
        current_time: float,
    ) -> Optional[NavigationAction]:
        new_direction = convert_axis_value_to_direction(axis_value)
        if new_direction == self._held_vertical_direction:
            return None

        self._held_vertical_direction = new_direction
        if new_direction == 0:
            return None

        self._next_repeat_time = current_time + JOYSTICK_REPEAT_INITIAL_DELAY_SECONDS
        return NavigationAction.MOVE_UP if new_direction < 0 else NavigationAction.MOVE_DOWN

    def _generate_held_axis_repeat_action(self, current_time: float) -> Optional[NavigationAction]:
        if self._held_vertical_direction == 0 or current_time < self._next_repeat_time:
            return None

        self._next_repeat_time = current_time + JOYSTICK_REPEAT_INTERVAL_SECONDS
        if self._held_vertical_direction < 0:
            return NavigationAction.MOVE_UP
        return NavigationAction.MOVE_DOWN


def read_keyboard_navigation_actions(
    screen: curses.window,
    allow_gallery_shortcuts: bool = True,
) -> list[NavigationAction]:
    """Lee una tecla del teclado USB (respaldo de pruebas) y la convierte en accion."""
    pressed_key = screen.getch()
    if pressed_key == curses.ERR:
        return []
    if pressed_key == curses.KEY_UP:
        return [NavigationAction.MOVE_UP]
    if pressed_key == curses.KEY_DOWN:
        return [NavigationAction.MOVE_DOWN]
    if pressed_key in CONFIRM_KEYBOARD_KEYS:
        return [NavigationAction.CONFIRM]

    if not allow_gallery_shortcuts:
        return []

    if pressed_key == curses.KEY_LEFT:
        return [NavigationAction.PREVIOUS_SYSTEM]
    if pressed_key == curses.KEY_RIGHT:
        return [NavigationAction.NEXT_SYSTEM]
    if pressed_key in RELOAD_KEYBOARD_KEYS:
        return [NavigationAction.RELOAD_LIBRARY]
    return []

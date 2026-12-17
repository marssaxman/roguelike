from __future__ import annotations

from pathlib import Path

from typing import Callable, Optional, Tuple, TYPE_CHECKING, Union

from tcod import libtcodpy
import tcod.event

import actions
from actions import (
    Action,
    BumpAction,
    PickupAction,
    WaitAction,
)
import color
from engine import RunOutcome
import exceptions
from render_functions import HUD_HEIGHT

if TYPE_CHECKING:
    from engine import Engine
    from entity import Item


MOVE_KEYS = {
    # arrow keys
    tcod.event.KeySym.UP: (0, -1),
    tcod.event.KeySym.DOWN: (0, 1),
    tcod.event.KeySym.LEFT: (-1, 0),
    tcod.event.KeySym.RIGHT: (1, 0),
    tcod.event.KeySym.HOME: (-1, -1),
    tcod.event.KeySym.END: (-1, 1),
    tcod.event.KeySym.PAGEUP: (1, -1),
    tcod.event.KeySym.PAGEDOWN: (1, 1),
    # Numpad keys
    tcod.event.KeySym.KP_1: (-1, 1),
    tcod.event.KeySym.KP_2: (0, 1),
    tcod.event.KeySym.KP_3: (1, 1),
    tcod.event.KeySym.KP_4: (-1, 0),
    tcod.event.KeySym.KP_6: (1, 0),
    tcod.event.KeySym.KP_7: (-1, -1),
    tcod.event.KeySym.KP_8: (0, -1),
    tcod.event.KeySym.KP_9: (1, -1),
    # vi keys
    tcod.event.KeySym.H: (-1, 0),
    tcod.event.KeySym.J: (0, 1),
    tcod.event.KeySym.K: (0, -1),
    tcod.event.KeySym.L: (1, 0),
    tcod.event.KeySym.Y: (-1, -1),
    tcod.event.KeySym.U: (1, -1),
    tcod.event.KeySym.B: (-1, 1),
    tcod.event.KeySym.N: (1, 1),
}

WAIT_KEYS = {
    tcod.event.KeySym.PERIOD,
    tcod.event.KeySym.KP_5,
    tcod.event.KeySym.CLEAR,
}

CONFIRM_KEYS = {
    tcod.event.KeySym.RETURN,
    tcod.event.KeySym.KP_ENTER,
}


ActionOrHandler = Union[Action, "BaseEventHandler"]
"""An event handler return value which can trigger an action or switch active handlers.

 If a handler is returned then it will become the active handler for future events.
 If an action is returned it will be attempted and if it's valid then
 MainGameEventHandler will become the active handler.
 """


class BaseEventHandler:
    def dispatch(self, event: tcod.event.Event) -> Optional[ActionOrHandler]:
        if isinstance(event, tcod.event.KeyDown):
            return self.ev_keydown(event)
        if isinstance(event, tcod.event.MouseMotion):
            return self.ev_mousemotion(event)
        if isinstance(event, tcod.event.MouseButtonDown):
            return self.ev_mousebuttondown(event)
        if isinstance(event, tcod.event.Quit):
            return self.ev_quit(event)
        return None

    def handle_events(self, event: tcod.event.Event) -> BaseEventHandler:
        """Handle an event and return the next active event handler."""
        state = self.dispatch(event)
        if isinstance(state, BaseEventHandler):
            return state
        assert not isinstance(state, Action), f"{self!r} can not handle actions."
        return self

    def on_render(self, console: tcod.Console) -> None:
        raise NotImplementedError()

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        return None

    def ev_mousemotion(self, event: tcod.event.MouseMotion) -> Optional[ActionOrHandler]:
        return None

    def ev_mousebuttondown(self, event: tcod.event.MouseButtonDown) -> Optional[ActionOrHandler]:
        return None

    def ev_quit(self, event: tcod.event.Quit)  -> Optional[ActionOrHandler]:
        raise SystemExit()


class PopupMessage(BaseEventHandler):
    """Display a popup text window."""

    def __init__(self, parent_handler: BaseEventHandler, text: str):
        self.parent = parent_handler
        self.text = text

    def on_render(self, console: tcod.Console) -> None:
        """Render the parent and dim the result, then print the message on top."""
        self.parent.on_render(console)
        console.tiles_rgb["fg"] //= 8
        console.tiles_rgb["bg"] //= 8

        console.print(
            console.width // 2,
            console.height // 2,
            self.text,
            fg=color.white,
            bg=color.black,
            alignment=libtcodpy.CENTER,
        )

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[BaseEventHandler]:
        """Any key returns to the parent handler."""
        return self.parent


class EventHandler(BaseEventHandler):
    def __init__(self, engine: Engine):
        self.engine = engine

    def handle_events(self, event: tcod.event.Event) -> BaseEventHandler:
        """Handle events for input handlers with an engine."""
        return self._handle_result(self.dispatch(event))

    def handle_map_pointer(
        self, event: tcod.event.MouseMotion | tcod.event.MouseButtonDown, location: tuple[int, int],
    ) -> BaseEventHandler:
        """Dispatch an SDL pointer event at the world cell under it."""
        if isinstance(event, tcod.event.MouseMotion):
            self.engine.mouse_location = location
            return self
        return self._handle_result(self.ev_map_click(event, location))

    def _handle_result(self, action_or_state: Optional[ActionOrHandler]) -> BaseEventHandler:
        if isinstance(action_or_state, BaseEventHandler):
            return action_or_state
        if action_or_state is None or not self.engine.perform_player_action(action_or_state):
            return self
        if self.engine.outcome is not RunOutcome.IN_PROGRESS:
            return GameOverEventHandler(self.engine)
        if self.engine.player.level.requires_level_up:
            return LevelUpEventHandler(self.engine)
        return MainGameEventHandler(self.engine)

    def ev_mousemotion(self, event: tcod.event.MouseMotion) -> None:
        x, y = self.engine.game_map.translate_from_window(event.integer_position)
        if self.engine.game_map.in_bounds(x, y):
            self.engine.mouse_location = x, y

    def ev_map_click(self, event: tcod.event.MouseButtonDown, location: tuple[int, int]) -> Optional[ActionOrHandler]:
        return self.ev_mousebuttondown(event)

    def on_render(self, console: tcod.console.Console, *, draw_map: bool = True) -> None:
        if draw_map:
            self.engine.render(console)
        else:
            self.engine.render_hud(console)


class AskUserEventHandler(EventHandler):
    """Handles user input for actions which require special input."""

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        """By default any key exits this input handler."""
        if event.sym in {  # Ignore modifier keys.
            tcod.event.KeySym.LSHIFT,
            tcod.event.KeySym.RSHIFT,
            tcod.event.KeySym.LCTRL,
            tcod.event.KeySym.RCTRL,
            tcod.event.KeySym.LALT,
            tcod.event.KeySym.RALT,
        }:
            return None
        return self.on_exit()

    def ev_mousebuttondown(self, event: tcod.event.MouseButtonDown) -> Optional[ActionOrHandler]:
        """By default any mouse click exits this input handler."""
        return self.on_exit()

    def on_exit(self) -> Optional[ActionOrHandler]:
        """Called when the user is trying to exit or cancel an action.

        By default this returns to the main event handler.
        """
        return MainGameEventHandler(self.engine)


def _opaque_background(console: tcod.Console, x: int, y: int, width: int, height: int) -> None:
    """Make a panel opaque on the transparent SDL overlay."""
    console.rgba["bg"][max(0, x):max(0, x + width), max(0, y):max(0, y + height), 3] = 255


def _draw_titled_panel(console: tcod.Console, x: int, y: int, width: int, height: int, title: str) -> None:
    _opaque_background(console, x, y, width, height)
    console.draw_frame(x, y, width, height, fg=color.white, bg=color.black)
    label = f" {title} "
    console.print(x=x + (width - len(label)) // 2, y=y, text=label, fg=color.black, bg=color.white)


class CharacterScreenEventHandler(AskUserEventHandler):
    TITLE = "Character Information"

    def on_render(self, console: tcod.Console, *, draw_map: bool = True) -> None:
        super().on_render(console, draw_map=draw_map)

        width = len(self.TITLE) + 4
        height = 7

        if self.engine.player.x <= (console.width // 2):
            x = console.width - width - 1
        else:
            x = 1
        y = 1
        _draw_titled_panel(console, x, y, width, height, self.TITLE)

        console.print(
            x=x + 1, y=y + 1, text=f"Level: {self.engine.player.level.current_level}"
        )
        console.print(
            x=x + 1, y=y + 2, text=f"XP: {self.engine.player.level.current_xp}"
        )
        console.print(
            x=x + 1,
            y=y + 3,
            text=f"XP for next Level: {self.engine.player.level.experience_to_next_level}",
        )

        console.print(
            x=x + 1, y=y + 4, text=f"Attack: {self.engine.player.fighter.power}"
        )
        console.print(
            x=x + 1, y=y + 5, text=f"Defense: {self.engine.player.fighter.defense}"
        )


class LevelUpEventHandler(AskUserEventHandler):
    TITLE = "Level Up"

    def on_render(self, console: tcod.Console, *, draw_map: bool = True) -> None:
        super().on_render(console, draw_map=draw_map)

        width = 35
        height = 8

        if self.engine.player.x <= (console.width // 2):
            x = console.width - width - 1
        else:
            x = 1
        y = 1
        _draw_titled_panel(console, x, y, width, height, self.TITLE)

        console.print(x=x + 1, y=1, text="Congratulations! You level up!")
        console.print(x=x + 1, y=2, text="Select an attribute to increase.")

        console.print(
            x=x + 1,
            y=4,
            text=f"a) Constitution (+20 HP, from {self.engine.player.fighter.max_hp})",
        )
        console.print(
            x=x + 1,
            y=5,
            text=f"b) Strength (+1 attack, from {self.engine.player.fighter.power})",
        )
        console.print(
            x=x + 1,
            y=6,
            text=f"c) Agility (+1 defense, from {self.engine.player.fighter.defense})",
        )

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        player = self.engine.player
        key = event.sym
        index = key - tcod.event.KeySym.A

        if 0 <= index <= 2:
            if index == 0:
                player.level.increase_max_hp()
            elif index == 1:
                player.level.increase_power()
            else:
                player.level.increase_defense()
        else:
            self.engine.message_log.add_message("Invalid entry.", color.invalid)

            return None

        return super().ev_keydown(event)

    def ev_mousebuttondown(
        self, event: tcod.event.MouseButtonDown
    ) -> Optional[ActionOrHandler]:
        """
        Don't allow the player to click to exit the menu, like normal.
        """
        return None


class InventoryHandler(AskUserEventHandler):
    def __init__(self, engine: Engine):
        super().__init__(engine)
        self.selection = 0

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        player = self.engine.player
        items = player.inventory.items
        key = event.sym
        if key in (tcod.event.KeySym.UP, tcod.event.KeySym.DOWN):
            step = -1 if key == tcod.event.KeySym.UP else 1
            self.selection = (self.selection + step) % len(items) if items else 0
            return None
        if key not in (tcod.event.KeySym.A, tcod.event.KeySym.D):
            return super().ev_keydown(event)
        if not items:
            return actions.InvalidAction(player, "Your pack is empty.")

        self.selection %= len(items)
        item = items[self.selection]
        if key == tcod.event.KeySym.D:
            return actions.DropItem(player, item)
        if item.consumable:
            return item.consumable.get_action(player)
        if item.equippable:
            return actions.EquipAction(player, item)
        return None

    def on_render(
        self, console: tcod.console.Console, *, draw_map: bool = True, player_on_left: bool | None = None,
    ) -> None:
        """Draw the pack above the HUD, on the side away from the player."""
        super().on_render(console, draw_map=draw_map)
        player = self.engine.player
        items = player.inventory.items
        width = 23
        height = max(1, len(items)) + 3
        if player_on_left is None:
            player_x, _ = self.engine.game_map.translate_to_window((player.x, player.y))
            player_on_left = player_x < console.width // 2
        x = console.width - width - 1 if player_on_left else 1
        y = console.height - HUD_HEIGHT - height
        frame_color = (139, 128, 0)
        _opaque_background(console, x, y, width, height)
        console.draw_frame(x, y, width, height, fg=frame_color, bg=color.black)
        console.print(x + 2, y, " Inventory ", fg=frame_color)

        for i, item in enumerate(items):
            marker = ">" if i == self.selection else " "
            equipped = " (E)" if player.equipment.item_is_equipped(item) else ""
            console.print(x + 1, y + i + 1, f"{marker} {item.name}{equipped}")
        if not items:
            console.print(x + 1, y + 1, "(Empty)")
        console.print(x + 1, y + height - 2, "[A] Use  [D] Drop")


class SelectIndexHandler(AskUserEventHandler):
    """Handles asking the user for an index on the map."""

    def __init__(self, engine: Engine):
        """Sets the cursor to the player when this handler is constructed."""
        super().__init__(engine)
        player = self.engine.player
        engine.mouse_location = player.x, player.y

    def on_render(self, console: tcod.Console, *, draw_map: bool = True) -> None:
        """Highlight the tile under the cursor on the console map."""
        super().on_render(console, draw_map=draw_map)
        if not draw_map:
            return
        map_loc = self.engine.mouse_location
        x, y = self.engine.game_map.translate_to_window(map_loc)
        if x < 0 or x >= console.rgb.shape[0]:
            return
        if y < 0 or y >= console.rgb.shape[1]:
            return
        console.rgb["bg"][x, y] = color.white
        console.rgb["fg"][x, y] = color.black

    def ev_keydown(self, event: tcod.event.KeyDown)  -> Optional[ActionOrHandler]:
        """Check for key movement or confirmation keys."""
        key = event.sym
        if key in MOVE_KEYS:
            modifier = 1  # Holding modifier keys will speed up key movement.
            if event.mod & tcod.event.Modifier.SHIFT:
                modifier *= 5
            if event.mod & tcod.event.Modifier.CTRL:
                modifier *= 10
            if event.mod & tcod.event.Modifier.ALT:
                modifier *= 20

            x, y = self.engine.mouse_location
            dx, dy = MOVE_KEYS[key]
            x += dx * modifier
            y += dy * modifier
            # Clamp the cursor index to the map size.
            x = max(0, min(x, self.engine.game_map.width - 1))
            y = max(0, min(y, self.engine.game_map.height - 1))
            self.engine.mouse_location = x, y
            return None
        elif key in CONFIRM_KEYS:
            return self.on_index_selected(self.engine.mouse_location)
        return super().ev_keydown(event)

    def ev_mousebuttondown(self, event: tcod.event.MouseButtonDown)  -> Optional[ActionOrHandler]:
        """Left click confirms a selection."""
        map_loc = self.engine.game_map.translate_from_window(event.integer_position)
        if self.engine.game_map.in_bounds(*map_loc):
            return self.ev_map_click(event, map_loc)
        return super().ev_mousebuttondown(event)

    def ev_map_click(self, event: tcod.event.MouseButtonDown, location: tuple[int, int]) -> Optional[ActionOrHandler]:
        if event.button == tcod.event.MouseButton.LEFT:
            return self.on_index_selected(location)
        return super().ev_mousebuttondown(event)

    def on_index_selected(
        self, map_loc: Tuple[int, int]
    ) -> Optional[ActionOrHandler]:
        """
        Called when an index is selected.
        """
        raise NotImplementedError()


class LookHandler(SelectIndexHandler):
    """Lets the player look around using the keyboard."""

    def on_index_selected(
        self, map_loc: Tuple[int, int]
    ) -> Optional[ActionOrHandler]:
        """Return to main handler."""
        return MainGameEventHandler(self.engine)


class SingleRangedAttackHandler(SelectIndexHandler):
    """Handles targeting a single enemy. Only the enemy selected will be affected."""

    def __init__(
        self, engine: Engine, callback: Callable[[Tuple[int, int]], Optional[Action]]
    ):
        super().__init__(engine)
        self.callback = callback

    def on_index_selected(
        self, map_loc: Tuple[int, int]
    ) -> Optional[ActionOrHandler]:
        return self.callback(map_loc)


class AreaRangedAttackHandler(SelectIndexHandler):
    """Handles targeting an area within a given radius. Any entity within the area will be affected."""

    def __init__(
        self,
        engine: Engine,
        radius: int,
        callback: Callable[[Tuple[int, int]], Optional[Action]],
    ):
        super().__init__(engine)

        self.radius = radius
        self.callback = callback

    def on_render(self, console: tcod.Console, *, draw_map: bool = True) -> None:
        """Highlight the tile under the cursor."""
        super().on_render(console, draw_map=draw_map)
        if draw_map:
            x, y, size = self.preview_bounds()
            col, row = self.engine.game_map.translate_to_window((x, y))
            console.draw_frame(x=col, y=row, width=size, height=size, fg=color.red, clear=False)

    def preview_bounds(self) -> tuple[int, int, int]:
        """Return the world origin and side length of the targeting outline."""
        x, y = self.engine.mouse_location
        return x - self.radius - 1, y - self.radius - 1, self.radius ** 2

    def on_index_selected(
        self, map_loc: Tuple[int, int]
    ) -> Optional[ActionOrHandler]:
        return self.callback(map_loc)


class MainGameEventHandler(EventHandler):
    def ev_keydown(self, event: tcod.event.KeyDown)  -> Optional[ActionOrHandler]:
        action: Optional[Action] = None

        key = event.sym
        modifier = event.mod
        player = self.engine.player

        # this is how to detect the greater-than symbol, which we will
        # someday care about when we can auto-navigate to a stairway
        #if key == tcod.event.KeySym.PERIOD and modifier & (
        #    tcod.event.KMOD_LSHIFT | tcod.event.KMOD_RSHIFT
        #):
        #    return actions.TakeStairsAction(player)

        if key in MOVE_KEYS:
            dx, dy = MOVE_KEYS[key]
            action = BumpAction(player, dx, dy)
        elif key in WAIT_KEYS:
            action = WaitAction(player)
        elif key == tcod.event.KeySym.ESCAPE:
            raise SystemExit()
        elif key == tcod.event.KeySym.V:
            return HistoryViewer(self.engine)

        elif key == tcod.event.KeySym.Z:
            action = PickupAction(player)

        elif key == tcod.event.KeySym.C:
            return CharacterScreenEventHandler(self.engine)
        elif key == tcod.event.KeySym.SLASH:
            return LookHandler(self.engine)
        elif key == tcod.event.KeySym.Q:
            # yeah, we already use escape, but I keep trying to quit this way,
            # so we might as well support both
            raise SystemExit()
        elif key == tcod.event.KeySym.E:
            return InventoryHandler(self.engine)

        # No valid key was pressed
        return action

class GameOverEventHandler(EventHandler):
    def on_render(self, console: tcod.console.Console, *, draw_map: bool = True) -> None:
        super().on_render(console, draw_map=draw_map)
        victory = self.engine.outcome is RunOutcome.VICTORY
        label = " Victory " if victory else " Defeat "
        _opaque_background(console, console.width // 2 - len(label) // 2, 0, len(label), 1)
        console.print(
            console.width // 2, 0, label,
            fg=color.welcome_text if victory else color.player_die,
            bg=color.black, alignment=libtcodpy.CENTER,
        )

    def on_quit(self) -> None:
        """Handle exiting out of a finished game."""
        from savegame import SAVE_FILENAME

        Path(SAVE_FILENAME).unlink(missing_ok=True)
        raise exceptions.QuitWithoutSaving()

    def ev_quit(self, event: tcod.event.Quit) -> None:
        self.on_quit()

    def ev_keydown(self, event: tcod.event.KeyDown)  -> Optional[ActionOrHandler]:
        if event.sym in (tcod.event.KeySym.Q, tcod.event.KeySym.ESCAPE):
            self.on_quit()
        return None


CURSOR_Y_KEYS = {
    tcod.event.KeySym.UP: -1,
    tcod.event.KeySym.DOWN: 1,
    tcod.event.KeySym.PAGEUP: -10,
    tcod.event.KeySym.PAGEDOWN: 10,
}


class HistoryViewer(EventHandler):
    """Print the history on a larger window which can be navigated."""

    def __init__(self, engine: Engine):
        super().__init__(engine)
        self.log_length = len(engine.message_log.messages)
        self.cursor = self.log_length - 1

    def on_render(self, console: tcod.console.Console, *, draw_map: bool = True) -> None:
        super().on_render(console, draw_map=draw_map)  # Draw the main state as the background.

        log_console = tcod.console.Console(console.width - 6, console.height - 6)

        # Draw a frame with a custom banner title.
        log_console.draw_frame(0, 0, log_console.width, log_console.height)
        log_console.print(
            x=0, y=0, width=log_console.width, height=1, text="Message history", alignment=libtcodpy.CENTER,
        )

        # Render the message log using the cursor parameter.
        self.engine.message_log.render_messages(
            log_console,
            1,
            1,
            log_console.width - 2,
            log_console.height - 2,
            self.engine.message_log.messages[: self.cursor + 1],
        )
        log_console.blit(console, 3, 3)

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[MainGameEventHandler]:
        # Fancy conditional movement to make it feel right.
        if event.sym in CURSOR_Y_KEYS:
            adjust = CURSOR_Y_KEYS[event.sym]
            if adjust < 0 and self.cursor == 0:
                # Only move from the top to the bottom when you're on the edge.
                self.cursor = self.log_length - 1
            elif adjust > 0 and self.cursor == self.log_length - 1:
                # Same with bottom to top movement.
                self.cursor = 0
            else:
                # Otherwise move while staying clamped to the bounds of the history log.
                self.cursor = max(0, min(self.cursor + adjust, self.log_length - 1))
        elif event.sym == tcod.event.KeySym.HOME:
            self.cursor = 0  # Move directly to the top message.
        elif event.sym == tcod.event.KeySym.END:
            self.cursor = self.log_length - 1  # Move directly to the last message.
        else:  # Any other key moves back to the main game state.
            return MainGameEventHandler(self.engine)
        return None




from __future__ import annotations

from typing import Callable, Optional, Tuple, TYPE_CHECKING, Union

from tcod import libtcodpy
import tcod.event
from tcod.event import KeySym

import actions
from actions import (
    Action,
    BumpAction,
    MeleeAction,
    PickupAction,
    WaitAction,
)
import color
from exceptions import Impossible
from engine import RunOutcome
from furniture_movement import MAX_REST_TICKS
from render_functions import HUD_HEIGHT

if TYPE_CHECKING:
    from engine import Engine
    from entity import Item


# Directional layouts are also displayed in the controls reference.
MOVEMENT_KEY_GRIDS = (
    ("Arrows & diagonals", (
        (KeySym.HOME, KeySym.UP, KeySym.PAGEUP),
        (KeySym.LEFT, None, KeySym.RIGHT),
        (KeySym.END, KeySym.DOWN, KeySym.PAGEDOWN),
    )),
    ("Keypad", (
        (KeySym.KP_7, KeySym.KP_8, KeySym.KP_9),
        (KeySym.KP_4, None, KeySym.KP_6),
        (KeySym.KP_1, KeySym.KP_2, KeySym.KP_3),
    )),
    ("Vi keys", (
        (KeySym.Y, KeySym.K, KeySym.U),
        (KeySym.H, None, KeySym.L),
        (KeySym.B, KeySym.J, KeySym.N),
    )),
)

MOVE_KEYS = {
    key: (x - 1, y - 1)
    for _, grid in MOVEMENT_KEY_GRIDS
    for y, row in enumerate(grid)
    for x, key in enumerate(row)
    if key is not None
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
        console.rgb["fg"] //= 8
        console.rgb["bg"] //= 8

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

    def ev_map_click(self, event: tcod.event.MouseButtonDown, location: tuple[int, int]) -> Optional[ActionOrHandler]:
        return self.ev_mousebuttondown(event)

    def on_render(self, console: tcod.console.Console) -> None:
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

    def on_render(self, console: tcod.Console) -> None:
        super().on_render(console)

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
    TITLE = "Congratulations! You level up!"

    def on_render(self, console: tcod.Console) -> None:
        super().on_render(console)

        width = 35
        height = 8

        if self.engine.player.x <= (console.width // 2):
            x = console.width - width - 1
        else:
            x = 1
        y = 1
        _draw_titled_panel(console, x, y, width, height, self.TITLE)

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
        self, console: tcod.console.Console, *, player_on_left: bool = True,
    ) -> None:
        """Draw the pack above the HUD, on the side away from the player."""
        super().on_render(console)
        player = self.engine.player
        items = player.inventory.items
        width = 23
        height = max(1, len(items)) + 3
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

    @property
    def cursor_color(self) -> tuple[int, int, int]:
        return color.white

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


class AttackTargetingHandler(SelectIndexHandler):
    """Select an attack using the action's own target validation."""

    def __init__(self, engine: Engine, attack_at: Callable[[tuple[int, int]], MeleeAction]):
        super().__init__(engine)
        self.attack_at = attack_at
        player = engine.player
        enemies = sorted((actor for actor in engine.game_map.actors
                          if actor.hostile_toward(player) or player.hostile_toward(actor)),
                         key=lambda actor: player.distance(actor.x, actor.y))
        for actor in enemies:
            position = actor.x, actor.y
            if self.attack_error(position) is None:
                engine.mouse_location = position
                break

    def attack_error(self, position: tuple[int, int]) -> str | None:
        try:
            self.attack_at(position).validate_target()
        except Impossible as exc:
            return str(exc)
        return None

    @property
    def cursor_color(self) -> tuple[int, int, int]:
        return color.status_effect_applied if self.attack_error(self.engine.mouse_location) is None else color.error

    def on_render(self, console: tcod.Console) -> None:
        super().on_render(console)
        error = self.attack_error(self.engine.mouse_location)
        y = console.height - HUD_HEIGHT
        door = self.engine.game_map.door_at.get(self.engine.mouse_location)
        actor = self.engine.game_map.get_actor_at_location(*self.engine.mouse_location)
        operation = "Attack"
        if door is not None and actor is None and error is None:
            operation = "Close door" if door.is_open else "Open door"
        console.print(0, y, operation + ": " + (error or "In reach"), fg=self.cursor_color)
        console.print(0, y + 1, "Enter/click or Esc")

    def on_index_selected(self, map_loc: tuple[int, int]) -> Action:
        self.engine.mouse_location = map_loc
        return self.attack_at(map_loc)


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

    def preview_bounds(self) -> tuple[int, int, int]:
        """Return the world origin and side length of the targeting outline."""
        x, y = self.engine.mouse_location
        return x - self.radius - 1, y - self.radius - 1, self.radius ** 2

    def on_index_selected(
        self, map_loc: Tuple[int, int]
    ) -> Optional[ActionOrHandler]:
        return self.callback(map_loc)


class MainGameEventHandler(EventHandler):
    def __init__(self, engine: Engine, *, suppress_repeats: bool = False):
        super().__init__(engine)
        self.suppress_repeats = suppress_repeats

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        if self.suppress_repeats and event.repeat:
            return None
        self.suppress_repeats = False
        action: Optional[Action] = None
        key = event.sym
        shifted = bool(event.mod & tcod.event.Modifier.SHIFT)
        player = self.engine.player

        if key in MOVE_KEYS:
            dx, dy = MOVE_KEYS[key]
            if event.mod & tcod.event.Modifier.CTRL:
                action = MeleeAction(player, dx, dy)
            else:
                action = BumpAction(player, dx, dy, careful=shifted)
        elif key in WAIT_KEYS or key == tcod.event.KeySym.GREATER:
            if shifted or key == tcod.event.KeySym.GREATER:
                if not event.repeat:
                    if self.engine.visible_threat():
                        player.rest_ticks = 0
                        self.engine.message_log.add_message("It's too dangerous to rest.", color.impossible)
                    else:
                        return RestingEventHandler(self.engine)
            else:
                action = WaitAction(player)
        elif key == tcod.event.KeySym.ESCAPE:
            raise SystemExit()
        elif key == tcod.event.KeySym.V:
            return HistoryViewer(self.engine)

        elif key == tcod.event.KeySym.Z:
            action = PickupAction(player)

        elif key == tcod.event.KeySym.C:
            return CharacterScreenEventHandler(self.engine)
        elif key == tcod.event.KeySym.A:
            if not event.mod & (tcod.event.Modifier.CTRL | tcod.event.Modifier.ALT | tcod.event.Modifier.GUI):
                return AttackTargetingHandler(self.engine, lambda position: MeleeAction.at(player, position))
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

class RestingEventHandler(EventHandler):
    """Transient automation of ordinary waits, one decision boundary per step."""

    def __init__(self, engine: Engine):
        super().__init__(engine)
        self.started_at = engine.time
        self.until_healed = engine.player.fighter.hp < engine.player.fighter.max_hp
        self.engine.message_log.add_message("You begin resting. Press a key to stop.")

    def stop(self, message: str) -> MainGameEventHandler:
        self.engine.message_log.add_message(message)
        return MainGameEventHandler(self.engine, suppress_repeats=True)

    def advance(self) -> EventHandler:
        if self.engine.outcome is not RunOutcome.IN_PROGRESS:
            return GameOverEventHandler(self.engine)
        if self.engine.visible_threat():
            self.engine.player.rest_ticks = 0
            return self.stop("You stop resting. Danger nearby!")
        result = self._handle_result(WaitAction(self.engine.player))
        if not isinstance(result, MainGameEventHandler):
            assert isinstance(result, EventHandler)
            return result
        if self.engine.last_wait_interrupted:
            return self.stop("Your rest is interrupted!")
        fighter = self.engine.player.fighter
        if self.until_healed and fighter.hp == fighter.max_hp:
            return self.stop("You are fully recovered.")
        if self.engine.time - self.started_at >= MAX_REST_TICKS:
            return self.stop("You finish resting.")
        return self

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[ActionOrHandler]:
        if event.repeat or event.sym in {
            tcod.event.KeySym.LSHIFT, tcod.event.KeySym.RSHIFT,
            tcod.event.KeySym.LCTRL, tcod.event.KeySym.RCTRL,
            tcod.event.KeySym.LALT, tcod.event.KeySym.RALT,
        }:
            return None
        return self.stop("You stop resting.")

    def ev_mousebuttondown(self, event: tcod.event.MouseButtonDown) -> Optional[ActionOrHandler]:
        return self.stop("You stop resting.")

    def on_render(self, console: tcod.console.Console) -> None:
        super().on_render(console)
        console.print(0, console.height - 1, "Resting - any key  ")


class GameOverEventHandler(EventHandler):
    def on_render(self, console: tcod.console.Console) -> None:
        super().on_render(console)
        victory = self.engine.outcome is RunOutcome.VICTORY
        label = " Victory " if victory else " Defeat "
        _opaque_background(console, console.width // 2 - len(label) // 2, 0, len(label), 1)
        console.print(
            console.width // 2, 0, label,
            fg=color.welcome_text if victory else color.player_die,
            bg=color.black, alignment=libtcodpy.CENTER,
        )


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

    def on_render(self, console: tcod.console.Console) -> None:
        super().on_render(console)  # Draw the main state as the background.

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




from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Tuple, TYPE_CHECKING
import numpy as np

from tcod.console import Console
from tcod.map import compute_fov
from tcod import libtcodpy

import exceptions
from message_log import MessageLog
import render_functions
import color
from actions import ORDINARY_ACTION_TICKS, WaitAction
import furniture_movement as physical

if TYPE_CHECKING:
    from actions import Action
    from entity import Actor
    from game_map import GameMap
    from game_world import GameWorld


class RunOutcome(Enum):
    IN_PROGRESS = "in_progress"
    VICTORY = "victory"
    DEFEAT = "defeat"


class Engine:
    game_map: GameMap
    game_world: GameWorld
    message_log: MessageLog
    mouse_location: Tuple[int, int] # map coordinates, not console coordinates
    player: Actor
    rng: np.random.Generator

    def __init__(self, player: Actor, rng: np.random.Generator):
        self.message_log = MessageLog()
        self.mouse_location = (0, 0)
        self.player = player
        self.rng = rng
        self._escaped = False
        self.time = 0
        self._next_actor_id = 1
        self._processing_enemy_batch = False
        self.last_wait_interrupted = False
        self._watching_rest = False
        player.schedule_id = 0
        player.next_ready = 0

    @property
    def outcome(self) -> RunOutcome:
        if self._escaped:
            return RunOutcome.VICTORY
        if not self.player.is_alive:
            return RunOutcome.DEFEAT
        return RunOutcome.IN_PROGRESS

    def __getstate__(self) -> dict[str, object]:
        state = vars(self).copy()
        del state["mouse_location"]
        del state["_processing_enemy_batch"]
        state.pop("last_wait_interrupted", None)
        state.pop("_watching_rest", None)
        return state

    def __setstate__(self, state: dict[str, object]) -> None:
        vars(self).update(state)
        self.mouse_location = (0, 0)
        self._processing_enemy_batch = False
        self.last_wait_interrupted = False
        self._watching_rest = False
        if "_escaped" not in state:
            # Older victories cleared the player's AI while leaving their HP intact.
            self._escaped = not self.player.is_alive and self.player.fighter.hp > 0

    def save_as(self, filename: str | Path) -> None:
        """Write a validated snapshot of this run."""
        from savegame import write_save

        write_save(self, filename)

    def perform_player_action(self, action: Action) -> bool:
        """Resolve a player action and return whether it advanced the turn."""
        if self.outcome is not RunOutcome.IN_PROGRESS:
            return False
        if action.entity is not self.player or self.player.next_ready != self.time:
            raise ValueError("The player must be ready to act.")

        waiting = isinstance(action, WaitAction)
        started_at = self.time
        hp = self.player.fighter.hp
        self.last_wait_interrupted = waiting and self.visible_threat()
        try:
            duration = action.execute()
        except exceptions.Impossible as exc:
            self.message_log.add_message(exc.args[0], color.impossible)
            return False

        if not waiting:
            self.player.rest_ticks = 0
        self.player.next_ready = self.time + duration
        if self.outcome is RunOutcome.IN_PROGRESS:
            # Stairs can change the active map. Recompute sight before its actors act.
            self.update_fov()
            self._watching_rest = waiting
            try:
                self.handle_enemy_turns()
            finally:
                self._watching_rest = False
            if self.outcome is RunOutcome.IN_PROGRESS:
                self.time = self.player.next_ready
        if waiting:
            self.last_wait_interrupted |= (
                self.outcome is not RunOutcome.IN_PROGRESS or self.player.fighter.hp < hp
                or self.visible_threat()
            )
            if self.last_wait_interrupted:
                self.player.rest_ticks = 0
            else:
                physical.recover_from_wait(self.player, self.time - started_at)
        return True

    def visible_threat(self) -> bool:
        """Current production adversaries, using only player-visible actors."""
        from components.ai import ConfusedEnemy, HostileArcher, HostileEnemy

        return any(
            actor is not self.player and self.game_map.visible[actor.x, actor.y]
            and isinstance(actor.ai, (HostileEnemy, HostileArcher, ConfusedEnemy))
            for actor in self.game_map.actors
        )

    def register_actor(self, actor: Actor, floor: GameMap) -> None:
        """Assign a new actor a persistent identity and initial readiness."""
        actor.schedule_id = self._next_actor_id
        self._next_actor_id += 1
        actor.next_ready = floor.clock_time
        if floor is getattr(self, "game_map", None) and self._processing_enemy_batch:
            # An actor created during an enemy batch joins on a later tick.
            actor.next_ready += ORDINARY_ACTION_TICKS

    def activate_floor(self, floor: GameMap) -> None:
        """Freeze the old floor and resume the new floor's remaining delays."""
        previous = getattr(self, "game_map", None)
        if previous is floor:
            return
        if previous is not None:
            previous.suspended_at = self.time
        elapsed = self.time - floor.suspended_at
        for actor in floor.actors:
            if actor is not self.player:
                actor.next_ready += elapsed
        floor.suspended_at = self.time
        self.game_map = floor

    def handle_enemy_turns(self) -> None:
        """Advance equal-time batches until the player's next decision."""
        self._advance_actors(self.game_map, self.player.next_ready)

    def warm_household(self, floor: GameMap, duration: int) -> None:
        """Run the same scheduler on an unvisited floor before player arrival."""
        from household.ai import HouseholdAI
        if floor.household_warmed:
            return
        if floor is getattr(self, "game_map", None) or self.player in floor.entities:
            raise ValueError("Household warm-up requires an unoccupied player floor.")
        start = floor.suspended_at
        self._advance_actors(floor, start + duration, household_only=True)
        floor.suspended_at = start + duration
        for actor in floor.actors:
            if isinstance(actor.ai, HouseholdAI):
                actor.ai.sync()
                actor.next_ready -= duration
        floor.suspended_at = start
        floor.household_warmed = True

    def _advance_actors(self, floor: GameMap, until: int, *, household_only: bool = False) -> None:
        from household.ai import HouseholdAI
        while household_only or self.outcome is RunOutcome.IN_PROGRESS:
            ready = [
                actor for actor in floor.actors
                if actor is not self.player and actor.next_ready < until
                and (not household_only or isinstance(actor.ai, HouseholdAI))
            ]
            if not ready:
                return
            tick = min(actor.next_ready for actor in ready)
            if household_only:
                floor.suspended_at = tick
            else:
                self.time = tick
            batch = [actor for actor in ready if actor.next_ready == tick]
            self._processing_enemy_batch = True
            try:
                for actor in batch:
                    if not household_only and self.outcome is not RunOutcome.IN_PROGRESS:
                        return
                    if actor not in floor.entities or actor.ai is None:
                        continue
                    try:
                        duration = actor.ai.execute()
                    except exceptions.Impossible:
                        duration = WaitAction(actor).execute()
                    actor.next_ready = actor.gamemap.clock_time + duration
                    if not household_only and self._watching_rest and not self.last_wait_interrupted:
                        self.last_wait_interrupted = self.visible_threat()
            finally:
                self._processing_enemy_batch = False

    def update_fov(self, *, record_exploration: bool = True) -> None:
        """Recompute the visible area based on the player's point of view."""
        fov = compute_fov(
            self.game_map.transparent,
            (self.player.x, self.player.y),
            radius=0,
            algorithm=libtcodpy.FOV_SYMMETRIC_SHADOWCAST,
        )
        if record_exploration:
            self.game_map.explored |= fov
        # Subtract walls along the bottom edge of the FOV from visibility.
        # Our quasi-isometric tile perspective shows the face of the wall
        # which belongs to the room below, not above: it doesn't make sense
        # to light up a wall the player cannot currently see.
        lower_edge = fov > np.roll(fov, shift=-1, axis=1)
        walls = np.invert(self.game_map.terrain_walkable)
        darken = np.logical_and(lower_edge, walls)
        viz = np.logical_and(fov, np.invert(darken))
        self.game_map.visible[:] = viz

    def render_hud(self, console: Console) -> None:
        status_width = 20
        log_x = status_width + 1
        log_height = 5
        log_y = console.height - log_height
        self.message_log.render(
            console=console, x=log_x, y=log_y,
            width=console.width - log_x, height=log_height,
        )
        render_functions.render_bar(
            console=console,
            current_value=self.player.fighter.hp,
            maximum_value=self.player.fighter.max_hp,
            location=(0, log_y),
            total_width=status_width,
        )
        render_functions.render_dungeon_level(
            console=console,
            dungeon_level=self.game_world.current_floor,
            location=(0, log_y + 2),
        )
        controls = "[E] Inventory" if self.outcome is RunOutcome.IN_PROGRESS else "[Q/Esc] Main menu"
        console.print(0, console.height - 1, controls)

        render_functions.render_names_at_mouse_location(
            console=console,
            x=log_x,
            y=log_y - 1,
            engine=self,
        )

    def win_game(self) -> None:
        if self.outcome is not RunOutcome.IN_PROGRESS:
            return
        self._escaped = True
        self.message_log.add_message(
            "You escape the tower with Bob's life savings and ruin his life.", color.welcome_text
        )

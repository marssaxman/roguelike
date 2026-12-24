from __future__ import annotations

import copy
import math
from enum import Enum
from typing import Optional, Tuple, TypeVar, TYPE_CHECKING, Union, Type

import color
from render_order import RenderOrder
from components.appearance import Appearance

if TYPE_CHECKING:
    from components.ai import BaseAI
    from components.combat import CombatBehavior
    from household.ai import HouseholdAI
    from household.alarm import Alarm
    from components.consumable import Consumable
    from components.equipment import Equipment
    from components.equippable import Equippable
    from components.fighter import Fighter
    from components.inventory import Inventory
    from components.level import Level
    from components.mechanism import Mechanism
    from game_map import GameMap
    from household.casting import ResidentIdentity

T = TypeVar("T", bound="Entity")


class Entity:
    """
    A generic object to represent players, enemies, items, etc.
    """
    parent: Union[GameMap, Inventory]
    def __init__(
        self,
        parent: Optional[GameMap] = None,
        x: int = 0,
        y: int = 0,
        appearance: Appearance | None = None,
        name: str = "<Unnamed>",
        blocks_movement: bool = False,
        render_order: RenderOrder = RenderOrder.LAST,
        mobile: bool = False,
    ):
        self.x = x
        self.y = y
        self.appearance = appearance if appearance is not None else Appearance()
        self.name = name
        self.blocks_movement = blocks_movement
        self.render_order = render_order
        self.mobile = mobile
        if parent:
            parent.add_entity(self)

    @property
    def gamemap(self) -> GameMap:
        return self.parent.gamemap

    def spawn(self: T, gamemap: GameMap, x: int, y: int) -> T:
        """Spawn a copy of this entity at the given location."""
        clone = copy.deepcopy(self)
        clone.x = x
        clone.y = y
        if isinstance(clone, Actor):
            clone.schedule_id = -1
            clone.known_closed_doors = {}
        gamemap.add_entity(clone)
        return clone

    def place(self, x: int, y: int, gamemap: Optional[GameMap] = None) -> None:
        """Place this entity at a new location. Handles moving across maps."""
        self.x = x
        self.y = y
        if gamemap:
            if hasattr(self, "parent"): # possibly uninitialized?
                if self.parent is self.gamemap:
                    self.gamemap.entities.remove(self)
            gamemap.add_entity(self)

    def distance(self, x: int, y: int) -> float:
        """Return the distance between this entity and the given point."""
        return math.sqrt((x - self.x) ** 2 + (y - self.y) ** 2)

    def move(self, dx: int, dy: int) -> None:
        # Move the entity by a given amount
        self.x += dx
        self.y += dy
        # Inform the appearance, in case it changes with direction
        self.appearance.move(dx, dy)


class CreatureKind(Enum):
    RAT = "rat"
    ARMORED_RAT = "armored rat"
    CAT = "cat"


class Actor(Entity):
    # Old saves have no recovery history.
    rest_ticks: int = 0
    household_identity: ResidentIdentity | None = None
    alarm: Alarm | None = None
    protected: bool = False
    can_report: bool = False
    security: bool = False

    def __init__(
        self,
        *,
        x: int = 0,
        y: int = 0,
        appearance: Appearance | None = None,
        name: str = "<Unnamed>",
        ai_cls: Type[BaseAI],
        equipment: Equipment,
        fighter: Fighter,
        inventory: Inventory,
        level: Level,
        combat: CombatBehavior | None = None,
        hostile_to_player: bool = False,
        creature_kind: CreatureKind | None = None,
        hostile_kind: CreatureKind | None = None,
        protected: bool = False,
        can_report: bool = False,
        security: bool = False,
        can_operate_doors: bool = True,
    ):
        super().__init__(
            x=x,
            y=y,
            appearance=appearance,
            name=name,
            blocks_movement=True,
            render_order=RenderOrder.ACTOR,
            mobile=True,
        )
        self.ai: Optional[BaseAI] = ai_cls(self)
        self.combat = combat
        self.hostile_to_player = hostile_to_player
        self.hostile_actors: tuple[Actor, ...] = ()
        self.creature_kind = creature_kind
        self.hostile_kind = hostile_kind
        self.protected = protected
        self.can_report = can_report
        self.security = security
        self.can_operate_doors = can_operate_doors
        self.known_closed_doors: dict[tuple[int, int], int] = {}
        self.alarm = None
        self.schedule_id = -1
        self.next_ready = 0
        self.rest_ticks = 0

        self.equipment: Equipment = equipment
        self.equipment.parent = self

        self.fighter = fighter
        self.fighter.parent = self

        self.inventory = inventory
        self.inventory.parent = self

        self.level = level
        self.level.parent = self

    def _is_player(self, other: Actor) -> bool:
        return hasattr(self, "parent") and other is self.gamemap.engine.player

    def hostile_toward(self, other: Actor) -> bool:
        """Directional disposition, independent of sight and selected target."""
        return (other is not self
                and (other in self.hostile_actors
                     or self.hostile_to_player and self._is_player(other)
                     or self.hostile_kind is not None and self.hostile_kind is other.creature_kind))

    def become_hostile_toward(self, other: Actor) -> None:
        if other is self:
            raise ValueError("An actor cannot be hostile toward itself.")
        if self._is_player(other):
            self.hostile_to_player = True
        elif other not in self.hostile_actors:
            self.hostile_actors += (other,)

    def provoked_by(self, attacker: Actor | None) -> None:
        """Record a surviving victim's reaction to an attack or injury."""
        if attacker is None or attacker is self or not self.is_alive:
            return
        was_hostile = self.hostile_toward(attacker)
        self.become_hostile_toward(attacker)
        if was_hostile or not hasattr(self, "parent"):
            return
        floor = self.gamemap
        if attacker is floor.engine.player and floor.player_sees(self):
            floor.engine.message_log.add_message(f"The {self.name.lower()} turns hostile!", color.enemy_atk)

    def clear_hostility_toward(self, other: Actor) -> None:
        if self._is_player(other):
            self.hostile_to_player = False
        if other in self.hostile_actors:
            self.hostile_actors = tuple(actor for actor in self.hostile_actors if actor is not other)
        if self.combat is not None and self.combat.target is other and not self.hostile_toward(other):
            self.combat.clear_target()
            household = self.household_controller
            if household is not None and household.mode == "fighting":
                household.sync()
                household.abandon("engagement ended")

    @property
    def household_controller(self) -> HouseholdAI | None:
        from components.ai import ConfusedEnemy
        from household.ai import HouseholdAI
        ordinary = self.ai
        while isinstance(ordinary, ConfusedEnemy):
            ordinary = ordinary.previous_ai
        return ordinary if isinstance(ordinary, HouseholdAI) else None

    def take_turn(self) -> int:
        from components.ai import take_actor_turn
        return take_actor_turn(self)

    def move(self, dx: int, dy: int) -> None:
        super().move(dx, dy)
        self.rest_ticks = 0

    def place(self, x: int, y: int, gamemap: Optional[GameMap] = None) -> None:
        if gamemap is not None and getattr(self, "parent", None) is not gamemap:
            self.known_closed_doors = {}
        super().place(x, y, gamemap)
        self.rest_ticks = 0

    @property
    def is_alive(self) -> bool:
        """Returns True as long as this actor can perform actions."""
        return bool(self.ai)

    def action_duration(self, base_ticks: int) -> int:
        """Adjust an action's base cost for this actor's capabilities."""
        return base_ticks


class Item(Entity):
    def __init__(
        self,
        *,
        x: int = 0,
        y: int = 0,
        appearance: Appearance | None = None,
        name: str = "<Unnamed>",
        consumable: Optional[Consumable] = None,
        equippable: Optional[Equippable] = None,
    ):
        super().__init__(
            x=x,
            y=y,
            appearance=appearance,
            name=name,
            blocks_movement=False,
            render_order=RenderOrder.ITEM,
            mobile=False,
        )

        self.consumable = consumable

        if self.consumable:
            self.consumable.parent = self

        self.equippable = equippable

        if self.equippable:
            self.equippable.parent = self


class Fixture(Entity):
    def __init__(
        self,
        *,
        x: int = 0,
        y: int = 0,
        appearance: Appearance | None = None,
        name: str = "<Unnamed>",
        mechanism: Optional[Mechanism] = None,
        blocks_movement: bool = True,
    ):
        super().__init__(
            x=x,
            y=y,
            appearance=appearance,
            name=name,
            blocks_movement=blocks_movement,
            render_order=RenderOrder.FIXTURE,
            mobile=False,
        )
        self.mechanism = mechanism
        if self.mechanism:
            self.mechanism.parent = self


    def __getstate__(self) -> dict[str, object]:
        from components.mechanism import DoorMechanism
        state = vars(self).copy()
        if isinstance(self.mechanism, DoorMechanism):
            state.pop("blocks_movement", None)
        return state

    def __setstate__(self, state: dict[str, object]) -> None:
        from components.mechanism import DoorMechanism
        vars(self).update(state)
        if isinstance(self.mechanism, DoorMechanism):
            self.blocks_movement = not self.mechanism.is_open

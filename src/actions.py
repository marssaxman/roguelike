from __future__ import annotations

from typing import Optional, Tuple, TYPE_CHECKING
import color
from entity import Fixture
import exceptions
import furniture_movement as physical

if TYPE_CHECKING:
    from engine import Engine
    from entity import Actor, Entity, Item


ORDINARY_ACTION_TICKS = 100


class Action:
    base_duration = ORDINARY_ACTION_TICKS

    def __init__(self, entity: Actor) -> None:
        super().__init__()
        self.entity = entity

    @property
    def engine(self) -> Engine:
        """Return the engine this action belongs to."""
        return self.entity.gamemap.engine

    def duration(self) -> int:
        """Cost in simulation ticks, evaluated before applying the action."""
        return self.entity.action_duration(self.base_duration)

    def execute(self) -> int:
        """Apply effects and report the recovery duration to the scheduler."""
        duration = self.duration()
        if type(duration) is not int or duration <= 0:
            raise ValueError("Action durations must be positive integer ticks.")
        delegated_duration = self.perform()
        if delegated_duration is not None:
            if type(delegated_duration) is not int or delegated_duration <= 0:
                raise ValueError("Action durations must be positive integer ticks.")
            return delegated_duration
        return duration

    def perform(self) -> int | None:
        """Perform this action with the objects needed to determine its scope.
        `self.engine` is the scope this action is being performed in.
        `self.entity` is the object performing the action.
        Leaf actions return None. Compound actions return the duration of
        the delegated action by calling its execute() method.
        """
        raise NotImplementedError()


class InvalidAction(Action):
    """Report a rejected command through normal turn resolution."""

    def __init__(self, entity: Actor, message: str) -> None:
        super().__init__(entity)
        self.message = message

    def perform(self) -> None:
        raise exceptions.Impossible(self.message)


class PickupAction(Action):
    """Pickup an item and add it to the inventory, if there is room for it."""

    def __init__(self, entity: Actor):
        super().__init__(entity)

    def perform(self) -> None:
        actor_location_x = self.entity.x
        actor_location_y = self.entity.y
        inventory = self.entity.inventory

        for item in self.engine.game_map.items:
            if actor_location_x == item.x and actor_location_y == item.y:
                if not inventory.add(item):
                    raise exceptions.Impossible("You can't carry all this stuff, Drop something")

                self.engine.game_map.entities.remove(item)

                self.engine.message_log.add_message(f"You picked up the {item.name}!")
                return
        raise exceptions.Impossible("There's nothing here to pick up.")


class ItemAction(Action):
    def __init__(
        self, entity: Actor, item: Item, target_xy: Optional[Tuple[int, int]] = None
    ):
        super().__init__(entity)
        self.item = item
        if not target_xy:
            target_xy = entity.x, entity.y
        self.target_xy = target_xy

    @property
    def target_actor(self) -> Optional[Actor]:
        """Return the actor at this actions destination."""
        return self.engine.game_map.get_actor_at_location(*self.target_xy)

    def perform(self) -> None:
        """Invoke the items ability, this action will be given to provide context."""
        if self.item.consumable:
            self.item.consumable.activate(self)


class DropItem(ItemAction):
    def perform(self) -> None:
        if self.entity.equipment.item_is_equipped(self.item):
            self.entity.equipment.toggle_equip(self.item)

        self.entity.inventory.drop(self.item)

class EquipAction(Action):
    def __init__(self, entity: Actor, item: Item):
        super().__init__(entity)

        self.item = item

    def perform(self) -> None:
        self.entity.equipment.toggle_equip(self.item)


class WaitAction(Action):
    def perform(self) -> None:
        pass


class ActionWithDirection(Action):
    def __init__(self, entity: Actor, dx: int, dy: int):
        super().__init__(entity)
        self.dx = dx
        self.dy = dy

    @property
    def dest_xy(self) -> Tuple[int, int]:
        """Returns this action's intended destination."""
        return self.entity.x + self.dx, self.entity.y + self.dy

    @property
    def blocking_entity(self) -> Optional[Entity]:
        """Return the blocking entity at this action's destination."""
        return self.entity.gamemap.get_blocking_entity_at_location(*self.dest_xy)

    @property
    def target_actor(self) -> Optional[Actor]:
        """Return the actor at this action's destination."""
        return self.entity.gamemap.get_actor_at_location(*self.dest_xy)

    def perform(self) -> int | None:
        raise NotImplementedError()


class MeleeAction(ActionWithDirection):
    @classmethod
    def at(cls, entity: Actor, position: tuple[int, int]) -> MeleeAction:
        return cls(entity, position[0] - entity.x, position[1] - entity.y)

    def validate_target(self) -> Actor:
        """Resolve an attack target without applying effects or spending time."""
        floor = self.entity.gamemap
        if self.dest_xy == (self.entity.x, self.entity.y):
            raise exceptions.Impossible("You can't attack yourself.")
        if not floor.in_bounds(*self.dest_xy):
            raise exceptions.Impossible("You can't attack outside the map.")
        if self.entity is self.engine.player and not floor.visible[self.dest_xy]:
            raise exceptions.Impossible("You can't see that location.")
        target = self.target_actor
        if target is None:
            raise exceptions.Impossible("Nothing to attack.")
        source = self.entity.x, self.entity.y
        if (not physical.occupiable(floor, source) or not physical.occupiable(floor, self.dest_xy)
                or not physical.contact(floor, source, self.dest_xy)):
            raise exceptions.Impossible("You can't reach that creature.")
        return target

    def perform(self) -> None:
        target = self.validate_target()
        self.entity.appearance.move(self.dx, self.dy)
        damage = self.entity.fighter.power - target.fighter.defense
        floor = self.entity.gamemap
        observed = floor.player_observes_attack(self.entity, target)
        if observed:
            floor.show_attack(self.entity, target, hit=damage > 0)
        attack_desc = f"{self.entity.name.capitalize()} attacks {target.name}"
        if self.entity is self.engine.player:
            attack_color = color.player_atk
        else:
            attack_color = color.enemy_atk
        if damage > 0:
            if observed:
                self.engine.message_log.add_message(
                    f"{attack_desc} for {damage} hit points.", attack_color
                )

            target.fighter.take_damage(damage, attacker=self.entity)
        else:
            if observed:
                self.engine.message_log.add_message(
                    f"{attack_desc} but missed because they suck", attack_color
                )
            target.provoked_by(self.entity)
            from household.alarm import report_aggression
            report_aggression(self.entity, target)


class FixtureAction(ActionWithDirection):
    def perform(self) -> None:
        target = self.blocking_entity
        self.entity.appearance.move(self.dx, self.dy)
        assert target
        if not physical.contact(self.entity.gamemap, (self.entity.x, self.entity.y), self.dest_xy):
            raise exceptions.Impossible("You can't reach that fixture.")
        if isinstance(target, Fixture) and target.mechanism is not None:
            target.mechanism.operate(self.entity)
            return
        raise exceptions.Impossible(f"You can't walk into the {target.name}.")


class MovementAction(ActionWithDirection):
    def __init__(self, entity: Actor, dx: int, dy: int, *, careful: bool = False):
        super().__init__(entity, dx, dy)
        self.careful = careful

    def step_cost(self) -> int | None:
        return physical.step_ticks(
            self.entity.gamemap, (self.entity.x, self.entity.y), self.dest_xy,
            careful=self.careful, ordinary_ticks=self.base_duration,
        )

    def duration(self) -> int:
        cost = self.step_cost()
        return self.entity.action_duration(self.base_duration if cost is None else cost)

    def perform(self) -> None:
        game_map = self.entity.gamemap
        if not game_map.in_bounds(*self.dest_xy):
            self.entity.appearance.move(self.dx, self.dy)
            raise exceptions.Impossible("You can't walk outside the map.")
        if self.step_cost() is None:
            self.entity.appearance.move(self.dx, self.dy)
            raise exceptions.Impossible("Sorry man, I don't think you walk there")
        if self.blocking_entity:
            self.entity.appearance.move(self.dx, self.dy)
            raise exceptions.Impossible("Are you blind? There is a creature RIGHT there")

        source = game_map.furniture_at.get((self.entity.x, self.entity.y))
        destination = game_map.furniture_at.get(self.dest_xy)
        self.entity.move(self.dx, self.dy)
        if self.entity is self.engine.player and destination is not None and destination is not source:
            self.engine.message_log.add_message(f"You climb onto the {destination.offering.kind.value}.")


class ExchangeAction(MovementAction):
    """Exchange places with a willing resident using both physical step rules."""

    def perform(self) -> None:
        target = self.target_actor
        floor = self.entity.gamemap
        source = self.entity.x, self.entity.y
        if (target is None or target.hostile_toward(self.entity) or self.entity.hostile_toward(target)
            or self.step_cost() is None
            or any(e.blocks_movement and e is not self.entity and (e.x, e.y) == source for e in floor.entities)
            or physical.step_ticks(floor, self.dest_xy, source, careful=source in floor.furniture_at,
                                   ordinary_ticks=self.base_duration) is None):
            raise exceptions.Impossible("There isn't room to pass.")
        household = target.household_controller
        if household is not None:
            household.sync()
        self.entity.move(self.dx, self.dy)
        target.move(-self.dx, -self.dy)
        if household is not None:
            household.displaced()


class BumpAction(ActionWithDirection):
    def __init__(self, entity: Actor, dx: int, dy: int, *, careful: bool = False):
        super().__init__(entity, dx, dy)
        self.careful = careful

    def perform(self) -> int:
        action: Action
        target = self.target_actor
        if target:
            if self.entity.hostile_toward(target) or (self.entity is self.engine.player and target.hostile_toward(self.entity)):
                action = MeleeAction(self.entity, self.dx, self.dy)
            elif self.entity is self.engine.player:
                action = ExchangeAction(self.entity, self.dx, self.dy, careful=self.careful)
            else:
                action = MovementAction(self.entity, self.dx, self.dy, careful=self.careful)
        elif self.blocking_entity:
            action = FixtureAction(self.entity, self.dx, self.dy)
        else:
            action = MovementAction(self.entity, self.dx, self.dy, careful=self.careful)
        return action.execute()


class ShootBowAction(ActionWithDirection):
    def perform(self) -> None:
        target = self.target_actor
        if target is None:
            raise exceptions.Impossible("Nothing to shoot.")
        damage = 4
        self.entity.appearance.move(self.dx, self.dy)
        if self.entity.gamemap.player_observes_attack(self.entity, target):
            self.entity.gamemap.show_attack(self.entity, target, hit=True)
            self.engine.message_log.add_message(
                f"{self.entity.name} shoots {target.name} for {damage} damage!", color.enemy_atk,
            )
        target.fighter.take_damage(damage, attacker=self.entity)

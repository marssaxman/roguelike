from __future__ import annotations

from typing import TYPE_CHECKING

from components.base_component import BaseComponent
import color
from exceptions import Impossible

if TYPE_CHECKING:
    from entity import Actor, Fixture, Item

class Mechanism(BaseComponent):
    """A mechanism can be operated by an actor to perform an effect."""
    parent: Fixture

    def __init__(self) -> None:
        pass

    def operate(self, entity: Actor) -> None:
        raise NotImplementedError()


class Cupboard(Mechanism):
    """Give the player the cupboard's contents when they bump it."""

    def __init__(self, item: Item):
        self.contents: Item | None = item

    def operate(self, entity: Actor) -> None:
        if entity is not self.engine.player:
            raise Impossible(f"You can't walk into the {self.parent.name}.")
        item = self.contents
        if item is None:
            raise Impossible("The cupboard is empty.")
        if not entity.inventory.add(item):
            raise Impossible(f"Your pack is full. You leave the {item.name} in the cupboard.")

        self.contents = None
        self.engine.message_log.add_message(f"You take the {item.name} from the cupboard.")


class DownStairs(Mechanism):
    """Descend the stairs to a lower level."""
    def operate(self, entity: Actor) -> None:
        """Move this entity to a lower-level game map."""
        if entity is self.engine.player:
            self.engine.game_world.go_to_prev_level()
            self.engine.message_log.add_message(
                "You descend the staircase.", color.descend
            )
        else:
            self.engine.message_log.add_message(
                f"{entity.name} wants to descend the stairs", color.impossible
            )


class UpStairs(Mechanism):
    """Ascend the stairs to a higher level."""
    def operate(self, entity: Actor) -> None:
        if entity is self.engine.player:
            self.engine.game_world.go_to_next_level()
            self.engine.message_log.add_message(
                "You ascend the staircase.", color.ascend
            )
        else:
            self.engine.message_log.add_message(
                f"{entity.name} wants to ascend the stairs", color.impossible
            )


class DoorOutside(Mechanism):
    """Exit the tower and end the game."""
    def operate(self, entity: Actor) -> None:
        # Only the player can leave the tower.
        if entity is not self.engine.player:
            return
        amulet = None
        if entity.inventory:
            for item in entity.inventory.items:
                # this is a terrible way to identify the amulet!
                # if we introduce locked doors with keys, maybe the amulet
                # could be just a fancy-looking sort of key.
                if item.name == "Bob's life savings":
                    amulet = item
                    break
        if amulet:
            self.engine.win_game()
        else:
            self.engine.message_log.add_message(
                f"The door outside is firmly locked.", color.impossible
            )



class DoorMechanism(Mechanism):
    """The persistent physical state of a door installed in an opening."""

    def __init__(self, *, is_open: bool = False) -> None:
        self.is_open = is_open

    @property
    def position(self) -> tuple[int, int]:
        return self.parent.x, self.parent.y

    def sync(self) -> None:
        self.parent.blocks_movement = not self.is_open
        self.gamemap.transparent[self.position] = self.is_open

    def validate(self, actor: Actor) -> None:
        import furniture_movement as physical

        floor = self.gamemap
        if (actor.gamemap is not floor
                or not physical.occupiable(floor, (actor.x, actor.y))
                or not physical.contact(floor, (actor.x, actor.y), self.position)):
            raise Impossible("You can't reach that door.")
        if not actor.can_operate_doors:
            raise Impossible("You can't operate the door.")
        if any(e.blocks_movement and e is not self.parent and (e.x, e.y) == self.position
               for e in floor.entities):
            raise Impossible("The doorway is occupied.")

    def set_open(self, is_open: bool, *, refresh: bool = True) -> None:
        """Apply a validated operation, optionally within an atomic movement."""
        if not is_open and any(e.blocks_movement and e is not self.parent and (e.x, e.y) == self.position
                               for e in self.gamemap.entities):
            raise Impossible("The doorway is occupied.")
        self.is_open = is_open
        self.sync()
        if refresh:
            self.gamemap.refresh_door_visibility()

    def operate(self, entity: Actor) -> None:
        self.validate(entity)
        self.set_open(not self.is_open)
        if entity is self.engine.player:
            self.engine.message_log.add_message("You open the door." if self.is_open else "You close the door.")

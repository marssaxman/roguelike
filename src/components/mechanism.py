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


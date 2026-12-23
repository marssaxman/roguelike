from __future__ import annotations

from typing import TYPE_CHECKING
import color
from art_ids import SpriteId

from components.appearance import Appearance
from components.base_component import BaseComponent
from render_order import RenderOrder

if TYPE_CHECKING:
    from entity import Actor


class Fighter(BaseComponent):
    parent: Actor

    def __init__(self, hp: int, base_defense: int, base_power: int):
        self.max_hp = hp
        self._hp = hp
        self.base_defense = base_defense
        self.base_power = base_power

    @property
    def hp(self) -> int:
        return self._hp

    @hp.setter
    def hp(self, value: int) -> None:
        self._set_hp(value)

    def _set_hp(self, value: int, attacker: Actor | None = None) -> None:
        if value < self._hp:
            self.parent.rest_ticks = 0
        self._hp = max(0, min(value, self.max_hp))
        if self._hp == 0 and self.parent.ai:
            self.die(attacker)

    @property
    def defense(self) -> int:
        return self.base_defense + self.defense_bonus

    @property
    def power(self) -> int:
        return self.base_power + self.power_bonus

    @property
    def defense_bonus(self) -> int:
        if self.parent.equipment:
            return self.parent.equipment.defense_bonus
        else:
            return 0

    @property
    def power_bonus(self) -> int:
        if self.parent.equipment:
            return self.parent.equipment.power_bonus
        else:
            return 0

    def die(self, attacker: Actor | None = None) -> None:
        if self.engine.player is self.parent:
            death_message = "You are stupid!"
            death_message_color = color.player_die
        else:
            death_message = f"{self.parent.name} is an idiot!"
            death_message_color = color.enemy_die
        self.parent.appearance = Appearance(SpriteId.CORPSE, tint=(191, 0, 0))
        self.parent.blocks_movement = False
        self.parent.ai = None
        if self.parent.combat is not None:
            self.parent.combat.clear_target()
        self.parent.name = f"remains of {self.parent.name}"
        self.parent.render_order = RenderOrder.CORPSE

        if (self.parent is self.engine.player or attacker is self.engine.player
                or self.parent.gamemap.player_sees(self.parent)):
            self.engine.message_log.add_message(death_message, death_message_color)

        if attacker is self.engine.player and attacker is not self.parent:
            self.engine.player.level.add_xp(self.parent.level.xp_given)

    def heal(self, amount: int) -> int:
        if self.hp == self.max_hp:
            return 0

        new_hp_value = self.hp + amount

        if new_hp_value > self.max_hp:
            new_hp_value = self.max_hp

        amount_recovered = new_hp_value - self.hp

        self.hp = new_hp_value

        return amount_recovered


    def take_damage(self, amount: int, attacker: Actor | None = None) -> None:
        previous_hp = self.hp
        self._set_hp(self.hp - amount, attacker)
        if self.hp < previous_hp:
            self.parent.provoked_by(attacker)
            from household.alarm import report_aggression
            report_aggression(attacker, self.parent)

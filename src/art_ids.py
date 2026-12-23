"""Stable art names used by world data and art packs."""

from enum import Enum, IntFlag


class SpriteId(str, Enum):
    MISSING = "placeholder.missing"
    PLAYER = "actor.player"
    RAT = "actor.rat"
    ARMORED_RAT = "actor.armored-rat"
    ORC = "actor.orc"
    SOLDIER = "actor.soldier"
    TROLL = "actor.troll"
    GIANT = "actor.giant"
    ARCHER = "actor.archer"
    WIZARD = "actor.wizard"
    HELPER = "actor.helper"
    BUTLER = "actor.butler"
    COOK = "actor.cook"
    SCULLION = "actor.scullion"
    HOUSEKEEPER = "actor.housekeeper"
    GUEST = "actor.guest"
    SCHOLAR = "actor.scholar"
    ORC_GUEST = "actor.orc-guest"
    DISTINGUISHED_GUEST = "actor.distinguished-guest"
    CAT = "actor.cat"
    CORPSE = "remains.corpse"
    DOOR_HORIZONTAL = "door.horizontal"
    DOOR_VERTICAL = "door.vertical"
    ENTRANCE = "fixture.entrance"
    STAIRS_UP = "fixture.stairs-up"
    STAIRS_DOWN = "fixture.stairs-down"
    PANTRY_SHELVES = "fixture.pantry-shelves"
    KITCHEN_OVEN = "fixture.kitchen-oven"
    KITCHEN_COUNTER = "fixture.kitchen-counter"
    POTION = "item.potion"
    RATION = "item.ration"
    SCROLL = "item.scroll"
    AMULET = "item.amulet"
    BLADE = "item.blade"
    ARMOR = "item.armor"


class Facing(str, Enum):
    LEFT = "left"
    RIGHT = "right"


# Material order is part of seeded room generation. Append new materials.
class FloorMaterial(str, Enum):
    STONE_1 = "stone-1"
    STONE_2 = "stone-2"
    STONE_3 = "stone-3"
    STONE_4 = "stone-4"
    WARM_STONE_1 = "warm-stone-1"
    WARM_STONE_2 = "warm-stone-2"
    WARM_STONE_3 = "warm-stone-3"
    WARM_STONE_4 = "warm-stone-4"
    WOOD_1 = "wood-1"
    WOOD_2 = "wood-2"
    WOOD_3 = "wood-3"
    WOOD_4 = "wood-4"


class WallMaterial(str, Enum):
    BRICK_1 = "brick-1"
    BRICK_2 = "brick-2"
    BRICK_3 = "brick-3"
    BRICK_4 = "brick-4"
    WARM_BRICK_1 = "warm-brick-1"
    WARM_BRICK_2 = "warm-brick-2"
    WARM_BRICK_3 = "warm-brick-3"
    WARM_BRICK_4 = "warm-brick-4"
    ROCK_1 = "rock-1"
    ROCK_2 = "rock-2"
    ROCK_3 = "rock-3"
    ROCK_4 = "rock-4"
    ROCK_5 = "rock-5"
    ROCK_6 = "rock-6"
    ROCK_7 = "rock-7"
    ROCK_8 = "rock-8"
    STRIPE_1 = "stripe-1"
    STRIPE_2 = "stripe-2"
    STRIPE_3 = "stripe-3"
    STRIPE_4 = "stripe-4"
    STRIPE_5 = "stripe-5"
    STRIPE_6 = "stripe-6"
    STRIPE_7 = "stripe-7"
    STRIPE_8 = "stripe-8"
    STRIPE_9 = "stripe-9"
    STRIPE_10 = "stripe-10"
    STRIPE_11 = "stripe-11"
    STRIPE_12 = "stripe-12"


class Neighbors(IntFlag):
    SOUTH = 1
    EAST = 2
    NORTH = 4
    WEST = 8

"""Roles, apparent ancestry and compatible appearances for household residents."""
from dataclasses import dataclass
from enum import Enum

from numpy.random import Generator

from art_ids import SpriteId


class Category(str, Enum):
    DOMESTIC = "domestic staff"
    KITCHEN = "kitchen staff"
    ADMINISTRATION = "administrative staff"
    TRADES = "tradespeople"
    GUEST = "ordinary guests"
    DISTINGUISHED = "distinguished guests"
    SCHOLARLY = "scholarly visitors"
    MAGICAL = "magical visitors"
    ANIMAL = "domestic animals"


class Species(str, Enum):
    HUMAN = "human"
    ELF = "elf"
    DWARF = "dwarf"
    GOBLIN = "goblin"
    ORC = "orc"
    GNOME = "gnome"
    FAIRY = "fairy"
    CAT = "cat"


class Role(str, Enum):
    BUTLER = "Butler"
    HOUSEKEEPER = "Housekeeper"
    FOOTMAN = "Footman"
    VALET = "Valet"
    SERVANT = "Domestic servant"
    COOK = "Cook"
    SCULLION = "Scullion"
    CELLARER = "Cellarer"
    CLERK = "Clerk"
    APPRENTICE = "Apprentice"
    CHAMBERLAIN = "Chamberlain"
    TRADESPERSON = "Tradesperson"
    GARDENER = "Gardener"
    MERCHANT = "Merchant"
    GUEST = "House guest"
    RELATION = "Poor relation"
    NEWLYWED = "Newlywed"
    PATRON = "Patron"
    DIGNITARY = "Dignitary"
    PRINCE = "Prince"
    NOBLE = "Noble guest"
    SCHOLAR = "Visiting scholar"
    TUTOR = "Tutor"
    ANTIQUARIAN = "Antiquarian"
    MAGICIAN = "Magician"
    OCCULTIST = "Occultist"
    FAIRY_GUEST = "Fairy guest"
    CAT = "House cat"


ROLE_GROUPS = {
    Category.DOMESTIC: (Role.BUTLER, Role.HOUSEKEEPER, Role.FOOTMAN, Role.VALET, Role.SERVANT),
    Category.KITCHEN: (Role.COOK, Role.SCULLION, Role.CELLARER),
    Category.ADMINISTRATION: (Role.CLERK, Role.APPRENTICE, Role.CHAMBERLAIN),
    Category.TRADES: (Role.TRADESPERSON, Role.GARDENER, Role.MERCHANT),
    Category.GUEST: (Role.GUEST, Role.RELATION, Role.NEWLYWED),
    Category.DISTINGUISHED: (Role.PATRON, Role.DIGNITARY, Role.PRINCE, Role.NOBLE),
    Category.SCHOLARLY: (Role.SCHOLAR, Role.TUTOR, Role.ANTIQUARIAN),
    Category.MAGICAL: (Role.MAGICIAN, Role.OCCULTIST, Role.FAIRY_GUEST),
    Category.ANIMAL: (Role.CAT,),
}
ROLE_CATEGORY = {role: category for category, roles in ROLE_GROUPS.items() for role in roles}
HUMANOID_CATEGORIES: tuple[Category, ...] = tuple(category for category in ROLE_GROUPS if category != Category.ANIMAL)
DISTINCTIVE_ROLES = frozenset((Role.BUTLER, Role.HOUSEKEEPER, Role.COOK, Role.CHAMBERLAIN,
                               Role.PATRON, Role.DIGNITARY, Role.PRINCE, Role.FAIRY_GUEST))


@dataclass(frozen=True)
class ResidentIdentity:
    role: Role
    species: Species

    @property
    def category(self) -> Category:
        return ROLE_CATEGORY[self.role]

    @property
    def name(self) -> str:
        if self.species in (Species.HUMAN, Species.CAT) or self.role == Role.FAIRY_GUEST:
            return self.role.value
        adjective = {Species.ELF: "Elven", Species.DWARF: "Dwarven", Species.GOBLIN: "Goblin",
                     Species.ORC: "Orc", Species.GNOME: "Gnomish", Species.FAIRY: "Fairy"}[self.species]
        occupation = {Role.GUEST: "guest", Role.SCHOLAR: "scholar"}.get(self.role, self.role.value.lower())
        return f"{adjective} {occupation}"


@dataclass(frozen=True)
class CastAppearance:
    sprite: SpriteId
    species: Species
    roles: tuple[Role, ...]


CAST = (
    CastAppearance(SpriteId.BUTLER, Species.HUMAN, (Role.BUTLER, Role.VALET, Role.CHAMBERLAIN)),
    CastAppearance(SpriteId.COOK, Species.HUMAN, (Role.COOK, Role.SCULLION)),
    CastAppearance(SpriteId.SCULLION, Species.GOBLIN, (Role.SCULLION, Role.COOK, Role.SERVANT, Role.TRADESPERSON)),
    CastAppearance(SpriteId.HOUSEKEEPER, Species.HUMAN, (Role.HOUSEKEEPER, Role.SERVANT, Role.RELATION)),
    CastAppearance(SpriteId.PLAYER_88, Species.DWARF, (Role.CELLARER, Role.COOK, Role.TRADESPERSON, Role.MERCHANT)),
    CastAppearance(SpriteId.PLAYER_2, Species.HUMAN, (Role.FOOTMAN, Role.SERVANT, Role.APPRENTICE, Role.GUEST)),
    CastAppearance(SpriteId.PLAYER_10, Species.HUMAN, (Role.VALET, Role.BUTLER, Role.CHAMBERLAIN, Role.GUEST)),
    CastAppearance(SpriteId.PLAYER_11, Species.HUMAN, (Role.GARDENER, Role.SERVANT, Role.TRADESPERSON)),
    CastAppearance(SpriteId.HUMANOID_66, Species.GOBLIN, (Role.CLERK, Role.APPRENTICE, Role.GUEST, Role.SCHOLAR)),
    CastAppearance(SpriteId.HUMANOID_48, Species.HUMAN, (Role.APPRENTICE, Role.CLERK, Role.SERVANT, Role.RELATION)),
    CastAppearance(SpriteId.GUEST, Species.HUMAN, (Role.GUEST, Role.RELATION, Role.VALET)),
    CastAppearance(SpriteId.HUMANOID_50, Species.HUMAN, (Role.RELATION, Role.GUEST, Role.SERVANT, Role.GARDENER)),
    CastAppearance(SpriteId.ORC_GUEST, Species.ORC, (Role.GUEST, Role.FOOTMAN, Role.TRADESPERSON, Role.CELLARER)),
    CastAppearance(SpriteId.PLAYER_33, Species.HUMAN, (Role.NEWLYWED, Role.GUEST, Role.NOBLE)),
    CastAppearance(SpriteId.PLAYER_35, Species.HUMAN, (Role.TRADESPERSON, Role.MERCHANT, Role.CHAMBERLAIN, Role.GUEST, Role.ANTIQUARIAN)),
    CastAppearance(SpriteId.PLAYER_7, Species.HUMAN, (Role.CHAMBERLAIN, Role.GUEST, Role.PATRON, Role.NOBLE)),
    CastAppearance(SpriteId.HUMANOID_53, Species.HUMAN, (Role.PATRON, Role.DIGNITARY, Role.PRINCE)),
    CastAppearance(SpriteId.DISTINGUISHED_GUEST, Species.HUMAN, (Role.DIGNITARY, Role.PRINCE, Role.NOBLE, Role.PATRON)),
    CastAppearance(SpriteId.HUMANOID_67, Species.GOBLIN, (Role.PRINCE, Role.DIGNITARY, Role.PATRON, Role.NOBLE)),
    CastAppearance(SpriteId.SCHOLAR, Species.HUMAN, (Role.SCHOLAR, Role.TUTOR, Role.ANTIQUARIAN, Role.MAGICIAN, Role.OCCULTIST)),
    CastAppearance(SpriteId.HUMANOID_81, Species.GNOME, (Role.MAGICIAN, Role.OCCULTIST, Role.SCHOLAR, Role.TUTOR)),
    CastAppearance(SpriteId.HUMANOID_120, Species.HUMAN, (Role.OCCULTIST, Role.MAGICIAN, Role.ANTIQUARIAN)),
    CastAppearance(SpriteId.HUMANOID_25, Species.FAIRY, (Role.FAIRY_GUEST, Role.NOBLE, Role.GUEST)),
    CastAppearance(SpriteId.PLAYER_63, Species.ELF, (Role.GUEST, Role.NOBLE, Role.PATRON, Role.VALET)),
    CastAppearance(SpriteId.PLAYER_56, Species.ELF, (Role.SCHOLAR, Role.TUTOR, Role.MAGICIAN, Role.OCCULTIST)),
    CastAppearance(SpriteId.PLAYER_67, Species.ELF, (Role.TRADESPERSON, Role.MERCHANT, Role.CLERK, Role.GUEST, Role.CHAMBERLAIN)),
    CastAppearance(SpriteId.PLAYER_92, Species.DWARF, (Role.TRADESPERSON, Role.GARDENER, Role.CLERK, Role.GUEST, Role.CELLARER)),
    CastAppearance(SpriteId.PLAYER_95, Species.DWARF, (Role.NOBLE, Role.DIGNITARY, Role.MAGICIAN, Role.SCHOLAR, Role.MERCHANT)),
    CastAppearance(SpriteId.PLAYER_99, Species.ORC, (Role.HOUSEKEEPER, Role.CLERK, Role.NOBLE, Role.PATRON, Role.MAGICIAN)),
    CastAppearance(SpriteId.HUMANOID_65, Species.GOBLIN, (Role.CLERK, Role.SCHOLAR, Role.COOK, Role.BUTLER)),
    CastAppearance(SpriteId.HUMANOID_83, Species.GNOME, (Role.PRINCE, Role.DIGNITARY, Role.PATRON, Role.NOBLE)),
)
HOUSE_CAT = CastAppearance(SpriteId.CAT, Species.CAT, (Role.CAT,))
APPEARANCES_BY_ROLE = {
    role: tuple(appearance for appearance in (*CAST, HOUSE_CAT) if role in appearance.roles)
    for role in Role
}


def cast_role(category: Category, rng: Generator, used: set[SpriteId],
              counts: dict[Role, int]) -> tuple[Role, CastAppearance]:
    available = {role: tuple(a for a in APPEARANCES_BY_ROLE[role] if a.sprite not in used)
                 for role in ROLE_GROUPS[category]}
    roles = [role for role, appearances in available.items() if appearances] or list(available)
    weights = [.12 if role in DISTINCTIVE_ROLES and counts.get(role, 0) else 1. for role in roles]
    role = roles[int(rng.choice(len(roles), p=[weight / sum(weights) for weight in weights]))]
    appearances = available[role] or APPEARANCES_BY_ROLE[role]
    appearance = appearances[int(rng.integers(len(appearances)))]
    used.add(appearance.sprite)
    counts[role] = counts.get(role, 0) + 1
    return role, appearance

from components.ai import Passive, Epic_friend
from components.combat import RangedCombat, MeleeCombat
from components import consumable, equippable, mechanism
from components.equipment import Equipment
from components.fighter import Fighter
from components.inventory import Inventory
from components.level import Level
from art_ids import SpriteId
from components.appearance import Appearance
from entity import Actor, CreatureKind, Item, Fixture


player = Actor(
    appearance=Appearance(SpriteId.PLAYER),
    name="Player",
    protected=False,
    ai_cls=Passive,
    equipment=Equipment(),
    fighter=Fighter(hp=30, base_defense=1, base_power=2),
    inventory=Inventory(capacity=10),
    level=Level(level_up_base=200),
)

orc = Actor(
    appearance=Appearance(SpriteId.ORC),
    name="Orc",
    can_report=True,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    equipment=Equipment(),
    fighter=Fighter(hp=10, base_defense=0, base_power=3),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=35),
)

troll=Actor(
    appearance=Appearance(SpriteId.TROLL),
    name="Troll",
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    equipment=Equipment(),
    fighter=Fighter(hp=16, base_defense=0, base_power=4),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=100),
)

rat=Actor(
    appearance=Appearance(SpriteId.RAT),
    name="Rat",
    protected=False,
    creature_kind=CreatureKind.RAT,
    can_operate_doors=False,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=4, base_defense=0, base_power=3),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=10)
)

guard = Actor(
    appearance=Appearance(SpriteId.GUARD),
    name="Guard",
    protected=True, can_report=True, security=True,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=12, base_defense=1, base_power=4),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=40),
)

archer=Actor(
    appearance=Appearance(SpriteId.ARCHER),
    name="Archer",
    protected=True, can_report=True, security=True,
    ai_cls=Passive,
    combat=RangedCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=3, base_defense=0, base_power=2), # This damage is ranged
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=40)
)

wizard=Actor(
    appearance=Appearance(SpriteId.WIZARD, tint=(255, 0, 255)),
    name="Wizard",
    can_report=True,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=6, base_defense=0, base_power=0), # The power doesn't matter, It's based on the spells she uses.
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=50)
)

silly=Actor(
    appearance=Appearance(SpriteId.HELPER, tint=(255, 0, 255)),
    name="Helper",
    # A companion of the burglar, outside Bob's household.
    protected=False,
    ai_cls=Epic_friend,
    fighter=Fighter(hp=10, base_defense=0, base_power=3),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=0)
)

armored_rat=Actor(
    appearance=Appearance(SpriteId.ARMORED_RAT),
    name="Armored Rat",
    protected=False,
    creature_kind=CreatureKind.ARMORED_RAT,
    can_operate_doors=False,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=8, base_defense=1, base_power=4),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=30)

)

soldier=Actor(
    appearance=Appearance(SpriteId.SOLDIER),
    name="Soldier",
    protected=True, can_report=True, security=True,
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=20, base_defense=1, base_power=6),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=30)

)

giant=Actor(
    appearance=Appearance(SpriteId.GIANT),
    name="Giant",
    ai_cls=Passive,
    combat=MeleeCombat(),
    hostile_to_player=True,
    fighter=Fighter(hp=30, base_defense=0, base_power=8),
    equipment=Equipment(),
    inventory=Inventory(capacity=0),
    level=Level(xp_given=30)

)

confusion_scroll = Item(
    appearance=Appearance(SpriteId.SCROLL, tint=(207, 63, 255)),
    name="Confusion Scroll",
    consumable=consumable.ConfusionConsumable(number_of_turns=10),
)

fireball_scroll = Item(
    appearance=Appearance(SpriteId.SCROLL, tint=(255, 0, 0)),
    name="Fireball Scroll",
    consumable=consumable.FireballDamageConsumable(damage=12, radius=3),
)

health_potion = Item(
    appearance=Appearance(SpriteId.POTION, tint=(127, 0, 255)),
    name="Health Potion",
    consumable=consumable.HealingConsumable(amount=4),
)

ration = Item(
    appearance=Appearance(SpriteId.RATION),
    name="Ration",
    consumable=consumable.HealingConsumable(amount=4),
)

pantry_cupboard = Fixture(
    appearance=Appearance(SpriteId.PANTRY_SHELVES),
    name="Pantry cupboard",
    mechanism=mechanism.Cupboard(ration),
)

Death_Scroll = Item(
    appearance=Appearance(SpriteId.SCROLL, tint=(255, 255, 0)),
    name="Death Scroll",
    consumable=consumable.DeathDamageConsumable(damage=20, maximum_range=5)
)

dagger = Item(
    appearance=Appearance(SpriteId.BLADE, tint=(0, 191, 255)),
    name="Dagger",
    equippable=equippable.Dagger(),
)

sword = Item(
    appearance=Appearance(SpriteId.BLADE, tint=(0, 191, 255)),
    name="Sword",
    equippable=equippable.Sword()
)

leather_armor = Item(
    appearance=Appearance(SpriteId.ARMOR, tint=(139, 69, 19)),
    name="Leather Armor",
    equippable=equippable.LeatherArmor(),
)

chain_mail = Item(
    appearance=Appearance(SpriteId.ARMOR, tint=(139, 69, 19)),
    name="Chain Mail",
    equippable=equippable.ChainMail(),
)

door_outside = Fixture(
    appearance=Appearance(SpriteId.ENTRANCE, tint=(128, 128, 128)),
    name="tower entrance",
    mechanism=mechanism.DoorOutside(),
)

downward_stairs = Fixture(
    appearance=Appearance(SpriteId.STAIRS_DOWN),
    name="downward stairs",
    mechanism=mechanism.DownStairs(),
)

upward_stairs = Fixture(
    appearance=Appearance(SpriteId.STAIRS_UP),
    name="upward stairs",
    mechanism=mechanism.UpStairs(),
)

amulet_of_yendor = Item(
    appearance=Appearance(SpriteId.AMULET),
    name="Bob's life savings",
)

# Original brainstorm

The [game design](../design.md) and [castle planner](../castle.md) carry
these ideas forward. The building notes below predate the working top-down
pyramid. Room lists, furniture, creature habits and speculative mechanics
remain a source of ideas. See the [backlog](../../README.md#pick-up-development)
for planned work.


* Generating the building *

Before creating doors, create some irregular rooms
Until some irregularity-threshold is reached, if there are more than some minimum number of rooms...
Pick a room at random, then pick its largest wall
Delete that wall and join with the adjacent room
- Create a new room with a new ID, merge in all the tiles from both rooms and the wall
- Collect all the walls adjoining the old rooms
- Remap them with the new room ID
- Iterate through the neighboring rooms
- Update the list of neighbors to drop either or both of the old IDs and add the new one
- Tombstone the old room objects by setting id to zero


Create levels from the bottom up:
Save the perimeter void-outline of the first level created
When creating the second level, constrain it to fit within the same outline
This may result in irregular perimeter rooms - good!
At some predictable rate, reduce the area the grid covers, toward the center
Upper floors will tend to be smaller *and* fit within the older floors

After generating all the levels, compute a stairway path
Place an entry point on the first level:
Pick the longest wall along the bottom perimeter
Place the entry point in its center (the entry point functions as a locked door)
Place an exit point on the last level:
Pick the largest room to be Bob's lair
Pick the furthest room to contain the last stairwell

Now, generate stairs pairwise between levels:
For each level, generate a mask of all possible stairwell locations
For each pair of levels, AND the masks together
(What to do if the mask is empty?)
Pick a number of stairs: at least 1, occasionally 2, rarely 3
Generate that many stair pairs in the two levels
Repeat until all levels are connected
Prefer stair locations surrounded by 3 walls, then 2, then 1... open areas are last resort


* Pathing

Try to route players through more of a level than not.
If the shortest path from entry to exit passes through fewer than X% of rooms, complicate it
We probably can't safely add walls or delete doors at this point... 
...but we can block a path by locking the door and putting the key somewhere off the path
...and we can make the shorter path harder to find by making the doors hidden

Entity placement within a room must respect pathing too
- Do not place furniture in any square which MUST be traversed between any two door pairs
- Do not place creatures in a square adjacent to a door

Sometimes pick one dead-end room in a level and turn it into a secret treasury
This is an excuse to have magic items and high-level weapons hidden around in unlikely places
Secrets might be...
    the door is locked and the key is hidden somewhere
    the door is invisible until searched for
    the door is blocked by a shelf/wardrobe which must be moved
    secret passage behind the back of an immovable wardrobe
    secret passage through a hearth (better not be lit when you try!)
    door can only be opened from inside, must use some "ghostform" magic to get in
    perhaps the existence of a secret room can be guessed at by the void shape in the map
    ...or a scroll of magic mapping


 
* Types of rooms *

Rooms should have different purposes, which govern the types of items found in them
Rooms may vary in formality and in general role
Rooms may be MUNDANE, MILITARY, PRIVATE, FORMAL, CLERICAL, ARCANE, REGAL
Mundane rooms:
    - Closet (shelf)
    - Privy (toilet, drain (+spigot?), basin, soap)
    - Washroom (mop, bucket, broom, drain+spigot, soap, rags, garbage can)
    - Laundry (bucket, drain+spigot, workbench, drying rack, hearth)
    - Scullery (workbench, drain+spigot, bucket, mop, sink, kettle)
    - Kitchen (workbench, shelf, crock, pan, pot, knife, spoon, bucket, hearth, sink, kettle)
    - Larder (workbench, shelf, meat, butter, potato, vegetable)
    - Pantry (flour, beans, bread, sugar, shelf, workbench)

Military rooms:
    - Barracks (beds, cabinets, arranged in an orderly fashion)
    - Mess hall (tables arranged in an orderly fashion)
    - Guardroom (table, chairs)
    - Armory (shelf, workbench, weapons, armor)
    - Watchpost (small room, maybe unfurnished?)
    - Dungeon

Private rooms:
    - Bedroom (bed, bureau, cabinet, table, chair)
    - Sitting room (chairs, tables, bookshelves)
    - Wardrobe (bureau, cabinet, shelf, mirror)

Formal rooms: [decorated with statues, candelabra, vases, art on walls]
    - Hall (chairs, fireplace, fountain)
    - Dining room (large table with chairs, cabinets, shelves)
    - Parlor (large chairs, small tables, bookshelves, cabinets)
    - Gallery (art, bookshelves)

Clerical rooms:
    - Study (desk, chair, bookshelves, cabinets)
    - Office (multiple desks & chairs, tables, cabinets, etc)
    - Library (bookshelves, chairs)
    - Courtroom

Arcane rooms:
    - Workshop (workbench, supplies, books, sink, drain, cabinets)
    - Laboratory (large workshop with extra apparatus)
    - Divination room (orb, bell, mirror, talisman, table, font)
    - Ritual chamber (divination supplies plus altar, throne, amulet, etc)

Regal rooms:
    - Feasting hall (large tables, many chairs, high table, throne, great hearth)
    - Audience hall (chairs, throne, fireplace)
    - Bed chamber (large bed, maybe some chairs, cabinet, small hearth)
    - Treasury

Bob's room is a regally decorated ritual chamber.
The entry room is a regally decorated hallway.


Idea: floor decorations correlate with formality
More-humble rooms have plain grey floors, fancier rooms get color, fanciest get carpets
Wall hanging tapestries? 
Maybe add two types of walls, stone and wood: fancier rooms are more likely to have wood walls



* CREATURES *

Five general classes of creatures
VERMIN - wild animals roaming for their own reasons
PETS - domestic service animals, war-companions, etc
STAFF - intelligent creatures who work in the tower
BOSSES - workers with responsibility who order staff around
LORDS - the owners and inhabitants of the tower, of whom Bob is chief
Perhaps creatures also range from mundane to magical?
Rats can enter and exit through drains, and they can pass through closed doors





* GAME MECHANICS *

Sneaking around should be important
Sneaking is a slow, quiet move which is less likely to attract attention
Hold shift while moving to move stealthily
Hold shift while resting to hide in place
Furniture serves as partial cover: if you are hiding or moving stealthily, it counts, but
if you are walking normally, it won't
Furniture does not serve as cover for audio-based alerts, only for line of sight
If you sneak through a door, the door closes behind you, otherwise you have to close it yourself

Smaller furniture is movable, larger and special-purpose furniture probably is not
Single-square chairs, tables, and shelves can be pushed around
If you position furniture in front of a door, enemies can still get in diagonally
But if you push furniture *into* a closed door, that blocks the door

Possible to break down a locked/blocked door? Hmmmm
Possible to set furniture/furnishings on fire? Hmmmm




Religious system: there are gods
You may pray to a god to curry its favor
Favor of a god improves your odds when doing something the god cares about
Disfavor of the god, contrariwise
Shrines to various gods exist; one can make offerings to show devotion
Amulets/symbols of gods can be carried and worn, to show devotion
Exclusivity shows devotion too (wearing many amulets is useless)
Devotion to a god increases the likelihood of prayers being heard
Perhaps one doesn't know about all the gods at first, and reading adds
knowledge of gods' natures?
Some gods are rivals, and disfavor their rivals' devotees


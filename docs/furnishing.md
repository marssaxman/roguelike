# Furnishing the Tower

The room-local mechanism selected in the completed furnishing research
is described in [Local furnishing](local-furnishing.md). The selected
H2 activity distribution and placement catalogue are now active in the
[playable game](furnished-game.md). This original design note describes
the broader direction of the furnishing system.

## Intent

Bob lives in a magnificent, extravagantly furnished ten-story castle. It is not a dungeon disguised by decorative tiles: it is Bob's home, a place where people live and work, where wealth has accumulated, and where a burglar is emphatically not supposed to be.

The furnishing system should express three aspects of the game's identity:

- **A coherent place:** rooms, furnishings, materials and possessions make sense in relation to the building and its inhabitants.
- **A great deal of personality:** Bob's wealth, tastes, eccentricities and occasional absurdities are apparent in the surroundings. The tower should be a pleasure to discover.
- **A living household:** furnishings and possessions provide opportunities for inhabitants to pursue their interests and for the player to exploit, disrupt or misdirect their activities.

The creative interest is in simple rules whose interactions yield surprising results, not in a huge collection of individually authored rooms or scripted scenarios.

This is a living design note, not an implementation specification or a list of committed features. It describes a direction for the game, with nearer-term priorities separated from long-term possibilities. Its integration with the existing tower, floor and room planners should be informed by those systems rather than assuming a particular implementation.

## Furnish for a purpose

The available artwork must not determine what exists in the world. Design proceeds in the other direction:

1. Why does this room exist?
2. Who uses it, and what do they do here?
3. What furnishings and possessions facilitate those activities?
4. What spatial relationships make those objects useful?
5. What choices of materials, decorative finishes and luxuries express the character of this particular household?
6. How do we represent the result on screen?

DawnLike is useful for the last step. It is not a source of requirements for the others.

A room should feel like a particular instance of a familiar kind of place, rather than a collection of independent random decorations. A library needs access to books and somewhere to read. A dining room needs to accommodate diners and service. A kitchen needs work surfaces, places to store ingredients and ways to prepare food. Those requirements are a better basis for procedural generation than a list of sprites to scatter around an unoccupied rectangle.

A room may support several purposes, and a furnishing arrangement may appear in more than one kind of room. A reading nook could be part of a bedroom, a library, a study or a landing overlooking a grand hall.

## Furniture as spatial and functional objects

It is useful to distinguish three aspects of furniture, whether or not they are represented as separate structures in the implementation:

- **Geometry:** footprint, orientation, occupied cells, accessible sides and any associated space required for use.
- **Appearance:** shape, material, finish, upholstery, ornament and visible state.
- **Function:** the activities the object supports, its contents, and the ways characters may interact with it.

These are related without being identical. A magnificent mahogany table and a plain kitchen table may serve essentially the same function. A writing desk, a breakfast table and a banquet table may share geometric concepts while differing in proportions, context and appropriate contents.

Some furniture consists of one tile; some may occupy several. Where practical, the appearance of a multi-tile object should be composable from reusable art rather than requiring unique sprites for every possible size. An elongated table, a bank of bookcases, a row of cabinets, a carpet runner and a pew are natural examples.

An arrangement can be more meaningful than any one object. A table with surrounding chairs becomes a place to dine; an armchair beside a lamp and a bookshelf becomes a reading nook; a pedestal displaying a rare object becomes a point of interest in a gallery.

### Placement

Favor rules that arrange furnishings relative to architectural features and to one another:

- Place wall-oriented furnishings against suitable walls, with their usable sides facing accessible space.
- Fit tables and other central arrangements into the available space, allowing for chairs and circulation.
- Preserve access to doors, stairs, exits and other important destinations.
- Account for the space needed to approach or use an object, not only the space occupied by the object itself.
- Leave appropriate open space; a richly furnished room need not be packed solid.
- Use symmetry, axes, repetition and focal points where appropriate to a room's purpose and aesthetic character.
- Vary arrangements according to the room's dimensions and shape, rather than forcing a fixed template into every instance.

A potentially useful approach is to place functionally important objects or groups first, then complementary furniture, then optional decoration and possessions. A failed optional placement can simply be skipped. Failure to place a necessary arrangement may call for a smaller configuration, a different arrangement or a different room assignment, depending on the capabilities of the planner.

Keep the distinction between intended use and actual traversability clear. A reserved approach space may be an important generation constraint without becoming an impassable tile in play. Likewise, some objects might be passable, movable, climbable or otherwise interactable rather than behaving as walls.

## The contents of a room

Objects belong in context. A surface, container or display location is an opportunity to place possessions that make sense there:

| Context | Plausible contents |
| --- | --- |
| Dining table | Plates, glasses, food, candles, serving dishes |
| Writing desk | Books, correspondence, ink, keys, accounts |
| Kitchen workbench | Ingredients, cookware, utensils |
| Bedside table | Lamp, book, personal possessions |
| Cabinet or wardrobe | Clothing, linens, tableware, concealed valuables |
| Gallery pedestal | Sculpture, curiosities, precious objects |
| Pantry shelves | Provisions, jars, bottles, baskets |
| Butler's station | Keys, serving implements, household records |

The distinction between furnishing and possession matters in a game about burglary. In the longer term, objects that are visibly present may also be objects that can be picked up, moved, consumed, broken, hidden or stolen. Their locations should not merely be painted into background tiles if an interaction is expected.

That does not mean every decorative detail needs to be a simulated entity. It is reasonable to begin with simplified representations of surface clutter and container contents. The important thing is not to foreclose interaction with possessions that have gameplay significance.

## Interior design and decorative coherence

Bob's wealth should be conveyed by more than the number of valuable items lying around. Architectural finishes, furniture, textiles, decorative objects and their arrangements should collectively create a sense of extravagant domestic comfort.

Rather than independently choosing random colors and materials for every object, generate a coherent scheme for a room, suite, floor or functional area. Individual furnishings can draw from that scheme with controlled variation. Rooms may share a family resemblance, while particular occupants, uses or remodeling histories introduce differences.

Possible scheme dimensions include:

- Wall finishes and trim: masonry, plaster, wallpaper, paneling.
- Flooring: stone, marble, brick, planks, parquet, decorative tile.
- Wood and metal finishes for furniture and fittings.
- Upholstery, bedding, carpets and other textiles.
- Palette, pattern, ornament and decorative richness.

For example:

- **Bob's apartments:** dark wood, burgundy velvet, gilded details, expensive rugs.
- **Guest apartments:** lighter wood, sage upholstery, cream walls and brass fittings.
- **Servants' quarters:** plain timber, simple textiles, utilitarian fittings.
- **Ceremonial halls:** polished marble, rich blue carpeting, gold ornament and monumental statuary.

These are examples of possible generated schemes, not prescribed assignments to particular floors. A hierarchy of spaces and their inhabitants can provide clues to where things of interest might be found.

Modular artwork and palette variations should give us a rich vocabulary of coherent surfaces and furniture without requiring every combination to be drawn separately.

## A household, not just a collection of rooms

These are illustrative room families and furnishing possibilities. They are not a required room catalog or a fixed floor plan.

| Room family | Characteristic furnishings and possessions |
| --- | --- |
| Entrance and reception | Benches, console tables, runners, statues, portraits |
| Drawing room and parlor | Settees, upholstered chairs, occasional tables, fireplace |
| Dining room and banquet hall | Tables, chairs, sideboards, tableware, serving carts |
| Library and study | Bookshelves, writing desks, armchairs, lamps, correspondence |
| Bedroom and dressing room | Beds, wardrobes, dressers, mirrors, nightstands, linens |
| Kitchen and pantry | Ranges, workbenches, sinks, cabinets, food, utensils |
| Laundry and service rooms | Wash tubs, cleaning supplies, baskets, linens |
| Bathroom | Tub, basin, towels, commode |
| Gallery and curiosity room | Paintings, pedestals, statues, specimens, display cases |
| Music and recreation | Instruments, card tables, billiards, games, seating |
| Conservatory and garden | Planters, ornamental plants, fountains, garden seating |
| Chapel | Pews, altar, religious art, candles |
| Storage and wine cellar | Shelves, barrels, crates, chests, provisions |
| Armory and guard rooms | Racks, equipment, seating, lockers |
| Treasury | Safes, chests, secure access, valuable collections |

Bob's particular enthusiasms offer room for humor: a collection of self-aggrandizing portraits, an ornate aquarium, a ludicrously oversized dining table, a room full of valuable but pointless curiosities, or peacocks strolling about where peacocks have no business being. Such things are possibilities, not established facts about Bob. Preserve opportunities for Malcolm's humor and for the generator to produce its own absurdities.

Distinguish between the showpiece rooms and the infrastructure that keeps them functioning. A formal dinner implies a kitchen, supplies, utensils and people who prepare and serve it. The contrast between upstairs magnificence and the work of maintaining it makes the household more believable and creates interesting routes and reasons for inhabitants to circulate.

## Furnishings as gameplay infrastructure

Ultimately, the inhabitants should use the household independently of the player. Furniture provides destinations, resources and affordances for their interests and routines.

Potential interactions include:

- A bed offers sleep; a chair and book offer relaxation; a dining arrangement offers somewhere to eat or socialize.
- A workstation attracts a character performing a task.
- A wardrobe provides storage and may offer a hiding place.
- A lit fireplace provides light and possibly warmth.
- A carpet absorbs sound; a creaky floor betrays movement.
- A musical instrument creates noise and draws attention.
- A dropped or broken object causes a disturbance.
- A cabinet stores supplies somebody may need later.
- A missing possession may become apparent to somebody who uses it, cleans around it or accounts for it.

The most interesting situations arise when independent rules intersect. A cook searches for a missing ladle just as a burglar attempts to sneak through the kitchen; a guard becomes distracted by a dog investigating food; a housekeeper notices that somebody has moved an ornamental vase. These are examples of desirable emergent outcomes, not events to script.

Avoid requiring a comprehensive domestic simulation before ordinary play becomes fun. Start with the limited interactions that create useful decisions for the burglar and believable reasons for inhabitants to move. Add deeper needs, jobs and object interactions where they improve the game.

## Artwork strategy

DawnLike is a useful temporary asset library. It has ample masonry, doors, carpets, books, containers, statuary, provisions, treasure and character sprites, but its furnishings are oriented toward dungeon adventures rather than comfortable, wealthy domestic life. Important gaps include upholstered furniture, domestic storage, kitchen and bathroom fixtures, paintings, decorative architectural finishes and substantial musical instruments.

In the long term, the game should have a coherent original 32x32 visual vocabulary, as Malcolm wants. The artwork's development should not constrain the game design in the meantime.

- Use existing DawnLike sprites, repurposed sprites, rough placeholders or glyphs for objects whose final artwork does not yet exist.
- Do not invest heavily in creating polished DawnLike-compatible extensions that we expect to discard.
- Identify graphics by their intended world meaning rather than embedding the identity of a particular source tile into the game logic.
- Let actual gameplay and generation work establish the requirements for new art: footprints, orientations, visible states, material variants, modular components and readability.
- Explore original art in a small vertical slice (for example, one magnificent library), establishing palette, perspective, proportions, tile composition and visual style before attempting a comprehensive replacement.
- Where it proves useful, generate variations from a modest number of base forms, material ramps, pattern families and interchangeable details.

A reference library and an evolving list of missing semantic sprites may help the artwork effort. The choice of specific rendering, asset mapping and generation mechanisms is an implementation matter, to be reconciled with the existing graphics architecture.

For as long as DawnLike artwork is used or distributed, retain its required attribution to DragonDePlatino and DawnBringer (CC-BY 4.0).

## Near-term priorities

The immediate goal is a genuinely fun burglary game, not a complete castle simulator or art production system.

A sensible progression, subject to the current state of the game:

1. Generate a small number of recognizable functional room arrangements within the existing procedural floor plans.
2. Preserve circulation, meaningful access to furniture, and the viability of navigating and escaping.
3. Introduce contextually appropriate furnishings, containers and loot, making rooms worth exploring.
4. Add coherent decorative variation so that rooms and floors acquire distinctive character.
5. Expand a limited set of furniture interactions as needed to support stealth, theft, deception and inhabitants' routines.
6. Develop the original art incrementally, in parallel where practical.

Do not turn speculative future affordances into mandatory features or construct a general-purpose simulation framework in anticipation of them. It should be possible to begin with simple furniture categories and modest placement rules, then refine those rules against the actual generated rooms and experience of playing the game.

A useful test for any addition is: does this make Bob's castle more believable, more interesting to explore, or more fun to burgle? Ideally it does at least two of those things.

## References

- DawnLike: https://opengameart.org/content/dawnlike-16x16-universal-rogue-like-tileset-v10
- Indexed DawnLikeAtlas catalog: https://tommyettinger.github.io/DawnLikeAtlas/

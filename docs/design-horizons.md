# Tower of Bob — design horizons

*Ideas worth keeping · December 2026*

Somewhere in Bob's castle is a library with an enormous table for spreading out maps. Nobody asked the interior decorator to make a place to eat. Nevertheless, the table has two usable seats. Someone is going to bring their lunch in here.

We nearly lost that library. Removing the last bit of writing-related demand for independent tables improved the aggregate score in our furnishing experiment. It also eliminated the library's accidental dining capacity. We kept the rule that could produce the library, knowing that somewhere else a writer might end up with a magnificent table and no chair.

That's an artistic choice worth remembering. The author should get to discover the castle too.

These are possibilities for future work. The [project handoff](project-handoff.md) identifies the current task, and [the household proposal](household.md) describes the first playable encounter. Nothing here needs to hold up that encounter.

## Give the house a history in color

The visual direction is **eccentric aristocratic grandeur, playful exaggeration and considerably more color than good taste requires**. Bob has money, opinions and access to artisans willing to carry out his instructions.

Let related rooms share a palette, perhaps inherited from a wing or an earlier decorating campaign. Each room can vary the proportions, brightness and accents. Someone walking through a doorway should sometimes recognize that they have entered a different part of the house.

| Possible register | Materials and finish | One possible palette |
| --- | --- | --- |
| Rough | Exposed stone, weathered boards, iron | Limestone gray, oak, rust |
| Utilitarian | Brick, limewash, dark timber | Terracotta, chalk, deep brown |
| Domestic | Plain plaster, painted wood, planks | Butter yellow, sage, warm oak |
| Comfortable | Wallpaper, polished joinery | Peacock blue, cream, cherry |
| Distinguished | Carved panels, elaborate moldings | Emerald, burgundy, ivory, brass |
| Magnificent | Sculpted plaster, marquetry, gilding | Ultramarine, vermilion, malachite, gold |

Treat these as examples. Stone can be rough masonry or polished marble. A spotless servants' kitchen and a dusty ballroom with peeling gilt are both believable. Keep material, formality, palette and maintenance independently adjustable. Deterioration can wait.

One open question is where formality comes from. The architecture or the household might provide an initial tendency. Furnishings could reinforce nearby levels of formality and discourage extreme mismatches. Alternatively, choose a useful table first and dress it afterward as a rough slab, sturdy oak table or mahogany extravagance. Try the cheaper approach first when the distinction is visual. Preserve the ability to put one incongruously splendid object in an otherwise modest room.

A late painting pass could inspect what the room became before selecting wall finishes, flooring and rugs. A carpet can begin as a floor treatment. No need to solve general object stacking to give Bob a terrible carpet.

Malcolm wants 32×32 graphics. Let the game tell us what the eventual coherent art set must express. Placeholder symbols give us freedom to discover which distinctions matter before commissioning or producing variants.

## Let the building surprise its architect

The offset grid began with [Chris Cox's offgrid](https://gitlab.com/chriscox/offgrid), which Mars ported to Python. One reason a room owns a set of tiles is that someday it might acquire an elbow.

When joining two neighboring rooms, consider three possibilities. Insert a door, leave an open passage, or remove the shared wall and make one larger room. The choice might belong to the connection pass even if the bookkeeping proves easiest after rasterization.

A useful first test would merge one offset pair. Transfer ownership of the newly exposed floor, rebuild the actual wall runs and external approaches, remove the obsolete internal connection and recheck the room graph and stair routes. Look especially at the inner corner. The local furnishing experiments already exercised an L-shaped room. Generating a sound merged room remains a separate problem.

A broad opening between rooms that retain distinct identities raises a further question. Must every approach tile be reachable, or is it sufficient to retain a useful portion of the opening? Revisit that when the architecture actually models broad portals.

Preserve the silhouette of the ten-story ziggurat. An overhanging wing might be a wonderful deliberate extravagance. Check the ordinary nested footprints first.

## Bring daylight into the tower

The architectural analysis already distinguishes exterior walls. The nested
ziggurat footprint also offers ceiling areas with no floor immediately above
them. Those areas could accommodate skylights as well as windows in exterior
walls.

An activity might prefer natural light. Rooms deep inside the building
could rely on lamps. Daylight spilling through openings and the changing
illumination from lamps could eventually affect visibility, stealth and
inhabitants' choices. A burglar might light or extinguish a lamp and a
resident might notice the change or reverse it.

These possibilities belong to future work on architecture, activity
distribution and perception.

## A room affords different things to different people

In Mars's household, one person's nightstand is an eating facility. The other person's most emphatically is not.

The [local evaluator](local-furnishing.md) can tell us where a surface and an accessible chair exist. A person supplies the rest of the interpretation. One scholar will happily bring lunch to the library. Another regards crumbs near the manuscripts as grounds for dismissal.

Keep four questions separate.

- What did the planner hope people would do here?
- What does the physical arrangement permit?
- What is available and known to this person right now?
- Which of those opportunities would this person actually take?

One small experiment could give two hungry people different preferences for a formal dining place, then put the same nearer, less conventional opportunity in both their paths. Watch whether they choose different destinations. Personality earns its keep when the player can notice a habit and make a plan around it.

## A household that would carry on without you

A cook brings food to a serving place. A hungry guard leaves a post. A reader occupies a room the burglar had expected to be empty. Each inhabitant has a perfectly ordinary reason to be somewhere inconvenient.

For a few people, direct path queries may suffice. If many residents seek similar opportunities, explore shared availability fields. Seed a multi-source distance calculation from usable positions. Let a resident's current motivation determine which opportunities matter, and let travel cost, quality and temperament affect the destination.

Static furniture makes a useful starting point. A ration can disappear, a chair can become occupied, a door can shut. Reconsider a destination when its promise fails. Shared calculations must respect individual knowledge. The guard may know where supper usually appears. Hiding a stolen ration in a cupboard should not broadcast its position to hungry people.

Generation and behavior share an appealing idea. Each decision changes what becomes attractive or possible next. They can use different algorithms and still benefit from the same way of inspecting those decisions.

## Furniture as tactical terrain

Picture a guard on the far side of the banquet table. He can see you and might be able to shoot you. To use his sword, he has to commit to going around one end. You are waiting to see which end.

Now crouch behind the chairs. Perhaps you can slip along the line unseen. You think the guard is heading for the bookshelf. Unfortunately, he's hungry, and the food is through the door behind you.

Movement, standing sightlines, concealment while crouching and projectile obstruction are distinct design questions. Let the first playable stealth encounter tell us which distinctions earn a mechanic. A door that costs a turn to close, interrupts fresh sightings and leaves an observer's memory intact already creates a decision.

The decorator leaves an ordinary route through every room. The burglar has no such obligation. Someday a chair pushed against a door might delay pursuit. A passing servant might set it right again, unwittingly letting the guard through. Keep movable objects individually identifiable even when acquired together. If movement becomes possible, reassess access and use from the changed world.

Preserve some narrow passages and awkward corners. An exposed stretch of beautiful empty floor can be a terrifying place to cross.

## A few possessions worth imagining

A mechanical orrery. A cabinet of geological specimens. A dressmaker's dummy. A harpsichord. A billiards table. An enormous terrestrial telescope. A breakfast trolley. A rack of umbrellas. Six grandfather clocks, each keeping slightly different time.

Some objects may eventually support an activity, obstruct a sightline, make a sound or fit into a burglar's pack. Others can simply tell us something about Bob. Introduce a new object when it gives a room character or gives the player an interesting decision. The first haul can stay small.

## Let Tower Lab show us why

Tower Lab already lets us replay furnishing decisions. A future inhabitant view could reuse the seed, floor, layer picker, timeline, decision log and tile inspector. Select the guard and step back to the turn when he abandoned his post. Show his competing needs, known destinations, available paths and the event that changed his mind.

Keep an illustrative route distinct from the paths that remain possible. Show what an inhabitant knew at the time. The best debugging discovery would be finding that the apparently foolish decision was entirely reasonable.

## Who is Bob this time?

Malcolm knows things about Bob that the rest of us don't. Those
things are canon. Everything he hasn't decided yet is potentially
a source of procedural variation.

Perhaps one incarnation of Bob entertains lavishly. Another is an
enthusiastic amateur astronomer. A third appears to be operating a
private university. A fourth employs an inexplicable number of cooks.

We needn't explicitly generate these descriptions. A tower with an
unusually high demand for reading and writing, a modest demand for
entertaining and remarkably little provision for sleeping might
suggest a private university to the burglar exploring it. The
generator need never have heard of a university.

Just as we discover that a room is a library by observing what ended
up in it, we might discover who Bob is by observing the house he built.

### The same problem at several scales

The investigation of local furnishing suggests a possible hierarchy
of generation.

| Scale | Receives | Distributes |
|---|---|---|
| Tower | Household needs, interests and resources | Activities among floors |
| Floor | Intended activities | Activities among rooms |
| Room | Intended activities | Furnishings among tiles |

At each scale we encounter questions of concentration, competition,
capacity, proximity and diversity. The same stochastic mechanisms
might prove useful at several scales, operating on different spatial
representations and responding to different preferences.

Begin with the simplest plausible distribution at each scale.
Random allocation among floors deserves the same consideration as
random allocation among rooms. Introduce additional knowledge where
it produces an improvement we can recognize.

Some generation parameters might themselves be sampled once for the
entire tower. The relative abundance of activities, the degree to
which they concentrate, the tendency to separate public and private
life, the extravagance of the furnishings and the size of the
household might all contribute to a distinctive character that
persists across floors.

Preserve explicit story requirements, particularly the arrangement
of Bob's lair. Leave Malcolm room to establish further inconvenient
facts about Bob at any time.

### Coherence and variety

A successful generator should produce convincing individual rooms,
convincing relationships between rooms, and genuinely different
households across games.

These ambitions can conflict. If the largest accessible room always
becomes a dining hall, the most secluded room always becomes a study
and every kitchen has precisely the relationship to the dining hall
that an architect would recommend, we may produce increasingly
convincing houses while making the game increasingly predictable.

Consider variety at several scales.

- Does the same intended activity produce different physical arrangements?
- Do neighboring rooms have distinct characters?
- Do different floors feel like different parts of the household?
- Does a new burglary reveal a genuinely different household?

Distinguish the contribution of the architecture from the contribution
of the household by generating several households in the same building
and several buildings for the same household.

Some consistency is valuable. An experienced burglar should develop
useful intuitions about Bob's house. A particularly observant burglar
might develop more specific intuitions about this particular Bob
during the course of a single game.

By the third floor, you have found eleven harpsichords. You have
begun to suspect something about Bob.

## Malcolm's ending

Malcolm liked the tower presentation and imagined using it between levels, then replaying the burglar's actual route through the castle at the end. Imagine watching the ascent and return journey, including the ridiculous detour to recover one silver tray.

Possible closing statistics include hits dealt and taken, loot carried out and unusual achievements such as a pacifist run, taking no damage or fighting only wizards. Let Bob comment on the result. Malcolm suggested variations along these lines.

- “Bob has asked you not to come back.”
- “Bob has filed a restraining order.”
- “Bob wonders what the point of that was.”

Leave room for Malcolm to write the dialogue and decide how far to take the language. A successful escape with only the amulet is still a victory, whatever Bob thinks of it.

The test for all these ideas is the same. Did something happen that Mars and Malcolm want to tell one another about afterward?

# Drawing the same castle at 16, 32 or 48 pixels

The renderer uses SDL textures for the map and a tcod console for text,
menus and the HUD. Keep the current art usable while gameplay is developed.
Replacement art is one option, not a prerequisite for the visual direction.

## Future visual direction

After the world, inhabitants and gameplay balance are established, explore
generating materials instead of relying on premade tile graphics. Wood, stone,
tile, brick, carpets, wallpaper and wall paintings could share a recognizable
style while varying from castle to castle. Preserve readable room functions
and boundaries, and keep cosmetic variation separate from world layout and
simulation. [Procedural materials ticket](../.tickets/rog-b9ss.md)

Target 32×32 pixels per tile for the future source art. At 1080p fullscreen,
that gives a native 32×32 view and a crisp 2× enlargement to 64×64 with F10.

On the first ascent to a floor, show the tower in cutaway and trace the
player's actual route, including backtracking, from the beginning to the
departure point. Close the walls and highlight the floor being entered. For
descents and ascents to a previously entered floor, use a simpler transition
that moves the highlight from the current floor to the destination. Work out
presentation and route-history details when gameplay is settled.
[Floor transition ticket](../.tickets/rog-ojn1.md)

## Three independent sizes

| Quantity | Example | Who cares |
| --- | --- | --- |
| World footprint | A table occupies three cells by one cell | Movement, generation, sight, interaction |
| Source artwork | A pack supplies 32 pixels per cell | Atlas loader, sprite rectangles, anchors |
| Display scale | Draw each visible cell at 48 pixels | Camera, viewport, pointer picking |

Give the interface its own font size and layout. Bigger source art adds
detail. Drawing each map cell larger usually reduces how much of the castle
fits. Integer enlargement of the existing pack is a useful preview of
framing. A redraw supplies the extra detail.

The current console is 60×32 cells. The map occupies 60×25 of those cells,
including padding for a 50-wide map. Scaling that entire console produces the following dimensions.

| Cell pitch | Whole console | Map region alone |
| --- | ---: | ---: |
| 16 px | 960×512 | 960×400 |
| 32 px | 1920×1024 | 1920×800 |
| 48 px | 2880×1536 | 2880×1200 |

At 1920×1080 a 48-pixel view with 120 pixels reserved for a HUD fits
40×20 map cells. A 32-pixel view with the same HUD fits 60×30, leaving
space to center a 50-wide floor. Scroll the map to keep the character
visible as they approach the edge of the view. Test different display cell
sizes with the same interface font and layout.

The default presentation is 2× map zoom and fullscreen. F10 and F11
persist the requested choices in the XDG configuration directory. If 2×
would fit fewer than 20 columns or 12 rows of map, use 1× until the window
has enough space again. The HUD retains its own scale.

At 1920×1080 on seed 14, the 1× view showed 50×26 cells at 32 pixels per
cell and the 2× view showed 30×13 cells at 64 pixels per cell. In a scripted
exploration and combat comparison, both scales showed the two visible rats
at the encounter and the adjacent furniture. Enlarging the sprites made the
rats, player, chairs and table easier to distinguish, while the bottom of
the dining room left the viewport. Keyboard targeting scrolled at both
scales and mouse picking agreed with the cursor at the edge. The display
changes did not advance the simulation. Continue checking the tradeoff
between local legibility and awareness of more distant threats during
playtests. [Display preferences ticket](../.tickets/rog-u8rk.md)

### Mapping the pointer

Use one transform for drawing, targeting, inspection and highlighting. Map
window coordinates to drawable pixels first, including any high-DPI ratio.
Subtract the map rectangle's origin and the letterbox padding. Divide each
axis by the displayed cell pitch, round down and add the camera's origin in
cells. Reject events on UI, outside the viewport and outside the map. Use
the inverse for rendering a selection. Clamp at map edges and test after
resizing, changing packs, entering fullscreen and switching floors.

## Transient map effects

Combat strikes and [Witness reactions](witness.md#visual-feedback) use
monotonic wall time. The SDL loop requests another frame after at most
40 ms while effects are active. Input can wake it sooner. Drawing and
waiting for input leave the simulation clock and gameplay RNG alone.

The renderer draws the floor and furniture, then the warning arcs, actors
with their reaction outlines, the existing combat tint and strike markers,
and the targeting cursor. The map rectangle clips every layer. The HUD and
inventory are drawn afterward. The active viewport determines pixel placement
and the player's actual sight determines which actors can produce effects.

The gold outline traces the eight-neighbor boundary of the source frame's
opaque pixels, with one source pixel of padding. SDL draws the mask behind
the body with the same anchor, mirroring, seated dimensions or reclining
rotation. Each source frame shares one cached mask across its two facings.
The warning arcs use cached textures indexed by displayed radius and rebuilt
on a zoom change. Both use golden yellow RGB (255, 218, 62). The arcs have
a thin brown edge for contrast on pale floors.

The outline reaches peak intensity immediately, holds for 80 ms and fades
over the next 280 ms. Two successive wavefronts begin 160 ms apart. Each
pair of arcs expands from 0.56 to 1.375 displayed tile widths over 360 ms
while fading. The full shout lasts 520 ms. The wavefronts express a shout
locally. The simulated hearing neighborhood still uses its own terrain rules.

## What persists

Save the actual generated castle and changes to it. A seed helps reproduce
a bug. Replaying a revised generator is a poor way to recover a particular
burglar's half-finished trip.

| Durable world data | Derived at load or display time |
| --- | --- |
| Generator revision, seed and simulation RNG state | Rendering caches and animation clocks |
| Per-floor geometry, room IDs, connections and stair coordinates | Viewport, pathfinder graphs and current FOV |
| Intended room activities, room-local furniture identity, dimensions, pose and assembly membership, named materials | Wall and movement masks, furniture occupancy index, atlas frames and texture rectangles |
| Doors, contents, occupants, facing, learned map and defeated residents | Sprite frames, remembered shading and overlays |
| Inventory, equipment, XP, actor plans, alerts, one-time events and run outcome | HUD, fonts, window dimensions and active pack |
| Simulation time, actor readiness and identity, floor suspension times, partial recovery ticks | Equal-time scheduling snapshots and extended-rest automation |

The local save uses a version header followed by a compressed Python object
snapshot. Version 3 adds the [game clock](game-clock.md) to the generated
castle and physical furnishing records introduced in version 2.
The reader accepts versions 1 and 2 and compatible unversioned snapshots
as the worlds they already contain. Older saves without clock data start
with all living actors ready at tick zero. Old fixtures and room plans
continue to load.

The writer reads and validates a temporary file in the same directory before
atomically replacing the previous save. Continue reports unsupported versions
and leaves the file intact. The game rebuilds field of view and graphics on
resume, using saved exploration history, geometry and physical records.

Tests can create a situation with `new_game(seed=...)`, write it to a temporary
path with `engine.save_as(path)`, and load it with `savegame.load_game(path)`.
The landing regression loads through Continue in a fresh process, checks the
next turn, and revisits a furnished floor. [Save tests](../tests/test_savegame.py)

## Art pack contract

Use stable keys owned by game content. A cook can keep the same identity
when drawn in several outfits. A pack maps a requested key, state, facing
and frame to an image. Keep specific sheet positions in the pack.

The bundled catalog is in [art_pack.py](../src/art_pack.py). Game content
uses the string-valued enums in [art_ids.py](../src/art_ids.py), so a rat's
appearance is `SpriteId.RAT` in Python and its stable value is `actor.rat`.
The catalog holds the source cells, mirroring, frame timing, anchors, and
material variants. Appearance tints are retained alongside the sprite ID
for the renderer to use. The current console renderer still uses its
visibility colors for entity tiles.

The following is an illustrative entry for discussion.

```yaml
cell_px: 32
sprites:
  resident.cook:
    sheet: household.png
    frame_px: [32, 48]
    feet_px: [16, 48]
    facing: left
    mirror_right: true
    frames_xy: [[0, 0], [32, 0]]
    frame_ms: 250
```

Here coordinates start at the upper left. The feet anchor is the bottom
center on a cell boundary. The top 16 pixels extend into the row above.
Scale the offset with the image and sort tall objects by the row at their
feet. Wide furniture uses the generated physical pose and northwest origin. Document when the pack permits mirroring, tinting and role variants.

- Declare atlas dimensions, source rectangles, transparent padding, anchors,
  allowable transforms, animation order and durations. Check bounds and
  required keys on load. Handle a missing optional frame deliberately.
- Keep material connections in north/east/south/west terms and map them
  to the pack's corner, end, straight, junction and isolated variants. Keep
  the existing lower-room wall face and left/right split at a boundary.
  Ask an artist to check the join on unlike materials.
- Resolve a missing key through the bundled pack using its own source size
  and anchor. Log the missing key once. Use a conspicuous placeholder for
  an unknown mandatory key in development. Keep a way to switch back.
- Cache by pack, source frame and relevant display scale. Rebuild on pack
  changes. Test repeated switches for leaked textures. Preserve simulation
  timing and the player's position.

## Furniture atlas

The supplied assets in assets/furniture contain a 256×144 RGBA sheet (16 columns, nine rows, 16 pixels per source cell) and poses.json. The art pack reads the row-major cell definitions once, with no color key. Other art packs can supply poses and fall back to the bundled furniture atlas.

Furniture art derives keys from physical placements. Worktables, bathtubs and chests use oriented dimensions. Beds use their headboard direction. Bookcases and settees use the front, opposite their physical back. One-cell fixtures use the working face. Chairs in assemblies face the adjacent cell of their associated surface. Independent chairs prefer appropriate adjacent surfaces, then clear cardinal room neighbors in stable north/east/south/west order.

SDL caches a cell-to-frame map for the displayed floor. Every cell uses the same map transform, nearest-neighbor scaling and tint as terrain and is drawn after terrain, before entities. Individual cells of an object can be lit, remembered or unexplored. The viewport clips them independently, including when the anchor is outside the view. Furniture renders no sprites for unseen information and consumes no random draws.

## Migration in playable steps

1. [Retain the plan](../.tickets/rog-chyz.md) when turning the base map into
   a game map. Let movement read walkability, sight read transparency and
   both react to door state. Keep the existing renderer usable during the
   transition.
2. [Describe the current art](../.tickets/rog-id1l.md), including DawnLike,
   Redjack, fonts and the existing appearance animations. Verify a new run
   can be built before loading a tileset. [Version saves](../.tickets/rog-bwnv.md)
   and test a real process restart.
3. [Draw map layers](../.tickets/rog-kssu.md) through tcod's SDL bindings.
   Draw terrain and threshold halves, furniture, fixtures, remains, items,
   actors and effects in controlled order. Apply shroud and explored-area
   shading consistently. Hide unseen mobile actors. Preserve low-wall
   visibility rules. Draw targeting and the interface on top.
4. [Give map tiles their own display size](../.tickets/rog-yl8z.md). Keep the
   interface at its own font size and check map picking through resize and
   fullscreen changes. [Exercise all nine size combinations](../.tickets/rog-2t3m.md)
   and test a partly replaced pack.
5. [Compare the ordinary launch path](../.tickets/rog-cx7r.md) with the
   existing game. When the replacement covers controls, rendering and
   restart, remove the global composite glyph allocator.

`./run.sh` draws the map in SDL on the project's minimum tcod version, 21.2.5.
The renderer draws cached source atlases and uses a transparent tcod overlay
for the interface. The comparison tests retain reference frames covering the six seed-42 views below, plus the
entrance and furnished room of seed 78. Current fingerprints cover gameplay
generator revision 5, including the expanded household cast and initial positions.

## Evidence from the review

The prototype's allocator stored a unique glyph for a generated wall join or
layered tile. The prototype saved those numbers while
the tileset that defined them lived in the generating process. With seed
42, 802 distinct generated map glyphs covering 2,076 cells had empty images
after a fresh-process reload. Repeated generation also exhausted the
private-use range in a long-lived test process.

A temporary headless experiment on revision `d921538` recorded the generated
map and style choices alongside a fresh save. A separate process rebuilt
the drawing instructions, used SDL textures for individual sprites and
wall halves, and drew the existing tcod console over them. Six frozen RGB
views matched exactly with zero new composite glyphs. The views covered
the start, floors 8, 9 and 10, and inventory on floors 1 and 8. On the upper
floors the test marked the map explored to exercise dimming.

A second experiment compared the four map views at all nine combinations
of 16, 32 and 48 pixel source and display cells using enlarged stand-ins.
Native sizes matched exactly. The tested software SDL path shifted a sample
column during threefold enlargement. Preparing an enlarged texture once
using explicit nearest-neighbor sampling before drawing fixed the issue.
All combinations then matched their expected repeated pixels. Keep a
regression pattern with asymmetric edges and a two-material wall.

These were temporary feasibility experiments with Python 3.10, tcod 18 and
the dummy video driver. Future work includes the production implementation,
interactive mouse and window checks, hardware performance and evaluation
of genuinely more detailed art.

## An optional artist's first scene

Wait until the kitchen plays well and major content and animation needs
are known. Generate an [asset inventory](../.tickets/rog-8y02.md) counting
unique source drawings and frames. Material joins, legal mirrors, tints and
layer combinations should be counted separately from original drawings.

Use a single representative scene for the [pilot brief](../.tickets/rog-sr5s.md).
Include current screenshots and a saved scene at the target camera sizes.
Request a readable kitchen adjoining a pantry and a formal banquet room,
with a mixed wall corner, two floor materials, door in both states, hearth,
table, food, player, cook and rat. Include enough animation to check facing,
movement and a tall sprite. Agree on perspective, contrast, palette,
silhouettes, anchor guides, layer order, filenames, editable sources, exports
and credits. Show both the full scene and the smallest intended view.

Compare 32 and 48 at real playing distance. Can a player recognize a rat
against a dark floor, pick out the open door and see a potion beside a chair?
Does the room still read while dimmed? Try swapping just the sample in an
existing save. Use the result to choose a size and estimate the rest.
The bundled pack remains a complete option.

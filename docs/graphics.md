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

The UI console is 60×32 cells with seven rows for the HUD. The map fits as many whole tiles as the remaining output area allows. Center a smaller floor and scroll a larger one. The default map pitch grows in 16-pixel steps as the window grows.

The default presentation is 2× map zoom and fullscreen. F10 and F11
persist the requested choices in the XDG configuration directory. If 2×
would fit fewer than 20 columns or 12 rows of map, use 1× until the window
has enough space again. The HUD retains its own scale.

Larger tiles make chairs and occupants easier to distinguish. Check how much of the room and its approaches remains visible during combat.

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

The renderer draws the floor and furniture, then actors with their warning
outlines, the existing combat tint and strike markers, the reaction marks
and the targeting cursor. The map rectangle clips every layer. The HUD and
inventory are drawn afterward. The active viewport determines pixel placement
and the player's actual sight determines which actors can produce effects.

The speaker's gold outline traces the eight-neighbor boundary of the source
frame's opaque pixels, with one source pixel of padding. SDL draws the mask behind
the body with the same anchor, mirroring, seated dimensions or reclining
rotation. Each source frame shares one cached mask across its two facings.
The reaction uses a single cached 16-pixel texture. A 5×10 pixel exclamation
mark sits in the upper-right of the observer's tile. Its dark outline, pale
highlight and amber shading keep it legible on light and dark floors. Both
effects use golden yellow RGB (255, 218, 62).

The mark reaches peak intensity immediately, holds for 80 ms and fades
over the next 280 ms. The warning outline holds for 360 ms, then fades over
160 ms. The simulated hearing neighborhood still uses its own terrain rules.

## What persists

Save the actual generated castle and changes to it. A seed helps reproduce
a bug. Replaying a revised generator is a poor way to recover a particular
burglar's half-finished trip.

| Durable world data | Derived at load or display time |
| --- | --- |
| Generator revision, seed and simulation RNG state | Rendering caches and animation clocks |
| Per-floor geometry, room IDs, connections and stair coordinates | Viewport, pathfinder graphs and current FOV |
| Intended room activities, prestige, room-local furniture identity, dimensions, pose and assembly membership, named materials, rug rectangles and styles | Wall and movement masks, furniture occupancy index, atlas frames and texture rectangles |
| Doors, contents, occupants, facing, learned map and defeated residents | Sprite frames, remembered shading and overlays |
| Inventory, equipment, XP, actor plans, alerts, one-time events and run outcome | HUD, fonts, window dimensions and active pack |
| Simulation time, actor readiness and identity, floor suspension times, partial recovery ticks | Equal-time scheduling snapshots and extended-rest automation |

The save stores a version header and a compressed Python snapshot. Writing a sibling temporary file and replacing the destination atomically protects the previous save if writing fails. Continue checks the version, reads the snapshot and restores visibility without revealing new terrain. An unsuccessful load leaves the file intact. Saving a new game can replace it.

## Room materials

After furnishing, the [material planner](../src/decoration.py) uses each room's full intended activity mix and a room-local decoration stream to choose floor and wall families. [Prestige](furnishing-engine.md#room-prestige) guides floor quality, wall construction and pattern intensity. Neighboring palettes influence one another more through open passages than through doors. The planner compensates for the loss of color variation from averaging.

Only open passages encourage continuous flooring. A first pass adjusts the probability of boards using neighboring families and the room's original roll. A second favors exact matches within the chosen family. Both visit rooms in ascending ID order. The game keeps only the resulting `RoomStyle` values in `GameMap.room_styles`.

The [catalogue](../src/materials.py) gives DawnLike artwork provisional construction grades and visual ratings. Within a wall grade the planner matches warmth, lightness and boldness. Floor matching also weighs finish quality. The [interiors gallery](development.md#interiors-gallery) uses the same planner.

The [carpet planner](../src/carpets.py) uses the same activity mix and a separate decoration stream keyed by `(2, room_id)`. It tries one inset room rug, then falls back to local rugs around furniture groups. The game and gallery draw rugs over the finished floor and beneath fixtures and furniture, using the native alpha of `assets/bob-carpets.png`. Rugs have no effect on play.

## Art pack contract

Use stable keys owned by game content. A cook can keep the same identity
when drawn in several outfits. A pack maps a requested key, state, facing
and frame to an image. Keep specific sheet positions in the pack.

The bundled catalog is in [art_pack.py](../src/art_pack.py). Game content
uses the string-valued enums in [art_ids.py](../src/art_ids.py), so a rat's
appearance is `SpriteId.RAT` in Python and its stable value is `actor.rat`.
The catalog holds the source cells, mirroring, frame timing, anchors, and
material variants. Appearance tints are retained alongside the sprite ID
for the renderer to use. SDL applies visibility tints at draw time.

The renderer uses the pack's cell pitch and anchor independently of the display scale. A missing semantic key falls back to bundled artwork. Material connections use cardinal neighbors. Wall faces take the style of the room below, with left and right halves at a boundary.

## Furniture atlas

`assets/furniture/tower-furniture.png` is a 256×432 RGBA sheet of 16×16 cells. All three banks share the 94 row-major poses in `poses.json`. The art pack adds the bank's `grade_row_offsets` value to each source row, starting comfortable at row 0, plain at 9 and extravagant at 18. The sheet uses its native alpha channel. Other art packs can supply poses and fall back to the bundled furniture atlas.

Furniture art derives keys from physical placements. Worktables, bathtubs and chests use oriented dimensions. Beds use their headboard direction. Bookcases and settees use the front, opposite their physical back. One-cell fixtures use the working face. Chairs in assemblies face the adjacent cell of their associated surface. Independent chairs prefer appropriate adjacent surfaces, then clear cardinal room neighbors in stable north/east/south/west order.

SDL resolves [craftsmanship](furnishing-engine.md#room-prestige) when caching the displayed floor's cell-to-frame map. Every cell of an object uses the same bank. Guard stations use desk poses. Furniture draws after terrain and before entities, with the same map transform, nearest-neighbor scaling and tint as terrain. Individual cells can be lit, remembered or unexplored. The viewport clips them independently, including when the anchor is outside the view.


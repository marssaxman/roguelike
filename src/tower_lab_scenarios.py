"""Small architectural fixtures for room furnishing inspection."""

from maze.basemap import BaseMap, Builder

SCENARIOS = ("table-large", "table-spacious", "shelves-long", "shelves-door", "shelves-passage",
             "cramped", "narrow", "narrow-alternate", "mixed", "l-shaped", "equal-rectangle", "three-endpoints")


def scenario(name: str) -> BaseMap:
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario {name}")
    if name == "three-endpoints":
        return three_endpoints_fixture()
    if name in ("narrow", "narrow-alternate", "mixed", "l-shaped", "equal-rectangle"):
        return space_fixture(name)
    shelf = name.startswith("shelves")
    width,height = (20,7) if shelf else (11,11)
    if name == "table-spacious":
        width,height = 17,17
    if name == "cramped":
        width,height = 7,3
    door = name in ("shelves-door", "shelves-passage")
    builder = Builder((width+2,height+6 if door else height+2))
    for x in range(1,width+1):
        for y in range(1,height+1):
            builder.place_floor(x,y,1)
        builder.place_pillar(x,0)
        if door and 8 <= x <= 12:
            builder.place_horz_wall(x,height+1,1,2)
            for y in range(height+2,height+5):
                builder.place_floor(x,y,2)
            builder.place_pillar(x,height+5)
        else:
            builder.place_pillar(x,height+1)
    for y in range(1,height+1):
        builder.place_pillar(0,y)
        builder.place_pillar(width+1,y)
    if door:
        for y in range(height+2,height+5):
            builder.place_pillar(7,y)
            builder.place_pillar(13,y)
        if name == "shelves-passage":
            builder.open_passage(10,height+1,1,2)
        else:
            builder.open_door(10,height+1,1,2)
    base=builder.build()
    base.entry=(1,1)
    base.exit=(10,height+3) if door else (width,1)
    return base


def space_fixture(name: str) -> BaseMap:
    if name.startswith("narrow"):
        return narrow_fixture()
    elif name == "equal-rectangle":
        width, height = 9, 10
    else:
        width, height = 12, 12
    cells = {(x, y) for x in range(1, width + 1) for y in range(1, height + 1)
             if name != "l-shaped" or x <= 5 or y >= 8}
    builder = Builder((width + 2, height + 2))
    for x, y in sorted(cells):
        builder.place_floor(x, y, 1)
    boundary = {(x + dx, y + dy) for x, y in cells for dx, dy in
                ((-1, 0), (1, 0), (0, -1), (0, 1))} - cells
    for x, y in boundary:
        builder.place_pillar(x, y)
    base = builder.build()
    base.entry, base.exit = (1, 1), (width, height)
    return base


def narrow_fixture() -> BaseMap:
    builder = Builder((5, 17))
    for y in range(1, 16):
        builder.place_pillar(0, y)
        builder.place_pillar(4, y)
        for x in range(1, 4):
            if y == 2:
                builder.place_horz_wall(x, y, 2, 1)
            elif y == 14:
                builder.place_horz_wall(x, y, 1, 3)
            else:
                builder.place_floor(x, y, 2 if y == 1 else 3 if y == 15 else 1)
    for x in range(1, 4):
        builder.place_pillar(x, 0)
        builder.place_pillar(x, 16)
    builder.open_door(2, 2, 2, 1)
    builder.open_door(2, 14, 1, 3)
    base = builder.build()
    base.entry, base.exit = (2, 1), (2, 15)
    return base


def three_endpoints_fixture() -> BaseMap:
    """A branch outside the protected stair route reaches a third endpoint."""
    builder = Builder((9,10))
    main = {(x,y) for x in range(1,8) for y in range(1,4)} | {(4,y) for y in range(4,7)}
    side = {(x,8) for x in range(3,6)}
    for x,y in sorted(main):
        builder.place_floor(x,y,1)
    for x,y in sorted(side):
        builder.place_floor(x,y,2)
    boundary = {(x+dx,y+dy) for x,y in main|side for dx,dy in
                ((0,1),(0,-1),(1,0),(-1,0))} - main - side - {(4,7)}
    for x,y in boundary:
        builder.place_pillar(x,y)
    builder.place_horz_wall(4,7,1,2)
    builder.open_door(4,7,1,2)
    base = builder.build()
    base.entry,base.exit = (1,2),(7,2)
    return base

"""Small prescribed fixtures for experiment three, shared by the lab and evaluation."""

from furnishing_experiment import Kind
from furnishing_geometry import SizedOffering
from maze.basemap import BaseMap, Builder

SCENARIOS = ("table-large", "table-small", "table-unit", "shelves-long", "shelves-short",
             "shelves-door", "shelves-passage", "cramped")
PRESCRIBED = {3: (2,8), 6: (1,4), 7: (1,6), 8: (1,8)}


def scenario(name: str) -> tuple[BaseMap, tuple[SizedOffering, ...]]:
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario {name}")
    shelf = name.startswith("shelves")
    width,height = (20,7) if shelf else (11,11)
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
    if shelf:
        lengths = (4,4,4,4) if name=="shelves-short" else (8,8)
        items = tuple(SizedOffering(i,Kind.BOOKCASE,(1,length)) for i,length in enumerate(lengths,1))
        return base,items
    sizes = ((1,4),)*4 if name=="table-small" else ((1,1),) if name=="table-unit" else ((2,8),)
    tables=tuple(SizedOffering(i,Kind.WORKTABLE,size) for i,size in enumerate(sizes,1))
    chairs=tuple(SizedOffering(i,Kind.CHAIR) for i in range(101,113))
    return base,tables+chairs

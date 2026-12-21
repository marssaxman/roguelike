"""Matched architecture, demand and seed inputs for the placement experiment."""
from dataclasses import dataclass
from collections.abc import Iterable
from floor_analysis import analyze_floor
from furnishing import FurnishingFloor, prepare_floor, allocate_activities
from furnishing.activities import ActivityVector
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import BaseMap, Builder, Position
from maze.create import tower, TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE

SEEDS=(6,42,109,17,53,83,131,257,701,20261220)
FLOOR_REVIEW=((42,8),(42,7),(6,6),(109,3),(257,2),(17,10),(83,1),(701,5))
REPLICATION=((42,8),(6,6),(109,3),(83,1))
MIX=(.15,.15,.10,.10,.15,.10,.15,.10)

@dataclass(frozen=True)
class Architecture:
    base: BaseMap
    floor: FurnishingFloor

def generated(seed: int, levels: Iterable[int] = range(1,11)) -> dict[int,Architecture]:
    base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,GenerationSeeds(seed).rng(Stream.GEOMETRY))
    return {level:Architecture(base.levels[level-1],prepare_floor(analyze_floor(
        base.levels[level-1],exterior_door=base.exterior_door if level==1 else None))) for level in levels}

def synthetic(name: str) -> Architecture:
    if name=='junction':
        builder=Builder((17,17))
        for x in range(4,13):
            for y in range(4,13):
                builder.place_floor(x,y,1)
        rid=2
        for start in (4,7,10):
            for side in ('north','south','west','east'):
                for coordinate in (start,start+1):
                    for depth in (1,2):
                        x,y = ((coordinate,depth) if side=='north' else
                               (coordinate,16-depth) if side=='south' else
                               (depth,coordinate) if side=='west' else (16-depth,coordinate))
                        builder.place_floor(x,y,rid)
                    if side=='north': builder.place_horz_wall(coordinate,3,rid,1)
                    elif side=='south': builder.place_horz_wall(coordinate,13,1,rid)
                    elif side=='west': builder.place_vert_wall(3,coordinate,rid,1)
                    else: builder.place_vert_wall(13,coordinate,1,rid)
                if side=='north': builder.open_door(start,3,rid,1)
                elif side=='south': builder.open_passage(start,13,1,rid)
                elif side=='west': builder.open_door(3,start,rid,1)
                else: builder.open_passage(13,start,1,rid)
                rid+=1
        for x in range(17):
            for y in range(17):
                if builder.map[x,y].value==0: builder.place_pillar(x,y)
        base=builder.build()
        base.entry,base.exit=(4,1),(10,15)
        return Architecture(base,prepare_floor(analyze_floor(base)))
    if name.startswith('rect-'):
        w,h=map(int,name[5:].split('x'))
        tiles={(x,y) for x in range(1,w+1) for y in range(1,h+1)}
    elif name=='L':
        tiles={(x,y) for x in range(1,12) for y in range(1,12) if x<=4 or y>=8}
    elif name=='alcove':
        tiles={(x,y) for x in range(1,12) for y in range(1,10) if x<=7 or 3<=y<=6}
    elif name=='pillar':
        tiles={(x,y) for x in range(1,12) for y in range(1,12) if (x,y) not in {(4,4),(8,4),(4,8),(8,8)}}
    elif name=='neck':
        tiles={(x,y) for x in range(1,15) for y in range(1,8) if x<=6 or x>=9 or y==4}
    elif name=='two-necks':
        tiles={(x,y) for x in range(1,18) for y in range(1,8) if x<=5 or 8<=x<=10 or x>=13 or y==4}
    elif name=='long':
        tiles={(x,y) for x in range(1,4) for y in range(1,22)}
    else:
        raise ValueError(name)
    w=max(x for x,y in tiles)+2
    h=max(y for x,y in tiles)+2
    builder=Builder((w,h))
    for x in range(w):
        for y in range(h):
            if (x,y) in tiles: builder.place_floor(x,y,1)
            else: builder.place_pillar(x,y)
    base=builder.build()
    base.entry=min(tiles)
    base.exit=max(tiles)
    return Architecture(base,prepare_floor(analyze_floor(base)))

SYNTHETIC=('rect-3x5','rect-5x5','rect-7x7','rect-9x9','rect-11x11','rect-15x15','rect-21x21','L','alcove','pillar','neck','two-necks','long','junction')

def vector_for(arch: Architecture, scaled: bool) -> ActivityVector:
    total=.03*len(arch.floor.analysis.rooms[1].tiles) if scaled else 3.
    return tuple(total*x for x in MIX)  # type: ignore[return-value]

def review_selection() -> list[tuple[int,int,int]]:
    choices=[]
    for seed in SEEDS:
        for level,arch in generated(seed).items():
            for rid,v in allocate_activities(arch.floor.analysis,GenerationSeeds(seed),level).items():
                r=arch.floor.analysis.rooms[rid]
                choices.append((seed,level,rid,r,v,arch.floor.analysis))
    chosen: list[tuple[int,int,int]]=[]
    def pick(key):  # type: ignore[no-untyped-def]
        for c in sorted(choices,key=key,reverse=True):
            k=c[:3]
            if k not in chosen:
                chosen.append(k)
                return
    # Each activity leader, then architecture and activity contrasts.
    for i in range(8): pick(lambda c,i=i:c[4][i])
    pick(lambda c:len(c[3].tiles))
    pick(lambda c:-len(c[3].tiles))
    pick(lambda c:c[3].degree)
    pick(lambda c:max(c[3].size)/min(c[3].size))
    pick(lambda c:c[2]==c[5].arrival_room)
    pick(lambda c:c[2]==c[5].destination_room)
    pick(lambda c:(c[3].degree==1)*len(c[3].tiles))
    pick(lambda c:1-len(c[3].tiles)/(c[3].size[0]*c[3].size[1]))
    pick(lambda c:sum(c[4]))
    pick(lambda c:sum(x>.1 for x in c[4]))
    pick(lambda c:sum(c[4])==0)
    pick(lambda c:c[4][1]+len(c[3].tiles)/100)
    for seed,level in FLOOR_REVIEW:
        if len(chosen)>=24: break
        pick(lambda c,seed=seed,level=level:(c[:2]==(seed,level))*sum(c[4]))
    return chosen

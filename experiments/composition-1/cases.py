"""Controlled geometry and matched inputs for the room experiment."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from floor_analysis import analyze_floor
from furnishing import (
    ActivityVector, AssemblyKind, BedPose, FurnishedRoom, FurnitureAssembly, FurnishingFloor,
    Kind, Placement, Pose, Site, SizedOffering, allocate_activities, prepare_floor, room_seed,
)
from furnishing.geometry import RoomAccess
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import BaseMap, Builder, Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from maze.towermap import TowerMap

COHORT = (6, 42, 109, 17, 53, 83, 131, 257, 701, 20261220)
HISTORICAL = ((6,1,1), (257,1,10), (17,1,4), (6,6,8), (42,8,8), (131,1,14), (109,1,24), (109,3,19))
REPLICATES = (1, 2, 3)
CALIBRATION = (73, 211)
MIXED: ActivityVector = (.5, 1, .5, .5, .5, .3, .5, .3)
DINING: ActivityVector = (1, 6, 0, 1, 0, 0, 0, .4)
BEDROOM: ActivityVector = (0, 0, .5, 0, 4.5, .2, .8, 1.5)
LIBRARY: ActivityVector = (0, 0, 5, 2, 0, 0, 1, 2)
LIVING: ActivityVector = (.15, 1, 1, 2, 1, .4, 1.4, .6)


def architecture(seed: int) -> TowerMap:
    return tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, GenerationSeeds(seed).rng(Stream.GEOMETRY))


def plan(base: TowerMap, seed: int, level: int) -> tuple[FurnishingFloor, dict[int, ActivityVector]]:
    analysis = analyze_floor(base.levels[level-1], exterior_door=base.exterior_door if level == 1 else None)
    return prepare_floor(analysis), allocate_activities(analysis, GenerationSeeds(seed), level)


@dataclass(frozen=True)
class Case:
    name: str
    width: int
    height: int
    demand: ActivityVector
    seed: int
    shape: str = "rectangle"
    doors: tuple[tuple[str, int], ...] = ()

    def build(self) -> tuple[BaseMap, FurnishingFloor]:
        """Use real room ownership, wall runs, doorways and landing protection."""
        w, h = self.width, self.height
        tiles = {(x,y) for x in range(w) for y in range(h)}
        if self.shape == "elbow":
            tiles = {(x,y) for x,y in tiles if x<5 or y>=h-5}
        elif self.shape == "alcove":
            tiles = {(x,y) for x,y in tiles if y>=3 or 3<=x<=6}
        elif self.shape == "pillar":
            tiles -= {(w//2,h//2), (w//2,h//2+1), (w//2+1,h//2), (w//2+1,h//2+1)}
        elif self.shape == "neck":
            tiles = {(x,y) for x,y in tiles if not 5<=x<=7 or y==h//2}
        tiles = {(x+3,y+3) for x,y in tiles}
        builder = Builder((w+6,h+6))
        for p in tiles:
            builder.place_floor(*p, 1)
        walls = {(x+dx,y+dy) for x,y in tiles for dx in (-1,0,1) for dy in (-1,0,1)} - tiles
        doors = []
        for rid,(side,index) in enumerate(self.doors, 2):
            x,y,dx,dy = {
                "W":(3,index+3,-1,0), "E":(w+2,index+3,1,0),
                "N":(index+3,3,0,-1), "S":(index+3,h+2,0,1),
            }[side]
            assert (x,y) in tiles
            opening = x+dx,y+dy
            walls.remove(opening)
            builder.place_floor(x+2*dx,y+2*dy,rid)
            if dx:
                builder.place_vert_wall(*opening, 1,rid)
            else:
                builder.place_horz_wall(*opening, 1,rid)
            builder.open_door(*opening, 1,rid)
            doors.append((x+2*dx,y+2*dy))
        for point in walls:
            builder.place_pillar(*point)
        base = builder.build()
        base.entry, base.exit = (doors[0], doors[-1]) if doors else (min(tiles), max(tiles))
        return base, prepare_floor(analyze_floor(base))


STRESS = (
    Case("Limited choices", 3,3,MIXED,91),
    Case("Narrow dining", 3,7,DINING,29),
    Case("Long gallery", 3,15,MIXED,336),
    Case("Narrow bedroom", 4,7,BEDROOM,590),
    Case("Compact dining", 7,7,DINING,605),
    Case("Narrow workroom", 7,11,LIVING,433),
    Case("Great hall", 19,15,MIXED,806),
    Case("L-shaped parlor", 14,13,LIVING,603,"elbow"),
    Case("Recess", 13,10,BEDROOM,268,"alcove"),
    Case("Pillar", 13,11,DINING,217,"pillar"),
    Case("Two bays", 13,9,MIXED,508,"neck"),
    Case("Six openings", 13,11,MIXED,732,doors=(("W",2),("W",7),("N",5),("E",3),("E",8),("S",6))),
    Case("Clustered doors", 15,9,LIVING,771,doors=(("W",2),("W",5),("N",2),("S",2))),
    Case("Banquet", 15,13,(1,12,0,0,0,0,0,1),184),
    Case("Dormitory", 15,11,BEDROOM,408),
    Case("Study and lounge", 13,11,LIVING,198),
    Case("Library", 13,11,LIBRARY,902),
    Case("Kitchen and dining", 11,13,(5,5,0,0,0,0,0,1),305),
    Case("Room for two tables", 15,11,DINING,467),
    Case("Crowded end", 17,11,LIVING,248),
)


def prescribed(case: Case, floor: FurnishingFloor) -> FurnishedRoom | None:
    """Two valid but intentionally awkward prefixes with a second acquisition."""
    if case.name not in ("Room for two tables", "Crowded end"):
        return None
    items: list[Placement] = []
    groups = []
    def add(kind: Kind, size: Position, point: Position, pose: Pose) -> int:
        site = RoomAccess(floor, floor.analysis.rooms[1], items).inspect(kind, point, pose)
        assert isinstance(site, Site), (kind, point, site)
        ident = len(items)+1
        items.append(Placement(SizedOffering(ident, kind, size), site))
        return ident
    if case.name == "Room for two tables":
        add(Kind.WORKTABLE, (2,6), (7,7), Pose(6,2))
        add(Kind.WORKTABLE, (1,4), (8,9), Pose(4,1))
        add(Kind.CHAIR, (1,1), (8,6), Pose())
        add(Kind.CHAIR, (1,1), (10,10), Pose())
    else:
        first = add(Kind.WORKTABLE, (2,4), (5,6), Pose(4,2))
        add(Kind.CHAIR, (1,1), (6,5), Pose())
        add(Kind.CHAIR, (1,1), (8,5), Pose())
        groups.append(FurnitureAssembly(AssemblyKind.DINING_SET, (first,first+1,first+2)))
        add(Kind.WORKTABLE, (1,4), (5,8), Pose(4,1))
        add(Kind.BED, (2,3), (5,10), BedPose(2,3,"south"))
        add(Kind.ARMCHAIR, (1,1), (10,7), Pose())
    return FurnishedRoom(1, case.demand, case.seed, tuple(items), tuple(groups), "curated")


def scaling() -> list[Case]:
    return [Case(f"{w}×{h}",w,h,MIXED,128) for w,h in ((3,3),(7,7),(11,11),(15,15),(21,21))] + [
        Case("sparse",11,11,(0,.4,0,0,0,0,0,0),128),
        Case("dense",11,11,(3,6,3,3,3,2,3,2),128),
    ]

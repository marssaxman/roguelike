"""Independent physical correctness checks shared by development tools."""
from collections import deque
from collections.abc import Set

from furnishing import FurnishedFloor, Kind, RectSite, occupied_tiles, interaction_tiles
from furnishing.geometry import required_tiles, is_flexible_table, poses_for
from maze.basemap import Position
from floor_analysis import SIDES


def reach(start: Position, clear: Set[Position]) -> set[Position]:
    seen = {start} if start in clear else set()
    queue = deque(seen)
    while queue:
        x,y = queue.popleft()
        for _,dx,dy in SIDES:
            point = x+dx,y+dy
            if point in clear and point not in seen:
                seen.add(point)
                queue.append(point)
    return seen


def audit(furnished: FurnishedFloor) -> tuple[int,int]:
    floor = furnished.architecture
    occupied: set[Position] = set()
    blockers: set[Position] = set()
    for rid,record in furnished.rooms.items():
        room = floor.analysis.rooms[rid]
        endpoints = (floor.landings|floor.approaches)&room.tiles
        local: set[Position] = set()
        local_blockers: set[Position] = set()
        assert endpoints, rid
        assert len({p.offering.id for p in record.placements})==len(record.placements)
        for p in record.placements:
            cells = occupied_tiles(p.site)
            assert p.site.room_id==rid and cells<=room.tiles and not cells&(local|occupied|endpoints), (rid,p)
            if isinstance(p.site,RectSite):
                assert p.site.pose in poses_for(p.offering), (rid,p)
            local.update(cells)
            if p.offering.kind is not Kind.CHAIR:
                local_blockers.update(cells)
        free = room.tiles-local_blockers
        mechanical = reach(min(endpoints),free)
        ordinary = reach(min(endpoints),room.tiles-local)
        assert ordinary == room.tiles-local, (rid, "isolated bare floor", room.tiles-local-ordinary)
        assert mechanical==free and endpoints<=ordinary, (rid,"circulation")
        for p in record.placements:
            assert required_tiles(p.site)<=mechanical, (rid,p,"working face")
            if is_flexible_table(p.site):
                assert (interaction_tiles(p.site)-floor.landings)&mechanical, (rid,p,"flexible access")
        occupied.update(local)
        blockers.update(local_blockers)
    mechanical = reach(floor.analysis.arrival,floor.walkable-blockers)
    ordinary = reach(floor.analysis.arrival,floor.walkable-occupied)
    assert mechanical==floor.walkable-blockers
    assert ordinary == floor.walkable-occupied
    assert floor.landings|floor.approaches<=ordinary
    return len(mechanical),len(ordinary)

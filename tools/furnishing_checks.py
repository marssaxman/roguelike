"""Independent physical correctness checks shared by development tools."""
from collections import deque
from collections.abc import Set

from furnishing import AssemblyKind, BedPose, FurnishedFloor, Kind, RectSite, occupied_tiles, interaction_tiles
from furnishing.geometry import required_tiles, is_flexible_table, poses_for, wall_backed, size_of
from furnishing.spatial import SPATIAL
from furnishing.assemblies import ASSEMBLY_PRIMARY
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
        directions={side:(dx,dy) for side,dx,dy in SIDES}
        for p in record.placements:
            cells = occupied_tiles(p.site)
            w,h=size_of(p.offering)
            assert len(cells)==w*h,(rid,p,"physical area")
            assert p.site.room_id==rid and cells<=room.tiles and not cells&(local|occupied|endpoints), (rid,p)
            if isinstance(p.site,RectSite):
                assert p.site.pose in poses_for(p.offering), (rid,p)
                assert p.site.working_face in interaction_tiles(p.site), (rid,p,"working face geometry")
                if wall_backed(p.site.pose):
                    assert any(run.side==p.site.pose.back and cells<=frozenset(run.tiles)
                               for run in room.wall_runs), (rid,p,"wall support")
            elif p.offering.kind is Kind.CHAIR:
                assert p.site.working_face==p.site.position
            else:
                x,y=p.site.position
                u,v=p.site.working_face
                assert abs(x-u)+abs(y-v)==1
                if SPATIAL[p.offering.kind].requires_wall:
                    assert any((x,y) in run.tiles and (u,v)==(x-directions[run.side][0],y-directions[run.side][1])
                               for run in room.wall_runs), (rid,p,"wall support")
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
            if p.offering.kind is Kind.CABINET:
                assert p.site.working_face in ordinary - floor.landings, (rid,p,"cabinet access")
            if is_flexible_table(p.site):
                assert (interaction_tiles(p.site)-floor.landings)&mechanical, (rid,p,"flexible access")
        by_id={p.offering.id:p for p in record.placements}
        membership: set[int] = set()
        for assembly in record.assemblies:
            assert len(assembly.members)>=2 and not membership.intersection(assembly.members)
            membership.update(assembly.members)
            primary=by_id[assembly.members[0]]
            assert primary.offering.kind is ASSEMBLY_PRIMARY[assembly.kind]
            if assembly.kind is AssemblyKind.SLEEPING:
                assert isinstance(primary.site,RectSite) and isinstance(primary.site.pose,BedPose)
                assert len(assembly.members) in (2,3)
                sides=primary.site.pose.head_neighbors(primary.site.position)
                assert all(by_id[i].offering.kind is Kind.CABINET and by_id[i].site.position in sides
                           for i in assembly.members[1:]), (rid,assembly,"cabinet membership")
                continue
            assert all(by_id[i].offering.kind is Kind.CHAIR and by_id[i].site.position in interaction_tiles(primary.site)
                       for i in assembly.members[1:]), (rid,assembly,"seat membership")
        occupied.update(local)
        blockers.update(local_blockers)
    mechanical = reach(floor.analysis.arrival,floor.walkable-blockers)
    ordinary = reach(floor.analysis.arrival,floor.walkable-occupied)
    assert mechanical==floor.walkable-blockers
    assert ordinary == floor.walkable-occupied
    assert floor.landings|floor.approaches<=ordinary
    return len(mechanical),len(ordinary)

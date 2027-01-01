"""Translate physical furniture poses into static, cell-aligned art."""
from collections.abc import Mapping

from art_pack import ArtPack, Frame
from furnishing import FurnishedRoom, Kind, Placement, RectSite, interaction_tiles, occupied_tiles
from furnishing.craftsmanship import Craftsmanship, room_craftsmanship
from furnishing.geometry import size_of
from maze.basemap import Position

# Stable preference order for ambiguous chair directions.
DIRECTIONS = (("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0))
BACK = {"north": "N", "east": "E", "south": "S", "west": "W"}
OPPOSITE = {"N": "S", "E": "W", "S": "N", "W": "E"}
SURFACES = (Kind.WORKTABLE, Kind.DESK)


def direction_to(position: Position, target: Position) -> str:
    x, y = position
    u, v = target
    return next(direction for direction, dx, dy in DIRECTIONS if (u-x, v-y) == (dx, dy))


def chair_direction(chair: Placement, room: FurnishedRoom, clear: frozenset[Position]) -> str:
    """Face an associated surface's adjacent cell, then prefer open room floor."""
    x, y = chair.site.position
    neighbors = [(direction, (x+dx, y+dy)) for direction, dx, dy in DIRECTIONS]
    for assembly in room.assemblies:
        if chair.offering.id in assembly.members[1:]:
            primary = next(item for item in room.placements if item.offering.id == assembly.members[0])
            for direction, cell in neighbors:
                if cell in occupied_tiles(primary.site):
                    return direction
    for direction, cell in neighbors:
        if any(item.offering.kind in SURFACES and cell in occupied_tiles(item.site)
               and chair.site.position in interaction_tiles(item.site) for item in room.placements):
            return direction
    return next((direction for direction, cell in neighbors if cell in clear), "N")


def pose_key(item: Placement, chair_front: str = "N") -> str:
    kind, site = item.offering.kind, item.site
    if kind is Kind.GUARD_STATION:
        return f"desk:{direction_to(site.position, site.working_face)}"
    if kind is Kind.CHAIR:
        return f"chair:{chair_front}"
    if isinstance(site, RectSite):
        pose = site.pose
        if kind is Kind.BED:
            bed = "single bed" if size_of(item.offering) == (1, 2) else "double bed"
            return f"{bed}:{BACK[pose.back]}"
        if kind in (Kind.BOOKCASE, Kind.SETTEE):
            return f"{kind.value}:{OPPOSITE[BACK[pose.back]]}{max(pose.width, pose.height)}"
        return f"{kind.value}:{pose.width}x{pose.height}"
    return f"{kind.value}:{direction_to(site.position, site.working_face)}"


def room_frames(pack: ArtPack, room: FurnishedRoom, tiles: frozenset[Position],
                grades: Mapping[int, Craftsmanship]) -> dict[Position, Frame]:
    """Fit each object's graded pose to its occupied tiles in row-major order."""
    frames: dict[Position, Frame] = {}
    occupied = frozenset(point for item in room.placements for point in occupied_tiles(item.site))
    clear = tiles - occupied
    for item in room.placements:
        front = chair_direction(item, room, clear) if item.offering.kind is Kind.CHAIR else "N"
        key = pose_key(item, front)
        pose = pack.furniture_pose(key)
        sources = pose.frames[grades[item.offering.id]]
        if pose.width < 1 or pose.height < 1 or len(sources) != pose.width * pose.height:
            raise ValueError(f"Invalid dimensions for furniture art {key}")
        x, y = item.site.position
        cells = [(x+i % pose.width, y+i // pose.width) for i in range(len(sources))]
        if set(cells) != occupied_tiles(item.site) or any(cell in frames for cell in cells):
            raise ValueError(f"Furniture art {key} does not match object footprint at {(x, y)}")
        frames.update(zip(cells, sources))
    return frames


def furniture_frames(pack: ArtPack, rooms: Mapping[int, FurnishedRoom],
                     room_tiles: Mapping[int, frozenset[Position]]) -> dict[Position, Frame]:
    """Build the floor's frame cache independently of the viewport."""
    frames: dict[Position, Frame] = {}
    for room_id, room in rooms.items():
        art = room_frames(pack, room, room_tiles[room_id], room_craftsmanship(room))
        if frames.keys() & art.keys():
            raise ValueError(f"Furniture in room {room_id} overlaps another room")
        frames.update(art)
    return frames

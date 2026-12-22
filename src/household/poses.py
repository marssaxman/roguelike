"""Viewer-only placement of residents using furniture.

Simulation positions remain the physical approach tiles used for routing,
reservations, proximity and need integration.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from furnishing import FurnishedRoom, Kind, RectSite
from household.environment import Activity
from household.simulation import Inhabitant
from maze.basemap import Position


@dataclass(frozen=True)
class ResidentPose:
    sprite: str
    bounds: tuple[float, float, float, float]  # world tiles, including fractional spans


def seated_pose(position: Position, face_east: bool) -> ResidentPose:
    x, y = position
    return ResidentPose("seated east" if face_east else "seated", (x + .05, y + .06, .9, .7875))


def sleeping_pose(site: RectSite, lane: int) -> ResidentPose:
    """Position a reclined sprite along the mattress, with its head at the pillow."""
    x, y = site.position
    back = site.pose.back
    # A body occupies the same length on a single or double bed. Leave a
    # little space at the head for the bed frame and at either side for bedding.
    length, inset = 1.5, .2
    bounds: tuple[float, float, float, float]
    if back == "north":
        bounds = (x + lane, y + inset, 1., length)
    elif back == "south":
        bounds = (x + lane, y + site.pose.height - inset - length, 1., length)
    elif back == "west":
        bounds = (x + inset, y + lane, length, 1.)
    else:
        bounds = (x + site.pose.width - inset - length, y + lane, length, 1.)
    return ResidentPose(f"sleep {back}", bounds)


def resident_poses(rooms: Mapping[int, FurnishedRoom], people: list[Inhabitant]) -> dict[int, ResidentPose]:
    poses = {}
    occupied_lanes: dict[tuple[int, int], set[int]] = {}
    # Older sleepers get first choice of lane. For a double bed, assign
    # remaining occupants distinct visual lanes even if they approached
    # the same side of the bed.
    for person in sorted(people, key=lambda p: (p.ready, p.id)):
        x, y = person.position
        pose = ResidentPose("standing", (x, y, 1., 1.))
        goal = person.plan
        if (goal is not None and goal.furnishing is not None
                and goal.kind in (Kind.SETTEE, Kind.ARMCHAIR, Kind.BED)
                and person.mode == goal.activity.value and person.position == goal.position):
            room, identity = goal.furnishing
            item = next(p for p in rooms[room].placements if p.offering.id == identity)
            site = item.site
            if goal.activity is Activity.REST and item.offering.kind in (Kind.SETTEE, Kind.ARMCHAIR):
                # Each couch approach leads to the corresponding cushion.
                seat = min(site.occupied, key=lambda p: (abs(p[0] - x) + abs(p[1] - y), p))
                pose = seated_pose(seat, x > seat[0])
            elif goal.activity is Activity.SLEEP and item.offering.kind is Kind.BED and isinstance(site, RectSite):
                vertical = site.pose.back in ("north", "south")
                axis = 0 if vertical else 1
                width = site.pose.width if vertical else site.pose.height
                used = occupied_lanes.setdefault(goal.furnishing, set())
                available = set(range(width)) - used
                if available:
                    lane = min(available, key=lambda i: (abs(person.position[axis] - site.position[axis] - i), i))
                    used.add(lane)
                    pose = sleeping_pose(site, lane)
        poses[person.id] = pose
    return poses

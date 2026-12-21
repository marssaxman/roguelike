"""Graph-level activity distribution, physical room furnishing and affordances.

Use furnish_floor for the ordinary production path, or allocate_activities
and furnish_assigned_room for separately controlled stages. The observable
furnish_room interface supports Tower Lab and room-local experimentation.
"""

from furnishing.activities import ActivityDemand, ActivityVector, PhysicalOpportunity, RealizedActivities, assess_activities
from furnishing.inventory import InventoryDecision, InventorySettings, Layout, furnish_room
from furnishing.model import FurnishingFloor, Kind, Offering, Placement, Site, prepare_floor
from furnishing.geometry import BedPose, Pose, RectSite, SizedOffering, occupied_tiles, interaction_tiles
from furnishing.assemblies import AssemblyKind
from furnishing.planning import allocate_activities, analyze_exposure, RoomGraph, RoomExposure, AllocationDraw
from furnishing.floor import FURNISHING_REVISION, FurnishedFloor, FurnishedRoom, FurnitureAssembly, furnish_floor, furnish_assigned_room, room_seed

__all__ = [
    "FURNISHING_REVISION", "ActivityVector", "FurnishingFloor", "InventoryDecision", "InventorySettings",
    "Kind", "Layout", "Offering", "Placement", "Site", "Pose", "RectSite", "SizedOffering",
    "AssemblyKind", "RealizedActivities", "assess_activities", "occupied_tiles", "interaction_tiles",
    "furnish_room", "prepare_floor", "BedPose", "ActivityDemand", "PhysicalOpportunity",
    "allocate_activities", "analyze_exposure", "RoomGraph", "RoomExposure", "AllocationDraw",
    "FurnishedFloor", "FurnishedRoom", "FurnitureAssembly", "furnish_floor", "furnish_assigned_room", "room_seed",
]

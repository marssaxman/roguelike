"""Room-local furnishing and independent measurement of physical opportunities.

Prepare a measured floor once, then call furnish_room for each room with
its own activity intensities and seed. Optional inventory and placement
observers receive decision-time evidence. A checkpoint can raise to cancel.
"""

from furnishing.activities import ActivityVector, RealizedActivities, assess_activities
from furnishing.inventory import InventoryDecision, InventorySettings, furnish_room
from furnishing.model import FurnishingFloor, Kind, Layout, Offering, Placement, Site, prepare_floor
from furnishing.geometry import Pose, RectSite, SizedOffering, occupied_tiles, interaction_tiles
from furnishing.assemblies import AssemblyKind

__all__ = [
    "ActivityVector", "FurnishingFloor", "InventoryDecision", "InventorySettings",
    "Kind", "Layout", "Offering", "Placement", "Site", "Pose", "RectSite", "SizedOffering",
    "AssemblyKind", "RealizedActivities", "assess_activities", "occupied_tiles", "interaction_tiles",
    "furnish_room", "prepare_floor",
]

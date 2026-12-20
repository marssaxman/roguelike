from unittest import TestCase

from furnishing import Kind, Placement, Site
from furnishing.geometry import Pose, RoomAccess, RectSite, SizedOffering, occupied_tiles
from furnishing.space import RoomSpace, clearance_quality
from tower_lab_model import Settings, prepare_geometry


class ClearanceTests(TestCase):
    def test_realized_seating_and_degradation(self) -> None:
        geometry = prepare_geometry(Settings(scenario="table-large"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        state = RoomAccess(floor,room,())
        table = state.inspect(Kind.WORKTABLE,(4,4),Pose())
        assert isinstance(table,RectSite)
        surface = Placement(SizedOffering(1,Kind.WORKTABLE),table)
        chair = Placement(SizedOffering(2,Kind.CHAIR),Site(1,(4,3),(4,3)))
        occupied = {p:item for item in (surface,chair) for p in occupied_tiles(item.site)}
        reached = room.tiles - occupied_tiles(table)
        self.assertEqual(clearance_quality(chair,(surface,chair),occupied,reached,room,floor.landings),1)
        state = RoomAccess(floor,room,(surface,chair))
        context = RoomSpace(state,(surface,chair))
        site = state.inspect(Kind.DESK,(4,2),Pose())
        assert isinstance(site,Site)
        score = context.score(Placement(SizedOffering(3,Kind.DESK),site),state.candidate_reached)
        self.assertIn((2,1.,0.),score.quality_changes)

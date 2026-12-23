"""Transactional assembly construction and the independent seat evaluator."""
from random import Random
from unittest import TestCase
from unittest.mock import patch

from furnishing import Kind, Placement, Pose, SizedOffering, Site
from furnishing.assessment import assess_activities
from furnishing.assemblies import AssemblyKind, grow_assembly
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RoomAccess, interaction_tiles, occupied_tiles
from furnishing.model import _walk
from furnishing.placement import acquire
from furnishing.circulation import endpoints
from test_furnishing_geometry import fixture


class AssemblyTests(TestCase):
    def test_failed_assembly_keeps_prefix_and_primary_catalogue(self) -> None:
        floor=fixture(5,5)
        catalogue=RoomCatalogue(floor,floor.analysis.rooms[1])
        with patch('furnishing.placement.grow_assembly',return_value=[]):
            self.assertEqual(acquire(catalogue,AssemblyKind.DINING_SET,1,2.,1.,Random(29)),[])
        self.assertFalse(catalogue.placed)
        self.assertFalse(catalogue.occupied)
        self.assertTrue(any(p.available for p in catalogue.partitions.values()))

    def test_assembly_cannot_isolate_corner(self) -> None:
        floor=fixture(5,5);room=floor.analysis.rooms[1]
        state=RoomAccess(floor,room,())
        chair=state.inspect(Kind.CHAIR,(1,4),Pose())
        assert isinstance(chair,Site)
        placed=[Placement(SizedOffering(1,Kind.CHAIR),chair)]
        surface=RoomAccess(floor,room,placed).inspect(Kind.WORKTABLE,(2,4),Pose())
        assert isinstance(surface,Site)
        primary=Placement(SizedOffering(2,Kind.WORKTABLE),surface)
        for seed in range(20):
            assembly=grow_assembly(floor,room,placed,primary,4.,Random(seed))
            self.assertGreaterEqual(len(assembly),2)
            for member in assembly[1:]:
                self.assertIn(member.site.position,interaction_tiles(surface))
                self.assertNotEqual(member.site.position,(2,5))
            prefix=[*placed]
            for item in assembly:
                prefix.append(item)
                clear=room.tiles-{p for obj in prefix for p in occupied_tiles(obj.site)}
                self.assertEqual(clear,_walk(min(endpoints(floor,room)),clear)[0].keys())
            self.assertGreaterEqual(assess_activities(floor,1,(*placed,*assembly)).dining_seats,1)

    def test_writing_station_independent_measurement(self) -> None:
        floor=fixture();room=floor.analysis.rooms[1]
        catalogue=RoomCatalogue(floor,room)
        members=acquire(catalogue,AssemblyKind.WRITING_STATION,1,3.,0.,Random(47))
        self.assertEqual(len(members),2)
        self.assertEqual(members[0].offering.kind,Kind.DESK)
        self.assertEqual(members[1].offering.kind,Kind.CHAIR)
        self.assertEqual(assess_activities(floor,1,members).writing_seats,1)
        self.assertEqual(assess_activities(floor,1,members[:1]).writing_seats,0)

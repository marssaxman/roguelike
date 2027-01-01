from dataclasses import replace
from unittest import TestCase

from furnishing import AssemblyKind, FurnishedRoom, FurnitureAssembly, Kind, Placement, Site, SizedOffering
from furnishing.craftsmanship import grade_probabilities, room_craftsmanship


class CraftsmanshipTests(TestCase):
    def test_interpolated_probabilities(self) -> None:
        for prestige, expected in (
            (0., (.90, .09, .01)),
            (.125, (.775, .20, .025)),
            (.375, (.425, .455, .12)),
            (.5, (.20, .60, .20)),
            (.625, (.12, .455, .425)),
            (.875, (.025, .20, .775)),
            (1., (.01, .09, .90)),
        ):
            with self.subTest(prestige=prestige):
                weights = grade_probabilities(prestige)
                self.assertAlmostEqual(sum(weights), 1.)
                for weight, target in zip(weights, expected, strict=True):
                    self.assertAlmostEqual(weight, target)

    def test_primary_identity_controls_only_acquired_members(self) -> None:
        desk = Placement(SizedOffering(1, Kind.DESK), Site(1, (3, 3), (3, 4)))
        seat = Placement(SizedOffering(2, Kind.CHAIR), Site(1, (3, 4), (3, 4)))
        spare = Placement(SizedOffering(3, Kind.CHAIR), Site(1, (4, 3), (4, 3)))
        guard = Placement(SizedOffering(4, Kind.GUARD_STATION), Site(1, (6, 3), (6, 4)))
        assembly = FurnitureAssembly(AssemblyKind.WRITING_STATION, (1, 2))
        room = FurnishedRoom(1, (0.,)*8, .5, 42, (desk, seat, spare, guard), (assembly,), None)
        grades = room_craftsmanship(room)
        self.assertEqual(grades, room_craftsmanship(room))
        self.assertEqual(grades, room_craftsmanship(replace(room, placements=room.placements[::-1])))
        self.assertEqual(grades[2], grades[1])
        self.assertNotEqual(grades[3], grades[1])  # This spare beside the desk has a different grade.
        for item in (desk, spare, guard):
            alone = replace(room, placements=(item,), assemblies=())
            self.assertEqual(room_craftsmanship(alone), {item.offering.id: grades[item.offering.id]})

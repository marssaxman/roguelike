"""Furniture-use presentation and selection, independent of physical occupancy."""

from unittest import TestCase

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing import BedPose, FurnishedRoom, Kind, Offering, Placement, Pose, RectSite, Site
from household.discomfort import URGENCY
from household.environment import Activity, Opportunity
from household.habituation import CONFIGURATIONS
from household.poses import resident_poses, sleeping_pose
from household.report import report
from household.viewer import Lab
from maze.basemap import Position
from sdl_support import software_video
from test_household_lab import resident
from tower_lab_view import Canvas


class HouseholdPoseTests(TestCase):
    def test_couch_cushions_and_armchair_use(self) -> None:
        couch = Placement(Offering(1, Kind.SETTEE), RectSite(1, (5, 5), (5, 6), Pose(2, 1, "north")))
        armchair = Placement(Offering(2, Kind.ARMCHAIR), Site(1, (8, 8), (9, 8)))
        room = FurnishedRoom(1, (0.,)*8, 0, (couch, armchair), (), None)
        people = [resident(i, position, (0, 0, 0, 0))
                  for i, position in enumerate(((5, 6), (6, 6), (9, 8)))]
        for i, person in enumerate(people):
            item = couch if i < 2 else armchair
            person.plan = Opportunity(Activity.REST, person.position, (1, item.offering.id), item.offering.kind)
            person.mode = "Rest"
        poses = resident_poses({1: room}, people)
        self.assertEqual([pose.sprite for pose in poses.values()], ["seated", "seated", "seated east"])
        self.assertEqual([int(pose.bounds[0]) for pose in poses.values()], [5, 6, 8])
        self.assertEqual([int(pose.bounds[1]) for pose in poses.values()], [5, 5, 8])
        people[0].mode = "Travel"
        self.assertEqual(resident_poses({1: room}, people)[0].sprite, "standing")
        people[0].mode, people[0].plan = "Idle", None
        self.assertEqual(resident_poses({1: room}, people)[0].bounds, (5, 6, 1, 1))

    def test_bed_orientation_and_shared_bed_lanes(self) -> None:
        for back, width, height in (("north", 2, 3), ("south", 2, 3), ("west", 3, 2), ("east", 3, 2)):
            site = RectSite(1, (4, 4), (3, 4), BedPose(width, height, back))
            for lane in (0, 1):
                pose = sleeping_pose(site, lane)
                self.assertEqual(pose.sprite, f"sleep {back}")
                x, y, w, h = pose.bounds
                self.assertTrue(4 <= x and 4 <= y and x+w <= 4+width and y+h <= 4+height)
                self.assertEqual((w, h), (1., 1.5) if width == 2 else (1.5, 1.))
        bed = Placement(Offering(1, Kind.BED), RectSite(1, (4, 4), (3, 4), BedPose(2, 3, "north")))
        room = FurnishedRoom(1, (0.,)*8, 0, (bed,), (), None)
        people = [resident(i, position, (0, 0, 0, 0))
                  for i, position in enumerate(((3, 4), (3, 5)))]
        for person in people:
            person.plan = Opportunity(Activity.SLEEP, person.position, (1, 1), Kind.BED, capacity=2)
            person.mode = "Sleep"
        people[0].ready, people[1].ready = 3200, 3300
        poses = resident_poses({1: room}, people)
        self.assertEqual([poses[i].bounds[0] for i in (0, 1)], [4, 5])
        self.assertEqual([person.position for person in people], [(3, 4), (3, 5)])

    def test_click_displayed_furniture_occupant_without_changing_simulation(self) -> None:
        with software_video():
            window = new_window(1280, 850, flags=lib.SDL_WINDOW_HIDDEN)
            renderer = new_renderer(window, driver="software", vsync=0)
            lab = Lab(window, Canvas(renderer), 42, 8, 6, CONFIGURATIONS["strong"], URGENCY)
            lab.simulation.advance_to(600)
            before = report(lab.scene, lab.simulation)
            lab.draw(present=False)
            poses = resident_poses(lab.scene.furnished.rooms, lab.simulation.people)
            for identity, sprite in ((1, "sleep west"), (5, "seated")):
                self.assertEqual(poses[identity].sprite, sprite)
                x, y, w, h = lab.display_rect(poses[identity])
                lab.click((x + w/2, y + h/2))
                self.assertEqual(lab.selected, identity)
                lab.draw(present=False)
            self.assertEqual(report(lab.scene, lab.simulation), before)
            self.assertEqual(renderer.read_pixels(format="RGB").shape, (850, 1280, 3))
            lab.buttons.clear()
            del lab, renderer, window

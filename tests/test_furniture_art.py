"""The supplied atlas covers every physical pose and faces seats correctly."""
from dataclasses import replace
from unittest import TestCase

from PIL import Image

from art_pack import BUNDLED, bundled_furniture, load_atlas
from furnishing import FurnishedRoom, FurnitureAssembly, AssemblyKind, Kind, Placement, RectSite, Site, SizedOffering, occupied_tiles
from furnishing.geometry import poses_for, sizes_for
from furniture_art import chair_direction, furniture_frames, pose_key

FLOOR = frozenset((x,y) for x in range(20) for y in range(20))


class FurnitureArtTests(TestCase):
    def test_all_sizes_orientations_and_row_major_cells(self) -> None:
        expected_keys: set[str] = set()
        anchor = (3,4)
        definitions = bundled_furniture()
        for kind in Kind:
            for size in sizes_for(kind):
                offering = SizedOffering(1,kind,size)
                for pose in poses_for(offering):
                    sites: list[Site] = ([RectSite(1,anchor,min(pose.interactions(anchor)),pose)]
                             if kind in (Kind.BED,Kind.BOOKCASE,Kind.SETTEE,Kind.WORKTABLE,Kind.BATHTUB,Kind.CHEST)
                             else [Site(1,anchor,(anchor[0]+dx,anchor[1]+dy))
                                   for dx,dy in ((0,-1),(1,0),(0,1),(-1,0))])
                    for site in sites:
                        item = Placement(offering,site)
                        fronts = ("N","E","S","W") if kind is Kind.CHAIR else ("N",)
                        for front in fronts:
                            key = pose_key(item,front)
                            expected_keys.add(key)
                            entry = definitions[key]
                            coords = {(anchor[0]+i%entry.width,anchor[1]+i//entry.width) for i in range(len(entry.frames))}
                            self.assertEqual(coords,occupied_tiles(site))
                            if kind is not Kind.CHAIR:
                                room = FurnishedRoom(1,(0.,)*8,1,(item,),(),None)
                                frames = furniture_frames(BUNDLED,{1:room},{1:FLOOR})
                                self.assertEqual(list(frames.values()),list(entry.frames))
        self.assertEqual(expected_keys,set(definitions))
        self.assertIs(definitions,bundled_furniture())
        first = next(iter(definitions.values())).frames[0].sheet
        with Image.open("assets/furniture/tower-furniture.png") as image:
            self.assertEqual(image.mode,"RGBA")
            self.assertEqual(image.size,(256,144))
            self.assertEqual(load_atlas(first).shape,(144,256,4))

    def test_direction_conventions_and_atlas_fallback(self) -> None:
        from furnishing import BedPose, Pose
        self.assertEqual(pose_key(Placement(SizedOffering(1,Kind.BED,(2,3)),RectSite(1,(4,4),(4,3),BedPose(3,2,"east")))),"double bed:E")
        self.assertEqual(pose_key(Placement(SizedOffering(1,Kind.BOOKCASE,(1,6)),RectSite(1,(4,4),(4,5),Pose(6,1,"north")))),"bookcase:S6")
        for kind in (Kind.RANGE,Kind.CUPBOARD,Kind.DESK,Kind.BEDSIDE_STAND,Kind.WASHSTAND,Kind.ARMCHAIR):
            self.assertEqual(pose_key(Placement(SizedOffering(1,kind),Site(1,(4,4),(4,3)))),f"{kind.value}:N")
        pack = replace(BUNDLED,name="Furniture fallback test",furniture={})
        with self.assertLogs("art_pack"):
            self.assertIs(pack.furniture_pose("chair:E"),BUNDLED.furniture_pose("chair:E"))

    def test_assembly_chair_faces_adjacent_cell_not_anchor(self) -> None:
        from furnishing import Pose
        table = Placement(SizedOffering(1,Kind.WORKTABLE,(1,4)),RectSite(1,(4,4),(4,5),Pose(4,1)))
        other = Placement(SizedOffering(2,Kind.DESK),Site(1,(6,6),(6,5)))
        chair = Placement(SizedOffering(3,Kind.CHAIR),Site(1,(6,5),(6,5)))
        room = FurnishedRoom(1,(0.,)*8,1,(table,other,chair),(FurnitureAssembly(AssemblyKind.DINING_SET,(1,3)),),None)
        self.assertEqual(chair_direction(chair,room,FLOOR),"N")
        self.assertEqual(chair_direction(chair,replace(room,placements=(other,chair),assemblies=()),FLOOR),"S")
        self.assertEqual(chair_direction(chair,replace(room,placements=(chair,),assemblies=()),frozenset({(7,5)})),"E")

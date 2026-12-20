"""Tests of provenance, recorded physical evidence and blind presentation."""

from base64 import b64decode
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from typing import Any, ClassVar
import json
from hashlib import sha256

from PIL import Image

from activity_lab.allocation import Condition
from activity_lab.experiment import Architecture, Case, allocate_floor, architecture, json_bytes, fingerprint, generate_room, room_seed, vector
from activity_lab.observations import check_case
from activity_lab.presentation import presentation_order, physical_signature, placements_for

ROOT = Path(__file__).resolve().parents[1] / "experiments/activity-1"


class BlindParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.images: list[dict[str,str | None]] = []
        self.attributes: list[tuple[str,str | None]] = []
        self.text: list[str] = []
        self.h3 = False
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str,str | None]]) -> None:
        self.tags.append(tag)
        self.attributes.extend(attrs)
        if tag == "img":
            self.images.append(dict(attrs))
        self.h3 = tag == "h3"

    def handle_data(self, data: str) -> None:
        self.text.append(data)
        if self.h3:
            self.ids.append(data.strip())


class ActivityExperimentTests(TestCase):
    primary: ClassVar[dict[str, Any]]
    mapping: ClassVar[dict[str, Any]]
    geometry: ClassVar[dict[int, Architecture]]
    @classmethod
    def setUpClass(cls) -> None:
        cls.primary = json.loads((ROOT/"reveal/primary.json").read_text())
        cls.mapping = json.loads((ROOT/"reveal/mapping.json").read_text())
        cls.geometry = {level:architecture(42,level) for level in (8,7)}

    def test_geometry_and_local_seeds_independent_of_condition(self) -> None:
        for level,geom in self.geometry.items():
            self.assertEqual(len(geom.floor.analysis.rooms),8 if level==8 else 17)
            for rid in geom.floor.analysis.rooms:
                seeds = {room_seed(Case(42,level,c,allocation_seed),rid)
                         for c in Condition for allocation_seed in (3,19)}
                self.assertEqual(len(seeds),1)
        self.assertNotEqual(room_seed(Case(42,8,Condition.A),1),room_seed(Case(42,8,Condition.A),2))
        a = allocate_floor(self.geometry[8].floor.analysis,Case(42,8,Condition.A))
        b = allocate_floor(self.geometry[8].floor.analysis,Case(42,8,Condition.A,5))
        self.assertNotEqual(a.matrix,b.matrix)

    def test_recorded_primary_and_replication_audits(self) -> None:
        records = {**self.primary["cases"],**json.loads((ROOT/"reveal/replication.json").read_text())["cases"]}
        self.assertEqual(len(records),18)
        identical: dict[str,tuple[object,object]] = {}
        repeated = 0
        for record in records.values():
            c = record["case"]
            floor = self.geometry[c["floor"]].floor
            audit = check_case(floor,record)
            self.assertEqual(audit["local_failures"],[])
            self.assertEqual(audit["floor_missing_endpoints"],[])
            for rid,room in record["rooms"].items():
                # This is a historical record; its source digest belongs to the
                # pre-continuity engine and must not depend on today's checkout.
                key = sha256(json_bytes([self.primary["cache_schema"], self.primary["engine_revision"],
                                        self.primary["engine_fingerprint"], self.primary["environment"],
                                        self.primary["generator_revision"], fingerprint(floor), int(rid),
                                        room["intended"], room["room_seed"], 1.])).hexdigest()
                self.assertEqual(key,room["cache_key"])
                result = room["placements"],room["realized"]
                if key in identical:
                    repeated += 1
                    self.assertEqual(identical[key],result)
                identical[key] = result
        self.assertGreater(repeated,0)

    def test_room_reproduces_from_exact_saved_inputs(self) -> None:
        # An actual furnished room selected by stable architecture and case key.
        record = self.primary["cases"]["42-8-20261220-A"]
        room = record["rooms"]["6"]
        spec = vector(dict(zip(("cooking","eating","reading","writing"),room["intended"])))
        generated = generate_room(self.geometry[8].floor,6,spec,room["room_seed"])
        for key,value in generated.items():
            if key != "seconds":
                self.assertEqual(value,room[key])
        other = generate_room(self.geometry[8].floor,6,spec,room["room_seed"])
        self.assertEqual(generated["placements"],other["placements"])
        self.assertEqual(generated["realized"],other["realized"])

    def test_blind_html_contains_only_anonymous_maps(self) -> None:
        self.assertEqual(presentation_order(self.primary["cases"]),self.mapping)
        rooms, floors = self.mapping["rooms"],self.mapping["floors"]
        self.assertEqual(len(rooms),30)
        self.assertEqual(len(floors),12)
        self.assertEqual(len({i["id"] for i in (*rooms,*floors)}),42)
        self.assertEqual(len({i["case"] for i in floors}),12)
        architecture_ids = [(self.primary["cases"][i["case"]]["case"]["floor"],i["room"]) for i in rooms]
        self.assertTrue(all(a!=b for a,b in zip(architecture_ids,architecture_ids[1:])))

        for name,expected in (("blind-rooms.html",rooms),("blind-floors.html",floors)):
            raw = (ROOT/name).read_text()
            parser = BlindParser()
            parser.feed(raw)
            ids = [item["id"] for item in expected]
            self.assertEqual(parser.ids,ids)
            self.assertEqual([im["alt"] for im in parser.images],ids)
            self.assertNotIn("iframe",parser.tags)
            self.assertNotIn("a",parser.tags)
            for image in parser.images:
                self.assertEqual(set(image),{"class","src","width","height","alt"})
                src = image["src"]
                assert src is not None
                self.assertTrue(src.startswith("data:image/png;base64,"))
                with Image.open(BytesIO(b64decode(src.split(",",1)[1]))) as im:
                    self.assertEqual(im.size,(int(image["width"] or 0),int(image["height"] or 0)))
                    self.assertEqual(im.info,{})
            # Check visible text and every non-image attribute for reveal tokens.
            without_images = " ".join(parser.text+[value or "" for name,value in parser.attributes if name!="src"])
            for key in self.primary["cases"]:
                self.assertNotIn(key,without_images)
            for forbidden in ("inventory-seed","allocation seed","tower seed","intended vector","realized score",
                              "Condition A","Condition B","Condition C","Condition D","Condition E","Condition F",
                              "mapping.json","reveal/","primary.json"):
                self.assertNotIn(forbidden.lower(),without_images.lower())

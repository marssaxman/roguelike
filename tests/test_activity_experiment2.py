"""Experiment two's recorded provenance, audits and blind presentation."""

from base64 import b64decode
from io import BytesIO
from math import fsum
from pathlib import Path
from typing import Any, ClassVar
from unittest import TestCase
import json

from PIL import Image

from activity_lab.experiment2 import (
    ARCHITECTURES, ALLOCATION_SEEDS, Case2, Method, Vocabulary,
    allocate_case, cache_key2, case_from_record, generate_room2, local_seed, local_vector,
    read_record,
)
from activity_lab.experiment import Architecture, fingerprint
from activity_lab.observations2 import audit_case, betweenness, pairwise_profiles, similarity
from activity_lab.presentation2 import blind_floors, blind_rooms, geometry_cache2, review_mapping
from test_activity_experiment import BlindParser

ROOT = Path(__file__).resolve().parents[1]/"experiments/activity-2"


class ExperimentTwoTests(TestCase):
    primary: ClassVar[dict[str,Any]]
    replica: ClassVar[dict[str,Any]]
    geometries: ClassVar[dict[tuple[int,int],Architecture]]
    mapping: ClassVar[dict[str,Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.primary = read_record(ROOT/"reveal"/"primary.json.gz")["cases"]
        cls.replica = read_record(ROOT/"reveal"/"replication.json.gz")["cases"]
        cls.geometries = geometry_cache2(cls.primary)
        cls.mapping = read_record(ROOT/"reveal"/"mapping.json")

    def test_full_factorial_and_seed_provenance(self) -> None:
        self.assertEqual(len(self.primary),200)
        self.assertEqual(len(self.replica),20)
        self.assertEqual(len({r["case"]["allocation_seed"] for r in self.primary.values()}),5)
        for key,geometry in self.geometries.items():
            floor = geometry.floor
            areas = {rid:len(r.tiles) for rid,r in sorted(floor.analysis.rooms.items())}
            digest = fingerprint(floor)
            for record in (*self.primary.values(),*self.replica.values()):
                case = case_from_record(record)
                if (case.tower_seed,case.floor)!=key:
                    continue
                self.assertEqual(record["floor_fingerprint"],digest)
                allocation = allocate_case(areas,case)
                for rid,row in allocation.matrix.items():
                    saved = record["rooms"][str(rid)]
                    activities = local_vector(row,case.vocabulary)
                    self.assertEqual(list(activities),saved["intended"])
                    self.assertEqual(local_seed(case,rid),saved["room_seed"])
                    self.assertEqual(cache_key2(digest,rid,activities,saved["room_seed"]),saved["cache_key"])
                for activity in allocation.quantities:
                    self.assertAlmostEqual(fsum(row[activity] for row in allocation.matrix.values()),
                                           record["totals"][activity],delta=1e-12)

    def test_original_vocabulary_allocation_matches_experiment_one(self) -> None:
        old = json.loads((ROOT.parent/"activity-1/reveal/primary.json").read_text())["cases"]
        for record in old.values():
            c = record["case"]
            if c["condition"] not in ("A","B","E","F"):
                continue
            case = Case2(c["tower_seed"],c["floor"],Method(c["condition"]),Vocabulary.V1,c["allocation_seed"])
            new = self.primary[case.key]
            self.assertEqual(record["totals"],new["totals"])
            self.assertEqual(record["draws"],new["draws"])
            self.assertEqual(record["quantities"],new["quantities"])
            for rid,room in record["rooms"].items():
                self.assertEqual(room["intended"],new["rooms"][rid]["intended"])
                self.assertEqual(room["room_seed"],new["rooms"][rid]["room_seed"])

    def test_furnishing_variant_changes_only_local_seed(self) -> None:
        for record in self.replica.values():
            c = case_from_record(record)
            original = Case2(c.tower_seed,c.floor,c.method,c.vocabulary,c.allocation_seed)
            previous = self.primary[original.key]
            self.assertEqual(record["floor_fingerprint"],previous["floor_fingerprint"])
            self.assertEqual(record["draws"],previous["draws"])
            self.assertEqual(record["quantities"],previous["quantities"])
            for rid,room in record["rooms"].items():
                old = previous["rooms"][rid]
                self.assertEqual(room["intended"],old["intended"])
                self.assertNotEqual(room["room_seed"],old["room_seed"])

    def test_recorded_physical_audits_and_replay(self) -> None:
        for seed,level in ARCHITECTURES:
            for vocabulary in Vocabulary:
                case = Case2(seed,level,Method.G,vocabulary,ALLOCATION_SEEDS[0])
                record = self.primary[case.key]
                floor = self.geometries[seed,level].floor
                audit = audit_case(floor,record)
                self.assertEqual(audit["local_failures"],[])
                self.assertEqual(audit["floor_missing_endpoints"],[])
                self.assertEqual(audit["isolated_unoccupied"],0)
                self.assertEqual(audit["floor_isolated_unoccupied"],0)
                rid = min(floor.analysis.rooms)
                saved = record["rooms"][str(rid)]
                # Use recorded vector order, since the serialized dictionary is sorted.
                from activity_lab.vocabulary import ALL_ACTIVITIES
                activities = local_vector(dict(zip(ALL_ACTIVITIES,saved["intended"])),vocabulary)
                actual = generate_room2(floor,rid,activities,saved["room_seed"])
                for field in actual:
                    if field!="seconds":
                        self.assertEqual(actual[field],saved[field])

    def test_descriptive_measures(self) -> None:
        self.assertEqual(similarity((1.,0.),(2.,0.)),1.)
        self.assertEqual(similarity((1.,0.),(0.,2.)),0.)
        self.assertIsNone(similarity((0.,0.),(1.,0.)))
        self.assertEqual(pairwise_profiles([(1.,0.),(0.,1.),(0.,0.)])["excluded_empty"],2)
        for geom in self.geometries.values():
            centrality = betweenness(geom.floor.analysis)
            self.assertTrue(all(0<=b<=1+1e-12 for b in centrality.values()))
            for r in geom.floor.analysis.rooms.values():
                if r.degree==1:
                    self.assertEqual(centrality[r.id],0.)

    def test_both_blind_galleries_match_mapping_without_hidden_data(self) -> None:
        mapping = review_mapping(self.primary)
        self.assertEqual(mapping,self.mapping)
        self.assertEqual(len(mapping["rooms"]),50)
        self.assertEqual(len(mapping["floors"]),20)
        self.assertEqual(len({r["id"] for r in (*mapping["rooms"],*mapping["floors"])}),70)
        for name,renderer,items in (("blind-rooms.html",blind_rooms,mapping["rooms"]),
                                    ("blind-floors.html",blind_floors,mapping["floors"])):
            raw = (ROOT/name).read_text()
            self.assertEqual(raw,renderer(self.primary,mapping,self.geometries))
            parser = BlindParser()
            parser.feed(raw)
            self.assertEqual(parser.ids,[r["id"] for r in items])
            self.assertEqual([im["alt"] for im in parser.images],parser.ids)
            self.assertNotIn("a",parser.tags)
            self.assertNotIn("canvas",parser.tags)
            for item in parser.images:
                self.assertEqual(set(item),{"class","src","width","height","alt"})
                value = item["src"]
                assert value is not None
                self.assertTrue(value.startswith("data:image/png;base64,"))
                with Image.open(BytesIO(b64decode(value.split(",",1)[1]))) as im:
                    self.assertEqual(im.info,{})
                    self.assertEqual(im.size,(int(item["width"] or 0),int(item["height"] or 0)))
            text = " ".join(parser.text+[v or "" for attr,v in parser.attributes if attr!="src"])
            for key in self.primary:
                self.assertNotIn(key,text)
            for forbidden in ("V1","V2","allocation seed","tower seed","intended vector","realized score","Condition A",
                              "Condition B","Condition E","Condition F","Condition G","mapping.json","reveal/"):
                self.assertNotIn(forbidden.lower(),text.lower())

"""Independent experiment-two cohort audit, variation and density summaries."""

from collections import defaultdict
from collections.abc import Mapping
from statistics import mean
from typing import Any

from activity_lab.experiment2 import read_record, write_record
from activity_lab.observations2 import across_seed_variation, betweenness, measure_case, similarity
from activity_lab.presentation2 import geometry_cache2
from pathlib import Path


def measure_all(records: Mapping[str,Any]) -> dict[str,Any]:
    geoms = geometry_cache2(records)
    floors = {key:g.floor for key,g in geoms.items()}
    centralities = {key:betweenness(f.analysis) for key,f in floors.items()}
    results = {}
    for i,(key,record) in enumerate(records.items(),1):
        c = record["case"]
        arch = c["tower_seed"],c["floor"]
        results[key] = measure_case(floors[arch],record,centralities[arch])
        if i%20==0 or i==len(records):
            print(f"Independently assessed {i}/{len(records)} floors",flush=True)
    audit_failures = sum(bool(r["audit"]["local_failures"] or r["audit"]["floor_missing_endpoints"] or
                              r["audit"]["floor_isolated_unoccupied"] or r["audit"]["isolated_unoccupied"])
                         for r in results.values())
    if audit_failures:
        raise AssertionError(f"{audit_failures} floors failed the continuity audit.")
    return {"cases":results,"centrality":{f"{k[0]}-{k[1]}":v for k,v in centralities.items()},
            "across_seeds":across_seed_variation(floors,records,results),"audit_failures":audit_failures,
            "density_bins":density_bins(records,results)}


def density_bins(records: Mapping[str,Any], stats: Mapping[str,Any]) -> list[dict[str,Any]]:
    bins: dict[tuple[int,int,str,int],dict[str,list[dict[str,Any]]]] = defaultdict(lambda:defaultdict(list))
    for key,record in records.items():
        c = record["case"]
        if c["furnishing_variant"]:
            continue
        result = stats[key]
        index = int(result["coverage"]/.05)
        bins[c["tower_seed"],c["floor"],c["vocabulary"],index][c["method"]].append(result)
    rows = []
    for (seed,floor,vocab,index),groups in sorted(bins.items()):
        if len(groups)<2:
            continue
        for method,values in sorted(groups.items()):
            rows.append({"seed":seed,"floor":floor,"vocabulary":vocab,"method":method,"n":len(values),
                         "coverage_bin":[index*.05,(index+1)*.05],
                         "mean_coverage":mean(v["coverage"] for v in values),
                         "mean_capacities_per_100_tiles":[mean(100*v["capacities"][i]/v["area"] for v in values) for i in range(8)],
                         "common_activity_similarity":mean(v["variety"]["common_activity"]["similarity"] for v in values),
                         "full_activity_similarity":mean(v["variety"]["full_activity"]["similarity"] for v in values)})
    return rows


def furnishing_replication(primary: Mapping[str,Any], replica: Mapping[str,Any],
                           primary_stats: Mapping[str,Any], replica_stats: Mapping[str,Any]) -> list[dict[str,Any]]:
    original = {(c["tower_seed"],c["floor"],c["allocation_seed"],c["method"],c["vocabulary"]):key
                for key,r in primary.items() for c in (r["case"],)}
    rows = []
    for key,record in replica.items():
        c = record["case"]
        base_key = original[c["tower_seed"],c["floor"],c["allocation_seed"],c["method"],c["vocabulary"]]
        base = primary[base_key]
        if base["totals"]!=record["totals"] or base["draws"]!=record["draws"] or base["quantities"]!=record["quantities"]:
            raise AssertionError("Furnishing replication changed allocation.")
        different = 0
        profiles = []
        for rid,room in record["rooms"].items():
            previous = base["rooms"][rid]
            if previous["intended"]!=room["intended"] or previous["room_seed"]==room["room_seed"]:
                raise AssertionError("Furnishing replication failed to isolate the local seed.")
            different += room["placements"]!=previous["placements"]
            profile = similarity(room["realized"]["scores"],previous["realized"]["scores"])
            if profile is not None:
                profiles.append(profile)
        a,b = primary_stats[base_key],replica_stats[key]
        rows.append({"primary":base_key,"replica":key,"changed_room_layouts":different,
                     "room_count":len(record["rooms"]),"coverage_primary":a["coverage"],"coverage_replica":b["coverage"],
                     "capacity_primary":a["capacities"],"capacity_replica":b["capacities"],
                     "mean_room_profile_similarity":mean(profiles) if profiles else 0.,
                     "profile_pairs":len(profiles)})
    return rows


def build_observation_record(root: Path) -> None:
    primary = read_record(root/"primary.json.gz")["cases"]
    replica = read_record(root/"replication.json.gz")["cases"]
    primary_results = measure_all(primary)
    replica_results = measure_all(replica)
    comparisons = furnishing_replication(primary,replica,primary_results["cases"],replica_results["cases"])
    write_record(root/"observations.json.gz",{"primary":primary_results,"replication":replica_results,
                 "furnishing_replications":comparisons})
    print("Saved independent measurements and all floor audits passed.",flush=True)

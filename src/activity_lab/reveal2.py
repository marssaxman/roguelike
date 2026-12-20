"""The separate experiment-two reveal, with measured comparisons and layer inspection."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from html import escape
from statistics import mean
from typing import Any

from activity_lab.presentation import page
from activity_lab.presentation2 import (
    LAYER_SCRIPT, geometry_cache2, geometry_for, layer_view, room_table, placements,
)
from activity_lab.reveal import fmt, table
from activity_lab.observations2 import relative_geometry, relative_placements
from activity_lab.vocabulary import ALL_ACTIVITIES
from furnishing import Kind

ORDER = "C / E / R / W / Sleep / Bath / Lounge / Storage"


def vector_text(values: Sequence[Any]) -> str:
    return " / ".join(fmt(x) for x in values)


def profile(value: Mapping[str,Any]) -> str:
    return f'{fmt(value["similarity"])} ({value["pairs"]} pairs; {value["excluded_empty"]} excluded)'


def aggregate(records: Mapping[str,Any], stats: Mapping[str,Any]) -> str:
    groups: dict[tuple[str,str],list[dict[str,Any]]] = defaultdict(list)
    for key,r in records.items():
        c = r["case"]
        groups[c["vocabulary"],c["method"]].append(stats[key])
    rows, allocation_rows, repetition_rows, exposure_rows, journey_rows = [],[],[],[],[]
    inventory_rows, transit_rows = [],[]
    for (vocab,method),values in sorted(groups.items()):
        def avg(field: str) -> float:
            return float(mean(v[field] for v in values))
        count = sum(v["rooms"] for v in values)
        rows.append([vocab,method,len(values),count,avg("coverage"),avg("reachable_clear_fraction"),
                     sum(v["empty_rooms"] for v in values)/count,sum(v["sparse_rooms"] for v in values)/count,
                     vector_text([mean(100*v["capacities"][i]/v["area"] for v in values) for i in range(8)]),
                     vector_text([mean(v["mean_scores"][i] for v in values) for i in range(8)]),
                     vector_text([sum(v["intended_without_capacity"][i] for v in values) for i in range(8)]),
                     vector_text([sum(v["secondary_capacity_rooms"][i] for v in values) for i in range(8)]),
                     sum(v["multi_activity_rooms"] for v in values)/count])
        inventory_rows.append([vocab,method,*(mean(100*v["counts"][k.value]/v["area"] for v in values) for k in Kind)])
        allocation_rows.append([vocab,method,mean(v["allocation"]["zero_demand_rooms"]/v["rooms"] for v in values),
                                mean(v["allocation"]["represented_activities_per_room"] for v in values),
                                mean(v["allocation"]["room_density_sd"] for v in values),
                                vector_text([mean(v["allocation"]["per_activity"][a]["entropy"] for v in values) for a in ALL_ACTIVITIES]),
                                vector_text([mean(v["allocation"]["per_activity"][a]["effective_rooms"] for v in values) for a in ALL_ACTIVITIES])])
        variety = [v["variety"] for v in values]
        def avg_similarity(field: str) -> str:
            usable = [v[field] for v in variety if v[field]["pairs"]]
            return f'{fmt(mean(v["similarity"] for v in usable) if usable else None)} ({sum(v[field]["pairs"] for v in variety)} pairs)'
        repetition_rows.append([vocab,method,mean(v["mean_richness"] for v in variety),
                                mean(v["mean_inventory_entropy"] for v in variety),mean(v["mean_common_inventory_entropy"] for v in variety),
                                *(avg_similarity(f) for f in ("common_inventory","full_inventory","common_activity","full_activity")),
                                sum(v["geometry_pairs"] for v in variety),sum(v["exact_duplicates"] for v in variety),
                                sum(v["near_tile_kind_pairs"] for v in variety),sum(v["both_empty"] for v in variety)])
        for name in values[0]["exposure"]["groups"]:
            group = [v["exposure"]["groups"][name] for v in values]
            exposure_rows.append([vocab,method,name,sum(g["rooms"] for g in group),
                                  vector_text([sum(g["intended"][i] for g in group) for i in range(2)]),
                                  vector_text([sum(g["capacities"][i] for g in group) for i in range(2)])])
        private = [v["exposure"] for v in values]
        with_private = [v for v in private if v["private_rooms"]]
        transit_rows.append([vocab,method,len(with_private),sum(v["private_rooms"] for v in private),
                             sum(v["private_communal_rooms"] for v in private),
                             sum(v["arrival_private"] for v in private),
                             mean(v["private_mean_depth"] for v in with_private) if with_private else None,
                             mean(v["private_mean_betweenness"] for v in with_private) if with_private else None,
                             sum(v["other_rooms_requiring_private_transit"] for v in private),
                             sum(v["shortest_arrival_paths_crossing_private"] for v in private),
                             sum(v["private_rooms_on_actual_stair_route"] for v in private)])
        exposure_rows.append([vocab,method,"private / communal co-use",sum(v["private_rooms"] for v in private),
                              "—",sum(v["private_communal_rooms"] for v in private)])
        exposure_rows.append([vocab,method,"destinations requiring private transit",
                              sum(v["other_rooms_requiring_private_transit"] for v in private),"—",
                              f'{sum(v["private_rooms_on_actual_stair_route"] for v in private)} private spaces on actual stair routes'])
        for i,name in enumerate(("Cooking to eating","Reading to writing")):
            trips = [v["journeys"][i] for v in values]
            medians = [t["median_steps"] for t in trips if t["median_steps"] is not None]
            journey_rows.append([vocab,method,name,sum(t["sources"] for t in trips),sum(t["targets"] for t in trips),
                                 f'{sum(t["missing_source"] or t["missing_target"] for t in trips)}/{len(trips)}',
                                 sum(t["unreachable_sources"] for t in trips),mean(medians) if medians else None,
                                 *(sum(t["relations"][r] for t in trips) for r in ("same room","neighbor","remote"))])
    return (
        "<h3>Physical realization</h3>"+table(["Vocabulary","Method","Floors","Rooms","Mean coverage","Mean reachable clear",
            "Empty room fraction","Sparse room fraction","Capacities / 100 tiles ("+ORDER+")","Mean realized scores ("+ORDER+")",
            "Intended without full capacity (sum)","Unintended full capacity rooms (sum)","Multi-activity room fraction"],rows)
        +"<h3>Furnishing counts per 100 interior tiles</h3>"+table(["Vocabulary","Method",*(k.value for k in Kind)],inventory_rows)
        +"<h3>Intended distribution</h3>"+table(["Vocabulary","Method","Mean empty-demand fraction","Activities / room",
            "Mean within-floor density SD","Mean per-activity normalized entropy","Mean effective rooms ("+ORDER+")"],allocation_rows)
        +"<h3>Within-floor repetition</h3>"+table(["Vocabulary","Method","Mean inventory richness","Normalized inventory entropy",
            "Common-kind entropy","Common inventory similarity","All inventory similarity","Common activity similarity",
            "All activity similarity","Identical-geometry pairs","Exact physical duplicates","Near tile-kind pairs","Both empty"],repetition_rows)
        +"<h3>Social exposure diagnostics</h3>"+table(["Vocabulary","Method","Architectural group / observation","Room count",
            "Sleep / bathing intended","Sleep / bathing capacities or co-use count"],exposure_rows)
        +"<h3>Private activity and transit</h3>"+table(["Vocabulary","Method","Floors with private facilities",
            "Private rooms","Also communal","Private arrival rooms","Mean private depth","Mean private betweenness",
            "Other destinations requiring private transit","Shortest arrival paths crossing private",
            "Private rooms on actual stair routes"],transit_rows)
        +"<h3>Walking relationships</h3>"+table(["Vocabulary","Method","Journey","Sources","Targets","Floors missing facility",
            "Unreachable sources","Mean of available floor medians","Same room","Neighbor","Remote"],journey_rows))


def case_table(records: Mapping[str,Any], measurements: Mapping[str,Any]) -> str:
    rows = []
    for key,record in sorted(records.items()):
        c,s = record["case"],measurements[key]
        rows.append([key,c["tower_seed"],c["floor"],c["allocation_seed"],c["furnishing_variant"],c["vocabulary"],c["method"],
                     s["coverage"],s["reachable_clear_fraction"],s["empty_rooms"],vector_text(s["capacities"]),
                     s["variety"]["full_inventory"]["similarity"],s["exposure"]["private_rooms"],
                     s["exposure"]["other_rooms_requiring_private_transit"]])
    return table(["Case key","Seed","Floor","Allocation seed","Furnishing variant","Vocabulary","Method","Coverage",
                  "Reachable clear","Empty rooms","Capacities ("+ORDER+")","Inventory similarity",
                  "Private rooms","Other rooms requiring private transit"],rows)


def build_reveal2(primary: Mapping[str,Any], replica: Mapping[str,Any], observations: Mapping[str,Any],
                  mapping: Mapping[str,Any], calibration: Mapping[str,Any]) -> str:
    records = primary["cases"]
    replica_records = replica["cases"]
    stats = observations["primary"]["cases"]
    replica_stats = observations["replication"]["cases"]
    geoms = geometry_cache2(records)
    floor_aliases = {item["case"]:item["id"] for item in mapping["floors"]}
    room_aliases: dict[str,dict[int,str]] = defaultdict(dict)
    sample_duplicates: dict[tuple[Any,...],list[str]] = defaultdict(list)
    room_map = []
    for item in mapping["rooms"]:
        key,rid,alias = item["case"],item["room"],item["id"]
        r = records[key]
        c = r["case"]
        room_aliases[key][rid] = alias
        floor = geometry_for(r,geoms).floor
        sig,_ = relative_placements(floor,rid,placements(r,rid))
        sample_duplicates[(c["tower_seed"],c["floor"],rid,relative_geometry(floor,rid),sig)].append(alias)
        room_map.append([alias,floor_aliases.get(key,"—"),key,c["vocabulary"],c["method"],c["tower_seed"],c["floor"],rid])
    comparisons = observations["furnishing_replications"]
    intro = """<p><strong>DO NOT OPEN UNTIL AFTER BOTH REVIEWS.</strong> These pages disclose the anonymous mappings, allocation settings and independent measurements. Human judgments and conclusions remain pending.</p>
<p>Supporting material: <a href="design.md">locked design</a> · <a href="continuity.md">continuity correction</a> · <a href="vocabulary.md">vocabulary calibration</a> · <a href="mapping.json">mapping</a> · <a href="primary.json.gz">primary records</a> · <a href="replication.json.gz">furnishing replication</a> · <a href="observations.json.gz">measurements</a>.</p>"""
    body = """<section class="guide"><h2>Measurement conventions</h2>
<p>Activity order throughout is cooking, eating, reading, writing, sleeping, bathing, lounging, storage. V1 has the first four intended intensities. Intended demand is an intensity, while realized scores describe opportunities and usable capacities count physical facilities, seats or sleeping places. The common original four activities are compared alongside the entire eight-activity vocabulary. Storage includes accessible cupboard and bookcase opportunities in V1; absent V1 intentions are zero when computing unintended support. No quantity is a universal quality score.</p>
<p>Inventory and activity-profile similarity use normalized proportions and one minus half their L1 distance. Empty-vector pairs are excluded and counted separately in the raw observations. Normalized inventory entropy uses the available catalog size, and a common-six-kind entropy is also reported. Physical repetition is measured separately using identical relative architecture and relative actual placements; near repetition uses at least 0.85 occupied-tile-kind Jaccard similarity. Across-seed supported and leading activity sets are affordance descriptors, not named room roles.</p>
<p>Sleeping and bathing are provisional private opportunities. Betweenness is the fraction of shortest room-graph paths between other rooms, normalized over directed pairs. Groups overlap. Removing private rooms from the room graph (except the arrival room) diagnoses destinations requiring passage through at least one private space. Actual shortest routes use the ordinary chair-free furnished network. The heatmap is a measurement overlay, never an allocator input.</p>
<p>Sparse means at most ten percent footprint coverage. Density-bin comparisons are descriptive, use fixed 0.05-wide coverage intervals and only compare methods represented within the same vocabulary and architecture. They do not identify the cause of human preference. A follow-up could prospectively vary spaciousness for F/G and the incremental controls until density distributions overlap on a separate calibration cohort, then run a new matched blind review.</p>
<p>Walking distances use actual doors and passages as traversable, with every furniture footprint blocked. Missing facilities and unreachable sources are recorded separately. No missing journey is scored as a zero-distance success.</p></section>"""
    body += "<h2>Primary aggregate measurements</h2>"+aggregate(records,stats)
    body += "<h2>Furnishing-seed replication measurements</h2>"+aggregate(replica_records,replica_stats)
    body += "<h3>Matched local-randomness comparison</h3>"+table(
        ["Primary","Independent furnishing seed","Changed room layouts","Rooms","Primary coverage","Replica coverage",
         "Primary capacity","Replica capacity","Mean nonempty per-room score profile similarity"],
        [[x["primary"],x["replica"],x["changed_room_layouts"],x["room_count"],x["coverage_primary"],x["coverage_replica"],
          vector_text(x["capacity_primary"]),vector_text(x["capacity_replica"]),x["mean_room_profile_similarity"]] for x in comparisons])
    body += "<h2>Across allocation seeds</h2>"+table(
        ["Seed","Floor","Vocabulary","Method","Allocations","Coverage range","Coverage SD","Empty room range","Capacity ranges ("+ORDER+")","Effective room ranges ("+ORDER+")",
         "Common floor profile similarity","Full floor profile similarity","Mean distinct supported sets per room",
         "Mean distinct leading sets per room","Exact room repeats","Near tile-kind pairs","Same-geometry pairs"],
        [[x["seed"],x["floor"],x["vocabulary"],x["method"],x["allocations"],
          "–".join(fmt(v) for v in x["coverage_range"]),x["coverage_sd"],
          "–".join(str(v) for v in x["empty_room_range"]),
          " / ".join(f"{fmt(a)}–{fmt(b)}" for a,b in x["capacity_ranges"]),
          " / ".join(f"{fmt(a)}–{fmt(b)}" for a,b in x["concentration_ranges"]),
          profile(x["common_floor_profile"]),profile(x["full_floor_profile"]),
          x["mean_distinct_supported_activity_sets_per_room"],x["mean_distinct_leading_scores_per_room"],
          x["same_room_arrangements"]["exact_duplicates"],x["same_room_arrangements"]["near_tile_kind_pairs"],
          x["same_room_arrangements"]["geometry_pairs"]] for x in observations["primary"]["across_seeds"]])
    body += "<h2>Comparable physical density bins</h2>"+table(
        ["Seed","Floor","Vocabulary","Coverage bin","Method","Cases","Mean coverage","Capacity / 100 tiles ("+ORDER+")",
         "Common activity similarity","Full activity similarity"],
        [[x["seed"],x["floor"],x["vocabulary"],f'{x["coverage_bin"][0]:.2f}–{x["coverage_bin"][1]:.2f}',
          x["method"],x["n"],x["mean_coverage"],vector_text(x["mean_capacities_per_100_tiles"]),
          x["common_activity_similarity"],x["full_activity_similarity"]] for x in observations["primary"]["density_bins"]])
    cal_groups: dict[tuple[str,float],list[dict[str,Any]]] = defaultdict(list)
    for r in calibration["cases"]:
        cal_groups[r["activity"],r["intensity"]].append(r)
    body += "<h2>Vocabulary calibration evidence</h2>"+table(["Activity","Intensity","Trials","Trials with full capacity",
                 "Mean capacity","Mean realized score","Mean furnishing count"],
        [[a,i,len(group),sum(r["capacity"]>0 for r in group),mean(r["capacity"] for r in group),
          mean(r["score"] for r in group),mean(r["physical_count"] for r in group)] for (a,i),group in sorted(cal_groups.items())])
    body += "<h2>Blind individual-room mapping</h2>"+table(
        ["Room ID","Complete-floor blind ID (if sampled)","Case key","Vocabulary","Method","Tower seed","Floor","Room"],room_map)
    body += "<h3>Exact duplicate selected room outcomes</h3><p>"+escape(
        "; ".join(", ".join(ids) for ids in sample_duplicates.values() if len(ids)>1) or "None within the matched room identities.")+"</p>"
    body += "<h2>Complete-floor reveal and physical inspection</h2>"
    review_keys = {item["case"] for item in mapping["rooms"]} | set(floor_aliases)
    maximum = max(v for key in review_keys for room in records[key]["rooms"].values() for v in room["intended"])
    order = [item["case"] for item in mapping["floors"]]+sorted(review_keys-set(floor_aliases))
    for key in order:
        r = records[key]
        c = r["case"]
        geometry = geometry_for(r,geoms)
        centrality = {int(i):v for i,v in observations["primary"]["centrality"][f'{c["tower_seed"]}-{c["floor"]}'].items()}
        s = stats[key]
        label = floor_aliases.get(key,key)
        body += (f'<article class="card" id="{escape(label)}"><h3>{escape(label)}</h3>'
                 f'<p>{escape(key)} · vocabulary {c["vocabulary"]} · condition {c["method"]} · '
                 f'seed {c["tower_seed"]}, floor {c["floor"]}, allocation {c["allocation_seed"]}, '
                 f'furnishing variant {c["furnishing_variant"]}</p>'
                 f'<p>Exact total demand: {escape(" / ".join(repr(r["totals"][a]) for a in ALL_ACTIVITIES if a in r["totals"]))}. Shared settings q=.25, alpha=2, lambda=1/.03, spaciousness=1.</p>'
                 f'<code>venv/bin/python activity_experiment2.py reproduce {escape(key)}</code>'
                 +layer_view(r,geometry,centrality,maximum)+room_table(r,geometry,centrality,room_aliases[key])
                 +f'<p>Coverage {fmt(s["coverage"])} · mechanically isolated unoccupied tiles {s["audit"]["isolated_unoccupied"]} · '
                 f'ordinary floor missing endpoints {len(s["audit"]["floor_missing_endpoints"])}.</p></article>')
    body += "<details><summary>All primary case measurements (200 floor plans)</summary>"+case_table(records,stats)+"</details>"
    body += "<details><summary>All furnishing replication measurements</summary>"+case_table(replica_records,replica_stats)+"</details>"
    body += """<h2>Questions for the human reviews</h2><p>Consider the apparent character, missing and excessive provision, repetition, privacy-sensitive journeys, and whether physical density affects preferences. Subjective findings will be recorded after both reviews. The quantitative tables establish no winner.</p>"""
    return page("Experiment 2 · Separate reveal",intro,body+'<style>[hidden]{display:none!important}canvas.map{display:block;max-width:none;height:auto}</style>'+LAYER_SCRIPT,expanded=True)

"""Revealed inspection pages, descriptive comparisons and exact replay commands."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from html import escape
from math import fsum
from statistics import median
from typing import Any

from activity_lab.experiment import ACTIVITIES, Architecture, vector
from activity_lab.observations import CAPACITY_FIELDS
from activity_lab.presentation import (
    ACTIVITY_COLORS, architecture_for, geometry_cache, map_image, map_tag,
    page, physical_signature, placements_for,
)

LAYER_SCRIPT = """<script>
document.querySelectorAll('.layer-view select').forEach(select=>{
select.addEventListener('change',()=>{
const view=select.closest('.layer-view');
view.querySelectorAll('.map-layer').forEach(layer=>layer.hidden=layer.dataset.layer!==select.value);
});
});
</script>"""


def fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value,float):
        return f"{value:.3g}"
    return str(value)


def table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    head = ''.join(f'<th>{escape(h)}</th>' for h in headers)
    body = ''.join('<tr>'+''.join(f'<td>{escape(fmt(v))}</td>' for v in row)+'</tr>' for row in rows)
    return f'<div class="table-scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def layer_view(geometry: Architecture, record: Mapping[str, Any], maximum: float, *, furnished: bool = True) -> str:
    placements = placements_for(record) if furnished else ()
    frames = [("layout", "Floor plan", map_image(geometry,placements,annotate=True))]
    for index, activity in enumerate(ACTIVITIES):
        intended = {int(r):data["intended"][index] for r,data in record["rooms"].items()}
        frames.append((f"intended-{index}", f"Intended {activity} (0–{maximum:.3g})",
                       map_image(geometry,placements,field=intended,maximum=maximum,
                                 color=ACTIVITY_COLORS[index],annotate=True)))
        if furnished:
            realized = {int(r):data["realized"]["scores"][index] for r,data in record["rooms"].items()}
            frames.append((f"realized-{index}",f"Realized {activity} score (0–1)",
                           map_image(geometry,placements,field=realized,color=ACTIVITY_COLORS[index],annotate=True)))
    options = ''.join(f'<option value="{key}">{escape(label)}</option>' for key,label,_ in frames)
    images = ''.join(f'<div class="map-layer" data-layer="{key}"{" hidden" if key!="layout" else ""}>'
                     f'<div class="scroll">{map_tag(image,label)}</div></div>' for key,label,image in frames)
    return f'<div class="layer-view"><label>Map layer <select>{options}</select></label>{images}</div>'


def room_rows(geometry: Architecture, record: Mapping[str, Any], aliases: Mapping[int,str],
              *, furnished: bool = True) -> str:
    headers = ["Room", "Blind room ID", "Tiles", "Architecture", "Room seed", "Intended C / E / R / W"]
    if furnished:
        headers += ["Realized scores", "Full capacities C / E / R / W", "Occupied tiles", "Physically usable objects"]
    rows = []
    for rid, room in sorted(geometry.floor.analysis.rooms.items()):
        data = record["rooms"][str(rid)]
        roles = [f"degree {room.degree}"]
        if room.on_shortest_route:
            roles.append("through route")
        if room.cuts_journey:
            roles.append("mandatory")
        if room.degree == 1:
            roles.append("dead end")
        if rid in (geometry.floor.analysis.arrival_room,geometry.floor.analysis.destination_room):
            roles.append("stairs")
        row: list[Any] = [rid, aliases.get(rid,"—"),len(room.tiles),", ".join(roles),data["room_seed"],
                          " / ".join(repr(x) for x in data["intended"])]
        if furnished:
            actual = data["realized"]
            row += [" / ".join(fmt(x) for x in actual["scores"]),
                    " / ".join(str(actual[f]) for f in CAPACITY_FIELDS),
                    data["occupied"],f'{actual["ordinarily_usable"]}/{len(data["placements"])}']
        rows.append(row)
    return table(headers,rows)


def case_journeys(observation: Mapping[str, Any], record: Mapping[str, Any], geometry: Architecture) -> str:
    rows = []
    details = []
    for trip in observation["journeys"]:
        missing = ", ".join(name for name,flag in ((trip["source"],trip["missing_source"]),(trip["target"],trip["missing_target"])) if flag)
        rows.append([trip["source"]+" → "+trip["target"],trip["sources"],trip["targets"],missing or "none",
                     trip["unreachable_sources"],trip["median_steps"],*(trip["relations"][r] for r in ("same room","neighbor","remote"))])
        # All source-nearest journeys are kept; the visible table helps inspect intervening spaces.
        for j in trip["journeys"]:
            intervening = []
            for rid in j["intervening_rooms"]:
                room = geometry.floor.analysis.rooms[rid]
                actual = record["rooms"][str(rid)]["realized"]
                activities = ", ".join(a for a, field in zip(ACTIVITIES,CAPACITY_FIELDS) if actual[field]) or "no full activity capacity"
                intervening.append(f'{rid} (degree {room.degree}, {activities})')
            details.append([trip["source"]+" → "+trip["target"],j["source_room"],j["destination_room"],j["steps"],
                            " → ".join(map(str,j["rooms"])),len(j["intervening_rooms"]),
                            "; ".join(intervening) or "—",", ".join(j["openings"])])
    return table(["Journey","Source opportunities","Target opportunities","Missing facilities","Unreachable sources",
                  "Median steps","Same room","Adjacent rooms","Remote rooms"],rows)+(
        '<details><summary>Individual nearest journeys and intervening spaces</summary>'+
        table(["Journey","Source room","Destination room","Steps","Room sequence","Intervening spaces","Intervening space evidence","Opening types"],details)+'</details>')


def case_card(label: str, key: str, record: Mapping[str, Any], geometry: Architecture,
              observation: Mapping[str, Any], aliases: Mapping[int,str], maximum: float) -> str:
    c = record["case"]
    description = (f'Condition {c["condition"]} · Tower seed {c["tower_seed"]} · floor {c["floor"]} · allocation seed {c["allocation_seed"]}')
    totals = " / ".join(f'{record["totals"][a]:.5g}' for a in ACTIVITIES)
    circulation = observation["circulation"]
    commands = []
    for rid,data in sorted(record["rooms"].items(),key=lambda kv:int(kv[0])):
        activity_args = " ".join(repr(x) for x in data["intended"])
        commands.append(f'venv/bin/python tower_lab.py --seed {c["tower_seed"]} --floor {c["floor"]} --room {rid} '
                        f'--inventory-seed {data["room_seed"]} --activities {activity_args}')
    replay = "venv/bin/python activity_experiment.py reproduce " + key
    groups = table(["Architectural group","Rooms","Tiles","Intended C/E/R/W","Capacities C/E/R/W"],
                   [[name,", ".join(map(str,g["rooms"])),g["tiles"]," / ".join(fmt(x) for x in g["intended"]),
                     " / ".join(map(str,g["capacities"]))] for name,g in observation["activity_groups"].items()])
    return (f'<article class="card" id="{escape(label)}"><h3>{escape(label)}</h3><p>{escape(description)}<br>'
            f'Intended floor totals C / E / R / W · {totals}</p><code>{escape(replay)}</code>'
            f'{layer_view(geometry,record,maximum)}{room_rows(geometry,record,aliases)}'
            f'<p>Local circulation failures · {len(circulation["local_failures"])}; '
            f'floor missing endpoints · {len(circulation["floor_missing_endpoints"])}; '
            f'reachable clear tiles · {circulation["reachable_tiles"]}/{circulation["walkable_tiles"]}.</p>'
            f'{case_journeys(observation,record,geometry)}<details><summary>Architecture and activity distribution</summary>{groups}</details>'
            f'<details><summary>Replay individual room acquisition decisions in Tower Lab</summary>'
            '<pre style="white-space:pre-wrap">'+escape("\n".join(commands))+'</pre></details></article>')


def aggregate(records: Mapping[str, Any], observations: Mapping[str, Any]) -> str:
    rows = []
    for condition in "ABCDEF":
        stats = [observations[key] for key,record in records.items() if record["case"]["condition"]==condition]
        if not stats:
            continue
        def mean(metric: str) -> float:
            return fsum(s[metric] for s in stats)/len(stats)
        def journey_summary(index: int) -> str:
            all_trips = [s["journeys"][index] for s in stats]
            steps = [j["steps"] for trip in all_trips for j in trip["journeys"]]
            missing = sum(t["missing_source"] or t["missing_target"] for t in all_trips)
            unreachable = sum(t["unreachable_sources"] for t in all_trips)
            return (f'{fmt(median(steps) if steps else None)} steps; '
                    f'{len(steps)} reachable; {unreachable} unreachable; {missing}/{len(stats)} floors missing a facility')
        rows.append([condition,len(stats),mean("empty_rooms"),mean("sparse_rooms"),mean("coverage"),
                     mean("usable_clear_fraction"), " / ".join(str(sum(s["capacities"][a] for s in stats)) for a in ACTIVITIES),
                     " / ".join(str(sum(s["intended_without_capacity"][i] for s in stats)) for i in range(4)),
                     " / ".join(str(sum(s["secondary_capacity_rooms"][i] for s in stats)) for i in range(4)),
                     mean("multiactivity_rooms"),journey_summary(0),journey_summary(1),
                     sum(len(s["circulation"]["local_failures"])+len(s["circulation"]["floor_missing_endpoints"]) for s in stats)])
    return table(["Condition","Floors","Mean empty rooms","Mean sparse rooms","Mean coverage","Mean reachable clear fraction",
                  "Full capacities (sum) C/E/R/W","Positive intention, no full capacity (sum)","Zero intention, full capacity (sum)",
                  "Mean multi-activity rooms","Cooking → eating","Reading → writing","Circulation failures"],rows)


def aggregate_intended(records: Mapping[str, Any], observations: Mapping[str, Any]) -> str:
    metrics = ("empty_fraction", "activities_per_occupied_room", "room_intensity_sd", "room_density_sd",
               "activity_entropy", "effective_rooms", "mean_dominance", "mixture_entropy",
               "area_load_correlation", "draw_count", "mean_quantity", "largest_quantity")
    rows = []
    for key, record in sorted(records.items(), key=lambda item: (item[1]["case"]["floor"], item[1]["case"]["condition"])):
        case = record["case"]
        stats = observations[key]["intended"]
        rows.append([case["condition"], case["floor"], *(stats[m] for m in metrics),
                     " / ".join(fmt(stats[f"{a}_effective_rooms"]) for a in ACTIVITIES)])
    return table(["Condition", "Floor", *metrics, "Effective rooms C/E/R/W"], rows)


def calibration_tables(calibration: Mapping[str,Any]) -> str:
    cols = ("empty_fraction","activities_per_occupied_room","mean_room_intensity","room_intensity_sd","room_density_sd",
            "activity_entropy","effective_rooms","mean_dominance","mixture_entropy","area_load_correlation",
            "draw_count","mean_quantity","largest_quantity")
    rows = [[key,stats["n"],*(stats["metrics"][m]["mean"] for m in cols)]
            for key,stats in sorted(calibration["statistics"].items())]
    parts = [table(["Floor size / condition","Samples",*cols],rows)]
    per_activity = []
    for key,stats in sorted(calibration["statistics"].items()):
        for activity in ACTIVITIES:
            per_activity.append([key,activity,*(stats["metrics"][f"{activity}_{metric}"]["mean"]
                                  for metric in ("entropy","effective_rooms","draw_count","mean_quantity","largest_quantity"))])
    parts.append('<details><summary>Per-activity concentration and quantity statistics</summary>'+
                 table(["Size / condition","Activity","Normalized entropy","Effective rooms","Draw count","Mean quantity","Largest quantity"],per_activity)+'</details>')
    for name,sensitivity in calibration["sensitivity"].items():
        rows = [[key,*(stats[m]["mean"] for m in cols)] for key,stats in sorted(sensitivity["statistics"].items())]
        parts.append(f'<details><summary>{escape(name)} · density {sensitivity["density"]:.3g}, '
                     f'q {sensitivity["parameters"]["q"]:.3g}, alpha {sensitivity["parameters"]["alpha"]:.3g}, '
                     f'lambda {sensitivity["parameters"]["crowding"]:.3g}</summary>'+
                     table(["Floor / condition",*cols],rows)+'</details>')
    return ''.join(parts)


def build_reveal(primary: Mapping[str, Any], replication: Mapping[str, Any] | None, mapping: Mapping[str,Any],
                 observations: Mapping[str,Any], calibration: Mapping[str,Any]) -> str:
    records = primary["cases"]
    geometries = geometry_cache(records)
    maximum = max(v for record in records.values() for row in record["rooms"].values() for v in row["intended"])
    floor_alias = {item["case"]:item["id"] for item in mapping["floors"]}
    room_alias: dict[str,dict[int,str]] = defaultdict(dict)
    duplicates: dict[tuple[int,int,int,str],list[str]] = defaultdict(list)
    room_mapping_rows = []
    for item in mapping["rooms"]:
        key,rid,alias = item["case"],item["room"],item["id"]
        record = records[key]
        c = record["case"]
        room_alias[key][rid] = alias
        signature = physical_signature(placements_for(record,rid))
        duplicates[c["tower_seed"],c["floor"],rid,signature].append(alias)
        room_mapping_rows.append([alias,floor_alias[key],c["condition"],c["tower_seed"],c["floor"],rid])
    intro = """<p><strong>DO NOT OPEN UNTIL AFTER BOTH REVIEWS.</strong> The anonymous identities and measured results are disclosed below. Human judgments belong in a later review record. These measures describe the experiment and do not determine a winning condition.</p>
<p>Supporting data: <a href="primary.json">primary records</a> · <a href="replication.json">replication records</a> ·
<a href="observations.json">independent observations</a> · <a href="calibration.json">calibration summaries</a> ·
<a href="mapping.json">reveal mapping</a> · <a href="design.md">locked experiment design</a>.</p>"""
    body = """<section class="guide"><h2>How to read the measurements</h2>
<p>C/E/R/W denotes cooking, eating, reading and writing. Intended intensities express preferences; realized scores describe opportunities on a different scale. Full capacities count paired preparation stations or distinct usable seats. Shared seats may support several alternatives, so capacities across activities are not additive population estimates.</p>
<p>Empty means no physical placements; sparse includes rooms with at most 10% physical footprint coverage. Reachable clear fraction counts room-owned tiles in the ordinary chair-free component. Zero intended with positive full capacity is an unexpected secondary opportunity; positive intended with zero capacity is recorded separately from zero realized score. No thresholds are used to repair rooms.</p>
<p>Entropy is Shannon entropy normalized by log of the number of rooms for activity concentrations, or log of four activities for room mixtures. Effective rooms is exp of unnormalized entropy. Zero-demand activities and empty room mixtures are omitted from corresponding means, and an empty case has zero entropy/effective rooms by convention. Pearson area/load correlation is set to zero for constant inputs. Standard deviations are population deviations across rooms. Quantity measures include the final fractional remainder.</p>
<p>Journey distances use cardinal steps through actual connected doors and passages, treated as open, with every furnishing footprint blocked. Cooking sources are ranges with ordinary preparation relationships. Eating, reading and writing destinations are distinct associated seats approached from a reachable clear tile in their room. Each source chooses the nearest reachable target, with deterministic tie-breaking. Missing facilities and unreachable sources have explicit counts and contribute no distance observation. Same/neighbor/remote refers to room graph relationship, not distance. Room sequence and opening types describe representative paths; the room table shows independently evaluated opportunities in intervening spaces.</p>
<p>Activity layer colors use a common maximum intended intensity across the primary cases, and a fixed 0–1 range for realized scores. Room labels show exact IDs, with rounded values for the current layer. Architecture groups overlap and are reported independently. No topology enters the allocator.</p></section>"""
    params = primary["parameters"]
    body += (f'<p>Shared primary settings · q {params["q"]:.3g}, alpha {params["alpha"]:.3g}, '
             f'lambda {params["crowding"]:.6g}, demand density {primary["density"]:.3g}; '
             f'mixture C/E/R/W {" / ".join(fmt(x) for x in primary["mixture"])}. '
             f'Engine revision {escape(primary["engine_revision"])}.</p>')
    body += '<h2>Primary cohort intended distributions</h2>'+aggregate_intended(records,observations["primary"])
    body += '<h2>Primary cohort aggregate realized measurements</h2>'+aggregate(records,observations["primary"])
    if replication:
        body += '<h2>Separate replication intended distributions</h2>'+aggregate_intended(replication["cases"],observations["replication"])
        body += '<h2>Separate replication aggregate</h2>'+aggregate(replication["cases"],observations["replication"])
    body += '<h2>Allocation-only calibration</h2>'+calibration_tables(calibration)
    body += '<h2>Blind room to complete-floor mapping</h2>'+table(["Room ID","Floor ID","Condition","Tower seed","Floor","Room"],room_mapping_rows)
    groups = [ids for ids in duplicates.values() if len(ids)>1]
    body += '<h3>Exact duplicate physical room outcomes</h3><p>'
    body += escape("; ".join(", ".join(ids) for ids in groups) if groups else "No exact duplicates within matched room identities.")
    body += '</p><p>Each duplicate is retained in the blind room gallery. Treat identical physical outcomes as repeated evidence of the same arrangement.</p>'
    floor_duplicates: dict[tuple[int, int, str], list[str]] = defaultdict(list)
    for item in mapping["floors"]:
        record = records[item["case"]]
        c = record["case"]
        floor_duplicates[c["tower_seed"], c["floor"], physical_signature(placements_for(record))].append(item["id"])
    repeated_floors = [ids for ids in floor_duplicates.values() if len(ids)>1]
    body += '<h3>Exact duplicate floor outcomes</h3><p>'+escape(
        "; ".join(", ".join(ids) for ids in repeated_floors) if repeated_floors else
        "No exact duplicates within shared architectural plans.")+'</p>'
    body += '<h2>Primary cases and activity layers</h2>'
    for item in mapping["floors"]:
        key,label = item["case"],item["id"]
        body += case_card(label,key,records[key],architecture_for(records[key],geometries),observations["primary"][key],room_alias[key],maximum)
    if replication:
        body += '<h2>Separate replication cases</h2>'
        for key,record in sorted(replication["cases"].items()):
            maximum_replica = max(max(v for row in record["rooms"].values() for v in row["intended"]),maximum)
            body += case_card(key,key,record,architecture_for(record,geometries),observations["replication"][key],{},maximum_replica)
    body += """<h2>Questions for the human reviews</h2><ul><li>Which arrangements support convincing stories about use, surprise and occupants?</li><li>Which floor relationships seem socially plausible, and which ordinary journeys interfere with other activity?</li><li>Do any differences in the descriptive measures correspond to human preferences? Which counterexamples matter?</li><li>What did the observer infer from architecture and furniture alone?</li></ul><p>The subjective record is intentionally pending.</p>"""
    return page("Activity distribution experiment 1 · Reveal",intro,body+LAYER_SCRIPT)


def preview_page(geometry: Architecture, record: Mapping[str, Any], *, furnished: bool = False) -> str:
    c = record["case"]
    maximum = max((v for row in record["rooms"].values() for v in row["intended"]),default=1.)
    title = f'Activity inspection · condition {c["condition"]} · seed {c["tower_seed"]}, floor {c["floor"]}'
    intro = f'<p>Allocation seed {c["allocation_seed"]}. Select a layer to inspect the cached activity matrix.</p>'
    return page(title,intro,layer_view(geometry,record,maximum,furnished=furnished)+
                room_rows(geometry,record,{},furnished=furnished)+LAYER_SCRIPT)

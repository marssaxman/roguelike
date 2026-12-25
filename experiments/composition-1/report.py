"""Aggregate the locked physical evaluations. No generation or tuning here."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
import json
from math import ceil
from pathlib import Path
from statistics import mean, median
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from cases import COHORT, HISTORICAL, REPLICATES, CALIBRATION
from furnishing.activities import ACTIVITIES
from layout import MODES
from measure import ROOT, DATA, read
from run import REPLICATION_SEEDS, LEVELS, check_lock

Row = dict[str, Any]
Key = tuple[int,int,int]
Rows = dict[Key,Row]
OUTPUT = ROOT / "reveal"
TABLES: list[str] = []


def table(title:str, headings:Sequence[str], rows:Iterable[Sequence[Any]]) -> None:
    def line(fields:Sequence[Any]) -> str:
        return "| " + " | ".join(map(str,fields)) + " |"
    TABLES.extend(["",f"## {title}","",line(headings),line(["---"]*len(headings))])
    for row in rows:
        assert len(row)==len(headings)
        TABLES.append(line(row))


def dataset(stage:str, mode:str, variant:int=0) -> tuple[list[Row],Rows]:
    seeds={"primary":COHORT,"fixed":COHORT,"calibration":CALIBRATION,
           "pilot":CALIBRATION,"replication":REPLICATION_SEEDS}[stage]
    suffix=f"-{variant}" if variant else ""
    towers=[read(DATA / f"{stage}-{seed}-{mode}{suffix}.json.gz") for seed in seeds]
    rows={(t["seed"],int(l),int(r)):row for t in towers for l,f in t["floors"].items()
          for r,row in f["rooms"].items()}
    return towers,rows


def totals(rows:Iterable[Row]) -> Row:
    result: Row = Counter()
    for row in rows:
        m=row["metrics"]
        for k,v in m.items():
            if isinstance(v,(int,float)):
                result[k]+=v
        result["capacity"]+=sum(m["capacity"])
        result["targets"]+=sum(m["intended"])
        result["vacant_area"]+=m["vacant"]*m["area"]
        result["inhabited"]+=int(m["count"]>0)
        result["zero_load"]+=int(not any(m["intended"]))
        result["sparse"]+=int(0<m["occupied"]<=.05*m["area"])
        result["touch_rooms"]+=int(m["touch"]>0)
        result["multi"]+=int(m["large"]>1)
        result["rooms"]+=1
    return result


def pct(n:float, d:float) -> str:
    return f"{100*n/d:.1f}%" if d else "—"


def ratio(n:float,d:float) -> str:
    return f"{n/d:.3f}" if d else "—"


def q(values:Sequence[float],quantile:float) -> float:
    return sorted(values)[ceil((len(values)-1)*quantile)]


def distribution(values:Sequence[float],scale:float=1.) -> str:
    return " / ".join(f"{v/scale:.2f}" for v in (median(values),q(values,.95),max(values)))


def workload(primary:dict[str,list[Row]], all_rows:dict[str,Rows]) -> None:
    costs = []
    for m in MODES:
        towers = primary[m]
        floors = [f for t in towers for f in t["floors"].values()]
        rooms = all_rows[m].values()
        costs.append([m,distribution([t["ns"] for t in towers],1e9),
                      distribution([f["ns"] for f in floors],1e6),
                      distribution([r["ns"] for r in rooms],1e6),
                      distribution([t["peak_kib"] for t in towers],1024),
                      f'{median(t["initial_kib"] for t in towers)/1024:.2f}'])
    table("Isolated generation costs",["Mode","Tower s","Floor ms","Room ms","Peak RSS MiB","Initial RSS MiB, median"],costs)
    TABLES.append("\nEach triple gives median / p95 / maximum. P95 uses the upper observed order statistic, so it equals the maximum across ten towers. A floor includes analysis, H2, room seeds and furnishing. A tower also includes full architecture. Peak RSS is process high water after generation, including imports and warmup.")
    table("Tower seconds by seed",["Seed","Rooms","Area",*MODES],(
        [s,len(rooms),sum(r["metrics"]["area"] for r in rooms),
         *[f'{primary[m][i]["ns"]/1e9:.3f}' for m in MODES]]
        for i,s in enumerate(COHORT) for rooms in [[r for k,r in all_rows["A"].items() if k[0]==s]]))
    table("Local cost by interior area",["Area","Rooms",*MODES],(
        [f"{low}–{high}",len(keys),*[distribution([all_rows[m][k]["ns"] for k in keys],1e6) for m in MODES]]
        for low,high in ((1,22),(23,65),(66,110),(111,1000))
        for keys in [[k for k,r in all_rows["A"].items() if low<=r["metrics"]["area"]<=high]] if keys))
    table("Local cost by realized coverage",["Mode","Occupancy","Rooms","Room ms"],(
        [m,label,len(sub),distribution([r["ns"] for r in sub],1e6)] for m in MODES
        for label,low,high in (("Empty",0,.0001),("Under 15%",.0001,.15),("15–30%",.15,.30),("30% or more",.30,1.01))
        for sub in [[r for r in all_rows[m].values() if low<=r["metrics"]["occupied"]/r["metrics"]["area"]<high]] if sub))
    table("Most expensive room",["Mode","Seed / floor / room","Area","Objects","Tiles","Room ms"],(
        [m," / ".join(map(str,k)),r["metrics"]["area"],r["metrics"]["count"],r["metrics"]["occupied"],f'{r["ns"]/1e6:.2f}']
        for m in MODES for k,r in [max(all_rows[m].items(),key=lambda pair:pair[1]["ns"])]))
    table("Experimental work counters",["Mode","Builds","Reuse","Candidates compiled","Scored","Splits","Trials","Accepted","Access vetoes","Capacity vetoes","Compile s","Reflow s"],(
        [m,*[w[k] for k in ("builds","hits","candidates","scored","splits","tries","accepted","rejected_access","rejected_utility")],
         f'{w["compile_ns"]/1e9:.2f}',f'{w["reflow_ns"]/1e9:.2f}']
        for m in MODES[1:] for w in [sum_work(all_rows[m].values())]))
    TABLES.append("\nCompilation includes new reflow catalogues. Reflow time includes its compilation. Trials count proposals entering physical checks. B uses only sequential sampling in the primary run. The production control is uninstrumented in these timings.")
    table("Scaling probes",["Case","Mode","Area","Objects","Tiles","Median ms","Range ms"],(
        [r["case"]["name"],r["mode"],r["metrics"]["area"],r["metrics"]["count"],r["metrics"]["occupied"],
         f'{median(r["times"])/1e6:.2f}',f'{min(r["times"])/1e6:.2f}–{max(r["times"])/1e6:.2f}']
        for group in read(DATA/"scaling.json.gz") for r in sorted(group,key=lambda row:row["mode"])))
    verification=json.loads((OUTPUT/"verification.json").read_text())
    table("Separate allocation and catalogue probes",["Case","Mode","Peak KiB","Live blocks","Retained KiB","Partitions","Reuses","Candidates","Profiled compile ms"],(
        [row["case"],row["mode"],f'{row["peak"]/1024:.1f}',row["live_blocks"],f'{row["retained"]/1024:.1f}',
         profile["build"],profile.get("reuse",0)+profile["extra_hits"],profile["candidates"],f'{profile["compile_ns"]/1e6:.1f}']
        for row,profile in zip(read(DATA/"allocations.json.gz"),verification["catalogue_probes"])))
    TABLES.append("\nTracemalloc captures Python allocations during one room and reports blocks still live at the snapshot. The separately profiled compilation uses a Python trace hook. Neither instrumented measurement is included in tower timings.")


def sum_work(rows:Iterable[Row]) -> Counter[str]:
    w:Counter[str]=Counter()
    for r in rows:
        w.update(r["work"])
    return w


def physical(primary:dict[str,list[Row]], all_rows:dict[str,Rows]) -> None:
    agg={m:totals(all_rows[m].values()) for m in MODES}
    table("Cohort and occupancy",["Mode","Rooms","Area","Objects","Tiles occupied","Coverage","Bare tiles","Empty rooms","Empty area","Zero intent","Sparse nonempty"],(
        [m,t["rooms"],t["area"],t["count"],t["occupied"],pct(t["occupied"],t["area"]),t["clear"],
         t["vacant"],pct(t["vacant_area"],t["area"]),t["zero_load"],t["sparse"]] for m,t in agg.items()))
    table("Vacancy by room area",["Area","Rooms","Interior tiles","Zero intent","Empty rooms A / B / C / D"],(
        [f"{lo}–{hi}",len(keys),sum(all_rows["A"][k]["metrics"]["area"] for k in keys),
         sum(not any(all_rows["A"][k]["room"]["intent"]) for k in keys),
         " / ".join(str(sum(all_rows[m][k]["metrics"]["vacant"] for k in keys)) for m in MODES)]
        for lo,hi in ((1,22),(23,65),(66,110),(111,1000))
        for keys in [[k for k,r in all_rows["A"].items() if lo<=r["metrics"]["area"]<=hi]]))
    table("Composition and contact",["Mode","Large pairs","Touching","Rooms affected / eligible","Unrelated contacts","Long tables","Parallel touching","Parallel gap 1","Spanning risk","Mean depth","Mean imbalance"],(
        [m,t["large_pairs"],t["touch"],f'{t["touch_rooms"]} / {t["multi"]}',t["unrelated"],t["long"],
         t["parallel"],t["parallel_near"],t["partitions"],ratio(t["depth"],t["depth_n"]),
         ratio(t["imbalance"],t["depth_n"])] for m,t in agg.items()))
    table("Clearance and use",["Mode","Usable table edge","Bed edge","Standing","Comfortable","Chairs usable","≥2 exits","Assembly seats","Lost seats","Shared seats","Clear recorded face"],(
        [m,pct(t["usable"],t["perimeter"]),pct(t["bed_usable"],t["bed_edge"]),t["standing"],t["comfortable"],
         t["seated"],t["seat_choice"],t["seats"],t["lost"],t["shared"],pct(t["working"],t["fixed_faces"])]
        for m,t in agg.items()))
    table("Circulation and maneuvering",["Mode","Endpoint pairs","Extra steps","Worst extra","New cuts","Loops","Dead ends","Wide floor","Largest wide, median","Remote floor"],(
        [m,t["links"],t["steps"]-t["base_steps"],max(r["metrics"]["worst_detour"] for r in all_rows[m].values()),
         t["new_cuts"],t["loops"],t["dead_ends"],pct(t["wide"],t["clear"]),
         median(r["metrics"]["largest_wide"] for r in all_rows[m].values()),pct(t["remote"],t["clear"])]
        for m,t in agg.items()))
    table("Spatial distribution in furnished rooms of 49+ tiles",["Mode","Rooms","Offset","Internal offset","Peak excess","Remote patch","Excess >20 points + vacancy","Excess >30 points + vacancy"],(
        [m,len(rows),*[f'{mean(r[k] for r in rows if r[k] is not None):.3f}' for k in ("offset","internal_offset","excess")],
         median(r["largest_remote"] for r in rows),
         *[sum(r["excess"]>threshold and r["remote"]>=.3*r["area"] for r in rows) for threshold in (.2,.3)]]
        for m in MODES for rows in [[r["metrics"] for r in all_rows[m].values() if r["metrics"]["area"]>=49 and r["metrics"]["count"]]]))
    TABLES.append("\nBoth columns require at least 30% of room area to be remote from furniture. The 20-point threshold is exploratory. "
                  "The 30-point column recomputes the intended crowded_open flag directly from excess, remote and area. "
                  "The stored flag is invalid because the component search consumed the remote set before the flag was evaluated. "
                  "See [the corrected room keys](crowding.json) and the [method](METHOD.md).")
    table("Demand and realized capacities",["Activity","Total intent","Rooms with intent",*MODES],(
        [activity,f'{sum(r["room"]["intent"][i] for r in all_rows["A"].values()):.2f}',
         sum(r["metrics"]["intended"][i] for r in all_rows["A"].values()),
         *[sum(r["metrics"]["capacity"][i] for r in all_rows[m].values()) for m in MODES]]
        for i,activity in enumerate(ACTIVITIES)))
    table("Activity overlap and attainment",["Mode","Capacity sum","Requested room-uses","Realized requested","Unrequested realized","Assemblies","Rooms with 2+ actual uses"],(
        [m,t["capacity"],t["targets"],t["satisfied"],t["incidental"],t["assemblies"],
         sum(sum(c>0 for c in r["metrics"]["capacity"])>=2 for r in all_rows[m].values())] for m,t in agg.items()))
    table("Requested uses with positive capacity",["Activity",*MODES],(
        [activity,*[pct(sum(r["metrics"]["capacity"][i]>0 and r["metrics"]["intended"][i] for r in all_rows[m].values()),
                       sum(r["metrics"]["intended"][i] for r in all_rows[m].values())) for m in MODES]]
        for i,activity in enumerate(ACTIVITIES)))
    table("Household route probes",["Mode","Activity","Offered","Reachable","Unreached"],(
        [m,kind,offers,found,offers-found] for m in MODES
        for games in [[f["game"] for t in primary[m] for f in t["floors"].values()]]
        for kind in sorted({k for g in games for k in g["offered"]})
        for offers,found in [(sum(g["offered"].get(kind,0) for g in games),sum(g["reached"].get(kind,0) for g in games))]))
    TABLES.append("\nThese probes use the game’s route planner with an empty floor, a door-capable actor at the arrival point and the game’s actual activity opportunities. The number of opportunities includes multiple uses for a position. The detailed assessment also counts activities without a household action.")


def paired_table(rows:dict[str,Rows], fixed:dict[str,Rows]) -> None:
    def comparisons() -> Iterable[list[Any]]:
        for mode in MODES[1:]:
            for label,other in (("All",rows[mode]),("Matched",rows[mode]),("Fixed",fixed[mode])):
                pairs=[]
                for key,r in other.items():
                    a,b=rows["A"][key]["metrics"],r["metrics"]
                    if not a["count"] or not b["count"]:
                        continue
                    if label=="Matched" and (abs(a["occupied"]-b["occupied"])>.05*a["area"]
                                             or abs(a["count"]-b["count"])>1
                                             or abs(sum(a["capacity"])-sum(b["capacity"]))>1):
                        continue
                    pairs.append(key)
                base=totals(rows["A"][k] for k in pairs)
                new=totals(other[k] for k in pairs)
                yield [mode,label,len(pairs),*[f"{base[k]} → {new[k]}" for k in ("occupied","count","capacity","touch","unrelated","lost","new_cuts")],
                       pct(base["usable"],base["perimeter"])+" → "+pct(new["usable"],new["perimeter"])]
    table("Matched quantities and outcomes",["Mode","Subset","Rooms","Area occupied","Objects","Total capacity","Large contacts","Unrelated","Lost seats","New cuts","Usable table edge"],comparisons())
    TABLES.append("\nArrows lead from A to the alternative in the same rooms. All requires a nonempty layout on both sides. Matched also requires coverage within five percentage points, object counts within one and capacity sums within one. Fixed holds the actual possessions and assemblies constant. Matched is a descriptive, outcome-conditioned comparison.")

    def changes() -> Iterable[list[Any]]:
        for m in MODES[1:]:
            records=[r for r in fixed[m].values() if r["metrics"]["count"]]
            changed=sum(r["changed"] for r in records)
            fallback=sum(r["work"]["fallback"] for r in records)
            work=sum_work(records)
            yield [m,len(records),changed,pct(changed,len(records)),fallback,len(records)-changed-fallback,
                   work["tries"],work["accepted"],work["rejected_access"],work["rejected_utility"]]
    table("Fixed inventory rearrangement",["Mode","Nonempty","Changed","Changed %","Fallback","Unchanged success","Trials","Groups changed","Access vetoes","Capacity vetoes"],changes())
    TABLES.append("\nEmpty controls are excluded here. Fallback returns the entire original layout in B, or the original when the bounded pass accepts no move in C and D. Successful replay may reproduce the same positions. Changed includes facing or working-face differences.")
    def wins() -> Iterable[list[Any]]:
        for m in MODES[1:]:
            for label,other in (("Fixed",fixed[m]),("After reflow",rows[m])):
                if label=="After reflow" and m=="B":
                    continue
                pairs=[(r["prior"]["metrics"],r["metrics"]) for r in other.values() if r["metrics"]["count"]]
                for metric in ("touch","unrelated","new_cuts","lost","usable","capacity","satisfied"):
                    better=worse=0
                    for a,b in pairs:
                        difference=sum(b[metric])-sum(a[metric]) if metric=="capacity" else b[metric]-a[metric]
                        if metric in ("touch","unrelated","new_cuts","lost"):
                            difference=-difference
                        better+=difference>0
                        worse+=difference<0
                    yield [m,label,metric,better,len(pairs)-better-worse,worse]
    table("Paired changes among furnished rooms",["Mode","Comparison","Outcome","Improved","Same","Worse"],wins())
    TABLES.append("\nFor fixed comparisons the before-state is A. For reflow it is that mode's own acquired inventory. More usable edge, capacity and satisfied room-uses count as improvements. Contacts, cuts and seat losses count in the opposite direction. A tie on a metric need not mean the two layouts agree.")
    table("Variation between towers",["Mode","Seed","Contact rate","Unrelated contacts","Edge use","Lost seats","Capacity","New cuts"],(
        [m,s,pct(t["touch"],t["large_pairs"]),t["unrelated"],pct(t["usable"],t["perimeter"]),t["lost"],t["capacity"],t["new_cuts"]]
        for m in MODES for s in COHORT for t in [totals(r for k,r in rows[m].items() if k[0]==s)]))


def signature(row:Row, spatial:bool) -> tuple[Any,...]:
    objects=row["room"]["items"]
    if spatial:
        return tuple(sorted((p[1],*p[4:]) for p in objects))
    return tuple(sorted((p[1],p[2],p[3]) for p in objects))


def diversity(rows:dict[str,Rows]) -> None:
    from cases import architecture
    centers={}
    for seed in COHORT:
        tower=architecture(seed)
        for level,base in enumerate(tower.levels,1):
            for room in base.rooms:
                tiles=room.tiles()
                centers[seed,level,room.id]=tuple(sum(p[i] for p in tiles)/len(tiles) for i in (0,1))
    table("Furniture vocabulary",["Kind",*MODES],(
        [name,*[sum(p[1]==name for r in rows[m].values() for p in r["room"]["items"]) for m in MODES]]
        for name in sorted({p[1] for m in MODES for r in rows[m].values() for p in r["room"]["items"]})))
    def shapes() -> Iterable[list[Any]]:
        for m in MODES:
            subset=[r for r in rows[m].values() if r["metrics"]["count"]]
            big=[(k,p) for k,r in rows[m].items() for p in r["room"]["items"] if p[1]=="worktable" and p[2]*p[3]>=3]
            centered=sum((p[4]+(p[-2]-1)/2,p[5]+(p[-1]-1)/2)==centers[k] for k,p in big)
            yield [m,len({signature(r,False) for r in subset}),
                   len({tuple(sorted({p[1] for p in r["room"]["items"]})) for r in subset}),
                   *[len({tuple(p[2:4]) for r in subset for p in r["room"]["items"] if p[1]==kind}) for kind in ("worktable","bookcase")],
                   sum(len({p[1] for p in r["room"]["items"]})>=2 for r in subset),
                   sum(r["metrics"]["count"]==1 for r in subset),f"{centered} / {len(big)}"]
    table("Footprints and combinations",["Mode","Different kind + size inventories","Different kind sets","Sizes of worktables","Sizes of bookcases","Mixed rooms","Single object","Exactly centered large tables"],shapes())
    TABLES.append("\nCentering is measured only for tables of three or more tiles. It is descriptive. Production rooms are rectangular and have odd dimensions, making exact centering impossible for an even-length table.")
    rep = []
    for m in MODES:
        samples=[dataset("replication",m,v)[1] for v in REPLICATES]
        selected=[k for k in samples[0] if rows[m][k]["metrics"]["count"]]
        varying=[k for k in samples[0] if any(r[k]["metrics"]["count"] for r in samples)]
        inventory_counts=[len({signature(r[k],False) for r in samples}) for k in varying]
        layout_counts=[len({signature(r[k],True) for r in samples}) for k in varying]
        same_inventory=0
        varied_location=0
        for k in varying:
            for i,a in enumerate(samples):
                for b in samples[i+1:]:
                    if a[k]["metrics"]["count"] and signature(a[k],False)==signature(b[k],False):
                        same_inventory+=1
                        varied_location+=signature(a[k],True)!=signature(b[k],True)
        rep.append([m,len(samples[0]),len(selected),len(varying),sum(n==3 for n in inventory_counts),
                    sum(n==3 for n in layout_counts),same_inventory,varied_location,
                    *[totals(s.values())["capacity"] for s in samples]])
    table("Three redraws of the same six floors",["Mode","Rooms","Nonempty original","Any furnished","3 inventories","3 layouts","Same inventory pairs","Different positions","Capacity 1","Capacity 2","Capacity 3"],rep)
    TABLES.append("\nThe redraws use variants 1–3 for seeds 42 and 109, floors 1, 5 and 8. The inventory signature is a multiset of kinds and catalogue dimensions. The layout signature also includes orientation, position and working face. Empty versus furnished counts as a difference. Identical inventory pairs exclude empty rooms.")


def stress_and_calibration() -> None:
    stress=read(DATA/"stress.json.gz")
    table("Stress cases",["Case","Interior","Mode","Objects","Occupied","Capacity","Usable / edge","Lost seats","Contacts","New cuts","Moves"],(
        [r["case"]["name"],m["area"],r["mode"],m["count"],m["occupied"],sum(m["capacity"]),
         f'{m["usable"]} / {m["perimeter"]}',m["lost"],m["touch"],m["new_cuts"],r["work"]["accepted"]]
        for group in stress for r in sorted(group,key=lambda x:x["mode"]) for m in [r["metrics"]]))
    TABLES.append("\nThe final two cases use explicitly prescribed possessions and a legal control arrangement. Other stress rows use the stated intensity vector and seed. The full case definitions are in the lock. Treat one draw per geometry as an illustration.")
    table("Calibration record",["Run","Mode","Rooms","Objects","Tiles","Large contacts","Pairs","Usable edge","Lost seats","Capacity","New cuts","Moves"],(
        [stage,m,t["rooms"],t["count"],t["occupied"],t["touch"],t["large_pairs"],pct(t["usable"],t["perimeter"]),
         t["lost"],t["capacity"],t["new_cuts"],sum_work(rows.values())["accepted"]]
        for stage in ("pilot","calibration") for m in MODES for rows in [dataset(stage,m)[1]]
        for t in [totals(rows.values())]))


def charts(primary:dict[str,list[Row]], all_rows:dict[str,Rows]) -> None:
    """One dot per tower, a bar at the median. All axes start at zero."""
    image=Image.new("RGB",(1100,665),"#fbfaf7")
    draw=ImageDraw.Draw(image)
    def font(size:int,bold:bool=False) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size)
    draw.text((30,24),"Composition across ten towers",fill="#192d3b",font=font(29,True))
    draw.text((30,70),"Each dot represents one seed. Vertical marks show the median.",fill="#52616d",font=font(17))
    colors=("#3e5c73","#b06a2e","#358577","#764777")
    for i,(title,maximum) in enumerate((("Large contacts per 100 pairs",50.),("Usable table edge (%)",100.),
                                        ("New bottlenecks per 100 rooms",200.),("Generation time (seconds)",8.))):
        x=30+(i%2)*540
        y=124+(i//2)*270
        draw.text((x,y),title,fill="#172a38",font=font(18,True))
        data=[]
        for m in MODES:
            values=[]
            for j,s in enumerate(COHORT):
                t=totals(r for k,r in all_rows[m].items() if k[0]==s)
                if i==0 and not t["large_pairs"]:
                    continue
                if i==1 and not t["perimeter"]:
                    continue
                values.append([100*t["touch"]/max(1,t["large_pairs"]),100*t["usable"]/max(1,t["perimeter"]),
                               100*t["new_cuts"]/t["rooms"],primary[m][j]["ns"]/1e9][i])
            data.append(values)
        maximum=max(maximum,ceil(max(max(line) for line in data)*1.05))
        for j in range(5):
            xx=x+45+j*104
            draw.line((xx,y+42,xx,y+211),fill="#d0d7da")
            draw.text((xx,y+222),f"{maximum*j/4:g}",anchor="mt",fill="#52616d",font=font(14))
        for j,vals in enumerate(data):
            yy=y+64+j*40
            draw.text((x+8,yy),MODES[j],anchor="lm",font=font(16,True),fill=colors[j])
            for k,v in enumerate(vals):
                xx=x+45+416*v/maximum
                dy=((k*3)%5-2)*3
                draw.ellipse((xx-4,yy+dy-4,xx+4,yy+dy+4),fill=colors[j])
            mid=x+45+416*median(vals)/maximum
            draw.line((mid,yy-13,mid,yy+13),fill="#152735",width=3)
    image.save(OUTPUT/"tower-distributions.png")


def crowding_correction() -> None:
    """Keep the original run intact. Derive the requested flag from the recorded counts."""
    def flagged(metrics: Row) -> bool:
        return bool(metrics["area"] >= 49 and metrics["excess"] > .3 and metrics["remote"] >= .3 * metrics["area"])

    corrections: dict[str, dict[str, list[str]]] = {}
    for path in sorted(DATA.glob("*.json.gz")):
        data = read(path)
        if path.name == "allocations.json.gz":
            continue
        if isinstance(data,list):
            entries = ((f"{i}/{row['mode']}",row) for i,matched in enumerate(data) for row in matched)
        else:
            entries = ((f"{level}/{rid}",row) for level,floor in data["floors"].items()
                       for rid,row in floor["rooms"].items())
        result: dict[str,list[str]] = {"final":[], "prior":[]}
        for key,row in entries:
            if flagged(row["metrics"]):
                result["final"].append(key)
            if "prior" in row and flagged(row["prior"]["metrics"]):
                result["prior"].append(key)
        corrections[path.name] = result
    (OUTPUT/"crowding.json").write_text(json.dumps(corrections,indent=2)+"\n")


def main() -> None:
    check_lock()
    TABLES.clear()
    TABLES.extend(["# Measurements","",
                   "All primary rows use generator 10, furnishing 2, ten 49×49 stories and the default room stream. "
                   "The unit is a matched architectural room unless specified. Full values and physical records are in data/. "
                   "The [method](METHOD.md) defines the measures. The [interpretation](REPORT.md) discusses their limitations."])
    primary={}
    rows={}
    for m in MODES:
        primary[m],rows[m]=dataset("primary",m)
    fixed={m:dataset("fixed",m)[1] for m in MODES[1:]}
    physical(primary,rows)
    crowding_correction()
    paired_table(rows,fixed)
    diversity(rows)
    workload(primary,rows)
    stress_and_calibration()
    charts(primary,rows)
    (OUTPUT/"measurements.md").write_text("\n".join(TABLES)+"\n")


if __name__=="__main__":
    main()

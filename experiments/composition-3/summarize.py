"""Derive the paired tables and room-level diagnostics from the saved measurements."""
from __future__ import annotations

from collections import Counter
from statistics import median
from typing import Any
from unittest.mock import patch

import report
from report import TABLES, distribution, pct, table, totals
from analysis2 import summary, motif
from experiment import COHORT, DATA, DIAGNOSTICS, HELD, MODES, REVEAL, Key, Row, check_lock, dataset
from general import SAFEGUARD
from measure import read, write

Rows=dict[Key,Row]
Comparison=dict[str,Rows]
DIRECTIONS={
    "touch":-1,"unrelated":-1,"usable":1,"bed_usable":1,"lost":-1,"comfortable":1,
    "new_cuts":-1,"extra":-1,"capacity":1,"crowded_open":-1,"headed":1,"bedside":1,
}
MEASURES=(
    ("touch","Large contacts",2),("touch_rooms","Affected rooms",2),("unrelated","Unrelated contacts",5),
    ("parallel","Parallel contacts",2),("parallel_near","Parallel gap one",3),("partitions","Spanning risk",3),
    ("edge","Usable table edge %",.25),("bed_pct","Usable bed edge %",.25),("depth","Clear depth",.05),
    ("imbalance","Opposing imbalance",.05),("crowded_open","Crowded with remote area",5),
    ("excess","Local excess",.01),("offset","Offset",.01),("internal_offset","Internal offset",.01),
    ("headed","Supported heads",2),("bedside","Unique bedside pairs",2),("lost","Lost seats",2),
    ("seated","Usable chairs",5),("seat_choice","Chairs with multiple exits",5),("standing","Standing",5),
    ("comfortable","Comfortable",5),("new_cuts","New cuts",10),("extra","Excess steps",10),
    ("dead_ends","Dead ends",5),("capacity","Capacity sum",5),("satisfied","Realized requests",3),
    ("loops","Cycles",0),("wide","Wide floor %",0),("remote","Remote floor %",0),
)


def value(m:Row,key:str) -> float:
    if key=="capacity":
        return float(sum(m[key]))
    if key=="extra":
        return float(m["steps"]-m["base_steps"])
    if key in ("headed","bedside"):
        return float(len(m[key]))
    return float(m[key])


def retention(rows:Comparison,label:str) -> None:
    results={m:summary(rows[m]) for m in MODES}
    def values() -> Any:
        for key,title,minimum in MEASURES:
            nums=[results[m][key] for m in MODES]
            a,d=nums[:2]
            direction=DIRECTIONS.get(key,-1 if key in ("touch_rooms","parallel","parallel_near","partitions",
                                                          "imbalance","offset","internal_offset","excess","dead_ends") else 1)
            yield [title,*[f"{v:.3f}" if isinstance(v,float) else v for v in nums],
                   *[pct(v-a,d-a) if minimum and direction*(d-a)>=minimum else "—" for v in nums[2:]]]
    table(label,["Measure",*MODES,"E retained","F retained","F+ retained"],values())
    TABLES.append("\nRetention compares the change from A with the change from D in this table. A dash indicates a descriptive measure, no improvement by D or a small denominator. The fixed comparison uses identical possessions. Ordinary D has its own inventory.")


def associations(rows:Comparison) -> None:
    def links(key:str,mode:str) -> set[tuple[Key,Any]]:
        return {(k,tuple(v) if isinstance(v,list) else v) for k,r in rows[mode].items() for v in r["metrics"][key]}
    table("Associations under fixed inventory",["Measure","Mode","Original","Lost","Gained","Final"],(
        [k,m,len(a),len(a-b),len(b-a),len(b)] for k in ("headed","bedside")
        for a in [links(k,"A")] for m in MODES[1:] for b in [links(k,m)]))
    table("Activity capacity with identical possessions",["Use",*MODES],(
        [name,*[sum(r["metrics"]["capacity"][i] for r in rows[m].values()) for m in MODES]]
        for i,name in enumerate(report.ACTIVITIES)))
    with patch.object(report,"COHORT",COHORT):
        table("Spatial motifs with identical possessions",["Mode","Nonempty","Changed","Unchanged","Distinct motifs",
              "Max repeats","Horizontal tables","Vertical tables","Centered","Symmetric"],(
            motif(m,rows[m],rows["A"]) for m in MODES))
    table("Largest continuous spaces in furnished rooms",["Mode","Wide tiles median / p95 / max",
          "Remote tiles median / p95 / max","Wide ≥25 tiles","Remote ≥25 tiles"],(
        [m,*[distribution([r[key] for r in metrics]) for key in ("largest_wide","largest_remote")],
         *[sum(r[key]>=25 for r in metrics) for key in ("largest_wide","largest_remote")]]
        for m in MODES for metrics in [[r["metrics"] for r in rows[m].values() if r["metrics"]["count"]]]))


def comparisons(rows:Comparison) -> None:
    a,d,e,f,g=(rows[m] for m in MODES)
    rooms=[k for k in a if a[k]["metrics"]["count"]]
    untouched=[k for k in rooms if not e[k]["changed"]]
    def deltas(k:Key,metric:str,mode:str) -> float:
        return DIRECTIONS[metric]*(value(rows[mode][k]["metrics"],metric)-value(a[k]["metrics"],metric))
    index:Row={}
    for metric in DIRECTIONS:
        index[metric]={m:{"improved":[k for k in rooms if deltas(k,metric,m)>0],
                          "worse":[k for k in rooms if deltas(k,metric,m)<0],
                          "missed":[k for k in rooms if deltas(k,metric,"D")>0 and deltas(k,metric,m)<=0]}
                       for m in MODES[1:]}
    table("Room changes with fixed possessions",["Measure","Mode","Better","Worse","Same","Missed D gain","Ahead of D","Behind D"],(
        [metric,m,len(s["improved"]),len(s["worse"]),len(rooms)-len(s["improved"])-len(s["worse"]),len(s["missed"]),
         sum(deltas(k,metric,m)>deltas(k,metric,"D") for k in rooms),
         sum(deltas(k,metric,m)<deltas(k,metric,"D") for k in rooms)]
        for metric in DIRECTIONS for m,s in index[metric].items()))
    table("Rooms E retained",["Measure","Mode","Improved","Worse","D improved","Both improved","D alone"],(
        [metric,m,sum(deltas(k,metric,m)>0 for k in untouched),sum(deltas(k,metric,m)<0 for k in untouched),
         sum(deltas(k,metric,"D")>0 for k in untouched),
         sum(deltas(k,metric,"D")>0 and deltas(k,metric,m)>0 for k in untouched),
         sum(deltas(k,metric,"D")>0 and deltas(k,metric,m)<=0 for k in untouched)]
        for metric in DIRECTIONS for m in ("F","F+")))
    TABLES.append(f"\nE retained {len(untouched)} of {len(rooms)} furnished rooms. All changes are relative to A. A miss includes a tie with A when fixed D improved.")
    table("New defects in previously unaffected rooms",["Defect",*MODES[1:]],(
        [key,*[sum(not a[k]["metrics"][key] and rows[m][k]["metrics"][key]>0 for k in rooms) for m in MODES[1:]]]
        for key in ("touch","unrelated","parallel","lost","new_cuts","crowded_open")))
    table("Largest fixed-inventory regressions",["Mode","Measure","Seed / floor / room","A","Result"],(
        [m,metric," / ".join(map(str,k)),value(a[k]["metrics"],metric),value(rows[m][k]["metrics"],metric)]
        for m in MODES[1:] for metric in ("usable","bed_usable","comfortable","new_cuts","extra")
        for k in [min(rooms,key=lambda k:deltas(k,metric,m))]))
    from galleries import changed
    opportunity=[k for k in untouched if changed(a[k],d[k])]
    table("Material changes by fixed D in rooms E retained",["Mode","Rooms","Same physical record as D",
          "Different but within one tile","Materially different","Still unchanged"],(
        [m,len(opportunity),sum(rows[m][k]["room"]==d[k]["room"] for k in opportunity),
         sum(rows[m][k]["room"]!=d[k]["room"] and not changed(rows[m][k],d[k]) for k in opportunity),
         sum(changed(rows[m][k],d[k]) for k in opportunity),sum(not rows[m][k]["changed"] for k in opportunity)]
        for m in ("F","F+")))
    TABLES.append("\nStill unchanged is a subset of materially different. This screen considers pose and displacement only, without requiring improved metrics or a human preference.")
    table("Different solutions to the same inventory",["Mode","Changed vs A","Changed among E retained",
          "Identical to fixed D","Materially different from D","D changed but this did not"],(
        [m,sum(rows[m][k]["room"]!=a[k]["room"] for k in rooms),
         sum(rows[m][k]["room"]!=a[k]["room"] for k in untouched),
         sum(rows[m][k]["room"]==d[k]["room"] for k in rooms),
         sum(changed(rows[m][k],d[k]) for k in rooms),
         sum(d[k]["changed"] and not rows[m][k]["changed"] for k in rooms)] for m in ("E","F","F+")))
    table("Selected diagnostic rooms",["Seed / floor / room","Mode","Contacts","Edge","Cuts","Extra steps","Worst pair","Capacity"],(
        [" / ".join(map(str,k)),m,x["touch"],f'{x["usable"]}/{x["perimeter"]}',x["new_cuts"],
         int(value(x,"extra")),x["worst_detour"],sum(x["capacity"])]
        for k in DIAGNOSTICS for m in MODES for x in [rows[m][k]["metrics"]]))
    write(REVEAL/"room-index.json.gz",index)


def trajectories(rows:Comparison) -> None:
    traces:dict[Key,Row]={}
    for seed in COHORT:
        for k,v in read(REVEAL/"traces"/f"{seed}.json.gz").items():
            level,rid=map(int,k.split("/"))
            traces[seed,level,rid]=v
    a=rows["A"]
    keys=[k for k in traces if a[k]["metrics"]["count"]]
    table("Protected routes under fixed inventory",["Mode","Pairs","Longer","Shorter","Severe pairs","Severe rooms",
          "Doubled +4 rooms","Max pair increase","New cuts +5 rooms","Previously zero, now ≥5"],(
        [m,len(pairs),sum(n>o for k,o,n in pairs),sum(n<o for k,o,n in pairs),
         sum(SAFEGUARD.severe(o,n) for k,o,n in pairs),len({k for k,o,n in pairs if SAFEGUARD.severe(o,n)}),
         len({k for k,o,n in pairs if n>=2*o and n-o>=4}),max(n-o for k,o,n in pairs),
         sum(rows[m][k]["metrics"]["new_cuts"]-a[k]["metrics"]["new_cuts"]>=5 for k in keys),
         sum(a[k]["metrics"]["new_cuts"]==0 and rows[m][k]["metrics"]["new_cuts"]>=5 for k in keys)]
        for m in MODES[1:] for pairs in [[(k,o,n) for k in keys for _,o,n in traces[k]["fixed" if m=="D" else m]["routes"]]]))
    def effects(mode:str,key:str) -> list[float]:
        changes=[0.]*4
        for k in keys:
            previous=a[k]["metrics"]
            for i,step in enumerate(traces[k][mode]["commits"]):
                # Bare geometry is constant, so the change in excess equals the change in steps.
                measure="steps" if key=="extra" else key
                changes[i]+=DIRECTIONS[key]*(value(step["metrics"],measure)-value(previous,measure))
                previous=step["metrics"]
        return changes
    table("Cumulative effect by accepted move",["Mode","Measure","First","Second","Third","Fourth","Total","First share"],(
        [mode,key,*[int(v) for v in changes],int(sum(changes)),pct(changes[0],sum(changes)) if sum(changes)>0 else "—"]
        for mode in ("F","F+") for key in ("touch","unrelated","usable","bed_usable","capacity","new_cuts","extra","comfortable")
        for changes in [effects(mode,key)]))
    TABLES.append("\nEach column is the net gain attributable to that numbered commit, including losses. A share can exceed 100% if later moves reverse some gains. Rooms with fewer than four moves contribute zero after their last commit.")
    table("Marginal search",["Mode","Position","Accepted moves","Net score gain"],(
        [mode,i,len(gains),f"{sum(gains):.2f}"] for mode in ("F","F+") for i in range(1,6)
        for gains in [[gain for r in rows[mode].values() for rank,gain in zip(r["detail"]["ranks"],r["detail"]["gains"]) if rank==i]]))
    TABLES.append("\nPosition is the primary-only rank before the neighbor term. These counts are not independent estimates of the benefit of cutting the shortlist. See the separate calibration comparison.")
    vetoes=[v for k in keys for v in traces[k]["F+"]["vetoes"]]
    pairs=[(o,p,n) for v in vetoes for _,o,p,n in v["pairs"]]
    from galleries import changed
    table("Route checks and consequences",["Mode","Rooms with severe commit","Severe commits","Different from F",
          "Materially different","All cut increases","Worst extra vs bare"],(
        [m,sum(any(s["severe"] for s in traces[k][m]["commits"]) for k in keys),
         sum(bool(s["severe"]) for k in keys for s in traces[k][m]["commits"]),
         sum(rows[m][k]["room"]!=rows["F"][k]["room"] for k in keys),
         sum(changed(rows[m][k],rows["F"][k]) for k in keys),
         sum(rows[m][k]["metrics"]["new_cuts"]>a[k]["metrics"]["new_cuts"] for k in keys),
         max(rows[m][k]["metrics"]["worst_detour"] for k in keys)] for m in ("F","F+")))
    table("Safeguard decisions",["Checked","Vetoes","Rooms","Groups blocked","Alternative commits","Affected pairs",
          "Largest increase","Median increase","Only cumulative"],[[
        sum(r["work"]["guard_checks"] for r in rows["F+"].values()),len(vetoes),
        sum(bool(traces[k]["F+"]["vetoes"]) for k in keys),
        sum(len({v["id"] for v in traces[k]["F+"]["vetoes"]}) for k in keys),
        sum(r["work"]["alternatives"] for r in rows["F+"].values()),len(pairs),
        max(n-o for o,p,n in pairs),median(n-o for o,p,n in pairs),
        sum(any(SAFEGUARD.severe(o,n) and not SAFEGUARD.severe(p,n) for _,o,p,n in v["pairs"]) for v in vetoes)]])
    table("Rejected proposals and final tradeoffs",["Measure","Vetoes with gain","Vetoes with loss","F better rooms","F+ better rooms","Net F+ gain vs F"],(
        [metric,sum(d>0 for d in rejected),sum(d<0 for d in rejected),
         sum(v<0 for v in outcomes),sum(v>0 for v in outcomes),int(sum(outcomes))]
        for metric in ("touch","unrelated","usable","bed_usable","capacity","new_cuts","extra","comfortable")
        for measure in ["steps" if metric=="extra" else metric]
        for rejected in [[DIRECTIONS[metric]*(value(v["proposal"],measure)-value(v["before"],measure)) for v in vetoes]]
        for outcomes in [[DIRECTIONS[metric]*(value(rows["F+"][k]["metrics"],metric)-value(rows["F"][k]["metrics"],metric)) for k in keys]]))
    TABLES.append("\nVetoes can be competing proposals for the same group. Their effects must not be added. The final comparison includes any subsequent alternative and all consequences of the changed path through the search.")
    table("Worst protected-pair regressions",["Mode","Seed / floor / room","Endpoints","A steps","Final steps","Increase"],(
        [m," / ".join(map(str,k)),str(pair),o,n,n-o] for m in MODES[1:]
        for k,pair,o,n in [max(((k,p,o,n) for k in keys for p,o,n in traces[k]["fixed" if m=="D" else m]["routes"]),key=lambda x:x[3]-x[2])]))


def performance(primary:dict[str,list[Row]],rows:Comparison) -> None:
    table("Tower, floor and room clocks",["Mode","Tower s","Floor ms","Room ms","Peak RSS MiB","Pass s per tower"],(
        [m,distribution([t["ns"] for t in primary[m]],1e9),
         distribution([f["ns"] for t in primary[m] for f in t["floors"].values()],1e6),
         distribution([r["ns"] for r in rows[m].values()],1e6),distribution([t["peak_kib"] for t in primary[m]],1024),
         distribution([sum(r["work"]["reflow_ns"] for k,r in rows[m].items() if k[0]==seed) for seed in COHORT],1e9)]
        for m in MODES))
    TABLES.append("\nEach triple is median / upper empirical p95 / maximum. The ten observations make the tower p95 equal to the maximum. The pass column is summed room-local reflow time.")
    times=[[t["ns"] for t in group] for group in zip(*(primary[m] for m in MODES))]
    table("Paired tower seconds",["Seed",*MODES,"F overhead","F+ overhead","F extra vs E ms","F+ extra vs E ms"],(
        [seed,*[f"{ns/1e9:.3f}" for ns in time],pct(time[3]-time[0],time[0]),pct(time[4]-time[0],time[0]),
         *[f"{(time[i]-time[2])/1e6:.1f}" for i in (3,4)]] for seed,time in zip(COHORT,times)))
    table("Paired cost differences",["Mode","Median overhead vs A","D additional cost avoided","Extra vs E ms","Extra vs E %"],(
        [m,f"{median((t[i]-t[0])/t[0] for t in times):.1%}",f"{median((t[1]-t[i])/(t[1]-t[0]) for t in times):.1%}",
         f"{median(t[i]-t[2] for t in times)/1e6:.1f}",f"{median((t[i]-t[2])/t[2] for t in times):.1%}"]
        for i,m in enumerate(MODES) if i>=2))
    table("Generation stages",["Mode","Geometry s","Plan and analysis s","Acquisition s","Pass s","Total s"],(
        [m,*[f"{n/1e9:.3f}" for n in (
            sum(t["geometry_ns"] for t in primary[m]),
            sum(f["planner_ns"] for t in primary[m] for f in t["floors"].values()),
            sum(r["ns"]-r["work"]["reflow_ns"] for r in rows[m].values()),
            sum(r["work"]["reflow_ns"] for r in rows[m].values()),
            sum(t["ns"] for t in primary[m]))]] for m in MODES))
    TABLES.append("\nTotals cover all ten towers. Small differences include overhead between the clocks. D's acquisition includes sequential pressure.")
    table("Room scaling by A's inventory and area",["Band","Rooms",*MODES,"F+ pass ms"],(
        [f"{key} {lo}–{hi}",len(keys),*[distribution([rows[m][k]["ns"] for k in keys],1e6) for m in MODES],
         distribution([rows["F+"][k]["work"]["reflow_ns"] for k in keys],1e6)]
        for key,bands in (("area",((1,22),(23,65),(66,110),(111,1000))),("count",((0,0),(1,3),(4,8),(9,16),(17,1000))))
        for lo,hi in bands for keys in [[k for k,r in rows["A"].items() if lo<=r["metrics"][key]<=hi]] if keys))
    table("Worst room generation",["Mode","Seed / floor / room","Area","Objects","Time ms","Reflow ms"],(
        [m," / ".join(map(str,k)),row["metrics"]["area"],row["metrics"]["count"],f'{row["ns"]/1e6:.2f}',
         f'{row["work"]["reflow_ns"]/1e6:.2f}'] for m in MODES for k,row in [max(rows[m].items(),key=lambda p:p[1]["ns"])]))
    table("Work and reuse",["Mode","Groups","Eligible","Visits","Builds","Hits","Scanned","Mask survivors","Scored","Trials","Assessments","Accepted","Pass seconds"],(
        [m,w.get("considered","—"),w.get("eligible","—"),sum(len(r["detail"]["visited"]) for r in rows[m].values()) if m!="D" else "—",
         w["builds"],w["hits"],w.get("scanned","—"),w["candidates"],w["scored"],w["tries"],
         w.get("assessments","—"),w["accepted"],f'{w["reflow_ns"]/1e9:.3f}'] for m in MODES[1:] for w in [report.sum_work(rows[m].values())]))
    TABLES.append("\nD counts compiled candidates and includes acquisition. Fixed D starts with a new catalogue. E, F and F+ count only reflow, and their mask survivors are candidates remaining after live occupancy and working-face exclusions. Fast screens can remove more before scoring. Missing fields were not instrumented in the reference algorithms.")
    table("Pass time across the ten towers in milliseconds",["Mode","Diagnosis","Ranking incl. pressure","Pressure within ranking",
          "Physical","Assessment","Guard","Compilation"],(
        [m,*[f"{w[key]/1e6:.1f}" if key in w else "—" for key in ("diagnosis_ns","score_ns","pressure_ns",
                                                        "legality_ns","assess_ns","guard_ns","compile_ns")]]
        for m in MODES[1:] for w in [report.sum_work(rows[m].values())]))
    TABLES.append("\nPressure includes primary score calculation and the neighbor term. Compilation is included in ranking when required. D's compilation includes acquisition. Residual time includes orchestration and physical record creation.")
    reasons:dict[str,Counter[str]]={m:Counter() for m in ("E","F","F+")}
    for m,events in reasons.items():
        for row in rows[m].values():
            events.update(row["detail"]["veto"])
    table("Filter and rejection events",["Reason",*reasons],(
        [k,*[t[k] for t in reasons.values()]] for k in sorted(set().union(*(set(v) for v in reasons.values())))))
    table("Controlled scaling",["Case","Mode","Area","Objects","Occupied","Median ms","Range ms"],(
        [r["case"]["name"],r["mode"],r["metrics"]["area"],r["metrics"]["count"],r["metrics"]["occupied"],
         f'{median(r["times"])/1e6:.2f}',f'{min(r["times"])/1e6:.2f}–{max(r["times"])/1e6:.2f}']
        for group in read(DATA/"scaling.json.gz") for r in sorted(group,key=lambda r:r["mode"])))
    table("Allocation peaks",["Case","Mode","Objects","Peak KiB","Retained KiB","Blocks"],(
        [r["case"],r["mode"],r["objects"],f'{r["peak"]/1024:.1f}',f'{r["retained"]/1024:.1f}',r["live_blocks"]]
        for r in read(DATA/"allocations.json.gz")))


def secondary() -> None:
    from cases import architecture, plan
    from layout import unpack_room
    from validate import paths
    from experiment import record_path

    severe:Counter[str]=Counter()
    offers:Counter[str]=Counter()
    missed:Counter[str]=Counter()
    for seed in HELD:
        tower=architecture(seed)
        data={m:read(record_path("held",seed,m))["floors"] for m in MODES}
        for level,control in data["A"].items():
            floor,_=plan(tower,seed,int(level))
            for m in MODES:
                game=data[m][level]["game"]
                offers[m]+=sum(game["offered"].values())
                missed[m]+=sum(game["offered"].values())-sum(game["reached"].values())
            for rid,row in control["rooms"].items():
                if not row["metrics"]["count"]:
                    continue
                origin=paths(floor,unpack_room(row["room"]))
                for m in MODES[1:]:
                    room=unpack_room(data[m][level]["rooms"][rid]["room"])
                    final=paths(floor,room)
                    severe[m]+=any(SAFEGUARD.severe(old,final[pair]) for pair,old in origin.items())
    table("Held-out route checks",["Mode","Rooms with severe increase vs A","Offered","Unreached"],(
        [m,severe[m],offers[m],missed[m]] for m in MODES))
    TABLES.append("\nThese compare ordinary outputs, including D's own acquisition. The comparison covers the three fresh towers together. See verification.json for all missed interactions.")
    table("Fresh towers",["Seed","Mode","Rooms","Contacts","Unrelated","Table edge","Cuts","Capacity","Tower s"],(
        [t["seed"],m,x["rooms"],x["touch"],x["unrelated"],f'{x["edge"]:.1f}%',x["new_cuts"],x["capacity"],f'{t["ns"]/1e9:.3f}']
        for m in MODES for towers,rows in [dataset("held",m)] for t in towers
        for x in [summary({k:r for k,r in rows.items() if k[0]==t["seed"]})]))
    table("Architectural challenges",["Name","Mode","Objects","Tiles","Contacts","Table edge","Lost","Cuts","Excess","Capacity","Moves"],(
        [r["case"]["name"],r["mode"],x["count"],x["occupied"],x["touch"],f'{x["usable"]}/{x["perimeter"]}',x["lost"],
         x["new_cuts"],x["steps"]-x["base_steps"],sum(x["capacity"]),r["work"]["accepted"]]
        for group in read(DATA/"stress.json.gz") for r in sorted(group,key=lambda r:r["mode"]) for x in [r["metrics"]]))
    for label,filename in (("Calibration","calibration"),("Other development floors","extra-calibration")):
        table(label,["Policy","Rooms","Moves","Trials","Contact","Unrelated","Table edge","Bed edge","Cuts","Capacity","Severe","Vetoes","Pass ms"],(
            [row["name"],row["rooms"],*[row.get(k,0) for k in ("moves","trials","touch","unrelated","usable","bed_usable",
                         "new_cuts","capacity","severe","guarded")],f'{row["ns"]/1e6:.1f}']
            for row in read(REVEAL/f"{filename}.json.gz")))


def main() -> None:
    check_lock()
    TABLES.clear()
    TABLES.extend(["# Measurements","",
                   "The first tables use ordinary acquisition. Later fixed comparisons substitute the full D pass on A's possessions. "
                   "See [the method](METHOD.md) and [interpretation](REPORT.md)."])
    primary:dict[str,list[Row]]={}
    rows:Comparison={}
    for mode in MODES:
        primary[mode],rows[mode]=dataset("primary",mode)
    fixed={**rows,"D":dataset("fixed","D")[1]}
    with patch.object(report,"MODES",MODES),patch.object(report,"DATA",DATA):
        report.physical(primary,rows)
        TABLES[:]=[s.replace("Empty rooms A / B / C / D","Empty rooms A / D / E / F / F+") if "The stored flag is invalid" not in s
                   else "Both thresholds require at least 30% remote area. The corrected indicator uses the 30-point threshold."
                   for s in TABLES]
        report.diversity(rows)
    retention(fixed,"Fixed-inventory retention")
    retention(rows,"Ordinary acquisition retention")
    associations(fixed)
    comparisons(fixed)
    trajectories(fixed)
    performance(primary,rows)
    table("Fixed D pass work",["Builds","Reuse","Candidates","Scored","Trials","Accepted","Compile s","Pass s"],(
        [w["builds"],w["hits"],w["candidates"],w["scored"],w["tries"],w["accepted"],f'{w["compile_ns"]/1e9:.3f}',f'{w["reflow_ns"]/1e9:.3f}']
        for w in [report.sum_work(fixed["D"].values())]))
    secondary()
    (REVEAL/"measurements.md").write_text("\n".join(TABLES)+"\n")


if __name__=="__main__":
    main()

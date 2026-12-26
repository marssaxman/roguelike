"""Summaries of the archived experiment, with no placement or parameter changes."""
from __future__ import annotations

from collections import Counter
import json
from statistics import mean,median
from typing import Any
from unittest.mock import patch

import report
from report import TABLES, distribution, pct, table, totals
from measure import read, write
from study import COHORT, DATA, HELD, MODES, REVEAL, Key, Row, check_lock, dataset

Rows = dict[Key,Row]


def summary(rows:Rows) -> Row:
    result=totals(rows.values())
    metrics=[row["metrics"] for row in rows.values()]
    large=[m for m in metrics if m["area"]>=49 and m["count"]]
    result["edge"]=100*result["usable"]/result["perimeter"]
    result["bed_pct"]=100*result["bed_usable"]/result["bed_edge"]
    result["imbalance"]=result["imbalance"]/result["depth_n"]
    result["depth"]=result["depth"]/result["depth_n"]
    result["extra"]=result["steps"]-result["base_steps"]
    result["offset"]=mean(m["offset"] for m in large)
    result["internal_offset"]=mean(m["internal_offset"] for m in large if m["internal_offset"] is not None)
    result["excess"]=mean(m["excess"] for m in large)
    result["remote"]=100*result["remote"]/result["clear"]
    result["headed"]=sum(len(m["headed"]) for m in metrics)
    result["bedside"]=sum(len(m["bedside"]) for m in metrics)
    result["wide"]=100*result["wide"]/result["clear"]
    return result


def retention(a:Rows,d:Rows,e:Rows, fixed:bool) -> None:
    measures=(
        ("Large contacts","touch",-1,2),("Rooms with large contact","touch_rooms",-1,2),
        ("Unrelated contacts","unrelated",-1,5),("Parallel touching tables","parallel",-1,2),
        ("Parallel gap one","parallel_near",-1,3),("Spanning risk","partitions",-1,3),
        ("Usable table edge (%)","edge",1,.25),("Usable bed edge (%)","bed_pct",1,.25),
        ("Mean opposing imbalance","imbalance",-1,.05),("Mean clear depth","depth",1,.05),
        ("Crowding with unused space","crowded_open",-1,5),("Mean local excess","excess",-1,.01),
        ("Internal offset","internal_offset",-1,.01),("Occupied offset","offset",-1,.01),
        ("Remote floor (%)","remote",0,0),("Wide floor (%)","wide",0,0),
        ("Lost assembly seats","lost",-1,2),("Usable chairs","seated",1,5),
        ("Chairs with ≥2 exits","seat_choice",1,5),("Standing positions","standing",1,5),
        ("Comfortable positions","comfortable",1,5),("New cuts","new_cuts",-1,10),
        ("Extra steps","extra",-1,10),("Loops","loops",0,0),("Dead ends","dead_ends",-1,5),
        ("Total capacity","capacity",1,5),("Realized requests","satisfied",1,3),
        ("Supported bed heads","headed",1,2),("Unambiguous bedside pairs","bedside",1,2),
    )
    x,y,z=map(summary,(a,d,e))
    def formatted(v:float) -> str:
        return f"{v:.3f}" if isinstance(v,float) else str(v)
    title="Retention with identical possessions" if fixed else "Retention with ordinary acquisition"
    table(title,["Measure","A","Fixed D" if fixed else "D","E","Retained"],(
        [name,formatted(x[key]),formatted(y[key]),formatted(z[key]),
         pct(z[key]-x[key],y[key]-x[key]) if sign*(y[key]-x[key])>=threshold and sign else "—"]
        for name,key,sign,threshold in measures))
    TABLES.append("\nRetention is the signed improvement of E divided by that of the corresponding D run. A dash marks descriptive measures, a baseline loss, or a difference smaller than the reporting threshold. " +
                  ("The same A possessions appear in all three columns." if fixed else
                   "D acquires its own inventory here. These ratios combine changes of quantity and arrangement."))


def outcomes(a:Rows,d:Rows,e:Rows) -> None:
    def value(row:Row,metric:str) -> float:
        m=row["metrics"]
        if metric=="capacity":
            return float(sum(m["capacity"]))
        if metric=="extra":
            return float(m["steps"]-m["base_steps"])
        return float(m[metric])
    index:Row={}
    furnished=[k for k in sorted(a) if a[k]["metrics"]["count"]]
    def changes() -> Any:
        for metric in ("touch","unrelated","usable","bed_usable","lost","new_cuts","extra","comfortable","capacity","satisfied","crowded_open"):
            sign=-1 if metric in ("touch","unrelated","lost","new_cuts","extra","crowded_open") else 1
            gains={k:(sign*(value(d[k],metric)-value(a[k],metric)),
                      sign*(value(e[k],metric)-value(a[k],metric))) for k in furnished}
            pairs=gains.values()
            missed=[k for k,(u,v) in gains.items() if u>0 and v<=0]
            no_advantage=[k for k,(u,v) in gains.items() if u<=v and d[k]["work"]["tries"]>0]
            worse=[k for k,(_,v) in gains.items() if v<0]
            index[metric]={"missed":missed,"no_advantage":no_advantage,"worse":worse}
            yield [metric,sum(u>0 for u,v in pairs),sum(u<0 for u,v in pairs),sum(v>0 for u,v in pairs),
                   len(worse),len(missed),len(no_advantage),sum(u<v for u,v in pairs),sum(u>v for u,v in pairs)]
    table("Matched changes by furnished room",["Outcome","D better","D worse","E better","E worse","E misses D gain",
          "D tried, no advantage","E ahead","D ahead"],changes())
    TABLES.append("\nD is the fixed-inventory pass. Better and worse compare to A. A miss means D improved the measure and E did not. No advantage includes ties and worse values after at least one D trial. A room may contribute to several measures.")
    comparable=[k for k in a if a[k]["metrics"]["count"] and d[k]["work"]["tries"]]
    no_advantage=[k for k in comparable if
                  all(d[k]["metrics"][key]>=e[k]["metrics"][key] for key in ("touch","unrelated","new_cuts","lost"))
                  and all(d[k]["metrics"][key]<=e[k]["metrics"][key] for key in ("usable","bed_usable","comfortable"))
                  and sum(d[k]["metrics"]["capacity"])<=sum(e[k]["metrics"]["capacity"])]
    TABLES.append(f"\nIn {len(no_advantage)} of {len(comparable)} furnished rooms with D trials, D gained no advantage over E on any of large or unrelated contacts, new cuts, lost seats, table or bed edge, comfortable positions or total capacity. This screen omits aesthetics and other measures.")
    introduced={metric:{mode:[k for k in furnished if not a[k]["metrics"][metric] and rows[k]["metrics"][metric]>0]
                        for mode,rows in (("fixed D",d),("E",e))}
                for metric in ("touch","unrelated","parallel","lost","new_cuts","crowded_open")}
    table("Defects introduced in previously unaffected rooms",["Measure","Fixed D","E"],(
        [metric,len(rooms["fixed D"]),len(rooms["E"])] for metric,rooms in introduced.items()))
    write(REVEAL/"room-index.json.gz",{"by_metric":index,"introduced":introduced,
                                      "no_advantage_on_eight_measures":sorted(no_advantage)})
    TABLES.append("\nThe [room index](room-index.json.gz) gives the seed, floor and room for each miss, regression, new defect and trial without an advantage. It uses the same fixed possessions as the tables above.")
    table("Fixed inventory activity capacities",["Activity","A","Fixed D","E","Retained"],(
        [name,x,y,z,pct(z-x,y-x) if y-x>=5 else "—"]
        for i,name in enumerate(report.ACTIVITIES)
        for x,y,z in [[sum(r["metrics"]["capacity"][i] for r in rows.values()) for rows in (a,d,e)]]))
    table("Defect coverage by the selective pass",["Control issue","Rooms","Flagged","Improved","Unchanged","Worse"],(
        [metric,len(keys),sum(bool(e[k]["detail"]["flags"]) for k in keys),
         sum(e[k]["metrics"][metric]<a[k]["metrics"][metric] for k in keys),
         sum(e[k]["metrics"][metric]==a[k]["metrics"][metric] for k in keys),
         sum(e[k]["metrics"][metric]>a[k]["metrics"][metric] for k in keys)]
        for metric in ("touch","unrelated","parallel","lost","new_cuts","crowded_open")
        for keys in [[k for k in a if a[k]["metrics"][metric]>0]]))
    table("Worst room changes with the same possessions",["Outcome","Mode","Seed / floor / room","A","After","Difference"],(
        [key,mode," / ".join(map(str,k)),value(a[k],key),value(rows[k],key),value(rows[k],key)-value(a[k],key)]
        for key,sign in (("touch",1),("unrelated",1),("new_cuts",1),("extra",1),("usable",-1),("bed_usable",-1),("comfortable",-1))
        for mode,rows in (("Fixed D",d),("E",e))
        for k in [max(a,key=lambda k:sign*(value(rows[k],key)-value(a[k],key)))]))


def selectivity(a:Rows,d:Rows,e:Rows) -> None:
    all_rows=[r for r in e.values() if r["metrics"]["count"]]
    moves=sum(r["work"]["accepted"] for r in all_rows)
    flagged=[r for r in all_rows if r["detail"]["flags"]]
    table("Selective pass",["Furnished rooms","Flagged","No flags","Flagged, unchanged","Changed","Groups flagged","Visits","Checks","Assessments","Moves"],[[
        len(all_rows),len(flagged),len(all_rows)-len(flagged),sum(not r["changed"] for r in flagged),
        sum(r["changed"] for r in all_rows),sum(len(r["detail"]["flags"]) for r in all_rows),
        sum(len(r["detail"]["visited"]) for r in all_rows),sum(r["work"]["checks"] for r in all_rows),
        sum(r["work"]["assessments"] for r in all_rows),moves]])
    reasons=Counter(reason for r in flagged for flags in r["detail"]["flags"].values() for reason in flags)
    table("Initial flags by reason",["Reason","Groups","Rooms","Initially flagged groups visited","Rooms changed"],(
        [reason,count,sum(any(reason in fs for fs in r["detail"]["flags"].values()) for r in flagged),
         sum(int(i) in r["detail"]["visited"] for r in flagged for i,fs in r["detail"]["flags"].items() if reason in fs),
         sum(r["changed"] and any(reason in fs for fs in r["detail"]["flags"].values()) for r in flagged)]
        for reason,count in reasons.most_common()))
    veto:Counter[str]=Counter()
    for row in flagged:
        veto.update(row["detail"]["veto"])
    table("Candidate exclusions and trial vetoes",["Reason","Events"],veto.most_common())
    TABLES.append("\nSeat mask, seat exit and new contact are preliminary screens. A disconnected removal rejects a visit. Other vetoes follow a shortlisted trial. Flags can overlap. A visited group may have been flagged after a preceding move.")
    table("Net effect per committed move",["Outcome","Fixed D","E"],(
        [key,*[f"{sign*(summary(rows)[key]-summary(a)[key])/sum(r['work']['accepted'] for r in rows.values()):.3f}"
               for rows in (d,e)]] for key,sign in (("touch",-1),("unrelated",-1),("usable",1),("bed_usable",1),
                                                      ("new_cuts",-1),("capacity",1),("comfortable",1))))
    TABLES.append("\nPositive means improvement. These are net room-level changes divided by all accepted moves, including moves that left the particular measure unchanged.")
    table("Case-by-case fixed comparison",["Seed","Large contacts A / D / E","Unrelated A / D / E",
          "Edge A / D / E","Cuts A / D / E","Flagged","Changed","Moves E"],(
        [seed,*[" / ".join(str(t[k]) if k!="edge" else f"{t[k]:.1f}%" for t in stats)
                for k in ("touch","unrelated","edge","new_cuts")],
         sum(bool(r["detail"]["flags"]) for r in subset),sum(r["changed"] for r in subset),
         sum(r["work"]["accepted"] for r in subset)]
        for seed in COHORT for stats in [[summary({k:r for k,r in rows.items() if k[0]==seed}) for rows in (a,d,e)]]
        for subset in [[r for k,r in e.items() if k[0]==seed]]))


def associations(a:Rows,d:Rows,e:Rows) -> None:
    def counts(rows:Rows,key:str) -> tuple[int,int,int]:
        before={(k,tuple(i) if isinstance(i,list) else i) for k,r in a.items() for i in r["metrics"][key]}
        after={(k,tuple(i) if isinstance(i,list) else i) for k,r in rows.items() for i in r["metrics"][key]}
        return len(before),len(before-after),len(after-before)
    table("Existing associations under fixed inventory",["Relationship","Mode","Original","Lost","Gained"],(
        [label,mode,*counts(rows,key)] for label,key in (("Bed head supported","headed"),("Unique head-side stand","bedside"))
        for mode,rows in (("D",d),("E",e))))
    table("Room changes and repeated motifs",["Mode","Furnished","Changed vs A","Unchanged","Unique motifs","Most common",
          "Horizontal tables","Vertical tables","Centered tables","Mirror symmetry"],(
        motif(mode,rows,a) for mode,rows in (("A",a),("Fixed D",d),("E",e))))


def motif(mode:str,rows:Rows,a:Rows) -> list[Any]:
    from cases import architecture
    counts:Counter[Any]=Counter()
    changed=horizontal=vertical=centered=symmetric=0
    for seed in COHORT:
        base=architecture(seed)
        for level,floor in enumerate(base.levels,1):
            for room in floor.rooms:
                key=seed,level,room.id
                items=rows[key]["room"]["items"]
                if not items:
                    continue
                changed+=items!=a[key]["room"]["items"]
                tiles=room.tiles()
                x,y=min(x for x,y in tiles),min(y for x,y in tiles)
                w,h=rows[key]["metrics"]["size"]
                signature=tuple(sorted((p[1],p[4]-x,p[5]-y,p[-2],p[-1],p[-3]) for p in items))
                counts[(w,h,signature)]+=1
                cells={(i+p[4]-x,j+p[5]-y) for p in items for i in range(p[-2]) for j in range(p[-1])}
                symmetric+=any(cells==transformed for transformed in (
                    {(w-1-u,v) for u,v in cells},{(u,h-1-v) for u,v in cells}))
                for p in items:
                    if p[1]=="worktable" and p[2]*p[3]>=3:
                        horizontal+=p[-2]>p[-1]
                        vertical+=p[-1]>p[-2]
                        centered+=2*(p[4]-x)+p[-2]==w and 2*(p[5]-y)+p[-1]==h
    return [mode,sum(counts.values()),changed,sum(counts.values())-changed,len(counts),
            counts.most_common(1)[0][1],horizontal,vertical,centered,symmetric]


def resources(primary:dict[str,list[Row]], rows:dict[str,Rows], fixed:Rows) -> None:
    table("Isolated generation costs",["Mode","Tower s","Floor ms","Room ms","Peak RSS MiB","Initial RSS MiB"],(
        [m,distribution([t["ns"] for t in towers],1e9),
         distribution([f["ns"] for t in towers for f in t["floors"].values()],1e6),
         distribution([v["ns"] for v in rows[m].values()],1e6),
         distribution([t["peak_kib"] for t in towers],1024),f'{median(t["initial_kib"] for t in towers)/1024:.2f}']
        for m,towers in primary.items()))
    TABLES.append("\nTriples show median / upper empirical p95 / maximum. With ten towers the last two coincide. Initial RSS is the median high-water mark after warmup. The fixed pass starts with saved possessions, so its total is not an end-to-end tower time.")
    table("Matched tower clocks",["Seed","Rooms","A s","D s","E s","E overhead","D extra cost avoided","Fixed D pass ms","E pass ms"],(
        [seed,len([1 for k in rows["A"] if k[0]==seed]),*[f"{t:.3f}" for t in times],
         pct(times[2]-times[0],times[0]),pct(times[1]-times[2],times[1]-times[0]),
         *[f'{sum(v["work"]["reflow_ns"] for k,v in sample.items() if k[0]==seed)/1e6:.1f}' for sample in (fixed,rows["E"])]]
        for i,seed in enumerate(COHORT) for times in [[primary[m][i]["ns"]/1e9 for m in MODES]]))
    clocks=[(a["ns"],d["ns"],e["ns"]) for a,d,e in zip(*(primary[m] for m in MODES))]
    TABLES.append(f"\nMedian paired overhead relative to A is {median((e-a)/a for a,d,e in clocks):.1%}. "
                  f"Median share of additional D time avoided is {median((d-e)/(d-a) for a,d,e in clocks):.1%}.")
    table("Room size and inventory scaling",["Band","Rooms A","A ms","D ms","E ms","E pass ms"],(
        [label,len(keys),*[distribution([rows[m][k]["ns"] for k in keys],1e6) for m in MODES],
         distribution([rows["E"][k]["work"]["reflow_ns"] for k in keys],1e6)]
        for attribute,bands in (("area",((1,22),(23,65),(66,110),(111,1000))),
                                ("count",((0,0),(1,3),(4,8),(9,16),(17,1000))))
        for low,high in bands for label in [f"{attribute} {low}–{high}"]
        for keys in [[k for k,r in rows["A"].items() if low<=r["metrics"][attribute]<=high]] if keys))
    table("Most expensive rooms",["Mode","Seed / floor / room","Area","Objects","Generation ms","Reflow ms"],(
        [mode," / ".join(map(str,k)),r["metrics"]["area"],r["metrics"]["count"],f'{r["ns"]/1e6:.2f}',f'{r["work"]["reflow_ns"]/1e6:.2f}']
        for mode in MODES for k,r in [max(rows[mode].items(),key=lambda pair:pair[1]["ns"])]))
    table("Work over ten towers",["Mode","Builds","Hits","Candidates","Scored","Tries","Moves","Compile s","Reflow s"],(
        [mode,*[w[key] for key in ("builds","hits","candidates","scored","tries","accepted")],
         f'{w["compile_ns"]/1e9:.3f}',f'{w["reflow_ns"]/1e9:.3f}']
        for mode,records in (("D",rows["D"]),("Fixed D",fixed),("E",rows["E"]))
        for w in [report.sum_work(records.values())]))
    TABLES.append("\nD counts include acquisition and reflow. Fixed D and E count the pass alone. For E, candidates are eligible primary anchors before the inexpensive screens. A production catalogue is never rebuilt for an ordinary E visit. D counts include compiled candidate totals.")
    table("E time by stage",["Stage","Total ms","Per tower ms","Fraction of pass"],(
        [label,f"{w[key]/1e6:.1f}",f"{w[key]/1e7:.1f}",pct(w[key],w["reflow_ns"])]
        for w in [report.sum_work(rows["E"].values())]
        for label,key in (("Diagnosis","diagnosis_ns"),("Ranking and neighbor pressure","score_ns"),
                          ("Legality","legality_ns"),("Assessment","assess_ns"),("Catalogue rebuild","compile_ns"))))
    table("E work by room status",["Status","Rooms","Pass µs","Checks","Moves"],(
        [status,len(subset),distribution([r["work"]["reflow_ns"] for r in subset],1e3),
         sum(r["work"]["checks"] for r in subset),sum(r["work"]["accepted"] for r in subset)]
        for status in ("empty","unflagged","flagged unchanged","changed")
        for subset in [[r for r in rows["E"].values() if status==("empty" if not r["metrics"]["count"] else
                         "changed" if r["changed"] else "flagged unchanged" if r["detail"]["flags"] else "unflagged")]]))
    table("Controlled scaling",["Case","Mode","Area","Objects","Tiles","Median ms","Range ms"],(
        [r["case"]["name"],r["mode"],r["metrics"]["area"],r["metrics"]["count"],r["metrics"]["occupied"],
         f'{median(r["times"])/1e6:.2f}',f'{min(r["times"])/1e6:.2f}–{max(r["times"])/1e6:.2f}']
        for group in read(DATA/"scaling.json.gz") for r in sorted(group,key=lambda row:row["mode"])))
    table("Allocation probes",["Case","Mode","Objects","Peak KiB","Retained KiB","Live blocks"],(
        [r["case"],r["mode"],r["objects"],f'{r["peak"]/1024:.1f}',f'{r["retained"]/1024:.1f}',r["live_blocks"]]
        for r in read(DATA/"allocations.json.gz")))
    table("Separate catalogue and call profile",["Case","Mode","Builds","Reuse","Extra reuse","Candidates",
          "Inspect calls","Assessments","Pressure calls","Compile ms","Inspect ms","Assessment ms","Pressure ms"],(
        [r["case"],r["mode"],r.get("compile",0),r.get("reuse",0),r["reflow_reuse"],r["candidates"],
         *[r.get(k,0) for k in ("inspect","assessment","pressure")],
         *[f'{r.get(k+"_ns",0)/1e6:.2f}' for k in ("compile","inspect","assessment","pressure")]]
        for r in read(REVEAL/"profile.json.gz")))
    TABLES.append("\nThese are separate traced calls with instrumentation overhead. Reuse counts ordinary calls to compile with a cached key. Extra reuse is direct retrieval of the existing acquisition partition during E. Inspect counts production RoomAccess calls, excluding E's own chair-prefix flood checks.")


def held() -> None:
    table("Fresh towers",["Seed","Mode","Rooms","Coverage","Contacts","Unrelated","Edge","Lost","Cuts","Capacity","Seconds"],(
        [t["seed"],m,x["rooms"],pct(x["occupied"],x["area"]),x["touch"],x["unrelated"],f'{x["edge"]:.2f}%',
         x["lost"],x["new_cuts"],x["capacity"],f'{t["ns"]/1e9:.3f}']
        for m in MODES for towers,rows in [dataset("held",m)] for t in towers
        for x in [summary({k:r for k,r in rows.items() if k[0]==t["seed"]})]))


def main() -> None:
    check_lock()
    TABLES.clear()
    TABLES.extend(["# Measurements","",
        "The primary comparison uses the ten matched towers. Fixed D replays A's possessions. E uses the identical inventory in both comparisons. See [the method](METHOD.md) for definitions and [the report](REPORT.md) for interpretation."])
    primary={}
    rows={}
    for mode in MODES:
        primary[mode],rows[mode]=dataset("primary",mode)
    a,e=rows["A"],rows["E"]
    fixed=dataset("fixed","D")[1]
    with patch.object(report,"MODES",MODES),patch.object(report,"DATA",DATA),patch.object(report,"OUTPUT",REVEAL):
        report.physical(primary,rows)
        TABLES[:]=[s.replace("Empty rooms A / B / C / D","Empty rooms A / D / E") if "The stored flag is invalid" not in s else
                   "Both thresholds require at least 30% remote area. The 30-point threshold uses the corrected crowding flag."
                   for s in TABLES]
        report.diversity(rows)
        report.charts(primary,rows)
    retention(a,fixed,e,True)
    retention(a,rows["D"],e,False)
    outcomes(a,fixed,e)
    selectivity(a,fixed,e)
    associations(a,fixed,e)
    resources(primary,rows,fixed)
    held()
    table("Stress cases",["Case","Mode","Objects","Tiles","Capacity","Usable / edge","Lost seats","Contacts","Cuts","Moves"],(
        [r["case"]["name"],r["mode"],m["count"],m["occupied"],sum(m["capacity"]),f'{m["usable"]} / {m["perimeter"]}',
         m["lost"],m["touch"],m["new_cuts"],r["work"]["accepted"]]
        for group in read(DATA/"stress.json.gz") for r in sorted(group,key=lambda x:x["mode"]) for m in [r["metrics"]]))
    table("Calibration, reflow only",["Policy","Rooms","Flagged","Visits","Checks","Moves","Contacts","Unrelated","Usable edge",
          "Bed edge","Cuts","Capacity","ms"],(
        [r["name"],r["rooms"],r.get("flagged","—"),r.get("visits","—"),r.get("checks",0),r.get("moves",0),
         r["touch"],r["unrelated"],f'{r["usable"]}/{r["perimeter"]}',f'{r["bed_usable"]}/{r["bed_edge"]}',
         r["new_cuts"],r["capacity"],f'{r["ns"]/1e6:.1f}'] for r in read(REVEAL/"calibration.json.gz")))
    (REVEAL/"measurements.md").write_text("\n".join(TABLES)+"\n")


if __name__=="__main__":
    main()

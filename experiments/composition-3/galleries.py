"""Anonymous two- and three-way comparisons with the original in-game compositor."""
from __future__ import annotations

import json
from random import Random
from unittest.mock import patch

import review
from furnishing.activities import ACTIVITIES
from gallery import Compositor, Scene, legend
from sdl_support import software_video
from experiment import COHORT, DIAGNOSTICS, REVEAL, ROOT, Key, Row, check_lock, dataset, record_path

FLOORS=((6,1),(42,8),(109,3),(17,5),(53,1),(83,6),(131,4),(257,9))
PRESENTATION={
    "opportunities":("O",694139,("E","D","F"),"Opportunities","Compare the arrangement of the same possessions in each room."),
    "composition":("C",439485,("E","D","F"),"Composition","Rooms with several uses or groups of furnishings. Consider the space between them."),
    "safeguard":("S",578308,("F","F+"),"Routes through rooms","Compare the available paths and the arrangement of the furniture."),
    "regressions":("X",485912,("A","E","F+"),"Room tradeoffs","Selected examples for closer inspection. Consider both movement and use."),
    "rooms":("R",789038,("A","E","F+"),"Ordinary rooms","A sample across different sizes, activities and densities."),
    "floors":("L",986934,("A","E","F+"),"Complete floors","Inspect a full story and follow routes between doorways and stairs."),
}

Rows=dict[Key,Row]


def sample(a:Rows) -> tuple[list[Key],list[Key]]:
    """Fix representative and composition cases using only the production record."""
    keys=sorted(a)
    Random(37102).shuffle(keys)
    ordinary=[]
    for i in range(len(ACTIVITIES)):
        choices=[k for k in keys if k not in ordinary and a[k]["metrics"]["count"]>1 and
                 a[k]["room"]["intent"][i]==max(a[k]["room"]["intent"])]
        ordinary.append(max(choices,key=lambda k:a[k]["room"]["intent"][i]))
    for lo,hi in ((1,22),(23,65),(66,110),(111,1000)):
        choices=[k for k in keys if k not in ordinary and lo<=a[k]["metrics"]["area"]<=hi]
        choices.sort(key=lambda k:a[k]["metrics"]["occupied"]/a[k]["metrics"]["area"])
        ordinary.extend(choices[int(q*(len(choices)-1))] for q in (.12,.5,.88))
    composition:list[Key]=[]
    for group in ("large","assembly","mixed"):
        choices=[k for k in keys if k not in ordinary and k not in composition and
                 (a[k]["metrics"]["large"]>=2 if group=="large" else
                  a[k]["metrics"]["assemblies"]>=1 if group=="assembly" else
                  a[k]["metrics"]["satisfied"]>=2 and a[k]["metrics"]["count"]>=4)]
        choices.sort(key=lambda k:a[k]["metrics"]["occupied"]/a[k]["metrics"]["area"])
        composition.extend(choices[int(q*(len(choices)-1))] for q in (.04,.16,.30,.45,.58,.72,.84,.96))
    return ordinary,composition


def visual(row:Row) -> tuple[tuple[object,...],...]:
    return tuple(sorted((p[1],*p[4:]) for p in row["room"]["items"]))


def changed(a:Row,b:Row) -> bool:
    return any(abs(p[4]-q[4])+abs(p[5]-q[5])>=2 or p[-3:]!=q[-3:]
               for p,q in zip(a["room"]["items"],b["room"]["items"]))


def opportunities(a:Rows,d:Rows,e:Rows,exclude:set[Key]) -> list[tuple[Key,str]]:
    keys=sorted(a)
    Random(114885).shuffle(keys)
    chosen:dict[Key,str]={}
    labels=("usable edge","bed or head","affordances","routes","open space","contact or comfort")
    for label in labels:
        candidates=[]
        for k in keys:
            if k in exclude or k in chosen or e[k]["changed"] or not changed(a[k],d[k]):
                continue
            x,y=a[k]["metrics"],d[k]["metrics"]
            checks=(y["usable"]>x["usable"],y["bed_usable"]>x["bed_usable"] or len(y["headed"])>len(x["headed"]),
                    sum(y["capacity"])>sum(x["capacity"]),y["new_cuts"]<x["new_cuts"] or y["steps"]<x["steps"],
                    y["crowded_open"]<x["crowded_open"] or y["excess"]<x["excess"]-.08,
                    y["unrelated"]<x["unrelated"] or y["comfortable"]>=x["comfortable"]+2)
            if checks[labels.index(label)]:
                candidates.append(k)
        candidates.sort(key=lambda k:a[k]["metrics"]["area"])
        for q in (.05,.35,.65,.95):
            if candidates:
                chosen[candidates[int(q*(len(candidates)-1))]]=label
    assert 20<=len(chosen)<=24
    return list(chosen.items())


def safeguarding(f:Rows,g:Rows) -> list[tuple[Key,str]]:
    candidates=[k for k in sorted(f) if changed(f[k],g[k]) and g[k]["detail"]["guards"]]
    Random(18897).shuffle(candidates)
    def size(k:Key) -> int:
        return max(int(p[3]-p[1]) for event in g[k]["detail"]["guards"] for p in event["pairs"])
    chosen:dict[Key,str]={}
    for label,criterion in (
            ("capacity",lambda k:sum(f[k]["metrics"]["capacity"])>sum(g[k]["metrics"]["capacity"])),
            ("frontage",lambda k:f[k]["metrics"]["usable"]>g[k]["metrics"]["usable"] or f[k]["metrics"]["bed_usable"]>g[k]["metrics"]["bed_usable"]),
            ("alternative",lambda k:bool(g[k]["work"]["alternatives"])),
            ("long detour",lambda k:size(k)>=8),
            ("relative detour",lambda k:size(k)<8)):
        options=[k for k in candidates if k not in chosen and criterion(k)]
        options.sort(key=size,reverse=True)
        for k in options[:4]:
            chosen[k]=label
    for k in candidates:
        if len(chosen)>=18:
            break
        chosen.setdefault(k,"other detour")
    return list(chosen.items())[:18]


def regressions(a:Rows,e:Rows,g:Rows,exclude:set[Key]) -> list[tuple[Key,str]]:
    keys=sorted(a)
    Random(393140).shuffle(keys)
    chosen:dict[Key,str]={}
    for k in DIAGNOSTICS:
        if len({visual(rows[k]) for rows in (a,e,g)})>1:
            chosen[k]="earlier example"
    for label in ("new bottleneck","route restored","contact tradeoff","bedside","redistribution"):
        options=[]
        for k in keys:
            if k in chosen or k in exclude or len({visual(rows[k]) for rows in (a,e,g)})<2:
                continue
            x,y,z=(rows[k]["metrics"] for rows in (a,e,g))
            criteria={
                "new bottleneck":z["new_cuts"]>=x["new_cuts"]+3 or y["new_cuts"]>=x["new_cuts"]+4,
                "route restored":z["new_cuts"]<=x["new_cuts"]-4,
                "contact tradeoff":(z["touch"]<x["touch"] or z["unrelated"]<x["unrelated"]) and
                                   (z["usable"]<x["usable"] or z["steps"]>x["steps"]),
                "bedside":bool(x["bedside"] or z["bedside"]) and z["bedside"]!=y["bedside"],
                "redistribution":x["excess"]-z["excess"]>.25,
            }
            if criteria[label]:
                options.append(k)
        options.sort(key=lambda k:len({visual(rows[k]) for rows in (a,e,g)}),reverse=True)
        for k in options[:3]:
            chosen[k]=label
    return list(chosen.items())[:18]


def scene(key:Key,modes:tuple[str,...],stage:str,reason:str="") -> Scene:
    with patch.object(review,"MODES",modes),patch.object(review,"record_path",record_path):
        result=review.ordinary(key,stage)
    if reason:
        result.reference["selection"]=reason
    return result


def template(two:bool) -> str:
    source=review.template()
    if not two:
        return source
    source=source.replace("repeat(3,minmax(0,1fr))","repeat(2,minmax(0,1fr))")
    source=source.replace("i<3;i++","i<2;i++").replace("1-3","1-2").replace(">3</kbd>",">2</kbd>")
    source=source.replace("</nav>",'<button id="route" title="Choose two protected positions (P)">Route</button>\n</nav>')
    source=source.replace("<p>Notes stay",'<p>Press <kbd>P</kbd> and click two amber positions to trace a shortest ordinary route in each view. Click again to start another pair. Press <kbd>P</kbd> to clear.</p>\n<p>Notes stay')
    source=source.replace('commands={arrowleft:', 'commands={p:"route",arrowleft:')
    source=source.replace("if(tiles){","drawRoute(ctx,i,left,top);\n    if(tiles){")
    source=source.replace("current=(n+data", "points=[];paths=[];current=(n+data")
    source=source.replace("show(0);",(ROOT/"routes.js").read_text()+"\nshow(0);")
    return source


def save(renderer:Compositor,name:str,selected:list[tuple[Key,str]],guide:list[list[str]]) -> Row:
    prefix,seed,modes,title,intro=PRESENTATION[name]
    rng=Random(seed)
    rng.shuffle(selected)
    cards=[]
    mapping={}
    stage="fixed" if "D" in modes else "primary"
    for key,reason in selected:
        src=scene(key,modes,stage,reason)
        with patch.object(review,"MODES",modes):
            card,ref=review.render(renderer,src,rng,prefix)
        card["id"]=card["id"].replace(prefix+"6-",prefix+"7-")
        assert card["id"] not in mapping
        if name in ("opportunities","safeguard","regressions"):
            assert len({v["png"] for v in card["views"]})>1
        if name=="safeguard":
            assert len(card["protected"])>=2
        cards.append(card)
        mapping[card["id"]]=ref
    embedded=json.dumps({"legend":guide,"cases":cards},separators=(",",":"))
    html=template(len(modes)==2).replace("@@TITLE@@",title).replace("@@INTRO@@",intro).replace("@@DATA@@",embedded)
    (ROOT/f"blind-{name}.html").write_text(html)
    print(name,len(cards),"cases",flush=True)
    return mapping


def main() -> None:
    check_lock()
    a,e,f,g=(dataset("primary",m)[1] for m in ("A","E","F","F+"))
    d=dataset("fixed","D")[1]
    ordinary,composition=sample(a)
    opportunities_list=opportunities(a,d,e,set(ordinary+composition))
    guard=safeguarding(f,g)
    diagnostics=regressions(a,e,g,set(ordinary+composition)|{k for k,r in opportunities_list+guard})
    selection={"opportunities":opportunities_list,"composition":[(k,"") for k in composition],
               "safeguard":guard,"regressions":diagnostics,"rooms":[(k,"") for k in ordinary],
               "floors":[((s,l,0),"") for s,l in FLOORS]}
    with software_video():
        renderer=Compositor()
        try:
            guide=legend()
            mapping={name:save(renderer,name,rows,guide) for name,rows in selection.items()}
        finally:
            renderer.art.release_textures()
    (REVEAL/"mapping.json").write_text(json.dumps(mapping,indent=2))


if __name__=="__main__":
    main()

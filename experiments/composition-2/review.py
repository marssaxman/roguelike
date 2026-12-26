"""Three-way anonymous galleries using composition-1's production SDL compositor."""
from __future__ import annotations

import json
from functools import lru_cache
from random import Random
from unittest.mock import patch

import entity_factories
import gallery
from cases import COHORT, architecture, plan
from furnishing import FurnishedRoom
from furnishing.activities import ACTIVITIES
from game_map import GameMap
from gallery import Compositor, Scene, legend
from layout import unpack_room
from measure import read
from sdl_game import MapPresentation
from sdl_support import software_video
from study import CHALLENGES, DATA, Key, MODES, REVEAL, ROOT, Row, check_lock, dataset, record_path

FLOORS = ((6,1),(42,8),(109,3),(17,5),(53,1),(83,6),(131,4),(257,9))
PRESENTATION = {
    "rooms":("R",245935,"Furnished rooms","Ordinary rooms sampled across sizes, uses and furnishing densities."),
    "floors":("F",725481,"Complete floors","Follow the routes across each story. Inspect one layout at a time to see the details."),
    "stress":("S",624140,"Architectural challenges","Designed spaces with awkward geometry, difficult approaches or competing furnishings."),
    "inventory":("I",683659,"Fixed inventories","Each layout in the case uses the same possessions and groups."),
    "interventions":("X",993504,"Interventions","Selected examples of contrasting arrangements. Consider how each space might be used."),
}


@lru_cache(maxsize=10)
def tower(seed:int) -> gallery.Any:
    return architecture(seed)


@lru_cache(maxsize=40)
def records(seed:int,mode:str,stage:str) -> Row:
    return dict(read(record_path(stage,seed,mode))["floors"])


def ordinary(key:Key,stage:str="primary") -> Scene:
    seed,level,rid=key
    base=tower(seed)
    floor,plans=plan(base,seed,level)
    rooms:dict[str,dict[int,FurnishedRoom]]={}
    for mode in MODES:
        rows=records(seed,mode,stage)[str(level)]["rooms"]
        rooms[mode]={int(i):unpack_room(r["room"]) for i,r in rows.items() if not rid or int(i)==rid}
        assert all(room.intended==plans[i] for i,room in rooms[mode].items())
    return Scene(base.levels[level-1],floor,seed,level,rid or None,rooms,
                 {"seed":seed,"level":level,"room":rid or None,"stage":stage})


def stress(i:int,matched:list[Row]) -> Scene:
    case=CHALLENGES[i]
    base,floor=case.build()
    return Scene(base,floor,case.seed,1,1,{r["mode"]:{1:unpack_room(r["room"])} for r in matched},
                 {"stress":case.name,"index":i,"seed":case.seed,"stage":"stress"})


def samples(pool:dict[Key,Row]) -> tuple[list[Key],list[Key]]:
    keys=sorted(pool)
    Random(200281).shuffle(keys)
    selected=[]
    for i in range(len(ACTIVITIES)):
        options=[k for k in keys if k not in selected and pool[k]["metrics"]["count"]>=2
                 and pool[k]["room"]["intent"][i]==max(pool[k]["room"]["intent"])]
        selected.append(max(options,key=lambda k:pool[k]["room"]["intent"][i]))
    for low,high in ((1,22),(23,65),(66,110),(111,1000)):
        band=[k for k in keys if k not in selected and low<=pool[k]["metrics"]["area"]<=high]
        band.sort(key=lambda k:pool[k]["metrics"]["occupied"]/pool[k]["metrics"]["area"])
        selected.extend(band[int((len(band)-1)*q)] for q in (.10,.35,.55,.75,.95))
    multiple=[k for k in keys if pool[k]["metrics"]["large"]>=2 and pool[k]["metrics"]["assemblies"]]
    groups=[k for k in keys if k not in multiple and pool[k]["metrics"]["assemblies"]>=2]
    rest=[k for k in keys if k not in multiple and k not in groups and pool[k]["metrics"]["count"]>=3]
    return selected, multiple[:10]+groups[:6]+rest[:8]


def interventions(a:dict[Key,Row], d:dict[Key,Row], e:dict[Key,Row]) -> list[Scene]:
    """Select from fixed possessions. Keep selection reasons in the reveal only."""
    keys=sorted(a)
    Random(721941).shuffle(keys)
    chosen: list[Scene]=[]
    used:set[Key]=set()
    categories=(("contact removed",6),("frontage gained",5),("possible regression",5),
                ("unrepaired",4),("missed opportunity",4))
    for reason,limit in categories:
        count=0
        for key in keys:
            if key in used or not a[key]["metrics"]["count"]:
                continue
            x,y,z=(rows[key]["metrics"] for rows in (a,d,e))
            distinct=len({tuple((p[1],*p[4:]) for p in rows[key]["room"]["items"]) for rows in (a,d,e)})
            if distinct<2 or (distinct<3 and reason in ("contact removed","frontage gained","possible regression")):
                continue
            flags=e[key]["detail"]["flags"]
            changed=e[key]["changed"]
            qualifies={
                "contact removed":z["touch"]<x["touch"] or z["unrelated"]<x["unrelated"],
                "frontage gained":z["usable"]>=x["usable"]+3 or z["bed_usable"]>=x["bed_usable"]+2,
                "possible regression":z["new_cuts"]>=x["new_cuts"]+3 or z["usable"]<x["usable"]
                                      or z["steps"]>=x["steps"]+5 or z["unrelated"]>x["unrelated"],
                "unrepaired":bool(flags and not changed and (y["touch"]<x["touch"] or y["usable"]>x["usable"]
                                                            or y["unrelated"]<x["unrelated"])),
                "missed opportunity":not flags and (y["usable"]>x["usable"] or y["unrelated"]<x["unrelated"]
                                                     or y["bed_usable"]>x["bed_usable"] or y["new_cuts"]<x["new_cuts"]),
            }
            if qualifies[reason]:
                scene=ordinary(key,"fixed")
                scene.reference["selection"]=reason
                chosen.append(scene)
                used.add(key)
                count+=1
                if count==limit:
                    break
    assert len(chosen)==24
    return chosen


def render(renderer:Compositor,scene:Scene,rng:Random,prefix:str) -> tuple[Row,Row]:
    """Use the first compositor, adding the real entry and stair fixtures to terrain."""
    art=renderer.art
    draw=art._draw_terrain
    def terrain(game:GameMap,layout:MapPresentation) -> None:
        draw(game,layout)
        if scene.reference["stage"]=="stress":
            return
        if game.exit_location is not None:
            entity_factories.upward_stairs.spawn(game,*game.exit_location)
        if scene.level==1:
            entity_factories.door_outside.spawn(game,*tower(scene.seed).exterior_door)
        elif game.entry_location is not None:
            entity_factories.downward_stairs.spawn(game,*game.entry_location)
        art._draw_entities(game,layout,0.)
    with patch.object(gallery,"MODES",MODES),patch.object(art,"_draw_terrain",terrain):
        card,ref=renderer.render(scene,rng,prefix)
    card["id"]=card["id"].replace(prefix+"5-",prefix+"6-")
    return card,ref


def template() -> str:
    source=(ROOT.parent/"composition-1"/"viewer.html").read_text()
    source=source.replace("grid-template-columns:1fr 1fr;","grid-template-columns:repeat(3,minmax(0,1fr));")
    source=source.replace("grid-template-rows:1fr 1fr;","grid-template-rows:1fr;")
    source=source.replace("i<4;i++","i<3;i++").replace("1-4","1-3").replace(">4</kbd>",">3</kbd>")
    source=source.replace("@media(max-width:700px) {","""@media(max-width:700px) {
  #boards:not(.one) {grid-template-columns:1fr;grid-template-rows:repeat(3,minmax(0,1fr))}
  """)
    return source


def save(renderer:Compositor,name:str,scenes:list[Scene],guide:list[list[str]]) -> Row:
    prefix,seed,title,intro=PRESENTATION[name]
    rng=Random(seed)
    rng.shuffle(scenes)
    cards=[]
    mapping={}
    for scene in scenes:
        card,details=render(renderer,scene,rng,prefix)
        assert card["id"] not in mapping
        cards.append(card)
        mapping[card["id"]]=details
    embedded=json.dumps({"legend":guide,"cases":cards},separators=(",",":"))
    html=template().replace("@@TITLE@@",title).replace("@@INTRO@@",intro).replace("@@DATA@@",embedded)
    (ROOT/f"blind-{name}.html").write_text(html)
    print(name,len(scenes),"cases",flush=True)
    return mapping


def main() -> None:
    check_lock()
    a=dataset("primary","A")[1]
    d=dataset("fixed","D")[1]
    e=dataset("primary","E")[1]
    selected,fixed=samples(a)
    cases={"rooms":[ordinary(k) for k in selected],
           "floors":[ordinary((s,l,0)) for s,l in FLOORS],
           "stress":[stress(i,v) for i,v in enumerate(read(DATA/"stress.json.gz"))],
           "inventory":[ordinary(k,"fixed") for k in fixed],
           "interventions":interventions(a,d,e)}
    with software_video():
        renderer=Compositor()
        try:
            guide=legend()
            mapping={name:save(renderer,name,scenes,guide) for name,scenes in cases.items()}
        finally:
            renderer.art.release_textures()
    (REVEAL/"mapping.json").write_text(json.dumps(mapping,indent=2))


if __name__=="__main__":
    main()

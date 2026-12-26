"""Inspect anonymous payloads and exercise the offline viewer with local Firefox."""
from __future__ import annotations

import argparse
from base64 import b64decode
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import browser_check
from check_viewer import EXTRA
from gallery import hover
from galleries import PRESENTATION, scene
from experiment import REVEAL, ROOT, check_lock

ROUTE_TEST="""
  key("p");check(routeMode&&access,"route mode");
  const ends=scene().protected;
  for(const n of [ends[0],ends[ends.length-1]]){
    const canvas=panels[0].canvas, rect=canvas.getBoundingClientRect();
    const point={clientX:rect.left+rect.width/2+(n%scene().w+.5-center[0])*cell,
                 clientY:rect.top+rect.height/2+(Math.floor(n/scene().w)+.5-center[1])*cell};
    canvas.setPointerCapture=()=>{};
    canvas.dispatchEvent(new PointerEvent("pointerdown",point));
    canvas.drag=null;
    canvas.dispatchEvent(new PointerEvent("pointerup",point));
  }
  check(paths.length===2&&paths.every(p=>p.length>=2),"two paths");
  paths.forEach((path,i)=>check(path.every(n=>scene().views[i].clear.includes(n)),"clear paths"));
  key("2");check(paths.length===2,"route follows layout selection");
  key("g");key("p");check(!routeMode&&!paths.length,"route reset");
"""


def inspect() -> dict[str,int]:
    mapping=json.loads((REVEAL/"mapping.json").read_text())
    assert mapping.keys()==PRESENTATION.keys()
    counts:Counter[str]=Counter()
    for name,cases in mapping.items():
        contents=(ROOT/f"blind-{name}.html").read_text()
        script,assets=contents.split('id="assets">',1)
        assert "<!--" not in contents and "http:" not in script and "https:" not in script
        data=json.loads(assets.split("</script>",1)[0])
        assert set(data)=={"legend","cases"} and len(data["legend"])==14
        assert len(cases)==len(data["cases"]) and set(cases)=={c["id"] for c in data["cases"]}
        for card in data["cases"]:
            assert set(card)=={"id","w","h","views","protected"}
            ref=cases[card["id"]]
            modes=PRESENTATION[name][2]
            assert sorted(ref["order"])==sorted(modes) and len(card["views"])==len(modes)
            source=scene((ref["seed"],ref["level"],ref["room"] or 0),modes,ref["stage"])
            crop=source.bounds()
            assert ref["crop"]==[crop.left,crop.top,crop.width,crop.height]
            assert (crop.width,crop.height)==(card["w"],card["h"])
            def index(p:tuple[int,int]) -> int:
                return (p[1]-crop.top)*crop.width+p[0]-crop.left
            protected=source.floor.approaches|source.floor.landings
            assert card["protected"]==[index(p) for p in sorted(protected) if crop.contains(*p)]
            for mode,view in zip(ref["order"],card["views"]):
                assert set(view)=={"png","info","clear"}
                info={}
                for rid,room in source.rooms[mode].items():
                    info.update({str(index(p)):label for p,label in hover(room,source.floor.analysis.rooms[rid].tiles).items()})
                assert view["info"]==info
                assert view["clear"]==[index(p) for p in sorted(source.floor.walkable)
                                       if crop.contains(*p) and str(index(p)) not in info]
                with Image.open(BytesIO(b64decode(view["png"],validate=True))) as image:
                    assert image.size==(crop.width*32,crop.height*32) and not image.info
                    image.load()
                counts[name]+=1
            if name in ("opportunities","regressions","safeguard"):
                assert len({view["png"] for view in card["views"]})>1
    return dict(counts)


def browser(path:Path) -> None:
    path.mkdir(parents=True,exist_ok=True)
    for name in PRESENTATION:
        two=name=="safeguard"
        probe=browser_check.PROBE.replace("  show(@@INDEX@@);",EXTRA+"  show(@@INDEX@@);")
        extra=""
        if two:
            probe=probe.replace('key("3");check(index===2','key("1");check(index===0')
            probe=probe.replace('panels.length===3&&buttons.length===3','panels.length===2&&buttons.length===2')
            probe=probe.replace("  show(@@INDEX@@);",ROUTE_TEST+"  show(@@INDEX@@);")
            extra='key("p");endpoint(scene().protected[0]);endpoint(scene().protected.at(-1));'
        with patch.object(browser_check,"ROOT",ROOT),patch.object(browser_check,"PROBE",probe):
            browser_check.capture(name,0,"2" if name=="floors" else "g",extra,path/f"{name}.png")
            if name=="floors":
                browser_check.capture(name,2,"g","",path/"all-floors.png")


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    check_lock()
    counts=inspect()
    print("Checked gallery payloads",counts,flush=True)
    browser(args.path.resolve())
    (REVEAL/"gallery-checks.json").write_text(json.dumps({"images":counts,"browser":"Firefox","passed":True},indent=2))


if __name__=="__main__":
    main()

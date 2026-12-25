"""Offline Firefox smoke checks. Copies with test actions live only in /tmp."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parent
PROBE = r"""
<script>
const key = s => window.dispatchEvent(new KeyboardEvent('keydown',{key:s,cancelable:true}));
const check = (v,s) => {if(!v) throw Error(s)};
try {
  const first=scene().id;
  el("next").click();check(current===1,"next");
  key("ArrowLeft");check(scene().id===first,"previous");
  selector.value=String(data.cases.length-1);
  selector.dispatchEvent(new Event("change"));check(current===data.cases.length-1,"selector");
  key("ArrowRight");check(current===0,"wrap");
  key("2");check(solo&&index===1,"inspect");
  key("f");key("+");const scale=cell;
  const view=panels[index].canvas;
  view.drag=[100,100,center[0],center[1]];
  view.dispatchEvent(new PointerEvent("pointermove",{clientX:130,clientY:120}));
  view.drag=null;
  const pan=String(center);
  key("3");check(index===2&&cell===scale&&String(center)===pan,"synchronized viewport");
  key("g");check(!solo&&cell===scale&&String(center)===pan,"compare");
  key("0");check(cell===32,"reset");
  key("t");key("o");check(access&&tiles,"overlays");
  key("t");key("o");check(!access&&!tiles,"overlays off");
  el("help").click();check(el("guide").open&&el("legend").children.length===14,"legend");
  el("close").click();
  note.value="Review check";note.dispatchEvent(new Event("input"));
  pick.value="2";pick.dispatchEvent(new Event("change"));
  key("ArrowRight");key("ArrowLeft");check(note.value==="Review check"&&pick.value==="2","notes");
  check(Object.keys(notes).length===1,"note persistence");
  note.value="";pick.value="";
  show(@@INDEX@@);key("@@KEY@@");key("f");@@EXTRA@@
  const marker=document.createElement("div");
  marker.style.cssText="position:fixed;top:0;left:0;width:6px;height:6px;background:rgb(5,202,137);z-index:100";
  if(el("guide").open){
    marker.style.position="absolute";
    el("guide").append(marker);
  }else document.body.append(marker);
} catch(ex) {
  document.body.textContent="Failed: "+ex.message;
}
</script>
"""


def capture(name:str, index:int, key:str, extra:str, output:Path) -> None:
    text=(ROOT/f"blind-{name}.html").read_text()
    with tempfile.TemporaryDirectory(prefix="composition-firefox-") as temp:
        base=Path(temp)
        profile=base/"profile"
        profile.mkdir()
        path=base/"check.html"
        script=PROBE.replace("@@INDEX@@",str(index)).replace("@@KEY@@",key).replace("@@EXTRA@@",extra)
        path.write_text(text.replace("</body>",script+"</body>"))
        cmd=["env","GSETTINGS_BACKEND=memory",f"XDG_CACHE_HOME={base}/cache",f"XDG_CONFIG_HOME={base}/config",
             "MOZ_CRASHREPORTER_DISABLE=1","firefox","--headless","--no-remote","--profile",str(profile),
             "--window-size","1440,940","--screenshot",str(output),path.as_uri()]
        try:
            subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=False)
        except subprocess.TimeoutExpired:
            # The screenshot is written before shutdown. Verify its content.
            pass
        with Image.open(output) as shot:
            check=shot.convert("RGB")
            assert any(color==(5,202,137) for _,color in check.getcolors(1440*940) or []), name
            assert shot.size==(1440,940)
        print(name,"navigation, overlays, notes and viewport checks passed",flush=True)


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    path=parser.parse_args().path.resolve()
    path.mkdir(parents=True,exist_ok=True)
    mapping=json.loads((ROOT/"reveal"/"mapping.json").read_text())
    capture("inventory",len(mapping["inventory"])-1,"g","",path/"inventory.png")
    stress=next(i for i,row in enumerate(mapping["stress"].values()) if row["stress"]=="Pillar")
    capture("stress",stress,"g","",path/"stress.png")
    capture("floors",1,"3","key('o');",path/"floor-detail.png")
    capture("rooms",0,"g","el('help').click();",path/"legend.png")


if __name__=="__main__":
    main()

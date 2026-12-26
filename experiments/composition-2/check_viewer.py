"""Exercise the three-layout viewer in a local Firefox session."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from unittest.mock import patch

import browser_check
from study import ROOT, REVEAL

EXTRA = """
  check(panels.length===3&&buttons.length===3,"three panels");
  let saved=false;
  const download=HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click=function(){
    saved=this.download.endsWith(".json")&&this.href.startsWith("blob:");
  };
  el("export").click();check(saved,"export");
  HTMLAnchorElement.prototype.click=download;
  const card=data.cases.findIndex(s=>Object.keys(s.views[0].info).length>0);
  show(card);key("1");key("f");
  const target=Number(Object.keys(scene().views[0].info)[0]);
  const box=panels[0].canvas.getBoundingClientRect();
  const x=box.left+box.width/2+(target%scene().w+.5-center[0])*cell;
  const y=box.top+box.height/2+(Math.floor(target/scene().w)+.5-center[1])*cell;
  panels[0].canvas.dispatchEvent(new PointerEvent("pointermove",{clientX:x,clientY:y}));
  check(el("hover").textContent.includes(scene().views[0].info[target]),"hover");
"""


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    output=args.path.resolve()
    output.mkdir(parents=True,exist_ok=True)
    mapping=json.loads((REVEAL/"mapping.json").read_text())
    script=browser_check.PROBE.replace("  show(@@INDEX@@);",EXTRA+"  show(@@INDEX@@);")
    with patch.object(browser_check,"ROOT",ROOT),patch.object(browser_check,"PROBE",script):
        for name,entries in mapping.items():
            index=0
            if name=="stress":
                index=next(i for i,r in enumerate(entries.values()) if r["stress"]=="Pillar")
            if name=="rooms":
                index=next(i for i,r in enumerate(entries.values()) if r["crop"][2]>=9)
            key="2" if name=="floors" else "g"
            browser_check.capture(name,index,key,"",output/f"{name}.png")
        browser_check.capture("floors",1,"g","",output/"floor-grid.png")
        browser_check.capture("rooms",0,"g","el('help').click();",output/"legend.png")


if __name__=="__main__":
    main()

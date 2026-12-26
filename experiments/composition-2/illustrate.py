"""Reconstruct selected before-and-after views and their complete move records."""
from __future__ import annotations

from base64 import b64decode
from dataclasses import replace
from io import BytesIO
import json
from random import Random

from PIL import Image, ImageDraw, ImageFont

from furnishing.catalogue import RoomCatalogue
from gallery import Compositor, Scene
from layout import unpack_items
from measure import read
from review import ordinary, render, stress
from sdl_support import software_video
from selective import acquire, reflow
from study import DATA, MODES, REVEAL, Key, check_lock

TITLE=ImageFont.truetype("DejaVuSans-Bold.ttf",20)
FONT=ImageFont.truetype("DejaVuSans.ttf",16)


def show(renderer:Compositor,scene:Scene,title:str,name:str) -> None:
    rid=scene.rid
    assert rid
    before=scene.rooms["A"][rid]
    if "stress" in scene.reference:
        cat=RoomCatalogue(scene.floor,scene.floor.analysis.rooms[rid])
    else:
        original,cat=acquire(scene.floor,rid,before.intended,before.seed)
        assert original==before
    after,work=reflow(before,cat,observe=True)
    assert after==scene.rooms["E"][rid]
    states=[before]+[replace(before,placements=unpack_items(rid,move["items"])) for move in work.moves]
    captions=["A · Production"]+[f"E · Move {i+1} · Group {m['id']}" for i,m in enumerate(work.moves)]
    if not work.moves:
        states.append(after)
        captions.append("E · Retained")
    states.append(scene.rooms["D"][rid])
    captions.append("D · Full pass on A")
    # These diagnostics use the same artwork and crop as the anonymous cases.
    pictures=[]
    for start in range(0,len(states),3):
        segment=states[start:start+3]
        slots={m:{rid:segment[min(i,len(segment)-1)]} for i,m in enumerate(MODES)}
        card,ref=render(renderer,replace(scene,rooms=slots),Random(13),"X")
        for m in MODES[:len(segment)]:
            view=card["views"][ref["order"].index(m)]
            pictures.append(Image.open(BytesIO(b64decode(view["png"]))).convert("RGB"))
    width,height=pictures[0].size
    sheet=Image.new("RGB",(len(pictures)*(width+18)+18,height+103),"#161d25")
    draw=ImageDraw.Draw(sheet)
    draw.text((18,12),title,font=TITLE,fill="#f6da9a")
    for i,(picture,label) in enumerate(zip(pictures,captions)):
        x=18+i*(width+18)
        draw.text((x,52),label,font=FONT,fill="#ecf0ed")
        sheet.paste(picture,(x,82))
    sheet.save(REVEAL/f"{name}.png")
    (REVEAL/f"{name}.json").write_text(json.dumps({
        "source":scene.reference,"flags":work.flags,"visited":work.visited,"veto":work.veto,
        "moves":work.moves},indent=2))


def main() -> None:
    check_lock()
    with software_video():
        renderer=Compositor()
        try:
            cases=read(DATA/"stress.json.gz")
            show(renderer,stress(20,cases[20]),"Competing dining sets","dining")
            for key,name in (((131,6,24),"tables"),((20261220,4,28),"bottleneck"),((53,8,3),"retained")):
                show(renderer,ordinary(key,"fixed"),"Seed %s  /  Floor %s  /  Room %s"%key,name)
        finally:
            renderer.art.release_textures()


if __name__=="__main__":
    main()

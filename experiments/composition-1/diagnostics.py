"""Reconstruct selected acquisitions and moves with the original game artwork."""
from __future__ import annotations

import base64
from dataclasses import replace
from io import BytesIO
import json
from random import Random
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from gallery import Compositor, Scene, ordinary, TILE
from layout import MODES, generate, unpack_items
from measure import ROOT
from sdl_support import software_video

REVEAL = ROOT/"reveal"
FONT = ImageFont.truetype("DejaVuSans.ttf",15)
BOLD = ImageFont.truetype("DejaVuSans-Bold.ttf",19)
COLORS = ("#40e6c3","#ffd165","#ff917f","#a0c9ff","#d6a8ff")


def snapshot(renderer:Compositor, scene:Scene, room_id:int, mode:str, step:dict[str,Any]) -> Image.Image:
    original=scene.rooms[mode][room_id]
    items=unpack_items(room_id,step["items"])
    ids={p.offering.id for p in items}
    group=tuple(a for a in original.assemblies if set(a.members) <= ids)
    room=replace(original,placements=items,assemblies=group)
    # Use the same actual renderer and crop as the galleries.
    single=replace(scene,rooms={m:{room_id:room} for m in MODES})
    card,_=renderer.render(single,Random(0),"X")
    image=Image.open(BytesIO(base64.b64decode(card["views"][0]["png"]))).convert("RGB")
    if "zones" in step:
        view=scene.bounds()
        draw=ImageDraw.Draw(image,"RGBA")
        for i,(ident,points) in enumerate(step["zones"].items()):
            color=COLORS[i%len(COLORS)]
            cells={tuple(p) for p in points}
            for x,y in cells:
                u,v=(x-view.left)*TILE,(y-view.top)*TILE
                draw.rectangle((u,v,u+TILE-1,v+TILE-1),fill=color+"25")
                for a,b,dx,dy in ((0,0,-1,0),(0,0,0,-1),(1,0,1,0),(0,1,0,1)):
                    if (x+dx,y+dy) not in cells:
                        cutx,cuty=u+a*TILE,v+b*TILE
                        draw.line((cutx,cuty,cutx+abs(dy)*TILE,cuty+abs(dx)*TILE),fill=color,width=3)
            item=next(p for p in items if str(p.offering.id)==ident)
            x,y=item.site.position
            u,v=(x-view.left)*TILE,(y-view.top)*TILE
            draw.rectangle((u,v,u+20,v+20),fill="#111923")
            draw.text((u+10,v+10),ident,font=FONT,fill=color,anchor="mm")
    return image


def timeline(renderer:Compositor, key:tuple[int,int,int], mode:str, output:str) -> None:
    scene=ordinary(key)
    rid=key[2]
    expected=scene.rooms[mode][rid]
    room,work=generate(scene.floor,rid,expected.intended,expected.seed,mode,observe=True)
    assert room==expected
    steps=work.trace
    (REVEAL/f"{output}.json").write_text(json.dumps({"room":key,"mode":mode,"steps":steps},indent=1))
    moves=[i for i,s in enumerate(steps) if "gain" in s]
    first=moves[0] if moves else len(steps)
    checkpoints=sorted({0,first//2,first-1,*moves})
    view=scene.bounds()
    w,h=view.width*TILE,view.height*TILE
    cols=3 if len(checkpoints)>4 else 2
    rows=(len(checkpoints)+cols-1)//cols
    page=Image.new("RGB",(cols*(w+20)+20,rows*(h+54)+82),"#151b22")
    draw=ImageDraw.Draw(page)
    title=f"{mode}   ·   Seed {key[0]}   /   Floor {key[1]}   /   Room {rid}"
    draw.text((20,15),title,fill="#f0dbab",font=BOLD)
    caption="Territories at the time of each move" if mode=="C" else "The same possessions before and after relocation"
    draw.text((20,44),caption,font=FONT,fill="#c3cbd2")
    for j,index in enumerate(checkpoints):
        step=steps[index]
        x,y=20+j%cols*(w+20),82+j//cols*(h+54)
        label=(f"Acquisition {index+1}   ·   {step['step']}" if index<first
               else f"Move {index-first+1}   ·   Object {step['step'].split()[-1]}")
        page.paste(snapshot(renderer,scene,rid,mode,step),(x,y+27))
        draw.text((x,y),label,fill="#f3efe7",font=FONT)
    page.save(REVEAL/f"{output}.png")


def main() -> None:
    with software_video():
        renderer=Compositor()
        try:
            timeline(renderer,(42,8,8),"D","reflow")
            timeline(renderer,(6,6,8),"C","subdivision")
        finally:
            renderer.art.release_textures()


if __name__=="__main__":
    main()

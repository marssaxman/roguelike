"""Reveal-only illustrations from the saved generation records."""
from __future__ import annotations

from base64 import b64decode
from io import BytesIO
from random import Random
from statistics import median
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

from analysis2 import summary
from experiment import MODES, REVEAL, Key, check_lock, dataset
from galleries import scene
from gallery import Compositor
from sdl_support import software_video
import review

EXAMPLES: dict[str,tuple[Key,tuple[str,...]]]={
    "library": ((42,2,10),("E","D","F")),
    "dining": ((83,5,11),("E","F")),
    "desk": ((131,4,4),("E","D","F")),
    "detour": ((20261220,4,28),("A","F","F+")),
    "tradeoff": ((20261220,2,30),("A","F","F+")),
    "bottleneck": ((6,4,21),("A","F+")),
}
PAPER="#f8f6ef"
INK="#1d303b"
BLUE="#157777"


def font(size:int,bold:bool=False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size)


def examples() -> None:
    with software_video():
        renderer=Compositor()
        try:
            for name,(key,modes) in EXAMPLES.items():
                source=scene(key,modes,"fixed")
                with patch.object(review,"MODES",modes):
                    card,ref=review.render(renderer,source,Random(0),"I")
                w,h=32*card["w"],32*card["h"]
                canvas=Image.new("RGB",((w+12)*len(modes)-12,h+44),PAPER)
                draw=ImageDraw.Draw(canvas)
                for i,mode in enumerate(modes):
                    x=i*(w+12)
                    label="Fixed D" if mode=="D" else mode
                    draw.text((x+10,21),label,font=font(20,True),fill=INK,anchor="lm")
                    png=card["views"][ref["order"].index(mode)]["png"]
                    with Image.open(BytesIO(b64decode(png))) as image:
                        canvas.paste(image,(x,44))
                canvas.save(REVEAL/f"{name}.png")
        finally:
            renderer.art.release_textures()


def chart() -> None:
    canvas=Image.new("RGB",(1160,488),PAPER)
    draw=ImageDraw.Draw(canvas)
    draw.text((28,22),"Ten towers · Generation cost and fixed-inventory outcomes",font=font(27,True),fill=INK)
    draw.text((28,70),"Dots show individual towers. The dark mark is the median.",font=font(17),fill=INK)
    draw.text((28,117),"Tower time (s)",font=font(19,True),fill=INK)
    cols=[(655,"Large contacts","touch"),(830,"Crowded rooms","crowded_open"),(1020,"Excess steps","extra")]
    for x,title,_ in cols:
        draw.text((x,129),title,font=font(16,True),fill=INK,anchor="mm")
    for i in range(6):
        x=94+85*i
        draw.line((x,161,x,422),fill="#c8d0cd")
        draw.text((x,438),str(i),font=font(16),fill=INK,anchor="mt")
    for idx,mode in enumerate(MODES):
        y=188+idx*51
        draw.text((28,y),mode,font=font(20,True),fill=INK,anchor="lm")
        towers,rows=dataset("primary",mode)
        seconds=[t["ns"]/1e9 for t in towers]
        for j,s in enumerate(seconds):
            x=94+s*85
            offset=(j%5-2)*5
            draw.ellipse((x-4,y+offset-4,x+4,y+offset+4),fill=BLUE)
        middle=94+median(seconds)*85
        draw.line((middle,y-19,middle,y+19),fill=INK,width=4)
        if mode=="D":
            rows=dataset("fixed",mode)[1]
        results=summary(rows)
        for x,_,metric in cols:
            draw.text((x,y),f"{results[metric]:,}",font=font(22),fill=INK,anchor="mm")
    canvas.save(REVEAL/"comparison.png")


if __name__=="__main__":
    check_lock()
    examples()
    chart()

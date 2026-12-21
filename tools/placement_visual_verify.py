"""Independent physical replay, blindness checks and local SVG raster audit."""
import ctypes as c
import json
from pathlib import Path
import re
import sys
from typing import Any
from dataclasses import asdict
from collections import Counter
import numpy as np
from numpy.typing import NDArray
from PIL import Image,ImageDraw
from placement_experiment import OUT,read,write
from placement_lab.records import load_records,GeometryCache,placements
from placement_lab.graphics import FLOOR,TILE,map_svg
from furnishing import FurnishedFloor, FurnishedRoom, Kind, RectSite, assess_activities, occupied_tiles
from furnishing.floor import FurnitureAssembly
from furnishing.assemblies import AssemblyKind
from furnishing.geometry import wall_backed, size_of
from furnishing.model import WALL_KINDS
from floor_analysis import SIDES
from maze.basemap import Tile
from furnishing_checks import audit
from verify_furnishing import digest

def raster(svg: str) -> NDArray[np.uint8]:
    """Rasterize with locally installed librsvg/Cairo, as in activity experiment 4."""
    r=c.CDLL('librsvg-2.so.2');ca=c.CDLL('libcairo.so.2');go=c.CDLL('libgobject-2.0.so.0')
    r.rsvg_handle_new_from_data.argtypes=[c.c_char_p,c.c_size_t,c.c_void_p];r.rsvg_handle_new_from_data.restype=c.c_void_p
    r.rsvg_handle_render_cairo.argtypes=[c.c_void_p,c.c_void_p];r.rsvg_handle_render_cairo.restype=c.c_int
    ca.cairo_image_surface_create.argtypes=[c.c_int,c.c_int,c.c_int];ca.cairo_image_surface_create.restype=c.c_void_p
    ca.cairo_create.argtypes=[c.c_void_p];ca.cairo_create.restype=c.c_void_p
    ca.cairo_surface_flush.argtypes=[c.c_void_p]
    ca.cairo_image_surface_get_data.argtypes=[c.c_void_p];ca.cairo_image_surface_get_data.restype=c.POINTER(c.c_uint8)
    ca.cairo_image_surface_get_stride.argtypes=[c.c_void_p];ca.cairo_image_surface_get_stride.restype=c.c_int
    ca.cairo_destroy.argtypes=[c.c_void_p];ca.cairo_surface_destroy.argtypes=[c.c_void_p];go.g_object_unref.argtypes=[c.c_void_p]
    m=re.search(r'width="(\d+)" height="(\d+)"',svg);assert m
    w,h=map(int,m.groups());encoded=svg.encode();handle=r.rsvg_handle_new_from_data(encoded,len(encoded),None);assert handle
    surface=ca.cairo_image_surface_create(0,w,h);ctx=ca.cairo_create(surface)
    assert r.rsvg_handle_render_cairo(handle,ctx)==1
    ca.cairo_surface_flush(surface);stride=ca.cairo_image_surface_get_stride(surface)
    result=np.ctypeslib.as_array(ca.cairo_image_surface_get_data(surface),shape=(h*stride,)).reshape(h,stride)[:,:w*4].reshape(h,w,4).copy()
    ca.cairo_destroy(ctx);ca.cairo_surface_destroy(surface);go.g_object_unref(handle)
    return result

def physical() -> None:
    records=load_records(OUT);cache=GeometryCache();summary=[];total=0
    for (method,seed,level,variant),floor in records.items():
        arch=cache.tower(seed,level)
        rooms={}
        for record in floor['rooms']:
            rid=record['rid']
            items=placements(record);room=arch.floor.analysis.rooms[rid]
            directions={side:(dx,dy) for side,dx,dy in SIDES}
            for item in items:
                site=item.site
                if isinstance(site,RectSite):
                    assert len(site.occupied)==size_of(item.offering)[0]*size_of(item.offering)[1]
                    if wall_backed(site.pose):
                        assert any(run.side==site.pose.back and site.occupied<=frozenset(run.tiles) for run in room.wall_runs)
                else:
                    assert size_of(item.offering)==(1,1)
                    if item.offering.kind is Kind.CHAIR:
                        assert site.working_face==site.position
                    else:
                        assert abs(site.position[0]-site.working_face[0])+abs(site.position[1]-site.working_face[1])==1
                    if item.offering.kind in WALL_KINDS:
                        assert any(site.position in run.tiles and site.working_face==(site.position[0]-directions[run.side][0],site.position[1]-directions[run.side][1]) for run in room.wall_runs)
            groups=tuple(FurnitureAssembly(AssemblyKind(g['kind']),tuple(g['members'])) for g in record['assemblies'])
            result=FurnishedRoom(rid,tuple(record['intended']),record['seed'],tuple(items),groups,record['stop'])
            measured=assess_activities(arch.floor,rid,items)
            assert digest([asdict(result),asdict(measured)])==record['hash']
            rooms[rid]=result
            summary.append({'method':method,'tower':seed,'level':level,'variant':variant,'rid':rid,
                            'accessible_standing_positions':sum(len(u.standing) for u in measured.affordances.uses.values()),
                            'accessible_seated_positions':sum(len(u.seated) for u in measured.affordances.uses.values()),
                            'objects':len(items)})
            total+=1
        audit(FurnishedFloor(arch.floor,rooms))
    write(OUT/'access-audit.json.gz',summary)
    print('Independent serialized physical and affordance replay completed',total,'rooms')

def visual() -> None:
    root=OUT.parent;records=load_records(OUT);cache=GeometryCache()
    mapping=read(OUT/'mapping.json')
    synthetic_records=read(OUT/'synthetic.json.gz')
    tile_checks=0;cards=0
    screenshots=Path('/tmp/placement-render');screenshots.mkdir(exist_ok=True)
    seen: set[str]=set()
    for filename,entries in mapping.items():
        html=(root/filename).read_text()
        ids=re.findall(r'<article class="panel"><h2>([RFSX]-[0-9A-F]{6})</h2>',html)
        assert ids==[entry['id'] for entry in entries]
        assert len(ids)==len(set(ids)) and not seen.intersection(ids);seen.update(ids)
        forbidden=('data-method','data-seed','data-tower','allocation_seed','furnishing_seed','reveal/mapping','"method":','Algorithm A','Algorithm B')
        assert not any(s in html for s in forbidden)
        assert html.count('<section class="pair"')==len(entries)//2
        images: list[tuple[str,Image.Image]]=[]
        for entry in entries:
            if 'shape' in entry:
                arch=cache.shape(entry['shape'])
                room=next(r for r in synthetic_records if r['shape']==entry['shape'] and r['scaled']==entry['scaled'] and r['method']==entry['method'])
                rid=1;items=placements(room)
            else:
                arch=cache.tower(entry['tower'],entry['level'])
                rid=entry['room']
                rec=records[entry['method'],entry['tower'],entry['level'],entry['variant']]
                items=[p for r in rec['rooms'] if rid is None or r['rid']==rid for p in placements(r)]
            svg=map_svg(arch,items,rid,entry['id'])
            assert svg in html
            diagnostic=map_svg(arch,items,rid,entry['id'],diagnostic=True)
            assert diagnostic in html
            image=raster(svg)
            rooms=arch.floor.analysis.rooms if rid is None else {rid:arch.floor.analysis.rooms[rid]}
            interior={p for r in rooms.values() for p in r.tiles}
            openings={o.position for r in rooms.values() for o in r.openings}
            if rid is None:
                visible={(x,y) for x in range(arch.base.shape[0]) for y in range(arch.base.shape[1]) if arch.base.tiles[x,y] is not Tile.VOID}|openings
            else:
                adjacent={(x+dx,y+dy) for x,y in interior for dx in (-1,0,1) for dy in (-1,0,1)}
                walls={p for p in adjacent if 0<=p[0]<arch.base.shape[0] and 0<=p[1]<arch.base.shape[1] and arch.base.tiles[p] is Tile.WALL}
                visible=interior|walls|openings
            left=min(x for x,y in visible)-1;top=min(y for x,y in visible)-1
            occupied={p for item in items for p in occupied_tiles(item.site)}
            floor_color=tuple(reversed(bytes.fromhex(FLOOR[1:])))
            for x,y in interior-arch.floor.landings:
                px=(x-left)*TILE+TILE//2;py=(y-top)*TILE+TILE//2
                color=tuple(image[py,px,:3])
                assert ((x,y) in occupied)!=(color==floor_color),(entry['id'],x,y)
                tile_checks+=1
            cards+=1
            if len(images)<2:
                im=Image.fromarray(image[:,:,[2,1,0]])
                im.thumbnail((760,850))
                images.append((entry['id'],im))
        # Every pair contains one realization of each condition.
        for i in range(0,len(entries),2):
            pair=entries[i:i+2]
            assert {e['method'] for e in pair}=={'A','B'} and len({e['pair'] for e in pair})==1
        canvas=Image.new('RGB',(1560,940),'#f7f5ed');draw=ImageDraw.Draw(canvas)
        for i,(identity,im) in enumerate(images):
            draw.text((20+i*780,15),identity,fill='#293b3c');canvas.paste(im,(20+i*780,45))
        canvas.save(screenshots/filename.replace('.html','.png'))
    ref=(root/'graphical-reference.html').read_text()
    reference_svgs=re.findall(r'<svg\b.*?</svg>',ref,re.S)
    for s in reference_svgs:raster(s)
    write(OUT/'render-verification.json',{'cards':cards,'interior_tiles':tile_checks,'reference_svgs':len(reference_svgs),'blind_mappings':True,'renderer':'librsvg/Cairo'})
    print('Raster and anonymous mapping verification completed',cards,'cards')

if __name__=='__main__':
    physical();visual()

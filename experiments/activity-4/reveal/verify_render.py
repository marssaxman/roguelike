"""Optional local librsvg/Cairo raster audit of all generated physical floors.

Run from the repository root with PYTHONPATH=src venv/bin/python. Requires the
system shared libraries only for this independent verification, not galleries.
"""
import ctypes as c
import re
from pathlib import Path

import numpy as np

from activity_lab.experiment2 import read_record
from activity_lab.graphics4 import FLOOR, TILE, map_svg
from activity_lab.presentation2 import geometry_cache2, geometry_for, placements
from furnishing import occupied_tiles
from maze.basemap import Tile


def raster(svg: str) -> np.ndarray:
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


def main() -> None:
    root=Path('experiments/activity-4/reveal')
    records={**read_record(root/'primary.json.gz')['cases'],**read_record(root/'replication.json.gz')['cases']}
    geoms=geometry_cache2(records);floor_color=tuple(reversed(bytes.fromhex(FLOOR[1:])))
    tiles=0
    for key,record in records.items():
        g=geometry_for(record,geoms);items=placements(record);image=raster(map_svg(g,items))
        visible={(x,y) for x in range(g.base.shape[0]) for y in range(g.base.shape[1]) if g.base.tiles[x,y] is not Tile.VOID}|{o.position for r in g.floor.analysis.rooms.values() for o in r.openings}
        left=min(x for x,y in visible)-1;top=min(y for x,y in visible)-1
        occupied={p for item in items for p in occupied_tiles(item.site)}
        interior={p for room in g.floor.analysis.rooms.values() for p in room.tiles}-g.floor.landings
        for x,y in interior:
            px=(x-left)*TILE+TILE//2;py=(y-top)*TILE+TILE//2
            color=tuple(image[py,px,:3])
            if ((x,y) in occupied)==(color==floor_color):
                raise AssertionError(f'Raster footprint mismatch in {key}, tile {(x,y)}')
            tiles+=1
    print(f'Raster footprint audit passed for {len(records)} floors and {tiles} interior tiles.')

if __name__=='__main__':main()

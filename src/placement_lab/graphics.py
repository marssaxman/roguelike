"""Procedural top-down schematic SVGs. All drawing is constrained to physical tiles."""
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from math import ceil

from placement_lab.cases import Architecture
from furnishing import Kind, Placement, Pose, RectSite, Site, SizedOffering, occupied_tiles
from furnishing.geometry import poses_for, sizes_for
from maze.basemap import Position, Tile

TILE = 40
FLOOR = '#e7e2d6'
WALL = '#536365'
PAPER = '#f7f5ed'
WOOD = '#b3916d'
DARK = '#725840'
LIGHT = '#d7b994'
INK = '#544c43'
FABRIC = '#93a5a4'
CERAMIC = '#e6e5dc'
METAL = '#777c79'


def rect(x: float,y: float,w: float,h: float,fill: str,stroke: str = INK, radius: float = 0., width: float=.035) -> str:
    return f'<rect x="{x:.4g}" y="{y:.4g}" width="{w:.4g}" height="{h:.4g}" rx="{radius:.4g}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def line(x: float,y: float,u: float,v: float,stroke: str=INK,width: float=.035) -> str:
    return f'<path d="M{x:.4g} {y:.4g} L{u:.4g} {v:.4g}" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round"/>'


def circle(x: float,y: float,r: float,fill: str,stroke: str=INK) -> str:
    return f'<circle cx="{x:.4g}" cy="{y:.4g}" r="{r:.4g}" fill="{fill}" stroke="{stroke}" stroke-width=".03"/>'


def text(x: float,y: float,value: str,size: float=.3,fill: str=INK) -> str:
    return f'<text x="{x}" y="{y}" fill="{fill}" font-family="sans-serif" font-size="{size}" text-anchor="middle">{escape(value)}</text>'


@dataclass(frozen=True)
class DrawingPose:
    width: int
    height: int
    rotation: int


def drawing_pose(item: Placement) -> DrawingPose:
    """Canonical north back, south working face. Flexible items retain true extents."""
    site=item.site; kind=item.offering.kind
    pose=site.pose if isinstance(site,RectSite) else Pose()
    w,h=pose.width,pose.height
    if pose.back:
        rotation={'north':0,'east':90,'south':180,'west':270}[pose.back]
    elif kind in (Kind.RANGE,Kind.CUPBOARD,Kind.DESK,Kind.BEDSIDE_STAND,Kind.WASHSTAND,Kind.ARMCHAIR):
        dx=site.working_face[0]-site.position[0]; dy=site.working_face[1]-site.position[1]
        rotation={(0,1):0,(-1,0):90,(0,-1):180,(1,0):270}.get((dx,dy),0)
    elif kind is Kind.BATHTUB and w>h:
        rotation=90
    elif kind is Kind.CHEST and h>w:
        rotation=90
    else:
        rotation=0
    return DrawingPose(h,w,rotation) if rotation in (90,270) else DrawingPose(w,h,rotation)


def furniture(item: Placement,x: float,y: float) -> str:
    kind=item.offering.kind; pose=drawing_pose(item); w,h=pose.width,pose.height
    physical=item.site.pose if isinstance(item.site,RectSite) else Pose()
    # Every occupied tile has a continuous contrasting base. Inset shapes denote actual
    # furniture, while the full rectangle remains visibly occupied (including chairs).
    base=rect(0,0,w,h,'#c3b5a1','none')
    shapes=[rect(.035,.035,w-.07,h-.07,WOOD,INK,.055)]
    if kind is Kind.WORKTABLE:
        shapes += [rect(.09,.09,w-.18,h-.18,LIGHT,DARK,.04),rect(.16,.16,w-.32,h-.32,'#c6a47c',DARK,.025,.024)]
        for k in range(1,ceil(h/.38)):
            yy=k*h/ceil(h/.38)
            shapes.append(line(.17,yy,w-.17,yy,'#af8a65',.018))
        for xx in (.13,w-.13):
            for yy in (.13,h-.13): shapes.append(circle(xx,yy,.045,DARK))
    elif kind is Kind.CHAIR:
        shapes += [rect(.13,.12,.74,.76,DARK,INK,.09),rect(.21,.29,.58,.51,'#d6bc98',DARK,.08),rect(.12,.09,.76,.17,WOOD,INK,.03),line(.18,.74,.18,.87),line(.82,.74,.82,.87)]
    elif kind is Kind.DESK:
        shapes += [rect(.09,.09,.82,.50,LIGHT,DARK,.035),rect(.1,.61,.25,.28,DARK,INK,.025),rect(.65,.61,.25,.28,DARK,INK,.025),rect(.35,.61,.30,.28,'#b9a38c',DARK,.025),line(.14,.69,.30,.69,LIGHT),line(.70,.69,.86,.69,LIGHT)]
    elif kind is Kind.BOOKCASE:
        shapes += [rect(.07,.09,w-.14,.80,DARK,INK,.025)]
        for k in range(w):
            shapes += [rect(k+.11,.16,.78,.62,'#b9a58b',DARK,.015,.02)]
            for i,col in enumerate(('#6b8585','#b6a26a','#897064','#8e9990','#c7b49a')):
                shapes.append(rect(k+.15+i*.145,.20+(i%2)*.08,.115,.49-(i%2)*.08,col,DARK,.015,.018))
            shapes += [rect(k+.07,.78,.88,.11,LIGHT,DARK,.01)]
    elif kind is Kind.CUPBOARD:
        shapes += [rect(.09,.09,.82,.78,LIGHT,DARK,.03),rect(.13,.17,.35,.61,WOOD,DARK,.025),rect(.52,.17,.35,.61,WOOD,DARK,.025),circle(.41,.68,.038,DARK),circle(.59,.68,.038,DARK),line(.10,.88,.90,.88,DARK,.07)]
    elif kind is Kind.RANGE:
        shapes=[rect(.05,.05,.90,.90,'#777d78',INK,.04),rect(.10,.10,.80,.58,'#c8cbc5',INK,.03)]
        for xx in (.29,.71):
            for yy in (.25,.54): shapes += [circle(xx,yy,.132,'#555e5a'),circle(xx,yy,.073,'#adb1a8')]
        shapes += [rect(.12,.71,.76,.19,'#535e5b',INK,.025),circle(.30,.80,.045,CERAMIC),circle(.70,.80,.045,CERAMIC)]
    elif kind is Kind.BED:
        shapes += [rect(.09,.13,w-.18,h-.21,'#f1ede2',DARK,.10),rect(.06,.05,w-.12,.15,DARK,INK,.03)]
        for k in range(w): shapes.append(rect(k+.16,.27,.68,.40,'#fffdf2','#b0aaa0',.12,.022))
        shapes += [rect(.12,.79,w-.24,h-.91,'#a0afb0','#647b7c',.10),rect(.12,.79,w-.24,.20,'#d0d9d4','#647b7c',.035,.022),line(.30,h-.26,w-.30,h-.26,'#758e8e',.03)]
    elif kind is Kind.BEDSIDE_STAND:
        shapes += [rect(.11,.10,.78,.54,LIGHT,DARK,.04),rect(.11,.67,.78,.22,WOOD,DARK,.02),line(.32,.77,.68,.77,DARK,.045)]
    elif kind is Kind.BATHTUB:
        shapes=[rect(.045,.045,w-.09,h-.09,'#aeb9b7',INK,.18),rect(.10,.10,w-.20,h-.20,CERAMIC,'#718b8e',.28),rect(.22,.23,w-.44,h-.48,'#b7c9c8','#849a9a',.22),circle(w/2,h-.37,.055,'#788989'),line(w/2,.10,w/2,.25,METAL,.065)]
    elif kind is Kind.WASHSTAND:
        shapes += [rect(.10,.10,.80,.69,CERAMIC,DARK,.055),rect(.23,.25,.54,.40,'#b5c8c5','#8da29d',.16),circle(.5,.42,.045,METAL),line(.50,.14,.50,.29,METAL,.065),rect(.12,.80,.76,.12,WOOD,DARK,.02)]
    elif kind in (Kind.SETTEE,Kind.ARMCHAIR):
        shapes=[rect(.045,.045,w-.09,h-.09,'#748d8b',INK,.09),rect(.12,.10,w-.24,.24,'#a6b9b5',INK,.075),rect(.08,.29,.15,h-.37,'#9dafab',INK,.06),rect(w-.23,.29,.15,h-.37,'#9dafab',INK,.06)]
        seats=max(1,w)
        sw=(w-.50)/seats
        for i in range(seats): shapes.append(rect(.25+i*sw,.37,sw-.035,h-.48,FABRIC,INK,.07,.025))
    elif kind is Kind.CHEST:
        shapes += [rect(.08,.10,w-.16,h-.20,LIGHT,DARK,.04),line(.13,h*.5,w-.13,h*.5,DARK,.035)]
        for xx in (.18,w-.18): shapes.append(rect(xx-.055,.10,.11,h-.20,DARK,DARK,.015))
        shapes += [rect(w/2-.09,h*.5-.07,.18,.14,'#d5c18a',DARK,.025),line(w/2-.08,.15,w/2+.08,.15,DARK,.05)]
    else: raise ValueError(kind)
    # Canonical rotation must fit the exact physical bounding rectangle.
    translation={0:(0,0),90:(h,0),180:(w,h),270:(0,w)}[pose.rotation]
    label=f'{kind.value.title()} · {physical.width}×{physical.height} tiles'
    return f'<g class="furniture" transform="translate({x} {y})" data-kind="{escape(kind.value)}" data-width="{physical.width}" data-height="{physical.height}"><title>{escape(label)}</title><g transform="translate({translation[0]} {translation[1]}) rotate({pose.rotation})">{base}{"".join(shapes)}</g></g>'


def opening(x: float,y: float,side: str,kind: str) -> str:
    # No hinge is specified in the model. Use a centered leaf symbol and jambs,
    # avoiding invented swing direction or clearance.
    rotate=90 if side in ('east','west') else 0
    jambs=rect(0,.33,.12,.34,WALL,WALL)+rect(.88,.33,.12,.34,WALL,WALL)
    mark=rect(.14,.39,.72,.22,'#b78a62',DARK,.025)+line(.22,.50,.78,.50,DARK,.035) if kind!='passage' else line(.16,.50,.84,.50,'#9ba8a4',.035)
    return f'<g transform="translate({x} {y})"><title>{escape(kind.title())}</title>{rect(0,0,1,1,FLOOR,"none")}<g transform="rotate({rotate} .5 .5)">{jambs}{mark}</g></g>'


def stair(x: float,y: float,up: bool) -> str:
    label='Upward stairs' if up else 'Arrival'
    lines=''.join(line(.13,.18+i*.13,.87,.18+i*.13,'#798e8a',.04) for i in range(5))
    arrow='<path d="M .5 .78 V .15 M .31 .34 L .5 .15 L .69 .34" fill="none" stroke="#365e5e" stroke-width=".065"/>' if up else '<path d="M .2 .5 H .8 M .62 .31 L .8 .5 L .62 .69" fill="none" stroke="#365e5e" stroke-width=".065"/>'
    return f'<g transform="translate({x} {y})"><title>{label}</title>{rect(.05,.05,.90,.90,"#d0dbd5","#698380",.06)}{lines if up else ""}{arrow}{text(.5,.95,"U" if up else "A",.22,"#365e5e")}</g>'


@dataclass(frozen=True)
class MapBounds:
    left: int
    top: int
    width: int
    height: int


def svg_start(w: int,h: int,label: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" class="plan" role="img" aria-label="{escape(label)}" width="{w*TILE}" height="{h*TILE}" viewBox="0 0 {w} {h}">{rect(0,0,w,h,PAPER,"none")}'


def map_svg(geometry: Architecture, items: Sequence[Placement], room: int|None=None, label: str='Furnished plan',
            overlay: dict[int,tuple[str,str]]|None=None, diagnostic: bool=False) -> str:
    analysis=geometry.floor.analysis; rooms=analysis.rooms if room is None else {room:analysis.rooms[room]}
    owners={p:rid for rid,r in rooms.items() for p in r.tiles}
    openings={o.position:o for r in rooms.values() for o in r.openings}
    if room is None:
        visible={(x,y) for x in range(geometry.base.shape[0]) for y in range(geometry.base.shape[1]) if geometry.base.tiles[x,y] is not Tile.VOID}|set(openings)
    else:
        adjacent={(x+dx,y+dy) for x,y in owners for dx in (-1,0,1) for dy in (-1,0,1)}
        walls={p for p in adjacent if 0<=p[0]<geometry.base.shape[0] and 0<=p[1]<geometry.base.shape[1] and geometry.base.tiles[p] is Tile.WALL}
        visible=set(owners)|walls|set(openings)
    left=min(x for x,y in visible)-1; top=min(y for x,y in visible)-1
    w=max(x for x,y in visible)-left+2; h=max(y for x,y in visible)-top+2
    parts=[svg_start(w,h,label)]
    # Combine one-color tile rectangles as paths to keep each floor compact.
    for tiles,fill in ((visible-set(owners)-set(openings),WALL),(set(owners),FLOOR)):
        path=''.join(f'M{x-left} {y-top}h1v1h-1z' for x,y in sorted(tiles))
        parts.append(f'<path d="{path}" fill="{fill}"/>')
    if overlay:
        for rid,(shade,name) in overlay.items():
            if rid not in rooms: continue
            path=''.join(f'M{x-left} {y-top}h1v1h-1z' for x,y in sorted(rooms[rid].tiles))
            parts.append(f'<path d="{path}" fill="{escape(shade)}" opacity=".55"><title>{escape(name)}</title></path>')
    path=''.join(f'M{x-left} {y-top}h1v1h-1z' for x,y in sorted(owners))
    parts.append(f'<path class="tile-grid" d="{path}" stroke="#9caaa4" stroke-opacity=".5" stroke-width=".018" fill="none"/>')
    for (x,y),o in sorted(openings.items()): parts.append(opening(x-left,y-top,o.side,o.kind))
    for point,up in ((analysis.arrival,False),(analysis.destination,True)):
        if point is not None and point in owners: parts.append(stair(point[0]-left,point[1]-top,up))
    for item in items:
        if item.site.room_id not in rooms: continue
        if not occupied_tiles(item.site)<=rooms[item.site.room_id].tiles: raise AssertionError('Furniture outside room')
        x,y=item.site.position; parts.append(symbol_furniture(item,x-left,y-top) if diagnostic else furniture(item,x-left,y-top))
    if overlay:
        for rid,(_,name) in overlay.items():
            if rid not in rooms: continue
            x,y=min(rooms[rid].tiles,key=lambda p:(p[1],p[0])); parts.append(text(x-left+.5,y-top+.43,name,.24))
    return ''.join(parts)+'</svg>'


def reference_items(kind: Kind) -> list[Placement]:
    result=[]
    sizes=sizes_for(kind)
    for size in sizes:
        offering=SizedOffering(0,kind,size)
        for pose in poses_for(offering):
            if size==(1,1) and kind not in (Kind.WORKTABLE,Kind.CHEST,Kind.CHAIR,Kind.BOOKCASE):
                for face in ((0,1),(-1,0),(0,-1),(1,0)): result.append(Placement(offering,Site(1,(0,0),face)))
                break
            result.append(Placement(offering,RectSite(1,(0,0),(0,0),pose)))
    return result


def reference_svg(item: Placement) -> str:
    pose=item.site.pose if isinstance(item.site,RectSite) else Pose()
    return svg_start(pose.width+2,pose.height+2,item.offering.kind.value)+furniture(item,1,1)+'</svg>'


def symbol_furniture(item: Placement, x: int, y: int) -> str:
    """Diagnostic footprint and lettering in the same plan coordinates."""
    pose=item.site.pose if isinstance(item.site,RectSite) else Pose()
    labels={Kind.RANGE:"R",Kind.WORKTABLE:"T",Kind.CUPBOARD:"C",Kind.BOOKCASE:"B",
            Kind.DESK:"D",Kind.CHAIR:"h",Kind.BED:"Z",Kind.BEDSIDE_STAND:"N",
            Kind.BATHTUB:"V",Kind.WASHSTAND:"W",Kind.SETTEE:"S",Kind.ARMCHAIR:"a",Kind.CHEST:"X"}
    colors={Kind.RANGE:"#dca46e",Kind.WORKTABLE:"#dfc47e",Kind.CUPBOARD:"#9bbd91",
            Kind.BOOKCASE:"#8baed0",Kind.DESK:"#baa0c9",Kind.CHAIR:"#d5c7b0",
            Kind.BED:"#c9a3ba",Kind.BEDSIDE_STAND:"#c4ab8f",Kind.BATHTUB:"#a0c6c3",
            Kind.WASHSTAND:"#a9c6d7",Kind.SETTEE:"#cfb5a1",Kind.ARMCHAIR:"#cfb5a1",Kind.CHEST:"#c5a075"}
    w,h=pose.width,pose.height
    label=f"{item.offering.kind.value.title()} · {w}×{h} tiles"
    return (f'<g transform="translate({x} {y})"><title>{escape(label)}</title>'
            +rect(0,0,w,h,colors[item.offering.kind],INK,0,.05)
            +text(w/2,h/2+.12,labels[item.offering.kind],.45)
            +(text(w/2,h/2+.38,f"{w}×{h}",.2) if w*h>1 else "")
            +'</g>')

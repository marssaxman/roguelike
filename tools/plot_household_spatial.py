"""Render occupancy and pedestrian traffic on the actual generated floor."""

import argparse
import json
from pathlib import Path
import random
import sys
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import numpy as np
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from household.environment import Scene, generate_scene
from household.motivation import PRIMARY_VARIANTS
from household.spatial import location_grid
from household.viewer import floor_image
from maze.basemap import Tile


def load(directory: Path, seed: int, floor: int, variant: str, scoring: str = "urgency") -> dict[str, Any]:
    data: dict[str, Any] = json.loads((directory/f"seed-{seed}-floor-{floor}-{variant}-{scoring}.json").read_text())
    return data


def raster(scene: Scene, people: list[dict[str, Any]], measure: str) -> NDArray[np.float64]:
    return location_grid(scene.base.shape, (person[measure] for person in people),
                         100 if measure == "occupancy" else 1)


def background(scene: Scene) -> tuple[NDArray[np.uint8], tuple[int,int,int,int]]:
    x,y=np.where(scene.base.tiles != Tile.VOID)
    bounds=(int(x.min())-1,int(x.max())+2,int(y.min())-1,int(y.max())+2)
    return np.asarray(floor_image(scene)), bounds


def panel(ax: Any, scene: Scene, image: NDArray[np.uint8], bounds: tuple[int,int,int,int],
          values: NDArray[np.float64], norm: LogNorm, title: str, *, labels: bool = True) -> Any:
    width,height=scene.base.shape
    ax.imshow(image,extent=(0,width,height,0),interpolation="nearest")
    heat=ax.imshow(np.ma.masked_less_equal(values,0),extent=(0,width,height,0),
                   cmap="inferno",norm=norm,alpha=.78,interpolation="nearest")
    x0,x1,y0,y1=bounds
    ax.set(xlim=(x0,x1),ylim=(y1,y0),title=title)
    ax.set_xticks([])
    ax.set_yticks([])
    if labels:
        for room,positions in scene.environment.room_destinations.items():
            x,y=positions[0]
            ax.text(x+.5,y+.5,str(room),color="white",ha="center",va="center",fontsize=6,
                    bbox={"facecolor":"#171b25","alpha":.65,"edgecolor":"none","pad":.4})
    return heat


def compare_maps(directory: Path, seed: int, floor: int, measure: str) -> None:
    scene=generate_scene(seed,floor)
    image,bounds=background(scene)
    reports=[load(directory,seed,floor,v) for v in PRIMARY_VARIANTS]
    values=[raster(scene,d["experiment4"]["people"],measure) for d in reports]
    norm=LogNorm(vmin=1,vmax=max(float(a.max()) for a in values),clip=True)
    fig,axes=plt.subplots(2,4,figsize=(15,10),layout="constrained")
    for ax,variant,value in zip(axes.flat,PRIMARY_VARIANTS,values):
        heat=panel(ax,scene,image,bounds,value,norm,variant,labels=(floor==8))
    label="Person-movement units (occupancy)" if measure=="occupancy" else "Movement arrivals (traffic)"
    fig.colorbar(heat,ax=axes.ravel().tolist(),shrink=.85,label=label)
    fig.suptitle(f"Seed {seed} · floor {floor} · {measure} · 10,000 movement units\n"
                 "Common logarithmic scale · uncolored tiles have no recorded use")
    fig.savefig(directory/f"seed-{seed}-floor-{floor}-{measure}.png",dpi=150)
    plt.close(fig)


def gallery(directory: Path, blind: bool) -> None:
    scene=generate_scene(42,8)
    image,bounds=background(scene)
    people=load(directory,42,8,"personalities")["experiment4"]["people"]
    if blind:
        random.Random(404).shuffle(people)
    labels=[f"Resident {i+1}" if blind else p["name"] for i,p in enumerate(people)]
    arrays={m:[raster(scene,[p],m) for p in people] for m in ("occupancy","traffic")}
    norms={m:LogNorm(vmin=1,vmax=max(float(a.max()) for a in values),clip=True)
           for m,values in arrays.items()}
    fig=plt.figure(figsize=(15,13),layout="constrained")
    grid=fig.add_gridspec(3,5,width_ratios=[1,1,1,1,.06])
    bars=grid[:,4].subgridspec(2,1,hspace=.35)
    heat_maps={}
    for i,label in enumerate(labels):
        row,col=divmod(i,2)
        for j,measure in enumerate(("occupancy","traffic")):
            ax=fig.add_subplot(grid[row,col*2+j])
            heat_maps[measure]=panel(ax,scene,image,bounds,arrays[measure][i],norms[measure],f"{label} · {measure}")
    for j,measure in enumerate(("occupancy","traffic")):
        fig.colorbar(heat_maps[measure],cax=fig.add_subplot(bars[j]),
                     label="Person-movement units" if measure=="occupancy" else "Movement arrivals")
    fig.suptitle("Individual spatial patterns · seed 42 floor 8 · 10,000 movement units"
                 + (" · blind comparison" if blind else " · personalities"))
    fig.savefig(directory/f"personalities-gallery{'-blind' if blind else ''}.png",dpi=145)
    plt.close(fig)
    if blind:
        (directory/"blind-gallery-key.json").write_text(json.dumps(dict(zip(labels,[p["name"] for p in people])),
                                                                  indent=2)+"\n")


def sensitivity(directory: Path) -> None:
    scene=generate_scene(42,8)
    image,bounds=background(scene)
    variants=("appetites","curiosity-low","curiosity")
    values=[raster(scene,load(directory,42,8,v)["experiment4"]["people"],"traffic") for v in variants]
    norm=LogNorm(vmin=1,vmax=max(float(a.max()) for a in values),clip=True)
    fig,axes=plt.subplots(1,3,figsize=(12,5.4),layout="constrained")
    for ax,v,title in zip(axes,values,("Curiosity 0","Curiosity .21","Curiosity .42")):
        heat=panel(ax,scene,image,bounds,v,norm,title)
    fig.colorbar(heat,ax=axes.ravel().tolist(),label="Movement arrivals")
    fig.suptitle("Seed 42 · floor 8 · curiosity strength sensitivity (10,000 units)")
    fig.savefig(directory/"curiosity-sensitivity.png",dpi=150)
    plt.close(fig)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory",type=Path,default=Path("experiments/household-4"))
    parser.add_argument("--seed",type=int)
    parser.add_argument("--floor",type=int)
    parser.add_argument("--measure",choices=("occupancy","traffic"))
    args=parser.parse_args()
    if args.seed is not None or args.floor is not None or args.measure is not None:
        if args.seed is None or args.floor is None or args.measure is None:
            parser.error("--seed, --floor and --measure must be supplied together")
        compare_maps(args.directory,args.seed,args.floor,args.measure)
    else:
        compare_maps(args.directory,42,8,"occupancy")
        compare_maps(args.directory,42,8,"traffic")
        compare_maps(args.directory,78,1,"traffic")
        gallery(args.directory,False)
        gallery(args.directory,True)
        sensitivity(args.directory)


if __name__=="__main__":
    main()

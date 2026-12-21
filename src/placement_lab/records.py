"""Read compact room results and reconstruct display-only physical objects."""
from pathlib import Path
import gzip
import json
from typing import Any
from furnishing import Kind, Placement, SizedOffering, Site, RectSite, Pose, BedPose
from placement_lab.cases import generated, synthetic, Architecture

def read(path: Path) -> Any:
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())

def placements(room: dict[str,Any]) -> list[Placement]:
    result=[]
    for identity,name,size,anchor,face,pose in room['placements']:
        kind=Kind(name)
        offering=SizedOffering(identity,kind,tuple(size))
        site: Site
        if pose is not None:
            orientation=(BedPose if kind is Kind.BED else Pose)(*pose)
            site=RectSite(room['rid'],tuple(anchor),tuple(face),orientation)
        else:
            site=Site(room['rid'],tuple(anchor),tuple(face))
        result.append(Placement(offering,site))
    return result

def load_records(root: Path) -> dict[tuple[str,int,int,int],dict[str,Any]]:
    records={}
    for path in sorted((root/'records').glob('*.json.gz')):
        tower=read(path)
        for floor in tower['floors']:
            records[tower['method'],tower['tower'],floor['level'],tower['variant']]=floor
    return records

class GeometryCache:
    def __init__(self) -> None:
        self.towers: dict[int,dict[int,Architecture]] = {}
        self.synthetic: dict[str,Architecture] = {}

    def tower(self, seed: int, level: int) -> Architecture:
        if seed not in self.towers:
            self.towers[seed]=generated(seed)
        return self.towers[seed][level]

    def shape(self, name: str) -> Architecture:
        if name not in self.synthetic:
            self.synthetic[name]=synthetic(name)
        return self.synthetic[name]

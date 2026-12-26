"""Separate call-level instrumentation for production catalogue reuse."""
from __future__ import annotations

from collections import Counter
import sys
from time import perf_counter_ns
from types import FrameType
from typing import Any

from cases import scaling
from furnishing.assessment import assess_activities
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RoomAccess
from layout import Catalogue, Pressure
from measure import write
from selective import diagnose, rank
from study import MODES, REVEAL, Row, check_lock, furnish


def profile() -> list[Row]:
    result=[]
    names={RoomCatalogue.compile.__code__:"compile", RoomAccess.inspect.__code__:"inspect",
           assess_activities.__code__:"assessment",diagnose.__code__:"diagnosis",
           rank.__code__:"rank",Catalogue.scores.__code__:"scores",Pressure.value.__code__:"pressure"}
    for case in (scaling()[2],scaling()[-1]):
        _,floor=case.build()
        for mode in MODES:
            work:Counter[str]=Counter()
            starts:dict[int,tuple[str,int]]={}
            def callback(frame:FrameType,event:str,arg:Any) -> None:
                if frame.f_code not in names:
                    return
                if event=="call":
                    name=names[frame.f_code]
                    if name=="compile":
                        local=frame.f_locals
                        if (local["kind"],local["size"]) in local["self"].partitions:
                            work["reuse"]+=1
                            return
                    starts[id(frame)]=(name,perf_counter_ns())
                elif event=="return" and id(frame) in starts:
                    key,start=starts.pop(id(frame))
                    work[key]+=1
                    work[key+"_ns"]+=perf_counter_ns()-start
                    if key=="compile":
                        work["candidates"]+=len(arg.candidates)
            sys.setprofile(callback)
            try:
                room,row=furnish(floor,1,case.demand,case.seed,mode)
            finally:
                sys.setprofile(None)
            result.append(dict(work,case=case.name,mode=mode,objects=len(room.placements),
                               reflow_reuse=row["work"]["hits"] if mode=="E" else 0))
    return result


if __name__=="__main__":
    check_lock()
    write(REVEAL/"profile.json.gz",profile())

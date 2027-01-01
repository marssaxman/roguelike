"""Select a size and placement from a room-local catalogue."""
from collections.abc import Callable
from random import Random

from furnishing.assemblies import ASSEMBLY_PRIMARY, AssemblyKind, OfferingKind, grow_assembly, grow_sleeping
from furnishing.catalogue import RoomCatalogue, lottery
from furnishing.geometry import RoomAccess, SizedOffering, sizes_for
from furnishing.model import Kind, Placement, Site


SIZE_STRENGTH = 1.


def size_weights(kind: Kind, target: float, prestige: float) -> list[float]:
    # Use the whole catalogue before any failed sizes are removed.
    areas = [w*h for w, h in sizes_for(kind)]
    weights = [1/(1+abs(area-target)/target)**2 for area in areas]
    if prestige == .5 or len(areas) == 1:
        return weights
    low, high = min(areas), max(areas)
    strength = SIZE_STRENGTH * (2 * prestige - 1)
    return [weight * 2 ** (strength * (2 * (area-low) / (high-low) - 1))
            for area, weight in zip(areas, weights)]


def acquire(catalogue: RoomCatalogue, offering: OfferingKind, identity: int, demand: float,
            eating: float, rng: Random, checkpoint: Callable[[], None] | None = None, *,
            cabinet_rng: Random | None = None, generosity_prestige: float = .5) -> list[Placement]:
    """Try finite weighted sizes and poses, committing only at the caller."""
    primary = ASSEMBLY_PRIMARY[offering] if isinstance(offering, AssemblyKind) else offering
    free = len(catalogue.room.tiles) - len(catalogue.occupied)
    # One size vote, independent of the number of possible anchors.
    target = max(1., min(free*.22, 1.5+1.2*demand))
    sizes = list(sizes_for(primary))
    weights = size_weights(primary, target, generosity_prestige)
    state: RoomAccess | None = None
    while sizes:
        if checkpoint:
            checkpoint()
        index = lottery(weights, rng)
        size = sizes.pop(index)
        weights.pop(index)
        partition = catalogue.compile(primary, size)
        mask = partition.available
        while mask:
            if checkpoint:
                checkpoint()
            selected = catalogue.sample(primary, partition, mask, rng)
            candidate = partition.candidates[selected]
            if state is None:
                state = RoomAccess(catalogue.floor, catalogue.room, catalogue.placed)
            site = state.inspect(primary, candidate.anchor, candidate.pose)
            if isinstance(site, Site):
                item = Placement(SizedOffering(identity, primary, size), site)
                if not isinstance(offering, AssemblyKind):
                    return [item]
                if offering is AssemblyKind.SLEEPING:
                    return grow_sleeping(catalogue.floor, catalogue.room, catalogue.placed, item,
                                         cabinet_rng or rng, generosity_prestige)
                members = grow_assembly(catalogue.floor, catalogue.room, catalogue.placed, item, eating, rng)
                if members:
                    return members
                # Assembly failure is temporary. The primary itself can
                # still be selected for an independent acquisition.
            else:
                partition.available &= ~(1 << selected)
            mask &= ~(1 << selected)
    return []

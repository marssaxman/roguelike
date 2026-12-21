"""Room-local ordinary circulation, independent of mechanical furnishing access."""

from collections.abc import Set
from dataclasses import dataclass
from functools import cached_property

from floor_analysis import RoomAnalysis
from furnishing.connectivity import RoomBits
from furnishing.model import FurnishingFloor, _walk
from maze.basemap import Position


def endpoints(floor: FurnishingFloor, room: RoomAnalysis) -> frozenset[Position]:
    return (floor.landings | floor.approaches) & room.tiles


@dataclass(frozen=True)
class OrdinaryNetwork:
    endpoints: frozenset[Position]
    clear: frozenset[Position]
    reached: frozenset[Position]
    witness: frozenset[Position]

    @property
    def connected(self) -> bool:
        return self.endpoints.issubset(self.reached)

    @property
    def missing(self) -> frozenset[Position]:
        return self.endpoints - self.reached

    # This mapping and the endpoint masks belong to one immutable clear
    # network. Actual shortest-path witnesses are still computed by BFS.
    @cached_property
    def bits(self) -> RoomBits:
        return RoomBits(self.clear)

    @cached_property
    def root_bit(self) -> int:
        return self.bits.bits.get(min(self.endpoints),0) if self.endpoints else 0

    @cached_property
    def required_mask(self) -> int:
        return self.bits.encode(self.endpoints & self.clear)

    def remaining_mask(self, footprint: Set[Position]) -> int:
        return self.bits.all_mask & ~self.bits.encode(footprint & self.clear)

    def reached_after(self, footprint: Set[Position]) -> frozenset[Position]:
        return self.bits.decode(self.bits.component(self.remaining_mask(footprint),self.root_bit))

    def critical(self, point: Position) -> bool:
        """Would one occupant at a clear tile sever a necessary connection?"""
        if not self.connected or point not in self.reached:
            return False
        if point in self.endpoints:
            return True
        if len(self.endpoints) < 2 or point not in self.witness:
            return False
        remaining = self.bits.all_mask & ~self.bits.bits[point]
        reached = self.bits.component(remaining,self.root_bit,targets=self.required_mask)
        return reached & self.required_mask != self.required_mask


def ordinary_network(required: frozenset[Position], clear: frozenset[Position]) -> OrdinaryNetwork:
    if not required:
        return OrdinaryNetwork(required, clear, frozenset(), frozenset())
    root = min(required)
    reached, previous = _walk(root, clear)
    witness: set[Position] = {root} if root in reached else set()
    for endpoint in sorted(required & reached.keys()):
        point = endpoint
        while point not in witness:
            witness.add(point)
            point = previous[point]
    return OrdinaryNetwork(required, clear, frozenset(reached), frozenset(witness))


@dataclass(frozen=True)
class RoomCirculation:
    """One pre-offering ordinary graph, reusable across sizes and orientations."""

    network: OrdinaryNetwork

    @classmethod
    def prepare(cls, floor: FurnishingFloor, room: RoomAnalysis,
                occupied: Set[Position]) -> "RoomCirculation":
        network = ordinary_network(endpoints(floor, room), room.tiles - occupied)
        return cls(network)

    @property
    def invalid(self) -> frozenset[Position]:
        return self.network.missing

    def missing_after(self, footprint: frozenset[Position],
                      mechanical_reached: Set[Position] | None = None) -> frozenset[Position]:
        required = self.network.endpoints
        if self.invalid:
            return self.invalid
        if required & footprint:
            return required & footprint
        if len(required) <= 1 or not self.network.witness & footprint:
            return frozenset()
        if mechanical_reached is not None:
            return required - mechanical_reached
        network = self.network
        reached = network.bits.component(network.remaining_mask(footprint),network.root_bit,
                                         targets=network.required_mask)
        missing = network.required_mask & ~reached
        return network.bits.decode(missing) if missing else frozenset()

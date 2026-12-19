"""Room-local ordinary circulation, independent of mechanical furnishing access."""

from collections.abc import Set
from dataclasses import dataclass

from floor_analysis import RoomAnalysis
from furnishing_experiment import ExperimentFloor, _walk
from maze.basemap import Position


@dataclass(frozen=True)
class CirculationRules:
    policy: str = "existing"
    lane_reference: bool = True
    in_use: bool = False

    def __post_init__(self) -> None:
        if self.policy not in ("existing", "strict", "adaptive"):
            raise ValueError(f"Unknown circulation policy: {self.policy}")
        if self.in_use and self.policy == "existing":
            raise ValueError("In-use weighting requires ordinary circulation legality.")

    @property
    def required(self) -> bool:
        return self.policy != "existing"


def endpoints(floor: ExperimentFloor, room: RoomAnalysis) -> frozenset[Position]:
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

    def critical(self, point: Position) -> bool:
        """Would one occupant at a clear tile sever a necessary connection?"""
        if not self.connected or point not in self.reached:
            return False
        if point in self.endpoints:
            return True
        if len(self.endpoints) < 2 or point not in self.witness:
            return False
        reached, _ = _walk(min(self.endpoints), self.clear - {point})
        return not self.endpoints.issubset(reached)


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
    strict_lane: frozenset[Position]

    @classmethod
    def prepare(cls, floor: ExperimentFloor, room: RoomAnalysis,
                occupied: Set[Position], rules: CirculationRules) -> "RoomCirculation":
        network = ordinary_network(endpoints(floor, room), room.tiles - occupied)
        lane = frozenset(floor.lane) & room.tiles if rules.policy == "strict" else frozenset()
        return cls(network, lane)

    @property
    def invalid(self) -> frozenset[Position]:
        return self.network.missing | (self.strict_lane - self.network.clear)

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
        reached, _ = _walk(min(required), self.network.clear - footprint)
        return required - reached.keys()

"""Derive independent, repeatable streams from the tower's master seed."""

from argparse import ArgumentTypeError
from dataclasses import dataclass
from enum import IntEnum
from secrets import randbits

from numpy.random import Generator, PCG64, SeedSequence


GENERATOR_REVISION = 10
SEED_BITS = 32
MAX_SEED = (1 << SEED_BITS) - 1


class Stream(IntEnum):
    # These IDs are part of the generator revision. Give new streams new IDs.
    GEOMETRY = 1
    ROOM_PLANNING = 2
    POPULATION = 3
    DECORATION = 4
    SIMULATION = 5
    ACTIVITY_CONCENTRATIONS = 7
    ROOM_FURNISHING = 8
    HOUSEHOLD = 9
    HOUSEHOLD_PROFILE = 10
    HOUSEHOLD_CATS = 11
    SECURITY = 12
    ACTIVITY_ORDER = 310


def choose_seed(seed: int | None) -> int:
    return randbits(SEED_BITS) if seed is None else seed


def nonnegative_int(text: str) -> int:
    number = int(text)
    if number < 0:
        raise ValueError("Expected a nonnegative integer.")
    return number


def _validate_seed(seed: int) -> int:
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(f"Seed must be between 0 and {MAX_SEED}.")
    return seed


def parse_seed(text: str) -> int:
    try:
        return _validate_seed(int(text))
    except ValueError as exc:
        raise ArgumentTypeError(f"Use a decimal seed between 0 and {MAX_SEED}.") from exc


@dataclass(frozen=True)
class GenerationSeeds:
    seed: int
    decoration_variant: int = 0

    def __post_init__(self) -> None:
        _validate_seed(self.seed)
        if self.decoration_variant < 0:
            raise ValueError("Decoration variant must be nonnegative.")

    def label(self) -> str:
        return f"Tower seed {self.seed}"

    def rng(self, stream: Stream, *, floor: int = 0, key: tuple[int, ...] = ()) -> Generator:
        """Start a stream for one pass; an optional key identifies stable substreams.

        Floor zero identifies a run-wide stream. Existing unkeyed streams are unchanged.
        """
        sequence = SeedSequence([stream, floor, self.seed, *key])
        if stream is Stream.DECORATION and self.decoration_variant:
            floor_seed = [int(word) for word in sequence.generate_state(4)]
            sequence = SeedSequence([self.decoration_variant, *floor_seed])
        return Generator(PCG64(sequence))

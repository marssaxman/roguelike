"""Compare complete generated towers to fingerprints from corrected placement-lab."""
import argparse
import gzip
import json
from pathlib import Path
from typing import Any

from benchmark_furnishing import SAMPLE, run, furnish_assigned_room

REFERENCE = Path(__file__).resolve().parents[1] / 'tests/fixtures/furnishing-reference.json'


def verify(results: dict[str, Any]) -> tuple[int, int, int]:
    expected = json.loads(REFERENCE.read_text())
    towers = floors = rooms = 0
    for tower in results['towers']:
        seed = str(tower['seed'])
        reference = expected[seed]
        assert {str(f['level']) for f in tower['floors']} == set(reference), (seed, 'floors')
        towers += 1
        for floor in tower['floors']:
            level = str(floor['level'])
            target = reference[level]
            floors += 1
            for key, value in target.items():
                if key == 'rooms':
                    continue
                assert floor[key] == value, (seed, level, key, value, floor[key])
            actual = floor['room_records']
            assert set(actual) == set(target['rooms']), (seed, level, 'room identities')
            for rid, fingerprint in target['rooms'].items():
                assert actual[rid]['hash'] == fingerprint, (seed, level, rid, fingerprint, actual[rid]['hash'])
                rooms += 1
    return towers, floors, rooms


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=list(SAMPLE), choices=SAMPLE)
    parser.add_argument('--reverse-order', action='store_true')
    parser.add_argument('--benchmark', type=Path, help='Verify previously captured benchmark JSON or JSON.GZ')
    args = parser.parse_args()
    if args.benchmark:
        path = args.benchmark
        payload = gzip.decompress(path.read_bytes()) if path.suffix == '.gz' else path.read_bytes()
        results = json.loads(payload)
    else:
        results = run(furnish_assigned_room, args.seeds, reverse=args.reverse_order)
    towers, floors, rooms = verify(results)
    print(f'Matched corrected reference: {towers} towers, {floors} floors, {rooms} rooms.')

if __name__ == '__main__':
    main()

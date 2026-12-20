# Expanded vocabulary calibration

The original four rows and their repetition coefficients remain intact. Adding four trailing zero intensities to an original vector retains its exact offering order and summation sequence. The expanded vocabulary appends seven physical kinds.

## New offering rows

The numbers are relative positive acquisition demand. Normalize each row to its specified total, using the same calculation as the original rows.

| Activity | Contributions | Row total |
|---|---|---:|
| Sleeping | bed 5, bedside stand 2, cupboard 1, ordinary chair 1, chest 1 | 10 |
| Bathing | bathtub 5, washstand 3, cupboard 1, ordinary chair 1 | 8 |
| Lounging | settee 4, armchair 4, worktable 1, bookcase 1 | 8 |
| Storage | chest 5, cupboard 3, bookcase 2 | 8 |

Row totals are in the existing range of seven to ten. Repetition coefficients for bed, stand, tub, washstand, settee, armchair and chest are respectively 3, 1.5, 5, 3, 2, 1.5 and 1. Existing induced demand and STOP behavior are retained.

Beds prefer a head against a wall by a factor of two; the head is oriented in any cardinal direction. They can be single (1×2) or double (2×3). Their sides and foot supply flexible access positions. A bedside stand is a one-tile object, with a coarse local attraction to the bed (×3), and the bed to the stand (×2). Bathtubs have flexible 1×2 or 1×3 footprints. A washstand is a wall-associated one-tile fixture. A settee is wall-backed with a two- or three-tile usable frontage. Armchairs are blocking one-tile comfortable seats with a canonical working face. A chest is a 1×1 or 1×2 object with flexible access to its perimeter. All reuse the existing size, pose, clearance, affinity and circulation lotteries. No activity compatibility or architectural social preference is introduced.

## Independent measurement

Use the existing ordinary chair-free room network and physical interaction evidence. The original four realized scores and capacities remain as before. The four additional capacities can be measured independently even for a V1 result (accessible cupboards and bookcases already afford storage).

- Sleeping places: an accessible bed offers up to its width in sleeping places, bounded by the number of clear ordinarily reachable side or foot positions.
- Bathing facilities: each accessible tub and each accessible washstand offers one facility, recorded separately. A tub contributes one score unit and a washstand half a unit.
- Comfortable seats: each reachable settee frontage tile offers one seat; an approachable armchair offers one. Ordinary dining and working chairs retain their existing roles.
- Storage facilities: count each accessible chest, cupboard or bookcase once. This is a count of fixtures, without estimating their contents or volume.

Exclude stair landings from these new interaction approaches. Scores use the original saturation convention x/(1+x). The actual physical evidence includes furnishing identity, kind, reachable positions and per-object capacity; no intended activity or acquisition label is used.

## Calibration

A separate set of 64 trials used the cramped, narrow, equal-rectangle and L-shaped development fixtures, each of the four new activities individually at 0.5 and 1.0 intensity, and room seeds 11 and 29. All four activities produced full usable opportunities in at least one trial. The raw calibration record retains unsuccessful acquisitions and incomplete provision as evidence. No matrix coefficient or footprint was tuned against the primary cohort.

The expanded evaluator and the tests are experimental tools. Neither the new objects nor their affordances are integrated into production gameplay.

Reproduce the calibration from the repository root with:

```sh
PYTHONPATH=src venv/bin/python -m activity_lab.vocabulary_calibration
```

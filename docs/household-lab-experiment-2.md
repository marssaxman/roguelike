# Household Lab — experiment 2

*Habituation and diminishing returns · December 2026*

[Experiment 1](household-lab.md) produced a stable household that congregated around a meal and a chair. Needs stayed low, with around 70% of person-time idle. Reading and sleep were rare. This experiment tests whether reducing the satisfaction from recently performed activities changes that equilibrium. All other behavior parameters are inherited unchanged. No activity distribution was chosen as a target.

## Reproduce or watch

```sh
venv/bin/python household_lab.py --seed 42 --floor 8 --config strong
venv/bin/python household_lab.py --headless --seed 42 --floor 8 --population 6 \
    --duration 10000 --config strong --json /tmp/household-2-strong.json
```

Use **H** or the configuration button in the viewer to cycle `baseline`, `moderate`, `strong`, `social`, `strong-short`, `strong-long`. Switching restarts the six identical initial inhabitants on the already-generated floor, with the same camera and selected person. The lab pauses for comparison. Space plays, Right steps, the existing speed controls accelerate, and all original navigation and inspection remain available. The additional inspector displays the selected person's current habituation by activity, the adjusted and unhabituated scores at their last decision, and the best unhabituated alternative from that same set of feasible positions. These scores use the current trial's needs and availability at the time of the decision. They cannot predict an independent baseline trajectory.

Seed 42 floor 8 is the most compact illustration of the differences. At movement unit 500 in the strong run, Ada's unhabituated reading score would be +.309, whereas her adjusted reading score is +.085. She chooses idle (+.100). After recovery and need accumulation her choices change again. [Viewer frame](../experiments/household-2/seed-42-floor-8-strong-at-500.png).

Omitting `--config` retains the original default report and disabled simulation. Explicit `--config baseline` adds the Experiment 2 measurements to the same trajectory. Reproduce the full paired cohort from the repository root:

```sh
for config in baseline moderate strong social; do
    for case in '42 8' '42 10' '78 1'; do
        read -r seed floor <<< "$case"
        venv/bin/python household_lab.py --headless --seed "$seed" --floor "$floor" \
            --population 6 --duration 10000 --config "$config" \
            --json "experiments/household-2/seed-$seed-floor-$floor-$config.json"
    done
done
for config in strong-short strong-long; do
    venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
        --population 6 --duration 10000 --config "$config" \
        --json "experiments/household-2/seed-42-floor-8-$config.json"
done
```

[Comparison CSV](../experiments/household-2/comparison.csv) summarizes all fourteen trials. Rebuild it and verify the paired initial conditions and original baseline fingerprints with `venv/bin/python tools/compare_household_habituation.py`. Each named JSON report in [experiments/household-2](../experiments/household-2/) includes the existing measurements plus the additional activity histories and parameter record. Experiment 1's original JSON reports and document remain intact.

## Model

Each inhabitant tracks one habituation value in [0, 1] for each of Eat, Rest, Sleep, Read and Company, initially zero. Independently for each activity, evolve the proposed exponential law in simulation ticks:

```text
H(t + dt) = 1 - (1 - H(t)) exp(-dt / rise)   while performing the activity
H(t + dt) = H(t) exp(-dt / recovery)         otherwise
E(H) = 1 - strength H
```

Recovery occurs during travel, idle and other activities. A reservation or intended destination does not count as performance. Performing the scheduled Company activity continues to increase its habituation even if the initially chosen companion leaves during the duration. The existing actual-proximity requirement still controls Company relief, and the independent passive proximity relief is unchanged.

Time constants and strengths were selected before the long runs. The previous completion counts suggested ordinary repetitions roughly a hundred to two hundred movement units apart. Actual baseline tracing in this experiment confirmed median start-to-start intervals of 116 units for eating, 210 for resting and 125 for Company on floor 8. An ordinary action step remains 100 ticks. A rise time of 20 movement units makes habituation accumulate substantially within the 9–32-unit activities. Recovery of 200 units leaves appreciable habituation between typical repetitions. Recovery of 50 units and 600 units provide a deliberately wide comparison while holding rise and strength fixed.

| Preset | Eat / Rest / Sleep strength | Read / Company strength | Rise ticks | Recovery ticks |
| --- | ---: | ---: | ---: | ---: |
| baseline | 0 | 0 | 2000 | 20,000 |
| moderate | .50 | .50 | 2000 | 20,000 |
| strong | .95 | .95 | 2000 | 20,000 |
| social | 0 | .95 | 2000 | 20,000 |
| strong-short | .95 | .95 | 2000 | 5000 |
| strong-long | .95 | .95 | 2000 | 60,000 |

In `social`, values are still measured for all five types, but the three zero-strength activities keep their original anticipated and actual relief. In the disabled baseline all habituation is zero.

### Anticipated and actual satisfaction

For a candidate, estimate recovery during its ordinary path length. If `h` is the resulting habituation at arrival and `D` the unchanged duration, the mean effectiveness over the ensuing rise is

```text
mean_E = 1 - strength [1 - (1 - h) (1 - exp(-D / rise)) / (D / rise)]

utility = sum(need[i] × weight[i] × min(need[i], nominal_relief[i] × quality × mean_E))
          − .012 × travel_steps
```

The multiplier is inside the original satisfaction cap. Idle utility stays .10. The original matrix, durations, need growth, weights, route availability, capacity rules and commitment are all unchanged. Stable greedy ties remain the same. Recovery during anticipated travel is a consequence of the habituation mechanism, so a more distant opportunity may recover somewhat more before use. Its original travel penalty remains in effect.

At actual action start, calculate the analytic mean effectiveness for each successive 100-tick block of that activity. Multiply nominal relief by opportunity quality and each block's mean, then convert to the original integer millionths-per-tick rate. Apply the rate to actual need accumulation using the original clamped linear integration and severe-need accounting. This approximates the smoothly declining relief by small constant intervals with the correct continuous average in each block, up to rate rounding. Instantaneous relief varies within a block in the mathematical model, so clamping at the need boundaries may differ slightly from a fully continuous integration. The cumulative pre-clamp relief rounding error is at most half a millionth of a need unit per elapsed tick (at most .0016 across the longest 3200-tick action). The prediction omits rate rounding and further growth, as the original utility does, and assumes the estimated journey and uninterrupted available activity. A delayed journey or departing companion can change realized relief.

Longer activities accumulate more habituation during their very first performance under this common absolute-time rise law. At zero initial habituation the strong preset's mean effectiveness is approximately .82 for Eat, .68 for Rest, .52 for Sleep, .72 for Read and .76 for Company. This duration dependency is part of the chosen hypothesis and deserves review before comparing per-activity rise times. All coefficients in these trials were retained after observation.

The habituation curve is anchored only when the performed activity changes. Reading it at an intermediate tick does not update the anchor. Integer relief-block boundaries are anchored to activity start, independently of other inhabitants' events and viewer frame divisions. Given identical events, need levels and habituation values are identical under subdivisions. Floating time integrals are accumulated as in Experiment 1 and rounded for the report (need means to six decimals, severe ticks to three). Subdivision tests compare exact levels and full rounded fingerprints. The disabled path retains the original fixed-point rates and outcome fingerprint.

## Results

All fourteen long runs use six inhabitants and 1,000,000 ticks (10,000 movement units). The short baseline and strong smoke runs checked execution before launching the predetermined cohort. These three scenes are exactly those used in Experiment 1. Initial population fingerprints and per-room physical/capacity evidence match across configurations for each scene. All three disabled legacy fingerprints match their archived Experiment 1 counterparts exactly. The strong demonstration trial reproduced its full Experiment 2 fingerprint on repetition.

### Movement and distribution

Percentages use total elapsed person-time. Proximity counts any nearby same-room companion even during other activities. The top-room and top-two-room columns count time in the most occupied one or two room interiors, respectively. Distinct rooms per person excludes room ID 0. Room changes count changes in room ownership, including transitions into and out of opening tiles (room 0), so doorway crossings often contribute two changes.

| Seed/floor | Preset | Idle % | Travel % | Proximity % | Top room % | Top two % | Mean distinct rooms/person | Room changes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42/8 | baseline | 72.0 | 1.8 | 98.8 | 99.4 | 99.9 | 2.7 | 26 |
| 42/8 | moderate | 63.7 | 4.0 | 87.7 | 98.2 | 99.8 | 2.7 | 66 |
| 42/8 | strong | 42.2 | 13.7 | 55.0 | 41.1 | 61.8 | 6.0 | 1632 |
| 42/8 | social | 57.0 | 7.3 | 79.6 | 79.5 | 99.5 | 2.8 | 500 |
| 42/8 | strong-short | 61.8 | 4.1 | 88.8 | 98.5 | 99.8 | 2.8 | 54 |
| 42/8 | strong-long | 44.4 | 10.5 | 52.3 | 30.3 | 56.8 | 6.0 | 1232 |
| 42/10 | baseline | 70.0 | 2.2 | 93.5 | 99.9 | 100.0 | 1.8 | 10 |
| 42/10 | moderate | 60.5 | 3.0 | 89.0 | 99.9 | 100.0 | 1.8 | 10 |
| 42/10 | strong | 52.2 | 6.4 | 78.9 | 84.5 | 99.6 | 2.2 | 444 |
| 42/10 | social | 49.3 | 3.2 | 83.3 | 99.9 | 100.0 | 1.8 | 10 |
| 78/1 | baseline | 70.3 | 2.0 | 89.7 | 65.1 | 98.4 | 5.2 | 74 |
| 78/1 | moderate | 61.3 | 2.5 | 89.3 | 50.5 | 98.7 | 6.3 | 94 |
| 78/1 | strong | 48.1 | 12.7 | 50.8 | 27.8 | 47.7 | 16.8 | 2008 |
| 78/1 | social | 61.0 | 5.9 | 72.6 | 57.9 | 94.6 | 8.7 | 674 |

### Activities and temporal diversity

Completed counts distinguish action completion from selection and abandonment. Sequence diversity uses actual activity starts rather than unrealized journeys. Repetitions count equal neighboring starts after ignoring all idle and travel intervals. Effective activity count is `exp(Shannon entropy)` of each person's start frequencies, averaged across the six people. It ranges from one activity when all starts are identical to five for an even distribution. Thus diversity of types and repetition of sequences are separate measures. The CSV and raw reports retain time allocation for each activity as well as counts.

| Seed/floor | Preset | Eat / Rest / Sleep / Read / Company completed | Mean effective types | Consecutive repeats % | Longest same-activity streak |
| --- | --- | --- | ---: | ---: | ---: |
| 42/8 | baseline | 503 / 293 / 1 / 2 / 492 | 2.94 | 2.6 | 2 |
| 42/8 | moderate | 473 / 343 / 1 / 15 / 725 | 2.96 | 10.9 | 3 |
| 42/8 | strong | 404 / 378 / 63 / 464 / 586 | 4.30 | 13.5 | 4 |
| 42/8 | social | 443 / 414 / 1 / 241 / 526 | 3.85 | 10.6 | 4 |
| 42/8 | strong-short | 475 / 379 / 1 / 15 / 758 | 2.97 | 9.5 | 3 |
| 42/8 | strong-long | 696 / 277 / 138 / 306 / 568 | 4.33 | 23.9 | 7 |
| 42/10 | baseline | 483 / 327 / 0 / 0 / 540 | 2.92 | 6.5 | 2 |
| 42/10 | moderate | 484 / 419 / 0 / 0 / 835 | 2.85 | 15.9 | 3 |
| 42/10 | strong | 461 / 329 / 115 / 0 / 922 | 3.23 | 14.6 | 3 |
| 42/10 | social | 517 / 847 / 0 / 0 / 718 | 2.93 | 17.3 | 4 |
| 78/1 | baseline | 561 / 304 / 4 / 3 / 491 | 2.97 | 2.2 | 2 |
| 78/1 | moderate | 561 / 419 / 7 / 2 / 738 | 2.98 | 10.2 | 3 |
| 78/1 | strong | 479 / 289 / 102 / 360 / 446 | 4.49 | 7.5 | 4 |
| 78/1 | social | 530 / 305 / 3 / 271 / 450 | 3.83 | 3.9 | 3 |

### Need costs

Mean magnitudes and severe-person-time percentages are given in hunger, fatigue, boredom, loneliness order. Severe means the magnitude is at least .8. Values round to two decimal places for severe percentages. Individual averages, maxima and unrounded severe durations are in the reports.

| Seed/floor | Preset | Mean H / F / B / L | Severe H / F / B / L (%) |
| --- | --- | --- | --- |
| 42/8 | baseline | .1593 / .1535 / .1899 / .0485 | 0.02 / 0 / 0 / 0 |
| 42/8 | moderate | .1757 / .1889 / .3852 / .0387 | 0.02 / 0 / 0 / 0 |
| 42/8 | strong | .2691 / .5298 / .7145 / .0897 | 0.26 / 6.25 / 31.2 / 0 |
| 42/8 | social | .1963 / .1042 / .6077 / .0616 | 0.01 / 0 / 5.31 / 0 |
| 42/8 | strong-short | .1736 / .2363 / .4104 / .0351 | 0.02 / 0 / 0.03 / 0 |
| 42/8 | strong-long | .6874 / .8710 / .9446 / .2824 | 32.35 / 71.97 / 93.46 / 1.38 |
| 42/10 | baseline | .1620 / .1490 / .1925 / .0480 | 0 / 0 / 0 / 0 |
| 42/10 | moderate | .1627 / .1979 / .4103 / .0311 | 0 / 0 / 0 / 0 |
| 42/10 | strong | .1802 / .2475 / .9668 / .0350 | 0 / 0 / 96.46 / 0 |
| 42/10 | social | .1502 / .0565 / .7818 / .0419 | 0 / 0 / 46.4 / 0 |
| 78/1 | baseline | .1531 / .1410 / .1619 / .0761 | 0.06 / 0 / 0 / 0.05 |
| 78/1 | moderate | .1551 / .2009 / .3674 / .0512 | 0.05 / 0 / 0 / 0.05 |
| 78/1 | strong | .2259 / .4032 / .4145 / .1629 | 0.34 / 0.15 / 3.59 / 0.19 |
| 78/1 | social | .1670 / .1323 / .3904 / .1064 | 0 / 0 / 0.38 / 0.1 |

### Repeat intervals and recovery sensitivity on the demonstration floor

The following are pooled start-to-start intervals in movement units, calculated between successive starts of each given activity for each individual, even when other activities intervened. Values are median / 90th percentile. A dash means no same-type interval was observed. Activity-selection habituation is a different measure, observed when a destination is chosen, before travel recovery. Per-person distributions include count, minimum, median, p90 and maximum.

| Preset | Eat | Rest | Sleep | Read | Company |
| --- | --- | --- | --- | --- | --- |
| baseline | 116 / 137 | 210 / 247 | — | — | 125 / 146 |
| moderate | 122 / 161 | 168 / 213 | — | 1280 / 2322 | 83 / 105 |
| strong | 142 / 229 | 137 / 273 | 528 / 1719 | 89 / 302 | 98 / 160 |
| social | 122 / 194 | 137 / 242 | — | 99 / 524 | 110 / 153 |
| strong-short | 122 / 152 | 154 / 207 | — | 87 / 3317 | 80 / 101 |
| strong-long | 48 / 221 | 167 / 432 | 115 / 982 | 144 / 431 | 93 / 199 |

| Preset | Mean H at selection, Eat / Rest / Sleep / Read / Company |
| --- | --- |
| baseline | 0 / 0 / 0 / 0 / 0 |
| moderate | .312 / .336 / 0 / .099 / .515 |
| strong | .281 / .399 / .164 / .474 / .447 |
| social | .297 / .425 / 0 / .316 / .401 |
| strong-short | .041 / .052 / 0 / .111 / .150 |
| strong-long | .730 / .599 / .554 / .612 / .718 |

The short recovery substantially reduces memory of the previous meal or rest before the next selection. Even fresh activities have internal diminution, explaining why this condition differs from disabled baseline but resembles the moderate condition spatially. The long recovery keeps all the common activities heavily habituated. Although its overall activity diversity is high, eating intervals often shrink dramatically and needs become chronically severe.

## Interpretation

- **The perpetual dinner party is resilient to mild change.** Moderate increases activity time and some travel, but floor 8 still concentrates 98.2% of dwell in the same room and its summit counterpart barely leaves the original room. Strong all-activity habituation substantially disrupts congregation on both floors with bookcases. Floor 8 expands from 2.7 to 6.0 distinct rooms per individual and ground floor from 5.2 to 16.8. The strong summit remains concentrated in two rooms, and there is no reading option anywhere on that floor. Room structure and activity availability continue to matter.
- **Reading and sleeping can emerge through existing affordances.** Strong all-activity trials produced 464 reads and 63 sleeps on floor 8 and 360 reads and 102 sleeps on the ground floor. On the summit, 115 sleeps occurred despite no reading. Selective Read/Company habituation produced considerable reading but almost no change in sleeping. As a consequence, familiar dining/rest nodes remain central and readers shuttle to a small number of alternatives. On floor 8 social still spends 99.5% of person-time in two rooms.
- **More activity types coexist with more consecutive repetitions.** The baseline already alternated efficiently among three types and rarely repeated a type immediately. Habituation raises effective variety in the strong conditions but also increases same-type streaks in every matched trial. At the strongest long-recovery setting, Eat-to-Eat was the most frequent transition (228 pairs). Reduced satisfaction combined with high pressure can make the same disappointing activity attractive repeatedly. Ada began seven successive Company activities at units 8841, 8859, 8919, 8985, 9057, 9135 and 9219, with idle between them. At the last selection her hunger, fatigue and boredom were all 1.0 and Company habituation was .794. There is no imposed schedule and no evidence of exact periodicity. This is an example of a self-sustaining frustrated sequence.
- **The behavior persists beyond the initial transient.** During the last 2000 units of strong floor 8 there were 104 reading starts and 18 sleep starts, compared with 77 and 7 during the first 2000. The baseline's final 2000 units had neither reading nor sleep. Strong ground floor showed the same qualitative persistence. These activities are present in ongoing routines rather than confined to initial exploration.
- **Variety has a real cost.** Strong floor 8 spends 31.2% of person-time severely bored and 6.25% severely fatigued. Strong ground floor fares better, with 3.59% severe boredom. Boredom is extreme on the summit without books (96.46% severe under strong). Selective habituation can still produce nearly half of person-time severely bored there despite unpenalized eating and rest. Strong-long on the demonstration floor has severe hunger 32.35% and fatigue 71.97%, as well as severe boredom 93.46%. More travel and starts under these conditions do not automatically mean more convincing daily life.
- **Recovery matters independently of strength.** Short recovery at .95 strength leaves the original social concentration largely intact. The 200-unit recovery breaks it in varied environments. The 600-unit recovery distributes space more broadly but creates chronic frustration and repeated attempts to relieve needs. There is no universally best preset among these conditions.

The actual-need unhabituated counterfactual chose a different activity (including idle) in 91.3% of strong floor-8 decisions. It differed in 74.3% under moderate, even though that layout remains stationary. This counts each decision, including frequent idle rechecks, and shows that scoring differences alone do not guarantee a different daily pattern. Physical contention increased with circulation. On strong floor 8 there were 66 blocked moves, 29 failed route attempts and 31 abandonments, compared with 2, 1 and 9 in baseline. Twenty-six of those strong abandonments were Company journeys, with the remainder attributed to Eat, Sleep and Read. All trials ended at the requested horizon, with finite bounded needs, distinct final actor positions and complete person-time accounting. The 14 runs took 14.8–98.0 seconds each for the simulation when measured in a four-worker batch (generation excluded). Wall times reflect shared CPU load and are not a controlled performance comparison.

## Evidence and remaining questions

The CSV gives weighted activity time, counts, room concentration, per-person diversity, repetition, pooled interval summaries, mean selection habituation and severe needs for all cases. Each raw JSON retains the complete original metrics, plus an `experiment2` section with strengths, time constants, initial population and ordered compact selection/start traces per inhabitant. Its `selection_columns` gives the order of trace fields (tick, activity, destination, target, four current needs, five habituation values, predicted effectiveness, adjusted utility and baseline utility). `activity_order` names the habituation columns. The legacy `fingerprint` covers the original report schema, preserving exact comparability with Experiment 1. `experiment2_fingerprint` additionally covers the new habituation and history measurements, excluding wall-clock timing.

For subsequent review, the useful questions concern the habituation assumptions themselves. Does the common absolute-time rise disproportionately penalize longer restorative activities? Would an activity-duration-relative rise or a recovery constant between 50 and 200 units preserve useful circulation with less severe boredom? How much does predicting recovery during travel influence the choice to cross rooms? Should habituation accumulate during unsuccessful Company actions? Do individuals ever have compelling, readable routines at intermediate recovery times on floors with fewer affordances? The current results do not establish a preferred coefficient set. No other behavior mechanism has been introduced or selected for implementation.

## Verification and implementation

`src/household/habituation.py` holds the analytic state, time constants and presets. `decision.py` applies the predicted mean before the existing satisfaction cap and retains both scores. `simulation.py` applies the fixed-block rates and records activity starts and selections. `metrics.py` and `report.py` extend measurement without altering the legacy report fingerprint. `viewer.py` and `household_lab.py` provide configuration access and observation. Production game code, floor generation and Experiment 1 artifacts are untouched.

All 133 tests passed with Python warnings treated as errors, including the 18 Household Lab tests (8 new habituation tests and 10 original). Type checking passed on 106 standard source files and the comparison tool. The comparison tool reproduced the retained CSV byte for byte. Tests exercise accumulation, recovery, independent activities, saturation, prediction and actual relief, cap order, passive proximity, arbitrary elapsed-time subdivision, sequence measurement, the archived baseline fingerprint, replay and configuration switching in the SDL software renderer. The viewer frame was visually inspected. The repeated full strong demonstration produced fingerprint `d15fb191e4bcf4feef99f758fa0cd077faec7c3e16c9e9baf6ecfb5e7b7993d8` for the complete expanded report. All three disabled long-run fingerprints matched Experiment 1 exactly. Activity histories grow with activity starts and selections, which is appropriate for these research horizons but worth considering for indefinitely running viewers.

# Household Lab — experiment 3

*Nonlinear urgency and individual behavioral timelines · December 2026*

[Experiment 1](household-lab.md) produced a nearly stationary household with low needs. [Experiment 2](household-lab-experiment-2.md) introduced recurring frustration through habituation, leading to more varied activities and movement. The longer-term [inhabitant design](inhabitants-and-motivations.md) calls for one decision process whose consequences can be learned by watching. Here we ask whether physiological deprivation can acquire greater influence through the shape of discomfort alone.

## Findings

- The finite difference itself has a substantial effect. Under strong habituation, the uniform quadratic control almost eliminates severe physiological need on all three floors. It also considerably reduces severe boredom on the two floors with reading affordances. Differentiated urgency retains much of the benefit, with greater preference for physiological relief at very high need.
- Strong habituation still produces much more circulation and activity variety than disabled habituation on the two varied floors. Both new scoring models concentrate somewhat more time in the most used room than original scoring with strong habituation. All disabled runs retain the stable, largely idle gatherings.
- At 600-unit habituation recovery, differentiated urgency substantially reduces decisions that bypass available effective physiological relief. Severe hunger nevertheless persists, fatigue remains severe for more than half of person-time, and loneliness becomes severe much more often. The longest continuous fatigue episode actually increases.
- The timelines expose why two inhabitants with the same magnitude of need can make radically different choices. They also make the distinction between an attractive prediction, the journey actually taken, and the actual reduction achieved visible.

For the next experiment, retain **uniform / strong** and **urgency / strong** as paired candidates. The results do not establish a universal improvement from differentiated curves. In particular, retain **original / strong-long** and **urgency / strong-long** as stress cases for the habituation mechanism and the balance of relief, growth and elapsed time.

## Reproduce and inspect

All commands run from the repository root with the existing development environment.

```sh
venv/bin/python household_lab.py --seed 42 --floor 8 --config strong --scoring urgency
venv/bin/python household_lab.py --seed 42 --floor 8 --config strong --scoring uniform
venv/bin/python household_lab.py --seed 42 --floor 8 --config strong-long --scoring original
```

**U** or the scoring button cycles `original`, `uniform`, `urgency`. **H** or the habituation button cycles the six existing presets. Switching either restarts the paired population on the existing floor, paused, retaining the selected inhabitant and camera. The inspector shows current need magnitudes, personal weights, weighted marginal discomfort (or weighted need in original mode), habituation, and the actual last decision's per-need benefit contributions, distance penalty and final utility. The unhabituated score uses the selected scoring model on that decision's needs and available opportunities. Use Tab or click a row to select an inhabitant, Space to play, Right to execute one actor event and +/− to adjust speed. Existing floor and seed controls remain available.

To reproduce a headless comparison, including the expanded report:

```sh
venv/bin/python household_lab.py --headless --seed 42 --floor 8 --population 6 \
    --duration 10000 --config strong --scoring urgency --json /tmp/urgency.json
```

Omitting `--scoring` preserves earlier report schemas and behavior. Explicit `--scoring original` adds Experiment 3 measurements to the same trajectory. Every report contains the earlier metrics and fingerprints; the additional section records the selected scoring model and separate Experiment 3 fingerprint.

Reproduce the entire cohort (the report files use the name of both independent parameters):

```sh
mkdir -p experiments/household-3
for config in baseline strong; do
    for case in '42 8' '42 10' '78 1'; do
        read -r seed floor <<< "$case"
        for scoring in original uniform urgency; do
            venv/bin/python household_lab.py --headless --seed "$seed" --floor "$floor" \
                --config "$config" --scoring "$scoring" --population 6 --duration 10000 \
                --json "experiments/household-3/seed-$seed-floor-$floor-$config-$scoring.json"
        done
    done
done
for config in social strong-long; do
    for scoring in original uniform urgency; do
        venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
            --config "$config" --scoring "$scoring" --population 6 --duration 10000 \
            --json "experiments/household-3/seed-42-floor-8-$config-$scoring.json"
    done
done
venv/bin/python tools/compare_household_urgency.py
```

The 18 primary runs cross three scoring models with two existing habituation settings on the same three paired demonstration floors. Three social-only runs on the demonstration floor give a physiological-affordance control and three strong-long runs stress the model. All runs use six inhabitants and 1,000,000 ticks (10,000 movement units). The sample is a controlled set of deterministic cases, with no estimate of variation across all possible floors or sampled personalities.

[Population comparison CSV](../experiments/household-3/comparison.csv) · [Individual comparison CSV](../experiments/household-3/individuals.csv) · [Pooled urgency diagnostics](../experiments/household-3/urgency-aggregates.json) · [Raw reports and plots](../experiments/household-3/)

## Model

Preserve the need magnitude n in [0,1], the growth and satisfaction matrix, the individual weight w, production-derived affordances, navigation, commitment and the event clock. The three selectable scoring strategies differ only in how they turn the existing prediction of relief into benefit. The original contribution to utility is

```text
r = nominal_satisfaction × furnishing_quality × predicted_effectiveness
B_original(n,r,w) = w n min(n,r)
```

The finite-discomfort model uses

```text
B(n,r,w) = w [D(n) − D(max(0,n−r))]
utility = Σ B_i(n_i,r_i,w_i) − .012 × travel_steps
idle utility = .10
D(n) = a n + b n² + c n⁶
D′(n) = a + 2 b n + 6 c n⁵
```

All coefficients are centralized in `src/household/discomfort.py`. The uniform control takes a = c = 0, b = 1 for every need. For partial relief 0 < r < n its contribution is w(2nr − r²), which is (2 − r/n) times the original contribution. For r ≥ n both contributions equal w n². The original decision model therefore gives a smaller reward for partial relief, even though complete relief has precisely the same value in both models. This matters especially with habituation.

The differentiated parameters were fixed before the long runs. Hunger and fatigue have slightly smaller quadratic coefficients than the control, offsetting the sixth-power term at ordinary magnitudes. Loneliness has a shallower, partly linear gradient. Boredom retains a modest quadratic cost. We investigate one differentiated configuration and the mathematical control. A more extreme differentiated configuration would be an additional independent experiment.

| Need | a | b | c | D(1) | D′(1) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hunger | 0 | .80 | 2.00 | 2.80 | 13.60 |
| Fatigue | 0 | .90 | 1.25 | 2.15 | 9.30 |
| Boredom | 0 | .80 | 0 | .80 | 1.60 |
| Loneliness | .25 | .75 | 0 | 1.00 | 1.75 |
| Uniform (all) | 0 | 1.00 | 0 | 1.00 | 2.00 |

Nonnegative coefficients and positive powers make these polynomials continuous, monotonic, finite and nonnegative on the normalized domain, with D(0)=0. Their marginal urgency is distinct from total discomfort. An individual's instantaneous weighted marginal urgency w D′(n) measures the local cost of a small increase or decrease. The actual finite benefit depends on how far the activity is expected to move along the curve. Original utility has no finite-discomfort curve; its coefficient of uncapped relief is w n, used as the pressure display for that model.

![Discomfort, marginal urgency and partial anticipated benefit](../experiments/household-3/discomfort-curves.png)

At n=.5, unweighted total hunger and fatigue discomfort are .231 and .245 versus the uniform .25. At n=.8 they are 1.036 and .904 versus .64. The corresponding partial-relief benefits below illustrate the difference from both the control and original score. The example uses effective relief .25, weight 1 and no travel penalty. For fatigue this is roughly a full-quality rest with .52 predicted effectiveness. Holding effective relief equal across the needs isolates the curve shapes.

| Current need | Original (any) | Uniform (any) | Hunger | Fatigue | Boredom | Loneliness |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| .25 | .063 | .063 | .050 | .057 | .050 | .109 |
| .40 | .100 | .138 | .118 | .129 | .110 | .166 |
| .50 | .125 | .188 | .181 | .188 | .150 | .203 |
| .80 | .200 | .338 | .739 | .597 | .270 | .316 |
| 1.00 | .250 | .438 | 1.994 | 1.421 | .350 | .391 |

With predicted relief .25 at maximum hunger, the original score has .25 gross benefit, yielding a maximum affordable journey of about 12 moves before idle wins. Uniform has .438, allowing about 28 moves; differentiated has 1.994, allowing about 157 moves. These are illustrative single-need comparisons holding effective relief fixed. Actual predicted effectiveness may recover with longer travel, activity effects cover several needs, and other activities also compete. This is a consequential change in the effective scale of travel and idle despite holding the cost constants exactly fixed. During ordinary strong runs many decisions still sit very close to .10. For Edith's non-idle selections under strong, median selected utility is .107 original and .109 urgency, with median travel cost .012 under both. For Ada under strong-long, the same medians are .105 versus .406 and .012 versus .060. The stress-run time allocation reflects this change.

Prediction retains the Experiment 2 mean habituation effectiveness through travel and the subsequent activity, including quality and the cap applied after habituation. As before, the score omits need growth during travel and the activity, passive company, rate rounding, changes in proximity during Company, delays, the opportunity cost of activity duration, and the possibility of interruption. Actual need integration uses the same integer rates and fixed activity-relative relief blocks. Idle, stable greedy ties, opportunity generation, reservations, per-actor sampled weights and rates, and the duration of every action are inherited. There are no physiological emergency rules or compulsory thresholds.

## Measurements

The old report schema, Experiment 2 selection histories and activity starts are retained. The new section adds per-person diagnostics with the following observational definitions.

- The normalized severe threshold remains .8 (800,000 millionths). Episodes count contiguous positive-duration intervals at or above .8, including time at a clamped boundary. Longest duration includes a still-running episode at the requested horizon. Maximum-need time is integrated at exactly 1 for all four needs. The simulation records crossings within constant-rate segments, including habituation block boundaries.
- Each selected non-idle activity has a ten-bin histogram of all four needs at selection time (0–.1, .1–.2, …, .9–1 inclusive at the upper endpoint). Use the existing selection trace for exact distributions, subgroups or quantiles. Every severe H/F decision, including Idle, is counted by selected action. Severe time is also partitioned by actual mode, revealing travel and ongoing commitments that occur between decisions.
- For physiological diagnostic classification only, a substantial predicted reduction is at least .10 of normalized need. Compute gross nominal relief × quality (with or without predicted habituation) minus growth over the activity duration. This diagnostic assumes the need is severe, so .10 of reduction is possible, and ignores travel growth and rounding. It is independent of utility. For each need the decision observes maxima over all physically afforded, available/reachable, and effectively relieving candidates, including positions beyond the best-scoring candidate per activity. Classification precedence is selected effective activity; selected nominally substantial activity diminished below .10 by habituation; no substantial nominal affordance; substantial affordance occupied/reserved or unreachable; feasible nominal affordance diminished by habituation; or effective option lost the comparison. The selected-habituated category can include decisions where a different effective candidate existed. Physical unavailability can be due to location, occupant, reservation or capacity. Original aggregate counts separately record unavailable and unreachable positions. These categories describe decisions, while the severe-mode durations show time already committed to an activity or journey. An abandoned plan can be examined in the events trace.
- The latency metric records the time from onset of a severe episode to the first interval spent performing an activity with nominal net relief ≥ .10 for that need. If already performing it at onset, latency is zero. Missing observations (episode ends or horizon before such an interval) are counted separately. A nominally capable activity can yield little realized relief, especially with strong habituation.
- For completed activities begun while a physiological need was severe, a decrease of less than .10 from actual start to finish is counted as an ineffective completion (including increases). Counts distinguish a nominally capable activity from other activities. The longest consecutive streak counts consecutive completed ineffective activities, ignoring travel or idle, and resets on a completion that starts below severe or reduces the need at least .10. Incomplete final activities do not contribute completions. This is a measure of frustration, including time spent trying to satisfy another need.

Raw tick durations are preserved. All reported units below are ordinary movement units (100 ticks). Histograms and reason counts are per person and pooled in the additional aggregate JSON. The earlier variation metrics include effective types (exponentiated Shannon entropy of starts), repeated neighboring activity starts, start-to-start intervals, room visits and transitions, time allocation, proximity, utilization, blocked moves, failed routes and abandonments.

## Controlled results

### Need severity

Mean magnitude and percentage of person-time severe, in hunger / fatigue / boredom / loneliness order. The last column is the longest continuous severe episode across individuals in movement units (hunger / fatigue). Values near zero may round to zero.

| Seed/floor | Habituation | Scoring | Mean H/F/B/L | Severe H/F/B/L (%) | Longest H/F |
| --- | --- | --- | --- | --- | --- |
| 42/8 | baseline | original | 0.159 / 0.153 / 0.190 / 0.049 | 0.02 / 0.00 / 0.00 / 0.00 | 9.5 / 0.0 |
| 42/8 | baseline | uniform | 0.149 / 0.133 / 0.193 / 0.050 | 0.02 / 0.00 / 0.00 / 0.00 | 9.5 / 0.0 |
| 42/8 | baseline | urgency | 0.168 / 0.154 / 0.187 / 0.047 | 0.00 / 0.00 / 0.02 / 0.00 | 0.0 / 0.0 |
| 42/8 | strong | original | 0.269 / 0.530 / 0.715 / 0.090 | 0.26 / 6.25 / 31.20 / 0.00 | 44.9 / 280.2 |
| 42/8 | strong | uniform | 0.239 / 0.398 / 0.423 / 0.076 | 0.02 / 0.00 / 0.02 / 0.00 | 9.5 / 0.0 |
| 42/8 | strong | urgency | 0.262 / 0.395 / 0.502 / 0.072 | 0.03 / 0.05 / 1.00 / 0.00 | 9.3 / 24.6 |
| 42/8 | social | original | 0.196 / 0.104 / 0.608 / 0.062 | 0.01 / 0.00 / 5.31 / 0.00 | 8.5 / 0.0 |
| 42/8 | social | uniform | 0.164 / 0.070 / 0.406 / 0.051 | 0.02 / 0.00 / 0.02 / 0.00 | 9.5 / 0.0 |
| 42/8 | social | urgency | 0.186 / 0.084 / 0.477 / 0.043 | 0.00 / 0.00 / 0.02 / 0.00 | 0.0 / 0.0 |
| 42/8 | strong-long | original | 0.687 / 0.871 / 0.945 / 0.282 | 32.35 / 71.97 / 93.46 / 1.38 | 541.7 / 1779.0 |
| 42/8 | strong-long | uniform | 0.700 / 0.802 / 0.942 / 0.403 | 31.91 / 58.47 / 93.08 / 10.09 | 282.2 / 2330.6 |
| 42/8 | strong-long | urgency | 0.686 / 0.798 / 0.948 / 0.633 | 32.82 / 56.67 / 93.72 / 44.12 | 690.2 / 3334.5 |
| 42/10 | baseline | original | 0.162 / 0.149 / 0.193 / 0.048 | 0.00 / 0.00 / 0.00 / 0.00 | 0.0 / 0.0 |
| 42/10 | baseline | uniform | 0.154 / 0.128 / 0.195 / 0.050 | 0.00 / 0.00 / 0.00 / 0.00 | 0.0 / 0.0 |
| 42/10 | baseline | urgency | 0.171 / 0.152 / 0.187 / 0.046 | 0.00 / 0.00 / 0.00 / 0.00 | 0.0 / 0.0 |
| 42/10 | strong | original | 0.180 / 0.247 / 0.967 / 0.035 | 0.00 / 0.00 / 96.46 / 0.00 | 0.0 / 0.0 |
| 42/10 | strong | uniform | 0.151 / 0.208 / 0.971 / 0.016 | 0.00 / 0.00 / 95.24 / 0.00 | 0.0 / 0.0 |
| 42/10 | strong | urgency | 0.173 / 0.236 / 0.970 / 0.018 | 0.00 / 0.00 / 95.48 / 0.00 | 0.0 / 0.0 |
| 78/1 | baseline | original | 0.153 / 0.141 / 0.162 / 0.076 | 0.06 / 0.00 / 0.00 / 0.05 | 18.7 / 0.0 |
| 78/1 | baseline | uniform | 0.146 / 0.121 / 0.168 / 0.078 | 0.00 / 0.00 / 0.00 / 0.15 | 2.9 / 0.0 |
| 78/1 | baseline | urgency | 0.161 / 0.145 / 0.151 / 0.070 | 0.00 / 0.00 / 0.00 / 0.15 | 0.0 / 0.0 |
| 78/1 | strong | original | 0.226 / 0.403 / 0.414 / 0.163 | 0.34 / 0.15 / 3.59 / 0.19 | 57.1 / 34.3 |
| 78/1 | strong | uniform | 0.201 / 0.329 / 0.323 / 0.124 | 0.00 / 0.00 / 0.03 / 0.09 | 0.0 / 0.0 |
| 78/1 | strong | urgency | 0.212 / 0.337 / 0.377 / 0.098 | 0.00 / 0.00 / 0.61 / 0.17 | 0.0 / 0.0 |

### Activity and circulation

Percentages use elapsed person-time. Effective types and rooms visited are per-person means; room changes include entry to/from room 0 at openings. Completions are Eat / Rest / Sleep / Read / Company. Repeats count matching consecutive activity starts after ignoring travel and idle. The full CSV retains all mode time shares, proximity, repeat intervals, habituation and contention.

| Seed/floor | Habituation | Scoring | Idle / travel / top room (%) | Effective types / rooms | Room changes | Completed E/R/S/Rd/C | Repeats % |
| --- | --- | --- | --- | --- | ---: | --- | ---: |
| 42/8 | baseline | original | 72.0 / 1.8 / 99.4 | 2.94 / 2.67 | 26 | 503 / 293 / 1 / 2 / 492 | 2.6 |
| 42/8 | baseline | uniform | 70.8 / 1.8 / 99.4 | 2.96 / 2.67 | 26 | 535 / 324 / 1 / 2 / 479 | 1.6 |
| 42/8 | baseline | urgency | 72.0 / 1.8 / 99.8 | 2.94 / 3.00 | 34 | 478 / 302 / 1 / 0 / 496 | 2.7 |
| 42/8 | strong | original | 42.2 / 13.7 / 41.1 | 4.30 / 6.00 | 1632 | 404 / 378 / 63 / 464 / 586 | 13.5 |
| 42/8 | strong | uniform | 38.4 / 12.7 / 60.7 | 4.04 / 5.83 | 1310 | 416 / 572 / 28 / 441 / 646 | 13.0 |
| 42/8 | strong | urgency | 37.3 / 13.6 / 50.4 | 4.09 / 6.00 | 1538 | 393 / 531 / 41 / 438 / 706 | 13.8 |
| 42/8 | social | original | 57.0 / 7.3 / 79.5 | 3.85 / 2.83 | 500 | 443 / 414 / 1 / 241 / 526 | 10.6 |
| 42/8 | social | uniform | 53.1 / 4.7 / 94.2 | 3.37 / 2.83 | 176 | 507 / 656 / 1 / 79 / 642 | 15.5 |
| 42/8 | social | urgency | 53.6 / 5.4 / 91.5 | 3.44 / 3.17 | 250 | 453 / 553 / 1 / 112 / 735 | 16.3 |
| 42/8 | strong-long | original | 44.4 / 10.5 / 30.3 | 4.33 / 6.00 | 1232 | 696 / 277 / 138 / 306 / 568 | 23.9 |
| 42/8 | strong-long | uniform | 6.6 / 22.0 / 26.4 | 4.32 / 7.00 | 2748 | 1042 / 439 / 185 / 557 / 938 | 27.8 |
| 42/8 | strong-long | urgency | 5.0 / 29.4 / 44.7 | 4.00 / 7.67 | 3287 | 1281 / 634 / 158 / 301 / 571 | 16.3 |
| 42/10 | baseline | original | 70.0 / 2.2 / 99.9 | 2.92 / 1.83 | 10 | 483 / 327 / 0 / 0 / 540 | 6.5 |
| 42/10 | baseline | uniform | 68.7 / 2.3 / 99.8 | 2.96 / 2.00 | 14 | 503 / 365 / 1 / 0 / 523 | 3.7 |
| 42/10 | baseline | urgency | 70.0 / 2.2 / 99.7 | 2.95 / 2.00 | 14 | 459 / 328 / 2 / 0 / 546 | 5.5 |
| 42/10 | strong | original | 52.2 / 6.4 / 84.5 | 3.23 / 2.17 | 444 | 461 / 329 / 115 / 0 / 922 | 14.6 |
| 42/10 | strong | uniform | 26.0 / 6.7 / 91.6 | 2.80 / 2.17 | 322 | 531 / 630 / 77 / 0 / 1816 | 26.9 |
| 42/10 | strong | urgency | 34.1 / 6.3 / 91.0 | 2.88 / 2.17 | 340 | 475 / 558 / 83 / 0 / 1560 | 24.4 |
| 78/1 | baseline | original | 70.3 / 2.0 / 65.1 | 2.97 / 5.17 | 74 | 561 / 304 / 4 / 3 / 491 | 2.2 |
| 78/1 | baseline | uniform | 69.2 / 2.0 / 66.1 | 2.96 / 4.00 | 42 | 584 / 350 / 1 / 2 / 475 | 2.3 |
| 78/1 | baseline | urgency | 70.4 / 2.0 / 65.9 | 2.94 / 4.00 | 54 | 534 / 310 / 1 / 2 / 508 | 3.1 |
| 78/1 | strong | original | 48.1 / 12.7 / 27.8 | 4.49 / 16.83 | 2008 | 479 / 289 / 102 / 360 / 446 | 7.5 |
| 78/1 | strong | uniform | 44.3 / 11.0 / 36.1 | 4.36 / 11.83 | 1724 | 498 / 444 / 77 / 358 / 543 | 7.2 |
| 78/1 | strong | urgency | 43.5 / 11.0 / 33.2 | 4.28 / 13.17 | 1656 | 475 / 446 / 76 / 321 / 646 | 8.0 |

### 1. Physiological deprivation and the effect of the control

On floor 8 under strong habituation, severe fatigue falls from 6.25% of person-time (a longest episode of 280.2 units) to no severe fatigue at all under uniform scoring. Differentiated urgency also nearly eliminates it (.05%, longest 24.6 units). On the large ground floor both new models eliminate recorded severe physiological episodes under strong. This is evidence that recovering the benefit of partial relief is sufficient in these environments. Differentiated urgency gives no further improvement in those measures. The small nonzero hunger and fatigue episodes under differentiated strong on floor 8 occur almost entirely in travel or a relieving activity. They include the starting transient and the consequences of committing to a journey.

At strong-long recovery, the uniform model reduces severe fatigue from 72% to 58%, and urgency to 57%. Hunger remains severe around one third of elapsed person-time for all three. Time at the ceiling of hunger decreases from 18.72% to 7.33% (uniform) and 2.50% (urgency). Time at maximum fatigue decreases from 29.78% to 15.80% and 10.02%. The more urgent model often moves inhabitants off the ceiling, but repeated insufficient relief leads to many episodes.

| Floor 8 strong-long | H episodes | H median / p90 wait | H longest | F episodes | F median / p90 wait | F longest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 162 | 66.7 / 307.0 | 541.7 | 118 | 61.3 / 157.0 | 1779.0 |
| Uniform | 293 | 42.2 / 116.6 | 282.2 | 116 | 45.2 / 93.0 | 2330.6 |
| Urgency | 433 | 21.5 / 62.1 | 690.2 | 102 | 31.6 / 75.3 | 3334.5 |

Waits count observed onset-to-nominal-relief intervals, expressed in movement units, with 2/2, 1/1 and 3/3 hunger/fatigue episodes in the respective trials lacking a relieving interval. Shorter waits and a lower ceiling-time percentage coexist with longer continuous severe episodes in urgency. That distinction is why need averages alone are inadequate.

### 2. Circulation and activity diversity

On floor 8 strong, differentiated scoring retains six rooms visited per person and 13.6% travel versus six rooms and 13.7% in original. Effective types fall modestly from 4.30 to 4.09. Uniform has 4.04 effective types and 5.83 rooms. Top-room occupancy is 50.4% in urgency, 60.7% in uniform, 41.1% in original. On the ground floor, both new scoring models use fewer distinct rooms and make fewer room transitions than original strong, but still circulate widely relative to all disabled configurations. With disabled habituation, nearly 70–72% idle time and concentration in familiar rooms remain the norm. Thus creating urgency curves alone does little to disturb the perpetual dinner party.

The summit has no physical reading opportunity. Under strong habituation severe boredom still consumes 95–96% of person-time. Uniform and urgency lead to many more Company activities, 1816 and 1560 completions, respectively, versus 922 before. Consecutive repetitions rise from 14.6% to 26.9% and 24.4%, and room concentration increases. The improved reward for partial boredom relief can produce an active yet frustrated, repetitive social equilibrium.

Physical contention accompanies travel. On floor 8 strong the original, uniform and urgency runs register respectively 31/20/34 abandonments, 66/92/66 blocked moves, and 29/35/21 failed route attempts. Under strong-long the corresponding counts increase from 18/37/16 in original to 83/112/36 in uniform and 80/219/80 in urgency (abandonments / blocked moves / failed routes). The busiest urgency stress trial has both more contact with affordances and more contention. Its longest same-activity streak is three versus seven original and eight uniform. Alternating ineffective activities can still sustain considerable deprivation.

The social-only trial is an instructive control with plentiful effective physiological relief. The two finite-discomfort models lower boredom substantially, but reading completions fall from 241 to 79 or 112 and concentration in the dining room rises to 94.2% or 91.5%. Rest and Company relieve some boredom and become stronger competitors for reading. All three retain negligible severe physiological need. This continues Experiment 2's observation that varying which activities habituate matters greatly.

### 3. Ordinary need tolerance and preventative maintenance

The medians below use all selections (including journeys later abandoned), pooled across six inhabitants on seed 42 floor 8. They are the distribution of the need primarily addressed by each selected activity. Histograms and individual selection traces supply the underlying distributions.

| Habituation | Scoring | Hunger at Eat | Fatigue at Rest | Fatigue at Sleep |
| --- | --- | ---: | ---: | ---: |
| Baseline | Original | .320 | .297 | single observation |
| Baseline | Uniform | .304 | .255 | single observation |
| Baseline | Urgency | .346 | .293 | single observation |
| Strong | Original | .421 | .604 | .688 |
| Strong | Uniform | .396 | .452 | .613 |
| Strong | Urgency | .443 | .461 | .558 |
| Strong-long | Original | .695 | .996 | .896 |
| Strong-long | Uniform | .754 | .902 | .868 |
| Strong-long | Urgency | .800 | .897 | .929 |

The differentiated model tolerates somewhat more ordinary hunger than the uniform control, both disabled and strong, and also more than original under those settings. In the baseline, on all three floors, it initiates fewer meals than either comparator. Fatigue behaves differently. Uniform scoring encourages earlier rests because partial satisfaction is worth more, and urgency mostly restores the original baseline selection levels. With strong habituation, both new models lead to much earlier fatigue interventions than the original. This reflects reduced chronic frustration, combined with a greater score for partial relief. The experiment does not yield generalized tolerance of moderate need or substantially less preventative maintenance. Under the long-recovery stress case the much higher selection magnitudes also reflect accumulated deprivation and scheduling conflicts.

### 4. Sleep versus rest

The curves do not independently favor beds. When fatigue is very high, a larger relief removes much discomfort, but the initial portion of any relief receives the steepest slope. A short rest can therefore have excellent utility, especially with a convenient seat, and sleeping continues to suffer substantial within-action habituation. At zero initial habituation the strong preset's predicted effectiveness is roughly .68 for an 18-unit rest and .52 for a 32-unit sleep. The distance penalty and duration/continued-growth assumptions remain important.

Nearly no sleeping happens without habituation in any trial. With strong on floor 8, Sleep completions change from 63 original to 28 uniform and 41 urgency, while Rest increases from 378 to 572 and 531. Differentiation leads to earlier selection of sleep than either comparator in that floor's strong condition, but the number of sleeps is lower than the original and higher than the uniform control. On the summit and ground floor both new models also perform more rests and fewer sleeps than original strong. In the stress trial, urgency does yield 158 sleeps versus the original 138, but Rest more than doubles from 277 to 634. The improved urgency of fatigue cannot be interpreted as a consistent preference for sleeping.

### 5. Pathologies and individual variation

Strong-long is particularly revealing. In original the long recovery produces idle time of 44.4%; in uniform it collapses to 6.6%, and in urgency to 5.0%. On urgency, 29.4% of all person-time is travel. This increases the time available for some habituation recovery, but also permits need growth during long journeys. The high-scoring actions continue to compete with other urgent needs. The largest repurposed cost is social deprivation: severe loneliness rises from 1.38% of person-time original to 10.09% uniform and 44.12% urgency. Boredom remains severe for more than 93% of person-time. Severe loneliness and time at maximum loneliness (14.61% under urgency) suggest that the heightened physiological gradients and greater travel can produce a starvation of other needs.

The following table shows individual experience at strong-long. Each cell gives severe hunger / fatigue / loneliness percentages; all six remain severely bored for 90–96% of their time.

| Inhabitant | Original H/F/L % | Uniform H/F/L % | Urgency H/F/L % |
| --- | --- | --- | --- |
| Ada | 29.9 / 82.1 / 4.7 | 24.7 / 85.1 / 29.8 | 32.8 / 85.8 / 72.8 |
| Basil | 46.7 / 69.2 / 3.6 | 60.5 / 59.5 / 30.7 | 65.9 / 64.7 / 65.1 |
| Celia | 29.8 / 78.7 / 0.0 | 37.6 / 80.6 / 0.0 | 36.1 / 80.3 / 61.4 |
| Dorian | 35.8 / 84.1 / 0.0 | 36.9 / 85.2 / 0.1 | 56.2 / 84.2 / 61.3 |
| Edith | 22.9 / 52.6 / 0.0 | 9.8 / 2.1 / 0.0 | 1.0 / 11.5 / 2.7 |
| Felix | 28.9 / 65.0 / 0.0 | 22.0 / 38.4 / 0.0 | 4.9 / 13.4 / 1.5 |

Basil has the longest hunger episode (690.2 units) and Dorian the longest fatigue episode (3334.5 units) in urgency. Edith and Felix fare considerably better than the other four on the very same floor. Distinct trajectories reflect differences in the sampled population, opportunities and contention interacting with the model. This experiment cannot isolate the causal effect of each individual's traits from their position and the changing actions of other residents. The raw per-person reports and individual CSV are the point of entry for that analysis.

### 6. Why severe physiological episodes remain

The table gives counts of decisions made while the relevant need is severe, classified using the definitions above. Every column is an outcome count, and different models make different total numbers of decisions.

| Floor 8 strong-long | Need | Effective selected | Habituated selected | No substantial affordance | Occupied/unreachable | Habituated options | Effective option lost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | Hunger | 143 | 18 | 0 | 318 | 21 | 2733 |
| Uniform | Hunger | 328 | 65 | 0 | 75 | 46 | 530 |
| Urgency | Hunger | 192 | 449 | 0 | 5 | 151 | 26 |
| Original | Fatigue | 106 | 226 | 0 | 380 | 3898 | 3321 |
| Uniform | Fatigue | 103 | 309 | 0 | 75 | 1555 | 203 |
| Urgency | Fatigue | 102 | 428 | 0 | 0 | 1180 | 27 |

In original strong-long, a substantial part of the problem is decisions bypassing an effective reachable activity. For fatigue this accounts for 3321 out of 7931 severe decisions, and available but habituated options another 3898. With urgency, 27 out of 1737 fatigue-severe decisions choose another action despite effective options and 1180 face habituated options. Another 428 select a nominally capable activity expected to give less than .10 reduction. This is an important improvement in the selection of physiological opportunities, even as the actual need measurements remain alarming. For hunger, 449 choices of a habituated meal are recorded, and ineffective completions persist. Our hypothetical urgency function cannot replenish the effectiveness of a meal or add a bed. On floor 8 strong-long the longest streak of ineffective completed actions begun while severely fatigued is 51 in original, 50 in uniform and 52 in urgency.

Commitment also matters. In urgency strong-long, the total severe-fatigue person-time includes about 11,413 movement units of travel, 7,460 of eating, 7,167 of resting and 2,689 of sleeping. This helps account for why the change in relative choices yields only a modest reduction in actual fatigue. The diagnostic reports do not assume a better decision was possible throughout these commitments. The absence of a substantial nominal physiological affordance does not occur on this case, but accessibility and capacity affect the choices. On the summit the physical lack of reading prevents one especially effective means of relieving boredom. The finite benefit calculation makes other small sources more attractive and still cannot create sufficient effective total relief.

## Behavioral timelines

The offline trace is a separate optional measurement of one selected resident. It captures the actual integer need levels, net rates, end levels, mode, intended activity, room and position for every integrated constant-rate segment. It records habituation at the segment start, every actual decision (including idle), the ranked alternatives with destination, quality, predicted effectiveness, per-need benefits, travel cost and unhabituated and adjusted utilities, plus starts, completions and abandoned journeys. From the recorded rates the plot can clip the exact linear need trajectory at any time, including zero and maximum crossings. It samples the analytic habituation evolution and the derived marginal urgency. These quantities use the historical weights and curve coefficients. Actual score comparisons come from the decision records.

Each plot has aligned needs, pressure, activity and intended-travel strips, habituation when active, selected and runner-up decision utilities, and room IDs. Black dotted vertical lines in the activity strip indicate abandoned plans. A dashed line at .8 marks severe need; the separate dashed .10 in the decision panel is idle utility. The ledger provides target and room for each ranked alternative. Need and pressure axes use their own scales, so compare axis labels and tick values between models.

To plot, install the optional dependencies in the development environment if needed. The simulation and viewer do not import Matplotlib.

```sh
venv/bin/python -m pip install -r requirements-household-plots.txt
venv/bin/python tools/plot_household_timeline.py --curves \
    --output /tmp/discomfort-curves.png
```

Select a seed, floor, scoring and habituation preset, plus an inhabitant by name. For any desired horizon, replay deterministically, optionally recording a compressed trace (choose `.json.gz` instead of `.json`). The visualizer accepts both formats. Start and end are movement units and may be fractional, within the recorded interval. Leave off `--start` and `--end` for a whole-run overview. The optional `--decisions` flag prints the actual historical decisions and event ledger for the interval, including detailed H/F/B/L score contributions.

```sh
venv/bin/python household_lab.py --headless --seed 42 --floor 8 --population 6 \
    --duration 10000 --config strong --scoring urgency \
    --trace-person Edith --trace /tmp/edith.trace.json.gz
venv/bin/python tools/plot_household_timeline.py --trace /tmp/edith.trace.json.gz \
    --start 500 --end 1000 --output /tmp/edith-500-1000.png --decisions
```

For the four retained traces, replay is optional. They are compressed files around 0.86–1.15 MB each, compared with 3–5 MB of uncompressed data. The normal headless report contains only compact selection/start history and summary measurements. Plot rendering occurs in a separate process and is independent of the simulation. The viewer retains the existing simple inspector. Long-term interactive histories remain a possible viewer feature if the offline workflow proves too cumbersome.

### Case study A — Edith, strong habituation, seed 42 floor 8

Edith has no severe hunger or fatigue under either strong original or urgency, yet the original trajectory spends 66.17% of her time severely bored, compared with 1.94% under urgency. A matched pair of whole-run overviews and detailed 500-unit intervals shows that similar-looking activities can have markedly different consequences.

- [Original overview (0–10,000)](../experiments/household-3/edith-original-overview.png)
- [Urgency overview (0–10,000)](../experiments/household-3/edith-urgency-overview.png)
- [Original 500–1000 detail](../experiments/household-3/edith-original-500-1000.png)
- [Urgency 500–1000 detail](../experiments/household-3/edith-urgency-500-1000.png)

![Edith under original scoring and strong habituation, units 500–1000](../experiments/household-3/edith-original-500-1000.png)

![Edith under differentiated urgency and strong habituation, units 500–1000](../experiments/household-3/edith-urgency-500-1000.png)

In urgency at 632 she finishes reading in room 3. Her needs H/F/B/L are .500/.383/.364/.025. Repeating Read has adjusted utility .055 after high habituation (predicted effectiveness .157). The meal in room 1 has anticipated benefit .244 hunger, .020 fatigue, .017 boredom, minus .168 travel, giving +.113 against idle +.100. She selects the meal fourteen moves away, arrives at 646 with hunger .537, and finishes at 655 with hunger .027. Fatigue then .393, boredom .429. She immediately rests on the chair where she ate, utility +.141 and no journey cost. Fatigue falls to .255. Boredom rises modestly over the rest because the actual relief after habituation is too weak to offset growth. At 673 the next decision selects idle since other utilities have fallen below .10. The score ledger makes each of these transitions understandable.

Later at 836 boredom .684 motivates a journey toward the bookcase in room 7. Its +.104 barely beats Company +.101 and idle +.100 despite .180 travel penalty. By arrival at 853 boredom has risen to .752. Reading reduces it to .553 by 868, and another reading activity becomes useful with travel cost zero despite diminished effectiveness. These are small recognizable routines, selected in a single process, and the plot explains why the inhabitant leaves one room, why some needs become more prominent than others, and why the next action changes.

Use the recorded ledger for this case:

```sh
for model in original urgency; do
    venv/bin/python tools/plot_household_timeline.py \
        --trace "experiments/household-3/seed-42-floor-8-strong-$model-Edith.trace.json.gz" \
        --start 500 --end 1000 --output "/tmp/edith-$model.png" --decisions
done
```

### Case study B — Ada, strong-long, seed 42 floor 8

Experiment 2's Ada began seven successive Company activities between units 8841 and 9219. The earlier result reproduces exactly, and the new trace shows the decision at 9219 with hunger, fatigue and boredom all 1 and loneliness .292. The chosen Company has adjusted utility about .100225, while available Eat has .054 after .324 travel cost, Rest .026 and Read .033. Sleep has no available reachable candidate at that decision. After Company, the two physiological needs are still at maximum. When a nearby meal becomes a better opportunity at 9231, she selects it for +.301. The timeline and ledger directly locate the selection, relief and travel problems.

![Ada under original scoring and strong-long habituation, units 8800–9300](../experiments/household-3/ada-long-original-8800-9300.png)

![Ada under differentiated urgency and strong-long habituation, units 8800–9300](../experiments/household-3/ada-long-urgency-8800-9300.png)

In urgency the same interval shows substantial effort to meet physiology. At 8841 a rest on the settee is attractive at +.368 with fatigue 1.0, but fatigue moves only to .994 by completion. Predicted effectiveness was .098. At 9025 the bed becomes preferable: fatigue 1.0, sleep benefit chiefly 1.596 fatigue plus .042 boredom, travel cost .372, final +1.266. The trip consumes 32 units and Ada sleeps for another 32; fatigue drops to .734. Hunger increases to .883 and loneliness to .860. She immediately commits to a distant meal (+.510), whose adjusted effectiveness is only .239. Here the stronger physiological pressure has changed what she attempts. It also gives rise to large costs of traveling between attempts and many short, ineffective rests and meals. Her severe loneliness over the whole run rises to 72.8%. The stress case suggests that one cannot compensate for overly persistent habituation by increasingly steep discomfort functions alone.

```sh
for model in original urgency; do
    venv/bin/python tools/plot_household_timeline.py \
        --trace "experiments/household-3/seed-42-floor-8-strong-long-$model-Ada.trace.json.gz" \
        --start 8800 --end 9300 --output "/tmp/ada-$model.png" --decisions
done
```

To explore individual variation in the stress trial, replay Dorian (maximum prolonged fatigue) or Basil (maximum prolonged hunger) with `--trace-person Dorian` or `--trace-person Basil` on the urgency / strong-long configuration. Dorian’s longest fatigue episode extends from 6665.45 to the horizon. Basil’s longest hunger episode spans 6687.11–7377.27. A useful paired window is 6650–7150. The `episode_trace` arrays in their report give the exact recorded episode intervals and first nominally relieving activity times. Edith is a contrasting lower-deprivation case.

```sh
for person in Dorian Basil; do
    venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
        --config strong-long --scoring urgency --duration 10000 \
        --trace-person "$person" --trace "/tmp/$person.trace.json.gz"
    venv/bin/python tools/plot_household_timeline.py --trace "/tmp/$person.trace.json.gz" \
        --start 6650 --end 7150 --output "/tmp/$person.png" --decisions
done
```

On the summit, inspect any inhabitant in the urgency / strong condition to follow repeated Company selections despite sustained boredom.

## Limitations and next questions

The severe diagnostics give a measurable definition of substantial relief, separate from the utility calculation. Their classification of predicted relief includes growth during the activity but excludes journey time, other needs, interruptions, rounding and clamping below severe. Actual completions and timelines provide complementary evidence. Episode counts exclude single instants at the threshold. A newly begun activity exactly at the endpoint has no observed elapsed relieving interval. Counts from decisions at the horizon are included as in the existing selection metrics.

The simulation's person-time is a coarse daily-life abstraction. The activity block approximation, continued growth, fixed durations, commitment and idealized knowledge of the floor all matter. Normalized magnitude is capped at 1; additional time at the ceiling cannot escalate discomfort further. Prolonged near-maximum need has no consequences other than the current score. These experiments isolate a scoring change, and the behavior on each trajectory is jointly determined by all six inhabitants, so differences cannot be attributed to a single decision counterfactual without examining the recorded choice sets.

The next useful questions are whether duration-aware comparison, the absolute habituation rise during long activities, and recovery rates can improve the poor strong-long regime, and whether splitting intrinsic enjoyment from satisfaction would retain meaningful variety when ordinary needs are low. The current experiment has not added such motivation, changed habituation, or modified affordance generation.

## Verification and implementation

The comparison tool verifies the 24-run cohort's initial population fingerprints, furnishing counts, realized room capacities and static room metadata, horizons, final non-overlapping positions, person-time accounting, episode-duration sums, ceiling times, and decision/histogram accounting. Each scoring strategy uses the same deterministic generation routines and seeded initial population. All eight original-scoring trials match both archived Experiment 1-style and Experiment 2-style fingerprints exactly. The archived Experiment 2 comparison tool also regenerated its CSV byte for byte against the archived Experiment 1 reports. The independent strong-urgency floor 8 repeat without timeline recording reproduced the trace-enabled run's complete Experiment 3 fingerprint `176411b4ee3c76eceab9fc51ae02e55048d85ce120430b752b89d4f079bc20f9`. Wall times for the cohort varied from about 21 to 194 seconds per simulation, excluding generation, in concurrent process batches. They are timing observations under shared CPU load.

The new tests cover curve properties and derivative, cap and finite-difference arithmetic, furnishing quality, habituation, ordinary recreational competition and severe hunger, unavailable relief, threshold crossings, maximum-time integration, ineffective completions, trace consistency with exact segment integration and mode durations, historical selections, deterministic replay including clock subdivisions, and SDL scoring switching. The existing archived-baseline and habituation tests still apply.

The initial full-suite run encountered native SDL teardown errors. SDL windows, textures and renderers could remain referenced from test locals or callback cycles at the end of a video context. The test-only software-video fixture now retains the initialized subsystem for the process lifetime. The final standard test command below passed all 140 tests with warnings treated as errors (154 seconds). The suite also passed with one explicitly initialized dummy SDL session before applying this test fixture adjustment. Type checking passed on 110 standard source files and both comparison tools, and the plotting tool passed with missing optional imports ignored. Production video behavior is unaffected.

```sh
PYTHONWARNINGS=error ./test.sh
./check.sh
./check.sh tools/compare_household_habituation.py tools/compare_household_urgency.py
./check.sh --ignore-missing-imports tools/plot_household_timeline.py
venv/bin/python tools/compare_household_urgency.py
venv/bin/python tools/compare_household_habituation.py --output /tmp/household-2-comparison.csv
cmp /tmp/household-2-comparison.csv experiments/household-2/comparison.csv
```

Implementation locations:

- `src/household/discomfort.py` contains the original-compatible scoring selector and finite-discomfort curves. `decision.py` switches the calculation and retains actual decision-state information.
- `src/household/urgency_metrics.py` measures urgency outcomes during the existing simulation transitions. `simulation.py` supplies actual integration and event observations, `report.py` appends the optional schema, and `trace.py` records selected-individual timelines.
- `household_lab.py` and `src/household/viewer.py` expose the scoring configuration, and the latter extends the decision inspector. `tools/plot_household_timeline.py` renders the actual captured timeline using the optional plotting dependency. `tools/compare_household_urgency.py` uses the existing Experiment 2 summary logic to validate and summarize the new reports.

Previous experimental documents, raw data, figures, and code entry-point defaults remain available on the household-lab branch.

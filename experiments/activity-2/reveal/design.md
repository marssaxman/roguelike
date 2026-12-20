# Activity distribution experiment 2 — locked design

The two exploratory human floor reviews of experiment one ranked A 4/6, B 3/5, C 5/4, D 6/2, E 2/3 and F 1/1 on the two architectures. These are one reviewer's judgments on two examples. Mixed-use individual rooms were appealing under every method. The concerns were repetition, excessive provision, repeated nearby facilities, activity/circulation relationships, inaccessible incidental floor and the possibility that preference reflected physical density as well as concentration.

The research now compares the activity vocabulary and the shape of concentration independently at a fixed aggregate intention budget. The [mechanical correction](continuity.md) and [new vocabulary calibration](vocabulary.md) were completed before the primary cohort. All experiment-two cases use the corrected engine. The original experiment-one tree remains reproducible at 1053111.

## Matched conditions and vocabulary

Use A, B, E and F from experiment one (q = .25, alpha = 2, lambda = 1/.03, spaciousness = 1). G uses inverse-CDF Beta(1,2) fractions q/(1+sqrt(1-q)) from a uniform quantile q. F and G start the same allocation stream on each matched input. Their sequences diverge when one activity takes a different number of draws; subsequent activities inherit this difference. The original 127 fraction attempts plus one final remainder draw and q/2 remainder threshold are preserved. Only room identity, area, activity identity and current allocation enter these lotteries.

V1 contains cooking, eating, reading and writing with mixture 30/30/20/20 percent. V2 appends sleeping, bathing, lounging and storage with mixture 15/15/10/10/15/10/15/10 percent. Both use 0.03 total intensity per interior tile. V1 retains the original allocator's exact ordering and stream derivation. Trailing zeros in an expanded local vector do not enable the extra catalog. Realized evidence is measured using all eight activities even for V1; for example, an existing cupboard can afford storage.

## Architectures and sample

Selected strictly from measured architecture before primary generation:

| Tower seed / floor | Rooms | Interior tiles | Independent graph cycles | Reason |
| --- | ---: | ---: | ---: | --- |
| 42 / 8 | 8 | 460 | 1 | Original narrow through route and alternative connection |
| 42 / 7 | 17 | 905 | 8 | Original mixed medium architecture |
| 6 / 6 | 12 | 684 | 6 | Different seed, high-degree junctions and optional dead ends |
| 109 / 3 | 32 | 1519 | 12 | Large different architecture with varied room areas and many route choices |

Allocation seeds 20261220 through 20261224 crossed with the four architectures, five methods and two vocabularies produce **200 primary floor cases and 3450 room instances**. Room seed derivation uses the original experiment-one stream (ID 8, floor, tower seed, room ID). An additional independent furnishing variant appends 1 to that seed sequence, holding allocation constant, on both review architectures for every method and vocabulary at the first allocation seed (20 further floor cases and 400 room instances). These replications remain outside the two blind galleries.

### Locked review sample

Individual rooms: all ten method/vocabulary combinations at the first allocation seed for five identities (50 cards). Architectural strata overlap intentionally.

- 42/8 room 2: small dead end.
- 42/7 room 4: large secluded 11×11 dead end.
- 42/8 room 5: narrow mandatory through room.
- 6/6 room 6: large six-connection junction.
- 109/3 room 8: intermediate 11×3 optional connecting room.

Full floors: 42/8 and 109/3, the first allocation seed and original furnishing variant, all ten combinations each (20 cards). Independent anonymous permutations separate successive identical room geometries and shuffle conditions independently in each floor group. No empty or duplicate room is omitted. Replications and remaining architectures/allocations are measured without selecting visually interesting samples.

### Cost calibration

Before locking this sample, eight separate floors (seed 6 floor 8 and seed 17 floor 5, A/G, both vocabularies, allocation seed 701) measured 112 distinct room inputs in approximately 11 seconds with six workers. This supports the full predeclared five-seed sample and the furnishing replication. The cache includes actual engine/evaluator source fingerprints, environment, exact geometry, local intent and seed. Broad primary cost is estimated at several minutes. Compact gzip JSON records retain final physical objects and independent evidence, without candidate snapshot histories.

## Descriptive measurement conventions

Full mechanical movement permits traversal of ordinary chairs; ordinary social movement blocks all furniture. Audit room-owned clear tiles and architectural approaches within each room, as well as on the assembled floor. Recompute the independent evaluator from the saved placements; report missing space and endpoint failures explicitly.

For activity concentration use Shannon entropy normalized by log(room count), and effective room count exp(entropy). Zero total gives zero concentration/effective-room value, and empty room mixtures have zero represented activities. Report intended demand and realized capacities separately, with V1 absent intentions padded with four zeroes for common comparison.

For within-floor repetition use normalized proportion vectors with similarity 1 − half the L1 distance. Report both common original activity scores and all eight scores, original-kind inventory and full inventory comparisons, mean inventory richness and normalized inventory entropy. Exclude pairs with an empty vector from the mean and report their count separately. Exact physical duplication uses relative room-owned geometry, openings and landing positions, plus relative furnishing kind, extent, orientation and actual fixed working face. For same geometry, near physical repetition means at least 0.85 Jaccard similarity of (tile, kind) occupied cells; empty pairs are counted separately. Across allocation seeds, measure per-activity capacity ranges, mean pairwise floor profiles and concentration variation. For a room identity compare sets of positive full capacities across seeds, without assigning named room types.

Architectural exposure uses degree, dead ends, shortest-route membership, mandatory journey cuts, depth from arrival, and normalized unweighted room-graph betweenness (fraction of shortest paths between other room pairs). A separate actual shortest cardinal route through furnished spaces measures encountered private facilities. Removing private rooms from the room graph measures required transit to other rooms; report rooms containing private activities and communal capacity (at least two eating/comfortable seats). Treat sleeping and bathing as provisional privacy-sensitive activities, not penalties.

Compare density, empty space and physical capacities descriptively across methods with identical total demand. Also tabulate cases within coverage bins of width 0.05, stratified by architecture and vocabulary, when multiple methods occupy a bin. The blind sample is fixed regardless of densities.

## Verification and reveal

Independently audit every saved room and full floor. Cold replay is preselected as all forty first-allocation-seed primary floors and all twenty furnishing replications. Replay may be expanded to more floors if convenient. Test conservation, exact preservation of original allocation behavior, V1 engine equivalence outside the continuity correction, and gallery correspondence/separation. Keep results and mappings under reveal; human room and floor review is required before comparing subjective preferences.

Human review is pending. No condition is selected on quantitative evidence.

## Future household context

A later population generator might adapt the household to the physically realized opportunities, giving scholars and wizards reasons to inhabit writing and reading facilities or cooks, guests and entertainers reasons to congregate near preparation and eating facilities. The general independent measurements preserve the evidence for that possibility. Population, personalities, schedules and behavioral feedback remain separate future investigations.

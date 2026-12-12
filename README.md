# From Packing to Loading: How Far Can “Try Everything” Go, and What Replaces It?

*A measured comparison of naive, textbook and industrial bin-packing algorithms — from 1D numbers to 3D parcels with real loading rules.*

![The same 60 items, stacked naively (left, 4 containers) and by Extreme Point (right, 1 container)](docs/demo/naive_vs_ep.gif)

*The same 60 parcels: naive layer stacking needs 4 containers, Extreme Point needs 1 (§5.4).*

- **Author:** Jaehyeong Jeon (전재형), 2021270646 · DCCS309 Algorithms, Group A1
- **Presentation video:** https://www.youtube.com/watch?v=pypDP-9qwCw
- **Interactive results (animations, 3D viewers):** https://jbr-313.github.io/A1-bin-packing/
- **Tech stack:** Python · Google OR-Tools (SCIP) · pytest · matplotlib · plotly · GitHub Pages

---

## TL;DR

| Question | Measured answer |
|---|---|
| Where does exhaustive search give up? | At **n = 11** items (60 s limit), in every item distribution. |
| How far does a bitmask DP go? | **n = 24** in about 31–33 s — stopped by memory (2²⁴ states ≈ 0.5 GB), not time. |
| Do the exact methods agree? | **0 disagreements** on 302 instances solved by two or more of them. |
| How good is the greedy FFD? | Optimal on **99.7 %** of instances with a known optimum; worst case 1.1×. At 10,000 items: 1.006× the lower bound in ~30 ms. |
| Naive vs smart 3D packing? | Layer stacking needs **+202 %** containers vs Extreme Point; rotation explains only +10 % of that. |
| What do loading rules cost? | Support 70 %: **+5.0 %**; support + heavy-below: **+24.7 %**, cut to **+15.9 %** by loading heaviest first. |
| Choosing a shipping box | Box recommendation: median empty space **47 %** vs 87 % for a naive rule — but only **15.5 %** of orders meet the 50 % packaging rule once loading rules are enforced (§7). |

Every number in this post is taken from `results/summary.md`, which the code in this repository generates from the raw per-run CSVs.

---

## 1. The problem

A parcel company packs millions of items a day. Two questions recur:

1. **How few containers** do these items need?
2. **Which box size** should this one order go in?

Both are versions of **bin packing**: given items with sizes and bins of fixed capacity, use as few bins as possible. In 1D an item is a number (capacity 100, items 60, 50, 40 → 2 bins). In 3D it is a box with width, depth, height and weight.

Bin packing is **strongly NP-hard** [1]: no polynomial-time exact algorithm is known even in 1D, and none exists unless P = NP. So every exact method must fail somewhere as *n* grows. This project measures **where**, and what replaces it.

Two quantities frame every result:

- **OPT** — the true minimum number of bins, known only when an exact method proves it.
- **Lower bound L = ⌈total size / capacity⌉** — no packing can use fewer bins. When OPT is unknown, *bins / L* measures quality (1.0 = provably optimal).

## 2. Research questions

1. *Small inputs:* do naive, textbook and industrial exact methods agree, and at which *n* does each give up?
2. *Large inputs:* how close do greedy heuristics get, and is an industrial solver still worth it?
3. *3D:* how much does a smarter placement rule save over simple stacking, and how much of that is rotation?
4. *Loading:* what do real stacking rules cost, and can the algorithm win some of it back?
5. *Practice:* how should one order’s box be chosen, and why try several item orders?

## 3. How the comparison was kept fair

- **Same input, different recipes.** Items come from a fixed seed per (distribution, *n*, repetition); every algorithm solves the identical instance.
- **Five repetitions, medians.** No conclusion rests on one lucky instance. 3D comparisons sum bins over 100 instances.
- **Time limit and “gave up”.** 60 s per run; if *any* of the five runs at a given *n* times out, that *n* counts as “gave up” and larger *n* are not tried.
- **Honest timing.** `time.perf_counter()` around the algorithm call only. Exhaustive search and DP run in a child process that is killed at the limit (start-up excluded). Solver time *includes* model building.
- **Every answer is validated.** Each item exactly once, no overflow, no overlap, nothing outside a container, no loading-rule violation; exact methods are cross-checked and the experiment aborts on any disagreement. 87 unit tests cover the rest.

Distributions (capacity 100): *uniform* [1, 100], *small* [1, 25], *large* [34, 100]. 3D: container 100³, item sides 5–50, weights 1–20, four shapes (uniform, flat, long, mixed).

## 4. Solutions

### 4.1 1D exact methods

**Exhaustive search (naive).** Try all *n!* item orders, pack each with First Fit, keep the best. No pruning, no symmetry breaking — it really tries everything. *O(n!·n²)*.

> **Why it is optimal.** Take an optimal packing with *k* bins and list the items of bin 1, then bin 2, …, bin *k*. That order is one of the *n!* tried. First Fit on it never needs more than *k* bins: each item fits in its own optimal bin, or First Fit puts it in an earlier bin that still has room.

**Bitmask DP (textbook, Module 3).** For every subset *S* of items keep the lexicographically smallest pair *dp[S] = (bins used, fill of the last bin)*. Adding item *i*: put it in the last bin if it fits, else open a new one. *O(2ⁿ·n)* time and memory.

> **Why it is correct.** (i) *Some order reaches OPT:* list items bin by bin as above; by induction, after the items of optimal bins 1..j the DP uses at most *j* bins — items of bin *j+1* that still fit go into the open bin, and when one does not, the rest of bin *j+1* fits into a new bin because they are a subset of a feasible bin. (ii) *Keeping one state per subset loses nothing:* closed bins never matter again; with equal bin counts, a less-filled last bin accepts everything a fuller one accepts.

**MIP solver (industrial).** Binary *x[i][j]* (item *i* in bin *j*) and *y[j]* (bin *j* used); minimise Σ*y*; each item in exactly one bin; Σ*sᵢ·x[i][j] ≤ C·y[j]*; symmetry breaking *y[j] ≥ y[j+1]*; solved by SCIP through Google OR-Tools [8]. This is the textbook *assignment* model, known to be weak: much stronger arc-flow and column-generation models exist [6, 7].

### 4.2 1D greedy heuristics (Modules 4 and 6)

| Algorithm | Rule | Worst-case guarantee |
|---|---|---|
| Next Fit | keep one open bin | ≤ 2·OPT |
| First Fit | first open bin with room | ≤ 1.7·OPT |
| Best Fit | fullest open bin with room | ≤ 1.7·OPT |
| **FFD** | sort largest first, then First Fit | **≤ 11/9·OPT + 6/9** [2, 3] |

*Example* — items 40, 40, 60, 60 (OPT = 2): Next/First/Best Fit pack [40,40] [60] [60] = 3 bins; FFD packs [60,40] [60,40] = 2. Small items arriving first spoil the space large items need; sorting avoids that.

First Fit and Best Fit are implemented in *O(n log n)* (segment tree; sorted list) and tested to produce exactly the textbook packings.

### 4.3 3D packing

**Naive layer stacking.** Arrival order, no rotation: fill a row along *x*, then a new row behind it, then a new layer as tall as the tallest item in the layer, then a new container. It never returns to fill a gap.

**Extreme Point (EP)** [4], simplified. Sort items (volume, height or base area); every open container keeps candidate corner points; each item goes into the first container where it fits, at the lowest, back-most point (smallest *z, y, x*), trying the six orientations lowest-height first. Placing an item adds its three corners and their projections toward the walls.

### 4.4 Loading rules

- **Support 70 %:** an item above the floor needs ≥ 70 % of its bottom face resting on items exactly below it. (70 % is an assumption; §5.5 tests 50 % and 90 %.)
- **Heavy-below:** an item may rest only on items at least as heavy — a simplified stand-in for the load-bearing constraints of practical container loading [5]. Both directions are checked: also when a light item is slid *under* an overhang.
- **Heaviest first:** the same rules, with items sorted by weight instead of volume.

### 4.5 Choosing the box for one order

A catalog of six boxes; orders of 3–15 items. **Box recommendation:** try boxes from small to large; in each, run EP with three sort orders (*multi-start*) and take the first box that holds the whole order. **Naive baseline:** smallest box with enough volume, stacked naively, next box on failure. Metric: **void ratio = 1 − item volume / box volume**, with Korea’s 50 % excessive-packaging threshold as reference. Inspired by the idea of CJ Logistics’ O’Pack [9]; our data is synthetic and not comparable with theirs.

## 5. Results

### 5.1 Where exact methods give up

![Runtime versus n for exhaustive search, DP, MIP and FFD](results/figures/exp_a_runtime_default.png)

*Log–log runtime; ✕ marks the 60 s limit.*

| Method | uniform | small | large |
|---|---|---|---|
| Exhaustive search | gave up at n = 11 | gave up at n = 11 | gave up at n = 11 |
| Bitmask DP | n = 24 (33.1 s) | n = 24 (30.6 s) | n = 24 (31.1 s) |
| MIP (60 s) | proven to n = 20, gave up at n = 100 | **proven to n = 200** | proven to n = 22, gave up at n = 100 |
| FFD | < 1 ms at n = 200 | < 1 ms | < 1 ms |

Exhaustive search grows about tenfold per extra item near *n* = 10 (n!); the DP doubles (2ⁿ). Doubling the time limit would move exhaustive search’s give-up point by one item at most — the conclusion does not depend on the 60 s choice. The DP never timed out: we capped it at *n* = 24 because each extra item also doubles its memory.

The MIP’s behaviour is the surprise: it solves 200 small items easily but fails at 100 uniform items. **Difficulty depends on the data, not only on *n*** (see §8).

### 5.2 Exact methods agree; FFD is nearly always optimal

On **302** instances (n = 4–24) proven optimal by two or more exact methods there were **0 disagreements**. FFD was optimal on **99.7 %** of the 351 instances with a known optimum (worst 1.1×).

![FFD bins divided by optimal bins](results/figures/exp_a_ffd_ratio_default.png)

### 5.3 Greedy at scale

![Bins over lower bound for the heuristics](results/figures/exp_b_bins_over_lb_default.png)

| n = 10,000 (bins / L) | Next Fit | First Fit | Best Fit | FFD |
|---|---|---|---|---|
| uniform | 1.325 | 1.024 | 1.015 | **1.006** |
| small | 1.088 | 1.001 | 1.001 | **1.000** |
| large | 1.355 | 1.136 | 1.132 | **1.127** |

FFD is best in every distribution, in about 30 ms. The MIP (10 s limit) found **no solution at all** for 100 uniform items, and is not even built above 1,000 items (*n* × bins binary variables). The high values on *large* items reflect a weak bound, not bad packing (§8).

### 5.4 3D: the algorithm matters more than rotation

![3D bins over lower bound](results/figures/exp_c_bins_over_lb_default.png)

Summed over 100 instances, naive stacking needs **968** containers, EP **320** (**+202 %**). The same EP *without rotation* needs only +10.3 % more than with it — so most of the gap is the algorithm returning to fill gaps. The three EP sort orders differ by about 2.5 %. The price is time: up to ~4.5 s (median) at 500 items in pure Python, versus under a millisecond for stacking.


### 5.5 What loading rules cost

![Extra containers caused by loading rules](results/figures/exp_c_constraint_cost_default.png)

| Rules (vs EP without rules) | flat | long | mixed | uniform | all |
|---|---|---|---|---|---|
| Support 70 % | 8.1 % | 5.0 % | 3.8 % | 3.4 % | **5.0 %** |
| + heavy-below (volume order) | 33.7 % | 30.0 % | 23.1 % | 17.2 % | **24.7 %** |
| + heavy-below (heaviest first) | 20.9 % | 10.0 % | 15.4 % | 14.7 % | **15.9 %** |

Support threshold sensitivity: 50 % → +2.5 %, 70 % → +5.0 %, 90 % → +8.1 %. The cost grows smoothly, so the conclusion does not hinge on the 70 % assumption.

### 5.6 Choosing a box, and why multi-start

![Void ratio of the chosen boxes for 200 orders](results/figures/exp_c_void_hist_default.png)

| Method (no loading rules) | median void | void ≤ 50 % | attempts / order |
|---|---|---|---|
| Naive box choice | 86.7 % | 0.5 % | 2.84 |
| One sort order only | 51.6–55.5 % | 35.5–48.5 % | 1.45–1.58 |
| **Multi-start (3 orders)** | **47.0 %** | **55.0 %** | 2.24 |

![Box search for one order: the naive rule climbs to a large box, the recommendation tries sort orders until one fits a small box](docs/demo/box_search.gif)

## 6. Trade-offs

| If you need… | Use | Because (measured) |
|---|---|---|
| A proof of optimality, *n* ≲ 20 | Bitmask DP | exact to *n* = 24; exhaustive search’s last solved *n* = 10 |
| Optimality on “easy” data | MIP solver | proves 200 small items; fails at 100 uniform ones |
| Speed and near-optimal quality at scale | FFD | 1.006× L at 10,000 items in 30 ms |
| Online decisions (no sorting possible) | Best Fit | best of the online rules (1.015× L) |
| Dense 3D packing | Extreme Point | −67 % containers vs stacking, at seconds instead of ms |
| Safe stacking | EP + rules, heaviest first | +15.9 % containers instead of +24.7 % |
| A smaller box per order | Multi-start EP | a few cheap attempts (< 1 ms each) move 6.5–19.5 points more orders under 50 % void |

The general pattern: **exact methods win only while *n* is small; after that, sorting plus a greedy rule wins on both time and quality**, and every real-world rule added later costs containers that a better ordering can partly recover.

## 7. After the presentation: what the Q&A changed

Questions from the live Q&A led to five follow-up experiments on the same instances. They correct one of our claims and sharpen others.

1. **The box results ignored the loading rules.** The 55 % figure above was measured without them — a gap in our design: the box recommendation was specified as a pure space problem and never connected to the rules. With the rules enforced, the share of orders within the 50 % rule drops to **44.5 %** (support only) and **15.5 %** (both rules); adding heaviest-first as a fourth start gives **20.5 %**. *The realistic figure for rule-abiding packing is 15–20 %, not 55 %.*
2. **Naive stacking does not obey the rules either.** 55.6 % of its items break the support rule and 9.5 % break heavy-below. EP obeys both and still needs 371–424 containers (by sort order) against Naive’s 968: **56–62 % fewer**, so EP’s advantage survives the rules.
3. **Heaviest-first is not a better order in general.** Without rules it *adds* 6.9 % containers; it only helps when heavy-below is on.
4. **More sort orders barely help under the rules.** The best of four orders per instance gives +15.0 % vs +15.9 % for heaviest-first alone. A softer rule (upper item up to 1.5× or 2× heavier) gives +15.6 %: the remaining cost comes from support and shape, not weight.
5. **Best Fit instead of First Fit over containers changes nothing.** 320 → 320 and 371 → 371 containers. With items sorted largest first, earlier containers are fuller: of 4,863 placements with two or more candidate containers, 97.4 % had the first one already the fullest — the one Best Fit would pick.

## 8. Logical deductions

**Why 3/2 and 11/9 do not contradict.** No polynomial algorithm has an *absolute* ratio below 3/2 unless P = NP, because deciding whether two bins suffice is PARTITION [1]. FFD’s bound 11/9·OPT + 6/9 is *asymptotic*: for OPT = 2 it allows 28/9 ≈ 3.1, i.e. three bins — exactly ratio 3/2.

**Why FFD fails where it fails.** Experiment A’s one miss: 24 uniform items summing to 990, OPT = 10, so an optimal packing leaves only **10 units** empty across 10 bins. FFD, committing each item to the first bin with room, left 5 + 2 + 2 + 2 + 4 + 1 = 16 units and needed an eleventh bin. On 2,700 extra random instances per distribution, FFD missed the optimum on 0.48 % of uniform, **0.48 % of small** and 0 % of large-item instances; misses had a median slack of 9 (uniform) and 1 (small) against 89 and 44 overall. Tight instances are hard for greedy commitment; “small items always succeed” in experiment A was a sample-size effect.

**Why large items never fail.** All large items exceed 1/3 of a bin, so a bin holds at most two (3·34 > 100) and packing becomes pairing; FFD then pairs each item with the largest open partner it fits. We expect this to be optimal; no exception occurred in 2,811 instances, though we did not find a published statement of it.

**Why the MIP solves small items.** With many items per bin, the bound ⌈Σs/C⌉ is almost always achievable, so the first solution with that many bins is immediately proven optimal. Items above half a bin cannot share, the bound drifts away from OPT, and the symmetric assignment model must search instead of prove.

**Why multi-start can never pick a bigger box.** It tries every single rule in every box, so whenever one rule fits a box, multi-start stops there or earlier. Measured: 0 orders worse than any single rule (and a unit test).

**Why the gap to L overstates the gap to OPT.** OPT ≥ L, so *(bins − OPT)/OPT ≤ (bins − L)/L*. The 3D volume bound ignores shapes; even unconstrained EP sits 13.5 % above it.

## 9. Limitations and future work

- Synthetic, uniformly random items; real parcels are more regular. A stronger 1D bound (Martello–Toth L2 [10]) would measure large-item quality fairly.
- Pure Python (only the solver is C++); comparisons are about growth, not absolute speed.
- The MIP is the weak textbook model; arc-flow or column generation [6, 7] would show how far an exact method can really go.
- Simplified EP and loading rules: no cumulative load-bearing limits, centre of gravity or delivery order. These plug into the same place EP checks support, but their cost is unmeasured.

## 10. Reproduce

```bash
pip install -r requirements.txt && pip install -e .
pytest                                    # 87 tests
python -m experiments.exp_a               # ~1 h (add --quick for ~5 min)
python -m experiments.exp_b && python -m experiments.exp_c
python -m experiments.summary             # writes results/summary.md
python -m experiments.make_gifs           # the two demo GIFs in docs/demo/
```

```
src/packing/   oned/ (exhaustive, dp, heuristics, mip) · threed/ (naive, extreme_point,
               constraints, box_recommend) · bench/ (timeouts, runner) · viz/ (plots, 3D, animations)
experiments/   exp_a, exp_b, exp_c, follow-ups (naive_rules, ffd_check, bin_choice), summary
results/       csv/ (one row per run), figures/, html/ (3D viewers), summary.md
```

Details on setup, measurement rules and every assumption: [docs/TECHNICAL.md](docs/TECHNICAL.md).

## 11. My contribution

I proposed the project and designed the study: the naive / textbook / industrial framing, the fairness rules and the three experiments. I wrote the code base — all 1D and 3D algorithms, the benchmark harness with timeouts and validation, the experiments, the summary generator, the results website and its animations — and prepared the slides and script. After the presentation I ran the follow-up experiments raised in the Q&A (§7), corrected our box-recommendation claim and wrote the answers. My teammates recorded the presentation video and handled the live Q&A.

What I learned:

- **A curve says more than a number.** “Exhaustive search is slow” is obvious; *where* it gives up (n = 11) and that the MIP’s limit depends on the data, not on n, only showed up by sweeping n and distributions.
- **Validate every answer, not just the tests.** The automatic validator caught a heavy-below bug that no test anticipated: a light item slid under an overhanging heavy one.
- **State the conditions with every number.** Our 55 % box result was true, but only without loading rules. A classmate’s question turned it into 15.5 %, and the follow-up made the project more honest, not weaker.

## References

1. M. R. Garey, D. S. Johnson. *Computers and Intractability: A Guide to the Theory of NP-Completeness.* W. H. Freeman, 1979.
2. D. S. Johnson. *Near-Optimal Bin Packing Algorithms.* PhD thesis, MIT, 1973.
3. G. Dósa. The tight bound of First Fit Decreasing bin-packing algorithm is FFD(I) ≤ 11/9 OPT(I) + 6/9. *ESCAPE 2007*, LNCS 4614, pp. 1–11. doi:10.1007/978-3-540-74450-4_1
4. T. G. Crainic, G. Perboli, R. Tadei. Extreme point-based heuristics for three-dimensional bin packing. *INFORMS Journal on Computing* 20(3), 2008.
5. A. Bortfeldt, G. Wäscher. Constraints in container loading — A state-of-the-art review. *European Journal of Operational Research* 229(1), 2013.
6. P. C. Gilmore, R. E. Gomory. A linear programming approach to the cutting-stock problem. *Operations Research* 9(6), 1961.
7. J. M. Valério de Carvalho. Exact solution of bin-packing problems using column generation and branch-and-bound. *Annals of Operations Research* 86, 1999.
8. Google OR-Tools, *The Bin Packing Problem.* https://developers.google.com/optimization/pack/bin_packing
9. CJ Logistics press release on LoIS O’Pack, January 2024.
10. S. Martello, P. Toth. *Knapsack Problems: Algorithms and Computer Implementations.* Wiley, 1990.

---

*Use of generative AI: parts of the code and of this text were drafted with Claude (Anthropic); I reviewed, tested and edited them, and every number comes from the code in this repository.*

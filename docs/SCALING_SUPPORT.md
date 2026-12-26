# Finite-range Rényi scaling support

Feature of MUSA since 1.1.0 (tail and trimming options since 1.2.0). Dq denotes
generalized Rényi dimensions: D0 capacity, D1 information and D2 correlation.
They are different orders of one planar length measure, not added spatial axes.

## Use in QGIS

Processing > MUSA > Assess Renyi scaling support runs independently of the
legacy analysis R2 gate, so unsuitable input can still receive a diagnostic.
Choose lines, a polygon and a projected analysis CRS in metres. Declare the
observation resolution from the mapping source, not an arbitrary pixel size.
Enter box sizes for the source map; there is no universal set of metre scales.
Output must be a new folder. Both memory and selected inputs use the normal
QGIS snapshot and reprojection adapter.

![Independent Processing diagnostic](images/qgis_scaling_processing.png)

In Workbench > Quality, Assess scaling support is enabled by default. Enter
the source-specific observation resolution before running: the initial zero
value is not accepted and no resolution is inferred. Leave Box sizes blank
to use the analysis scales. The default relative divisors provide twelve
scales including the mother cell, from its full size down to 1/32 of that size.
Resolution and domain-size exclusions may still leave insufficient information;
neither the scale count nor a high R² guarantees compatible scaling.

The optional Monte Carlo relocation test is separately disabled by default.
It is not required to obtain the scaling diagnostic. The tooltip reports an
approximate reference cost and Results initially selects the global assessment.

When Moving windows and this assessment are both enabled, the workflow assesses
the global domain and every computed window. Empty box-size input uses each
window's internal divisors. If the number of windows exceeds the explicit limit
(default 25), the run fails and retains partial outputs; it does not select a
favorable subset. Reduce the number of windows or deliberately increase the
budget. Null simulation cost multiplies with windows, scales and replicates.

## Fixed design and numerical decisions

![Workbench Quality controls](images/qgis_scaling_quality.png)

No favorable interval or q is selected after seeing the fit. All requested q,
rejections and exclusions remain in the reports. No zeta weights or negative-q
probability floor are applied here. Coincident trace segments must first be
deduplicated; this assessment rejects them rather than silently altering the
shape inventory underlying the null hypothesis.

Defaults, all recorded in JSON:

- Exclude boxes smaller than the declared observation resolution, or larger than
  one quarter of the smaller bounding-box dimension of the actual support.
- Optional coarse-end trimming, off by default (coarse_trim_min_effective_q2 = 0).
  With a positive threshold, scales are removed one by one from the coarse end,
  on the observed support only and before any null replicate, until the coarsest
  remaining scale has at least that many effective q = 2 boxes (minimum over the
  four origins). Removed scales and the effective boxes of every scale are
  recorded in scale_trimming. If less than one decade remains, the null is not
  run and its status is coarse_scale_trimming_below_one_decade. The null
  replicates use the retained scales.
- Require at least 8 remaining box sizes spanning at least 1 order of magnitude,
  80% of a nominal window's area and at least 2 effective boxes at every scale
  and every tested origin for that q.
- Fit Rényi entropy Hq against log(1 / box size), averaging entropy over four
  fixed shifted grids. Dq is the linear slope. H1 uses the Shannon limit.
- Require R2 at least 0.98; dimension variation under leave-one-scale-out and
  end trimming, and across origins, must each be at most 0.10. A slope outside
  the planar interval [0,2] beyond this tolerance is flagged, never clipped.
- Compare linear, quadratic and continuous segmented models by leave-one-scale-
  out prediction. The segmented breakpoint is searched anew within each training
  fold, with at least three points per side. The held-out entropy is never used
  to choose that breakpoint.
- Flag an alternative when its cross-validation RMSE is below 0.75 times the
  linear RMSE and the gain divided by log-scale span exceeds 0.03.

These are explicit operational defaults, not universally calibrated geological
thresholds. Cross-validation measures prediction over these scales; it is not
a significance test assuming independent scale observations. Shifted grids and
overlapping windows are dependent. The output also checks the expected
nonincreasing order of Dq, allowing the same finite-range tolerance.

Statuses per support and q:

| Status | Meaning |
| --- | --- |
| compatible_finite_range | Passed the declared numerical criteria on this fixed interval |
| not_supported | Sufficient observations for the diagnostic, but fit, stability or shape criteria failed |
| insufficient_information | Resolution, span, scale count, coverage or effective boxes were inadequate |

None means mathematically proven fractal, proven nonfractal at all scales, or
validated geological interpretation. Finite line segments have asymptotic
dimension 1; this tool addresses their organization over observable scales.

## Conditional spatial null

Set replicates to zero to disable, or at least 19 to enable. The seed controls
reproducibility. The default model, edge_fixed, clips each input feature to the
support polygon and keeps its parts together. A clipped feature within
edge_tolerance_m (0.001 m by default) of any exterior or hole ring stays fixed.
Each interior feature is translated independently and uniformly among placements
where the whole feature is covered by the polygon contracted by that tolerance.
Rejection sampling allows up to 400,000 proposals per trace per replicate.
The contained model preserves the earlier behavior and translates each clipped
line part independently within the full polygon.

Both models preserve lengths, shapes, orientations and total mass. Use the original
features whenever available. Interior junctions shared by three or more endpoints
are reported as possible pre-noding. Coincident length is reported and precludes
assessment under edge_fixed. The contained model retains its input error for overlap.

The statistic is the fixed D0 minus D2 contrast; both q=0 and q=2 must be present
and have compatible finite-range scaling. The same scales, grid offsets and
estimator are used for every realization. Failed placement, no movable interior
traces under edge_fixed, or a degenerate null distribution yields no p-value.
The edge_fixed model retains replicates below min_effective_boxes and records their
number as null_replicates_low_effective. The contained model stops without a p-value
if a replicate falls below the threshold. Both JSON and CSV record null_model,
edge_tolerance_m, traces_fixed, traces_moved and moved_length_fraction.

By default the Monte Carlo value is upper-tailed: (1 + number of simulated
contrasts at least as large as observed) / (B + 1), including ties. The option
null_tail="two_sided" (Processing: Monte Carlo tail; Workbench: Null test tail)
reports p = min(1, 2 min(p_upper, p_lower)), where p_lower counts simulated
contrasts at most as large as observed; ties count against rejection in both
tails. Both tails, and the side of the null median on which the observed
contrast lies, are recorded. The minimum raw p is 1/(B+1) for the upper tail and
2/(B+1) for the two-sided test. Either way the test concerns placement-related
heterogeneity under this specific null, not the hypothesis that the network is
multifractal. Clustered and periodic alternatives often lower D0 minus D2 relative
to the null, so the upper tail alone can have little power against them.

Holm adjustment covers every requested support in the final report, including
untestable supports conservatively counted as p=1. One contrast is tested per
support, not independently for every q row. CSV repeats the same support p beside
each q for convenience. Holm allows dependence; it does not correct subsequent
manual searches across other runs, scale designs or null models. A report with
m supports requires at least m/(B+1) <= 0.05 (2m/(B+1) <= 0.05 for the two-sided
test) even to resolve a first Holm rejection at 0.05; JSON flags inadequate Monte
Carlo resolution.

The configuration calibrated in the accompanying simulation study uses
renyi_order_policy="inform_q0_q2", null_tail="two_sided",
coarse_trim_min_effective_q2=4 and null_model="edge_fixed". It rejected 162 of 3443
evaluated random maps (4.7%) at a nominal 5%. The contained model rejected 94%, or
46% for traces split at intersections, and serves only to reproduce earlier runs. Those
calibration results apply to that configuration and to the inventories studied,
not to every map or setting.

## Outputs and reproduction

### Optional classic box-counting comparison

Quality and both Processing forms offer **Classic box counting (comparison only)**,
off by default. RunConfig.classic_comparison enables it in recipes. It fits ln N
against ln(1/epsilon) with ordinary least squares on every input box size, using
one fixed origin at the lower-left domain corner and positive-length occupation.
Explicit assessment box sizes take precedence over the analysis scales. There
is no resolution exclusion, scale trimming, origin averaging or diagnostic gate
in this comparison. The observed polygon still defines the measured traces.

classic_comparison.json contains a separate comparison block; the separate CSV
records counts at every scale, D_BC, R², origin and comparison_only. Results
shows it beside global MUSA D0, its diagnostic state and retained interval.
High R² alone leaves scaling unvalidated. Python callers can also use
classic_box_counting(analyzer, scales_m), independently of the assessment.
The bilingual [Learn chapter](KNOWLEDGE_BASE.md) / [Fundamentos](KNOWLEDGE_BASE.es.md)
is available inside Workbench and through the Processing help link.

### Assessment products

scaling_support.json records scales, exclusions, full entropy curves at each
origin, model coefficients, nested predictive errors, stability diagnostics,
null realizations, assumptions, seed and adjusted values. scaling_support.csv
is the compact support/q table. The workbench loads that table into the run's
QGIS layer group and summarizes the counts by status. Window center_id,
center_x, center_y and window_m allow joining to existing window products.

The diagnostic also records direct tau, alpha and f(alpha) feature fits on the
same probabilities/scales/origins. Tau(1)=0 remains an identity, and Dq-only
bounds are not applied to the other quantities. See [SPECTRA.md](SPECTRA.md)
for the indexed viewer, three distinct peak references and identity checks.

The independent Processing tool reserves a new folder and writes a manifest
with source snapshot hashes, recipe, completion/failure status and output hashes.
The shared workflow does the same. Failed or cancelled runs retain partial files;
their incomplete support family must not be interpreted as a completed map.
Cancellation is cooperative between input features, scales and null placements.
Polygon intersection/union itself can still take time.

With the project development launcher:

~~~text
python -m pytest -q
python scripts/validate_scaling_support.py --output NEW_EXTERNAL_DIRECTORY --trials 24 --replicates 39
~~~

The validation script creates actual line geometries, known-dimension and
binomial Cantor controls, independent curved/broken-scale curves and repeated
datasets generated under the conditional null. It does not use the legacy
illustrative synthetic-profile table.

The first pilot tested 24 null-generated datasets with 39 simulations each:
1 of 24 rejected at 0.05. All 24 were testable. The binomial 95% interval for the
rejection probability was approximately 0.0011–0.2112, too wide to certify a 5%
error rate. This is a reproducible pilot for one shape inventory and one domain,
not general calibration, power validation or independent peer review.

## References

![Actual geometry and independent curve controls](images/scaling_controls.png)

- [Rényi (1961), On Measures of Entropy and Information](https://digicoll.lib.berkeley.edu/record/112906).
- [Chhabra and Jensen (1989), direct singularity spectrum](https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.62.1327).
- [Gonzato and colleagues (1998), practical scaling pitfalls](https://academic.oup.com/gji/article/132/2/275/671597).
- [Phipson and Smyth (2010), finite Monte Carlo p-values](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf).

"""Trace identity, conditional translation and finite-range null regressions."""

import csv
from dataclasses import replace
import json

import numpy as np
import pytest
import shapely
from shapely.geometry import LineString, MultiLineString, box
from shapely.ops import unary_union

from musa import MUSA, ScalingOptions, assess_lineament_scaling, write_scaling_reports
from musa.trace_null import relocate_traces, split_edge
from musa.workflow import RunConfig

DOMAIN = box(0, 0, 100, 100)
SCALES = np.geomspace(.2, 12.5, 8)
OPTIONS = ScalingOptions(.1, min_r2=0, slope_tolerance=10, curvature_effect=10, null_replicates=19)


def assess(traces, options=OPTIONS):
    model = MUSA.from_line_geometries(traces, DOMAIN, "EPSG:3067", q_values=(0, 2))
    return assess_lineament_scaling(model, SCALES, options)


def test_rigid_relocation_in_concave_polygon_with_hole():
    outer = DOMAIN.difference(box(70, 40, 100, 100)).difference(box(20, 30, 45, 60))
    inner = outer.buffer(-.2)
    multipart = MultiLineString([[(10, 10, 2), (20, 12, 3)], [(27, 17, 5), (37, 19, 7)]])
    line = LineString([(60, 10), (65, 20), (70, 10)])
    source = [multipart, line]
    original = [trace.wkb for trace in source]

    first = relocate_traces(source, inner, np.random.default_rng(42))
    second = relocate_traces(source, inner, np.random.default_rng(42))
    assert [trace.wkb for trace in first] == [trace.wkb for trace in second]
    assert [trace.wkb for trace in source] == original
    for expected, relocated in zip(source, first):
        assert inner.covers(relocated)
        assert relocated.geom_type == expected.geom_type
        assert relocated.has_z == expected.has_z
        assert relocated.length == pytest.approx(expected.length)
        shifts = shapely.get_coordinates(relocated) - shapely.get_coordinates(expected)
        np.testing.assert_allclose(shifts, np.broadcast_to(shifts[0], shifts.shape))
    np.testing.assert_equal(shapely.get_coordinates(first[0], include_z=True)[:, 2], [2, 3, 5, 7])


def test_exhausted_sampler_uses_the_full_proposal_budget(monkeypatch):
    from musa import trace_null

    class CountingRng:
        def __init__(self):
            self.generator = np.random.default_rng(42)
            self.proposals = 0

        def uniform(self, lower, upper):
            self.proposals += len(lower)
            return self.generator.uniform(lower, upper)

    monkeypatch.setattr(trace_null, "MAX_PROPOSALS", 13)
    polygon = DOMAIN.difference(box(40, 40, 60, 60))
    line = LineString([(0, 0), (100, 100)])
    rng = CountingRng()
    assert relocate_traces([line], polygon, rng) is None
    assert rng.proposals == 13


def test_geopandas_input_preserves_feature_after_clipping():
    import geopandas as gpd

    domain = DOMAIN.difference(box(40, 40, 60, 60))
    line = LineString([(20, 50), (80, 50)])
    model = MUSA(gpd.GeoDataFrame(geometry=[line], crs="EPSG:3067"),
                 boundary=gpd.GeoDataFrame(geometry=[domain], crs="EPSG:3067"),
                 q_values=(0, 2))
    null = assess_lineament_scaling(model, SCALES, OPTIONS)["null"]
    assert null["traces_fixed"] == 1
    assert null["traces_moved"] == 0
    assert null["status"] == "no_interior_traces_no_p_value"


def test_boundary_trace_is_fixed_as_one_feature_and_reported(tmp_path, monkeypatch):
    from musa import scaling

    multipart = MultiLineString([[(-5, 10), (68, 10)], [(30, 20), (77, 20)]])
    movable = [LineString([(20, y), (80, y)]) for y in range(30, 90, 10)]
    calls = []
    original = scaling._curves

    def curves(lines, *args, singularities=False, **kwargs):
        if not singularities:
            calls.append(lines[0].wkb)
        return original(lines, *args, singularities=singularities, **kwargs)

    monkeypatch.setattr(scaling, "_curves", curves)
    report = assess([multipart, *movable])
    expected = MultiLineString([[(0, 10), (68, 10)], [(30, 20), (77, 20)]])
    assert calls == [expected.wkb] * 19
    null = report["null"]
    assert null["status"] == "complete"
    assert null["traces_fixed"] == 1
    assert null["traces_moved"] == 6
    assert null["moved_length_fraction"] == pytest.approx(360 / 475)
    write_scaling_reports(tmp_path, [report])
    stored = json.loads((tmp_path / "scaling_support.json").read_text(encoding="utf-8"))
    assert stored["supports"][0]["null"] == null
    with (tmp_path / "scaling_support.csv").open(newline="", encoding="utf-8") as stream:
        row = next(csv.DictReader(stream))
    assert (row["null_model"], row["edge_tolerance_m"], row["traces_fixed"], row["traces_moved"]) == (
        "edge_fixed", "0.001", "1", "6")


def test_edge_split_includes_hole_and_threshold():
    polygon = DOMAIN.difference(box(30, 30, 60, 60))
    edge = LineString([(10, .5), (19, .5)])
    hole = LineString([(30, 29.5), (55, 29.5)])
    interior = LineString([(10, 10), (20, 10)])
    fixed, moved = split_edge([edge, hole, interior], polygon, .5)
    assert list(fixed) == [edge, hole]
    assert list(moved) == [interior]


def test_uniform_translations_in_rectangle():
    line = LineString([(0, 0), (20, 0)])
    simulations = relocate_traces([line] * 6000, DOMAIN, np.random.default_rng(471))
    starts = shapely.bounds(simulations)[:, :2]
    counts = np.histogram2d(starts[:, 0], starts[:, 1],
                           bins=(np.linspace(0, 80, 5), np.linspace(0, 100, 5)))[0]
    assert counts.sum() == len(simulations)
    expected = len(simulations) / counts.size
    assert ((counts - expected) ** 2 / expected).sum() < 35


def test_noding_preserves_observed_t_without_overlaps_and_warns():
    traces = [LineString([(10, y), (87, y)]) for y in (24, 52, 83)]
    traces += [LineString([(x, 11), (x, 92)]) for x in (35, 68)]
    original = assess(traces)
    noded = assess(unary_union(traces).geoms)
    assert original["null"]["observed"] == pytest.approx(noded["null"]["observed"], abs=1e-12)
    assert noded["shared_endpoint_junctions"] == 6
    assert any("Possible pre-noding" in message for message in noded["warnings"])
    assert noded["null"]["status"] == "complete"
    assert not original["warnings"]


def test_overlap_warns_and_abstains():
    trace = LineString([(10, 20), (90, 20)])
    overlap = LineString([(20, 20), (95, 20)])
    result = assess([trace, overlap])
    assert result["warnings"]
    assert result["null"]["status"] == "overlapping_traces_no_p_value"
    assert result["null"]["p_value"] is None


def test_contained_matches_132_numerically():
    traces = [LineString([(10, y), (90, y)]) for y in range(10, 90, 10)]
    null = assess(traces, replace(OPTIONS, null_model="contained"))["null"]
    # Captured from scaling.py at 59ae0ab with the same traces, scales and seed.
    expected = [-.049586099903, -.040007454214, -.058808967633, -.057666334720,
                -.061319137081, -.057971182892, -.059155194761, -.064882875870,
                -.069578719453, -.059099482992, -.078505264119, -.057613071582,
                -.043231112840, -.047609423885, -.045659327449, -.045512686785,
                -.119812960709, -.065549502805, -.078895695752]
    assert null["status"] == "complete"
    assert null["observed"] == pytest.approx(-.035457599330815937, abs=1e-12)
    assert null["p_value"] == .05
    np.testing.assert_allclose(null["values"], expected, rtol=0, atol=1e-12)


@pytest.mark.parametrize("tolerance", [-.001, np.nan, np.inf])
def test_invalid_edge_tolerance(tolerance):
    with pytest.raises(ValueError, match="edge tolerance"):
        replace(OPTIONS, edge_tolerance_m=tolerance).validate()


def test_recipe_round_trip_and_legacy_default():
    config = RunConfig(scaling_resolution_m=.1, scaling_edge_tolerance_m=.05)
    options = RunConfig.from_recipe(config.recipe()).scaling_options()
    assert options.null_model == "edge_fixed"
    assert options.edge_tolerance_m == .05
    old = config.recipe()
    del old["parameters"]["scaling_null_model"]
    del old["parameters"]["scaling_edge_tolerance_m"]
    assert RunConfig.from_recipe(old).scaling_options().null_model == "contained"


def test_small_type_i_regression():
    # Sample the observed interiors independently from the exact feasible
    # rectangles. The trace crossing the edge is conditioned on in every run.
    rng = np.random.default_rng(1881)
    tolerance = OPTIONS.edge_tolerance_m
    fixed = LineString([(0, 91), (58, 91)])
    rejections = 0
    lengths = [22, 38, 51, 58, 62, 68]
    for seed in range(16):
        traces = [fixed]
        for length in lengths:
            x, y = rng.uniform([tolerance, tolerance], [100 - length - tolerance, 100 - tolerance])
            traces.append(LineString([(x, y), (x + length, y)]))
        null = assess(traces, replace(OPTIONS, seed=seed))["null"]
        assert null["status"] == "complete"
        rejections += null["p_value"] <= .05
    assert rejections <= 3


def test_contained_null_is_flagged_and_edge_fixed_is_not():
    analyzer = MUSA.from_line_geometries([LineString([(1000, 1500), (9000, 6500)])], box(0, 0, 10000, 10000),
                                         "EPSG:32718", q_values=[0, 2])
    for model, flagged in (("contained", True), ("edge_fixed", False)):
        options = ScalingOptions(resolution_m=1, null_replicates=19, null_model=model)
        report = assess_lineament_scaling(analyzer, np.geomspace(10, 1000, 16), options)
        assert any("inflates false rejections" in text for text in report["warnings"]) is flagged


def test_qgis_summary_warns_about_the_contained_null():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "learning_under_test", Path(__file__).parents[1] / "qgis_plugin/learning.py")
    learning = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(learning)
    null = dict(status="complete", replicates_requested=19, values=[0.0] * 19, p_value=0.5, minimum_p=0.1)
    assert "Caution" in learning.relocation_text({**null, "null_model": "contained"})
    assert "Atención" in learning.relocation_text({**null, "null_model": "contained"}, "es")
    plain = learning.relocation_text({**null, "null_model": "edge_fixed"})
    assert "Caution" not in plain and "split" not in plain
    assert "split" in learning.relocation_text({**null, "null_model": "edge_fixed"}, junctions=2)

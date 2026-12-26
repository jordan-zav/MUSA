"""Whole-trace clipping and uniform translations with a fixed boundary subset."""

import numpy as np

from .control import check_cancelled

EDGE_TOLERANCE_M = 1e-3
# Per-trace budget per replicate. Exhaustion invalidates the test.
MAX_PROPOSALS = 400_000


def clip_trace(geometry, boundary):
    """Return all clipped pieces of one feature as a single trace."""
    from shapely.geometry import MultiLineString

    from .network import _iter_line_parts

    if geometry is None or geometry.is_empty:
        return None
    parts = []
    for line in _iter_line_parts(geometry):
        clipped = line if boundary.covers(line) else line.intersection(boundary)
        parts.extend(part for part in _iter_line_parts(clipped) if part.length > 0)
    if len(parts) == 1:
        return parts[0]
    return MultiLineString(parts) if parts else None


def split_edge(traces, boundary, tolerance):
    """Fix a whole trace if any part lies within tolerance of any polygon ring."""
    import shapely

    traces = np.asarray(traces, dtype=object)
    fixed = shapely.distance(traces, boundary.boundary) <= tolerance
    return traces[fixed], traces[~fixed]


def junction_count(traces, boundary):
    """Count interior coordinates shared by at least three part ends."""
    from collections import Counter

    from shapely.geometry import Point

    from .network import _iter_line_parts

    ends = Counter(
        tuple(part.coords[index][:2])
        for trace in traces
        for part in _iter_line_parts(trace)
        if not part.is_ring
        for index in (0, -1)
    )
    return sum(count >= 3 and boundary.contains(Point(xy)) for xy, count in ends.items())


def _shift(traces, offsets):
    import shapely

    # Affine translation preserves Z on traces that carry it.
    counts = shapely.get_num_coordinates(traces)
    coordinates = shapely.get_coordinates(traces, include_z=True)
    coordinates[:, :2] += np.repeat(offsets, counts, axis=0)
    return shapely.set_coordinates(traces.copy(), coordinates)


def relocate_traces(traces, polygon, rng, cancelled=None):
    """Draw each trace uniformly over its feasible XY translations.

    Proposals are uniform over the shift rectangle from the two bounding
    boxes. Accept the first shift covered by the full polygon, including
    its holes. Return None if any trace exhausts MAX_PROPOSALS.
    """
    import shapely

    traces = np.asarray(traces, dtype=object)
    if polygon.is_empty:
        return None
    bounds = shapely.bounds(traces)
    domain = np.asarray(polygon.bounds)
    lower = domain[:2] - bounds[:, :2]
    upper = domain[2:] - bounds[:, 2:]
    if (upper < lower).any():
        return None
    shapely.prepare(polygon)
    pending = np.arange(len(traces))
    offsets = np.zeros((len(traces), 2))
    batch = 3
    budget = MAX_PROPOSALS
    while len(pending) and budget:
        check_cancelled(cancelled)
        batch = min(batch, budget)
        indices = np.repeat(pending, batch)
        proposals = rng.uniform(lower[indices], upper[indices])
        candidates = _shift(traces[indices], proposals)
        accepted = shapely.covers(polygon, candidates).reshape(-1, batch)
        hit = accepted.any(axis=1)
        offsets[pending[hit]] = proposals.reshape(-1, batch, 2)[hit, accepted[hit].argmax(axis=1)]
        pending = pending[~hit]
        budget -= batch
        batch = min(batch * 2, max(1, 20_000 // max(1, len(pending))))
    return None if len(pending) else _shift(traces, offsets)

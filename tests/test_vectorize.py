import numpy as np

from inkready.vectorize import simplify_polylines, trace_boundaries


def test_square_region_is_one_closed_loop():
    labels = np.ones((20, 20), np.int32)
    labels[5:15, 5:15] = 2
    paths = trace_boundaries(labels)
    assert len(paths) == 1
    path = paths[0]
    assert path.closed
    assert path.length() == 40
    xs = set(path.points[:, 0].astype(int))
    ys = set(path.points[:, 1].astype(int))
    assert xs == {5, 15} or {5, 15}.issubset(xs)
    assert {5, 15}.issubset(ys)


def test_shared_edge_is_traced_once():
    labels = np.ones((8, 10), np.int32)
    labels[:, 5:] = 2
    paths = trace_boundaries(labels)
    assert len(paths) == 1
    assert paths[0].closed is False
    assert paths[0].length() == 8


def test_tiny_closed_loop_is_discarded():
    labels = np.zeros((12, 12), np.int32)
    labels[5:7, 5:7] = 1
    paths = simplify_polylines(
        trace_boundaries(labels), epsilon=0.5, min_length=1, min_loop_area=30
    )
    assert paths == []

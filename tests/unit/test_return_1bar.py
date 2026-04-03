from core.analysis.features.return_1bar import Return1Bar, compute_return_1bar


def test_compute_return_1bar():
    r = compute_return_1bar([100.0, 110.0])
    assert r is not None
    assert isinstance(r, Return1Bar)
    assert round(r.ratio, 6) == 0.1


def test_compute_return_1bar_short():
    assert compute_return_1bar([1.0]) is None

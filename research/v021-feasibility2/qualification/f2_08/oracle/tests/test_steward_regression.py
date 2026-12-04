import pytest
from packaging._ranges import LowerBound, UpperBound, NEG_INF, POS_INF


@pytest.mark.parametrize("constructor,sentinel", [(LowerBound, NEG_INF), (UpperBound, POS_INF)])
def test_unbounded_equivalence(constructor, sentinel):
    a, b = constructor(None, True), constructor(None, False)
    assert a == b == sentinel  # Q2:S1
    assert hash(a) == hash(sentinel)  # Q2:S1
    assert len({a, sentinel}) == 1  # Q2:S1


@pytest.mark.parametrize("constructor", [LowerBound, UpperBound])
def test_unbounded_order(constructor):
    a, b = constructor(None, True), constructor(None, False)
    assert (a < b, a > b, a <= b, a >= b) == (False, False, True, True)  # Q2:S2
    assert (b < a, b > a, b <= a, b >= a) == (False, False, True, True)  # Q2:S2

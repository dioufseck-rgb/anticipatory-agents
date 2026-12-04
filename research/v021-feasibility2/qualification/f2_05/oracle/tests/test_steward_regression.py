import pytest
from packaging.requirements import Requirement


@pytest.mark.parametrize("left,right,rule", [
    ("foo==1.0.0", "foo==1.0.0.0", "S1"),
    ("foo>=1.0", "foo>=1.0.0", "S1"),
    ('foo[a]==1.0.0; python_version>="3.8"', 'foo[a]==1.0.0.0; python_version>="3.8"', "S2"),
])
def test_equivalent_requirement_hashes(left, right, rule):
    a, b = Requirement(left), Requirement(right)
    assert a == b  # Q2:S1,S2
    assert hash(a) == hash(b)  # Q2:S1,S2
    assert str(a) != str(b)  # Q2:S3

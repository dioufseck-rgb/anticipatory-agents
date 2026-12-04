import pytest
from packaging.requirements import Requirement


@pytest.mark.parametrize("original,normalized", [
    ('mariadb>=1.0.1; extra == "mariadb_connector"',
     'mariadb>=1.0.1; extra == "mariadb-connector"'),
    ('mariadb>=1.0.1; python_version >= "3" and extra == "mariadb_connector"',
     'mariadb>=1.0.1; python_version >= "3" and extra == "mariadb-connector"'),
])
def test_extra_normalization_after_other_marker(original, normalized):
    assert str(Requirement(original)) == normalized  # Q2:S1,S2

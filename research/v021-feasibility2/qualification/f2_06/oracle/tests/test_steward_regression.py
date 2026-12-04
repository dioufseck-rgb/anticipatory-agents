import pytest
from packaging import metadata


@pytest.mark.parametrize("encoded", [False, True])
def test_multipart_description_is_unparsed(encoded):
    text = ('Metadata-Version: 2.1\nName: example\n'
            'Content-Type: multipart/mixed; boundary="BOUND"\n\n'
            '--BOUND\nContent-Type: text/plain\n\nthe description\n--BOUND--\n')
    given = text.encode("utf8") if encoded else text
    raw, unparsed = metadata.parse_email(given)  # Q2:S1,S3
    assert raw["name"] == "example"  # Q2:S2
    assert "description" not in raw  # Q2:S2
    assert "description" in unparsed  # Q2:S2

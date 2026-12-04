import pytest
from packaging import tags
from packaging.utils import InvalidWheelFilename, parse_wheel_filename


@pytest.mark.parametrize("text", ["-none-any", "py3--any", "py3-none-", "py3.-none-any", "py3-none-any.", "--"])
def test_empty_tag_component(text):
    # ValueError is available at the base. The base therefore fails behaviorally
    # (DID NOT RAISE), rather than failing to import a newly required API.
    with pytest.raises(ValueError) as caught:  # Q2:S1
        tags.parse_tag(text)
    assert hasattr(tags, "InvalidTag")  # Q2:S1
    assert issubclass(tags.InvalidTag, ValueError)  # Q2:S1
    assert isinstance(caught.value, tags.InvalidTag)  # Q2:S1


@pytest.mark.parametrize("filename", ["foo-1.0--none-any.whl", "foo-1.0-py3-none-.whl", "foo-1.0-py3.-none-any.whl"])
def test_empty_wheel_component(filename):
    with pytest.raises(InvalidWheelFilename):  # Q2:S2
        parse_wheel_filename(filename)

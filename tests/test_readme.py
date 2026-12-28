import re
from pathlib import Path


README = Path(__file__).parents[1] / "README.md"


def test_readme():
    """The examples follow each other, and check their own results."""
    blocks = re.findall(
        r"^```python\n(.*?)^```", README.read_text(), re.M | re.S)
    assert blocks
    exec("\n".join(blocks), {"__name__": "readme"})

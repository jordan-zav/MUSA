"""Keep every version and release date shown to users in step."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _match(name, pattern):
    return re.search(pattern, (ROOT / name).read_text(encoding="utf-8"), re.MULTILINE).group(1)


def test_release_metadata_agree():
    # Zenodo reads .zenodo.json in preference to CITATION.cff.
    zenodo = json.loads((ROOT / ".zenodo.json").read_text(encoding="utf-8"))
    version = _match("pyproject.toml", r'^version = "([^"]+)"')
    assert zenodo["version"] == version
    assert _match("CITATION.cff", r'^version: "([^"]+)"') == version
    assert _match("qgis_plugin/metadata.txt", r"^version=(\S+)") == version
    assert zenodo["publication_date"] == _match("CITATION.cff", r'^date-released: "([^"]+)"')

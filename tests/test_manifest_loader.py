from __future__ import annotations

from pathlib import Path

import pytest

from brown_agents.agents.manifest import load_all_manifests, load_manifest
from brown_agents.errors import ManifestError

pytest.importorskip("yaml")

MANIFESTS_DIR = Path(__file__).resolve().parent.parent / "src" / "brown_agents" / "manifests"


def test_load_all_canonical_manifests():
    manifests = load_all_manifests(MANIFESTS_DIR)
    expected = {
        "threat_hunter",
        "detection_engineer",
        "incident_triage",
        "report_writer",
        "memory_retriever",
    }
    assert expected.issubset(manifests.keys())
    for m in manifests.values():
        assert m.safety_profile in ("defensive", "redteam-scoped")


def test_invalid_manifest_rejected(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x\nrole: y\nsafety_profile: wild-west\n")
    with pytest.raises(ManifestError):
        load_manifest(bad)


def test_missing_required_field(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x\n")
    with pytest.raises(ManifestError):
        load_manifest(bad)

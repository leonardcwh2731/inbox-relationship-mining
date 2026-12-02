"""The committed fixtures produce exactly the labels the generator wrote."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from inbox_mining.filters import FREE_MAIL_DOMAINS
from inbox_mining.judge import MockJudge
from inbox_mining.pipeline import mine_relationships
from inbox_mining.sources import load_fixture_sources

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


def test_sample_mailbox_matches_labels():
    config = json.loads((SAMPLE / "config.json").read_text())
    mail, calendar = load_fixture_sources(SAMPLE)
    result = mine_relationships(
        config["client_addresses"], mail, calendar, judge=MockJudge(),
        free_mail_domains=FREE_MAIL_DOMAINS | set(config["extra_free_mail_domains"]),
    )
    expected = config["expected"]
    kept = {a for r in result.relationships for a in r.addresses}
    assert kept == {a for a, v in expected.items() if v == "kept"}
    assert result.rejections == Counter(v for v in expected.values() if v != "kept")
    by_address = {a: r for r in result.relationships for a in r.addresses}
    old, new = config["same_person_addresses"]
    assert by_address[old] is by_address[new]
    twin_a, twin_b = config["same_name_different_people"]
    assert by_address[twin_a] is not by_address[twin_b]

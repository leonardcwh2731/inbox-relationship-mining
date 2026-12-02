from __future__ import annotations

import pytest

from inbox_mining.names import address_belongs_to, clean_display_name, pick_display_name


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Jane Roe", "Jane Roe"),
        ("Roe, Jane", "Jane Roe"),
        ('"Roe, Jane"', "Jane Roe"),
        ("Jane Roe (Acme Studio)", "Jane Roe"),
        ("Jane Roe via Scheduler", "Jane Roe"),
        ("Jane Roe | Head of Brand", "Jane Roe"),
        ("Dr. Jane Roe", "Jane Roe"),
        ("jane roe", "Jane Roe"),
        ("Jane", ""),
        ("Acme Studio Team", ""),
        ("Accounts Payable", ""),
        ("jane.roe@acme.example.com", ""),
        ("Room 4B", ""),
        ("", ""),
    ],
)
def test_clean_display_name_keeps_only_real_full_names(raw, expected):
    assert clean_display_name(raw) == expected


def test_pick_display_name_prefers_most_common_clean_name():
    names = ["Jane Roe", "Acme Team", "Roe, Jane", "J. Roe", "Jane"]
    assert pick_display_name(names) == "Jane Roe"
    assert pick_display_name(["Acme Team", "Jane"]) == ""


def test_address_belongs_to_name():
    assert address_belongs_to("jane.roe@a.example.com", "Jane Roe")
    assert address_belongs_to("jroe@a.example.com", "Jane Roe")
    assert address_belongs_to("jr@a.example.com", "Jane Roe")
    assert not address_belongs_to("m.kline@a.example.com", "Jane Roe")

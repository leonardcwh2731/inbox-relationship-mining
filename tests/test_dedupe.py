"""One person across several addresses, and two people who share a name."""

from __future__ import annotations

from conftest import CLIENT, ListMail, msg

from inbox_mining.pipeline import mine_relationships


def run(messages):
    return mine_relationships([CLIENT], ListMail(messages))


def test_job_changer_merges_with_first_seen_and_last_touch():
    old, new = "jane.roe@old-co.example.com", "jane.roe@new-co.example.com"
    result = run([
        msg(f'"Roe, Jane" <{old}>', [CLIENT], when="2019-02-01"),
        msg(CLIENT, [old], when="2020-06-01"),
        msg(f"Jane Roe <{new}>", [CLIENT], when="2023-04-01"),
        msg(CLIENT, [new], when="2025-01-10"),
    ])
    assert len(result.relationships) == 1
    person = result.relationships[0]
    assert person.name == "Jane Roe"
    assert person.first_seen_email == old
    assert person.last_touch_email == new
    assert person.moved_on
    assert result.merged_addresses == 1


def test_came_back_to_the_first_address_is_one_person_not_moved():
    a, b = "jane.roe@first.example.com", "jane.roe@second.example.com"
    result = run([
        msg(f"Jane Roe <{a}>", [CLIENT], when="2018-01-01"),
        msg(f"Jane Roe <{b}>", [CLIENT], when="2020-01-01"),
        msg(f"Jane Roe <{a}>", [CLIENT], when="2024-01-01"),
    ])
    assert len(result.relationships) == 1
    assert not result.relationships[0].moved_on


def test_same_name_active_at_two_companies_at_once_stays_split():
    a, b = "john.smith@alpha.example.com", "john.smith@beta.example.com"
    messages = []
    for month in range(1, 7):
        when = f"2024-{month:02d}-10"
        messages += [msg(f"John Smith <{a}>", [CLIENT], when=when),
                     msg(f"John Smith <{b}>", [CLIENT], when=when)]
    result = run(messages)
    assert len(result.relationships) == 2


def test_mislabelled_header_name_does_not_merge_a_colleague():
    # A colleague's address shown with the person's name must not be folded in.
    result = run([
        msg("Jane Roe <jane.roe@acme.example.com>", [CLIENT], when="2020-01-01"),
        msg("Jane Roe <m.kline@other.example.com>", [CLIENT], when="2023-01-01"),
    ])
    assert len(result.relationships) == 2


def test_unnamed_address_gets_a_name_guessed_from_the_local_part():
    result = run([msg("Acme Studio Team <sam.lee@acme.example.com>", [CLIENT])])
    assert result.relationships[0].name == "Sam Lee"

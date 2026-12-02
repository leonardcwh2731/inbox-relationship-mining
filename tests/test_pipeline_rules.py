"""The screening rules, each on the smallest mailbox that shows it."""

from __future__ import annotations

from conftest import CLIENT, ListCalendar, ListMail, crowd, event, msg

from inbox_mining.judge import MockJudge
from inbox_mining.pipeline import mine_relationships

JANE = "Jane Roe <jane.roe@acme.example.com>"
JANE_ADDR = "jane.roe@acme.example.com"
FREE = {"freemail.example.com"}


def run(messages, events=(), **kw):
    return mine_relationships([CLIENT], ListMail(list(messages)), ListCalendar(list(events)), **kw)


def kept(result):
    return {a for r in result.relationships for a in r.addresses}


def test_contact_who_wrote_is_kept():
    result = run([msg(JANE, [CLIENT])])
    assert kept(result) == {JANE_ADDR}


def test_client_writing_on_the_to_line_is_reciprocity():
    result = run([msg(CLIENT, [JANE])])
    assert kept(result) == {JANE_ADDR}


def test_cc_only_contact_is_rejected():
    other = "Sam Lee <sam.lee@acme.example.com>"
    result = run([msg(CLIENT, [other], cc=[JANE]) for _ in range(5)])
    assert JANE_ADDR not in kept(result)
    assert result.rejections["no_reciprocity"] == 1


def test_draft_is_never_evidence():
    result = run([msg(CLIENT, [JANE], labels=["DRAFT"])])
    assert kept(result) == set()
    assert result.rejections["drafts_only"] == 1
    assert result.stats.drafts_excluded == 1
    assert result.stats.messages_scanned == 0


def test_cap_is_per_message_not_per_thread():
    """A 30-person invite with small internal replies on the SAME thread.

    A per-thread test sees the small replies and keeps everyone on the invite.
    The per-message test rejects them, because none of them is on a small message.
    """
    teammate = "pat.kim@studio.example.com"
    invitees = crowd(29)
    thread = [msg(CLIENT, invitees + [teammate], thread="t1")]
    thread += [msg(teammate, [CLIENT], thread="t1", when="2024-03-02") for _ in range(3)]
    result = run(thread)
    assert kept(result) == set()
    assert result.rejections["mass_distribution_only"] == 29


def test_blast_recipient_with_real_conversation_elsewhere_is_kept():
    invitees = crowd(29) + [JANE_ADDR]
    result = run([msg(CLIENT, invitees), msg(JANE, [CLIENT], when="2024-05-01")])
    assert JANE_ADDR in kept(result)


def test_small_meeting_counts_large_meeting_does_not():
    small = run([], [event([CLIENT, JANE_ADDR, "sam.lee@acme.example.com"])])
    assert JANE_ADDR in kept(small)
    seminar = run([], [event([CLIENT, JANE_ADDR] + crowd(25))])
    assert JANE_ADDR not in kept(seminar)
    assert seminar.rejections["mass_distribution_only"] == 26


def test_cancelled_meeting_is_ignored():
    result = run([], [event([CLIENT, JANE_ADDR], status="cancelled")])
    assert result.stats.addresses_seen == 0
    assert result.stats.events_cancelled == 1


def test_person_looking_newsletter_is_rejected_unless_client_wrote_to_them():
    bulk = [msg(JANE, [CLIENT], List_Unsubscribe="<mailto:u>") for _ in range(3)]
    assert run(bulk).rejections["newsletter_sender"] == 1
    assert JANE_ADDR in kept(run(bulk + [msg(CLIENT, [JANE])]))


def test_role_automated_freemail_and_internal_are_rejected_with_reasons():
    messages = [
        msg("info@acme.example.com", [CLIENT]),
        msg(CLIENT, ["info@acme.example.com"]),
        msg("Updates <no-reply@acme.example.com>", [CLIENT]),
        msg("Jo Park <jo.park@freemail.example.com>", [CLIENT]),
        msg(CLIENT, ["Jo Park <jo.park@freemail.example.com>"]),
        msg("Pat Kim <pat.kim@studio.example.com>", [CLIENT]),
    ]
    result = run(messages, free_mail_domains=FREE)
    assert kept(result) == set()
    assert dict(result.rejections) == {
        "role_mailbox": 1,
        "automated_sender": 1,
        "personal_free_mail": 1,
        "internal_colleague": 1,
    }


def test_rules_fire_in_order_and_each_address_is_counted_once():
    # A role mailbox on a free-mail domain is reported as a role mailbox, once.
    result = run([msg("support@freemail.example.com", [CLIENT])], free_mail_domains=FREE)
    assert dict(result.rejections) == {"role_mailbox": 1}
    assert sum(result.rejections.values()) + len(kept(result)) == result.stats.addresses_seen


def test_judge_can_only_remove():
    messages = [msg("Design List <design-list@acme.example.com>", [CLIENT]), msg(JANE, [CLIENT])]
    result = run(messages, judge=MockJudge())
    assert kept(result) == {JANE_ADDR}
    assert result.rejections["judged_not_a_person"] == 1


def test_custom_free_mail_list_replaces_default():
    messages = [msg("Jo Park <jo.park@regional-isp.example.com>", [CLIENT])]
    assert kept(run(messages)) == {"jo.park@regional-isp.example.com"}
    result = run(messages, free_mail_domains={"regional-isp.example.com"})
    assert result.rejections["personal_free_mail"] == 1

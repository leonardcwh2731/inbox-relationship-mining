from __future__ import annotations

from conftest import CLIENT, crowd, msg

from inbox_mining.filters import (
    FREE_MAIL_DOMAINS,
    has_bulk_markers,
    is_automated_address,
    is_blast_message,
    is_free_mail,
    is_role_mailbox,
)


def test_default_list_covers_consumer_mail_and_isps():
    assert {"gmail.com", "yahoo.com", "outlook.com", "comcast.net"} <= FREE_MAIL_DOMAINS


def test_free_mail_is_an_exact_domain_match():
    domains = frozenset({"freemail.example.com"})
    assert is_free_mail("jo.park@freemail.example.com", domains)
    assert is_free_mail("Jo.Park@FreeMail.Example.com", domains)
    assert not is_free_mail("jo.park@notfreemail.example.com", domains)
    assert not is_free_mail("jo.park@freemail.example.com.acme.example.com", domains)


def test_role_mailboxes_including_suffixed_variants():
    assert is_role_mailbox("info@acme.example.com")
    assert is_role_mailbox("billing.us@acme.example.com")
    assert not is_role_mailbox("infoworks@acme.example.com")
    assert not is_role_mailbox("jane.roe@acme.example.com")


def test_automated_senders_and_tracking_aliases():
    assert is_automated_address("no-reply@acme.example.com")
    assert is_automated_address("notifications.team@acme.example.com")
    assert is_automated_address("a7f3c9e1b2d4f6a8c0e2b4d6@acme.example.com")
    assert not is_automated_address("jane.roe@acme.example.com")


def test_bulk_markers_come_from_headers_only():
    assert has_bulk_markers(msg("x@a.example.com", [CLIENT], List_Unsubscribe="<mailto:u>"))
    assert has_bulk_markers(msg("x@a.example.com", [CLIENT], Precedence="bulk"))
    assert has_bulk_markers(msg("x@a.example.com", [CLIENT], Auto_Submitted="auto-replied"))
    assert not has_bulk_markers(msg("x@a.example.com", [CLIENT], Auto_Submitted="no"))
    assert not has_bulk_markers(msg("x@a.example.com", [CLIENT]))


def test_blast_cap_counts_to_and_cc_on_one_message():
    assert not is_blast_message(msg(CLIENT, crowd(15), cc=crowd(5, "b.example.com")))
    assert is_blast_message(msg(CLIENT, crowd(15), cc=crowd(6, "b.example.com")))

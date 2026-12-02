"""Generate the synthetic mailbox in data/sample/.

Every name comes from Faker with a fixed seed and every address sits under the
reserved example.com domain. The mailbox mixes real relationships with the
noise the pipeline has to remove: blasts, a big invite thread with small
internal replies, newsletters, role mailboxes, a Cc-only contact, an unsent
draft, personal free-mail, a person with two addresses, and two different
people who share a name.

Run:  python scripts/make_sample_data.py
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from faker import Faker

SEED = 2731
OUT = Path(__file__).resolve().parent.parent / "data" / "sample"

fake = Faker("en_US")
Faker.seed(SEED)
rng = random.Random(SEED)

CLIENT_DOMAIN = "harborlight.example.com"
FREE_MAIL_STANDINS = ["freemail.example.com", "isp-mail.example.com"]
COMPANIES = [
    "acme-studio", "bluepeak-foods", "northgate-retail", "cobalt-labs", "meridian-health",
    "summit-outdoor", "lumen-apparel", "keystone-media", "brightwater-bank", "orchard-coffee",
    "atlas-logistics", "redfern-games", "silverline-travel", "copperleaf-home",
]

messages: List[dict] = []
events: List[dict] = []
expected: Dict[str, str] = {}  # address -> expected outcome ("kept" or a rejection reason)
_ids = {"m": 0, "t": 0, "e": 0}


def _next(kind: str) -> str:
    _ids[kind] += 1
    return f"{kind}{_ids[kind]:05d}"


def person(domain: str, first: Optional[str] = None, last: Optional[str] = None) -> dict:
    """A fake person. Surnames are unique unless given, so names only collide on purpose."""
    first = first or fake.first_name()
    last = last or fake.unique.last_name()
    local = f"{first}.{last}".lower().replace("'", "")
    return {"name": f"{first} {last}", "email": f"{local}@{domain}", "first": first, "last": last}


def company_domain(slug: str) -> str:
    return f"{slug}.example.com"


def fmt(p: dict, style: str = "plain") -> str:
    if style == "last_first":
        return f'"{p["last"]}, {p["first"]}" <{p["email"]}>'
    if style == "bare":
        return p["email"]
    return f'{p["name"]} <{p["email"]}>'


def when(start: datetime, end: datetime) -> datetime:
    span = int((end - start).total_seconds())
    return start + timedelta(seconds=rng.randint(0, span))


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def add_message(
    sender: str,
    to: List[str],
    date: datetime,
    subject: str,
    cc: Optional[List[str]] = None,
    thread: Optional[str] = None,
    extra: Optional[dict] = None,
    labels: Optional[List[str]] = None,
) -> str:
    thread = thread or _next("t")
    headers = {"From": sender, "To": ", ".join(to), "Date": iso(date), "Subject": subject}
    if cc:
        headers["Cc"] = ", ".join(cc)
    headers.update(extra or {})
    messages.append({
        "id": _next("m"), "thread_id": thread, "date": iso(date),
        "headers": headers, "labels": labels or ["INBOX"],
    })
    return thread


def add_event(attendees: List[dict], date: datetime, status: str = "confirmed") -> None:
    events.append({
        "id": _next("e"), "start": iso(date), "status": status,
        "attendees": [{"email": a["email"], "displayName": a.get("name", "")} for a in attendees],
    })


def conversation(client: dict, contact: dict, start: datetime, end: datetime, n: int,
                 style: str = "plain") -> None:
    """A real back-and-forth: alternating client sends and contact replies in a few threads."""
    for _ in range(max(1, n // 3)):
        thread = None
        d = when(start, end)
        for i in range(3):
            if i % 2 == 0:
                thread = add_message(fmt(client), [fmt(contact, style)], d,
                                     fake.catch_phrase(), thread=thread)
            else:
                thread = add_message(fmt(contact, style), [fmt(client)], d,
                                     "Re: " + fake.bs(), thread=thread)
            d += timedelta(days=rng.randint(1, 6))


def build() -> dict:
    t0, t1 = datetime(2016, 1, 1), datetime(2026, 10, 31)
    client = person(CLIENT_DOMAIN)
    teammate = person(CLIENT_DOMAIN)
    expected[teammate["email"]] = "internal_colleague"

    # 1. Real two-way relationships across the client's career.
    for _ in range(14):
        c = person(company_domain(rng.choice(COMPANIES)))
        conversation(client, c, t0, t1, rng.randint(3, 12))
        expected[c["email"]] = "kept"

    # 2. One person, two work addresses: left one company, joined another.
    mover_first, mover_last = fake.first_name(), fake.unique.last_name()
    old = person(company_domain("cobalt-labs"), mover_first, mover_last)
    new = person(company_domain("redfern-games"), mover_first, mover_last)
    conversation(client, old, datetime(2018, 3, 1), datetime(2021, 11, 30), 9, style="last_first")
    conversation(client, new, datetime(2022, 6, 1), datetime(2026, 9, 30), 6)
    expected[old["email"]] = "kept"
    expected[new["email"]] = "kept"

    # 3. Two different people who share a name, busy at two companies at the same time.
    twin_first, twin_last = fake.first_name(), fake.unique.last_name()
    twin_a = person(company_domain("meridian-health"), twin_first, twin_last)
    twin_b = person(company_domain("orchard-coffee"), twin_first, twin_last)
    for quarter in range(10):
        d = datetime(2023, 1, 15) + timedelta(days=91 * quarter)
        for twin in (twin_a, twin_b):
            add_message(fmt(client), [fmt(twin)], d, fake.catch_phrase())
            add_message(fmt(twin), [fmt(client)], d + timedelta(days=2), "Re: " + fake.bs())
    expected[twin_a["email"]] = "kept"
    expected[twin_b["email"]] = "kept"

    # 4. One-way, but still reciprocal: they wrote in / the client wrote to them.
    inbound = person(company_domain("summit-outdoor"))
    add_message(fmt(inbound), [fmt(client)], when(t0, t1), "Intro from a mutual friend")
    expected[inbound["email"]] = "kept"
    outbound = person(company_domain("lumen-apparel"))
    add_message(fmt(client), [fmt(outbound)], when(t0, t1), "Following up on the pitch")
    expected[outbound["email"]] = "kept"

    # 5. Met in a small real meeting, never emailed.
    met = person(company_domain("keystone-media"))
    add_event([client, met, teammate], when(t0, t1))
    expected[met["email"]] = "kept"

    # 6. Cc-only: copied on several threads, never wrote, never on the To line.
    cc_only = person(company_domain("brightwater-bank"))
    anchor = person(company_domain("brightwater-bank"))
    for _ in range(4):
        add_message(fmt(client), [fmt(anchor)], when(t0, t1), fake.catch_phrase(),
                    cc=[fmt(cc_only)])
    expected[anchor["email"]] = "kept"
    expected[cc_only["email"]] = "no_reciprocity"

    # 7. Only ever in an unsent draft.
    drafted = person(company_domain("silverline-travel"))
    add_message(fmt(client), [fmt(drafted)], when(t0, t1), "Quick idea", labels=["DRAFT"])
    expected[drafted["email"]] = "drafts_only"

    # 8. Campaign blasts: 45 recipients per send.
    blast_list = [person(company_domain(rng.choice(COMPANIES))) for _ in range(45)]
    for subject in ("Our 2024 reel is live", "Holiday hours"):
        add_message(fmt(client), [fmt(p) for p in blast_list], when(t0, t1), subject)
    for p in blast_list:
        expected[p["email"]] = "mass_distribution_only"

    # 9. Big invite thread (30 recipients) with small internal replies on the same thread.
    invitees = [person(company_domain(rng.choice(COMPANIES))) for _ in range(29)]
    d = when(datetime(2024, 1, 1), datetime(2024, 6, 1))
    thread = add_message(fmt(client), [fmt(p) for p in invitees + [teammate]], d,
                         "Invite: studio open house")
    for _ in range(4):
        d += timedelta(hours=rng.randint(2, 30))
        add_message(fmt(teammate), [fmt(client)], d, "Re: Invite: studio open house",
                    thread=thread)
        add_message(fmt(client), [fmt(teammate)], d + timedelta(hours=1),
                    "Re: Invite: studio open house", thread=thread)
    for p in invitees:
        expected[p["email"]] = "mass_distribution_only"
    # ...except one invitee who also has a real conversation elsewhere.
    real_invitee = invitees[0]
    conversation(client, real_invitee, t0, t1, 3)
    expected[real_invitee["email"]] = "kept"

    # 10. Newsletters: an obvious one, and one that looks like a person.
    unsub = {"List-Unsubscribe": "<mailto:unsubscribe@example.com>", "Precedence": "bulk"}
    for _ in range(8):
        add_message(f"Studio Weekly <newsletter@{company_domain('keystone-media')}>",
                    [fmt(client)], when(t0, t1), "This week in design", extra=unsub)
    looks_human = person(company_domain("trendletter"))
    for _ in range(6):
        add_message(fmt(looks_human), [fmt(client)], when(t0, t1), "Trends you missed",
                    extra=unsub)
    expected[f"newsletter@{company_domain('keystone-media')}"] = "automated_sender"
    expected[looks_human["email"]] = "newsletter_sender"

    # 11. Role mailboxes the client really wrote to.
    for local, slug in (("billing", "atlas-logistics"), ("info", "copperleaf-home"),
                        ("hello", "orchard-coffee")):
        addr = f"{local}@{company_domain(slug)}"
        add_message(fmt(client), [addr], when(t0, t1), "Invoice question")
        add_message(f"Accounts Team <{addr}>", [fmt(client)], when(t0, t1), "Re: Invoice")
        expected[addr] = "role_mailbox"

    # 12. Automated senders.
    for addr in (f"no-reply@{company_domain('atlas-logistics')}",
                 f"notifications@{company_domain('cobalt-labs')}",
                 f"a7f3c9e1b2d4f6a8c0e2b4d6@{company_domain('northgate-retail')}"):
        add_message(f"Updates <{addr}>", [fmt(client)], when(t0, t1), "Your account update")
        expected[addr] = "automated_sender"

    # 13. Personal free-mail: real people writing from consumer domains.
    for dom in FREE_MAIL_STANDINS:
        p = person(dom)
        conversation(client, p, t0, t1, 3)
        expected[p["email"]] = "personal_free_mail"

    # 14. A team display name: the address is a person, the header name is not.
    team_named = person(company_domain("acme-studio"))
    for _ in range(2):
        add_message(f"Acme Studio Team <{team_named['email']}>", [fmt(client)],
                    when(t0, t1), "Re: brief")
        add_message(fmt(client), [team_named["email"]], when(t0, t1), "Brief")
    expected[team_named["email"]] = "kept"

    # 15. A list alias a person would never type (caught by the second-opinion judge).
    alias = f"design-list@{company_domain('northgate-retail')}"
    add_message(f"Design List <{alias}>", [fmt(client)], when(t0, t1), "Monthly roundup")
    add_message(fmt(client), [alias], when(t0, t1), "Re: Monthly roundup")
    expected[alias] = "judged_not_a_person"

    # 16. Seminar-sized event only, and a cancelled meeting.
    seminar = [person(company_domain(rng.choice(COMPANIES))) for _ in range(39)]
    add_event([client] + seminar, when(t0, t1))
    for p in seminar:
        expected[p["email"]] = "mass_distribution_only"
    add_event([client, person(company_domain("bluepeak-foods"))], when(t0, t1),
              status="cancelled")

    messages.sort(key=lambda m: m["date"])
    events.sort(key=lambda e: e["start"])
    return {
        "client_addresses": [client["email"]],
        "client_name": client["name"],
        "extra_free_mail_domains": FREE_MAIL_STANDINS,
        "same_person_addresses": [old["email"], new["email"]],
        "same_name_different_people": [twin_a["email"], twin_b["email"]],
    }


def main() -> None:
    config = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "messages.json").write_text(json.dumps(messages, indent=1))
    (OUT / "events.json").write_text(json.dumps(events, indent=1))
    config["expected"] = dict(sorted(expected.items()))
    (OUT / "config.json").write_text(json.dumps(config, indent=1))
    print(f"wrote {len(messages)} messages, {len(events)} events, "
          f"{len(expected)} labelled addresses to {OUT}")


if __name__ == "__main__":
    main()

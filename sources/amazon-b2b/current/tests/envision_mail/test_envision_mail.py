"""Offline tests for scripts/envision_mail (the DRAFT WRITER, founder ruling R29): suppression fail-closed, render, intake (R24 filter),
primary email rule, company filter, daily cap, duplicates, IMAP APPEND-only sink. No network, no real mailbox, nothing is ever sent."""
import csv
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from envision_mail import company_filter, config, credential, drafts, intake, primary_rule, render, store, warm  # noqa: E402

CLEAN_BODY = "Hello {{first_name}},\n\nthe quote you asked for is ready: https://envision-connect.com/trade-enquiry/\nPlease reply with any question."
SUMMARY = "Open quote CL-1 raised by Example Ltd for toner stock, follow-up written from that record."


def row(email="buyer@example.co.uk", **kw):
    base = {"email": email, "first_name": "Sam", "company": "Example Ltd", "subject": "Your quote", "body": CLEAN_BODY,
            "basis": config.BASIS_EXISTING_CUSTOMER, "basis_evidence": "quote CL-1",
            "represented_business": "envision-connect", "relationship_business": "envision-connect",
            "evidence_system": "Quote Requests", "evidence_record_id": "CL-1", "context_summary": SUMMARY,
            "offer_evidence": "", "offer_checked_utc": ""}
    base.update(kw)
    return base


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("ENVISION_MAIL_HOME")
        os.environ["ENVISION_MAIL_HOME"] = self.tmp.name
        store.init_db()
        home = Path(self.tmp.name)  # primary-rule lists (fake other businesses: the real never-list is local to the PC and never committed)
        (home / "never_list.txt").write_text("oldco trading\noldco.example\n", encoding="utf-8")
        (home / "own_systems_envision-connect.txt").write_text("Quote Requests\n", encoding="utf-8")
        (home / "evidence_index_envision-connect.csv").write_text("system,record_id\nQuote Requests,CL-1\n", encoding="utf-8")

    def tearDown(self):
        if self.old is None:
            os.environ.pop("ENVISION_MAIL_HOME", None)
        else:
            os.environ["ENVISION_MAIL_HOME"] = self.old
        self.tmp.cleanup()

    def sync_now(self):
        store.add_unsub_tokens([])


class StoreTests(Base):
    def test_missing_db_fails_closed(self):
        os.remove(store.db_path())
        with self.assertRaises(store.SuppressionUnavailable):
            store.check_suppressed("a@example.com")

    def test_corrupt_db_fails_closed(self):
        store.db_path().write_bytes(b"not a database at all" * 50)
        with self.assertRaises(store.SuppressionUnavailable):
            store.check_suppressed("a@example.com")

    def test_wrong_schema_fails_closed(self):
        con = sqlite3.connect(store.db_path())
        con.execute("UPDATE meta SET value='9' WHERE key='schema_version'")
        con.commit(); con.close()
        with self.assertRaises(store.SuppressionUnavailable):
            store.connect_read()

    def test_missing_secret_fails_closed(self):
        os.remove(store.secret_path())
        with self.assertRaises(store.SuppressionUnavailable):
            store.check_suppressed("a@example.com")

    def test_address_domain_and_token(self):
        store.add_suppression("Gone@Example.com", "defunct", "t")
        store.add_suppression("@dead.example", "do_not_contact", "t")
        self.assertEqual(store.check_suppressed("gone@example.com"), (True, "defunct"))
        self.assertEqual(store.check_suppressed("x@dead.example"), (True, "do_not_contact"))
        self.assertEqual(store.check_suppressed("fine@example.com"), (False, ""))
        token = store.token_for("fine@example.com")
        store.add_unsub_tokens([(token, "2026-12-02T10:00:00Z")])
        self.assertEqual(store.check_suppressed("FINE@example.com"), (True, "unsubscribe"))

    def test_add_never_overwrites_and_rejects_bad_input(self):
        self.assertTrue(store.add_suppression("a@example.com", "unsubscribe", "t"))
        self.assertFalse(store.add_suppression("a@example.com", "manual", "t"))
        self.assertEqual(store.check_suppressed("a@example.com")[1], "unsubscribe")
        for bad in ("a@b.com\nBcc: x@y.com", "two@a.com,three@a.com", "no-at", "", "a b@c.com"):
            with self.assertRaises(ValueError):
                store.normalise_email(bad)
        with self.assertRaises(ValueError):
            store.add_suppression("a@example.com", "made_up", "t")

    def test_bad_tokens_ignored(self):
        self.assertEqual(store.add_unsub_tokens([("short", ""), ("Z" * 32, ""), ("a" * 32, "")]), 1)


class RenderTests(Base):
    def test_merge_utm_footer_headers(self):
        msg, ref = render.render_row(row(body=CLEAN_BODY + " And https://example.org/x."), campaign="warm-followup")
        text = msg.get_content()
        self.assertIn("Hello Sam,", text)
        self.assertIn("Envision Connect Trade Desk\nTel / WhatsApp +44 (0) 20 4646 7221 | https://wa.me/442046467221", text)
        self.assertNotIn("7888", text)  # founder R23 FINAL: the automation-only number is never shown
        self.assertEqual(config.signature("main").count("7888"), 0)

        self.assertIn("utm_source=email&utm_medium=email&utm_campaign=warm-followup&utm_content=" + ref, text)
        self.assertIn("https://example.org/x.", text)  # foreign link untouched, trailing dot kept
        self.assertIn("KvK (Chamber of Commerce) 42063966", text)
        token = store.token_for("buyer@example.co.uk")
        self.assertIn(f"{config.UNSUBSCRIBE_URL}?t={token}", text)
        self.assertNotIn("utm_", text.split("To stop these emails")[1])  # the unsubscribe link is not tagged
        self.assertIn(f"<{config.UNSUBSCRIBE_URL}?t={token}>", msg["List-Unsubscribe"])
        self.assertIn("mailto:trade@envision-connect.com", msg["List-Unsubscribe"])
        self.assertEqual(msg["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertEqual(msg["To"], "buyer@example.co.uk")
        self.assertEqual(msg["From"], "Envision Connect Trade Desk <trade@envision-connect.com>")
        self.assertEqual(msg["Reply-To"], "trade@envision-connect.com")
        self.assertEqual(msg["X-Unsent"], "1")

    def test_automation_only_number_is_refused_in_every_form(self):
        for form in ("+44 7888 659535", "07888 659535", "+447888659535", "https://wa.me/447888659535", "+44 (0) 7888-659-535", "7888659535"):
            with self.assertRaises(render.RenderError):
                render.render_row(row(body=CLEAN_BODY + " WhatsApp " + form + "."), campaign="warm-followup")
        self.assertFalse(config.contains_forbidden_phone("Tel / WhatsApp +44 (0) 20 4646 7221 | https://wa.me/442046467221"))  # negative control

    def test_existing_utm_replaced(self):
        out = render.tag_links("go https://envision-connect.com/a?utm_source=x&k=1#f now", "c1", "sabc")
        self.assertIn("k=1", out); self.assertEqual(out.count("utm_source="), 1); self.assertIn("utm_source=email", out); self.assertIn("#f", out)

    def test_lookalike_hosts_not_tagged(self):
        for url in ("https://envision-connect.com.evil.example/x", "https://notenvision-connect.com/x", "https://example.com/envision-connect.com"):
            self.assertEqual(render.tag_links(url, "c1", "sabc"), url)

    def test_unknown_basis_refused(self):
        for basis in ("unknown", "", "legitimate_interest", None):
            with self.assertRaises(render.RenderError):
                render.render_row(row(basis=basis), campaign="c1")
        with self.assertRaises(render.RenderError):
            render.render_row(row(basis_evidence=" "), campaign="c1")

    def test_unfilled_and_unknown_merge_fields_refused(self):
        with self.assertRaises(render.RenderError):
            render.render_row(row(first_name=""), campaign="c1")
        with self.assertRaises(render.RenderError):
            render.render_row(row(body="Hi {{secret}}"), campaign="c1")

    def test_header_injection_refused(self):
        with self.assertRaises(render.RenderError):
            render.render_row(row(subject="Hi\nBcc: x@y.com"), campaign="c1")
        with self.assertRaises(render.RenderError):
            render.render_row(row(first_name="Sam\r\nBcc: x@y.com"), campaign="c1")
        with self.assertRaises(render.RenderError):
            render.render_row(row(), campaign="Bad Campaign")


def _orig_headers(msgid):
    return ["--B", "Content-Type: text/rfc822-headers", "", f"Message-ID: {msgid}", "Subject: Your quote", ""]


def make_bounce(recipient, status, action="failed", subject="Undelivered Mail Returned to Sender", orig="<unrelated@elsewhere.example>"):
    lines = [
        "From: MAILER-DAEMON@secureserver.net", "To: sales@envision-connect.com", f"Subject: {subject}", "MIME-Version: 1.0",
        'Content-Type: multipart/report; report-type=delivery-status; boundary="B"', "",
        "--B", "Content-Type: text/plain", "", "Your message could not be delivered.",
        "--B", "Content-Type: message/delivery-status", "", "Reporting-MTA: dns; x", "",
        f"Final-Recipient: rfc822; {recipient}", f"Action: {action}", f"Status: {status}", "",
    ] + _orig_headers(orig) + ["--B--", ""]
    return "\n".join(lines).encode()


def make_multi_dsn(blocks, orig="<unrelated@elsewhere.example>"):
    """blocks: list of (recipient, status) in ONE delivery-status part."""
    head = ["From: MAILER-DAEMON@secureserver.net", "To: sales@envision-connect.com", "Subject: Undelivered Mail Returned to Sender", "MIME-Version: 1.0",
            'Content-Type: multipart/report; report-type=delivery-status; boundary="B"', "",
            "--B", "Content-Type: text/plain", "", "Could not be delivered.",
            "--B", "Content-Type: message/delivery-status", "", "Reporting-MTA: dns; x", ""]
    for who, status in blocks:
        head += [f"Final-Recipient: rfc822; {who}", "Action: failed", f"Status: {status}", ""]
    head += _orig_headers(orig) + ["--B--", ""]
    return "\n".join(head).encode()


class IntakeTests(Base):
    def folder(self, **files):
        d = Path(self.tmp.name) / "mail"; d.mkdir(exist_ok=True)
        for name, data in files.items():
            (d / f"{name}.eml").write_bytes(data)
        return d

    def ours(self, addr, status="sent"):
        """Record a draft of ours to addr in the ledger (as if the founder sent it); returns its Message-ID."""
        msg, ref = render.render_row(row(addr), campaign="c1")
        con = store.connect_write()
        try:
            store.record_draft(con, ref, addr, "c1", status, "b", "e", str(msg["Message-ID"]), store.token_for(addr), str(msg["Subject"]), "b1", "utm", "trade", "")
        finally:
            con.close()
        return str(msg["Message-ID"])

    def reply(self, sender_addr, body, subject="Re: Your quote", irt=None, to=config.MAILBOXES["trade"]["address"]):
        m = EmailMessage(); m["From"] = sender_addr; m["To"] = to; m["Subject"] = subject
        if irt:
            m["In-Reply-To"] = irt; m["References"] = irt
        m.set_content(body)
        return bytes(m)

    def stop_files(self, texts, subject="Re: Your quote", prefix="w"):
        files = {}
        for n, body in enumerate(texts):
            addr = f"{prefix}{n}@example.com"
            files[f"m{n}"] = self.reply(addr, body, subject=subject, irt=self.ours(addr))
        return files

    def test_hard_bounce_suppressed_soft_not_policy_to_review(self):
        ids = {a: self.ours(a) for a in ("dead@example.com", "busy@example.com", "blocked@example.com", "full@example.com")}
        d = self.folder(a=make_bounce("dead@example.com", "5.1.1", orig=ids["dead@example.com"]), b=make_bounce("busy@example.com", "4.2.2", "delayed", orig=ids["busy@example.com"]),
                        c=make_bounce("blocked@example.com", "5.7.1", orig=ids["blocked@example.com"]), d=make_bounce("full@example.com", "5.2.2", orig=ids["full@example.com"]))
        report = intake.ingest_mail_dir(d)
        self.assertEqual(report["bounce_hard"], 1); self.assertEqual(report["soft"], 1)
        self.assertEqual(sorted(r["file"] for r in report["review"]), ["c.eml", "d.eml"])
        self.assertTrue(store.check_suppressed("dead@example.com")[0])
        self.assertFalse(store.check_suppressed("busy@example.com")[0])
        self.assertFalse(store.check_suppressed("blocked@example.com")[0])

    def test_bounce_of_somebody_elses_mail_is_left_alone(self):
        self.ours("someone@example.com")
        d = self.folder(a=make_bounce("customer@example.com", "5.1.1", orig="<colleague-mail-123@envision-connect.com>"))  # a colleague's mail bounced
        report = intake.ingest_mail_dir(d)
        self.assertEqual(report["bounce_unmatched"], ["a.eml"]); self.assertEqual(report["bounce_hard"], 0)
        self.assertFalse(store.check_suppressed("customer@example.com")[0])

    def test_bounce_of_our_send_naming_another_address_is_not_acted_on(self):
        mid = self.ours("real@example.com")
        d = self.folder(a=make_bounce("other@example.com", "5.1.1", orig=mid))
        self.assertEqual(intake.ingest_mail_dir(d)["bounce_unmatched"], ["a.eml"])
        self.assertFalse(store.check_suppressed("other@example.com")[0]); self.assertFalse(store.check_suppressed("real@example.com")[0])

    def test_bounce_matched_by_send_ref_header(self):
        self.ours("dead@example.com")
        con = sqlite3.connect(store.db_path()); ref = con.execute("SELECT send_ref FROM sent").fetchone()[0]; con.close()
        raw = make_bounce("dead@example.com", "5.1.1", orig="<not-ours@elsewhere.example>").decode()
        stranger_raw = raw.replace("dead@example.com", "stranger@example.com")
        marker = "Subject: Your quote" + chr(10)
        known = raw.replace(marker, marker + "X-Envision-Send-Ref: " + ref + chr(10))
        unknown = stranger_raw.replace(marker, marker + "X-Envision-Send-Ref: sdeadbeef" + chr(10))
        report = intake.ingest_mail_dir(self.folder(a=unknown.encode()))
        self.assertEqual(report["bounce_unmatched"], ["a.eml"]); self.assertFalse(store.check_suppressed("stranger@example.com")[0])
        self.assertEqual(intake.ingest_mail_dir(self.folder(b=known.encode()))["bounce_hard"], 1)
        self.assertTrue(store.check_suppressed("dead@example.com")[0])

    def test_stop_replies(self):
        files = self.stop_files(["STOP\n\n> quoted text", "Please stop emailing me, thanks", "Yes please send the price. Do not stop now."], prefix="s")
        d = self.folder(**files)
        report = intake.ingest_mail_dir(d)
        self.assertEqual(report["stop_reply"], 2); self.assertEqual(report["reply_review"], ["m2.eml"])
        self.assertTrue(store.check_suppressed("s0@example.com")[0]); self.assertTrue(store.check_suppressed("s1@example.com")[0])
        self.assertFalse(store.check_suppressed("s2@example.com")[0])

    def test_stop_in_subject_of_a_reply(self):
        addr = "subj@example.com"
        d = self.folder(a=self.reply(addr, "thanks", subject="unsubscribe", irt=self.ours(addr)))
        self.assertEqual(intake.ingest_mail_dir(d)["stop_reply"], 1); self.assertTrue(store.check_suppressed(addr)[0])

    def test_multi_recipient_dsn_every_hard_bounce_for_our_send_only(self):
        mid = self.ours("gone@example.com")
        d = self.folder(a=make_multi_dsn([("delivered@example.com", "2.0.0"), ("gone@example.com", "5.1.1"), ("gone2@example.com", "5.1.1"), ("slow@example.com", "4.4.1")], orig=mid))
        report = intake.ingest_mail_dir(d)
        # the DSN is about OUR send to gone@; blocks for other recipients do not belong to that send and are not acted on
        self.assertEqual(report["bounce_hard"], 1)
        self.assertTrue(store.check_suppressed("gone@example.com")[0])
        for other in ("delivered@example.com", "gone2@example.com", "slow@example.com"):
            self.assertFalse(store.check_suppressed(other)[0])

    def test_dsn_without_a_failed_recipient_is_reported_not_dropped(self):
        mid = self.ours("a@example.com")
        d = self.folder(a=make_multi_dsn([], orig=mid))
        self.assertEqual(intake.ingest_mail_dir(d)["unparsed"], ["a.eml"])

    def test_html_only_stop_reply(self):
        mids = {a: self.ours(a) for a in ("html@example.com", "html2@example.com")}
        m = EmailMessage(); m["From"] = "html@example.com"; m["To"] = config.MAILBOXES["trade"]["address"]; m["Subject"] = "Re: Your quote"; m["In-Reply-To"] = mids["html@example.com"]
        m.set_content("<html><body><style>p{}</style><p>STOP</p><br><blockquote>old</blockquote></body></html>", subtype="html")
        m2 = EmailMessage(); m2["From"] = "html2@example.com"; m2["To"] = config.MAILBOXES["trade"]["address"]; m2["Subject"] = "Re: Your quote"; m2["In-Reply-To"] = mids["html2@example.com"]
        m2.set_content("<div>Yes please quote &amp; send. Do not stop.</div>", subtype="html")
        d = self.folder(a=bytes(m), b=bytes(m2))
        self.assertEqual(intake.ingest_mail_dir(d)["stop_reply"], 1)
        self.assertTrue(store.check_suppressed("html@example.com")[0]); self.assertFalse(store.check_suppressed("html2@example.com")[0])

    def test_stop_in_subject_with_any_reply_prefix_case(self):
        subjects = ("RE: STOP", "Re: RE: Unsubscribe", "FW: stop", "AW: Stop", "re:stop", "Re: Please do not email me again", "RE: take us off your list", "Re: Quote - STOP emailing us")
        files = {}
        for n, subj in enumerate(subjects):
            addr = f"p{n}@example.com"
            files[f"m{n}"] = self.reply(addr, "Thank you.", subject=subj, irt=self.ours(addr))
        self.assertEqual(intake.ingest_mail_dir(self.folder(**files))["stop_reply"], 8)

    def test_opt_out_wording_beyond_the_first_word_and_quoted_footer_ignored(self):
        asks = ["Hi Sam,\n\nSTOP\n\nRegards,\nPat", "Hi,\nPlease remove me from your list.", "Thanks but take us off your mailing list", "Hello \n\nDon't email us again", "Please stop emailing us", "No more emails please"]
        keeps = ["Hello,\n\nStop by tomorrow with the quote please.\nThanks", "Yes please send the price.\nOn Tue, 1 Dec 2026, Envision wrote:\n> To stop these emails reply STOP",
                 "Thanks, quote noted.\n-----Original Message-----\nTo stop these emails reply STOP, or open: https://x",
                 "Great, send me the quote. I will not stop buying from you."]
        files = self.stop_files(asks + keeps)
        intake.ingest_mail_dir(self.folder(**files))
        for n in range(len(asks)):
            self.assertTrue(store.check_suppressed(f"w{n}@example.com")[0], asks[n])
        for n in range(len(asks), len(asks) + len(keeps)):
            self.assertFalse(store.check_suppressed(f"w{n}@example.com")[0], keeps[n - len(asks)])

    def test_ambiguous_replies_go_to_staff_review_not_guessed(self):
        files = self.stop_files(["We are not interested at present, thanks.", "Please cease all correspondence.", "Yes, send the quote."], prefix="v")
        report = intake.ingest_mail_dir(self.folder(**files))
        self.assertEqual(sorted(report["reply_review"]), ["m0.eml", "m1.eml", "m2.eml"])  # every reply that is not a clear opt-out is listed
        self.assertFalse(store.check_suppressed("v0@example.com")[0])

    def test_opt_out_phrase_table(self):
        phrases = ["Please do not email me again", "Don" + chr(0x2019) + "t contact us any more", "stop all emails", "Stop emailing", "We no longer wish to receive these",
                   "I do not want to hear from you", "Please delete my details", "Please take my email address off your mailing list.", "Please take our company off your mailing list", "Remove my address from your list", "unsubscribe me", "remove us from the list", "No more e-mails thanks", "Opt out"]
        report = intake.ingest_mail_dir(self.folder(**self.stop_files(phrases, prefix="t")))
        missed = [p for n, p in enumerate(phrases) if not store.check_suppressed(f"t{n}@example.com")[0]]
        self.assertEqual(missed, [], report)

    # --- shared sales@ mailbox: the hard filter (founder rule R24) ---
    def test_colleague_and_customer_mail_untouched_and_unread(self):
        mid = self.ours("buyer@example.com")
        colleague_in_our_thread = self.reply("sonia@envision-connect.com", "STOP unsubscribe COLLEAGUE-SECRET-BODY", irt=mid)
        customer_to_colleague = self.reply("customer@example.com", "please unsubscribe me COLLEAGUE-SECRET-BODY", subject="stop", to="sonia@envision-connect.com")
        unrelated_thread = self.reply("k.raja@envision-connect.com", "Remove me from the list COLLEAGUE-SECRET-BODY", subject="Re: stock", irt="<other-thread@elsewhere.example>")
        forwarded = self.reply("someone@else.example", "STOP COLLEAGUE-SECRET-BODY", subject="Fwd: Your quote", irt=mid)  # right thread, wrong person
        d = self.folder(a=colleague_in_our_thread, b=customer_to_colleague, c=unrelated_thread, e=forwarded)
        calls = []
        real = intake.BytesParser

        class Spy(real):
            def parsebytes(self, text, headersonly=False):
                calls.append((b"COLLEAGUE-SECRET-BODY" in text, headersonly))
                return super().parsebytes(text, headersonly=headersonly)

        intake.BytesParser = Spy
        self.addCleanup(setattr, intake, "BytesParser", real)
        report = intake.ingest_mail_dir(d)
        for addr in ("sonia@envision-connect.com", "customer@example.com", "k.raja@envision-connect.com", "someone@else.example", "buyer@example.com"):
            self.assertFalse(store.check_suppressed(addr)[0], addr)
        self.assertEqual(sorted(report["not_ours"]), ["b.eml", "c.eml"]); self.assertEqual(sorted(report["reply_review"]), ["a.eml", "e.eml"])
        self.assertTrue(calls and all(headers_only for secret, headers_only in calls if secret), "a message that is not ours was read beyond its headers")

    def test_reply_from_the_person_we_wrote_to_is_read_and_acted_on(self):
        mid = self.ours("buyer@example.com")
        d = self.folder(a=self.reply("Buyer@Example.com", "STOP", irt=mid))
        self.assertEqual(intake.ingest_mail_dir(d)["stop_reply"], 1); self.assertTrue(store.check_suppressed("buyer@example.com")[0])

    def test_stop_token_subject_suppresses_that_token_only_and_does_not_touch_sync_clock(self):
        self.ours("tok@example.com"); self.ours("keep@example.com")
        t8 = store.token_for("tok@example.com")[:8]
        d = self.folder(a=self.reply("whoever@example.com", "", subject=f"STOP {t8}"), b=self.reply("x@example.com", "", subject="STOP 00000000"), c=self.reply("y@example.com", "", subject="STOP"))
        report = intake.ingest_mail_dir(d)
        self.assertEqual(report["stop_subject"], 1); self.assertEqual(sorted(report["not_ours"]), ["b.eml", "c.eml"])
        self.assertTrue(store.check_suppressed("tok@example.com")[0]); self.assertFalse(store.check_suppressed("keep@example.com")[0])
        self.assertIsNone(store.unsub_sync_age_hours())  # a STOP mail is not a store sync

    # --- founder-exports model (R29): the Message-ID may not survive the founder pressing Send ---
    def test_reply_matched_by_recipient_and_subject_when_ids_changed(self):
        self.ours("buyer@example.com")
        d = self.folder(a=self.reply("buyer@example.com", "STOP", subject="Re: Your quote", irt="<changed-on-send@outlook.example>"))
        self.assertEqual(intake.ingest_mail_dir(d)["stop_reply"], 1)
        self.assertTrue(store.check_suppressed("buyer@example.com")[0])

    def test_same_sender_wrong_subject_or_copied_colleague_is_not_ours(self):
        self.ours("buyer@example.com")
        wrong_subject = self.reply("buyer@example.com", "STOP COLLEAGUE-SECRET", subject="Something else entirely")
        to_colleague = self.reply("buyer@example.com", "STOP COLLEAGUE-SECRET", subject="Re: Your quote", to="sonia@envision-connect.com")
        d = self.folder(a=wrong_subject, b=to_colleague)
        report = intake.ingest_mail_dir(d)
        self.assertEqual(sorted(report["not_ours"]), ["a.eml", "b.eml"]); self.assertEqual(report["stop_reply"], 0)
        self.assertFalse(store.check_suppressed("buyer@example.com")[0])

    def test_bounce_of_an_address_we_drafted_to_is_acted_on_even_if_ids_were_rewritten(self):
        self.ours("dead@example.com")
        d = self.folder(a=make_bounce("dead@example.com", "5.1.1", orig="<rewritten-by-the-mail-server@outlook.example>"))
        self.assertEqual(intake.ingest_mail_dir(d)["bounce_hard"], 1)
        self.assertTrue(store.check_suppressed("dead@example.com")[0])

    def test_bounce_of_an_address_we_never_drafted_to_is_left_alone(self):
        self.ours("someone@example.com")
        d = self.folder(a=make_bounce("stranger@example.com", "5.1.1", orig="<rewritten@outlook.example>"))
        self.assertEqual(intake.ingest_mail_dir(d)["bounce_unmatched"], ["a.eml"])
        self.assertFalse(store.check_suppressed("stranger@example.com")[0])

    def test_import_list_counts_bad_rows(self):
        p = Path(self.tmp.name) / "l.csv"
        p.write_text("email,name\na@example.com,A\n@dead.example,D\nnot an email,X\na@example.com,A2\n", encoding="utf-8")
        self.assertEqual(intake.import_list(p, "defunct"), {"added": 2, "already_listed": 1, "bad_rows": 1})
        with self.assertRaises(ValueError):
            intake.import_list(p, "defunct", column="nope")

    def test_sync_unsubscribes(self):
        token = store.token_for("u@example.com")
        good = json.dumps({"v": 1, "tokens": [{"t": token, "ts": "2026-12-02T10:00:00Z"}, {"t": "bad"}]}).encode()
        self.assertEqual(intake.sync_unsubscribes(lambda: good), {"received": 2, "new": 1})
        self.assertTrue(store.check_suppressed("u@example.com")[0])
        self.assertLess(store.unsub_sync_age_hours(), 0.1)

    def test_bad_sync_does_not_advance_clock(self):
        for raw in (b"not json", b'{"v":2,"tokens":[]}', b'{"v":1}'):
            with self.assertRaises(ValueError):
                intake.sync_unsubscribes(lambda raw=raw: raw)
        self.assertIsNone(store.unsub_sync_age_hours())

    def test_store_list_fetch_sends_the_sync_key_and_needs_it(self):
        # QAFIX 3 Dec 2026: the store's list route is no longer public. The key comes from Credential Manager, goes in a header (never the URL).
        from unittest import mock
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n=-1): return b'{"v":1,"tokens":[]}'

        def fake_open(request, timeout=0):
            seen["headers"] = {k.lower(): v for k, v in request.header_items()}; seen["url"] = request.full_url
            return Resp()

        with mock.patch.object(intake.credential, "read", return_value=("u", "KEY-123")), mock.patch.object(intake.urllib.request, "urlopen", fake_open):
            intake.fetch_store_list()
        self.assertEqual(seen["headers"][config.SYNC_KEY_HEADER.lower()], "KEY-123")
        self.assertNotIn("KEY-123", seen["url"])
        # negative control: no stored key = no request at all
        called = []
        with mock.patch.object(intake.credential, "read", side_effect=intake.credential.CredentialUnavailable("missing")), mock.patch.object(intake.urllib.request, "urlopen", lambda *a, **k: called.append(1)):
            with self.assertRaises(intake.credential.CredentialUnavailable):
                intake.fetch_store_list()
        self.assertEqual(called, [])

    def test_init_sync_key_prints_only_the_hash_and_keeps_an_existing_key(self):
        import hashlib
        from unittest import mock
        written = []
        with mock.patch.object(intake.credential, "read", side_effect=intake.credential.CredentialUnavailable("missing")), mock.patch.object(intake.credential, "write", lambda t, u, k: written.append((t, k))):
            out = intake.init_sync_key()
        self.assertEqual(out["status"], "created"); self.assertEqual(written[0][0], config.SYNC_KEY_TARGET)
        self.assertEqual(out["sha256"], hashlib.sha256(written[0][1].encode()).hexdigest())
        self.assertNotIn(written[0][1], json.dumps(out)); self.assertGreaterEqual(len(written[0][1]), 32)
        with mock.patch.object(intake.credential, "read", return_value=("u", "KEEP")), mock.patch.object(intake.credential, "write", lambda *a: written.append("overwrite")):
            again = intake.init_sync_key()
        self.assertEqual(again, {"status": "exists", "sha256": hashlib.sha256(b"KEEP").hexdigest()}); self.assertEqual(len(written), 1)


class PrimaryRuleTests(Base):
    def check(self, **kw):
        r = row(**kw)
        msg, _ = render.render_row(r, campaign="c1")
        return primary_rule.check_message(r, msg, "c1")

    def refused(self, needle, **kw):
        problems = self.check(**kw)
        self.assertTrue(any(needle in p for p in problems), (needle, problems))

    def test_clean_email_passes(self):
        self.assertEqual(self.check(), [])

    def test_gate_refuses_automation_only_number_even_if_the_renderer_is_bypassed(self):
        r = row()
        msg, _ = render.render_row(r, campaign="c1")
        msg.set_content(msg.get_content() + "\nWhatsApp +44 7888 659535")
        problems = primary_rule.check_message(r, msg, "c1")
        self.assertTrue(any("automation-only phone number" in p for p in problems), problems)

    def test_clean_email_with_brand_and_recipient_company_passes(self):
        self.assertEqual(self.check(body=CLEAN_BODY + "\nWe can supply Canon and Kingston lines, boxed, for Example Ltd."), [])

    def test_unknown_or_empty_represented_business(self):
        for value in ("", "other-business"):
            self.refused("not a known business", represented_business=value)

    def test_relationship_must_be_this_business_or_none(self):
        self.refused("history with any other business is never used", relationship_business="oldco")
        self.refused("history with any other business is never used", relationship_business="")

    def test_past_dealing_wording_needs_same_business_evidence(self):
        for body in ("Hello {{first_name}},\n\nwelcome back, we have not heard from you in a long time.", "Hello {{first_name}},\n\nready to order again?",
                     "Hello {{first_name}},\n\nthank you for your previous order."):
            self.refused("past-dealing wording without same-business evidence", body=body, relationship_business="none", evidence_system="", evidence_record_id="",
                         basis=config.BASIS_CORPORATE, basis_evidence="company record")
        # the same wording with proven evidence in the business's own system passes
        self.assertEqual(self.check(body="Hello {{first_name}},\n\nthank you for your previous order."), [])

    def test_existing_customer_basis_needs_evidence(self):
        self.refused("lawful basis 'existing customer'", relationship_business="none", evidence_system="", evidence_record_id="", subject="Trade stock list",
                     body="Hello {{first_name}},\n\nsee https://envision-connect.com/trade-enquiry/")

    def test_evidence_must_be_in_the_business_own_system(self):
        self.refused("not a recognised record system", evidence_system="Old Shop Orders")
        self.refused("evidence_system / evidence_record_id are empty", evidence_record_id="")
        self.refused("evidence_system / evidence_record_id are empty", evidence_system="")

    def test_evidence_is_verified_against_the_local_index_not_trusted(self):
        self.refused("was not found in the local index", evidence_record_id="CL-999")  # right system, invented id
        self.assertEqual(self.check(evidence_record_id="cl-1"), [])  # ids compare case-insensitively
        os.remove(Path(self.tmp.name) / "evidence_index_envision-connect.csv")
        with self.assertRaises(primary_rule.GateUnavailable):
            self.check()  # a draft that claims a past dealing cannot be checked without the index: fail closed
        (Path(self.tmp.name) / "evidence_index_envision-connect.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        with self.assertRaises(primary_rule.GateUnavailable):
            self.check()

    def test_introduction_without_history_needs_no_index(self):
        os.remove(Path(self.tmp.name) / "evidence_index_envision-connect.csv")
        self.assertEqual(self.check(relationship_business="none", evidence_system="", evidence_record_id="", basis=config.BASIS_CORPORATE, basis_evidence="company website",
                                    subject="Trade stock list", body="Hello {{first_name}},\n\nwe supply boxed Canon toner: https://envision-connect.com/trade-enquiry/"), [])

    def test_build_evidence_index_merges_and_is_idempotent(self):
        out = primary_rule.build_evidence_index("envision-connect", "DM CRM orders", ["SO-1", "so-2", " ", "SO-1"])
        self.assertEqual(out["added"], 2); self.assertEqual(out["total"], 3)
        self.assertEqual(primary_rule.build_evidence_index("envision-connect", "DM CRM orders", ["SO-1"])["added"], 0)
        self.assertIn(("dm crm orders", "so-2"), primary_rule.evidence_index("envision-connect"))

    def test_context_summary_required(self):
        self.refused("context_summary", context_summary="")
        self.refused("context_summary", context_summary="short")

    def test_introduction_without_history_is_allowed_for_corporate_subscriber(self):
        self.assertEqual(self.check(relationship_business="none", evidence_system="", evidence_record_id="", basis=config.BASIS_CORPORATE, basis_evidence="company website",
                                    subject="Trade stock list", body="Hello {{first_name}},\n\nwe supply boxed Canon toner for the trade: https://envision-connect.com/trade-enquiry/"), [])

    def test_never_list_name_or_domain_refused_everywhere(self):
        self.refused("never-list", body=CLEAN_BODY + "\nOldco Trading used to stock this.")
        self.refused("never-list", subject="From Oldco Trading")
        self.refused("never-list", body=CLEAN_BODY + "\nsee oldco.example/shop")
        self.refused("never-list", company="Oldco Trading Ltd")
        self.refused("never-list", context_summary=SUMMARY + " Customer came from Oldco Trading.")
        r = row(); msg, _ = render.render_row(r, campaign="oldco-trading-spring")
        self.assertTrue(any("never-list" in p for p in primary_rule.check_message(r, msg, "oldco-trading-spring")))

    def test_unrecognised_organisation_name_refused_but_brand_company_and_business_pass(self):
        self.refused("unrecognised name", body=CLEAN_BODY + "\nQuantrix Trading can also help.")
        self.refused("unrecognised name", body=CLEAN_BODY + "\nQuantrix Holdings Ltd can also help.")
        self.refused("unrecognised name", body=CLEAN_BODY + "\nAs agreed with Zorbix.")

    def test_offer_product_is_not_trusted_as_an_approved_brand(self):
        # QAFIX 3 Dec 2026: offer_product used to be an allowed phrase, so another business named there and repeated in the body passed.
        self.refused("unrecognised name", body=CLEAN_BODY + "\nWe can supply Quantrix units.", offer_product="Quantrix")
        self.assertEqual(self.check(body=CLEAN_BODY + "\nWe can supply Canon units.", offer_product="Canon"), [])  # a brand on the list still passes
        self.assertEqual(self.check(body=CLEAN_BODY + "\nWe can supply Canon units."), [])

    def test_link_hosts_and_stray_hostnames_and_addresses(self):
        self.refused("link host not allowed", body=CLEAN_BODY + "\nhttps://other-shop.example/x")
        self.refused("link host not allowed", body=CLEAN_BODY + "\nhttps://envision-connect.com.evil.example/x")
        self.refused("hostname in text not allowed", body=CLEAN_BODY + "\nsee other-shop.example")
        self.refused("email address in text not allowed", body=CLEAN_BODY + "\nwrite to boss@other-shop.example")
        self.refused("link host not allowed", body=CLEAN_BODY + "\nmailto:x@other-shop.example")

    def test_sender_reply_to_recipients_signature_and_attachments_fixed(self):
        r = row(); base, _ = render.render_row(r, campaign="c1")
        spoof = render.render_row(r, campaign="c1")[0]; spoof.replace_header("Reply-To", "someone@else.example")
        self.assertTrue(any("Reply-To" in p for p in primary_rule.check_message(r, spoof, "c1")))
        spoof = render.render_row(r, campaign="c1")[0]; spoof.replace_header("From", "Pat Smith <sales@trade.envision-connect.com>")
        self.assertTrue(any("From" in p for p in primary_rule.check_message(r, spoof, "c1")))
        spoof = render.render_row(r, campaign="c1")[0]; spoof["Cc"] = "second@example.com"
        self.assertTrue(any("exactly one To" in p for p in primary_rule.check_message(r, spoof, "c1")))
        nosig = render.render_row(r, campaign="c1")[0]
        nosig.set_content("Hello Sam,\n\nthe quote is ready.\n\n--\n" + config.LEGAL_FOOTER + "\n")
        self.assertTrue(any("signature" in p for p in primary_rule.check_message(r, nosig, "c1")))
        att = render.render_row(r, campaign="c1")[0]; att.add_attachment(b"x", maintype="application", subtype="octet-stream", filename="oldco-price-list.pdf")
        self.assertTrue(any("attachments" in p for p in primary_rule.check_message(r, att, "c1")))

    def test_gate_lists_fail_closed(self):
        os.remove(Path(self.tmp.name) / "never_list.txt")
        with self.assertRaises(primary_rule.GateUnavailable):
            self.check()
        (Path(self.tmp.name) / "never_list.txt").write_text("# only a comment\n", encoding="utf-8")
        with self.assertRaises(primary_rule.GateUnavailable):
            self.check()

    def test_never_list_cannot_contain_the_business_itself(self):
        out = primary_rule.build_never_list(["Envision Connect", "envision-connect.com", "Oldco Two", "oldco2.example"])
        self.assertEqual(sorted(out["rejected_as_own"]), ["Envision Connect", "envision-connect.com"])
        self.assertIn("oldco two", (Path(self.tmp.name) / "never_list.txt").read_text(encoding="utf-8"))

    def test_from_must_be_the_chosen_mailbox(self):
        r = row(); msg = render.render_row(r, campaign="c1")[0]
        self.assertEqual(primary_rule.check_message(r, msg, "c1", "trade"), [])
        self.assertTrue(any("From" in p for p in primary_rule.check_message(r, msg, "c1", "main")))  # a trade draft cannot be passed off as main

    def test_offer_needs_evidence_and_a_recent_check_date(self):
        offer = "Hello {{first_name}},\n\nCanon toner is in stock at GBP 41.50 a box: https://envision-connect.com/trade-enquiry/"
        self.refused("offer", body=offer)  # no evidence recorded
        self.refused("offer", body=offer, offer_evidence="live store listing", offer_checked_utc="")
        old = (time.strftime("%Y-%m-%d", time.gmtime(time.time() - 30 * 86400))) + "T00:00:00+00:00"
        self.refused("offer", body=offer, offer_evidence="live store listing", offer_checked_utc=old)  # checked too long ago
        fresh = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
        self.assertEqual(self.check(body=offer, offer_evidence="live store listing 2026-12-02", offer_checked_utc=fresh), [])

    def test_delivery_and_dispatch_promises_in_any_word_order_count_as_offers(self):
        for phrase in ("delivery in 3 days", "delivered within 2 working days", "we dispatch in 24 hours", "3-5 days delivery", "3 to 5 business days dispatch",
                       "next day delivery", "it ships in 2 weeks", "free shipping on this", "same-day dispatch", "delivery time of a few days", "Delivery in 3 days"):
            self.refused("offer wording without offer_evidence", body="Hello {{first_name}},\n\n" + phrase + ". https://envision-connect.com/trade-enquiry/")
        self.refused("offer wording without offer_evidence", subject="Delivery in 3 days")  # the subject line counts too

    def test_discount_and_saving_wording_counts_as_an_offer(self):
        for phrase in ("save twenty percent on toner", "save 20 per cent today", "a bulk price break for you", "cheaper than retail", "the best price this week",
                       "a rebate on every box", "we can match any price", "half price on drums", "this is on sale", "toner costs ten pounds", "toner at half the usual price",
                       "buy one get one free", "delivery is complimentary", "it will cost you nothing extra", "two for the price of one", "a tenner a box", "pay less with us",
                       "this carries no charge", "a voucher for your first order", "clearance stock on ink", "we can deliver within thirteen days", "toner at competitive rates", "toner is twenty off this month", "dispatch in ninety days", "forty-five days delivery",
                       "we have toner on the shelf, ready to go", "we have black toner ready for you", "boxes are on hand", "we stock Canon toner", "it is ready to ship",
                       "sitting in our warehouse", "stocked and ready for dispatch", "we hold a few cartridges spare",
                       "toner is available for immediate collection", "we have plenty of toner", "toner is available for purchase", "large quantities on request", "it is sold out", "we have a surplus of drums",
                       "we have 50 cartridges", "we have two hundred toner cartridges", "we hold around 300", "12 boxes of toner", "forty switches",
                       "we currently have 50 genuine HP cartridges", "we do have around 300 new Canon toner cartridges", "I can confirm we have 20 original black drums"):
            self.refused("offer wording without offer_evidence", body="Hello {{first_name}},\n\n" + phrase + ". https://envision-connect.com/trade-enquiry/")

    def test_plain_timing_words_are_not_offers(self):
        for phrase in ("please reply within 3 days", "call us any day this week", "we replied 2 days ago", "the quote is valid for 14 days"):
            self.assertEqual(self.check(body="Hello {{first_name}},\n\n" + phrase + ". https://envision-connect.com/trade-enquiry/"), [], phrase)

    def test_no_offer_wording_means_no_evidence_needed(self):
        self.assertEqual(self.check(), [])



BATCH_FIELDS = ["email", "first_name", "company", "subject", "body", "basis", "basis_evidence", "represented_business", "relationship_business",
                "evidence_system", "evidence_record_id", "context_summary", "offer_evidence", "offer_checked_utc"]


def _write_batch(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as h:
        w = csv.DictWriter(h, fieldnames=BATCH_FIELDS); w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in BATCH_FIELDS})
    return path


class RecordingSink:
    def __init__(self, fail_with=None, fail_status=None):
        self.written, self.fail_with, self.fail_status = [], fail_with, fail_status

    def write(self, data, decision):
        if self.fail_with:
            raise self.fail_with
        if self.fail_status:
            raise drafts.SinkRefused("the server did not accept the draft")
        self.written.append((data, decision["email"]))

    def close(self):
        pass


class StrictImap:
    """An IMAP client that allows login, append and logout ONLY: any other command (select, list, search, fetch, store, copy, expunge, delete...) fails the test."""

    def __init__(self, append_status="OK", login_error=False, append_error=None):
        self.calls, self.appended, self.append_status, self.login_error, self.append_error = [], [], append_status, login_error, append_error

    def login(self, user, password):
        self.calls.append("login"); self.user = user
        if self.login_error:
            import imaplib
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        return "OK", [b"logged in"]

    def append(self, folder, flags, date, data):
        self.calls.append("append")
        if self.append_error:
            raise self.append_error
        self.appended.append((folder, flags, data))
        return self.append_status, [b"done"]

    def logout(self):
        self.calls.append("logout")
        return "BYE", [b"bye"]

    def __getattr__(self, name):
        raise AssertionError(f"the draft writer issued forbidden IMAP command {name!r}")


class DraftBase(Base):
    def batch_file(self, rows, name="batch.csv"):
        return _write_batch(Path(self.tmp.name) / name, rows)

    def write(self, rows, sink=None, campaign="c1", mailbox="main", sync=True):
        if sync:
            self.sync_now()
        sink = sink or RecordingSink()
        batch = drafts.load_batch(self.batch_file(rows))
        return drafts.write_drafts(batch, campaign, sink, mailbox), sink

    def ledger(self, where=""):
        con = sqlite3.connect(store.db_path())
        try:
            return con.execute("SELECT status, campaign, kind, mailbox, batch, utm FROM sent " + where + " ORDER BY id").fetchall()
        finally:
            con.close()

    def refusals(self):
        con = sqlite3.connect(store.db_path())
        try:
            return con.execute("SELECT stage, reason, email_hash FROM refusals ORDER BY id").fetchall()
        finally:
            con.close()


class DraftPlanTests(DraftBase):
    def test_gate_order_primary_rule_then_suppression_then_company_then_cap_then_duplicate(self):
        store.add_suppression("a@gmail.com", "do_not_contact", "t")
        bad = row("a@gmail.com", body=CLEAN_BODY + "\nOldco Trading")  # fails the primary rule AND is suppressed AND free mail: the primary rule is reported
        self.assertEqual(drafts.plan([bad], "c1", "main")[0]["stage"], "primary_rule")
        self.assertEqual(drafts.plan([row("a@gmail.com")], "c1", "main")[0]["stage"], "suppression")  # suppressed AND free mail: suppression first
        self.assertEqual(drafts.plan([row("b@gmail.com")], "c1", "main")[0]["stage"], "company_only")
        self.assertEqual([d["stage"] for d in drafts.plan([row("ok@example.com"), row("ok@example.com")], "c1", "main")], ["", "duplicate"])

    def test_plan_fails_closed(self):
        os.remove(store.db_path())
        with self.assertRaises(store.SuppressionUnavailable):
            drafts.plan([row()], "c1", "main")

    def test_bad_address_and_unfilled_merge_field_refused(self):
        stages = [(d["stage"], d["status"]) for d in drafts.plan([row("bad address"), row("x@example.com", first_name="")], "c1", "main")]
        self.assertEqual(stages, [("address", "blocked"), ("render", "blocked")])

    def test_company_filter(self):
        self.assertEqual(company_filter.check(row("buyer@example.co.uk")), [])
        for free in ("someone@gmail.com", "someone@Hotmail.com", "someone@outlook.com", "someone@yahoo.co.uk", "someone@icloud.com"):
            self.assertTrue(company_filter.check(row(free)), free)
        self.assertTrue(company_filter.check(row("buyer@example.co.uk", company="")))
        self.assertTrue(company_filter.check(row("buyer@example.co.uk", company="X")))

    def test_dry_run_writes_files_and_nothing_else(self):
        out = Path(self.tmp.name) / "dry"
        decisions = drafts.dry_run([row("a@example.com"), row("a@example.com"), row("b@example.com", body=CLEAN_BODY + "\nOldco Trading")], "c1", out, "main")
        self.assertEqual([d["status"] for d in decisions], ["ok", "blocked", "blocked"])
        self.assertEqual(len(list(out.glob("*.eml"))), 1)  # no file for a refused email
        with open(out / "manifest.csv", encoding="utf-8", newline="") as handle:
            self.assertEqual([r["status"] for r in csv.DictReader(handle)], ["ok", "blocked", "blocked"])
        raw_manifest = (out / "manifest.csv").read_text(encoding="utf-8")  # QAFIX 3 Dec 2026: no plaintext addresses in the manifest
        self.assertNotIn("@example.com", raw_manifest.replace("***@example.com", "")); self.assertIn("a***@example.com", raw_manifest); self.assertNotIn("b@example.com", raw_manifest)
        self.assertEqual(self.ledger(), []); self.assertEqual(self.refusals(), [])  # a dry run touches neither the ledger nor the refusal log
        drafts.dry_run([row("a@example.com")], "c1", out, "main")  # a re-run replaces the old render
        self.assertEqual(len(list(out.glob("*.eml"))), 1)

    def test_drafts_carry_the_draft_headers_and_a_working_unsubscribe(self):
        out = Path(self.tmp.name) / "dry"
        drafts.dry_run([row("a@example.com")], "c1", out, "main")
        raw = next(out.glob("*.eml")).read_bytes().decode("utf-8")
        for needle in ("From: Envision Connect Sales <sales@envision-connect.com>", "Reply-To: sales@envision-connect.com", "To: a@example.com", "X-Unsent: 1",
                       "List-Unsubscribe-Post: List-Unsubscribe=One-Click", config.UNSUBSCRIBE_URL):
            self.assertIn(needle, raw)


class DraftWriteTests(DraftBase):
    def test_writes_ledger_line_per_draft_with_campaign_hash_batch_utm(self):
        out, sink = self.write([row("a@example.com"), row("b@example.com")])
        self.assertEqual([o["status"] for o in out], ["drafted", "drafted"]); self.assertEqual(len(sink.written), 2)
        lines = self.ledger()
        self.assertEqual([l[0] for l in lines], ["drafted", "drafted"])
        self.assertTrue(all(l[1] == "c1" and l[2] == "draft" and l[3] == "main" and l[4].startswith("b") and "utm_campaign=c1" in l[5] for l in lines))
        con = sqlite3.connect(store.db_path()); cols = [c[1] for c in con.execute("PRAGMA table_info(sent)")]; con.close()
        self.assertIn("email_hash", cols); self.assertNotIn("email", cols)  # the address itself is never stored in the ledger

    def test_result_packets_mask_recipient_addresses(self):
        out, _sink = self.write([row("a@example.com"), row("a@example.com"), row("bad address")])
        self.assertTrue(all("a@example.com" not in json.dumps(o) for o in out), out)
        self.assertEqual([o["to"] for o in out], ["a***@example.com", "a***@example.com", "***"])
        self.assertEqual(drafts.mask_email(""), "***"); self.assertEqual(drafts.mask_email("@x.com"), "***")

    def test_needs_a_fresh_unsubscribe_sync(self):
        with self.assertRaises(drafts.DraftRefused):
            self.write([row()], sync=False)
        self.assertEqual(self.ledger(), [])

    def test_interim_mailto_opt_out_mode(self):
        self.assertEqual(config.OPT_OUT_MAILTO_UNTIL, {})  # the exemption is removed: the store endpoint is live
        self.assertEqual(config.opt_out_mode("trade-intro", "2026-12-02"), "web")
        self.assertEqual(config.opt_out_mode("c1", "2026-12-02"), "web")
        self.addCleanup(config.OPT_OUT_MAILTO_UNTIL.clear)
        config.OPT_OUT_MAILTO_UNTIL["trade-intro"] = "2026-12-16"  # the mechanism still works when an entry is added, and expires on its date
        self.assertEqual(config.opt_out_mode("trade-intro", "2026-12-16"), "mailto")
        self.assertEqual(config.opt_out_mode("trade-intro", "2026-12-17"), "web")
        config.OPT_OUT_MAILTO_UNTIL["trade-intro"] = "2999-01-01"
        # no store sync needed, drafts carry the email opt-out only, and the ledger says why
        import email
        import email.policy
        batch = drafts.load_batch(self.batch_file([introrow("a@example.com")]))
        sink = RecordingSink()
        out = drafts.write_drafts(batch, "trade-intro", sink, "trade")
        self.assertEqual([o["status"] for o in out], ["drafted"])
        msg = email.message_from_bytes(sink.written[0][0], policy=email.policy.default)
        text = msg.get_body(preferencelist=("plain",)).get_content()
        self.assertIn("If you would rather not hear from us, reply STOP or email trade@envision-connect.com and we will not contact you again.", text)
        self.assertNotIn("/envision-unsubscribe/", text)
        self.assertRegex(msg["List-Unsubscribe"], r"^<mailto:trade@envision-connect\.com\?subject=STOP%20[0-9a-f]{8}>$")
        # a mail sent through that mailto link is recognised by intake and suppresses the recipient
        subj = msg["List-Unsubscribe"].split("subject=")[1].rstrip(">").replace("%20", " ")
        folder = Path(self.tmp.name) / "optout"; folder.mkdir()
        em = EmailMessage(); em["From"] = "a@example.com"; em["To"] = "trade@envision-connect.com"; em["Subject"] = subj; em.set_content("Please unsubscribe me.")
        (folder / "optout.eml").write_bytes(bytes(em))
        rep = intake.ingest_mail_dir(folder)
        self.assertEqual((rep["stop_subject"], rep["not_ours"]), (1, []))
        self.assertTrue(store.check_suppressed("a@example.com")[0])
        # cancelling the first draft does not make the next batch a first batch again
        con = sqlite3.connect(store.db_path()); con.execute("UPDATE sent SET status='cancelled'"); con.commit(); con.close()
        self.assertTrue(store.campaign_has_drafts("trade-intro"))
        self.assertIsNone(msg["List-Unsubscribe-Post"])
        con = sqlite3.connect(store.db_path()); note = con.execute("SELECT offer_evidence FROM sent").fetchone()[0]; con.close()
        self.assertIn("controller ruling 2 Dec, mailto opt-out", note)
        # a later batch of the same campaign needs a STOP/reply check from the last 24 hours
        with self.assertRaises(drafts.DraftRefused):
            drafts.write_drafts(drafts.load_batch(self.batch_file([introrow("b@example.com")], "b2.csv")), "trade-intro", RecordingSink(), "trade")
        store.mark_optout_check()
        out2 = drafts.write_drafts(drafts.load_batch(self.batch_file([introrow("b@example.com")], "b2.csv")), "trade-intro", RecordingSink(), "trade")
        self.assertEqual([o["status"] for o in out2], ["drafted"])
        # other campaigns still need the store sync
        with self.assertRaises(drafts.DraftRefused):
            drafts.write_drafts(drafts.load_batch(self.batch_file([introrow("c@example.com")], "b3.csv")), "other", RecordingSink(), "trade")

    def test_refused_drafts_are_logged_with_reason_and_not_written(self):
        store.add_suppression("sup@example.com", "unsubscribe", "t")
        rows = [row("ok@example.com"), row("sup@example.com"), row("free@gmail.com"), row("bad@example.com", body=CLEAN_BODY + "\nOldco Trading"), row("ok@example.com")]
        out, sink = self.write(rows)
        self.assertEqual([o["status"] for o in out], ["drafted", "blocked", "blocked", "blocked", "blocked"])
        self.assertEqual([addr for _, addr in sink.written], ["ok@example.com"])
        self.assertEqual([r[0] for r in self.refusals()], ["suppression", "company_only", "primary_rule", "duplicate"])
        self.assertTrue(all("@" not in r[2] for r in self.refusals()))  # recipient logged as a hash only

    def test_daily_cap_counts_across_runs(self):
        old = config.MAX_DRAFTS_PER_DAY
        config.MAX_DRAFTS_PER_DAY = 3
        self.addCleanup(setattr, config, "MAX_DRAFTS_PER_DAY", old)
        out, sink = self.write([row(f"u{i}@example.com") for i in range(2)])
        self.assertEqual(len(sink.written), 2)
        out2, sink2 = self.write([row(f"v{i}@example.com") for i in range(3)])
        self.assertEqual([o["status"] for o in out2], ["drafted", "deferred", "deferred"]); self.assertEqual(len(sink2.written), 1)
        self.assertEqual([r[0] for r in self.refusals()], ["cap", "cap"])

    def test_default_cap_is_twenty_a_day(self):
        self.assertEqual(config.MAX_DRAFTS_PER_DAY, 20)

    def test_one_draft_per_recipient_per_campaign(self):
        self.write([row("a@example.com")])
        out, sink = self.write([row("a@example.com")])
        self.assertEqual(out[0]["status"], "blocked"); self.assertEqual(sink.written, []); self.assertEqual(out[0]["stage"], "duplicate")
        out3, sink3 = self.write([row("a@example.com")], campaign="c2")  # a different campaign is a different draft
        self.assertEqual(out3[0]["status"], "drafted")

    def test_cancelled_draft_does_not_block_a_fresh_one(self):
        self.write([row("a@example.com")])
        store.mark_by_email(["a@example.com"], "c1", "cancelled")
        out, _ = self.write([row("a@example.com")])
        self.assertEqual(out[0]["status"], "drafted")

    def _late_suppression(self, hook, which):
        """Run write() with a suppression landing from 'outside' at a chosen moment: 'reserve' = just before the first reservation transaction opens."""
        real_cw = store.connect_write
        state = {"first": True}

        def late_writer():
            if state["first"] and which == "reserve":
                state["first"] = False
                store.add_suppression("a@example.com", "unsubscribe", "race")
            return real_cw()

        store.connect_write = late_writer
        self.addCleanup(setattr, store, "connect_write", real_cw)
        return self.write([row("a@example.com"), row("b@example.com")])

    def test_suppression_added_between_plan_and_reservation_is_honoured(self):
        out, sink = self._late_suppression(None, "reserve")
        self.assertEqual([o["status"] for o in out], ["blocked", "drafted"]); self.assertEqual([a for _, a in sink.written], ["b@example.com"])
        self.assertIn("suppressed", out[0]["reason"])

    def test_suppression_added_just_before_writing_is_honoured(self):
        real = store.check_suppressed
        calls = []

        def racing(email, con=None):
            if con is None and email == "a@example.com" and not calls:  # the last look (no shared connection) after the reservation committed
                calls.append(email)
                store.add_suppression(email, "unsubscribe", "race")
            return real(email, con)

        store.check_suppressed = racing
        self.addCleanup(setattr, store, "check_suppressed", real)
        out, sink = self.write([row("a@example.com"), row("b@example.com")])
        self.assertEqual([o["status"] for o in out], ["blocked", "drafted"]); self.assertEqual([a for _, a in sink.written], ["b@example.com"])
        self.assertEqual(self.ledger()[0][0], "cancelled")

    def test_sink_refusal_marks_failed_and_continues(self):
        out, sink = self.write([row("a@example.com"), row("b@example.com")], sink=RecordingSink(fail_status=True))
        self.assertEqual([o["status"] for o in out], ["failed", "failed"])
        self.assertEqual([l[0] for l in self.ledger()], ["failed", "failed"])

    def test_unknown_sink_outcome_stops_and_counts_as_drafted(self):
        out, sink = self.write([row("a@example.com"), row("b@example.com")], sink=RecordingSink(fail_with=TimeoutError("lost connection")))
        self.assertEqual(len(out), 1); self.assertEqual(out[0]["status"], "unknown")
        self.assertEqual([l[0] for l in self.ledger()], ["drafting"])
        again, _ = self.write([row("a@example.com")])  # never re-drafted automatically
        self.assertEqual(again[0]["status"], "blocked")

    def test_folder_sink_writes_one_eml_per_draft(self):
        out = Path(self.tmp.name) / "folder"
        _, _ = self.write([row("a@example.com"), row("b@example.com")], sink=drafts.FolderSink(out))
        self.assertEqual(len(list(out.glob("*.eml"))), 2)

    def test_mark_sent_and_replied(self):
        self.write([row("a@example.com"), row("b@example.com")])
        self.assertEqual(store.mark_by_email(["a@example.com", "never@example.com"], "c1", "sent")["updated"], 1)
        store.mark_by_email(["a@example.com"], "c1", "replied")
        self.assertEqual([l[0] for l in self.ledger()], ["replied", "drafted"])
        with self.assertRaises(ValueError):
            store.mark_by_email(["a@example.com"], "c1", "drafted")


class ImapSinkTests(DraftBase):
    def sink(self, client, user=None, mailbox="main"):
        address = config.MAILBOXES[mailbox]["address"]
        real = credential.read
        credential.read = lambda target: (user or address, "not-a-real-password")
        self.addCleanup(setattr, credential, "read", real)
        return drafts.ImapDraftsSink(mailbox, client_factory=lambda: client)

    def test_only_login_append_logout_are_ever_issued(self):
        client = StrictImap()
        sink = self.sink(client)
        out, _ = self.write([row("a@example.com"), row("b@example.com")], sink=sink)
        sink.close()
        self.assertEqual([o["status"] for o in out], ["drafted", "drafted"])
        self.assertEqual(client.calls, ["login", "append", "append", "logout"])
        folder, flags, data = client.appended[0]
        self.assertEqual((folder, flags), ("Drafts", "(\\Draft)"))
        self.assertIn(b"To: a@example.com", data)

    def test_credential_for_another_mailbox_is_refused(self):
        client = StrictImap()
        with self.assertRaises(drafts.DraftRefused):
            self.sink(client, user="someone@else.example")
        self.assertEqual(client.calls, [])  # not even a login

    def test_login_refused_is_reported_without_the_password(self):
        client = StrictImap(login_error=True)
        with self.assertRaises(drafts.DraftRefused) as ctx:
            self.sink(client)
        self.assertNotIn("not-a-real-password", str(ctx.exception)); self.assertEqual(client.calls, ["login", "logout"])

    def test_server_says_no_means_failed(self):
        client = StrictImap(append_status="NO")
        out, _ = self.write([row("a@example.com")], sink=self.sink(client))
        self.assertEqual(out[0]["status"], "failed")

    def test_dropped_connection_mid_append_leaves_drafting_and_stops(self):
        client = StrictImap(append_error=OSError("connection reset"))
        out, _ = self.write([row("a@example.com"), row("b@example.com")], sink=self.sink(client))
        self.assertEqual(len(out), 1); self.assertEqual(out[0]["status"], "unknown")
        self.assertEqual([l[0] for l in self.ledger()], ["drafting"])

    def test_folder_name_with_a_space_is_quoted(self):
        client = StrictImap()
        real = credential.read
        credential.read = lambda target: (config.MAILBOXES["main"]["address"], "x")
        self.addCleanup(setattr, credential, "read", real)
        sink = drafts.ImapDraftsSink("main", client_factory=lambda: client, folder="Draft Items")
        self.write([row("a@example.com")], sink=sink)
        self.assertEqual(client.appended[0][0], '"Draft Items"')

    def test_missing_credential_fails_closed(self):
        if sys.platform != "win32":
            self.skipTest("Windows Credential Manager only")
        real = config.MAILBOXES["trade"]["credential_target"]
        config.MAILBOXES["trade"]["credential_target"] = "Exsel:EnvisionMail:__absent_test_target__"
        self.addCleanup(config.MAILBOXES["trade"].__setitem__, "credential_target", real)
        with self.assertRaises(credential.CredentialUnavailable):
            drafts.ImapDraftsSink("trade")

    def test_only_a_drafts_folder_can_be_appended_to_and_it_is_checked_before_any_credential_read(self):
        reads = []
        real = credential.read
        credential.read = lambda target: reads.append(target) or (config.MAILBOXES["main"]["address"], "x")
        self.addCleanup(setattr, credential, "read", real)
        for bad in ("INBOX", "Sent", "Trash", "Drafts/../INBOX", "INBOX.Sent", "Drafts\nINBOX", "Archive"):
            client = StrictImap()
            with self.assertRaises(drafts.DraftRefused, msg=bad):
                drafts.ImapDraftsSink("main", client_factory=lambda: client, folder=bad)
            self.assertEqual(client.calls, [], bad)
        self.assertEqual(reads, [])  # refused before the password was even read
        for good in ("Drafts", "draft items", "[Gmail]/Drafts", "INBOX.Drafts", '"Draft Items"'):
            client = StrictImap()
            drafts.ImapDraftsSink("main", client_factory=lambda: client, folder=good)
            self.assertEqual(client.calls, ["login"], good)

    def test_environment_cannot_redirect_the_folder_or_the_host(self):
        real = credential.read
        credential.read = lambda target: (config.MAILBOXES["main"]["address"], "x")
        self.addCleanup(setattr, credential, "read", real)
        os.environ["ENVISION_DRAFTS_FOLDER"] = "INBOX"; self.addCleanup(os.environ.pop, "ENVISION_DRAFTS_FOLDER", None)
        with self.assertRaises(drafts.DraftRefused):
            drafts.ImapDraftsSink("main", client_factory=lambda: StrictImap())
        os.environ.pop("ENVISION_DRAFTS_FOLDER")
        os.environ["ENVISION_IMAP_PROFILE"] = "attacker"; self.addCleanup(os.environ.pop, "ENVISION_IMAP_PROFILE", None)
        with self.assertRaises(drafts.DraftRefused):
            drafts.ImapDraftsSink("main", client_factory=lambda: StrictImap())
        self.assertFalse(hasattr(config, "IMAP_HOST_OVERRIDE"))  # there is no ENVISION_IMAP_HOST override: the host is only ever one of config.IMAP_PROFILES

    def test_unknown_mailbox_refused(self):
        with self.assertRaises(drafts.DraftRefused):
            drafts.ImapDraftsSink("nope")

    def test_main_mailbox_drafts_use_the_main_address(self):
        client = StrictImap()
        sink = self.sink(client, mailbox="main")
        out, _ = self.write([row("a@example.com", relationship_business="envision-connect")], sink=sink, mailbox="main")
        self.assertEqual(out[0]["status"], "drafted"); self.assertIn(b"From: Envision Connect Sales <sales@envision-connect.com>", client.appended[0][2])


class LedgerMigrationTests(Base):
    def test_old_ledger_without_the_draft_columns_fails_closed_until_migrated(self):
        con = sqlite3.connect(store.db_path())
        con.executescript("DROP TABLE sent; DROP TABLE refusals; CREATE TABLE sent(id INTEGER PRIMARY KEY AUTOINCREMENT, send_ref TEXT NOT NULL UNIQUE, email_hash TEXT NOT NULL,"
                          " campaign TEXT NOT NULL, kind TEXT NOT NULL, ts_epoch INTEGER NOT NULL, ts_utc TEXT NOT NULL, status TEXT NOT NULL, message_id TEXT NOT NULL DEFAULT '',"
                          " basis TEXT NOT NULL DEFAULT '', basis_evidence TEXT NOT NULL DEFAULT '', token TEXT NOT NULL DEFAULT '');")
        con.commit(); con.close()
        with self.assertRaises(store.SuppressionUnavailable):
            store.check_suppressed("a@example.com")
        store.init_db()
        self.assertEqual(store.check_suppressed("a@example.com"), (False, ""))

    def test_subject_hash_ignores_reply_prefixes(self):
        self.assertEqual(store.subject_hash("Your quote"), store.subject_hash("RE: Re: your quote"))
        self.assertNotEqual(store.subject_hash("Your quote"), store.subject_hash("Another subject"))


class CliTests(DraftBase):
    def run_cli(self, *argv):
        from envision_mail import cli
        import contextlib, io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_there_is_no_send_command(self):
        for cmd in ("send", "test-send"):
            code, _, _ = self.run_cli(cmd, "x.csv", "--campaign", "c1")
            self.assertEqual(code, 2)

    def test_write_drafts_refuses_without_a_fresh_sync_and_writes_nothing(self):
        p = self.batch_file([row("a@example.com")])
        code, _, err = self.run_cli("write-drafts", str(p), "--campaign", "c1", "--mailbox", "main", "--out", str(Path(self.tmp.name) / "f"))
        self.assertEqual(code, 2); self.assertIn("synced", err); self.assertEqual(self.ledger(), [])

    def test_write_drafts_to_a_folder_then_mark(self):
        self.sync_now()
        p = self.batch_file([row("a@example.com"), row("free@gmail.com")])
        out = Path(self.tmp.name) / "f"
        code, stdout, _ = self.run_cli("write-drafts", str(p), "--campaign", "c1", "--mailbox", "main", "--out", str(out))
        report = json.loads(stdout)
        self.assertEqual((code, report["written"], len(report["not_written"])), (0, 1, 1)); self.assertEqual(len(list(out.glob("*.eml"))), 1)
        emails = Path(self.tmp.name) / "sent.txt"; emails.write_text("a@example.com\n", encoding="utf-8")
        code, stdout, _ = self.run_cli("mark", "--campaign", "c1", "--status", "sent", "--emails", str(emails))
        self.assertEqual(code, 0); self.assertEqual(self.ledger()[0][0], "sent")

    def test_dry_run_command(self):
        p = self.batch_file([row("a@example.com")])
        code, stdout, _ = self.run_cli("dry-run", str(p), "--campaign", "c1", "--mailbox", "main", "--out", str(Path(self.tmp.name) / "d"))
        self.assertEqual(code, 0); self.assertEqual(json.loads(stdout)["would_write"], 1)


def introrow(email="intro@example.org", **kw):
    base = row(email, relationship_business="none", evidence_system="", evidence_record_id="", basis=config.BASIS_CORPORATE, basis_evidence="company website",
               subject="Trade stock list", body="Hello {{first_name}},\n\nwe supply boxed Canon toner to trade buyers: https://envision-connect.com/trade-enquiry/",
               context_summary="Introduction to a UK business buyer found on the company website; no past dealing is claimed.")
    base.update(kw)
    return base


class WireImap:
    """A tiny real IMAP server on localhost: records every command line it receives, so the wire (not a fake client) proves what is sent."""

    def __init__(self):
        import socket, threading
        self.sock = socket.socket(); self.sock.bind(("127.0.0.1", 0)); self.sock.listen(1)
        self.port = self.sock.getsockname()[1]; self.commands = []; self.thread = threading.Thread(target=self.serve, daemon=True); self.thread.start()

    def serve(self):
        conn, _ = self.sock.accept(); f = conn.makefile("rwb")

        def say(text):
            f.write((text + "\r\n").encode()); f.flush()

        say("* OK tiny imap ready")
        while True:
            line = f.readline()
            if not line:
                break
            text = line.decode(errors="replace").rstrip("\r\n")
            tag, _, rest = text.partition(" ")
            verb = rest.split(" ", 1)[0].upper()
            self.commands.append(verb)
            if verb == "APPEND":
                size = int(rest.rsplit("{", 1)[1].rstrip("}+"))
                say("+ go ahead"); f.read(size); f.readline()
                say(f"{tag} OK APPEND done")
            elif verb == "LOGOUT":
                say("* BYE"); say(f"{tag} OK bye"); break
            else:
                say(f"{tag} OK {verb} done")
        conn.close(); self.sock.close()


class IdentityTests(DraftBase):
    def test_trade_mailbox_is_for_introductions_and_sales_for_proven_customers(self):
        trade_customer = drafts.plan([row("a@example.com")], "c1", "trade")[0]
        self.assertEqual((trade_customer["status"], trade_customer["stage"]), ("blocked", "primary_rule")); self.assertIn("main mailbox", trade_customer["reason"])
        main_intro = drafts.plan([introrow()], "c1", "main")[0]
        self.assertEqual((main_intro["status"], main_intro["stage"]), ("blocked", "primary_rule")); self.assertIn("trade@envision-connect.com", main_intro["reason"])
        self.assertEqual(drafts.plan([introrow()], "c1", "trade")[0]["status"], "ok")
        self.assertEqual(drafts.plan([row("a@example.com")], "c1", "main")[0]["status"], "ok")

    def test_trade_draft_has_trade_identity_everywhere(self):
        out, sink = self.write([introrow()], mailbox="trade")
        self.assertEqual(out[0]["status"], "drafted")
        raw = sink.written[0][0].decode("utf-8")
        for needle in ("From: Envision Connect Trade Desk <trade@envision-connect.com>", "Reply-To: trade@envision-connect.com", "mailto:trade@envision-connect.com?subject=STOP",
                       "Envision Connect Trade Desk", "| trade@envision-connect.com"):
            self.assertIn(needle, raw)
        self.assertNotIn("sales@envision-connect.com", raw)  # staff mailbox never appears in campaign mail

    def test_wrong_identity_pieces_are_refused(self):
        r = introrow(); msg = render.render_row(r, campaign="c1", mailbox="trade")[0]
        self.assertEqual(primary_rule.check_message(r, msg, "c1", "trade"), [])
        self.assertTrue(any("From" in p for p in primary_rule.check_message(r, msg, "c1", "main")))  # trade draft checked as sales
        self.assertTrue(any("signature" in p for p in primary_rule.check_message(r, msg, "c1", "main")))
        bad = render.render_row(r, campaign="c1", mailbox="trade")[0]; bad.replace_header("Reply-To", "sales@envision-connect.com")
        self.assertTrue(any("Reply-To" in p for p in primary_rule.check_message(r, bad, "c1", "trade")))  # replies must return to trade@

    def test_trade_starts_at_five_a_day_and_the_ceiling_is_twenty_across_both(self):
        self.assertEqual((config.daily_cap("trade"), config.daily_cap("main"), config.MAX_DRAFTS_PER_DAY), (5, 20, 20))
        out, sink = self.write([introrow(f"i{n}@example.org") for n in range(7)], mailbox="trade")
        self.assertEqual([o["status"] for o in out], ["drafted"] * 5 + ["deferred"] * 2); self.assertEqual(len(sink.written), 5)
        again, _ = self.write([introrow("late@example.org")], mailbox="trade")
        self.assertEqual(again[0]["status"], "deferred")  # the cap counts across runs
        ok, _ = self.write([row("cust@example.com")], mailbox="main")
        self.assertEqual(ok[0]["status"], "drafted")  # sales@ has its own count

    def test_ceiling_across_both_mailboxes(self):
        old = config.MAX_DRAFTS_PER_DAY
        config.MAX_DRAFTS_PER_DAY = 6
        self.addCleanup(setattr, config, "MAX_DRAFTS_PER_DAY", old)
        self.write([introrow(f"i{n}@example.org") for n in range(5)], mailbox="trade")
        out, _ = self.write([row("c1@example.com"), row("c2@example.com")], mailbox="main")
        self.assertEqual([o["status"] for o in out], ["drafted", "deferred"])

    def test_credential_targets_are_per_mailbox_and_trade_is_the_campaign_one(self):
        self.assertEqual(config.MAILBOXES["trade"]["credential_target"], "Exsel:EnvisionMail:TradeDrafts")
        self.assertNotEqual(config.MAILBOXES["trade"]["credential_target"], config.MAILBOXES["main"]["credential_target"])
        client = StrictImap()
        real = credential.read
        credential.read = lambda target: ("sales@envision-connect.com", "x")  # sales credential offered for the trade mailbox
        self.addCleanup(setattr, credential, "read", real)
        with self.assertRaises(drafts.DraftRefused):
            drafts.ImapDraftsSink("trade", client_factory=lambda: client)
        self.assertEqual(client.calls, [])


class ProductionImapWireTests(DraftBase):
    def test_the_real_imap_client_sends_login_append_logout_and_nothing_else(self):
        import imaplib
        server = WireImap()

        class Plain(drafts._NoCapabilityMixin, imaplib.IMAP4):  # same mixin as production's _ImapSSL, minus TLS for the loopback server
            pass

        real = credential.read
        credential.read = lambda target: (config.MAILBOXES["trade"]["address"], "not-a-real-password")
        self.addCleanup(setattr, credential, "read", real)
        sink = drafts.ImapDraftsSink("trade", client_factory=lambda: Plain("127.0.0.1", server.port, timeout=10))
        out, _ = self.write([introrow()], sink=sink, mailbox="trade")
        sink.close(); server.thread.join(5)
        self.assertEqual(out[0]["status"], "drafted")
        self.assertEqual(server.commands, ["LOGIN", "APPEND", "LOGOUT"])  # no CAPABILITY, SELECT, LIST, SEARCH, FETCH, STORE, EXPUNGE ...

    def test_production_client_class_has_no_capability_call(self):
        import imaplib
        self.assertTrue(issubclass(drafts._ImapSSL, imaplib.IMAP4_SSL))
        self.assertIs(drafts._ImapSSL._get_capabilities, drafts._NoCapabilityMixin._get_capabilities)


class OfferAndDealingNetTests(DraftBase):
    def written(self, body, **kw):
        out, sink = self.write([introrow(body=body, **kw)], mailbox="trade")
        return out[0], sink

    def test_codex_r10_repros_are_not_written(self):
        for phrase in ("our price is GBP 41.50 per unit.", "delivery in three days.", "price is 12 each", "units available now", "delivered in a few days", "dispatch within two working days"):
            result, sink = self.written("Hello {{first_name}},\n\n" + phrase + " https://envision-connect.com/trade-enquiry/")
            self.assertEqual(result["status"], "blocked", phrase); self.assertEqual(sink.written, [], phrase)
            self.assertIn("offer", result["reason"], phrase)

    def test_unevidenced_past_dealings_are_not_written(self):
        for phrase in ("we supplied you last year.", "you bought from a colleague of ours.", "as discussed on the phone.", "when we spoke in March.", "we have worked with you for years.",
                       "your enquiry is noted.", "following up on our email.", "you asked for a list."):
            result, sink = self.written("Hello {{first_name}},\n\n" + phrase + " https://envision-connect.com/trade-enquiry/")
            self.assertEqual(result["status"], "blocked", phrase); self.assertEqual(sink.written, [], phrase)
            self.assertIn("past-dealing", result["reason"], phrase)

    def test_a_plain_introduction_still_passes(self):
        result, sink = self.written("Hello {{first_name}},\n\nwe supply boxed Canon and Kingston lines to trade buyers. Reply with the lines you buy and we will quote. https://envision-connect.com/trade-enquiry/")
        self.assertEqual(result["status"], "drafted"); self.assertEqual(len(sink.written), 1)


class WarmHoldTests(Base):
    def test_hold_rows_in_the_send_ready_file_are_skipped(self):
        d = Path(self.tmp.name)
        (d / "p.csv").write_text("kind,company,contact_name,email,stage,line_or_order_id\nopen_quote,Acme Ltd,Sam Jones,sam@acme.example,quoted,CL-1\n", encoding="utf-8")
        (d / "d.csv").write_text("row_no,kind,company,contact_name,subject,body\n2,open_quote,Acme Ltd,Sam Jones,Hi,Body\n", encoding="utf-8")
        (d / "c.csv").write_text("send_no,covers_rows,subject,body,status,hold_reason\n1,2,Hi,Body,HOLD,possibly handled by a colleague\n", encoding="utf-8")
        rows, skipped = warm.from_consolidated(d / "c.csv", d / "d.csv", d / "p.csv")
        self.assertEqual(rows, []); self.assertIn("HOLD", skipped[0])

    def test_offer_evidence_comes_from_a_dated_refreshed_column_only(self):
        d = Path(self.tmp.name)
        (d / "p.csv").write_text("kind,company,contact_name,email,stage,line_or_order_id\nopen_quote,Acme Ltd,Sam Jones,sam@acme.example,quoted,CL-1\n", encoding="utf-8")
        (d / "d.csv").write_text("row_no,kind,company,contact_name,subject,body,refreshed\n2,open_quote,Acme Ltd,Sam Jones,Hi,Body,2026-12-02 live store: GBP 41.50 in stock\n", encoding="utf-8")
        got = warm.from_drafts(d / "d.csv", d / "p.csv")[0][0]
        self.assertTrue(got["offer_evidence"].startswith("2026-12-02")); self.assertTrue(got["offer_checked_utc"].startswith("2026-12-02T"))
        (d / "d.csv").write_text("row_no,kind,company,contact_name,subject,body,refreshed\n2,open_quote,Acme Ltd,Sam Jones,Hi,Body,sometime\n", encoding="utf-8")
        got = warm.from_drafts(d / "d.csv", d / "p.csv")[0][0]
        self.assertEqual((got["offer_evidence"], got["offer_checked_utc"]), ("", ""))


class WarmTests(Base):
    def files(self):
        d = Path(self.tmp.name)
        (d / "p.csv").write_text("kind,company,contact_name,email,stage,line_or_order_id\nopen_quote,Acme Ltd,Sam Jones,sam@acme.example,quoted,CL-1\nopen_quote,Twin Ltd,Pat,a@twin.example,quoted,1\nopen_quote,Twin Ltd,Pat,b@twin.example,quoted,2\n", encoding="utf-8")
        (d / "d.csv").write_text("row_no,kind,company,contact_name,subject,body\n2,open_quote,Acme Ltd,Sam Jones,Hi,Body\n3,open_quote,Twin Ltd,Pat,Hi,Body\n4,open_quote,Nobody,X,Hi,Body\n", encoding="utf-8")
        return d

    def test_adapter_joins_by_company_and_contact(self):
        d = self.files()
        rows, skipped = warm.from_drafts(d / "d.csv", d / "p.csv")
        self.assertEqual(len(rows), 1); self.assertEqual(rows[0]["email"], "sam@acme.example"); self.assertEqual(rows[0]["first_name"], "Sam")
        self.assertEqual(rows[0]["basis"], config.BASIS_EXISTING_CUSTOMER); self.assertEqual(len(skipped), 2)

    def test_no_relationship_is_claimed_unless_the_system_is_named_as_the_business_own(self):
        d = self.files()
        none = warm.from_drafts(d / "d.csv", d / "p.csv")[0][0]
        self.assertEqual((none["relationship_business"], none["evidence_system"], none["evidence_record_id"]), ("none", "", ""))
        own = warm.from_drafts(d / "d.csv", d / "p.csv", frozenset({"open_quote"}))[0][0]
        self.assertEqual((own["represented_business"], own["relationship_business"], own["evidence_system"], own["evidence_record_id"]), ("envision-connect", "envision-connect", "open_quote", "CL-1"))
        self.assertGreaterEqual(len(own["context_summary"]), 30)


if __name__ == "__main__":
    unittest.main()

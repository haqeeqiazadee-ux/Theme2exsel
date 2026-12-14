"""Offline tests for the R48 introduction sender: register verification, eligibility gate, templates and approvals, caps, hours, halts, one per company.
No network, no real mailbox, a fake transport. Each refusal test is a negative control: the same lead without the defect passes."""
import csv
import datetime as dt
import os
import smtplib
from datetime import date, timedelta
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from envision_mail import config, intro_gate, intro_register, intro_sender, intro_templates, store  # noqa: E402

THU_10 = dt.datetime(2026, 12, 3, 10, 30, tzinfo=dt.timezone.utc)  # Thursday, UK winter time = UTC
THU_18 = dt.datetime(2026, 12, 3, 18, 30, tzinfo=dt.timezone.utc)
SAT_10 = dt.datetime(2026, 12, 5, 10, 30, tzinfo=dt.timezone.utc)
HEAD = ["CompanyName", " CompanyNumber", "CompanyCategory", "CompanyStatus", "CountryOfOrigin", "RegAddress.PostCode"]
REGISTER = [
    ("ACME OFFICE SUPPLIES LTD", "01234567", "Private Limited Company", "Active", "United Kingdom", "AB1 2CD"),
    ("BETA IT SERVICES LTD", "02345678", "Private Limited Company", "Active", "United Kingdom", "AB1 2CD"),
    ("GAMMA SECURITY LLP", "OC345678", "Limited Liability Partnership", "Active", "United Kingdom", "AB1 2CD"),
    ("DELTA PRINT PLC", "04567890", "Public Limited Company", "Active", "United Kingdom", "AB1 2CD"),
    ("DISSOLVED TRADING LTD", "05678901", "Private Limited Company", "Dissolved", "United Kingdom", "AB1 2CD"),
    ("STRIKING LTD", "06789012", "Private Limited Company", "Active - Proposal to Strike off", "United Kingdom", "AB1 2CD"),
    ("OVERSEAS LTD", "07890123", "Private Limited Company", "Active", "Germany", "AB1 2CD"),
    ("COOP SOCIETY", "08901234", "Industrial and Provident Society", "Active", "United Kingdom", "AB1 2CD"),
]


def lead(email="sales@acme-office.co.uk", company="Acme Office Supplies Ltd", number="01234567", trade="office-supplies", **kw):
    base = {"email": email, "company": company, "company_number": number, "trade": trade, "source_kind": "own_website", "source_url": "https://www.acme-office.co.uk/contact", "source_seen": "2026-12-03"}  # the fixed send day THU_10
    base.update(kw)
    return base


class FakeTransport:
    def __init__(self, fail=None):
        self.sent, self.fail = [], fail

    def send(self, data, recipient):
        if self.fail:
            raise self.fail
        self.sent.append((recipient, data))


def fresh_sync():
    store.add_unsub_tokens([])  # what a successful website sync does: stamps the sync time


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("ENVISION_MAIL_HOME")
        os.environ["ENVISION_MAIL_HOME"] = self.tmp.name
        home = Path(self.tmp.name)
        store.init_db()
        intro_gate.init_intro_db()
        (home / "never_list.txt").write_text("oldco trading\noldco.example\n", encoding="utf-8")
        csv_path = home / "BasicCompanyData.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as handle:
            w = csv.writer(handle)
            w.writerow(HEAD)
            w.writerows(REGISTER)
        intro_register.load_basic_company_data(csv_path)
        self.fetched = []
        self._old_fetcher = intro_register.FETCHER
        intro_register.FETCHER = lambda n: self.fetched.append(n)  # the register page is never fetched in tests: an unknown number is 'not on the register'
        self.write_lots()

    def tearDown(self):
        intro_register.FETCHER = self._old_fetcher
        if self.old is None:
            os.environ.pop("ENVISION_MAIL_HOME", None)
        else:
            os.environ["ENVISION_MAIL_HOME"] = self.old
        self.tmp.cleanup()

    def write_lots(self, **override):
        import json
        lots = []
        for trade in intro_templates.TEMPLATES:
            item = {"trade": trade, "url": f"https://envision-connect.com/product/{trade}-pack/", "lot_id": trade, "steady": True, "page_gate": True, "checked_utc": "2026-12-03T09:00:00Z"}
            item.update(override)
            lots.append(item)
        (Path(self.tmp.name) / "intro_lots.json").write_text(json.dumps({"lots": lots}), encoding="utf-8")

    def go_live(self, *trades):
        for t in trades or intro_templates.TEMPLATES:
            intro_templates.approve(t, intro_templates.template_sha(t), "founder")
        intro_templates.confirm_privacy("SEO", "privacy page live")
        intro_templates.start("Master Controller", "R48 start 2026-12-03")


class RegisterTests(Base):
    def test_active_uk_limited_company_passes(self):
        self.assertEqual(intro_register.verify("01234567", "Acme Office Supplies Limited")[0], [])
        self.assertEqual(intro_register.verify("1234567", "ACME OFFICE SUPPLIES LTD")[0], [])  # a spreadsheet dropped the leading zero
        self.assertEqual(intro_register.verify("OC345678", "Gamma Security LLP")[0], [])
        self.assertEqual(intro_register.verify("04567890", "Delta Print plc")[0], [])

    def test_everything_else_is_refused(self):
        for number, name, word in [("05678901", "Dissolved Trading Ltd", "Active"), ("06789012", "Striking Ltd", "Active"), ("07890123", "Overseas Ltd", "United Kingdom"),
                                    ("08901234", "Coop Society", "limited company"), ("09999999", "Nobody Ltd", "not on the register"), ("", "Acme Office Supplies Ltd", "missing"),
                                    ("01234567", "Some Other Name Ltd", "does not match"), ("0123", "Acme Office Supplies Ltd", "")]:
            reasons, _ = intro_register.verify(number, name)
            self.assertTrue(reasons, (number, name))
            if word:
                self.assertIn(word, " ".join(reasons))

    def test_unreadable_register_page_fails_closed(self):
        def boom(number):
            raise intro_register.RegisterUnavailable("register page not readable")
        intro_register.FETCHER = boom
        with self.assertRaises(intro_register.RegisterUnavailable):
            intro_register.verify("09999999", "Nobody Ltd")

    def test_page_is_fetched_once_cached_with_its_date_and_refetched_when_stale(self):
        rec = {"name": "NEWCO TRADING LTD", "category": "Private limited Company", "status": "Active", "origin": "United Kingdom", "postcode": ""}
        intro_register.FETCHER = lambda n: self.fetched.append(n) or rec
        self.assertEqual(intro_register.verify("09999999", "Newco Trading Limited")[0], [])
        self.assertEqual(intro_register.verify("09999999", "Newco Trading Limited")[0], [])
        self.assertEqual(self.fetched, ["09999999"])  # the second call came from the local cache
        con = sqlite3.connect(intro_register.register_path())
        self.assertRegex(con.execute("SELECT checked_utc FROM company WHERE number='09999999'").fetchone()[0], r"^\d{4}-\d\d-\d\dT")
        con.execute("UPDATE company SET checked_utc='2026-01-01T00:00:00Z' WHERE number='09999999'")
        con.commit()
        con.close()
        intro_register.verify("09999999", "Newco Trading Limited")
        self.assertEqual(self.fetched, ["09999999", "09999999"])  # stale: read again

    def test_a_bulk_row_without_a_date_is_never_trusted(self):
        con = sqlite3.connect(intro_register.register_path())
        con.execute("UPDATE company SET checked_utc='' WHERE number='01234567'")
        con.commit()
        con.close()
        intro_register.FETCHER = lambda n: self.fetched.append(n) or {"name": "ACME OFFICE SUPPLIES LTD", "category": "Private limited Company", "status": "Dissolved", "origin": "United Kingdom", "postcode": ""}
        reasons, _ = intro_register.verify("01234567", "Acme Office Supplies Ltd")
        self.assertEqual(self.fetched, ["01234567"])
        self.assertIn("Active", " ".join(reasons))  # the fresh read, not the old row, decides

    def test_future_and_just_over_30_day_dates_are_stale(self):
        from datetime import datetime, timedelta, timezone
        stamp = lambda d: (datetime.now(timezone.utc) + d).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertTrue(intro_register._fresh(stamp(-timedelta(days=29, hours=23))))
        self.assertFalse(intro_register._fresh(stamp(-timedelta(days=30, hours=1))))
        self.assertFalse(intro_register._fresh(stamp(timedelta(days=2))))
        self.assertFalse(intro_register._fresh("garbage"))

    def test_register_page_parser(self):
        html = ("<html><title data-id=\"x\">ACME LTD overview - Find and update company information</title><body><dl><dt>Company status</dt><dd>Active</dd>"
                "<dt>Company type</dt><dd>Private limited Company</dd><dt>Incorporated on</dt><dd>1 May 2001</dd></dl></body></html>")
        rec = intro_register.parse_company_page(html, "01234567")
        self.assertEqual((rec["name"], rec["category"], rec["status"], rec["origin"]), ("ACME LTD", "Private limited Company", "Active", "United Kingdom"))
        self.assertEqual(intro_register.parse_company_page(html, "FC012345")["origin"], "Overseas")
        with self.assertRaises(intro_register.RegisterUnavailable):
            intro_register.parse_company_page("<html>captcha</html>", "01234567")
        striking = html.replace("<dd>Active</dd>", "<dd>Active - Proposal to Strike off</dd>")
        self.assertEqual(intro_register.parse_company_page(striking, "01234567")["status"], "Active - Proposal to Strike off")
        self.assertTrue(intro_register.verify.__doc__)

    def test_bad_register_file_is_refused(self):
        bad = Path(self.tmp.name) / "bad.csv"
        bad.write_text("a,b\n1,2\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            intro_register.load_basic_company_data(bad)


class GateTests(Base):
    def test_clean_lead_passes(self):
        self.assertEqual(intro_gate.check_lead(lead()), [])

    def test_named_person_and_free_mail_and_de_nl_refused(self):
        self.assertTrue(intro_gate.check_lead(lead(email="john.smith@acme-office.co.uk")))
        self.assertIn("named person", " ".join(intro_gate.check_lead(lead(email="jane@acme-office.co.uk"))))
        self.assertTrue(intro_gate.check_lead(lead(email="info@gmail.com", source_url="https://www.gmail.com/x")))
        self.assertIn("German or Dutch", " ".join(intro_gate.check_lead(lead(email="info@acme-office.de", source_url="https://acme-office.de/"))))
        self.assertIn("German or Dutch", " ".join(intro_gate.check_lead(lead(email="info@acme-office.nl", source_url="https://acme-office.nl/"))))
        self.assertEqual(intro_gate.check_lead(lead(email="Purchasing@Acme-Office.co.uk")), [])

    def test_source_must_be_recorded(self):
        self.assertTrue(intro_gate.check_lead(lead(source_kind="bought_list")))
        self.assertTrue(intro_gate.check_lead(lead(source_url="https://other-site.example/page")))
        self.assertTrue(intro_gate.check_lead(lead(source_url="http://www.acme-office.co.uk/contact")))
        self.assertIn("source_kind", " ".join(intro_gate.check_lead(lead(source_kind="own_lead_data", source_url="lead-row-1"))))  # CRM-only leads are never sent
        self.assertIn("longer than", " ".join(intro_gate.check_lead(lead(source_url="https://www.acme-office.co.uk/" + "a" * 200))))
        self.assertIn("source_seen", " ".join(intro_gate.check_lead(lead(source_seen=""))))
        self.assertIn("source_seen", " ".join(intro_gate.check_lead(lead(source_seen="not-a-date"))))
        self.assertIn("within the last", " ".join(intro_gate.check_lead(lead(source_seen="2026-11-25"), today=date(2026, 12, 3))))
        self.assertIn("within the last", " ".join(intro_gate.check_lead(lead(source_seen="2026-12-04"), today=date(2026, 12, 3))))
        self.assertEqual(intro_gate.check_lead(lead(source_seen="2026-11-26"), today=date(2026, 12, 3)), [])

    def test_refusal_text_never_repeats_the_local_part(self):
        reasons = " ".join(intro_gate.check_lead(lead(email="john.smith@acme-office.co.uk")))
        self.assertNotIn("john", reasons.lower())
        self.assertNotIn("smith", reasons.lower())
        self.assertIn("named person", reasons)

    def test_trade_must_be_known(self):
        self.assertTrue(intro_gate.check_lead(lead(trade="weapons")))

    def test_suppressed_address_and_domain_refused(self):
        store.add_suppression("sales@acme-office.co.uk", "do_not_contact", "t")
        self.assertIn("do-not-contact", " ".join(intro_gate.check_lead(lead())))
        store.add_suppression("@beta-it.co.uk", "unsubscribe", "t")
        self.assertTrue(intro_gate.check_lead(lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")))

    def test_suppression_list_unreadable_fails_closed(self):
        os.remove(store.db_path())
        with self.assertRaises(store.SuppressionUnavailable):
            intro_gate.check_lead(lead())

    def test_contacted_before_address_or_company(self):
        con = store.connect_write()
        store.record_draft(con, "s1", "sales@acme-office.co.uk", "old-campaign", "drafted", "x", "y", "<m@x>", "t", "subj", "b", "u", "trade", "")
        con.close()
        self.assertIn("contacted before", " ".join(intro_gate.check_lead(lead())))
        # the company, through a different address
        with closing(intro_gate._intro_connect()) as ic:
            self.assertTrue(intro_gate.reserve_company("02345678", "info@beta-it.co.uk", "s2", "it-support", ic))
            ic.commit()
        self.assertIn("company has been contacted", " ".join(intro_gate.check_lead(lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/"))))
        with closing(intro_gate._intro_connect()) as ic:
            self.assertFalse(intro_gate.reserve_company("02345678", "sales@beta-it.co.uk", "s3", "it-support", ic))


class TemplateTests(Base):
    def test_every_template_is_short_plain_and_priceless(self):
        import re
        for trade in intro_templates.TEMPLATES:
            self.assertLess(intro_templates.body_words(trade), intro_templates.BODY_WORD_LIMIT)
            body = intro_templates.TEMPLATES[trade]["body"]
            self.assertEqual(body.count("{lot_url}"), 1)
            self.assertIsNone(re.search(r"[£€$]|\d", body + intro_templates.TEMPLATES[trade]["subject"]))
            self.assertIn("privacy-policy", body)
            self.assertNotRegex(body.lower(), r"total|price|cost|free")

    def test_approval_is_bound_to_the_exact_text(self):
        self.assertFalse(intro_templates.is_approved("office-supplies"))
        with self.assertRaises(ValueError):
            intro_templates.approve("office-supplies", "0" * 64, "founder")
        intro_templates.approve("office-supplies", intro_templates.template_sha("office-supplies"), "founder")
        self.assertTrue(intro_templates.is_approved("office-supplies"))
        old = intro_templates.TEMPLATES["office-supplies"]["subject"]
        try:
            intro_templates.TEMPLATES["office-supplies"]["subject"] = old + " today"
            self.assertFalse(intro_templates.is_approved("office-supplies"))  # an edit voids the approval
        finally:
            intro_templates.TEMPLATES["office-supplies"]["subject"] = old
        self.assertTrue(intro_templates.is_approved("office-supplies"))

    def test_start_and_stop(self):
        self.assertFalse(intro_templates.is_started())
        intro_templates.confirm_privacy("SEO", "ref")
        with self.assertRaises(ValueError):
            intro_templates.start("", "")
        intro_templates.start("MC", "ref")
        self.assertTrue(intro_templates.is_started())
        intro_templates.stop()
        self.assertFalse(intro_templates.is_started())


class DecideTests(Base):
    def lots(self):
        return intro_sender.load_lots(THU_10)

    def test_clean_message_passes_every_gate(self):
        d = intro_sender.decide([lead()], self.lots())[0]
        self.assertEqual((d["status"], d["reason"]), ("ok", ""))
        msg = d["msg"]
        self.assertEqual(msg["From"], "Envision Connect Sales <sales@envision-connect.com>")
        self.assertEqual(msg["Reply-To"], "sales@envision-connect.com")
        text = msg.get_content()
        self.assertIn("utm_source=email&utm_medium=direct&utm_campaign=office-supplies", text)
        self.assertIn("on your company website,", text)
        self.assertIn("Acme Office Supplies Ltd", text)
        for needle in ("KvK", "VAT", "Rijswijk", "+44 (0) 20 4646 7221", "privacy-policy", "reply STOP"):
            self.assertIn(needle, text)
        self.assertEqual(msg["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertFalse(config.message_shows_forbidden_phone(msg))
        self.assertEqual(text.count("https://envision-connect.com/product/"), 1)

    def test_all_four_trades_render_clean(self):
        leads = [lead(trade="it-support", email="info@acme-office.co.uk"),
                 lead(email="info@gamma-security.co.uk", company="Gamma Security LLP", number="OC345678", trade="cctv-dashcam", source_url="https://gamma-security.co.uk/"),
                 lead(email="accounts@delta-print.co.uk", company="Delta Print plc", number="04567890", trade="print-photo", source_url="https://delta-print.co.uk/about"),
                 lead(email="purchasing@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="office-supplies", source_url="https://beta-it.co.uk/")]
        for d in intro_sender.decide(leads, self.lots()):
            self.assertEqual((d["status"], d["reason"]), ("ok", ""))

    def test_other_business_name_in_company_is_refused_by_the_never_list(self):
        d = intro_sender.decide([lead(company="Acme Office Supplies Ltd OldCo Trading")], self.lots())[0]
        self.assertEqual(d["status"], "blocked")

    def test_primary_rule_blocks_a_priced_or_cross_business_template(self):
        t = intro_templates.TEMPLATES["office-supplies"]
        old = t["body"]
        try:
            for bad in ("Only 5 pounds a box today.", "We also trade as OldCo Trading."):
                t["body"] = old.replace("Hello,", "Hello, " + bad, 1)
                d = intro_sender.decide([lead()], self.lots())[0]
                self.assertEqual((d["status"], d["stage"]), ("blocked", "primary_rule"), bad)
        finally:
            t["body"] = old
        self.assertEqual(intro_sender.decide([lead()], self.lots())[0]["status"], "ok")

    def test_unapproved_lots_are_never_linked(self):
        for override in ({"steady": False}, {"page_gate": False}, {"checked_utc": "2026-11-01T09:00:00Z"}, {"url": "https://other.example/x/"}, {"url": "https://envision-connect.com/p/?x=1"}):
            self.write_lots(**override)
            d = intro_sender.decide([lead()], intro_sender.load_lots(THU_10))[0]
            self.assertEqual((d["status"], d["stage"]), ("blocked", "lot"), override)
        os.remove(intro_sender.lots_path())
        with self.assertRaises(intro_sender.SendRefused):
            intro_sender.load_lots(THU_10)

    def test_same_company_or_address_twice_in_a_batch(self):
        a, b = lead(), lead(email="info@acme-office.co.uk")
        out = intro_sender.decide([a, b, lead()], self.lots())
        self.assertEqual([d["status"] for d in out], ["ok", "blocked", "blocked"])


class SendTests(Base):
    def send(self, leads, transport=None, now=THU_10, dry_run=False, sync=fresh_sync):
        return intro_sender.send_batch(leads, transport or FakeTransport(), now=now, dry_run=dry_run, sync=sync)

    def claims(self):
        with closing(intro_gate._intro_connect()) as ic:
            companies = ic.execute("SELECT COUNT(*) FROM intro_company").fetchone()[0]
            logs = ic.execute("SELECT COUNT(*) FROM intro_log").fetchone()[0]
        with closing(store.connect_read()) as mc:
            drafts = mc.execute("SELECT COUNT(*) FROM sent").fetchone()[0]
        return companies, logs, drafts

    def test_missing_sync_sends_nothing_and_claims_nothing(self):
        self.go_live()
        t = FakeTransport()
        with self.assertRaises(intro_sender.SendRefused):
            self.send([lead()], t, sync=lambda: None)  # the sync "succeeded" but never stamped the time
        self.assertEqual((t.sent, self.claims()), ([], (0, 0, 0)))

    def test_failed_sync_sends_nothing_and_claims_nothing(self):
        self.go_live()
        t = FakeTransport()

        def boom():
            raise OSError("store unreachable")
        with self.assertRaises(intro_sender.SendRefused):
            self.send([lead()], t, sync=boom)
        self.assertEqual((t.sent, self.claims()), ([], (0, 0, 0)))

    def test_a_sync_that_does_not_stamp_this_run_is_refused_even_if_an_older_stamp_is_recent(self):
        self.go_live()
        fresh_sync()  # an earlier sync, even one made this same second: inside the 15-minute window
        t = FakeTransport()
        with self.assertRaises(intro_sender.SendRefused):
            self.send([lead()], t, sync=lambda: None)  # this run's sync "returned" without completing
        self.assertEqual((t.sent, self.claims()), ([], (0, 0, 0)))

    def test_stale_sync_sends_nothing_and_claims_nothing(self):
        self.go_live()
        t = FakeTransport()
        with mock.patch.object(store, "unsub_sync_age_hours", return_value=1.0):
            with self.assertRaises(intro_sender.SendRefused):
                self.send([lead()], t)
        self.assertEqual((t.sent, self.claims()), ([], (0, 0, 0)))

    def test_fresh_sync_sends_and_a_token_from_that_sync_blocks_the_recipient(self):
        self.go_live()
        t = FakeTransport()
        self.assertEqual(self.send([lead()], t)["sent"], 1)
        t2 = FakeTransport()
        other = lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")
        token = store.token_for("info@beta-it.co.uk")
        res = self.send([other], t2, sync=lambda: store.add_unsub_tokens([(token, "2026-12-03T10:00:00Z")]))  # the recipient used the website link a moment ago
        self.assertEqual((res["sent"], t2.sent, res["outcomes"][0]["stage"]), (0, [], "suppression"))

    def test_sync_goes_stale_mid_run_stops_the_run(self):
        self.go_live()
        t = FakeTransport()
        ages = iter([0.0, 0.0, 1.0])  # fresh at the batch gate and before the first send, stale before the second
        with mock.patch.object(store, "unsub_sync_age_hours", side_effect=lambda: next(ages)):
            res = self.send([lead(), lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], t)
        self.assertEqual((res["sent"], len(t.sent), res["outcomes"][1]["stage"]), (1, 1, "sync"))

    def test_dry_run_never_syncs_or_opens_the_transport(self):
        class Spy(FakeTransport):
            def open(inner):
                raise AssertionError("opened")
        res = self.send([lead()], Spy(), dry_run=True, sync=lambda: (_ for _ in ()).throw(AssertionError("synced")))
        self.assertEqual(res["outcomes"][0]["status"], "would_send")

    def test_credential_or_login_failure_before_any_claim_leaves_the_company_retryable(self):
        self.go_live()

        class NoLogin(FakeTransport):
            def open(inner):
                raise intro_sender.NotSubmitted("SMTP session not opened (CredentialUnavailable)")
        with self.assertRaises(intro_sender.SendRefused):
            self.send([lead()], NoLogin())
        self.assertEqual(self.claims(), (0, 0, 0))
        t = FakeTransport()
        self.assertEqual(self.send([lead()], t)["sent"], 1)  # the corrected rerun reaches the same company

    def test_sender_refused_after_the_claim_releases_it_and_stops_the_run(self):
        self.go_live()
        t = FakeTransport(fail=intro_sender.NotSubmitted("sender refused before the message was accepted"))
        second = lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")
        res = self.send([lead(), second], t)
        self.assertEqual((res["sent"], res["outcomes"][0]["status"], len(res["outcomes"])), (0, "not_sent", 1))
        self.assertEqual(self.claims(), (0, 0, 0))
        self.assertEqual(self.send([lead()], FakeTransport())["sent"], 1)

    def test_transport_is_closed_after_a_live_run(self):
        self.go_live()

        class Tracked(FakeTransport):
            opened = closed = 0

            def open(inner):
                inner.opened += 1

            def close(inner):
                inner.closed += 1
        t = Tracked()
        self.send([lead()], t)
        self.assertEqual((t.opened, t.closed), (1, 1))

    def test_crm_only_and_undated_leads_never_reach_the_transport_and_the_evidence_is_kept(self):
        self.go_live()
        t = FakeTransport()
        res = self.send([lead(source_kind="own_lead_data", source_url="crm-1"), lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/", source_seen="")], t)
        self.assertEqual((res["sent"], t.sent), (0, []))
        stale = self.send([lead(source_seen="2026-11-01")], t)
        self.assertEqual((stale["sent"], t.sent), (0, []))
        self.assertEqual(self.send([lead()], t)["sent"], 1)
        with closing(intro_gate._intro_connect()) as ic:
            src = ic.execute("SELECT source FROM intro_log").fetchone()[0]
        self.assertTrue(src.startswith("seen 2026-12-03 own_website: https://www.acme-office.co.uk/contact"))

    def test_dry_run_sends_nothing_and_needs_no_approval(self):
        t = FakeTransport()
        res = self.send([lead()], t, dry_run=True)
        self.assertEqual((res["sent"], res["outcomes"][0]["status"], res["outcomes"][0]["to"]), (0, "would_send", "s***@acme-office.co.uk"))
        self.assertEqual(t.sent, [])

    def test_refused_until_started_and_approved(self):
        t = FakeTransport()
        with self.assertRaisesRegex(intro_sender.SendRefused, "not started"):
            self.send([lead()], t)
        with self.assertRaisesRegex(ValueError, "Business prospects"):
            intro_templates.start("MC", "ref")  # refused until the privacy paragraph is confirmed live
        intro_templates.confirm_privacy("SEO", "privacy page live")
        intro_templates.start("MC", "ref")
        with self.assertRaisesRegex(intro_sender.SendRefused, "not approved"):
            self.send([lead()], t)
        self.assertEqual(t.sent, [])
        self.go_live()
        self.assertEqual(self.send([lead()], t)["sent"], 1)

    def test_business_hours_only(self):
        self.go_live()
        for when in (THU_18, SAT_10):
            with self.assertRaisesRegex(intro_sender.SendRefused, "business hours"):
                self.send([lead()], FakeTransport(), now=when)
        self.assertFalse(intro_sender.in_business_hours(dt.datetime(2026, 7, 1, 7, 30, tzinfo=dt.timezone.utc)))  # 08:30 BST: not yet 09:00
        self.assertTrue(intro_sender.in_business_hours(dt.datetime(2026, 7, 1, 8, 30, tzinfo=dt.timezone.utc)))   # 09:30 BST

    def test_send_logs_everything_and_marks_company_and_ledger(self):
        self.go_live()
        t = FakeTransport()
        res = self.send([lead()], t)
        self.assertEqual((res["sent"], len(t.sent)), (1, 1))
        recipient, data = t.sent[0]
        self.assertEqual(recipient, "sales@acme-office.co.uk")
        self.assertIn(b"X-Envision-Send-Ref", data)
        with closing(intro_gate._intro_connect()) as ic:
            row = ic.execute("SELECT company_number, address, trade, template_sha, lot_url, status FROM intro_log").fetchone()
        self.assertEqual(row[:3], ("01234567", "sales@acme-office.co.uk", "office-supplies"))
        self.assertEqual(row[3], intro_templates.template_sha("office-supplies"))
        self.assertTrue(row[4].startswith("https://envision-connect.com/product/office-supplies-pack/") and "utm_campaign=office-supplies" in row[4])
        self.assertEqual(row[5], "sent")
        self.assertEqual(store.drafts_last_day("main"), 1)
        # one per company, ever: the same company through another address, and the same address again
        res2 = self.send([lead(email="info@acme-office.co.uk")], t)
        self.assertEqual((res2["sent"], res2["outcomes"][0]["stage"]), (0, "eligibility"))
        self.assertEqual(self.send([lead()], t)["sent"], 0)
        self.assertEqual(len(t.sent), 1)

    def test_daily_cap_is_20(self):
        self.go_live()
        con = store.connect_write()
        for i in range(20):
            store.record_draft(con, f"x{i}", f"a{i}@filler.example", "cust", "sent", "b", "e", f"<m{i}@x>", "t", "s", "b", "u", "main", "")
        con.close()
        t = FakeTransport()
        res = self.send([lead()], t)
        self.assertEqual((res["sent"], res["outcomes"][0]["status"], res["outcomes"][0]["stage"]), (0, "deferred", "cap"))
        self.assertEqual(t.sent, [])
        with closing(intro_gate._intro_connect()) as ic:  # the company was not claimed by a refused send
            self.assertFalse(intro_gate.company_contacted("01234567", ic))

    def test_batch_sends_at_most_what_is_left_of_the_cap(self):
        self.go_live()
        self.assertEqual(config.daily_cap("main"), 20)
        con = store.connect_write()
        for i in range(19):
            store.record_draft(con, f"x{i}", f"a{i}@filler.example", "cust", "sent", "b", "e", f"<m{i}@x>", "t", "s", "b", "u", "main", "")
        con.close()
        t = FakeTransport()
        res = self.send([lead(), lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], t)
        self.assertEqual((res["sent"], len(t.sent)), (1, 1))

    def test_two_hard_bounces_halt_the_batch(self):
        self.go_live()
        t = FakeTransport()
        self.assertEqual(self.send([lead()], t)["sent"], 1)
        self.assertEqual(self.send([lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], t)["sent"], 1)
        store.add_suppression("sales@acme-office.co.uk", "bounce_hard", "t")
        third = lead(email="info@delta-print.co.uk", company="Delta Print plc", number="04567890", trade="print-photo", source_url="https://delta-print.co.uk/")
        self.assertEqual(self.send([third], t)["sent"], 1)  # one bounce: not yet
        store.add_suppression("info@beta-it.co.uk", "bounce_hard", "t")
        fourth = lead(email="sales@gamma-security.co.uk", company="Gamma Security LLP", number="OC345678", trade="cctv-dashcam", source_url="https://gamma-security.co.uk/")
        res = self.send([fourth], t)
        self.assertEqual((res["sent"], res["outcomes"][0]["status"]), (0, "halted"))
        self.assertIn("2 hard bounces", res["outcomes"][0]["reason"])
        self.assertEqual(len(t.sent), 3)

    def test_one_complaint_halts(self):
        self.go_live()
        t = FakeTransport()
        self.send([lead()], t)
        store.add_suppression("sales@acme-office.co.uk", "complaint", "t")
        res = self.send([lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], t)
        self.assertEqual(res["outcomes"][0]["status"], "halted")
        self.assertEqual(len(t.sent), 1)

    def test_a_bounce_from_an_unrelated_address_does_not_halt(self):
        self.go_live()
        store.add_suppression("a@elsewhere.example", "bounce_hard", "t")
        store.add_suppression("b@elsewhere.example", "bounce_hard", "t")
        store.add_suppression("c@elsewhere.example", "complaint", "t")
        self.assertEqual(self.send([lead()], FakeTransport())["sent"], 1)

    def test_recipient_refused_is_suppressed_and_logged_failed(self):
        self.go_live()
        t = FakeTransport(fail=smtplib.SMTPRecipientsRefused({"sales@acme-office.co.uk": (550, b"no")}))
        res = self.send([lead()], t)
        self.assertEqual(res["outcomes"][0]["status"], "failed")
        self.assertEqual(store.check_suppressed("sales@acme-office.co.uk"), (True, "bounce_hard"))

    def test_recipient_refused_releases_the_company_keeps_the_address_failed_and_the_run_continues(self):
        self.go_live()
        second = lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")

        class RefuseFirst(FakeTransport):
            def send(inner, data, recipient):
                if recipient == "sales@acme-office.co.uk":
                    raise smtplib.SMTPRecipientsRefused({recipient: (550, b"no")})
                super().send(data, recipient)
        t = RefuseFirst()
        res = self.send([lead(), second], t)
        self.assertEqual([o["status"] for o in res["outcomes"]], ["failed", "sent"])  # the run continued past the refusal
        with closing(intro_gate._intro_connect()) as ic:
            self.assertFalse(intro_gate.company_contacted("01234567", ic))  # the company claim was released
            self.assertTrue(intro_gate.company_contacted("02345678", ic))
            self.assertEqual(ic.execute("SELECT status FROM intro_log WHERE address='sales@acme-office.co.uk'").fetchone()[0], "failed")  # the address stays on record
        self.assertEqual(store.check_suppressed("sales@acme-office.co.uk"), (True, "bounce_hard"))
        again = self.send([lead()], FakeTransport())  # the refused address is never retried
        self.assertEqual((again["sent"], again["outcomes"][0]["status"]), (0, "blocked"))
        other = lead(email="info@acme-office.co.uk")  # a different contact at the same company is gated like any other lead and can now be reached
        t3 = FakeTransport()
        self.assertEqual(self.send([other], t3)["sent"], 1)

    def test_refused_recipient_is_suppressed_before_the_company_is_released(self):
        self.go_live()
        seen = {}
        real = store.add_suppression

        def spy(address, *a, **k):
            with closing(intro_gate._intro_connect()) as ic:
                seen["claimed_during_suppression"] = intro_gate.company_contacted("01234567", ic)
            return real(address, *a, **k)
        t = FakeTransport(fail=smtplib.SMTPRecipientsRefused({"sales@acme-office.co.uk": (550, b"no")}))
        with mock.patch.object(store, "add_suppression", side_effect=spy):
            self.send([lead()], t)
        self.assertTrue(seen["claimed_during_suppression"])
        with closing(intro_gate._intro_connect()) as ic:
            self.assertFalse(intro_gate.company_contacted("01234567", ic))

    def test_refusal_that_cannot_be_recorded_keeps_the_company_claimed_and_stops_the_run(self):
        self.go_live()
        second = lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")
        t = FakeTransport(fail=smtplib.SMTPRecipientsRefused({"sales@acme-office.co.uk": (550, b"no")}))
        with mock.patch.object(store, "add_suppression", side_effect=OSError("disk")):
            res = self.send([lead(), second], t)
        self.assertEqual([o["status"] for o in res["outcomes"]], ["unknown"])  # stopped: the second lead was not attempted
        with closing(intro_gate._intro_connect()) as ic:
            self.assertTrue(intro_gate.company_contacted("01234567", ic))  # still claimed

    def test_default_smtp_profile_is_titan(self):
        self.assertEqual(intro_sender.SmtpTransport().profile, "titan")
        self.assertEqual(intro_sender.SMTP_PROFILES["titan"], ("smtp.titan.email", 465, "ssl"))

    def test_unknown_send_error_stops_the_batch_and_keeps_the_reservation(self):
        self.go_live()
        t = FakeTransport(fail=TimeoutError("slow"))
        two = [lead(), lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")]
        res = self.send(two, t)
        self.assertEqual([o["status"] for o in res["outcomes"]], ["unknown"])  # the batch stopped at the unknown state; the second lead was not attempted
        with closing(intro_gate._intro_connect()) as ic:
            self.assertTrue(intro_gate.company_contacted("01234567", ic))  # never sent twice because the first state is unknown
        self.assertEqual(self.send([lead(email="info@acme-office.co.uk")], FakeTransport())["sent"], 0)

    def test_suppression_added_after_the_decision_still_stops_the_send(self):
        self.go_live()
        decision = intro_sender.decide([lead()], intro_sender.load_lots(THU_10))[0]
        self.assertEqual(decision["status"], "ok")
        intro_gate.init_intro_db()
        store.add_suppression("sales@acme-office.co.uk", "unsubscribe", "t")  # the STOP arrives between the check and the send
        t, o = FakeTransport(), {}
        intro_sender._send_one(decision, t, THU_10, o)
        self.assertEqual((o["status"], o["stage"], t.sent), ("blocked", "suppression", []))

    def test_refused_recipients_count_toward_the_bounce_halt(self):
        self.go_live()
        refuse = smtplib.SMTPRecipientsRefused({"x": (550, b"no")})
        self.send([lead()], FakeTransport(fail=refuse))
        self.send([lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], FakeTransport(fail=refuse))
        res = self.send([lead(email="info@delta-print.co.uk", company="Delta Print plc", number="04567890", trade="print-photo", source_url="https://delta-print.co.uk/")])
        self.assertEqual(res["outcomes"][0]["status"], "halted")

    def test_a_batch_file_cannot_claim_the_r48_marker_through_write_drafts(self):
        from envision_mail import drafts
        row = intro_sender.row_for(lead(), "https://envision-connect.com/product/office-supplies-pack/")
        self.assertEqual(intro_sender.primary_rule.check_purpose(row, "main"), [])  # the sender's own row passes
        out = drafts.plan([row], "office-supplies", "main")[0]
        self.assertEqual((out["status"], out["stage"]), ("blocked", "primary_rule"))
        self.assertNotIn("intro_ruling", out["row"])

    def test_the_send_is_logged_before_the_message_leaves(self):
        self.go_live()
        seen = {}

        class Peek(FakeTransport):
            def send(inner, data, recipient):
                with closing(intro_gate._intro_connect()) as ic:
                    seen["row"] = ic.execute("SELECT address, status FROM intro_log").fetchone()
                super().send(data, recipient)

        self.send([lead()], Peek())
        self.assertEqual(seen["row"], ("sales@acme-office.co.uk", "sending"))
        with closing(intro_gate._intro_connect()) as ic:
            self.assertEqual(ic.execute("SELECT status FROM intro_log").fetchone()[0], "sent")

    def test_an_unknown_send_state_counts_toward_the_halt_window(self):
        self.go_live()
        self.send([lead()], FakeTransport(fail=TimeoutError("slow")))  # may or may not have gone: log row stays 'sending'
        with closing(intro_gate._intro_connect()) as ic:
            self.assertEqual(ic.execute("SELECT status FROM intro_log").fetchone()[0], "sending")
        store.add_suppression("sales@acme-office.co.uk", "complaint", "t")
        res = self.send([lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")])
        self.assertEqual(res["outcomes"][0]["status"], "halted")

    def test_a_complaint_arriving_after_the_decision_halts_inside_the_lock(self):
        self.go_live()
        self.send([lead()])
        decision = intro_sender.decide([lead(email="info@beta-it.co.uk", company="Beta IT Services Ltd", number="02345678", trade="it-support", source_url="https://beta-it.co.uk/")], intro_sender.load_lots(THU_10))[0]
        self.assertEqual(decision["status"], "ok")
        store.add_suppression("sales@acme-office.co.uk", "complaint", "t")  # lands between the decision and the send
        t, o = FakeTransport(), {}
        self.assertTrue(intro_sender._send_one(decision, t, THU_10, o))
        self.assertEqual((o["status"], t.sent), ("halted", []))

    def test_suppressed_lead_is_never_sent(self):
        self.go_live()
        store.add_suppression("@acme-office.co.uk", "do_not_contact", "t")
        t = FakeTransport()
        res = self.send([lead()], t)
        self.assertEqual((res["sent"], t.sent), (0, []))

    def test_store_credential_purpose_send_targets_the_send_credential(self):
        from unittest import mock
        from envision_mail import cli, credential
        with mock.patch.object(credential, "prompt_and_store") as stored:
            self.assertEqual(cli.main(["store-credential", "--mailbox", "main", "--purpose", "send"]), 0)
            stored.assert_called_once_with("Exsel:EnvisionMail:SalesSend", "sales@envision-connect.com")
            stored.reset_mock()
            self.assertEqual(cli.main(["store-credential", "--mailbox", "main"]), 0)
            stored.assert_called_once_with(config.MAILBOXES["main"]["credential_target"], "sales@envision-connect.com")
            self.assertEqual(cli.main(["store-credential", "--mailbox", "trade", "--purpose", "send"]), 2)  # refused: send credential is sales@ only
            stored.assert_called_once()

    def test_smtp_transport_needs_the_founders_stored_credential(self):
        with self.assertRaises(ValueError):
            intro_sender.SmtpTransport("nowhere")
        self.assertEqual(intro_sender.MAILBOX, "main")
        self.assertEqual(config.MAILBOXES["main"]["address"], "sales@envision-connect.com")


if __name__ == "__main__":
    unittest.main()

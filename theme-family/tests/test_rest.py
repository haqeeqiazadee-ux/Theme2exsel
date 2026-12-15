"""Bridge REST intake, purchase guard and downloads, through the real handlers. Includes a
regression test for each Codex QA finding on c14fc14."""
import json
import pathlib
import subprocess
import tempfile
import unittest
import zipfile

from helpers import ROOT, profile, rest, direct

TMP = pathlib.Path(tempfile.gettempdir())


def csv_file(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, dir=TMP)
    f.write(text)
    f.close()
    return f.name


def xlsx_file(rows):
    """Minimal real XLSX: shared strings for text, numbers inline, as Excel writes them."""
    strings, idx = [], {}
    def cell(ref, v):
        if isinstance(v, (int, float)):
            return '<c r="%s"><v>%s</v></c>' % (ref, v)
        if v not in idx:
            idx[v] = len(strings)
            strings.append(v)
        return '<c r="%s" t="s"><v>%d</v></c>' % (ref, idx[v])
    sheet = "".join('<row r="%d">%s</row>' % (i + 1, "".join(cell("%s%d" % ("ABCDEFG"[j], i + 1), v) for j, v in enumerate(r))) for i, r in enumerate(rows))
    path = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False, dir=TMP).name
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Prices" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", '<?xml version="1.0"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">%s</sst>' % "".join("<si><t>%s</t></si>" % s for s in strings))
        z.writestr("xl/worksheets/sheet1.xml", '<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>%s</sheetData></worksheet>' % sheet)
    return path


def upload(path, name):
    return {"file": {"name": name, "size": pathlib.Path(path).stat().st_size, "tmp_name": path, "error": 0}}


CSV = "EAN,Title\n4006381333931,Good pen\n4006381333932,Bad check digit\n,No identifier at all\n\n012345678905,Good UPC\n"


class Intake(unittest.TestCase):
    def test_profit_sheet_csv_keeps_invalid_rows(self):
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": upload(csv_file(CSV), "list.csv")}])
        self.assertEqual(out[0]["status"], 201, out[0])
        self.assertEqual((out[0]["data"]["lines"], out[0]["data"]["invalid"]), (4, 2))
        lines = out[-1]["results"]["t2xb_results_P8"]["lines"]
        self.assertEqual([l.get("status") for l in lines], ["NOT_CHECKED", "INVALID", "INVALID", "NOT_CHECKED"])
        self.assertEqual([l.get("reason") for l in lines if l.get("status") == "INVALID"], ["invalid_gtin", "no_identifier"])

    def test_profit_sheet_xlsx_reads_rows(self):
        path = xlsx_file([["EAN", "Title", "Qty"], ["4006381333931", "Good pen", 3], ["999", "Bad", 1], [12345678905, "Numeric UPC cell", 2]])
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": upload(path, "prices.xlsx")}])
        self.assertEqual(out[0]["status"], 201, out[0])
        lines = out[-1]["results"]["t2xb_results_P8"]["lines"]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["gtin"], "04006381333931")
        self.assertEqual(lines[0]["title"], "Good pen")
        self.assertEqual(lines[1]["status"], "INVALID")
        self.assertEqual(lines[2]["gtin"], "00012345678905")

    def test_unreadable_upload_is_refused_not_reported_as_success(self):
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": upload(csv_file("Name,Colour\nPen,Blue\n"), "x.csv")},
                                        {"form": "profit_sheet", "files": upload(xlsx_file([["EAN"]]), "empty.xlsx")}])
        self.assertEqual([o["status"] for o in out[:2]], [422, 422])
        self.assertEqual(out[-1]["posts"], 0)

    def test_replay_returns_first_reference(self):
        k = "b" * 32
        f = csv_file(CSV)
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "idem": k, "files": upload(f, "a.csv")}, {"form": "profit_sheet", "idem": k, "files": upload(f, "a.csv")}])
        self.assertEqual([o["status"] for o in out[:2]], [201, 200])
        self.assertEqual(out[1]["data"]["reference"], out[0]["data"]["reference"])
        self.assertEqual(out[-1]["posts"], 1)

    def test_concurrent_same_key_creates_one_record(self):
        """Four processes, one key, one shared atomic store: exactly one record."""
        store = tempfile.mkdtemp(dir=TMP)
        f = csv_file(CSV)
        p = profile("P8")
        opts = {"slug": p["slug"], "site_id": "P8", "bridge": True, "user": 4, "store_dir": store,
                "calls": [{"form": "profit_sheet", "idem": "c" * 32, "files": upload(f, "a.csv")}]}
        procs = [subprocess.Popen(["php", str(ROOT / "tests/php/rest.php"), json.dumps(opts)], stdout=subprocess.PIPE, text=True) for _ in range(4)]
        outs = [json.loads(pr.communicate(timeout=60)[0]) for pr in procs]
        created = sum(o[-1]["posts"] for o in outs)
        statuses = sorted(o[0]["status"] for o in outs)
        self.assertEqual(created, 1, statuses)
        self.assertEqual(statuses.count(201), 1)
        self.assertTrue(all(s in (200, 201, 409) for s in statuses))

    def test_bad_nonce_and_idempotency(self):
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "nonce": "forged"}, {"form": "profit_sheet", "idem": "not-hex"}])
        self.assertEqual([o.get("status") for o in out[:2]], [403, 400])
        self.assertEqual(out[-1]["posts"], 0)

    def test_rate_limit(self):
        out = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": upload(csv_file(CSV), "a.csv")} for _ in range(6)])
        self.assertEqual([o["status"] for o in out[:6]], [201] * 5 + [429])

    def test_forged_site(self):
        out = rest("P8", slug="theme2exsel-exsel-trade", user=4, calls=[{"form": "profit_sheet"}])
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (403, "site"))

    def test_closed_forms(self):
        self.assertEqual(rest("P9", calls=[{"form": "quote", "params": {}}])[0]["data"]["code"], "closed")
        self.assertEqual(rest("P7", calls=[{"form": "enquiry", "params": {}}])[0]["data"]["code"], "closed")
        self.assertEqual(rest("P10", calls=[{"form": "quote", "params": {}}])[0]["status"], 404)

    def test_upload_requires_login_and_real_upload(self):
        self.assertEqual(rest("P8", calls=[{"form": "profit_sheet"}])[0]["status"], 401)
        forged = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": {"file": {"name": "list.csv", "size": 20, "tmp_name": "/etc/passwd", "error": 0}}}])
        self.assertEqual((forged[0]["status"], forged[0]["data"]["code"]), (422, "upload"))


def patched_plugin(commerce_ids):
    """A temporary copy of the bridge whose P4 profile also allows the given product ids, to
    exercise the positive intake path (no shipped package takes a file today)."""
    import shutil
    dst = pathlib.Path(tempfile.mkdtemp(dir=TMP)) / "theme2exsel-platform-bridge"
    shutil.copytree(ROOT / "plugins/theme2exsel-platform-bridge", dst)
    cfg = dst / "config/sites/P4.json"
    p = json.loads(cfg.read_text())
    p["commerce"]["product_ids"] = sorted(set(p["commerce"]["product_ids"]) | set(commerce_ids))
    cfg.write_text(json.dumps(p))
    return str(dst)


SUPPLIER_CSV = "identifier,cost,currency\n4006381333931,2.50,GBP\nB000000001,3.10,GBP\n"
PRODUCT_META = {"4353": {"_ys_key": "profit-passports"}, "4360": {"_ys_key": "supplier-analysis"}}


def order(oid, customer, items, paid=True, status="processing", meta=None, item_meta=None):
    return {"id": oid, "customer": customer, "paid": paid, "status": status, "items": items, "meta": meta or {}, "item_meta": item_meta or []}


class P4Intake(unittest.TestCase):
    """Order-linked uploads on the existing YouSell worker contract (real mu-plugin code)."""

    def call(self, orders, number, plugin_dir=None, body=SUPPLIER_CSV, user=7, market="UK", establishment="UK", idem=None):
        f = csv_file(body)
        c = {"form": "intake", "params": {"order_number": str(number), "market": market, "establishment": establishment}, "files": upload(f, "supplier.csv")}
        if idem:
            c["idem"] = idem
        kw = {"user": user, "ys_orders": orders, "product_meta": PRODUCT_META, "calls": [c]}
        if plugin_dir:
            kw["plugin_dir"] = plugin_dir
        return rest("P4", **kw)

    def test_nonexistent_order_refused(self):
        out = self.call([order(700, 7, [4360])], 999999999)
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (422, "order"))
        self.assertEqual(out[-1]["posts"], 0)

    def test_other_customers_order_gets_the_same_answer(self):
        a = self.call([order(701, 8, [4360])], 701, plugin_dir=patched_plugin([4360]))
        b = self.call([order(701, 8, [4360])], 999999999, plugin_dir=patched_plugin([4360]))
        self.assertEqual(a[0]["status"], 422)
        self.assertEqual(a[0]["data"], b[0]["data"], "no order enumeration")

    def test_unpaid_order_refused(self):
        out = self.call([order(702, 7, [4360], paid=False, status="pending")], 702, plugin_dir=patched_plugin([4360]))
        self.assertEqual(out[0]["data"]["code"], "order_unpaid")

    def test_package_without_file_input_refused(self):
        out = self.call([order(703, 7, [4353])], 703)
        self.assertEqual(out[0]["data"]["code"], "order", "profit passports take no uploaded file")

    def test_closed_package_refused(self):
        out = self.call([order(704, 7, [4360])], 704)
        self.assertEqual(out[0]["data"]["code"], "order", "supplier analysis is not open on P4")

    def test_accepted_upload_is_attached_for_the_worker(self):
        plugin = patched_plugin([4360])
        out = self.call([order(705, 7, [4360])], 705, plugin_dir=plugin)
        self.assertEqual(out[0]["status"], 201, out[0])
        saves = out[-1]["item_saves"]
        self.assertEqual(len(saves), 1)
        ref = saves[0]["_ys_intake_ref"]
        self.assertRegex(ref, r"^[a-f0-9]{32}$")
        self.assertEqual(saves[0]["_ys_intake_owner"], 7)
        entry = json.loads((pathlib.Path(out[-1]["intake_dir"]) / (ref + ".json")).read_text())
        self.assertEqual((entry["owner"], entry["service"]), (7, "supplier-analysis"))
        self.assertEqual(len(entry["data"]["files"]["supplier"]), 2)
        self.assertEqual(oct(pathlib.Path(out[-1]["intake_dir"], ref + ".json").stat().st_mode & 0o777), "0o600")

    def test_existing_intake_not_overwritten(self):
        o = order(706, 7, [4360], item_meta=[{"_ys_intake_ref": "a" * 32, "_ys_intake_owner": 7}])
        out = self.call([o], 706, plugin_dir=patched_plugin([4360]))
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (409, "intake_exists"))
        started = order(707, 7, [4360], meta={"_ys_fulfil_supplier-analysis": "running"})
        self.assertEqual(self.call([started], 707, plugin_dir=patched_plugin([4360]))[0]["status"], 409)

    def test_worker_validation_applies(self):
        bad = "identifier,cost,currency\n=CMD(),2.50,GBP\n"
        out = self.call([order(708, 7, [4360])], 708, plugin_dir=patched_plugin([4360]), body=bad)
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (422, "intake_invalid"))
        self.assertIn("formulas", out[0]["data"]["message"])
        wrong_currency = "identifier,cost,currency\n4006381333931,2.50,USD\n"
        self.assertEqual(self.call([order(709, 7, [4360])], 709, plugin_dir=patched_plugin([4360]), body=wrong_currency)[0]["data"]["code"], "intake_invalid")
        self.assertEqual(out[-1]["item_saves"], [])


class PurchaseGuard(unittest.TestCase):
    def guard(self, sid, ids):
        return rest(sid, commerce=ids)[0]["commerce"]

    def test_closed_sites_block_every_path(self):
        for sid in ("P9", "P10", "P5", "P6", "P7", "P8"):
            g = self.guard(sid, [101])["101"]
            self.assertEqual(g, {"purchasable": False, "add_to_cart": False, "order_blocked": True, "needs_payment": False}, sid)

    def test_p4_live_release_mechanism_respected(self):
        meta = {"4360": {"_ys_key": "supplier-analysis", "_ys_class": "A", "_ys_on_sale": "yes"},
                "4361": {"_ys_key": "listing-gap-report", "_ys_class": "A", "_ys_on_sale": "no"},
                "4362": {"_ys_key": "dropship-setup", "_ys_class": "C", "_ys_on_sale": "yes"}}
        g = rest("P4", commerce=[4360, 4361, 4362], product_meta=meta)[0]["commerce"]
        self.assertTrue(g["4360"]["purchasable"], "a package opened with _ys_on_sale=yes stays purchasable")
        self.assertFalse(g["4361"]["purchasable"])
        self.assertFalse(g["4362"]["purchasable"], "Class C never, even if switched on")

    def test_p4_only_the_two_exception_packages(self):
        g = self.guard("P4", [4353, 4352, 4351, 101])
        self.assertTrue(g["4353"]["purchasable"] and g["4352"]["purchasable"])
        self.assertFalse(g["4353"]["order_blocked"])
        for pid in ("4351", "101"):
            self.assertFalse(g[pid]["purchasable"])
            self.assertTrue(g[pid]["order_blocked"])

    def test_p1_existing_checkout_untouched(self):
        g = self.guard("P1", [101])["101"]
        self.assertEqual(g, {"purchasable": True, "add_to_cart": True, "order_blocked": False, "needs_payment": True})

    def test_site_mismatch_fails_closed(self):
        g = rest("P4", child_dir=str(ROOT / "variants" / "theme2exsel-exsel-trade"), commerce=[4353])[0]["commerce"]["4353"]
        self.assertFalse(g["purchasable"])

    def test_unconfigured_plugin_does_not_touch_commerce(self):
        g = rest("P10", site_id="", commerce=[101])[0]["commerce"]["101"]
        self.assertTrue(g["purchasable"])


class Downloads(unittest.TestCase):
    def _token(self, sid, payload, **kw):
        return rest(sid, mint_token=payload, **kw)[0]["token"]

    def test_export_link_works_for_its_owner(self):
        tok = self._token("P8", {"site": "P8", "user": 4, "obj": "export"}, user=4)
        res = {"lines": [{"line": 2, "status": "INVALID", "reason": "invalid_gtin", "title": "=HYPERLINK(1)"}], "skipped": 0, "invalid": 1}
        out = rest("P8", user=4, results=res, download=tok)[0]
        self.assertEqual(out["status"], 200)
        self.assertIn("INVALID", out["data"]["body"])
        self.assertIn("'=HYPERLINK", out["data"]["body"])

    def test_export_keeps_the_invalid_value_formula_safe(self):
        tok = self._token("P8", {"site": "P8", "user": 4, "obj": "export"}, user=4)
        res = {"lines": [{"line": 3, "status": "INVALID", "reason": "invalid_gtin", "raw": "=4006381333932"}, {"line": 4, "status": "INVALID", "reason": "invalid_gtin", "raw": "4006381333932"}], "skipped": 0, "invalid": 2}
        body = rest("P8", user=4, results=res, download=tok)[0]["data"]["body"]
        self.assertTrue(body.splitlines()[0].startswith("line,status,reason,value_in_file"))
        self.assertIn("3,INVALID,invalid_gtin,'=4006381333932", body)
        self.assertIn("4,INVALID,invalid_gtin,4006381333932", body)

    def test_download_negative(self):
        tok = self._token("P4", {"site": "P4", "user": 5, "obj": 1}, user=5)
        self.assertEqual(rest("P4", user=6, download=tok)[0]["status"], 403, "other user")
        self.assertEqual(rest("P4", user=0, download=tok)[0]["status"], 403, "signed out")
        expired = self._token("P4", {"site": "P4", "user": 5, "obj": 1}, user=5, ttl=10, shift=-3600)
        self.assertEqual(rest("P4", user=5, download=expired)[0]["status"], 403, "expired")
        other_site = self._token("P8", {"site": "P8", "user": 5, "obj": 1}, user=5)
        self.assertEqual(rest("P4", user=5, download=other_site)[0]["status"], 403, "another site")
        self.assertEqual(rest("P4", user=5, download="garbage")[0]["status"], 403)
        self.assertEqual(rest("P4", user=5, download=tok)[0]["status"], 404, "valid token, no registered file")

    def test_links_are_front_end_not_rest(self):
        src = (ROOT / "plugins/theme2exsel-platform-bridge/includes/wp-integration.php").read_text()
        self.assertNotIn("t2xb/v1/download", src)
        self.assertIn("'t2xb_download'", src)


if __name__ == "__main__":
    unittest.main()

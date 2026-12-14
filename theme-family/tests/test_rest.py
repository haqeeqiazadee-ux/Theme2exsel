"""Bridge REST intake and downloads (real handlers) including the required negative cases."""
import json
import unittest

from helpers import rest

ITEMS = json.dumps([{"ean": "4006381333931", "qty": 2, "title": "Pen"}])
GOOD = {"name": "A Buyer", "email": "a@b.co", "consent": "1", "items": ITEMS}


class Intake(unittest.TestCase):
    def test_p1_quote(self):
        k = "b" * 32
        out = rest("P1", calls=[{"form": "quote", "idem": k, "params": GOOD}, {"form": "quote", "idem": k, "params": GOOD}])
        self.assertEqual(out[0]["status"], 201)
        self.assertRegex(out[0]["data"]["reference"], r"^P1-[0-9A-F]{10}$")
        self.assertEqual(out[1]["status"], 200)
        self.assertTrue(out[1]["data"]["replayed"])
        self.assertEqual(out[1]["data"]["reference"], out[0]["data"]["reference"])
        self.assertEqual(out[-1]["posts"], 1, "double submit stores one record")

    def test_bad_nonce_and_idempotency(self):
        out = rest("P1", calls=[{"form": "quote", "nonce": "forged", "params": GOOD}, {"form": "quote", "idem": "not-hex", "params": GOOD}])
        self.assertEqual([o.get("status") for o in out[:2]], [403, 400])
        self.assertEqual(out[-1]["posts"], 0)

    def test_validation(self):
        out = rest("P1", calls=[{"form": "quote", "params": {"name": "", "email": "x", "items": "[{\"ean\":\"123\",\"qty\":5000}]"}}])
        self.assertEqual(out[0]["status"], 422)
        self.assertEqual(set(out[0]["data"]["fields"]), {"name", "email", "consent", "items"})

    def test_rate_limit(self):
        out = rest("P1", calls=[{"form": "quote", "params": GOOD} for _ in range(6)])
        self.assertEqual([o["status"] for o in out[:6]], [201] * 5 + [429])

    def test_forged_site(self):
        out = rest("P1", slug="theme2exsel-exsel-trade", calls=[{"form": "quote", "params": GOOD}])
        self.assertEqual(out[0]["status"], 403)
        self.assertEqual(out[0]["data"]["code"], "site")

    def test_p9_closed(self):
        out = rest("P9", calls=[{"form": "quote", "params": GOOD}])
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (403, "closed"))

    def test_p7_enquiry_closed(self):
        out = rest("P7", calls=[{"form": "enquiry", "params": {"name": "A", "email": "a@b.co", "consent": "1"}}])
        self.assertEqual((out[0]["status"], out[0]["data"]["code"]), (403, "closed"))

    def test_unknown_form(self):
        self.assertEqual(rest("P10", calls=[{"form": "quote", "params": GOOD}])[0]["status"], 404)

    def test_upload_requires_login_and_real_upload(self):
        anon = rest("P8", calls=[{"form": "profit_sheet", "params": {}}])
        self.assertEqual(anon[0]["status"], 401)
        files = {"file": {"name": "list.csv", "size": 20, "tmp_name": "/etc/passwd", "error": 0}}
        forged = rest("P8", user=4, calls=[{"form": "profit_sheet", "files": files}])
        self.assertEqual((forged[0]["status"], forged[0]["data"]["code"]), (422, "upload"), "a path that is not an HTTP upload is refused")


class Downloads(unittest.TestCase):
    def _token(self, sid, payload, **kw):
        return rest(sid, mint_token=payload, **kw)[0]["token"]

    def test_download_negative(self):
        tok = self._token("P4", {"site": "P4", "user": 5, "obj": 1}, user=5)
        self.assertEqual(rest("P4", user=6, download=tok)[0]["status"], 403, "other user")
        expired = self._token("P4", {"site": "P4", "user": 5, "obj": 1}, user=5, ttl=10, shift=-3600)
        self.assertEqual(rest("P4", user=5, download=expired)[0]["status"], 403, "expired")
        other_site = self._token("P8", {"site": "P8", "user": 5, "obj": 1}, user=5)
        self.assertEqual(rest("P4", user=5, download=other_site)[0]["status"], 403, "token minted for another site")
        self.assertEqual(rest("P4", user=5, download="garbage")[0]["status"], 403)
        self.assertEqual(rest("P4", user=5, download=tok)[0]["status"], 404, "valid token but no registered file")


if __name__ == "__main__":
    unittest.main()

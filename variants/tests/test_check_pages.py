"""The page checker must fail on planted faults. python -m unittest discover -s variants/tests"""
import unittest

from check_pages import check, check_api

PAGE = '<body class="t2xd-{design}"><main><h1>Mug</h1>{body}</main></body>'


def run(body: str, design: str = "finds", path: str = "/") -> list[str]:
    return check(PAGE.format(design=design, body=body), path, design)


class CheckPages(unittest.TestCase):
    def test_clean_pages_pass(self):
        self.assertEqual([], run('<span class="t2x-price">£5.00 <small>total price</small></span><dialog>Request a quote</dialog>'))
        self.assertEqual([], run('<div class="t2xd-quote"><a class="btn">Ask for a quote</a></div>', "trade", "/product/mug/"))

    def test_quote_only_retail_design_allows_no_price(self):
        self.assertIn("price on a quote-only shop", check(PAGE.format(design="finds", body="<p>£5</p>"), "/", "finds", online=False))

    def test_feed_design_is_checked_in_both_modes(self):
        tiles = '<ul class="t2xd-tiles"><li><img src="a.png" alt="Mug"><h3>Mug</h3><a href="#feed">See it</a></li></ul><section id="feed"></section>'
        self.assertEqual([], check(PAGE.format(design="feed", body=tiles), "/", "feed", online=True))
        self.assertEqual([], check(PAGE.format(design="feed", body=tiles), "/", "feed", online=False))
        self.assertIn("price on a quote-only shop", check(PAGE.format(design="feed", body="<p>£5</p>"), "/", "feed", online=False))
        self.assertIn("design class missing", check(PAGE.format(design="finds", body=tiles), "/", "feed", online=True))
        self.assertTrue(any("trade wording" in f for f in check(PAGE.format(design="feed", body="<p>Ask for a quote</p>"), "/", "feed", online=True)))

    def test_product_api(self):
        self.assertEqual([], check_api('[{"id":1,"prices":{"price":"","regular_price":"0"}}]'))
        self.assertEqual(["price in the product API"], check_api('[{"prices":{"price":"1200"}}]'))

    def test_faults_are_found(self):
        cases = {
            "trade wording": ("<dialog open>Request a quote</dialog>", "finds", "/"),
            "trade wording ": ('<div class="qp">Your quote list</div>', "finds", "/"),
            "zero price": ("<p>£0.00 total</p>", "finds", "/"),
            "price without its label": ('<span class="t2x-price">£5.00</span>', "finds", "/"),
            "image without alt": ('<img src="a.png">', "finds", "/"),
            "link to missing #buy": ('<a href="#buy">Buy now</a>', "finds", "/"),
            "2 H1": ("<h1>Again</h1>", "finds", "/"),
            "price on a quote-only shop": ("<p>£5</p>", "trade", "/"),
            "offer in structured data": ('<script>{"offers":{}}</script>', "trade", "/"),
            "add-to-basket form": ('<form class="cart"></form>', "trade", "/"),
            "no quote button": ("", "trade", "/product/mug/"),
        }
        for fault, (body, design, path) in cases.items():
            with self.subTest(fault):
                self.assertTrue(any(fault.strip() in found for found in run(body, design, path)))


if __name__ == "__main__":
    unittest.main()

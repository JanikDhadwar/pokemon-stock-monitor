"""Offline parser unit tests — no network access.

Each test feeds a fixture HTML file (tests/fixtures/) to a scraper with its
HTTP layer stubbed out, then asserts on the parsed ProductResult. Covers all
7 scrapers: in-stock, out-of-stock, bot-wall, and missing-data cases, plus a
"request failure never raises" check per scraper and CA-subclass wiring.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.scrapers import SCRAPERS  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"

PRODUCT = {
    "retailer": "test",
    "name": "Test Product",
    "url": "https://example.com/product/1",
    "sku": "SKU1",
}


class FakeResponse:
    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def make_scraper(cls, html: str = "", status_code: int = 200, exc=None):
    """Build a scraper whose _get() is stubbed: returns html or raises exc."""
    scraper = cls(proxy_pool=None)

    def fake_get(url, retries=2):
        if exc is not None:
            raise exc
        return FakeResponse(html, status_code)

    scraper._get = fake_get
    return scraper


def check(cls, fixture: str, status_code: int = 200, **overrides):
    product = dict(PRODUCT, **overrides)
    return make_scraper(cls, load(fixture), status_code).check(product)


# ---------------------------------------------------------------- pokemoncenter
class TestPokemonCenter:
    cls = SCRAPERS["pokemoncenter"]

    def test_in_stock(self):
        r = check(self.cls, "pokemoncenter_instock.html")
        assert r.in_stock is True
        assert r.price == "59.99"
        assert r.error is None
        assert r.retailer == "pokemoncenter"

    def test_out_of_stock(self):
        r = check(self.cls, "pokemoncenter_outofstock.html")
        assert r.in_stock is False
        assert r.price == "59.99"

    def test_botwall_403(self):
        r = check(self.cls, "pokemoncenter_botwall.html", status_code=403)
        assert r.in_stock is None
        assert r.error is not None and "403" in r.error

    def test_no_ld_json(self):
        r = check(self.cls, "pokemoncenter_nodata.html")
        assert r.in_stock is None
        assert r.error is not None

    def test_stub_first_node_skipped(self):
        # A stub Product block (no offers) before the real listing: the
        # parser must skip the stub and return the real listing — it used
        # to return in_stock=None with "availability missing" on the stub,
        # even though the real data was on the same page. Same class of
        # fix as the Costco (Nov 17) and Amazon (Nov 26) parsers.
        r = check(self.cls, "pokemoncenter_stub_first_node.html")
        assert r.in_stock is True
        assert r.price == "59.99"
        assert r.error is None

    def test_all_stub_nodes_report_no_signal(self):
        # Stub-only page: Product ld+json is present but carries no
        # stock/price signal — that must be distinguishable from a page
        # with no Product ld+json at all.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Stub"}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.error is not None
        assert "no stock/price signal" in r.error

    def test_price_only_node_skipped_for_real_listing(self):
        # A Product node carrying a price but no availability ahead of the
        # real listing: the price alone is not a stock signal (it can be
        # a carousel item's price), so the parser must skip it and return
        # the real listing — it used to return "availability missing" on
        # the price-only node, masking the real data on the same page.
        # Same fix Amazon got Dec 5; Pokémon Center was the last ld+json
        # parser still returning on a price-only node.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Related", '
                '"offers": {"price": "9.99"}}'
                '</script>'
                '<script type="application/ld+json">'
                '{"@type": "Product", "name": "Real", "offers": '
                '{"price": "59.99", "availability": '
                '"https://schema.org/InStock"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is True
        assert r.price == "59.99"
        assert r.error is None

    def test_price_only_page_reports_no_signal_not_stranger_price(self):
        # The only Product node has a price but no availability: the
        # stranger's price must not leak into the result at all.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Test Product", '
                '"offers": {"@type": "Offer", "price": "59.99"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.price is None
        assert r.error is not None and "no stock/price signal" in r.error


# --------------------------------------------------------------------- walmart
class TestWalmart:
    cls = SCRAPERS["walmart"]

    def test_in_stock_next_data(self):
        r = check(self.cls, "walmart_instock_nextdata.html")
        assert r.in_stock is True
        assert r.price == "49.99"
        assert r.error is None

    def test_out_of_stock_next_data(self):
        r = check(self.cls, "walmart_outofstock_nextdata.html")
        assert r.in_stock is False
        assert r.price == "49.99"

    def test_ld_json_fallback(self):
        # No __NEXT_DATA__ on the page: parser must fall back to ld+json.
        r = check(self.cls, "walmart_ldjson_fallback.html")
        assert r.in_stock is False
        assert r.price == "186.77"

    def test_stub_first_node_skipped_in_ld_json(self):
        # A stub Product block (no offers) before the real listing must
        # not mask the listing's data — the parser used to return on the
        # first Product node unconditionally, so a stub first meant an
        # UNKNOWN result even when the real data was on the same page.
        # Same class of fix as Costco (Nov 17), Amazon (Nov 26), and
        # Pokémon Center (Nov 29); Walmart was the last one left.
        r = check(self.cls, "walmart_stub_first_node.html")
        assert r.in_stock is False
        assert r.price == "186.77"
        assert r.error is None

    def test_stub_first_node_skipped_on_walmart_ca(self):
        # CA subclass inherits _from_ld_json(): same skip, own retailer tag.
        scraper = make_scraper(SCRAPERS["walmart_ca"],
                               load("walmart_stub_first_node.html"))
        r = scraper.check(dict(PRODUCT, retailer="walmart_ca"))
        assert r.in_stock is False
        assert r.price == "186.77"
        assert r.retailer == "walmart_ca"

    def test_all_stub_product_nodes_report_no_signal(self):
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Stub"}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.error is not None and "no stock/price signal" in r.error

    def test_price_only_node_skipped_for_real_listing(self):
        # A price-only Product node ahead of the real listing must not
        # mask it: the price can belong to a carousel/related item, so
        # the parser skips availability-less nodes and returns the real
        # listing. Same fix Amazon got Dec 5.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Related", '
                '"offers": {"price": "9.99"}}'
                '</script>'
                '<script type="application/ld+json">'
                '{"@type": "Product", "name": "Real", "offers": '
                '{"price": "186.77", "availability": '
                '"https://schema.org/OutOfStock"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is False
        assert r.price == "186.77"
        assert r.error is None

    def test_price_only_page_reports_no_signal_not_stranger_price(self):
        # The only Product node has a price but no availability: the
        # stranger's price must not leak into the result at all.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Listing", '
                '"offers": {"price": "199.99"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.price is None
        assert r.error is not None and "no stock/price signal" in r.error

    def test_botwall_perimeterx(self):
        r = check(self.cls, "walmart_botwall.html")
        assert r.in_stock is None
        assert r.error is not None and "bot-challenge" in r.error

    def test_no_data(self):
        r = check(self.cls, "walmart_nodata.html")
        assert r.in_stock is None
        assert r.error is not None


# ---------------------------------------------------------------------- costco
class TestCostco:
    cls = SCRAPERS["costco"]

    def test_in_stock(self):
        r = check(self.cls, "costco_instock.html")
        assert r.in_stock is True
        assert r.price == "39.99"
        assert r.error is None

    def test_out_of_stock(self):
        r = check(self.cls, "costco_outofstock.html")
        assert r.in_stock is False
        assert r.price == "39.99"

    def test_botwall_403(self):
        r = check(self.cls, "costco_botwall.html", status_code=403)
        assert r.in_stock is None
        assert r.error is not None and "403" in r.error

    def test_rate_limit_429_named(self):
        # Costco has flapped on HTTP 429 since Nov 5, 2026. A bare
        # "HTTP 429" reads like a hard failure in logs and in the outage
        # alert's "Latest error" line — name it as the transient
        # rate-limit it is.
        scraper = make_scraper(
            self.cls, "<html><body>Too Many Requests</body></html>",
            status_code=429)
        r = scraper.check(PRODUCT)
        assert r.in_stock is None
        assert r.error is not None
        assert "429" in r.error and "rate-limited" in r.error

    def test_rate_limit_429_on_costco_ca(self):
        # CA subclass inherits check(): same named error, own retailer tag.
        scraper = make_scraper(
            SCRAPERS["costco_ca"],
            "<html><body>Too Many Requests</body></html>", status_code=429)
        r = scraper.check(dict(PRODUCT, retailer="costco_ca"))
        assert r.in_stock is None
        assert r.retailer == "costco_ca"
        assert r.error is not None and "rate-limited" in r.error

    def test_plain_500_stays_plain(self):
        # Other non-200s are still reported bare.
        scraper = make_scraper(
            self.cls, "<html><body>Server Error</body></html>",
            status_code=500)
        r = scraper.check(PRODUCT)
        assert r.in_stock is None
        assert r.error == "HTTP 500"

    def test_no_ld_json(self):
        r = check(self.cls, "costco_nodata.html")
        assert r.in_stock is None
        assert r.error is not None

    def test_empty_first_product_node_is_skipped(self):
        # A stub Product block (no offers) before the real listing must
        # not mask the listing's data — the parser used to return on the
        # first Product node unconditionally, so a stub first meant an
        # UNKNOWN result even when the real data was on the same page.
        r = check(self.cls, "costco_stub_first_node.html")
        assert r.in_stock is True
        assert r.price == "39.99"
        assert r.error is None

    def test_empty_first_node_skipped_on_costco_ca(self):
        # CA subclass inherits check(): same skip, own retailer tag.
        scraper = make_scraper(SCRAPERS["costco_ca"],
                               load("costco_stub_first_node.html"))
        r = scraper.check(dict(PRODUCT, retailer="costco_ca"))
        assert r.in_stock is True
        assert r.price == "39.99"
        assert r.retailer == "costco_ca"

    def test_all_stub_product_nodes_report_no_signal(self):
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Stub"}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.error is not None and "no stock/price signal" in r.error

    def test_price_only_node_skipped_for_real_listing(self):
        # A price-only Product node ahead of the real listing must not
        # mask it: the price can belong to a carousel/related item, so
        # the parser skips availability-less nodes and returns the real
        # listing. Same fix Amazon got Dec 5.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Related", '
                '"offers": {"price": "9.99"}}'
                '</script>'
                '<script type="application/ld+json">'
                '{"@type": "Product", "name": "Real", "offers": '
                '{"price": "39.99", "availability": '
                '"https://schema.org/InStock"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is True
        assert r.price == "39.99"
        assert r.error is None

    def test_price_only_page_reports_no_signal_not_stranger_price(self):
        # The only Product node has a price but no availability: the
        # stranger's price must not leak into the result at all.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Listing", '
                '"offers": {"price": "199.99"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.price is None
        assert r.error is not None and "no stock/price signal" in r.error


# ---------------------------------------------------------------------- amazon
class TestAmazon:
    cls = SCRAPERS["amazon"]

    def test_in_stock_availability_span(self):
        r = check(self.cls, "amazon_instock.html")
        assert r.in_stock is True
        assert r.price == "$199.67"

    def test_out_of_stock_availability_span(self):
        r = check(self.cls, "amazon_outofstock.html")
        assert r.in_stock is False
        assert r.price == "$537.99"

    def test_ld_json_path(self):
        r = check(self.cls, "amazon_ldjson.html")
        assert r.in_stock is True
        assert r.price == "64.99"

    def test_captcha_page(self):
        r = check(self.cls, "amazon_captcha.html")
        assert r.in_stock is None
        assert r.error is not None and "CAPTCHA" in r.error

    def test_dogpage_503_named_as_botwall(self):
        # Amazon serves its bot wall as HTTP 503 with the "dog page".
        # It must be labelled as a wall, not a plain outage.
        r = check(self.cls, "amazon_dogpage_503.html", status_code=503)
        assert r.in_stock is None
        assert r.error is not None
        assert "bot wall" in r.error and "503" in r.error

    def test_plain_503_stays_plain(self):
        # A 503 without bot-wall markers is a real outage, not the wall.
        scraper = make_scraper(
            self.cls, "<html><body>Service Unavailable</body></html>",
            status_code=503)
        r = scraper.check(PRODUCT)
        assert r.in_stock is None
        assert r.error == "HTTP 503"

    def test_dogpage_503_on_amazon_ca(self):
        # The Oct 2026 amazon.ca walling hit the CA subclass — it must
        # surface the same labelled error.
        r = check(SCRAPERS["amazon_ca"], "amazon_dogpage_503.html",
                  status_code=503, retailer="amazon_ca")
        assert r.in_stock is None
        assert r.retailer == "amazon_ca"
        assert r.error is not None and "bot wall" in r.error

    def test_no_signal(self):
        r = check(self.cls, "amazon_nosignal.html")
        assert r.in_stock is None
        assert r.error is not None

    def test_stub_first_node_skipped_not_junk_priced(self):
        # A stub Product block (no offers) before the real listing, with a
        # page-wide displayPrice blob from a carousel item: the parser must
        # skip the stub and return the real listing — it used to return
        # in_stock=None with the stranger's $9.99 and no error, which the
        # monitor treats as a success (clears the fail streak, overwrites
        # last-known-good state, can fire a bogus price-drop alert).
        r = check(self.cls, "amazon_stub_first_node.html")
        assert r.in_stock is True
        assert r.price == "269.31"
        assert r.error is None

    def test_stub_first_node_skipped_on_amazon_ca(self):
        # CA subclass inherits check(): same skip, own retailer tag.
        scraper = make_scraper(SCRAPERS["amazon_ca"],
                               load("amazon_stub_first_node.html"))
        r = scraper.check(dict(PRODUCT, retailer="amazon_ca"))
        assert r.in_stock is True
        assert r.price == "269.31"
        assert r.retailer == "amazon_ca"

    def test_all_stub_nodes_with_stray_display_price_report_no_signal(self):
        # Stub-only page that still carries a displayPrice blob somewhere:
        # a stranger's price with no availability signal is not a result.
        html = ('<script>var x = {"displayPrice": "$9.99"};</script>'
                '<script type="application/ld+json">'
                '{"@type": "Product", "name": "Stub"}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.price is None
        assert r.error is not None

    def test_price_only_node_skipped_for_real_listing(self):
        # A Product node carrying a price but no availability ahead of the
        # real listing: the price alone is not a stock signal (it can be
        # a carousel item's price), so the parser must skip it and return
        # the real listing — not a bare success with in_stock=None.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Related", '
                '"offers": {"price": "9.99"}}'
                '</script>'
                '<script type="application/ld+json">'
                '{"@type": "Product", "name": "Real", "offers": '
                '{"price": "269.31", "availability": '
                '"https://schema.org/InStock"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is True
        assert r.price == "269.31"
        assert r.error is None

    def test_price_only_page_reports_no_signal_not_stranger_price(self):
        # The only Product node has a price but no availability, and the
        # page has no #availability span either: the stranger's price
        # must not leak into the result at all.
        html = ('<script type="application/ld+json">'
                '{"@type": "Product", "name": "Listing", '
                '"offers": {"price": "199.99"}}'
                '</script>')
        r = make_scraper(self.cls, html).check(PRODUCT)
        assert r.in_stock is None
        assert r.price is None
        assert r.error is not None and "no stock signal" in r.error


# ------------------------------------------- multi-offer nodes, all ld+json
# A Product node whose ``offers`` is a list (one entry per seller) used to
# be read as offers[0] only: a price-only or out-of-stock first seller
# masked an in-stock seller later in the same node, even though the
# Dec 5–8 fixes already skip whole price-only *nodes*. _best_offer now
# prefers the first in-stock offer, then the first known-availability one.
LD_PARSERS = ["amazon", "costco", "pokemoncenter", "walmart"]


def _ld_page(offers_json: str) -> str:
    return ('<script type="application/ld+json">'
            '{"@type": "Product", "name": "Listing", "offers": '
            + offers_json + '}</script>')


@pytest.mark.parametrize("retailer", LD_PARSERS)
def test_price_only_first_offer_does_not_mask_in_stock_offer(retailer):
    html = _ld_page(
        '[{"@type": "Offer", "price": "9.99"},'
        ' {"@type": "Offer", "price": "59.99",'
        '  "availability": "https://schema.org/InStock"}]')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is True
    assert r.price == "59.99"
    assert r.error is None


@pytest.mark.parametrize("retailer", LD_PARSERS)
def test_out_of_stock_first_offer_does_not_mask_in_stock_offer(retailer):
    html = _ld_page(
        '[{"@type": "Offer", "price": "49.99",'
        '  "availability": "https://schema.org/OutOfStock"},'
        ' {"@type": "Offer", "price": "59.99",'
        '  "availability": "https://schema.org/InStock"}]')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is True
    assert r.price == "59.99"
    assert r.error is None


@pytest.mark.parametrize("retailer", LD_PARSERS)
def test_all_offers_out_of_stock_reports_first(retailer):
    html = _ld_page(
        '[{"@type": "Offer", "price": "49.99",'
        '  "availability": "https://schema.org/OutOfStock"},'
        ' {"@type": "Offer", "price": "59.99",'
        '  "availability": "https://schema.org/OutOfStock"}]')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is False
    assert r.price == "49.99"
    assert r.error is None


@pytest.mark.parametrize("retailer", LD_PARSERS)
def test_all_price_only_offers_report_no_signal(retailer):
    html = _ld_page(
        '[{"@type": "Offer", "price": "9.99"},'
        ' {"@type": "Offer", "price": "59.99"}]')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is None
    assert r.price is None
    assert r.error is not None


@pytest.mark.parametrize("retailer", LD_PARSERS)
def test_aggregate_offer_nested_offers_and_low_price(retailer):
    # AggregateOffer wraps the seller list; the in-stock seller carries
    # no price of its own, so the aggregate lowPrice fills in.
    html = _ld_page(
        '{"@type": "AggregateOffer", "lowPrice": "54.99", "offers": ['
        ' {"@type": "Offer", "price": "49.99",'
        '  "availability": "https://schema.org/OutOfStock"},'
        ' {"@type": "Offer",'
        '  "availability": "https://schema.org/InStock"}]}')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is True
    assert r.price == "54.99"
    assert r.error is None


# -------------------------------------- full ItemAvailability vocabulary
# Only InStock/OutOfStock/PreOrder/LimitedAvailability/InStoreOnly used to
# be recognized; the other valid schema.org ItemAvailability values read
# as "no stock signal", so e.g. a SoldOut listing was skipped like a
# price-only stub (fail streak grows, no out-of-stock baseline recorded).
@pytest.mark.parametrize("retailer", LD_PARSERS)
@pytest.mark.parametrize("availability,expected", [
    ("https://schema.org/SoldOut", False),
    ("https://schema.org/Discontinued", False),
    ("https://schema.org/OnlineOnly", True),
    ("https://schema.org/PreSale", True),
    ("https://schema.org/BackOrder", True),
    ("In Stock", True),  # spaced spelling, not just the CamelCase enum
])
def test_item_availability_vocabulary(retailer, availability, expected):
    html = _ld_page(
        '{"@type": "Offer", "price": "59.99",'
        f' "availability": "{availability}"}}')
    r = make_scraper(SCRAPERS[retailer], html).check(PRODUCT)
    assert r.in_stock is expected
    assert r.price == "59.99"
    assert r.error is None


# ------------------------------------------------- never raises, all scrapers
@pytest.mark.parametrize("retailer,cls", sorted(SCRAPERS.items()))
def test_request_failure_never_raises(retailer, cls):
    """A dead network must produce an error result, never an exception."""
    scraper = make_scraper(cls, exc=requests.ConnectionError("dns boom"))
    product = dict(PRODUCT, retailer=retailer)
    result = scraper.check(product)  # must not raise
    assert result.in_stock is None
    assert result.error is not None and "request failed" in result.error
    assert result.retailer == retailer


# ------------------------------------------------- canadian subclass wiring
@pytest.mark.parametrize(
    "retailer,fixture,expected_stock,expected_price",
    [
        ("walmart_ca", "walmart_instock_nextdata.html", True, "49.99"),
        ("walmart_ca", "walmart_outofstock_nextdata.html", False, "49.99"),
        ("costco_ca", "costco_instock.html", True, "39.99"),
        ("costco_ca", "costco_outofstock.html", False, "39.99"),
        ("amazon_ca", "amazon_ldjson.html", True, "64.99"),
        ("amazon_ca", "amazon_outofstock.html", False, "$537.99"),
    ],
)
def test_ca_scraper_parses_like_us(retailer, fixture, expected_stock, expected_price):
    cls = SCRAPERS[retailer]
    result = make_scraper(cls, load(fixture)).check(dict(PRODUCT, retailer=retailer))
    assert result.retailer == retailer
    assert result.in_stock is expected_stock
    assert result.price == expected_price

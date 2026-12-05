"""Consecutive check failures are tracked per URL in state['_fail_streaks'].

A retailer outage (e.g. amazon.ca bot-walling the VM) must be visible in
state.json without grepping cron logs; a single recovery clears the streak.
"""
from src.models import ProductResult
from src.monitor import handle_result, prune_stale_fail_streaks, FAIL_STREAKS_KEY

URL = "https://example.com/p/1"
URL2 = "https://example.com/p/2"


class StubNotifier:
    def send(self, event_type, result, extra=""):
        return True


def _fail(url=URL):
    return ProductResult(retailer="amazon_ca", name="Box", url=url, sku="S",
                         in_stock=None, error="no stock signal (likely bot-walled)")


def _ok(url=URL):
    return ProductResult(retailer="amazon_ca", name="Box", url=url, sku="S",
                         in_stock=True, price="$99.99")


def test_failures_build_a_streak():
    n, state = StubNotifier(), {}
    handle_result(_fail(), state, n, baseline=False)
    handle_result(_fail(), state, n, baseline=False)
    handle_result(_fail(), state, n, baseline=False)
    assert state[FAIL_STREAKS_KEY][URL] == 3


def test_success_clears_the_streak():
    n, state = StubNotifier(), {FAIL_STREAKS_KEY: {URL: 5}}
    handle_result(_ok(), state, n, baseline=False)
    assert URL not in state[FAIL_STREAKS_KEY]


def test_streaks_are_per_url():
    n, state = StubNotifier(), {}
    handle_result(_fail(URL), state, n, baseline=False)
    handle_result(_fail(URL2), state, n, baseline=False)
    handle_result(_fail(URL), state, n, baseline=False)
    assert state[FAIL_STREAKS_KEY][URL] == 2
    assert state[FAIL_STREAKS_KEY][URL2] == 1


def test_failure_does_not_touch_last_known_good_state():
    n, state = StubNotifier(), {
        URL: {"name": "Box", "retailer": "amazon_ca", "in_stock": True,
              "price": "$99.99", "checked_at": "t"}}
    handle_result(_fail(), state, n, baseline=False)
    assert state[URL]["price"] == "$99.99"
    assert state[URL]["in_stock"] is True


def test_error_result_carrying_a_price_still_counts_as_unknown():
    # A parser that returns in_stock=None + error but still attaches a
    # price (e.g. Amazon's old price-without-availability shape) must be
    # treated as a plain failure: the streak grows and the stranger's
    # price never overwrites the last-known-good read.
    n, state = StubNotifier(), {
        URL: {"name": "Box", "retailer": "amazon_ca", "in_stock": True,
              "price": "$99.99", "checked_at": "t"}}
    priced_unknown = ProductResult(
        retailer="amazon_ca", name="Box", url=URL, sku="S",
        in_stock=None, price="$79.99",
        error="availability not exposed (price present, no stock signal)")
    handle_result(priced_unknown, state, n, baseline=False)
    assert state[FAIL_STREAKS_KEY][URL] == 1
    assert state[URL]["price"] == "$99.99"
    assert state[URL]["in_stock"] is True


def test_prune_removes_streaks_for_untracked_urls():
    state = {FAIL_STREAKS_KEY: {URL: 851, URL2: 3}}
    pruned = prune_stale_fail_streaks(state, {URL2})
    assert pruned == 1
    assert URL not in state[FAIL_STREAKS_KEY]
    assert state[FAIL_STREAKS_KEY][URL2] == 3


def test_prune_keeps_all_streaks_when_nothing_is_stale():
    state = {FAIL_STREAKS_KEY: {URL: 5, URL2: 2}}
    assert prune_stale_fail_streaks(state, {URL, URL2}) == 0
    assert state[FAIL_STREAKS_KEY] == {URL: 5, URL2: 2}


def test_prune_with_no_streaks_key_is_a_noop():
    state = {}
    assert prune_stale_fail_streaks(state, {URL}) == 0
    assert FAIL_STREAKS_KEY not in state

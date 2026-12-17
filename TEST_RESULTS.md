# Test Results — status snapshot 2026-12-17

**Scope note:** the per-retailer table below is current as of 2026-12-17
(~00:05 MST). It is derived from the hosted check job's live state
(`state.json` fail streaks and last-good reads, `alerts.log`, and the
`pokestock-monitor-check` cron running every 5 min), plus a temp-copy
`--once --dry-run` this pass. The original 2026-10-02 live verification
is preserved below as history — its "Amazon works" line is **no longer
true** (see Amazon US row).

**This pass:** 165/165 tests green (was 161; +4 new). One fix —
`save_state()` used `write_text()`, which truncates `state.json` before
writing, and `run_pass()` saves after **every** product (~13x per pass).
A kill landing mid-write (service restart, OOM) left a torn file:
`load_state()` returned `{}` while `main()` kept `baseline=False`
because the file existed, so every live listing would fire a bogus
`new_listing` ping and all cooldowns, fail streaks, and
outage-alerted flags were wiped, re-arming alerts that already fired.
`save_state()` now serializes first, writes a temp file in the same
directory, fsyncs, and `os.replace()`s it over the old file — a kill
at any point leaves the whole old file or the whole new one. Verified
end-to-end with a `--once --dry-run` in a temp copy (13 products, no
alerts, Costco live OutOfStock / $39.99 both tins, no temp litter,
`state.json` valid after the pass).

## Per-retailer status — 2026-12-17 (12 verified products + 1 skipped placeholder, datacenter IP, zero proxies)

| Retailer | Result | Detail |
|---|---|---|
| Pokémon Center (2 products) | ❌ **Blocked** | Still CloudFront-blocked (HTTP 403 on the dry-run); 17,538–17,539 consecutive failed hosted passes. Unchanged since Oct 2 — residential proxies still required before this retailer works at all. |
| Walmart US + CA (4 products) | ❌ **Blocked** | Still PerimeterX/challenge-walled; 17,510–17,533 consecutive failed hosted passes. Parsers remain untested against a real page. |
| Costco US (2 products) | ✅ **Live** | Both mini tins OutOfStock / $39.99, read live on the dry-run and at 07:02 UTC in hosted state; fail streaks cleared. The 429 flapping since Nov 5 continues between live reads, but it keeps recovering. |
| Costco CA (placeholder) | ⏭️ **Skipped since Nov 2** | The `https://www.costco.ca/` homepage placeholder (`verified: false`) is not fetched each pass. Still needs a real costco.ca `/p/` product URL before it tracks anything. |
| Amazon US (2 products) | ⚠️ **Both dark** | GO ETB last live **$213.99** (Nov 10 05:12 UTC); fail streak now 10,158. Paldean Fates **still bot-walled since ~Oct 23**: streak 15,265; last real data Oct 23 ($528.98). Outage alerts already sent (Nov 11 / Oct 24); nothing new owed. |
| Amazon CA (2 products) | ⚠️ **Both CAPTCHA-walled** | Perfect Order last live in stock **$129.95** (Dec 13 23:58 UTC), streak 948 — its outage alert fired Dec 14 23:58 UTC as designed; no duplicate owed. Ascended Heroes last live in stock **$233.24** (Dec 16 11:08 UTC), streak 238 and climbing toward the 288 outage threshold (~4h of passes if it stays dark; the monitor will fire that alert itself). Both above their alerted price floors — correctly no price-drop alerts. Last Discord alert overall was the Dec 14 23:58 UTC Perfect Order outage. |

## Honest bottom line — 2026-12-17

- **Costco US is the only retailer returning real data right now** — both mini tins OutOfStock / $39.99. Amazon CA is CAPTCHA-walled on both listings (Perfect Order dark since Dec 13, outage already alerted; Ascended Heroes dark since Dec 16, approaching its outage threshold), Amazon US is dark, and Pokémon Center / Walmart remain fully blocked as ever.
- **Pokémon Center — the most important retailer for this use case — is still completely blocked** from datacenter IPs. The #1 upgrade that matters is still residential/rotating proxies, not more code.
- **The hosted check job itself is healthy: `pokestock-monitor-check` succeeding every 5 min, zero consecutive failures, last run 00:03 MST today.**
- **State-write gap closed this pass:** `state.json` is now written atomically (temp file + fsync + `os.replace`), so a mid-pass kill can no longer corrupt it into bogus new-listing pings and wiped cooldowns.
---

## Live behavior — 2026-12-03 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Dec 3 16:16:59 MST succeeded.
  `state.json` fresh (written 23:16 UTC today).
- **Amazon CA both dark right now**: Perfect Order dark ~44h (streak 527,
  last live Nov 30 06:03 UTC $119.99) — its outage alert fired Dec 1
  06:03 UTC as designed. Ascended Heroes re-walled (streak 14, last live
  Dec 2 00:53 UTC $249.68); its Nov 28 outage already alerted and
  recovered Nov 29, so no new alert owed unless it crosses 288 again.
  Last Discord alert overall was Dec 1 06:03 UTC.
- **Amazon US still dark**: GO ETB streak 6,314 (last live Nov 10
  $213.99), Paldean Fates 11,422 (last live Oct 23 $528.98). Outage
  alerts already sent; nothing new owed.
- **Costco US live this pass**: both mini tins OutOfStock / $39.99
  (streaks 1–2 from transient 429s — the Nov 5 flapping continues).
  Pokémon Center / Walmart blocks unchanged (expected, no proxies).
- **Improvement this pass (parser robustness)**: Walmart's
  `_from_ld_json` fallback returned on the **first** ld+json Product
  node unconditionally — the stub-first flaw already fixed for Costco
  (Nov 17), Amazon (Nov 26), and Pokémon Center (Nov 29). It now
  skips Product nodes with neither availability nor price, and the
  fallthrough error now distinguishes "Product ld+json present but no
  stock/price signal" from "no usable product data". New fixture
  `walmart_stub_first_node.html` + 3 tests in `tests/test_parsers.py`
  (stub-first skipped, same on the `walmart_ca` subclass, all-stub
  pages report no signal). Verified end-to-end with a `--once
  --dry-run` in a temp copy (13 products, no alerts, Costco live this
  pass at OutOfStock / $39.99 — Walmart stays bot-walled before the
  ld+json path is reached, so the new path itself is covered by the
  unit tests).
- **Test suite**: 109/109 passing (106 existing + 3 new).

---

## Live behavior — 2026-12-08 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Dec 8 00:03 MST succeeded.
  `state.json` fresh (Amazon CA entries checked 07:03 UTC, Costco
  06:32–06:47 UTC).
- **Amazon CA both live, prices bouncing as usual**: Perfect Order
  **$130.64**, Ascended Heroes **$231.35** on the 00:05 MST Dec 8
  dry-run (Ascended down from $248.98, still above its $219.89
  already-alerted floor, so correctly no alert). Both keep flapping
  CAPTCHA between live reads — known per-listing flap, far below the
  288 outage threshold. Last Discord alert remains Dec 4 00:23 UTC
  (Perfect Order recovery).
- **Amazon US still dark**: GO ETB streak 7,561 (last live Nov 10
  $213.99), Paldean Fates 12,669 (last live Oct 23 $528.98). Outage
  alerts already sent; nothing new owed.
- **Costco US still 429-flapping since Nov 5** but both mini tins live
  OutOfStock / $39.99 on the last good reads. Pokémon Center / Walmart
  blocks unchanged (expected, no proxies).
- **Improvement this pass (parser robustness)**: the Dec 5 Amazon fix —
  skip ld+json Product nodes with a price but no availability — had
  only landed on Amazon. Pokémon Center, Walmart, and Costco still
  returned on the first price-only node with an "availability
  missing/not found/not exposed" error, so a related item's price-only
  block ahead of the real listing masked the listing's actual stock
  data on the same page (and the Dec 5 note's "no open stub/price-only
  gaps remain" was wrong for these three). All three parsers now skip
  availability-less nodes and keep looking, like Amazon; a page whose
  nodes are all price-only now reports "no stock/price signal" with no
  leaked stranger's price. New tests in `tests/test_parsers.py` (6
  tests: price-only node skipped for the real listing + price-only page
  reports no signal, per retailer; the old PC test that locked in the
  return-on-price-only behavior is replaced). Verified end-to-end with
  a `--once --dry-run` in a temp copy (13 products, no alerts, Amazon
  CA live this pass at $130.64 / $231.35 — Costco was 429-flapping at
  that moment, so the new path itself is covered by the unit tests).
- **Test suite**: 117/117 passing (112 existing + 5 new).

## Live behavior — 2026-12-05 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Dec 5 00:03:55 MST succeeded.
  `state.json` fresh (Costco entries checked 07:02 UTC, Amazon CA
  06:23–06:53 UTC).
- **Amazon CA both live again**: Perfect Order recovered Dec 4 00:23 UTC
  (retailer_recovered Discord alert sent, after the Dec 1 outage alert)
  and is in stock at **$130.64**; Ascended Heroes in stock at
  **$249.64**. Both flapped CAPTCHA repeatedly through Dec 4 (streaks up
  to 33, live again by the evening) — known per-listing flap, far below
  the 288 outage threshold. Prices sit above their alerted floors
  ($105.01 / $219.89), so correctly no price-drop alerts. Last Discord
  alert overall was Dec 4 00:23 UTC (Perfect Order recovery).
- **Amazon US still dark**: GO ETB streak 6,696 (last live Nov 10
  $213.99), Paldean Fates 11,804 (last live Oct 23 $528.98). Outage
  alerts already sent; nothing new owed.
- **Costco US live this pass**: both mini tins OutOfStock / $39.99
  (429-flapping since Nov 5 continues — Galar Powers hit streak 28 on
  Dec 4 and cleared on its own). Pokémon Center / Walmart blocks
  unchanged (expected, no proxies).
- **Improvement this pass (parser robustness)**: Amazon's ld+json path
  returned a bare "success" (in_stock=None, no error) when a Product
  node carried a price but no availability — the last parser with this
  hole (Costco, Walmart, and Pokémon Center already treat a price
  without availability as unknown). A price alone is not a stock
  signal: it can be a carousel/related item's price, and returning it
  as a success would clear the fail streak, overwrite last-known-good
  state with in_stock=None (which then disqualifies the URL from
  future outage alerts), and could fire a bogus price-drop alert on
  unknown stock. Amazon now skips availability-less nodes and keeps
  looking at later nodes and the #availability span fallback instead.
  New tests in `tests/test_parsers.py` (2 tests: price-only node
  skipped for the real listing, price-only page reports no signal and
  the stranger's price doesn't leak) and `tests/test_fail_streaks.py`
  (1 test: an error result carrying a price still counts as unknown
  and never overwrites last-known-good state). Verified end-to-end
  with a `--once --dry-run` in a temp copy (13 products, no alerts,
  Costco live this pass at OutOfStock / $39.99 — Amazon CA was in a
  CAPTCHA flap at that moment, so the new path itself is covered by
  the unit tests).
- **Test suite**: 112/112 passing (109 existing + 3 new).

---

# Test Results — 2026-10-02 (history)

**Environment:** datacenter IP, **zero proxies**, 20s timeout, 2 retries.
`python -m src.monitor --once --dry-run` (8 products) + `tests/test_smoke.py`
+ synthetic transition test + `--discover`. No results faked.

## Per-retailer results

| Retailer | Result | Detail |
|---|---|---|
| Pokémon Center (2 products) | ❌ **Blocked** | HTTP **403 from CloudFront** on every attempt — product pages *and* search pages. Hard IP block, not parseable. The `ld+json` parse logic matches Pokémon Center's confirmed JSON-LD structure (verified via search-engine cache of product pages), but it has **never successfully run live**. Residential proxies are required before this retailer works at all. |
| Walmart (2 products) | ❌ **Blocked** | **PerimeterX challenge page** served for both product URLs. The `__NEXT_DATA__` parser + `ld+json` fallback are written but **untested against a real page** — they may need fixes once traffic goes through clean IPs. |
| Costco (2 products) | ✅ **Works** | Real pages (HTTP 200, correct `<title>`), real `ld+json`: both 5-pack mini tins parse as **OutOfStock / $39.99**. Manually verified the raw JSON-LD. This retailer genuinely works from a datacenter IP today. |
| Amazon (2 products) | ✅ **Works (for now)** | Real pages (HTTP 200, correct titles), **no CAPTCHA this run**. Stock via `#availability` span fallback, price via embedded `displayPrice` JSON: GO ETB **InStock / $199.67**, Paldean Fates ETB **InStock / $537.99** (third-party seller pricing — insane but that's what the page says). ⚠️ Amazon CAPTCHAs datacenter IPs routinely; treat this as lucky, not reliable. |

## Pipeline tests

- **Monitor loop** (`--once --dry-run`, 8 products): completes cleanly; per-product
  failures are isolated (PC/Walmart errors never touched Costco/Amazon results).
- **Baseline behavior**: first run with no `state.json` records silently — zero
  alert spam. Verified.
- **Transition detection** (synthetic): flipped a Costco product to
  `in_stock=True, price=49.99` in `state.json`, re-ran — correctly fired
  **OUT_OF_STOCK** and **PRICE_DROP** dry-run embeds with right SKU/price/link.
  State restored afterwards.
- **Cooldown**: second identical event within 30 min prints `[cooldown] suppressed`
  instead of re-alerting. Verified in code path (notifier unit behavior).
- **`--discover "elite trainer box"`**: fails gracefully — both search URL
  variants 403 (same CloudFront wall), prints a clear message, exits 0.
- **Smoke test** (`tests/test_smoke.py`): exit 0, prints honest per-retailer
  table (see above). Never fails the suite on retailer blocks by design.

## Honest bottom line

- **2 of 4 retailers work right now with $0 infra** (Costco fully, Amazon
  intermittently). The parse code is real and verified where pages were
  reachable.
- **Pokémon Center — the most important retailer for this use case — is
  completely blocked** from datacenter IPs. The #1 upgrade that matters is
  residential/rotating proxies, not more code.
- **Walmart's parsers are untested** against real pages; expect a debugging
  round once clean IPs are in play.
- This is **not** "as good as the paid monitors." Paid services win on proxy
  fleets and retailer APIs, not parser cleverness. What this *is*: a correct,
  honest v1 foundation — clean architecture, graceful failure, real Discord
  embeds — that gets meaningfully better the moment proxies are added.

## Proxy attempt — 2026-10-02 ~23:20 PDT

- Webshare free account created and email-verified (`janikdhadwar23@gmail.com`);
  10 datacenter proxies active and wired into `.env` as `PROXIES`
  (gitignored — secrets are never committed).
- **Could not verify unblocking from this VM**: the runtime sandbox blocks raw
  TCP connections to third-party proxies (`other_tcp: Deny`), so every
  proxied request dies before leaving the machine. Direct (unproxied)
  requests still work — that's how Costco/Amazon tested fine earlier.
- The proxy code path itself is sound (pool loads all 10, round-robin
  rotation confirmed); the block is environmental, not a code bug.
- To actually verify Pokémon Center / Walmart unblocking: run the monitor on
  an unsandboxed machine (your own PC — see README), or set Muse Settings →
  Permissions → Direct network protocols → `other_tcp` to Ask and re-run
  the proxied test here.
- Honest expectation: these are *datacenter* proxies, and Pokémon Center's
  CloudFront wall already blocks datacenter IPs. They may or may not get
  through — residential proxies remain the reliable fix for PC specifically.

## Canadian retailers — 2026-10-02

Environment: datacenter IP, zero proxies, same as above. New retailer keys
`walmart_ca`, `costco_ca`, `amazon_ca` are thin subclasses of the US scrapers
(page structures near-identical); prices pass through in CAD, no conversion.

| Retailer | Result | Detail |
|---|---|---|
| walmart.ca (2 products, verified URLs) | ❌ **Blocked** | PerimeterX bot-challenge page, same as walmart.com. `__NEXT_DATA__` parser untested against a real page. Needs residential proxies. |
| amazon.ca (2 products, verified URLs) | ⚠️ **Reachable, no stock signal** | HTTP 200, correct title, **no CAPTCHA** — but the buybox/availability is client-side rendered (spinner div, no `#availability` text, no `displayPrice` JSON, zero ld+json blocks). Scraper correctly reports unknown instead of guessing. A headless browser (or Amazon's offer API) is the realistic fix. |
| costco.ca (placeholder URL) | ❌ **Untestable** | No verified costco.ca Pokémon product URL found via web search; seeded as `verified: false` placeholder. Homepage fetch hit the Akamai bot wall. Replace the placeholder with a real `/p/` product URL and re-test. |

Bottom line: the CA scaffolding is correct and follows the same graceful-failure
pattern — nothing guesses. walmart.ca needs proxies like its US sibling,
amazon.ca needs JS rendering for the buybox, costco.ca needs a real product
URL first.

## Live behavior — 2026-10-06 (upkeep pass)

- **amazon.ca partial upgrade**: `amazon_ca` / `B0G3CY83L5` (Mega Evolution—
  Ascended Heroes ETB) now returns a real signal from this VM: the
  `#availability` span reads **"In Stock"** and the embedded `displayPrice`
  is **$250.00 CAD** — two corroborating signals, no CAPTCHA, zero ld+json
  blocks. The sibling product `B0GFZV1ZVV` still returns "no stock signal"
  (spinner-era behavior), so availability varies per listing. The parser did
  not hallucinate this: the page genuinely carries a buybox now.
- **Price-drop spam fix is holding**: since the 2026-10-03 persistent-cooldown
  fix, only **1 price-drop alert** has fired (Pokémon GO ETB, Oct 5) vs 12 in
  ~4.5 hours on Oct 3. Follow-up 2026-10-06: price drops now also need to be
  ≥$1 **and** ≥1% to ping, killing the remaining cent-level flicker alerts.
- **Hosted check job** (`pokestock-monitor-check`, every 5 min) is healthy:
  zero consecutive failures, latest state writes current (costco.com both
  OutOfStock/$39.99, amazon.com both InStock).

## Live behavior — 2026-10-09 (upkeep pass)

- **Duplicate-fire incident (Oct 8)**: `alerts.log` showed two identical
  price-drop alerts ($250.00, `amazon.ca` `B0G3CY83L5`) sent 72 seconds
  apart. Root cause: a stalled `--once` pass was still alive when cron
  fired the next one — both loaded the same stale `state.json`/`_cooldowns`
  at startup, so both passed the 30-min cooldown and both fired, then raced
  on saving state. The cooldown design was fine; the missing piece was a
  single-instance guard.
- **Fix**: `acquire_singleton_lock()` in `src/monitor.py` takes a
  non-blocking exclusive `fcntl.flock` on `monitor.lock` (repo root) before
  anything else; a second process exits with `[lock]` instead of
  double-alerting. Lock releases automatically on process exit, so a crash
  can never wedge the monitor. Windows falls back to no lock (no `fcntl`);
  `monitor.lock` added to `.gitignore`. New tests in
  `tests/test_singleton_lock.py` (4 tests; lock-conflict behavior verified
  against separate processes too).
- **Test suite**: 47/47 passing (43 existing + 4 new lock tests).

## Live behavior — 2026-10-12 (upkeep pass)

- **Failed-POST cooldown bug**: in `DiscordNotifier.send()`, the per-event
  cooldown stamp was set *before* the webhook POST, so a failed POST (network
  blip, Discord outage) consumed the 30-min cooldown anyway and the alert was
  silently dropped until the cooldown expired. Fix: `send()` now restores the
  previous cooldown stamp when the POST fails, so the next pass retries
  promptly. New test `test_failed_send_does_not_consume_cooldown` in
  `tests/test_notifier_log.py` (POST mocked to fail; asserts 3 retry attempts
  and a second `send()` hits the network again, not cooldown-suppressed).
- **Test suite**: 48/48 passing.

## Live behavior — 2026-10-24 (upkeep pass)

- **Amazon fully bot-walled from the VM for ~1–2 days**: all four Amazon
  listings (US ×2, CA ×2) now fail every pass (fail streaks ~290–620, i.e.
  ~24–52h). Last real reads: GO ETB US $193.12 (Oct 16 price drop),
  Perfect Order CA $120.00 (Oct 22), Ascended Heroes CA $268.68 (Oct 21),
  Paldean Fates US $528.98 (Oct 23 ~04:43 PDT). Costco US still returns real
  data (both 5-pack mini tins out of stock / $39.99). Pokémon Center/Walmart
  blocks unchanged (expected, no proxies).
- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  every run exits 0; the singleton lock correctly bounced my own dry-run
  attempt when a live pass was mid-run (no double-processing).
- **Improvement this pass (alert quality)**: the monitor previously stayed
  silent when a working retailer went dark — Janik only found out from cron
  logs. `handle_result()` now fires a one-shot Discord `retailer_outage`
  alert when a URL that previously returned real data crosses
  `OUTAGE_ALERT_STREAK` consecutive failures (default 288 = 24h at the
  hosted 5-min cadence, env-overridable). The alert names the streak length
  and the last good read (time, stock, price). Expected always-blocked
  retailers (Pokémon Center, Walmart, costco.ca placeholder) never qualify
  because they have no last-known-good data. The flag lives in
  state["_outage_alerted"], is set only after a successful send (a failed
  POST retries next pass instead of being swallowed — same philosophy as
  the Oct 12 fix), and clears on the next successful read so a future
  outage alerts again. New `tests/test_outage_alerts.py` (6 tests).
- **It fired for real on the first live run**: the 5-min hosted cron picked
  up the new code from the working tree and POSTed 3 genuine
  `retailer_outage` Discord alerts (alerts.log outcome "sent", ~00:07–00:08
  PDT): GO ETB (292 straight failures), Perfect Order CA (391), Ascended
  Heroes CA (625) — each naming its last good read. The 4th Amazon URL
  (Paldean Fates, streak ~233) will fire its own one-shot when it crosses
  288 (~24h after its last good read).
- **Test suite**: 66/66 passing (60 existing + 6 new).

## Live behavior — 2026-10-21 (upkeep pass)

- **Re-tested every retailer honestly**: `PROXIES= .venv/bin/python -m src.monitor --once --dry-run` (13 products, 7 retailers, direct connection, no proxies) from the VM sandbox. Nothing faked.
  | Retailer | Result | Detail |
  |---|---|---|
  | Pokémon Center (2) | ❌ Blocked | HTTP **403 from CloudFront** on both — unchanged since Oct 2. |
  | Walmart US (2) | ❌ Blocked | PerimeterX challenge page on both — unchanged. |
  | Walmart CA (2) | ❌ Blocked | PerimeterX challenge page on both — same wall as US. |
  | Costco US (2) | ✅ Works | Real pages, both 5-pack mini tins **OutOfStock / $39.99**. |
  | Amazon US (2) | ✅ Works | Real pages: GO ETB **InStock / $193.12**; Paldean Fates ETB **InStock / $528.98** (third-party seller pricing — was $356.99 on Oct 13, climbed back). |
  | Amazon CA (2) | ⚠️ Partial | Ascended Heroes ETB readable: **InStock / $269.38**. Perfect Order ETB returned a bot-walled page with no stock signal (fail streak 3) — same intermittent walling seen Oct 19. |
  | Costco CA (1) | ❌ Not trackable | Product entry is a placeholder ("replace with a real /p/ product URL") pointing at costco.ca/ root, which serves a bot-challenge page. Needs a real product URL in `config/products.yaml` — Janik's side to supply. |
- **Hosted check job health**: `pokestock-monitor-check` (every 5 min, `PROXIES=` forced empty per its cron body) succeeds on every run; alerts keep flowing (last in `alerts.log`: Oct 18 restock on the Perfect Order ETB, $134.80). The Oct 8 duplicate-fire cause (stale-state race between overlapping passes) is gone — during this pass my own dry-run attempt collided with a live cron pass and the singleton lock correctly made the second process exit with `[lock]` instead of double-processing.
- **Side note**: a dry-run accidentally ran with `PROXIES` picked up from `.env` (10 Webshare proxies, blocked in this sandbox) and every product UNKNOWNed; it self-corrected on the next hosted pass (fail streaks cleared on successful reads). The cron body already forces `PROXIES=` — nothing to fix.
- **Improvement this pass (parser robustness)**: Amazon serves its bot wall as HTTP **503** (the "dog page"), previously reported as a bare `HTTP 503` — indistinguishable from a real outage in cron logs and `_fail_streaks`. `AmazonScraper.check()` now names it: `bot wall (HTTP 503): CAPTCHA/bot-check page served` when the body carries bot-check markers (added Amazon's "not a robot" phrasing and the dog-page's "automated access to Amazon data" footer to `CAPTCHA_HINTS`); a 503 without markers still reports plain `HTTP 503`. CA subclass inherits the behavior (the Oct 19 amazon.ca walling was the motivator). New tests: `test_dogpage_503_named_as_botwall`, `test_plain_503_stays_plain`, `test_dogpage_503_on_amazon_ca` (+ fixture `amazon_dogpage_503.html`).
- **Test suite**: 60/60 passing (57 existing + 3 new).

## Live behavior — 2026-10-27 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run 00:03 PDT today succeeded.
  `state.json` fresh (Costco entries checked 07:02 UTC). `checks.log`
  looks stale (last line Oct 24) only because it is written on degraded
  runs, not every pass — the job itself is current.
- **Amazon US still dark (~4 days)**: GO ETB fail streak 1155 (last good
  Oct 23, $193.12), Paldean Fates 1096 (last good Oct 23, $528.98). Both
  outage alerts already sent Oct 24; no new action needed.
- **Amazon CA flapping, system working as designed**: Ascended Heroes CA
  recovered ~Oct 25 ($242.69) then went dark again — the outage flag had
  cleared on recovery, so the second outage alert fired correctly on
  Oct 26 13:33 UTC at streak 288. Perfect Order CA is live again right
  now ($134.99, checked 07:03 UTC) with no alert owed (price up from its
  $120.00 alerted floor, still in stock).
- **Costco US still live**: both 5-pack mini tins OutOfStock / $39.99.
  Pokémon Center / Walmart / costco.ca placeholder blocks unchanged
  (expected, no proxies).
- **Improvement this pass (alert quality)**: the outage alert had no
  mirror — Janik heard when a retailer went dark but never when it came
  back (Perfect Order CA's quiet recovery was the case in point).
  `handle_result()` now fires a one-shot `retailer_recovered` Discord
  ping when a URL with an outstanding outage flag returns real data,
  naming the failed-check streak, when the outage was alerted, and the
  last read before the outage. The flag clears only after a successful
  send (failed POST retries next successful pass, same philosophy as
  the Oct 12 fix), and no ping fires for URLs that never had an outage
  alert. New notifier event type (`🔄 RETAILER BACK ONLINE`, teal).
  No spurious pings on deploy: the three currently-flagged URLs are all
  still failing, and Perfect Order CA's flag already cleared under the
  old code when it recovered.
- **Test suite**: 69/69 passing (66 existing + 3 new recovery tests;
  the existing recovery test updated for the extra ping).

## Live behavior — 2026-11-05 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 5 00:03 MST succeeded.
  `state.json` fresh (Costco entries checked 07:02 UTC, Perfect Order CA
  07:03 UTC).
- **Amazon US still dark (~13 days)**: GO ETB fail streak 3,747, Paldean
  Fates 3,688; last good Oct 23. Outage alerts already sent Oct 24; no
  new action needed.
- **Amazon CA split**: Perfect Order CA live and steady at **$134.80**
  (recovered Oct 29). Ascended Heroes CA dark again since ~Nov 2
  (streak 794) — its outage alert fired Nov 3 12:53 UTC, as designed.
- **Costco US still live**: both 5-pack mini tins OutOfStock / $39.99.
  Pokémon Center / Walmart blocks unchanged (expected, no proxies).
  The costco.ca placeholder's junk fail streak is now fully gone from
  `state.json` (skip working as intended).
- **Improvement this pass (alert reliability)**: `_post_with_retry()` in
  `src/notifier.py` treated every 4xx as a hard rejection — including
  HTTP **429 rate limiting**, which is transient by definition. A burst
  of alerts (e.g. several listings recovering at once) could hit
  Discord's rate limit and lose alerts that a short wait would have
  delivered. 429s now honor Discord's `Retry-After` header (capped at
  60s so a wild header can't stall a check pass) and retry within the
  existing 3-attempt budget; a missing or junk header falls back to the
  exponential backoff. 404/401 still fail fast — a wrong or deleted
  webhook won't be fixed by retrying. New tests in
  `tests/test_notifier_log.py` (3 tests: Retry-After honored, headerless
  fallback, persistent-429 give-up with cooldown restored).
- **Test suite**: 77/77 passing (74 existing + 3 new).

## Live behavior — 2026-11-11 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 11 00:03 MST succeeded.
  `state.json` fresh (Costco entries checked 07:02 UTC, Amazon CA
  07:03 UTC).
- **Amazon US GO ETB went dark again**: last live $213.99 (Nov 10
  05:12 UTC); the one-shot outage alert fired Nov 11 05:12 UTC at
  streak 288, exactly as designed — the second outage alert for this
  URL (first was Oct 24, recovered Nov 5). Paldean Fates still
  bot-walled since Oct 23 (streak ~5,420); outage alert already sent
  Oct 24.
- **Amazon CA live intermittently**: Perfect Order $129.00, Ascended
  Heroes $255.11 (both Nov 11 07:03 UTC). Costco US still flapping on
  429 since Nov 5 but returning real data on a good share of passes
  (both mini tins OutOfStock / $39.99). Pokémon Center / Walmart /
  costco.ca placeholder blocks unchanged (expected, no proxies).
- **Improvement this pass (alert reliability)**: three hosted runs in
  Nov 7–10 were interrupted mid-pass by a service restart. The
  singleton lock (Oct 9 fix) only stops *concurrent* passes — a
  killed pass had already lost its alerts: `state.json` (and the
  notifier's cooldown stamps, which live in a copy) were only written
  at the end of the pass, so the rerun re-detected the same
  transitions and could double-fire. `run_pass()` is now a
  module-level function that saves state — results *and* cooldowns —
  after **each** product, so a kill after product N loses nothing and
  the rerun stays quiet. New `tests/test_incremental_save.py` (3
  tests): save-after-each-product with the restock + cooldown already
  in the first snapshot, a simulated kill-and-rerun firing nothing
  twice, and placeholders/unknown retailers not triggering saves.
  Verified end-to-end with a `--once --dry-run` in a temp copy (13
  products, no alerts, state saved cleanly).
- **Test suite**: 90/90 passing (87 existing + 3 new).

## Live behavior — 2026-11-17 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 17 05:34 UTC succeeded.
  `state.json` fresh (Amazon CA entries checked 05:34 UTC).
- **Amazon CA live intermittently, floor logic working**: Perfect Order
  $109.00 and Ascended Heroes $235.51 on the 00:05 MST Nov 17 dry-run
  (Ascended Heroes down from $245.48, Perfect Order down from $129.00 —
  both above their already-alerted floors of $219.89 / $106.80, so
  correctly no new alerts). Last Discord alert remains Nov 12 (Perfect
  Order $106.80 price drop).
- **Amazon US still dark**: GO ETB last live $213.99 (Nov 10); its second
  outage alert fired Nov 11 05:12 UTC, as designed. Paldean Fates still
  bot-walled since Oct 23 (streak ~7,150).
- **Costco US still 429-flapping since Nov 5** but returning real data on
  a good share of passes (both mini tins OutOfStock / $39.99 as recently
  as Nov 16). Pokémon Center / Walmart blocks unchanged (expected, no
  proxies).
- **Improvement this pass (parser robustness)**: Costco's `check()`
  returned on the **first** ld+json Product node unconditionally — a
  signal-less stub block (e.g. for a related item) ahead of the real
  listing would mask the listing's data and report UNKNOWN even when
  the real data was on the same page. It now skips Product nodes with
  neither availability nor price, mirroring Amazon's parser, and the
  fallthrough error now distinguishes "Product ld+json present but no
  stock/price signal" from "no Product ld+json". New fixture
  `costco_stub_first_node.html` + 3 tests in `tests/test_parsers.py`
  (stub-first skipped, same on the `costco_ca` subclass, all-stub
  pages report no signal). Verified end-to-end with a `--once
  --dry-run` in a temp copy (13 products, no alerts, Amazon CA live
  this pass at $109.00 / $235.51).
- **Test suite**: 96/96 passing (93 existing + 3 new).

## Live behavior — 2026-11-14 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 14 00:03 MST succeeded.
  `state.json` fresh (Costco entries checked 07:02 UTC, Amazon CA
  07:03 UTC).
- **Amazon CA kept dropping, alerts working**: Perfect Order CA hit new
  lows **$109.00** (Nov 11 21:08 UTC) and **$106.80** (Nov 12 04:03 UTC),
  both price-drop alerted, then bounced back up to $109.00–$129.00.
  Ascended Heroes CA dipped to $240.01 on Nov 12 — no alert, correctly:
  still above the $219.89 already-alerted floor. Both live intermittently
  (Perfect Order $109.00, Ascended Heroes $245.48 as of 07:03 UTC Nov 14).
- **Amazon US still dark**: GO ETB last live $213.99 (Nov 10); its second
  outage alert fired Nov 11 05:12 UTC, as designed. Paldean Fates still
  bot-walled since Oct 23 (streak ~6,284).
- **Costco US still 429-flapping since Nov 5** but returning real data on
  a good share of passes (both mini tins OutOfStock / $39.99 as of
  07:02 UTC Nov 14). Pokémon Center / Walmart blocks unchanged
  (expected, no proxies).
- **Improvement this pass (parser robustness)**: Costco's `check()` returned
  a bare `HTTP 429` once the in-pass `Retry-After` retries were exhausted
  — indistinguishable from a hard failure in cron logs and in the outage
  alert's "Latest error" line, even though a 429 is transient by
  definition. It now names itself: `HTTP 429 — rate-limited (transient,
  retries next pass)`. Same class of fix as the Oct 21 Amazon dog-page
  naming. New tests in `tests/test_parsers.py` (3 tests: named 429,
  same behavior on the `costco_ca` subclass, plain 500 stays bare).
  Verified end-to-end with a `--once --dry-run` in a temp copy (13
  products, no alerts, Costco live this pass at OutOfStock / $39.99 —
  the 429 path itself is covered by the unit tests).
- **Test suite**: 93/93 passing (90 existing + 3 new).

## Live behavior — 2026-11-20 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 20 00:03:52 MST succeeded.
  `state.json` fresh (checked 07:03 UTC).
- **Amazon CA live right now, prices bouncing**: Perfect Order $109.97,
  Ascended Heroes $235.51 on the 00:05 MST Nov 20 dry-run (both above
  their already-alerted floors of $106.80 / $219.89, so correctly no
  alerts). Both re-walled earlier today (streaks 33 / 15 at 02:27 UTC)
  and recovered since — known flapping. Ascended Heroes was $269.84 at
  01:13 UTC today and $235.51 on this pass: the price itself swings
  pass to pass, and the floor logic keeps those swings quiet. Last
  Discord alert remains Nov 12 (Perfect Order $106.80 price drop).
- **Amazon US still dark**: GO ETB last live $213.99 (Nov 10); its second
  outage alert fired Nov 11 05:12 UTC, as designed. Paldean Fates still
  bot-walled since Oct 23 (streak ~8,016).
- **Costco US still 429-flapping since Nov 5** but both mini tins live
  OutOfStock / $39.99 on this pass. Pokémon Center / Walmart blocks
  unchanged (expected, no proxies).
- **Improvement this pass (README clarity)**: the README's "What the
  alerts look like" section still listed only the four original alert
  types, but the monitor has sent two more kinds for a month now — the
  🟠 RETAILER OUTAGE ping (Oct 24, one-shot per outage, only for
  listings that previously returned real data) and its 🔄 RETAILER BACK
  ONLINE mirror (Oct 27). Both are now documented with their firing
  rules, so the README explains every alert Janik can actually receive.
  Docs-only change; no code touched.
- **Test suite**: 96/96 passing (unchanged — no code changed this pass).

## Live behavior — 2026-11-23 (upkeep pass)

- **Hosted check job** (`pokestock-monitor-check`, every 5 min) healthy:
  enabled, 0 consecutive failures, last run Nov 23 00:03:48 MST succeeded.
  `state.json` fresh (Amazon CA entries live this pass).
- **Amazon CA live right now, prices bouncing as usual**: Perfect Order
  $109.97, Ascended Heroes $270.70 on the 00:07 MST Nov 23 dry-run (both
  above their already-alerted floors of $106.80 / $219.89, so correctly
  no alerts). Last Discord alert was Nov 21 08:03 UTC — Perfect Order
  hit a new low of **$105.01** (price-drop alerted), then bounced back
  up; the floor logic keeps the bounce quiet.
- **Amazon US still dark**: GO ETB last live $213.99 (Nov 10); its second
  outage alert fired Nov 11 05:12 UTC, as designed. Paldean Fates still
  bot-walled since Oct 23 (streak ~8,884).
- **Costco US still 429-flapping since Nov 5** (streaks 2 / 10 this pass,
  last known-good both mini tins OutOfStock / $39.99). Pokémon Center /
  Walmart blocks unchanged (expected, no proxies).
- **Improvement this pass (test coverage)**: `check_one()` in
  `src/monitor.py` is the harness-level safety net — it converts a
  raising scraper into an UNKNOWN result so one retailer's parser
  blowing up on a changed page can't kill the whole pass — but it had
  zero tests; the safety net itself was unverified. New
  `tests/test_harness.py` (4 tests): a raising scraper becomes an
  UNKNOWN result naming the product (error prefixed "harness error:"),
  never re-raises, a healthy scraper passes through unchanged, and a
  full `run_pass` with one exploding retailer still checks the next
  product, fires its restock, records the streak, and saves state after
  each product.
- **Test suite**: 100/100 passing (96 existing + 4 new).

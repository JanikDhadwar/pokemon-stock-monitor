"""pokemoncenter.com — Salesforce Commerce Cloud.

Product pages carry schema.org Product ld+json with offers.availability
(InStock/OutOfStock). SKU is the /product/<sku>/ path segment.

NOTE: pokemoncenter.com hard-blocks datacenter IPs (CloudFront 403), so this
scraper requires residential/rotating proxies to work. The parse logic is
verified against their JSON-LD structure but untested against a live page.
"""
import re

from .base import BaseScraper
from ..models import ProductResult

SKU_RE = re.compile(r"/product/([\w.\-]+)/", re.IGNORECASE)


class PokemonCenterScraper(BaseScraper):
    retailer = "pokemoncenter"

    def check(self, product: dict) -> ProductResult:
        url = product["url"]
        name = product.get("name") or url
        sku = product.get("sku") or self._sku_from_url(url)
        try:
            resp = self._get(url)
        except Exception as exc:
            return ProductResult(self.retailer, name, url, sku, error=f"request failed: {exc}")
        if resp.status_code != 200:
            return ProductResult(self.retailer, name, url, sku, error=f"HTTP {resp.status_code}")
        html = resp.text
        if self._looks_like_botwall(html):
            return ProductResult(self.retailer, name, url, sku, error="bot-challenge page served")
        saw_product = False
        for node in self._product_nodes(html):
            saw_product = True
            offers = self._first_offer(node.get("offers"))
            in_stock = self._availability_to_bool(offers.get("availability"))
            price = offers.get("price")
            if in_stock is None and not price:
                # A page can carry several Product blocks (e.g. a stub for
                # a related item) before the real one — don't let an empty
                # first node mask the listing's actual data. Costco's and
                # Amazon's parsers already skip signal-less nodes the same
                # way (Nov 17 / Nov 26); Pokémon Center was the last
                # ld+json parser returning on the first node
                # unconditionally, which reported "availability missing"
                # even when the real listing was on the same page.
                continue
            image = node.get("image")
            if isinstance(image, list):
                image = image[0] if image else None
            if isinstance(image, dict):
                image = image.get("url")
            image_url = image if isinstance(image, str) else None
            if in_stock is None:
                return ProductResult(
                    self.retailer, name, url, sku,
                    price=str(price) if price else None,
                    image_url=image_url,
                    error="Product ld+json found but availability missing",
                )
            return ProductResult(
                self.retailer, name, url, sku, in_stock=in_stock,
                price=str(price) if price else None,
                image_url=image_url,
            )
        if saw_product:
            return ProductResult(self.retailer, name, url, sku,
                                 error="Product ld+json present but no stock/price signal")
        return ProductResult(self.retailer, name, url, sku,
                             error="no Product ld+json block found")

    @staticmethod
    def _sku_from_url(url: str):
        match = SKU_RE.search(url)
        return match.group(1) if match else None

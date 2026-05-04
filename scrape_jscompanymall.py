"""
jscompanymall.net 제품 크롤러

제품명, 분류(카테고리), 가격을 추출해 CSV로 저장합니다.

사용법:
    pip install requests beautifulsoup4 lxml
    python scrape_jscompanymall.py

출력:
    products.csv  (UTF-8 with BOM, Excel 호환)
"""

from __future__ import annotations

import csv
import re
import sys
import time
from dataclasses import dataclass, asdict
from typing import Iterable
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.jscompanymall.net"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}
REQUEST_DELAY = 0.5  # 서버 부하 방지용 딜레이(초)


@dataclass
class Product:
    name: str
    category: str
    price: str


def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def fetch(session: requests.Session, url: str) -> BeautifulSoup | None:
    try:
        resp = session.get(url, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        print(f"[WARN] 요청 실패: {url} -> {exc}", file=sys.stderr)
        return None
    resp.encoding = resp.apparent_encoding or "utf-8"
    return BeautifulSoup(resp.text, "lxml")


def discover_categories(session: requests.Session) -> list[tuple[str, str]]:
    """홈페이지에서 카테고리(분류) 링크를 수집한다.

    카페24/메이크샵/고도몰 등 한국 쇼핑몰은 보통 ?cate_no= / ?cateCd= /
    /category/<slug>/<id> 형태의 카테고리 URL을 가진다.
    """
    soup = fetch(session, BASE_URL + "/")
    if soup is None:
        return []

    categories: dict[str, str] = {}
    patterns = [
        re.compile(r"/category/"),
        re.compile(r"cate_no="),
        re.compile(r"cateCd="),
        re.compile(r"goods_list"),
        re.compile(r"product_list"),
    ]

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not any(p.search(href) for p in patterns):
            continue
        full = urljoin(BASE_URL, href)
        name = a.get_text(strip=True)
        if not name or len(name) > 40:
            continue
        # 동일 카테고리 URL은 첫 발견 이름 유지
        categories.setdefault(full, name)

    return [(name, url) for url, name in categories.items()]


def parse_price(text: str) -> str:
    """문자열에서 가격을 추출. 예: '12,000원' -> '12,000원'"""
    text = text.replace("\xa0", " ").strip()
    m = re.search(r"[\d,]+\s*원", text)
    if m:
        return m.group(0).replace(" ", "")
    m = re.search(r"₩\s*[\d,]+", text)
    if m:
        return m.group(0).replace(" ", "")
    return text


def extract_products_from_listing(
    soup: BeautifulSoup, category: str
) -> list[Product]:
    """카페24/일반 쇼핑몰의 제품 리스트를 파싱한다.

    아래 다양한 셀렉터를 차례로 시도한다.
    """
    products: list[Product] = []

    candidate_blocks = (
        soup.select(".xans-product-listnormal li, .xans-product-listmain li")
        or soup.select(".prdList li, ul.prdList > li")
        or soup.select("ul.item_list li, .item_gallery_type li")
        or soup.select(".product-item, .goods-list li, .item_box")
    )

    for li in candidate_blocks:
        name_el = (
            li.select_one(".name, .prd_name, .product_name, p.name a, .description a")
            or li.find("a", title=True)
        )
        price_el = li.select_one(
            ".price, .product-price, .prd_price, li.product_price, span.price"
        )

        if not name_el:
            continue

        name = name_el.get_text(" ", strip=True)
        # 카페24 prefix 제거: "상품명 :"
        name = re.sub(r"^(상품명|product name)\s*:\s*", "", name, flags=re.I)
        price = parse_price(price_el.get_text(" ", strip=True)) if price_el else ""

        if name:
            products.append(Product(name=name, category=category, price=price))

    return products


def find_pagination_links(
    soup: BeautifulSoup, current_url: str
) -> list[str]:
    links: set[str] = set()
    for a in soup.select(".xans-product-normalpaging a, .paging a, .pagination a, .page a"):
        href = a.get("href")
        if href:
            links.add(urljoin(current_url, href))
    return sorted(links)


def crawl_category(
    session: requests.Session, name: str, url: str, visited: set[str]
) -> list[Product]:
    if url in visited:
        return []
    visited.add(url)

    soup = fetch(session, url)
    time.sleep(REQUEST_DELAY)
    if soup is None:
        return []

    products = extract_products_from_listing(soup, name)
    print(f"  - {name}: {len(products)}개 (1페이지)")

    for page_url in find_pagination_links(soup, url):
        if page_url in visited:
            continue
        visited.add(page_url)
        page_soup = fetch(session, page_url)
        time.sleep(REQUEST_DELAY)
        if page_soup is None:
            continue
        more = extract_products_from_listing(page_soup, name)
        products.extend(more)
        if more:
            print(f"  - {name}: +{len(more)}개 ({page_url})")

    return products


def write_csv(rows: Iterable[Product], path: str) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "category", "price"])
        writer.writeheader()
        for p in rows:
            writer.writerow(asdict(p))


def main() -> int:
    session = get_session()
    print(f"[INFO] 카테고리 탐색: {BASE_URL}")
    categories = discover_categories(session)
    if not categories:
        print(
            "[ERROR] 카테고리를 찾지 못했습니다. 사이트 구조를 확인해 주세요.",
            file=sys.stderr,
        )
        return 1

    print(f"[INFO] 카테고리 {len(categories)}개 발견")
    for name, url in categories:
        print(f"  · {name} -> {url}")

    all_products: list[Product] = []
    visited: set[str] = set()
    for name, url in categories:
        all_products.extend(crawl_category(session, name, url, visited))

    # 중복 제거: (name, category) 기준
    seen: set[tuple[str, str]] = set()
    unique: list[Product] = []
    for p in all_products:
        key = (p.name, p.category)
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)

    out_path = "products.csv"
    write_csv(unique, out_path)
    print(f"[DONE] {len(unique)}개 제품 -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

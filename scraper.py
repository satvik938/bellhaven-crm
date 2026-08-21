import re
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT, WEBSITE_BASE_URL
from utils import clean_text, absolute_url

HEADERS = {
    "User-Agent": "BellhavenCRMReconciler/1.0 (analyst assessment)"
}

def _get(url: str) -> requests.Response:
    r = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r

def discover_community_links() -> list[str]:
    """
    Walks /communities?page=N until there is no next page.
    Only keeps detail links under /communities/<slug>.
    """
    links: list[str] = []
    seen = set()
    page = 1

    while True:
        url = f"{WEBSITE_BASE_URL}/communities?page={page}"
        soup = BeautifulSoup(_get(url).text, "html.parser")

        page_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            path = urlparse(absolute_url(WEBSITE_BASE_URL, href)).path
            if re.fullmatch(r"/communities/[^/]+", path):
                detail_url = absolute_url(WEBSITE_BASE_URL, href)
                if detail_url not in seen:
                    page_links.append(detail_url)
                    seen.add(detail_url)

        links.extend(page_links)

        # Stop if this page produced no new detail links.
        if not page_links:
            break

        # The current site explicitly has a "Next" link.
        next_anchor = soup.find("a", string=re.compile(r"next", re.I))
        if not next_anchor:
            break

        page += 1
        if page > 20:  # hard safety guard
            break

    return links

def _extract_after_label(soup: BeautifulSoup, label: str) -> str:
    """
    Flexible helper for pages rendered as label + following text/element.
    """
    target = soup.find(string=re.compile(rf"^\s*{re.escape(label)}\s*$", re.I))
    if not target:
        return ""

    parent = target.parent
    # Try next siblings/elements first.
    for elem in parent.find_all_next(limit=6):
        text = clean_text(elem.get_text(" ", strip=True))
        if not text:
            continue
        if text.lower() == label.lower():
            continue
        # Avoid swallowing another known section label.
        if text.lower() in {"address", "care offerings", "administrator", "phone"}:
            continue
        return text
    return ""

def scrape_community(url: str) -> dict:
    soup = BeautifulSoup(_get(url).text, "html.parser")

    h1 = soup.find("h1")
    name = clean_text(h1.get_text(" ", strip=True) if h1 else "")

    # The website currently renders address as street followed by "City, ST ZIP".
    full_text = soup.get_text("\n", strip=True)
    lines = [clean_text(x) for x in full_text.splitlines() if clean_text(x)]

    address = city = state = zip_code = ""
    care_offerings = []

    try:
        i = next(idx for idx, line in enumerate(lines) if line.lower() == "address")
        if i + 2 < len(lines):
            address = lines[i + 1]
            city_line = lines[i + 2]
            m = re.match(r"(.+?),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)$", city_line)
            if m:
                city, state, zip_code = m.group(1).strip(), m.group(2), m.group(3)
    except StopIteration:
        pass

    try:
        i = next(idx for idx, line in enumerate(lines) if line.lower() == "care offerings")
        j = i + 1
        stop = {"administrator", "phone", "address"}
        while j < len(lines) and lines[j].lower() not in stop:
            # Ignore navigation/footer text.
            if "back to all communities" in lines[j].lower():
                break
            care_offerings.append(lines[j])
            j += 1
    except StopIteration:
        pass

    return {
        "website_url": url,
        "name": name,
        "address": address,
        "city": city,
        "state": state,
        "zip": zip_code,
        "care_offerings": care_offerings,
    }

def scrape_all_communities() -> list[dict]:
    links = discover_community_links()
    return [scrape_community(url) for url in links]

if __name__ == "__main__":
    rows = scrape_all_communities()
    print(f"Scraped {len(rows)} communities")
    for row in rows[:5]:
        print(row)

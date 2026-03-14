"""
crawl.py — Web crawler for nanogoogle.

Lesson 1: How does a search engine discover web pages?

A crawler starts from a set of "seed" URLs and explores the web using
Breadth-First Search (BFS):

  1. Take the next URL from the frontier (a queue)
  2. Fetch the page
  3. Extract all links from the page
  4. Add new links to the frontier
  5. Repeat until we've crawled enough pages

Key concepts implemented here:
  - BFS traversal of the web graph
  - robots.txt — the standard way websites tell crawlers what's off-limits
  - Politeness — waiting between requests so we don't overload servers
  - URL normalization — treating different strings that mean the same URL as one
  - Domain restriction — staying within a single site for focused crawling
"""

import argparse
import time
from collections import deque
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

import db
from parse import parse_html
from utils import normalize_url

# Identify ourselves politely
USER_AGENT = "nanogoogle/0.1 (educational search engine project)"
MAX_PAGE_SIZE = 5 * 1024 * 1024  # 5 MB — skip anything larger


def load_seeds(path):
    """Read seed URLs from a file (one per line, skip blanks and comments)."""
    seeds = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                seeds.append(line)
    return seeds


class RobotsCache:
    """
    Cache of robots.txt parsers, one per domain.

    robots.txt is a simple protocol: a file at the root of every website
    that tells crawlers which paths they're allowed to visit. We respect
    it because (a) it's the right thing to do and (b) ignoring it gets
    you blocked.
    """

    def __init__(self):
        self._cache = {}

    def is_allowed(self, url):
        """Check if our crawler is allowed to fetch this URL."""
        parsed = urlparse(url)
        domain = f"{parsed.scheme}://{parsed.netloc}"

        if domain not in self._cache:
            rp = RobotFileParser()
            robots_url = f"{domain}/robots.txt"
            rp.set_url(robots_url)
            try:
                # Fetch robots.txt ourselves with our user-agent.
                # The stdlib RobotFileParser.read() uses urllib without
                # a custom user-agent, which some sites (like Wikipedia)
                # reject. So we fetch the content and parse it manually.
                resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=10)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                # else: no robots.txt → everything is allowed (default)
            except Exception:
                pass  # If we can't read robots.txt, assume allowed
            self._cache[domain] = rp

        return self._cache[domain].can_fetch(USER_AGENT, url)


def fetch(url):
    """
    Fetch a URL and return its HTML content, or None on failure.

    We set a timeout, check content type, and limit response size to
    avoid downloading huge binary files.
    """
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=10,
            stream=True,
        )
        # Only process HTML pages
        content_type = resp.headers.get("Content-Type", "")
        if "text/html" not in content_type:
            resp.close()
            return None

        # Read up to MAX_PAGE_SIZE
        content = resp.content[:MAX_PAGE_SIZE]
        resp.close()

        # Decode with best-effort encoding detection
        return content.decode(resp.encoding or "utf-8", errors="replace")

    except Exception as e:
        print(f"  ! Failed to fetch {url}: {e}")
        return None


def crawl(seeds, max_pages=500, delay=1.0, allowed_domain=None):
    """
    BFS crawl starting from seed URLs.

    Args:
        seeds: list of starting URLs
        max_pages: stop after crawling this many pages
        delay: seconds to wait between requests (politeness)
        allowed_domain: if set, only crawl URLs on this domain
    """
    db.init_db()
    conn = db.get_db()
    robots = RobotsCache()

    # Initialize the frontier with seed URLs
    # The frontier is a FIFO queue — this makes our traversal breadth-first.
    # BFS explores pages layer by layer: first all pages 1 link from seeds,
    # then all pages 2 links away, etc. This tends to find important pages
    # first, since they're usually linked from many places.
    frontier = deque()
    visited = set()

    for seed in seeds:
        url = normalize_url(seed)
        if url:
            frontier.append(url)
            db.add_page(conn, url)

    conn.commit()
    crawled_count = 0

    print(f"Starting crawl with {len(frontier)} seeds, max {max_pages} pages")
    print(f"Politeness delay: {delay}s between requests")
    if allowed_domain:
        print(f"Restricted to domain: {allowed_domain}")
    print()

    while frontier and crawled_count < max_pages:
        url = frontier.popleft()

        # Skip if already visited
        if url in visited:
            continue

        # Domain restriction
        if allowed_domain:
            if urlparse(url).netloc != allowed_domain:
                continue

        # Respect robots.txt
        if not robots.is_allowed(url):
            print(f"  [robots.txt] Blocked: {url}")
            continue

        visited.add(url)

        # Fetch the page
        html = fetch(url)
        if html is None:
            continue

        crawled_count += 1

        # Parse: extract title, text, and links
        title, body_text, raw_links = parse_html(html, url)

        # Truncate very long pages
        body_text = body_text[:50000]

        # Store in database
        page_id = db.add_page(conn, url)
        from utils import tokenize
        doc_len = len(tokenize(body_text))
        db.save_page_content(conn, page_id, title, body_text, doc_len)

        # Process outgoing links
        link_count = 0
        for raw_link in raw_links:
            normalized = normalize_url(raw_link, url)
            if normalized and normalized != url:
                to_id = db.add_page(conn, normalized)
                db.add_link(conn, page_id, to_id)
                link_count += 1

                # Add to frontier if not visited
                if normalized not in visited:
                    frontier.append(normalized)

        conn.commit()

        # Progress
        title_short = (title[:50] + "...") if len(title) > 50 else title
        print(f"  [{crawled_count}/{max_pages}] {title_short}")
        print(f"           {url} ({link_count} links)")

        # Be polite — wait between requests
        if crawled_count < max_pages and frontier:
            time.sleep(delay)

    conn.close()
    print(f"\nCrawl complete: {crawled_count} pages fetched")
    return crawled_count


# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="nanogoogle web crawler")
    parser.add_argument("--seeds", default="seeds.txt", help="path to seed URLs file")
    parser.add_argument("--max-pages", type=int, default=500, help="max pages to crawl")
    parser.add_argument("--delay", type=float, default=1.0, help="politeness delay in seconds")
    parser.add_argument("--domain", default="en.wikipedia.org", help="restrict to this domain (empty=any)")
    args = parser.parse_args()

    seeds = load_seeds(args.seeds)
    crawl(seeds, max_pages=args.max_pages, delay=args.delay,
          allowed_domain=args.domain or None)

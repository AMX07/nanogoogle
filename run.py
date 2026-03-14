"""
run.py — One-command orchestrator for nanogoogle.

Usage:
    python run.py                     # full pipeline: crawl → index → pagerank → serve
    python run.py --crawl-only        # just crawl, then stop
    python run.py --index-only        # rebuild index + pagerank from existing crawl
    python run.py --serve-only        # serve existing data (skip crawl/index)

The full pipeline takes ~10 minutes (mostly crawling with politeness delays).
After the first run, use --serve-only to restart the web UI instantly.
"""

import argparse

import db
from crawl import crawl, load_seeds
from index import build_index
from pagerank import compute_pagerank


def main():
    parser = argparse.ArgumentParser(description="nanogoogle — a search engine from scratch")
    parser.add_argument("--seeds", default="seeds.txt", help="seed URLs file")
    parser.add_argument("--max-pages", type=int, default=500, help="max pages to crawl")
    parser.add_argument("--delay", type=float, default=1.0, help="crawl politeness delay")
    parser.add_argument("--domain", default="en.wikipedia.org", help="restrict crawl to domain")
    parser.add_argument("--port", type=int, default=8080, help="web server port")
    parser.add_argument("--crawl-only", action="store_true", help="only crawl, don't index/serve")
    parser.add_argument("--index-only", action="store_true", help="only index+pagerank, don't crawl/serve")
    parser.add_argument("--serve-only", action="store_true", help="only serve, don't crawl/index")
    args = parser.parse_args()

    print("=" * 60)
    print("  nanogoogle — a search engine built from scratch")
    print("=" * 60)
    print()

    db.init_db()

    # --- Crawl ---
    if not args.serve_only and not args.index_only:
        print("Step 1/4: Crawling the web...")
        print("-" * 40)
        seeds = load_seeds(args.seeds)
        crawl(seeds, max_pages=args.max_pages, delay=args.delay,
              allowed_domain=args.domain or None)
        print()
        if args.crawl_only:
            return

    # --- Index ---
    if not args.serve_only:
        print("Step 2/4: Building inverted index...")
        print("-" * 40)
        build_index()
        print()

        print("Step 3/4: Computing PageRank...")
        print("-" * 40)
        compute_pagerank()
        print()

        if args.index_only:
            return

    # --- Serve ---
    print("Step 4/4: Starting web server...")
    print("-" * 40)
    from serve import app
    print(f"\n  nanogoogle is running at http://localhost:{args.port}\n")
    app.run(host="0.0.0.0", port=args.port)


if __name__ == "__main__":
    main()

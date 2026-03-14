# nanogoogle

A search engine built from scratch in ~1000 lines of Python.

Inspired by [Karpathy's](https://github.com/karpathy) approach to building things from first principles. Each file teaches one core concept of how search engines work.

```
seeds.txt → crawl.py → parse.py → index.py → pagerank.py → search.py → serve.py
                             ↕                    ↕              ↕
                          db.py (SQLite)       db.py          db.py
```

## Quick Start

```bash
pip install -r requirements.txt
python run.py --max-pages 50    # crawl 50 pages (~1 min), then opens web UI
```

Open [http://localhost:8080](http://localhost:8080) and search.

For the full experience (500 pages, ~10 min crawl):

```bash
python run.py
```

If you've already crawled, restart instantly:

```bash
python run.py --serve-only
```

## What You'll Learn

| File | Concept | What it teaches |
|------|---------|-----------------|
| `crawl.py` | **Web Crawler** | BFS traversal, robots.txt, URL frontier, politeness |
| `parse.py` | **HTML Parser** | Tag events, text extraction, link discovery |
| `index.py` | **Inverted Index** | The core data structure of search, TF-IDF, BM25 |
| `pagerank.py` | **PageRank** | Power iteration, damping factor, the random surfer model |
| `search.py` | **Query Engine** | Score normalization, multi-signal ranking, snippet extraction |
| `serve.py` | **Web UI** | HTTP routing, template rendering, the search interface |
| `db.py` | **Storage** | Schema design, SQL, how a search engine stores its data |
| `utils.py` | **Text Processing** | Tokenization, stopwords, URL normalization |

## Architecture

**Crawl** — BFS explores the web starting from seed URLs. We fetch pages, respect `robots.txt`, and wait between requests (politeness). Each page is parsed for text and links.

**Index** — We build an inverted index: a mapping from every word to the pages that contain it. Each entry stores the term frequency (how many times the word appears) and positions (where in the text).

**Rank** — Two signals determine result ordering:
- **BM25** — text relevance. How well does the page match your query? Considers term frequency, document length, and how rare the term is across the corpus.
- **PageRank** — link authority. Is this page important? Pages linked by many other important pages get higher rank. Computed via power iteration on the link graph.

**Search** — For a query, we look up each term in the inverted index, compute BM25 scores, combine with PageRank (70% text / 30% links), and return the top results with snippets.

## Dependencies

```
flask     — web interface (2 routes, ~30 lines of Flask code)
requests  — HTTP fetching (cleaner API than stdlib urllib)
```

Everything else is Python stdlib or written from scratch.

## File-by-File Guide

**`crawl.py`** — Implements a breadth-first web crawler. The frontier is a FIFO queue, making the traversal breadth-first (close pages first). Checks `robots.txt` before each fetch. Saves pages and links to SQLite.

**`parse.py`** — A custom `HTMLParser` subclass that processes HTML as a stream of tag events. Skips `<script>`, `<style>`, `<nav>`, `<footer>` content. Extracts the title, all visible text, and all links (resolving relative URLs).

**`index.py`** — The inverted index builder and BM25 scorer. For each crawled page, tokenizes the text, counts term frequencies, and stores postings. BM25 scoring uses IDF (rare terms matter more), term frequency saturation (the 100th occurrence matters less than the 1st), and length normalization.

**`pagerank.py`** — Implements the original PageRank algorithm using power iteration. Initializes all pages with equal rank, then iteratively redistributes rank along links until convergence. Handles dangling nodes (pages with no outgoing links).

**`search.py`** — The query engine. Looks up query terms in the inverted index, computes BM25 scores, fetches PageRank values, normalizes both to [0, 1], and combines them. Generates KWIC (KeyWord In Context) snippets with bolded query terms.

**`serve.py`** — A Flask app with a Google-style search box homepage and a results page showing titles, URLs, snippets, and score breakdowns.

## Exercises

Things to try after understanding the code:

1. **Change BM25 parameters** — Edit `k1` and `b` in `index.py`. What happens when `k1=0`? When `b=0`?
2. **Adjust the ranking blend** — Change `alpha` in `search.py`. What happens with pure BM25 (`alpha=1.0`) vs pure PageRank (`alpha=0.0`)?
3. **Crawl a different site** — Change `seeds.txt` and the `--domain` flag. Try a smaller site.
4. **Add phrase search** — Use the position data in the index to detect when query terms appear adjacent.
5. **Add a stemmer** — Modify `tokenize()` so "running" and "runs" match "run".
6. **Visualize PageRank** — Export the link graph and render it with graphviz or d3.js.

## CLI Reference

```bash
# Full pipeline
python run.py [--max-pages 500] [--delay 1.0] [--domain en.wikipedia.org]

# Individual steps
python crawl.py --seeds seeds.txt --max-pages 100
python index.py
python pagerank.py [--damping 0.85]
python search.py "your query here"
python serve.py [--port 8080]

# Quick restart (skip crawl)
python run.py --serve-only
python run.py --index-only   # rebuild index from existing crawl
```

## References

- [The Anatomy of a Large-Scale Hypertextual Web Search Engine](http://infolab.stanford.edu/~backrub/google.html) — Brin & Page, 1998 (the original Google paper)
- [Okapi BM25](https://en.wikipedia.org/wiki/Okapi_BM25) — the text ranking function used here
- [Introduction to Information Retrieval](https://nlp.stanford.edu/IR-book/) — Manning, Raghavan & Schütze (free online textbook)

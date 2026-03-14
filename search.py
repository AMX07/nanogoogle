"""
search.py — Query engine for nanogoogle.

Lesson 5: How does a search engine rank results?

A modern search engine combines many signals to rank pages. We use two:

  1. BM25 (text relevance) — "Does the page contain the query terms?"
  2. PageRank (link authority) — "Is this page important on the web?"

The combined score:
    score = α × BM25_normalized + (1 - α) × PageRank_normalized

We normalize both scores to [0, 1] before combining. Without normalization,
raw BM25 scores (which can be 0–20+) would completely drown out PageRank
scores (which are tiny fractions like 0.003). Normalization puts them on
equal footing so α actually controls the balance.

This module also generates *snippets* — the text excerpts shown in search
results with query terms highlighted. This is called KWIC (KeyWord In
Context) extraction.
"""

import argparse
import json
import re

import db
from index import search_bm25
from utils import tokenize


def normalize_scores(scores):
    """
    Min-max normalize a dict of {id: score} to [0, 1].

    This is essential when combining scores from different sources.
    BM25 scores might range from 0 to 15, while PageRank scores are
    tiny fractions. Without normalization, one signal dominates.
    """
    if not scores:
        return {}

    values = scores.values()
    min_s = min(values)
    max_s = max(values)
    spread = max_s - min_s

    if spread == 0:
        # All scores are equal — normalize to 0.5
        return {k: 0.5 for k in scores}

    return {k: (v - min_s) / spread for k, v in scores.items()}


def extract_snippet(body_text, query_terms, window=15):
    """
    Extract a text snippet centered on the query terms.

    We find the position of the first query term in the text and return
    a window of words around it. Query terms are wrapped in <b> tags
    for display in the web UI.

    This is a simplified version of KWIC (KeyWord In Context) extraction.
    Real search engines use much more sophisticated snippet generation.
    """
    words = body_text.split()
    if not words:
        return ""

    # Find the first occurrence of any query term
    lower_words = [w.lower() for w in words]
    best_pos = len(words)  # default to end if no match

    for term in query_terms:
        for i, w in enumerate(lower_words):
            # Strip punctuation for matching
            clean = re.sub(r"[^a-z0-9]", "", w)
            if clean == term:
                best_pos = i
                break
        if best_pos < len(words):
            break

    # Extract a window around the match
    start = max(0, best_pos - window)
    end = min(len(words), best_pos + window + 1)
    snippet_words = words[start:end]

    # Bold the query terms in the snippet
    query_set = set(query_terms)
    bolded = []
    for word in snippet_words:
        clean = re.sub(r"[^a-z0-9]", "", word.lower())
        if clean in query_set:
            bolded.append(f"<b>{word}</b>")
        else:
            bolded.append(word)

    snippet = " ".join(bolded)
    if start > 0:
        snippet = "..." + snippet
    if end < len(words):
        snippet = snippet + "..."

    return snippet


def search(query, top_k=10, alpha=0.7):
    """
    Search for pages matching the query.

    Args:
        query: search query string
        top_k: number of results to return
        alpha: weight for BM25 vs PageRank (0.7 = 70% text, 30% links)

    Returns:
        List of dicts with keys: url, title, snippet, score, bm25, pagerank
    """
    conn = db.get_db()
    query_terms = tokenize(query)

    if not query_terms:
        conn.close()
        return []

    # --- Step 1: Get BM25 scores ---
    bm25_scores = search_bm25(conn, query_terms)
    if not bm25_scores:
        conn.close()
        return []

    # --- Step 2: Get PageRank scores for matching pages ---
    matching_ids = list(bm25_scores.keys())
    placeholders = ",".join("?" * len(matching_ids))
    rows = conn.execute(
        f"SELECT id, pagerank FROM pages WHERE id IN ({placeholders})",
        matching_ids,
    ).fetchall()
    pr_scores = {row["id"]: row["pagerank"] for row in rows}

    # --- Step 3: Normalize both score sets to [0, 1] ---
    bm25_norm = normalize_scores(bm25_scores)
    pr_norm = normalize_scores(pr_scores)

    # --- Step 4: Combine scores ---
    # final = α × BM25 + (1 - α) × PageRank
    combined = {}
    for page_id in bm25_scores:
        b = bm25_norm.get(page_id, 0)
        p = pr_norm.get(page_id, 0)
        combined[page_id] = alpha * b + (1 - alpha) * p

    # --- Step 5: Sort and build results ---
    ranked = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:top_k]

    results = []
    for page_id, score in ranked:
        row = conn.execute(
            "SELECT url, title, body_text FROM pages WHERE id = ?",
            (page_id,),
        ).fetchone()

        snippet = extract_snippet(row["body_text"], query_terms)

        results.append({
            "url": row["url"],
            "title": row["title"] or row["url"],
            "snippet": snippet,
            "score": score,
            "bm25": bm25_scores.get(page_id, 0),
            "pagerank": pr_scores.get(page_id, 0),
        })

    conn.close()
    return results


# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search nanogoogle")
    parser.add_argument("query", help="search query")
    parser.add_argument("--top", type=int, default=10, help="number of results")
    parser.add_argument("--alpha", type=float, default=0.7, help="BM25 weight (0-1)")
    args = parser.parse_args()

    results = search(args.query, top_k=args.top, alpha=args.alpha)

    if not results:
        print("No results found.")
    else:
        print(f"\nResults for: {args.query}\n")
        for i, r in enumerate(results, 1):
            print(f"{i}. {r['title']}")
            print(f"   {r['url']}")
            # Strip HTML tags for terminal display
            snippet_plain = re.sub(r"</?b>", "", r["snippet"])
            print(f"   {snippet_plain}")
            print(f"   Score: {r['score']:.4f} (BM25: {r['bm25']:.4f}, PageRank: {r['pagerank']:.6f})")
            print()

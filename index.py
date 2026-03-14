"""
index.py — Inverted index and BM25 scoring for nanogoogle.

Lesson 3: How does a search engine find relevant pages so fast?

The answer is the *inverted index* — the most important data structure in
information retrieval. Instead of searching every document for your query
(slow!), we pre-build a mapping from every word to the documents it appears in:

    "pagerank"  → [page 3, page 17, page 42, ...]
    "algorithm" → [page 3, page 8, page 17, ...]
    "google"    → [page 1, page 3, page 42, ...]

To answer the query "pagerank algorithm", we look up both terms and find the
intersection: pages that contain both words. Then we *rank* them using BM25.

BM25 (Best Matching 25) is the industry-standard text relevance function.
It's a refinement of TF-IDF that handles document length and term frequency
saturation. Here's the intuition:

  - Terms that appear in fewer documents are more distinctive (IDF)
  - More occurrences of a query term = more relevant, but with diminishing
    returns (TF saturation — the 100th occurrence matters less than the 1st)
  - Longer documents naturally contain more term occurrences, so we normalize
    by document length (length normalization)
"""

import argparse
import json
import math
from collections import Counter

import db
from utils import tokenize


def build_index():
    """
    Build the inverted index from all crawled pages.

    For each page:
      1. Tokenize the body text
      2. Count term frequencies
      3. Record term positions (for snippet extraction later)
      4. Store postings in the database

    Also computes corpus-level statistics needed by BM25.
    """
    conn = db.get_db()

    # Clear any previous index
    conn.execute("DELETE FROM postings")
    conn.execute("DELETE FROM stats")

    # Get all crawled pages
    pages = conn.execute(
        "SELECT id, body_text FROM pages WHERE crawled = 1"
    ).fetchall()

    if not pages:
        print("No crawled pages found. Run the crawler first.")
        return

    print(f"Building inverted index for {len(pages)} pages...")

    total_doc_len = 0
    num_docs = len(pages)

    # --- Pass 1: Build postings ---
    for i, page in enumerate(pages):
        page_id = page["id"]
        text = page["body_text"]
        tokens = tokenize(text)
        doc_len = len(tokens)
        total_doc_len += doc_len

        # Update doc_len in pages table
        conn.execute("UPDATE pages SET doc_len = ? WHERE id = ?", (doc_len, page_id))

        # Count how many times each term appears (term frequency)
        term_counts = Counter(tokens)

        # Also record positions for each term (for snippet extraction)
        term_positions = {}
        for pos, token in enumerate(tokens):
            if token not in term_positions:
                term_positions[token] = []
            term_positions[token].append(pos)

        # Insert postings: one row per (term, page) pair
        for term, count in term_counts.items():
            positions_json = json.dumps(term_positions[term])
            conn.execute(
                "INSERT INTO postings (term, page_id, tf, positions) VALUES (?, ?, ?, ?)",
                (term, page_id, count, positions_json),
            )

        if (i + 1) % 50 == 0 or i == num_docs - 1:
            print(f"  Indexed {i + 1}/{num_docs} pages")

    # --- Pass 2: Store corpus statistics ---
    avg_doc_len = total_doc_len / num_docs if num_docs > 0 else 0

    db.set_stat(conn, "num_docs", num_docs)
    db.set_stat(conn, "avg_doc_len", avg_doc_len)

    conn.commit()

    # Count unique terms
    term_count = conn.execute("SELECT COUNT(DISTINCT term) FROM postings").fetchone()[0]
    print(f"\nIndex built: {term_count} unique terms across {num_docs} documents")
    print(f"Average document length: {avg_doc_len:.0f} tokens")

    conn.close()


def bm25_score(term, page_id, tf, doc_len, num_docs, avg_doc_len, df, k1=1.5, b=0.75):
    """
    Compute the BM25 relevance score for a single term in a single document.

    The formula:
        score = IDF(term) × (tf × (k1 + 1)) / (tf + k1 × (1 - b + b × dl/avgdl))

    Where:
        tf     — how many times the term appears in this document
        dl     — document length (total tokens in the doc)
        avgdl  — average document length across the corpus
        df     — document frequency (how many documents contain this term)
        N      — total number of documents
        k1     — controls term frequency saturation (default 1.5)
                 Higher = term frequency matters more
                 Lower  = even 1 occurrence is enough
        b      — controls length normalization (default 0.75)
                 b=1 means fully normalize by length
                 b=0 means ignore document length

    IDF (Inverse Document Frequency):
        IDF = log((N - df + 0.5) / (df + 0.5) + 1)

        Rare terms (low df) get high IDF → they're more distinctive.
        Common terms (high df) get low IDF → "the" is not informative.
    """
    # IDF: how distinctive is this term?
    idf = math.log((num_docs - df + 0.5) / (df + 0.5) + 1)

    # TF component with saturation and length normalization
    tf_component = (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * doc_len / avg_doc_len))

    return idf * tf_component


def search_bm25(conn, query_terms):
    """
    Score all documents matching the query terms using BM25.

    Returns a dict of {page_id: bm25_score}.

    For multi-term queries, we sum the BM25 score of each query term.
    This is the standard approach — a document that matches more query
    terms scores higher.
    """
    num_docs = db.get_stat(conn, "num_docs") or 0
    avg_doc_len = db.get_stat(conn, "avg_doc_len") or 1

    if num_docs == 0:
        return {}

    scores = {}

    for term in query_terms:
        # Look up the postings for this term
        rows = conn.execute(
            "SELECT p.page_id, p.tf, pg.doc_len "
            "FROM postings p JOIN pages pg ON p.page_id = pg.id "
            "WHERE p.term = ?",
            (term,),
        ).fetchall()

        # Document frequency = number of documents containing this term
        df = len(rows)
        if df == 0:
            continue

        for row in rows:
            page_id = row["page_id"]
            tf = row["tf"]
            doc_len = row["doc_len"] or 1

            score = bm25_score(term, page_id, tf, doc_len, num_docs, avg_doc_len, df)

            if page_id not in scores:
                scores[page_id] = 0.0
            scores[page_id] += score

    return scores


# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build nanogoogle inverted index")
    parser.parse_args()
    build_index()

"""
utils.py — Shared text processing utilities for nanogoogle.

This file contains the tokenizer and URL normalizer used throughout the
search engine. Everything is built from scratch — no nltk, no spacy.

The tokenizer is intentionally simple: lowercase, split on non-alphanumeric
characters, remove stopwords. A real search engine would add stemming,
lemmatization, and synonym expansion, but this is enough to demonstrate
the core concepts.
"""

import re
from urllib.parse import urlparse, urlunparse, urljoin

# --- Stopwords ---
# The most common English words that carry little search relevance.
# Removing these from the index saves space and improves precision.
# A real engine would use a much larger list + statistical methods.
STOPWORDS = frozenset([
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "shall", "can", "need", "must",
    "it", "its", "this", "that", "these", "those", "i", "you", "he", "she",
    "we", "they", "me", "him", "her", "us", "them", "my", "your", "his",
    "our", "their", "what", "which", "who", "whom", "how", "when", "where",
    "why", "not", "no", "nor", "so", "if", "then", "than", "too", "very",
    "just", "about", "above", "after", "before", "between", "into", "through",
    "during", "each", "few", "more", "most", "other", "some", "such", "only",
    "own", "same", "also", "as", "up", "out", "off", "over", "under", "again",
    "further", "once", "here", "there", "all", "any", "both", "each",
])

# Regex to split text into tokens: sequences of alphanumeric characters.
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    """
    Convert text into a list of lowercase tokens, removing stopwords.

    >>> tokenize("The quick brown Fox jumps over 42 lazy dogs")
    ['quick', 'brown', 'fox', 'jumps', '42', 'lazy', 'dogs']
    """
    tokens = TOKEN_RE.findall(text.lower())
    return [t for t in tokens if t not in STOPWORDS]


def normalize_url(url, base_url=None):
    """
    Normalize a URL for deduplication.

    - Resolves relative URLs against base_url
    - Lowercases scheme and host
    - Strips fragments (#section)
    - Strips trailing slashes on paths
    - Returns None for non-HTTP URLs (mailto:, javascript:, etc.)

    >>> normalize_url("/wiki/PageRank", "https://en.wikipedia.org/wiki/Google")
    'https://en.wikipedia.org/wiki/PageRank'
    """
    if base_url:
        url = urljoin(base_url, url)

    parsed = urlparse(url)

    # Only keep HTTP(S) links
    if parsed.scheme not in ("http", "https"):
        return None

    # Lowercase scheme and host, strip fragment, normalize path
    normalized = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/") or "/",
        parsed.params,
        parsed.query,
        "",  # drop fragment
    ))

    return normalized

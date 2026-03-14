"""
pagerank.py — The PageRank algorithm for nanogoogle.

Lesson 4: How does Google know which pages are important?

PageRank is the algorithm that made Google. The core insight: a page is
important if other important pages link to it. It's a recursive definition
solved by iteration.

The "random surfer" mental model:
  Imagine someone clicking links randomly on the web.
  - With probability d (0.85), they click a random link on the current page
  - With probability (1-d) (0.15), they get bored and jump to any random page
  After a long time, the fraction of time spent on each page IS its PageRank.

Mathematically, we compute PageRank using *power iteration*:

  PR(p) = (1 - d) / N  +  d × Σ PR(q) / L(q)
                              for all q that link to p

Where:
  d    = damping factor (0.85)
  N    = total number of pages
  L(q) = number of outgoing links from page q

We iterate this formula until the values converge (stop changing).
"""

import argparse

import db


def compute_pagerank(damping=0.85, max_iterations=100, tolerance=1e-6):
    """
    Compute PageRank for all pages using power iteration.

    This is a pure-Python implementation with no numpy. For our corpus of
    a few hundred pages, it converges in seconds. A real search engine
    would use sparse matrix operations on billions of pages.
    """
    conn = db.get_db()

    # Load all pages
    pages = conn.execute("SELECT id FROM pages").fetchall()
    page_ids = [p["id"] for p in pages]
    N = len(page_ids)

    if N == 0:
        print("No pages found. Run the crawler first.")
        return

    print(f"Computing PageRank for {N} pages...")
    print(f"  Damping factor: {damping}")
    print(f"  Max iterations: {max_iterations}")
    print(f"  Convergence tolerance: {tolerance}")
    print()

    # Build the link graph in memory
    # incoming[page_id] = list of pages that link TO this page
    # out_degree[page_id] = number of outgoing links FROM this page
    page_set = set(page_ids)
    incoming = {pid: [] for pid in page_ids}
    out_degree = {pid: 0 for pid in page_ids}

    links = conn.execute("SELECT from_id, to_id FROM links").fetchall()
    for link in links:
        from_id, to_id = link["from_id"], link["to_id"]
        if from_id in page_set and to_id in page_set:
            incoming[to_id].append(from_id)
            out_degree[from_id] += 1

    # Find dangling nodes — pages with no outgoing links.
    # These are like "dead ends" on the web. A random surfer who reaches
    # a dangling node has nowhere to click, so we model them as linking
    # to ALL pages equally. This redistributes their rank mass.
    dangling = [pid for pid in page_ids if out_degree[pid] == 0]

    # Initialize: every page starts with equal rank (1/N)
    rank = {pid: 1.0 / N for pid in page_ids}

    # --- Power iteration ---
    for iteration in range(1, max_iterations + 1):
        new_rank = {}

        # Compute the dangling node contribution:
        # All the rank "stuck" at dead ends gets distributed evenly
        dangling_sum = sum(rank[pid] for pid in dangling)

        for pid in page_ids:
            # Base rank: the "random jump" component
            # Even with no incoming links, every page gets this minimum rank
            base = (1 - damping) / N

            # Dangling redistribution
            dangling_contribution = damping * dangling_sum / N

            # Incoming link contribution:
            # Sum (rank of each linking page / its number of outgoing links)
            incoming_contribution = 0.0
            for src in incoming[pid]:
                incoming_contribution += rank[src] / out_degree[src]

            new_rank[pid] = base + dangling_contribution + damping * incoming_contribution

        # Check convergence: how much did ranks change?
        diff = sum(abs(new_rank[pid] - rank[pid]) for pid in page_ids)
        rank = new_rank

        if iteration <= 5 or iteration % 10 == 0 or diff < tolerance:
            print(f"  Iteration {iteration:3d}: delta = {diff:.10f}")

        if diff < tolerance:
            print(f"\n  Converged after {iteration} iterations!")
            break

    # Save PageRank scores to the database
    for pid in page_ids:
        conn.execute("UPDATE pages SET pagerank = ? WHERE id = ?", (rank[pid], pid))
    conn.commit()

    # Print top pages by PageRank
    top = sorted(rank.items(), key=lambda x: x[1], reverse=True)[:10]
    print(f"\nTop 10 pages by PageRank:")
    for pid, score in top:
        row = conn.execute("SELECT url, title FROM pages WHERE id = ?", (pid,)).fetchone()
        title = (row["title"][:50] + "...") if len(row["title"]) > 50 else row["title"]
        print(f"  {score:.6f}  {title}")
        print(f"             {row['url']}")

    conn.close()
    print(f"\nPageRank complete. Scores saved to database.")


# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute PageRank for nanogoogle")
    parser.add_argument("--damping", type=float, default=0.85, help="damping factor (default: 0.85)")
    parser.add_argument("--iterations", type=int, default=100, help="max iterations (default: 100)")
    args = parser.parse_args()
    compute_pagerank(damping=args.damping, max_iterations=args.iterations)

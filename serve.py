"""
serve.py — Web interface for nanogoogle.

Lesson 6: Putting it all together with a Google-style search UI.

This is a simple Flask app with two routes:
  GET /          → the search box (like google.com)
  GET /search?q= → the results page

Flask is our only "magic" dependency — it handles HTTP routing and template
rendering so we can focus on the search engine, not web framework plumbing.
"""

import argparse
from flask import Flask, request, render_template
from search import search as do_search

app = Flask(__name__)


@app.route("/")
def home():
    """The homepage: just a search box."""
    return render_template("search.html")


@app.route("/search")
def search_results():
    """Execute a search and display results."""
    query = request.args.get("q", "").strip()
    if not query:
        return render_template("search.html")

    results = do_search(query, top_k=20)
    return render_template("results.html", query=query, results=results)


# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="nanogoogle web server")
    parser.add_argument("--port", type=int, default=8080, help="port (default: 8080)")
    parser.add_argument("--debug", action="store_true", help="enable debug mode")
    args = parser.parse_args()

    print(f"\n  nanogoogle is running at http://localhost:{args.port}\n")
    app.run(host="0.0.0.0", port=args.port, debug=args.debug)

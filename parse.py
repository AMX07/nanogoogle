"""
parse.py — HTML parser for nanogoogle.

Lesson 2: How do you turn a raw HTML page into useful data?

A search engine doesn't index HTML tags — it indexes *text*. This module
extracts three things from a raw HTML document:

  1. The page title (from <title>)
  2. The visible body text (skipping scripts, styles, nav, footer)
  3. All outgoing links (from <a href="...">)

We build this from scratch using Python's stdlib html.parser. A real engine
would use something like lxml for speed, but writing our own parser teaches
how HTML is actually structured: a stream of open-tag / close-tag / data
events that we process one at a time.
"""

from html.parser import HTMLParser
from urllib.parse import urljoin

# Tags whose content we skip entirely — they contain no useful text.
SKIP_TAGS = frozenset(["script", "style", "noscript", "nav", "footer", "header"])


class PageParser(HTMLParser):
    """
    Event-driven HTML parser that extracts title, text, and links.

    Usage:
        parser = PageParser(base_url="https://example.com/page")
        parser.feed(html_string)
        print(parser.title, parser.text, parser.links)
    """

    def __init__(self, base_url=""):
        super().__init__()
        self.base_url = base_url

        # Output
        self.title = ""
        self.text_parts = []    # collected text fragments
        self.links = []         # list of absolute URLs

        # Parser state
        self._in_title = False
        self._title_parts = []
        self._skip_depth = 0    # > 0 means we're inside a SKIP_TAG

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()

        # Track when we enter a tag whose content we want to skip
        if tag in SKIP_TAGS:
            self._skip_depth += 1
            return

        if tag == "title":
            self._in_title = True

        # Extract links from <a href="...">
        if tag == "a":
            for attr_name, attr_value in attrs:
                if attr_name == "href" and attr_value:
                    # Resolve relative URLs against the page's base URL
                    absolute = urljoin(self.base_url, attr_value)
                    self.links.append(absolute)

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return

        if tag == "title":
            self._in_title = False
            self.title = " ".join(self._title_parts).strip()

    def handle_data(self, data):
        """Called for every chunk of text between tags."""
        if self._skip_depth > 0:
            return

        if self._in_title:
            self._title_parts.append(data)

        # Collect all visible text
        text = data.strip()
        if text:
            self.text_parts.append(text)

    @property
    def text(self):
        """All visible text joined into a single string."""
        return " ".join(self.text_parts)


def parse_html(html, base_url=""):
    """
    Parse an HTML string and return (title, body_text, [links]).

    >>> title, text, links = parse_html('<html><title>Hi</title><body><a href="/x">click</a> hello</body></html>', 'https://example.com')
    >>> title
    'Hi'
    >>> 'hello' in text
    True
    """
    parser = PageParser(base_url)
    try:
        parser.feed(html)
    except Exception:
        pass  # Malformed HTML is common on the web — best effort
    return parser.title, parser.text, parser.links

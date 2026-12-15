"""Server-side HTML rich-text sanitizer preventing stored XSS."""

from __future__ import annotations

from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS: frozenset[str] = frozenset(
    {
        "p",
        "br",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "ul",
        "ol",
        "li",
        "h2",
        "h3",
        "h4",
        "blockquote",
        "code",
        "pre",
        "a",
    }
)
VOID_TAGS: frozenset[str] = frozenset({"br"})
DROP_CONTENT_TAGS: frozenset[str] = frozenset({"script", "style", "iframe", "object", "embed"})
ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "mailto"})


class _StrictHtmlSanitizer(HTMLParser):
    """Allow-list HTML parser that removes dangerous tags, attributes, and schemes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._drop_depth: int = 0
        self._open_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in DROP_CONTENT_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or lower not in ALLOWED_TAGS:
            return

        rendered_attrs: list[str] = []
        if lower == "a":
            for attr_name, attr_val in attrs:
                if attr_name.lower() == "href" and attr_val:
                    cleaned_url = _sanitize_href(attr_val)
                    if cleaned_url:
                        rendered_attrs.append(f'href="{escape(cleaned_url, quote=True)}"')
                        rendered_attrs.append('rel="noopener noreferrer"')
                        break

        attr_str = f" {' '.join(rendered_attrs)}" if rendered_attrs else ""
        self._parts.append(f"<{lower}{attr_str}>")
        if lower not in VOID_TAGS:
            self._open_stack.append(lower)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if self._drop_depth > 0 or lower not in ALLOWED_TAGS:
            return
        if lower in VOID_TAGS:
            self._parts.append(f"<{lower}>")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in DROP_CONTENT_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or lower not in ALLOWED_TAGS or lower in VOID_TAGS:
            return
        if lower in self._open_stack:
            while self._open_stack:
                top = self._open_stack.pop()
                self._parts.append(f"</{top}>")
                if top == lower:
                    break

    def handle_data(self, data: str) -> None:
        if self._drop_depth > 0:
            return
        self._parts.append(escape(data, quote=False))

    def finish(self) -> str:
        while self._open_stack:
            self._parts.append(f"</{self._open_stack.pop()}>")
        return "".join(self._parts).strip()


def _sanitize_href(raw_url: str) -> str | None:
    candidate = raw_url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in ALLOWED_URL_SCHEMES:
        return None
    return candidate


def sanitize_rich_text(value: str | None) -> str | None:
    """Sanitize optional rich-text HTML before persisting to PostgreSQL."""
    if value is None:
        return None
    parser = _StrictHtmlSanitizer()
    parser.feed(value)
    parser.close()
    return parser.finish()

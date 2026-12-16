"""Read-only web tools. URLs are checked by the policy engine before anything runs."""

from __future__ import annotations

import webbrowser
from typing import Callable

from pydantic import BaseModel, Field

from core.tools import Tool
from core.types import Tier, ToolResult
from web.fetch import FetchError, Fetcher
from web.text import html_to_text


class UrlIn(BaseModel):
    url: str = Field(min_length=1, max_length=500)


class FetchIn(UrlIn):
    summarize: bool = False


class FetchPage(Tool):
    name, tier, InputModel = "fetch_page", Tier.READ_ONLY, FetchIn
    description = "Fetch the text of an allowlisted web page."

    def __init__(self, fetcher: Fetcher) -> None:
        self._f = fetcher

    def urls(self, inp):
        return [inp.url]

    def run(self, inp):
        try:
            r = self._f.fetch(inp.url)
        except FetchError as e:
            return ToolResult(ok=False, error=str(e))
        raw = r.body.decode("utf-8", "replace")
        title, text = (html_to_text(raw) if r.content_type == "text/html" else ("", raw[:20_000]))
        if not text.strip():
            return ToolResult(ok=False, error="The page has no readable text (it may need JavaScript).")
        return ToolResult(ok=True, data={"url": r.url, "title": title, "text": text})


class OpenUrl(Tool):
    name, tier, InputModel = "open_url", Tier.LOW_RISK, UrlIn
    description = "Open an allowlisted https address in your default browser."

    def __init__(self, opener: Callable[[str], object] | None = None) -> None:
        self._open = opener or (lambda u: webbrowser.open(u, new=2))

    def urls(self, inp):
        return [inp.url]

    def run(self, inp):
        self._open(inp.url)
        return ToolResult(ok=True, data={"url": inp.url})

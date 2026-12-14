"""Unit tests verifying all fetchers (including overseas parsers) and renderer."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.fetchers import (
    BJ_TZ,
    SourceResult,
    _parse_rss_xml,
    fetch_github_trending,
    fetch_hf_papers,
    fetch_hn_algolia,
    fetch_lobsters,
    fetch_reddit,
    fetch_source,
)
from src.renderer import render_html, render_markdown


class _FakeResponse:
    def __init__(self, *, text: str = "", content: bytes | None = None, json_data=None):
        self.text = text
        self.content = content if content is not None else text.encode("utf-8")
        self._json_data = json_data

    def json(self):
        return self._json_data

    def raise_for_status(self):
        return None


def test_rss_and_atom_parsing():
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Test RSS Headline</title>
        <link>https://example.com/rss-1</link>
        <description>&lt;p&gt;Hello &amp; world&lt;/p&gt;</description>
        <pubDate>Sun, 13 Dec 2026 08:00:00 GMT</pubDate>
      </item>
    </channel></rss>"""
    src = {"id": "s1", "name": "RSS Test", "category": "global_ai_tech", "limit": 5}
    items = _parse_rss_xml(rss_xml, src)
    assert len(items) == 1
    assert items[0].title == "Test RSS Headline"
    assert items[0].url == "https://example.com/rss-1"
    assert items[0].summary == "Hello & world"

    atom_xml = b"""<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Atom Entry</title>
        <link href="https://example.com/atom-1" rel="alternate"/>
        <summary>Atom summary text</summary>
        <updated>2026-12-13T09:00:00Z</updated>
      </entry>
    </feed>"""
    atom_items = _parse_rss_xml(atom_xml, src)
    assert len(atom_items) == 1
    assert atom_items[0].title == "Atom Entry"
    assert atom_items[0].url == "https://example.com/atom-1"


def test_overseas_fetchers_with_mocks():
    with patch("src.fetchers._get") as mock_get:
        mock_get.return_value = _FakeResponse(
            json_data={
                "hits": [
                    {
                        "title": "HN Big Launch",
                        "url": "https://hn.example.com",
                        "objectID": "12345",
                        "points": 512,
                        "num_comments": 200,
                        "created_at": "2026-12-13T01:00:00Z",
                    }
                ]
            }
        )
        hn = fetch_hn_algolia({"id": "hn", "name": "HN", "category": "global_ai_tech", "limit": 5})
        assert len(hn) == 1 and "512" in hn[0].metric

    gh_html = """
    <article class="Box-row">
      <h2><a href="/owner/cool-repo"> owner / cool-repo </a></h2>
      <p>Fast open source engine</p>
      <span itemprop="programmingLanguage">Python</span>
      <span>1,234 stars today</span>
    </article>
    """
    with patch("src.fetchers._get", return_value=_FakeResponse(text=gh_html)):
        gh = fetch_github_trending({"id": "gh", "name": "GH", "category": "global_ai_tech", "limit": 5})
        assert len(gh) == 1
        assert gh[0].url == "https://github.com/owner/cool-repo"
        assert "1,234 stars today" in gh[0].metric

    with patch(
        "src.fetchers._get",
        return_value=_FakeResponse(
            json_data=[
                {
                    "publishedAt": "2026-12-13T02:00:00Z",
                    "paper": {"id": "2612.00001", "title": "New AI Paper", "summary": "Breakthrough", "upvotes": 88},
                }
            ]
        ),
    ):
        hf = fetch_hf_papers({"id": "hf", "name": "HF", "category": "global_ai_tech", "limit": 5})
        assert len(hf) == 1 and hf[0].url == "https://huggingface.co/papers/2612.00001"

    with patch(
        "src.fetchers._get",
        return_value=_FakeResponse(
            json_data=[
                {
                    "title": "Lobsters Post",
                    "url": "https://lob.example.com",
                    "tags": ["rust", "systems"],
                    "score": 45,
                    "comment_count": 12,
                    "created_at": "2026-12-13T03:00:00Z",
                }
            ]
        ),
    ):
        lob = fetch_lobsters({"id": "lob", "name": "Lobsters", "category": "global_community", "limit": 5})
        assert len(lob) == 1 and "rust" in lob[0].summary

    reddit_atom = b"""<feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Reddit Top Discussion</title>
        <link href="https://www.reddit.com/r/technology/comments/abc/test/"/>
        <updated>2026-12-13T04:00:00Z</updated>
      </entry>
    </feed>"""
    with patch("src.fetchers._get", return_value=_FakeResponse(content=reddit_atom)):
        red = fetch_reddit(
            {"id": "red", "name": "Reddit", "category": "global_community", "subreddit": "technology", "limit": 5}
        )
        assert len(red) == 1 and "reddit.com" in red[0].url


def test_source_isolation_and_rendering():
    res = fetch_source({"id": "bad", "name": "Bad", "category": "global_ai_tech", "type": "nonexistent"})
    assert not res.ok and "未知采集器类型" in res.error

    cfg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
    now_bj = datetime(2026, 12, 13, 8, 0, 0, tzinfo=BJ_TZ)
    ok_res = SourceResult(
        source_id="hn",
        source_name="Hacker News 热榜",
        category="global_ai_tech",
        ok=True,
        items=_parse_rss_xml(
            b"<rss><channel><item><title>A</title><link>https://a.test</link></item></channel></rss>",
            {"id": "hn", "name": "Hacker News 热榜", "category": "global_ai_tech", "limit": 5},
        ),
    )
    md = render_markdown(
        now_bj=now_bj,
        slot_label="早报班次",
        categories=cfg["categories"],
        results=[ok_res, res],
        previously_seen=set(),
    )
    assert "🆕 新增" in md and "本次跳过异常源" in md
    html_out = render_html(
        now_bj=now_bj,
        slot_label="早报班次",
        categories=cfg["categories"],
        results=[ok_res, res],
        previously_seen=set(),
        archive_files=["2026-12-13_am.md"],
    )
    assert "latest.md" in html_out and "Hacker News" in html_out


def test_slot_aware_seen_urls():
    from scripts.run_radar import _previously_seen_before_slot

    seen = {
        "https://yesterday.test": "2026-12-13_pm",
        "https://today-first-pass.test": "2026-12-14_am",
    }
    prev_in_same_slot = _previously_seen_before_slot(seen, "2026-12-14_am")
    assert "https://yesterday.test" in prev_in_same_slot
    assert "https://today-first-pass.test" not in prev_in_same_slot

    prev_in_pm_slot = _previously_seen_before_slot(seen, "2026-12-14_pm")
    assert "https://today-first-pass.test" in prev_in_pm_slot


if __name__ == "__main__":
    test_rss_and_atom_parsing()
    test_overseas_fetchers_with_mocks()
    test_source_isolation_and_rendering()
    test_slot_aware_seen_urls()
    print("ALL PARSER & RENDERER TESTS PASSED!")

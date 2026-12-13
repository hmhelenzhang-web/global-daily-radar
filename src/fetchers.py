"""Multi-source fetchers with graceful per-source isolation and zero heavy dependencies."""

from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BJ_TZ = timezone(timedelta(hours=8))

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

REDDIT_HEADERS = {
    "User-Agent": "global-daily-radar/1.0 (personal daily briefing reader)",
    "Accept": "application/atom+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
}

REQUEST_TIMEOUT = 15
MAX_SUMMARY_CHARS = 110


@dataclass
class NewsItem:
    title: str
    url: str
    source_id: str
    source_name: str
    category: str
    summary: str = ""
    metric: str = ""
    published_at: str = ""


@dataclass
class SourceResult:
    source_id: str
    source_name: str
    category: str
    ok: bool
    items: list[NewsItem]
    error: str = ""


def _clean_text(raw: str | None, max_len: int = MAX_SUMMARY_CHARS) -> str:
    if not raw:
        return ""
    text = html.unescape(str(raw))
    if "<" in text and ">" in text:
        text = BeautifulSoup(text, "html.parser").get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    # Avoid breaking markdown inline links or tables
    text = text.replace("|", "｜").replace("\r", " ").replace("\n", " ")
    if max_len > 0 and len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def _format_timestamp(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=BJ_TZ).strftime("%m-%d %H:%M")
        except (ValueError, OSError):
            return ""
    text = str(value).strip()
    if not text:
        return ""
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(BJ_TZ).strftime("%m-%d %H:%M")
    except Exception:
        pass
    try:
        iso = text.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(BJ_TZ).strftime("%m-%d %H:%M")
    except Exception:
        return text[:16]


def _get(url: str, *, headers: dict[str, str] | None = None, timeout: int = REQUEST_TIMEOUT) -> requests.Response:
    merged = dict(DEFAULT_HEADERS)
    if headers:
        merged.update(headers)
    resp = requests.get(url, headers=merged, timeout=timeout)
    resp.raise_for_status()
    return resp


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _parse_rss_xml(content: bytes, source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    items: list[NewsItem] = []

    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        # Fallback for mildly malformed feeds using html.parser
        soup = BeautifulSoup(content, "html.parser")
        entries = soup.find_all(["item", "entry"])[:limit]
        for entry in entries:
            title_tag = entry.find("title")
            link_tag = entry.find("link")
            url = ""
            if link_tag:
                url = link_tag.get("href") or link_tag.get_text(strip=True) or ""
            desc_tag = entry.find(["description", "summary", "content"])
            pub_tag = entry.find(["pubdate", "published", "updated"])
            title = _clean_text(title_tag.get_text(" ", strip=True) if title_tag else "", max_len=140)
            if not title or not url:
                continue
            items.append(
                NewsItem(
                    title=title,
                    url=url.strip(),
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=_clean_text(desc_tag.get_text(" ", strip=True) if desc_tag else ""),
                    published_at=_format_timestamp(pub_tag.get_text(strip=True) if pub_tag else ""),
                )
            )
        return items

    root_tag = _strip_ns(root.tag)
    if root_tag == "feed":
        # Atom feed
        for entry in root:
            if _strip_ns(entry.tag) != "entry":
                continue
            title = ""
            url = ""
            summary = ""
            published = ""
            for child in entry:
                cname = _strip_ns(child.tag)
                if cname == "title" and child.text:
                    title = child.text
                elif cname == "link":
                    href = child.attrib.get("href", "")
                    rel = child.attrib.get("rel", "alternate")
                    if href and (not url or rel == "alternate"):
                        url = href
                elif cname in ("summary", "content") and not summary and child.text:
                    summary = child.text
                elif cname in ("published", "updated") and not published and child.text:
                    published = child.text
            title_clean = _clean_text(title, max_len=140)
            if title_clean and url:
                items.append(
                    NewsItem(
                        title=title_clean,
                        url=url.strip(),
                        source_id=source["id"],
                        source_name=source["name"],
                        category=source["category"],
                        summary=_clean_text(summary),
                        published_at=_format_timestamp(published),
                    )
                )
            if len(items) >= limit:
                break
    else:
        # RSS 2.0 / RDF
        for elem in root.iter():
            if _strip_ns(elem.tag) != "item":
                continue
            title = ""
            url = ""
            summary = ""
            published = ""
            for child in elem:
                cname = _strip_ns(child.tag)
                if cname == "title" and child.text:
                    title = child.text
                elif cname == "link" and child.text and not url:
                    url = child.text
                elif cname == "guid" and not url and child.text and child.text.startswith("http"):
                    url = child.text
                elif cname in ("description", "encoded", "summary") and not summary and child.text:
                    summary = child.text
                elif cname in ("pubdate", "date", "published") and not published and child.text:
                    published = child.text
            title_clean = _clean_text(title, max_len=140)
            if title_clean and url:
                items.append(
                    NewsItem(
                        title=title_clean,
                        url=url.strip(),
                        source_id=source["id"],
                        source_name=source["name"],
                        category=source["category"],
                        summary=_clean_text(summary),
                        published_at=_format_timestamp(published),
                    )
                )
            if len(items) >= limit:
                break

    return items


def fetch_rss(source: dict[str, Any]) -> list[NewsItem]:
    resp = _get(source["url"])
    return _parse_rss_xml(resp.content, source)


def fetch_hn_algolia(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 18))
    url = f"https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit}"
    data = _get(url).json()
    items: list[NewsItem] = []
    for hit in data.get("hits", [])[:limit]:
        title = _clean_text(hit.get("title"), max_len=140)
        obj_id = hit.get("objectID", "")
        link = hit.get("url") or f"https://news.ycombinator.com/item?id={obj_id}"
        points = hit.get("points") or 0
        comments = hit.get("num_comments") or 0
        metric = f"▲{points} · 💬{comments}"
        if title:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=f"HN讨论: https://news.ycombinator.com/item?id={obj_id}" if hit.get("url") else "",
                    metric=metric,
                    published_at=_format_timestamp(hit.get("created_at")),
                )
            )
    return items


def fetch_github_trending(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 15))
    resp = _get("https://github.com/trending?since=daily")
    soup = BeautifulSoup(resp.text, "html.parser")
    items: list[NewsItem] = []
    for row in soup.select("article.Box-row")[:limit]:
        h2 = row.find("h2")
        if not h2 or not h2.find("a"):
            continue
        href = h2.find("a").get("href", "").strip()
        repo_name = re.sub(r"\s+", "", h2.get_text(" ", strip=True))
        desc_el = row.find("p")
        desc = _clean_text(desc_el.get_text(" ", strip=True) if desc_el else "")
        lang_el = row.find("span", attrs={"itemprop": "programmingLanguage"})
        lang = lang_el.get_text(strip=True) if lang_el else ""
        stars_today = ""
        for span in row.find_all("span"):
            txt = span.get_text(" ", strip=True)
            if "stars today" in txt.lower():
                stars_today = txt
                break
        metric_parts = [p for p in (lang, stars_today) if p]
        items.append(
            NewsItem(
                title=repo_name,
                url=urljoin("https://github.com", href),
                source_id=source["id"],
                source_name=source["name"],
                category=source["category"],
                summary=desc,
                metric=" · ".join(metric_parts),
            )
        )
    return items


def fetch_hf_papers(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    data = _get("https://huggingface.co/api/daily_papers").json()
    if not isinstance(data, list):
        return []
    # Sort by upvotes descending
    data_sorted = sorted(
        data,
        key=lambda x: int((x.get("paper") or {}).get("upvotes") or 0),
        reverse=True,
    )
    items: list[NewsItem] = []
    for row in data_sorted[:limit]:
        paper = row.get("paper") or {}
        paper_id = paper.get("id", "")
        title = _clean_text(paper.get("title") or row.get("title"), max_len=140)
        summary = _clean_text(paper.get("summary") or row.get("summary"))
        upvotes = paper.get("upvotes") or 0
        if title and paper_id:
            items.append(
                NewsItem(
                    title=title,
                    url=f"https://huggingface.co/papers/{paper_id}",
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=summary,
                    metric=f"🔥{upvotes} upvotes",
                    published_at=_format_timestamp(row.get("publishedAt") or paper.get("publishedAt")),
                )
            )
    return items


def fetch_lobsters(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    data = _get("https://lobste.rs/hottest.json").json()
    items: list[NewsItem] = []
    for row in data[:limit]:
        title = _clean_text(row.get("title"), max_len=140)
        link = row.get("url") or row.get("comments_url") or ""
        tags = ", ".join((row.get("tags") or [])[:3])
        metric = f"▲{row.get('score', 0)} · 💬{row.get('comment_count', 0)}"
        if title and link:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=f"标签: {tags}" if tags else "",
                    metric=metric,
                    published_at=_format_timestamp(row.get("created_at")),
                )
            )
    return items


def fetch_reddit(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 8))
    sub = source["subreddit"]
    # Try Atom RSS first, then JSON, then Google News RSS fallback for cloud IPs
    rss_url = f"https://www.reddit.com/r/{sub}/top/.rss?t=day&limit={limit}"
    try:
        resp = _get(rss_url, headers=REDDIT_HEADERS)
        parsed = _parse_rss_xml(resp.content, source)
        if parsed:
            return parsed[:limit]
    except Exception:
        pass

    json_url = f"https://old.reddit.com/r/{sub}/top.json?t=day&limit={limit}"
    try:
        data = _get(json_url, headers=REDDIT_HEADERS).json()
        items: list[NewsItem] = []
        for child in (data.get("data") or {}).get("children", [])[:limit]:
            post = child.get("data") or {}
            title = _clean_text(post.get("title"), max_len=140)
            permalink = post.get("permalink", "")
            link = f"https://www.reddit.com{permalink}" if permalink else (post.get("url") or "")
            metric = f"▲{post.get('score', 0)} · 💬{post.get('num_comments', 0)}"
            if title and link:
                items.append(
                    NewsItem(
                        title=title,
                        url=link,
                        source_id=source["id"],
                        source_name=source["name"],
                        category=source["category"],
                        summary=_clean_text(post.get("selftext")),
                        metric=metric,
                        published_at=_format_timestamp(post.get("created_utc")),
                    )
                )
        if items:
            return items
    except Exception:
        pass

    gnews_url = (
        f"https://news.google.com/rss/search?q=site:reddit.com/r/{sub}+when:2d"
        "&hl=en-US&gl=US&ceid=US:en"
    )
    resp = _get(gnews_url)
    return _parse_rss_xml(resp.content, source)[:limit]


def fetch_wallstreetcn_hot(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 12))
    url = "https://api-one-wscn.awtmt.com/apiv1/content/articles/hot?period=day"
    data = _get(url).json()
    raw_list = (data.get("data") or {}).get("day_items") or []
    items: list[NewsItem] = []
    for row in raw_list[:limit]:
        title = _clean_text(row.get("title"), max_len=140)
        uri = row.get("uri") or ""
        if title and uri:
            items.append(
                NewsItem(
                    title=title,
                    url=uri,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=_clean_text(row.get("content_short")),
                    metric=f"阅读 {row.get('pageviews')}" if row.get("pageviews") else "",
                    published_at=_format_timestamp(row.get("display_time")),
                )
            )
    return items


def fetch_wallstreetcn_news(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 12))
    url = (
        "https://api-one-wscn.awtmt.com/apiv1/content/information-flow"
        f"?channel=global-channel&accept=article&limit={limit}"
    )
    data = _get(url).json()
    raw_list = (data.get("data") or {}).get("items") or []
    items: list[NewsItem] = []
    for entry in raw_list:
        res = entry.get("resource") or {}
        title = _clean_text(res.get("title"), max_len=140)
        uri = res.get("uri") or ""
        if title and uri:
            items.append(
                NewsItem(
                    title=title,
                    url=uri,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=_clean_text(res.get("content_short")),
                    published_at=_format_timestamp(res.get("display_time")),
                )
            )
        if len(items) >= limit:
            break
    return items


def fetch_cls_telegraph(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 15))
    params = {"app": "CailianpressWeb", "os": "web", "rn": str(limit * 2), "sv": "7.7.5"}
    qs = "&".join(f"{k}={params[k]}" for k in sorted(params))
    sha = hashlib.sha1(qs.encode("utf-8")).hexdigest()
    sign = hashlib.md5(sha.encode("utf-8")).hexdigest()
    url = f"https://www.cls.cn/v1/roll/get_roll_list?{qs}&sign={sign}"
    data = _get(url, headers={"Referer": "https://www.cls.cn/telegraph"}).json()
    roll_data = (data.get("data") or {}).get("roll_data") or []
    # Prioritize level A/B (red/important) telegraphs first while keeping recency
    important = [r for r in roll_data if str(r.get("level", "")).upper() in ("A", "B")]
    others = [r for r in roll_data if str(r.get("level", "")).upper() not in ("A", "B")]
    ordered = (important + others)[:limit]
    items: list[NewsItem] = []
    for row in ordered:
        raw_title = row.get("title") or ""
        raw_content = row.get("content") or row.get("brief") or ""
        title = _clean_text(raw_title or raw_content[:60], max_len=120)
        summary = _clean_text(raw_content) if raw_title else ""
        item_id = row.get("id")
        link = row.get("shareurl") or (f"https://www.cls.cn/detail/{item_id}" if item_id else "https://www.cls.cn/telegraph")
        level = str(row.get("level", "")).upper()
        metric = "🔴加红要闻" if level in ("A", "B") else ""
        if title:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=summary,
                    metric=metric,
                    published_at=_format_timestamp(row.get("ctime")),
                )
            )
    return items


def fetch_thepaper_hot(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    url = "https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar"
    data = _get(url).json()
    hot_list = (data.get("data") or {}).get("hotNews") or []
    items: list[NewsItem] = []
    for row in hot_list[:limit]:
        title = _clean_text(row.get("name"), max_len=140)
        cont_id = row.get("contId")
        if title and cont_id:
            items.append(
                NewsItem(
                    title=title,
                    url=f"https://www.thepaper.cn/newsDetail_forward_{cont_id}",
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=_clean_text((row.get("nodeInfo") or {}).get("name", "")),
                    metric=f"互动 {row.get('interactionNum')}" if row.get("interactionNum") else "",
                    published_at=_format_timestamp(row.get("pubTimeLong")),
                )
            )
    return items


def fetch_zhihu_hot(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 15))
    url = f"https://www.zhihu.com/api/v3/feed/topstory/hot-list-web?limit={limit}&desktop=true"
    data = _get(url, headers={"Referer": "https://www.zhihu.com/hot"}).json()
    items: list[NewsItem] = []
    for row in (data.get("data") or [])[:limit]:
        target = row.get("target") or {}
        title = _clean_text((target.get("title_area") or {}).get("text") or target.get("title"), max_len=140)
        link = (target.get("link") or {}).get("url") or target.get("url") or ""
        excerpt = _clean_text((target.get("excerpt_area") or {}).get("text") or target.get("excerpt"))
        detail = _clean_text((target.get("metrics_area") or {}).get("text") or row.get("detail_text"), max_len=30)
        if title and link:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=excerpt,
                    metric=detail,
                )
            )
    return items


def fetch_v2ex_hot(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    data = _get("https://www.v2ex.com/api/topics/hot.json").json()
    items: list[NewsItem] = []
    for row in data[:limit]:
        title = _clean_text(row.get("title"), max_len=140)
        link = row.get("url") or ""
        node = (row.get("node") or {}).get("title") or ""
        replies = row.get("replies") or 0
        if title and link:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=_clean_text(row.get("content")),
                    metric=f"{node} · 💬{replies}" if node else f"💬{replies}",
                    published_at=_format_timestamp(row.get("created")),
                )
            )
    return items


def fetch_baidu_hot(source: dict[str, Any]) -> list[NewsItem]:
    limit = int(source.get("limit", 10))
    url = "https://top.baidu.com/api/board?platform=wise&tab=realtime"
    data = _get(url).json()
    cards = (data.get("data") or {}).get("cards") or []
    outer = (cards[0].get("content") if cards else []) or []
    # Baidu nests items inside cards[0].content[0].content
    if outer and isinstance(outer[0], dict) and isinstance(outer[0].get("content"), list):
        content = outer[0]["content"]
    else:
        content = outer
    items: list[NewsItem] = []
    for row in content:
        if row.get("isTop"):
            continue
        title = _clean_text(row.get("word") or row.get("query"), max_len=140)
        link = row.get("rawUrl") or row.get("url") or ""
        desc = _clean_text(row.get("desc"))
        hot_score = row.get("hotScore")
        if title and link:
            items.append(
                NewsItem(
                    title=title,
                    url=link,
                    source_id=source["id"],
                    source_name=source["name"],
                    category=source["category"],
                    summary=desc,
                    metric=f"热度 {hot_score}" if hot_score else "",
                )
            )
        if len(items) >= limit:
            break
    return items


FETCHER_REGISTRY = {
    "rss": fetch_rss,
    "hn_algolia": fetch_hn_algolia,
    "github_trending": fetch_github_trending,
    "hf_papers": fetch_hf_papers,
    "lobsters": fetch_lobsters,
    "reddit": fetch_reddit,
    "wallstreetcn_hot": fetch_wallstreetcn_hot,
    "wallstreetcn_news": fetch_wallstreetcn_news,
    "cls_telegraph": fetch_cls_telegraph,
    "thepaper_hot": fetch_thepaper_hot,
    "zhihu_hot": fetch_zhihu_hot,
    "v2ex_hot": fetch_v2ex_hot,
    "baidu_hot": fetch_baidu_hot,
}


def fetch_source(source: dict[str, Any]) -> SourceResult:
    source_id = source["id"]
    source_name = source["name"]
    category = source["category"]
    source_type = source["type"]
    fn = FETCHER_REGISTRY.get(source_type)
    if fn is None:
        return SourceResult(source_id, source_name, category, False, [], f"未知采集器类型: {source_type}")
    try:
        items = fn(source)
        if not items:
            return SourceResult(source_id, source_name, category, False, [], "接口返回为空")
        return SourceResult(source_id, source_name, category, True, items)
    except Exception as exc:
        err = f"{type(exc).__name__}: {str(exc)[:120]}"
        return SourceResult(source_id, source_name, category, False, [], err)

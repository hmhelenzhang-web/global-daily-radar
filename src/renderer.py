"""Render fetched items into Gemini-friendly Markdown and clean GitHub Pages HTML."""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import Any

from src.fetchers import NewsItem, SourceResult


def _item_tag(item: NewsItem, previously_seen: set[str]) -> str:
    return "🔥 持续" if item.url in previously_seen else "🆕 新增"


def render_markdown(
    *,
    now_bj: datetime,
    slot_label: str,
    categories: list[dict[str, Any]],
    results: list[SourceResult],
    previously_seen: set[str],
) -> str:
    ok_sources = [r for r in results if r.ok]
    failed_sources = [r for r in results if not r.ok]

    # Deduplicate identical URLs within the same run while preserving first occurrence
    seen_this_run: set[str] = set()
    by_category: dict[str, list[tuple[SourceResult, list[NewsItem]]]] = {c["id"]: [] for c in categories}
    total_items = 0
    new_items = 0

    for res in results:
        if not res.ok:
            continue
        unique_items: list[NewsItem] = []
        for item in res.items:
            key = item.url.strip()
            if not key or key in seen_this_run:
                continue
            seen_this_run.add(key)
            unique_items.append(item)
            total_items += 1
            if key not in previously_seen:
                new_items += 1
        if unique_items and res.category in by_category:
            by_category[res.category].append((res, unique_items))

    lines: list[str] = [
        f"# 全球全渠道每日热门原始情报（{now_bj.strftime('%Y-%m-%d')} · {slot_label}）",
        "",
        f"- **抓取时间（北京时间）**：`{now_bj.strftime('%Y-%m-%d %H:%M:%S')} (UTC+8)`",
        f"- **覆盖统计**：成功 **{len(ok_sources)}/{len(results)}** 个渠道，共收录 **{total_items}** 条（其中本次 `🆕 新增` **{new_items}** 条）",
        "- **用途说明**：本页为全自动抓取的原始热榜原料，专供 Gemini 定时任务读取、去重、翻译与深度解读。",
        "",
    ]

    if failed_sources:
        failed_names = "、".join(f"{r.source_name}（{r.error}）" for r in failed_sources)
        lines.append(f"> 本次跳过异常源（{len(failed_sources)} 个）：{failed_names}")
        lines.append("")

    lines.append("---")
    lines.append("")

    for cat in categories:
        cat_groups = by_category.get(cat["id"], [])
        if not cat_groups:
            continue
        lines.append(f"## {cat['title']}")
        lines.append("")
        for res, items in cat_groups:
            lines.append(f"### {res.source_name}（{len(items)} 条）")
            lines.append("")
            for item in items:
                tag = _item_tag(item, previously_seen)
                meta_parts = [p for p in (item.metric, item.published_at) if p]
                meta_str = f" `{' | '.join(meta_parts)}`" if meta_parts else ""
                summary_str = f" — {item.summary}" if item.summary else ""
                lines.append(f"- [{tag}] **[{item.title}]({item.url})**{meta_str}{summary_str}")
            lines.append("")

    lines.append("---")
    lines.append(
        f"*Generated automatically by Global Daily Radar at {now_bj.strftime('%Y-%m-%d %H:%M:%S')} Asia/Shanghai.*"
    )
    return "\n".join(lines) + "\n"


def render_html(
    *,
    now_bj: datetime,
    slot_label: str,
    categories: list[dict[str, Any]],
    results: list[SourceResult],
    previously_seen: set[str],
    archive_files: list[str],
) -> str:
    ok_sources = [r for r in results if r.ok]
    failed_sources = [r for r in results if not r.ok]

    seen_this_run: set[str] = set()
    by_category: dict[str, list[tuple[SourceResult, list[NewsItem]]]] = {c["id"]: [] for c in categories}
    total_items = 0
    new_items = 0

    for res in results:
        if not res.ok:
            continue
        unique_items: list[NewsItem] = []
        for item in res.items:
            key = item.url.strip()
            if not key or key in seen_this_run:
                continue
            seen_this_run.add(key)
            unique_items.append(item)
            total_items += 1
            if key not in previously_seen:
                new_items += 1
        if unique_items and res.category in by_category:
            by_category[res.category].append((res, unique_items))

    sections_html: list[str] = []
    for cat in categories:
        cat_groups = by_category.get(cat["id"], [])
        if not cat_groups:
            continue
        cards: list[str] = []
        for res, items in cat_groups:
            li_parts: list[str] = []
            for item in items:
                is_new = item.url not in previously_seen
                badge = '<span class="badge new">NEW</span>' if is_new else '<span class="badge hot">HOT</span>'
                meta_parts = [html.escape(p) for p in (item.metric, item.published_at) if p]
                meta_html = f'<span class="meta">{" · ".join(meta_parts)}</span>' if meta_parts else ""
                summary_html = f'<div class="summary">{html.escape(item.summary)}</div>' if item.summary else ""
                li_parts.append(
                    f'<li>{badge} <a href="{html.escape(item.url)}" target="_blank" rel="noopener">'
                    f'{html.escape(item.title)}</a> {meta_html}{summary_html}</li>'
                )
            cards.append(
                f'<div class="card"><h3>{html.escape(res.source_name)} '
                f'<span class="count">{len(items)}</span></h3><ul>{"".join(li_parts)}</ul></div>'
            )
        sections_html.append(
            f'<section><h2>{html.escape(cat["title"])}</h2>'
            f'<p class="cat-desc">{html.escape(cat.get("description", ""))}</p>'
            f'<div class="grid">{"".join(cards)}</div></section>'
        )

    failed_html = ""
    if failed_sources:
        failed_list = " · ".join(html.escape(r.source_name) for r in failed_sources)
        failed_html = f'<div class="warn">本次跳过异常源（{len(failed_sources)} 个）：{failed_list}</div>'

    archive_links = " · ".join(
        f'<a href="archive/{html.escape(name)}">{html.escape(name.replace(".md", ""))}</a>'
        for name in archive_files[:14]
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>全球全渠道每日热榜 · {now_bj.strftime('%Y-%m-%d')} {html.escape(slot_label)}</title>
  <style>
    :root {{
      --bg: #0f172a; --card: #1e293b; --text: #e2e8f0; --muted: #94a3b8;
      --border: #334155; --accent: #38bdf8; --new: #10b981; --hot: #f59e0b;
    }}
    @media (prefers-color-scheme: light) {{
      :root {{
        --bg: #f8fafc; --card: #ffffff; --text: #0f172a; --muted: #64748b;
        --border: #e2e8f0; --accent: #0284c7; --new: #059669; --hot: #d97706;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px 16px 48px; background: var(--bg); color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      line-height: 1.55;
    }}
    .wrap {{ max-width: 1280px; margin: 0 auto; }}
    header {{ border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 24px; }}
    h1 {{ margin: 0 0 8px; font-size: 24px; }}
    .sub {{ color: var(--muted); font-size: 14px; display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }}
    .sub a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
    .warn {{ background: rgba(245,158,11,0.12); border: 1px solid rgba(245,158,11,0.35); padding: 10px 14px; border-radius: 8px; margin-bottom: 20px; font-size: 13px; color: var(--hot); }}
    h2 {{ margin: 28px 0 4px; font-size: 19px; }}
    .cat-desc {{ margin: 0 0 14px; color: var(--muted); font-size: 13px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
    .card h3 {{ margin: 0 0 12px; font-size: 15px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
    .count {{ font-size: 12px; color: var(--muted); font-weight: 500; }}
    ul {{ list-style: none; padding: 0; margin: 0; }}
    li {{ padding: 7px 0; border-bottom: 1px dashed var(--border); font-size: 13.5px; }}
    li:last-child {{ border-bottom: none; }}
    li a {{ color: var(--text); text-decoration: none; font-weight: 500; }}
    li a:hover {{ color: var(--accent); text-decoration: underline; }}
    .badge {{ display: inline-block; font-size: 10px; font-weight: 700; padding: 1px 5px; border-radius: 4px; vertical-align: middle; margin-right: 4px; }}
    .badge.new {{ background: rgba(16,185,129,0.16); color: var(--new); }}
    .badge.hot {{ background: rgba(245,158,11,0.16); color: var(--hot); }}
    .meta {{ color: var(--muted); font-size: 12px; margin-left: 4px; }}
    .summary {{ color: var(--muted); font-size: 12.5px; margin-top: 3px; }}
    footer {{ margin-top: 36px; padding-top: 16px; border-top: 1px solid var(--border); font-size: 13px; color: var(--muted); }}
    footer a {{ color: var(--accent); text-decoration: none; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>全球全渠道每日热门原始情报（{now_bj.strftime('%Y-%m-%d')} · {html.escape(slot_label)}）</h1>
      <div class="sub">
        <span>更新时间：{now_bj.strftime('%Y-%m-%d %H:%M:%S')} (北京时间)</span>
        <span>渠道：{len(ok_sources)}/{len(results)} 成功</span>
        <span>收录：{total_items} 条（新增 {new_items} 条）</span>
        <a href="latest.md">📄 打开纯文本 Markdown 版（Gemini 读取源）</a>
      </div>
    </header>
    {failed_html}
    {"".join(sections_html)}
    <footer>
      <div>最近归档：{archive_links or '暂无'}</div>
    </footer>
  </div>
</body>
</html>
"""


def prune_old_archives(archive_dir: Path, keep_days: int = 30) -> None:
    if not archive_dir.exists():
        return
    files = sorted(archive_dir.glob("*.md"), reverse=True)
    # 2 runs per day => keep keep_days * 2 files
    max_files = max(keep_days * 2, 10)
    for old_file in files[max_files:]:
        try:
            old_file.unlink()
        except OSError:
            pass

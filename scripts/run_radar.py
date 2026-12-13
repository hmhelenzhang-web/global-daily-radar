"""Main entrypoint for Global Daily Radar."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.fetchers import BJ_TZ, SourceResult, fetch_source
from src.renderer import prune_old_archives, render_html, render_markdown

STATE_FILE = ROOT / "state" / "seen_urls.json"
CONFIG_FILE = ROOT / "config" / "sources.json"
DOCS_DIR = ROOT / "docs"
ARCHIVE_DIR = DOCS_DIR / "archive"


def _load_seen_urls(now_bj: datetime, keep_days: int = 3) -> dict[str, str]:
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
    except Exception:
        return {}
    cutoff = (now_bj - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    return {url: day for url, day in data.items() if isinstance(day, str) and day >= cutoff}


def _save_seen_urls(seen_map: dict[str, str]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(seen_map, ensure_ascii=False, indent=2), encoding="utf-8")


def _detect_slot(now_bj: datetime, forced_slot: str | None) -> tuple[str, str]:
    if forced_slot == "am":
        return "am", "早报班次"
    if forced_slot == "pm":
        return "pm", "晚报班次"
    return ("am", "早报班次") if now_bj.hour < 14 else ("pm", "晚报班次")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch global & Chinese hot feeds into docs/latest.md")
    parser.add_argument("--slot", choices=["am", "pm"], default=None, help="Override am/pm slot label")
    parser.add_argument("--workers", type=int, default=10, help="Concurrent fetch worker count")
    args = parser.parse_args()

    now_bj = datetime.now(BJ_TZ)
    slot_code, slot_label = _detect_slot(now_bj, args.slot)

    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    categories = cfg["categories"]
    sources = [s for s in cfg["sources"] if s.get("enabled", True)]

    print(f"[{now_bj.strftime('%Y-%m-%d %H:%M:%S')} CST] 开始抓取 {len(sources)} 个渠道（{slot_label}）...")

    results_by_id: dict[str, SourceResult] = {}
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        future_map = {pool.submit(fetch_source, src): src["id"] for src in sources}
        for future in as_completed(future_map):
            res = future.result()
            results_by_id[res.source_id] = res
            status = f"OK ({len(res.items)}条)" if res.ok else f"SKIP ({res.error})"
            print(f"  - {res.source_name}: {status}")

    ordered_results = [results_by_id[src["id"]] for src in sources]
    ok_count = sum(1 for r in ordered_results if r.ok)
    if ok_count == 0:
        print("错误：全部渠道均抓取失败，保留上次 docs/latest.md 不覆盖。")
        return 1

    prev_seen_map = _load_seen_urls(now_bj)
    prev_seen_set = set(prev_seen_map.keys())

    md_text = render_markdown(
        now_bj=now_bj,
        slot_label=slot_label,
        categories=categories,
        results=ordered_results,
        previously_seen=prev_seen_set,
    )

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    archive_name = f"{now_bj.strftime('%Y-%m-%d')}_{slot_code}.md"
    (DOCS_DIR / "latest.md").write_text(md_text, encoding="utf-8")
    (ARCHIVE_DIR / archive_name).write_text(md_text, encoding="utf-8")
    prune_old_archives(ARCHIVE_DIR, keep_days=30)

    archive_files = sorted([p.name for p in ARCHIVE_DIR.glob("*.md")], reverse=True)
    html_text = render_html(
        now_bj=now_bj,
        slot_label=slot_label,
        categories=categories,
        results=ordered_results,
        previously_seen=prev_seen_set,
        archive_files=archive_files,
    )
    (DOCS_DIR / "index.html").write_text(html_text, encoding="utf-8")

    # Update seen URLs state for next slot freshness tagging
    today_str = now_bj.strftime("%Y-%m-%d")
    for res in ordered_results:
        for item in res.items:
            prev_seen_map[item.url.strip()] = today_str
    _save_seen_urls(prev_seen_map)

    print(
        f"完成！成功 {ok_count}/{len(ordered_results)} 个渠道，"
        f"已写入 {DOCS_DIR / 'latest.md'} 与 {DOCS_DIR / 'index.html'}。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

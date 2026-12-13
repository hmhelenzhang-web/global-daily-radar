# AI修改记录

## 2026-12-13 · 初始化「Global Daily Radar」全球全渠道每日热门情报雷达

- **需求背景**：构建独立于本地量化双系统的个人全球热门信息采集底座，通过免费 GitHub Actions 在海外云端早晚自动抓取全球与国内高价值平台热榜，生成固定 Markdown/HTML 页面，供 Gemini Windows 桌面端通过定时操作自动读取、翻译与深度解读（0 本地代理、0 外部 AI API 成本、完全隔离反重力额度）。
- **新增文件与核心函数**：
  - `config/sources.json`：配置 5 大维度共 34 个全球与国内高价值免费信源。
  - `src/fetchers.py`：实现 `fetch_rss`（零第三方 RSS 依赖，内置 XML/BeautifulSoup 容错解析）、`fetch_hn_algolia`、`fetch_github_trending`、`fetch_hf_papers`、`fetch_lobsters`、`fetch_reddit`、`fetch_wallstreetcn_hot`、`fetch_wallstreetcn_news`、`fetch_cls_telegraph`、`fetch_thepaper_hot`、`fetch_zhihu_hot`、`fetch_v2ex_hot`、`fetch_baidu_hot` 与单源容错调度 `fetch_source`。
  - `src/renderer.py`：实现 `render_markdown`、`render_html`、`prune_old_archives`（含跨班次 `🆕 新增`/`🔥 持续` 标记与 30 天归档自动清理）。
  - `scripts/run_radar.py`：并发调度入口、状态文件 `state/seen_urls.json` 维护与零全盘崩溃保护。
  - `.github/workflows/daily_radar.yml`：北京时间 07:30 / 19:30 自动运行及手动触发工作流。
  - `README.md`：3 分钟 GitHub 部署指南、Gemini 专属 Gem 提示词与早晚定时任务模板。
- **关联影响检查**：全部新建于独立目录 `E:\global-daily-radar`，未触碰 `E:\陈股神量化系统` 任何文件。
- **验证方法与结果**：
  1. 运行 `python tests/test_parsers.py`：全部 RSS/Atom、海外解析器与渲染器单测通过（`ALL PARSER & RENDERER TESTS PASSED!`）。
  2. 本地实测运行 `python scripts/run_radar.py`：首轮定位并根治了华尔街见闻 API 域名迁移（切至 `api-one-wscn.awtmt.com`）、财联社 `get_roll_list` 签名、知乎免鉴权热榜口（`hot-list-web`）、百度热搜双层 `content` 嵌套、36氪/Reddit 兜底与钛媒体替代虎嗅超时；修复后复测 **34/34 个全球与国内渠道全部抓取成功**，耗时约 12 秒，正常产出 `docs/latest.md`、`docs/index.html` 与 `docs/archive/`。
- **未完成事项**：需用户在 GitHub 新建仓库并推送本目录、开启 GitHub Pages 与 Actions 写权限，并在 Gemini Windows 桌面端按 `README.md` 粘贴 Gem 指令与早晚定时任务。

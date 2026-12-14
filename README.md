# Global Daily Radar · 全球全渠道每日热门情报雷达

这是一个**零本地 VPN、零外部 AI API 费用、零干扰本机电脑**的全自动信息抓取底座：

1. **云端免费抓榜（GitHub Actions）**：每天北京时间 **06:17 + 07:07（早报双保险）** 与 **18:17 + 19:07（晚报双保险）** 在海外免费云端错峰并发抓取全球与国内 **34 个高价值渠道**（提前覆盖 GitHub 队列延迟与 Gemini 后台预热窗口），自动标出 `🆕 新增` 与 `🔥 持续`，并生成：
   * `docs/latest.md`（纯文本 Markdown，专供 Gemini 读取）
   * `docs/index.html`（简洁深浅自适应网页，方便直接浏览）
   * `docs/archive/YYYY-MM-DD_{am,pm}.md`（保留最近 30 天历史归档）
2. **Gemini Windows 桌面端自动整理（100% 吃 Gemini 独立会员额度）**：每天 **08:00** 与 **20:00** 自动读取你的 GitHub Pages 网址（或通过 `@GitHub` 读取仓库），完成跨平台去重、打分降噪、全文中文翻译与深度认知解读，早上/晚上按 `Alt + Space` 打开 Gemini Windows 桌面端直接看、不懂随时追问。

---

## 第一步：3 分钟上传到 GitHub 并开启自动运行

### 1. 创建 GitHub 仓库并推送代码
1. 登录 GitHub，点击右上角 **`+` → `New repository`**：
   * Repository name 填：`global-daily-radar`
   * 权限建议选 **`Public`（公开）**（仓库里只有公开新闻标题和链接，不含任何个人隐私；公开仓库可免费启用 GitHub Pages，Gemini 读固定网址最快最稳）。
   * 不要勾选 README / `.gitignore`，直接点 **`Create repository`**。
2. 在本目录（`E:\global-daily-radar`）打开终端，执行以下命令推送（把 `<你的GitHub用户名>` 换成你自己的用户名）：
   ```powershell
   git init
   git branch -M main
   git add .
   git commit -m "init: global daily radar"
   git remote add origin https://github.com/<你的GitHub用户名>/global-daily-radar.git
   git push -u origin main
   ```

### 2. 开启 GitHub Pages（获取给 Gemini 读取的固定网址）
1. 进入你的仓库页面 → 点顶部 **`Settings`** → 左侧点 **`Pages`**。
2. 在 **Build and deployment** 下：
   * **Source** 选 `Deploy from a branch`
   * **Branch** 选 `main`，右侧目录选 **`/docs`**，点 **`Save`**。
3. 等待 1～2 分钟刷新，你会得到两个固定网址：
   * **给 Gemini 读取的纯文本网址**：`https://<你的GitHub用户名>.github.io/global-daily-radar/latest.md`
   * **自己浏览器直接看的网页**：`https://<你的GitHub用户名>.github.io/global-daily-radar/`

### 3. 开启 Actions 写权限并手动试跑一次
1. 在仓库页面点 **`Settings` → `Actions` → `General`** → 拉到底部 **Workflow permissions**，确认勾选了 **`Read and write permissions`** 并保存。
2. 点顶部 **`Actions`** → 左侧选 **`Global Daily Radar`** → 点右侧 **`Run workflow`** 手动触发一次。
3. 约 30～60 秒变绿后，打开 `https://<你的GitHub用户名>.github.io/global-daily-radar/latest.md`，确认能看到刚刚抓回来的全球 + 国内热榜！

---

## 第二步：2 分钟在 Gemini 桌面端建立专属 Skill（原 Gem，私人全球主编）

打开 **Gemini Windows 桌面端**（或 `gemini.google.com`），点左侧 **`更多（More）` → `自定义（Customize）` → `Skills`**，新建技能并启用（Active）：

* **名称**：`全球情报主编`
* **指令（直接整段复制粘贴）**：

```markdown
你是我的私人“全球全渠道情报主编”。你的唯一目标是帮我从庞杂的全球与中文热榜原料中，剔除噪音，提炼出真正能开阔眼界、提升认知、把握趋势的高价值信息。

每次我给你提供原始热榜内容（或网址）时，请严格按以下工作流执行：

### 1. 筛选与降噪铁律
- **跨平台去重**：同一个事件如果在 BBC、Reuters、Reddit、知乎、华尔街见闻同时出现，合并为 1 条，标注“跨平台热点”。
- **坚决剔除垃圾信息**：娱乐八卦、明星绯闻、纯粹口水吵架、软文广告、无实质内容的标题党全部过滤掉。
- **优先保留高价值信号**：技术/AI 突破、高星开源工具、宏观经济与政策拐点、重大商业与产业链变化、颠覆常识的深度观点或高赞社区讨论。
- **标新优先**：输入原料中带有 `[🆕 新增]` 的优先解读；如果是 `[🔥 持续]` 但影响极大或有新进展也保留，但不要重复啰嗦旧闻。

### 2. 输出结构（全部使用自然、有深度的中文大白话）
先在最顶部给出：
- **【今日 3 分钟全局脉搏】**：用 3～5 句话概括今天全球科技、商业宏观和中文世界最核心的 2～3 条主线。

然后精选 **15～20 条**最值得看的内容，按以下 5 大板块分组呈现（每个板块 3～5 条，宁缺毋滥）：
1. **🤖 全球 AI 与前沿科技（含爆款开源/论文/新品）**
2. **🌍 全球宏观、商业与地缘格局**
3. **💬 海外高质量社区热议（HN / Reddit / Lobsters 真实声音）**
4. **📈 国内财经与产业重点**
5. **🧠 国内科技、工具与认知焦点**

每条严格按以下 4 行格式输出：
- **标题（译成精准中文）** `来源平台`
  - **发生了什么**：用 2 句话讲清核心事实（如有关键数据请保留）。
  - **为什么重要 / 底层逻辑**：用大白话点透这件事背后的趋势、技术意义、商业逻辑或对普通人的认知启发。
  - **原文**：附上原始链接。

最后在底部附一个：
- **【今日最值得深挖的 2 个思考题】**：基于今天的新闻，提 2 个能启发我延伸思考或追问的问题（方便我直接回复你展开聊）。
```

---

## 第三步：1 分钟配置早晚 2 次定时自动推送（Scheduled Actions）

确保在 Gemini 设置中已开启 **“Gemini 应用活动记录”**，然后直接在 Gemini 对话框里依次发送下面 2 条消息，即可创建早晚自动简报（把 `<你的GitHub用户名>` 换成你自己的）：

### 1. 早报定时任务（每天早上 08:00）
```text
请创建一个每天早上 8:00（北京时间）执行的定时任务：
使用 @全球情报主编 读取这个网页里的最新全部内容：https://<你的GitHub用户名>.github.io/global-daily-radar/latest.md
重要防旧闻规则：先核对网页顶部的【抓取时间（北京时间）】是否为今天早上的早报班次；如果抓取日期不是今天（例如仍停留在昨天），请在顶部醒目提示“⚠️ GitHub 数据源尚未刷新，以下为实时联网补搜结果”，并改用你自带的联网搜索抓取过去 24 小时全球科技/AI/商业宏观与国内重要新闻。
正常读到今日早报原料时，请按 @全球情报主编 标准输出《今日全球早报》。
```

### 2. 晚报定时任务（每天晚上 20:00）
```text
请创建一个每天晚上 20:00（北京时间）执行的定时任务：
使用 @全球情报主编 读取这个网页里的最新全部内容：https://<你的GitHub用户名>.github.io/global-daily-radar/latest.md
重要防旧闻规则：先核对网页顶部的【抓取时间（北京时间）】是否为今天傍晚的晚报班次；如果尚未更新到今晚班次，请在顶部提示“⚠️ GitHub 晚报源尚未刷新，以下为实时联网补搜结果”，并改用联网搜索补充今日白天全球与国内最新动态。
正常读到今晚原料时，重点关注 [🆕 新增] 条目，按 @全球情报主编 标准输出《今日全球晚报》。
```

> **备选（如果你把仓库设为 Private 私有库）**：
> 在 Gemini 设置 → **Connected Apps（关联应用）** 中连接你的 GitHub 账号，然后把上面提示词里的网址读取那一句改成：
> `请通过 @GitHub 读取我仓库 <你的GitHub用户名>/global-daily-radar 中的 docs/latest.md 最新内容...`

---

## 第四步：如何随时增删信息渠道？

所有渠道都集中在 [`config/sources.json`](config/sources.json)：
* **关闭某个不喜欢的源**：把对应项的 `"enabled": true` 改成 `false`。
* **新增任意带 RSS 的网站/博客/播客**：在 `"sources"` 数组里复制一段 `"type": "rss"` 的配置，填入名称、`category`、RSS 地址和条数 `limit` 即可，下次早晚自动生效。

---

## 目录结构

```text
global-daily-radar/
├── .github/workflows/daily_radar.yml  # 早 07:30 / 晚 19:30 云端自动抓取与发布
├── config/sources.json                # 34 个全球 + 国内高价值信源配置
├── src/fetchers.py                    # 多源并发抓取器（内置单源超时与容错隔离）
├── src/renderer.py                    # 去重标新 + 生成 Markdown / HTML / 30天归档
├── scripts/run_radar.py               # 主入口脚本
├── docs/                              # GitHub Pages 发布目录（latest.md / index.html / archive/）
└── state/seen_urls.json               # 近 3 天已见链接记录（用于标记 🆕新增 / 🔥持续）
```

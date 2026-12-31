# MacroBiodiv 设计文档

> 本文档沉淀站点的设计决策与实现规范。**凡改动视觉样式、页面结构、交互、数据模型、
> 抓取管线或 LLM 行为，必须同步更新本文档相应小节，并检查 usage.md（维护者手册）与
> README.md（用户向简介）是否需要跟着改。**
> 使用/部署说明见 [usage.md](usage.md)；本文只讲「设计是什么、为什么这么设计」。

## 1. 总体架构

```
fetch_doi.py ──► llm.py ──► admin.py ──► build_site.py ──► site/（纯静态）
   DOI抓取      LLM中文化    本地管理后台      站点生成          │
   Crossref/OpenAlex          127.0.0.1:5201              git push + scp
                                                            ▼
                                            nginx（macrobiodiv.zbhgis.com）
```

- 纯 Python 标准库（urllib / http.server / json），零第三方依赖、零数据库、零服务端运行时
- `meta/papers.json` 是唯一数据源；`site/` 为构建产物（gitignore，可随时重建）
- 样式与交互框架移植自 GeoSciPlot（同作者的图库站），共享其 token 与组件语言

## 2. 视觉体系

### 2.1 色彩 token（明暗双主题，见 style.css `:root`）

> 2026-12-26「工具风统一」：全站视觉收口到主站工具页（mystation `frontend/public/tools/assets/tool.css`）的深暖橙设计语言——近黑墨底、暖白字、遥感橙单一强调色；旧 GitHub 蓝（#0d1117 / #58a6ff）已全部退役。GeoSciPlot 同步。

| token | 暗色 | 亮色 | 用途 |
|---|---|---|---|
| `--bg` | #07080a | #f6f3ec | 页面底色（顶部叠一层 `--glow` 遥感橙柔光，`no-repeat` 防长页拼缝） |
| `--card` / `--card2` | rgba(255,255,255,.035) / .065 | #fffdf8 / #f1ece2 | 卡片底 / 次级底（控件、下拉、占位） |
| `--text` / `--dim` / `--faint` | #f4f1e9 / 暖白 56% / 34% | #1b1916 / #5d574e / #8a8276 | 正文三级 |
| `--line` / `--line2` | 白 10% / 20% | #e5dfd3 / #d0c8b8 | 发丝线 / 控件描边 |
| `--accent`（同 `--red`） | #df5235 | #c9482e | **遥感橙**：链接、选中态、强调、主按钮 |
| `--accent-soft` | rgba(223,82,53,.12) | rgba(201,72,46,.10) | 橙淡底（hover / active 背景） |
| `--glow` | rgba(223,82,53,.10) | rgba(201,72,46,.07) | 页顶柔光 |
| `--ph-bg` / `--fab-bg` | 白 4% / rgba(13,14,17,.78) | #ece6db / rgba(255,253,248,.88) | 封面占位 / 悬浮按钮底 |
| `--sans` / `--mono` | `'Helvetica Neue',Arial,'Noto Sans SC','PingFang SC','Microsoft YaHei',sans-serif` / `'IBM Plex Mono','SFMono-Regular',Consolas,'Courier New',monospace` | 同左 | 正文与外链字体 / 等宽数据字段（`--mono` 替换了旧的 ui-monospace 栈） |

- 暗色为默认主题；手动切换记 `localStorage("mbd-theme")`；`<meta name="theme-color">` 随主题更新为 `#07080a` / `#f6f3ec`（papers.js `themeColorMeta`）
- 橙色实底控件（选中 chips / 排序段 / 分页当前页）文字统一 `var(--bg)` 深色字，保证对比度
- 统计页与渲染色板（`stats.js` `PAL`）统一暖色：`#df5235 / #6fa98a / #a48ac2 / #e0a458 / #c98a9b / #7f9aa8`（亮色 `#c9482e / #3b7d5c / #7553a0 / #a8661f / #9a4c61 / #426b7d`）
- 绿不再作为强调色使用；详情页「渲染颜色」圆点里的蓝/绿/紫/橘是给文章正文配色用的功能色，不在此列

### 2.2 字体与布局

- 正文 `var(--sans)`，数据字段 `var(--mono)`；全局 `html{background:var(--bg);scrollbar-gutter:stable}`，body 背景为 `radial-gradient(ellipse 1100px 460px at 50% 0, var(--glow), transparent 72%) no-repeat, var(--bg)`（**必须 no-repeat**：默认 repeat 会在长页约 540px 处出现横向拼缝，2026-12-26 修复）
- **字号体系**（全部 font-size 走变量，禁止散落 px）：
  `--fs-xs:11.5px`（辅助小字：角标/徽章/页脚）· `--fs-sm:13px`（控件：按钮/输入框/chips）·
  `--fs-md:14px`（正文次级：列表/元信息）· `--fs-base:15px`（正文基准 body）·
  `--fs-h2:22px`（页面级标题）；**放大档** `html[data-fs=lg]` 只覆盖变量（13/14.5/16/17/24），
  布局零改动。**菜单栏 .mnav 与大标题 clamp 为固定框架，保持 px 不参与调节**；
  FAB「A」按钮切换（标准/放大两档），偏好存 localStorage `mbd-fs`，head 内联脚本渲染前置位防闪烁
- **形状分层（2026-12-26 工具风）**：①「控件」统一 **9px 圆角矩形**（按钮/输入框/select/日期/搜索壳），高 38px、`--fs-sm`——取代旧的胶囊体系；②「容器」**14px 圆角**（工具条筛选卡、文献卡片、统计卡、下拉面板）；徽章为 10.5px 小圆角标签。控件行 `align-items:center`；表单控件不继承 body 字体，每个 button/input/select 显式写 `var(--mono)` 或 `var(--sans)` + 字号
- **容器 1320px 居中（宽屏）**（2026-12-26 二次调整：初版 920 窄栏后按用户要求放宽；旧版 1180px）；页面左右 padding 24px；**桌面端右内边距 74px** 给右侧悬浮队列让位（641–1470px 生效，宽屏下 1320 容器 + 74px 留白仍不会与右侧队列相撞；≤640px 队列转横排贴底）
- 滚动条（同主站）：`html{scrollbar-gutter:stable}`；Firefox 走 `@supports not selector(::-webkit-scrollbar)` 隔离的 `scrollbar-width:thin`；WebKit 10px track 透明、thumb 透明边 3px 内缩成 4px 细条
- 断点：≤1470px（且 >640px）内容区右侧留出 74px 队列位；首页瀑布流 4 列（≥1200px）→ 3 列（≤1199px）→ 2 列（≤760px）→ 1 列（≤430px），列距 18px / 12px
- **次级路由版式**：搜索 / 统计 / RSS 订阅 / 每周速递列表 / 关于本站与首页同一套 `header.site`（kicker `MACROBIODIV · XX` + `.spage-title` clamp(26,4.4vw,38) + `.lede` 15px）和同一 1320px `.wrap`；每周速递**文章页**仍是独立三栏阅读版式（左文章导航 + 760 正文 + 右 TOC，顶栏 920 居中），未改骨架

### 2.3 右侧悬浮按钮队列

**38×38 圆角 10px 方形按钮**（2026-12-26 由 42px 正圆改方角，与工具页按钮同语言）· `--fab-bg` 半透明底 + `--line` 描边 · hover 变橙描边 + 橙字。
明暗主题图标 = 主站 24px 同款 SVG（太阳 / 月牙），随主题切换。
顺序固定：全站搜索 / 返回 Home / GitHub / 明暗主题 / 字号 A / 回到顶部。
≤640px：队列改为底部居中横排（`.fab` 贴底），页面底部留出安全间距；打开移动菜单/弹层时不遮挡主要内容。

### 2.4 顶部菜单栏（`.mnav`，2026-12-26 改为面包屑顶栏）

**非吸顶**细栏（对齐主站工具页 `.t-nav`）：`position:static`，无毛玻璃、无底边；内栏 `max-width:1320px`，`padding:20px 24px 0`，高约 36px，13px 字号；`html` 滚动时自然滚走，把首屏高度让给内容。

- 左：**面包屑** `浩瀚地学 / 工具箱 / MacroBiodiv`——前两段是外链（`https://www.zbhgis.com/`、`https://www.zbhgis.com/tools`），`/` 为 `--faint` 分隔，当前站名用 `--text`、字重 600 不加链接；旧 logo 图与站名 brand 行去掉（首页大标题自身已带 logo）
- 右：本站分区文字链接（13px、`--dim`，hover 变 `--text`，当前分区 `data-active` + `aria-current` 变遥感橙）：**RSS 订阅 / 每周速递 / 全站统计 / 关于本站**，最右侧统一放 **更多 ▾**（2026-12-26 新增，与主站「更多」同语言：hover / 键盘聚焦 / 点击三种方式展开，点击外部或 Esc 收起；下拉为 `--bg` 实底 + `--line2` 描边 + 10px 圆角 + 深投影，项含 14px faint 图标，固定三项：**浩瀚地学 / 文章 / 工具**（与主站「更多」同款图标语言，不含兄弟站入口）；触屏点击由内联脚本切 `data-open`）；14px 前置图标不带
- ≤640px：左侧只留当前站名「MacroBiodiv」，右侧 30px 方形汉堡（`details/summary`，hover/open 橙描边）；下拉面板 `--bg` 实底 + `--line` 描边 + 12px 圆角，列出四个分区 → 分隔线 → 「浩瀚地学 / 文章 / 工具」（与桌面「更多」同一组外链；GeoSciPlot 站同步为同三项）
- 历史：2026-10 曾是 sticky 毛玻璃 + logo 站名 + 带图标导航 + 更多▾；2026-12-26 工具风统一收口为上述面包屑细栏

### 2.5 设计与动效层（2026-12-27 新增）

全站动效由独立的 `assets_src/motion.js` 承载（`page_shell` 在 `papers.js` 之后 `defer` 引入），CSS 追加在 `style.css` 末尾「子站设计与动效层」段，不改动既有布局与 DOM 结构：

- **滚动进度线**：顶部 2px 遥感橙进度条（`--fx-p` / `--fx-v`），滚动时更新；越过页头后给 `header.site` 加 `fx-scrolled` 投影
- **页头视觉**：发丝网格叠加 + 指针柔光（`--fx-mx` / `--fx-my`）+ 巨型描边字标 `MACROBIODIV` 水印；kicker 小圆点呼吸橙、标题 logo 轻浮、页头元素入场
- **期刊索引走马灯**：仅首页，在页头与筛选卡之间输出 `.fx-ticker`（`build_site.py` 的 `fx_ticker` 取 `journal_counter.most_common(8)` 两组合一，`aria-hidden` 无缝滚动，右缘渐隐）
- **滚动揭示**：`.toolbar` / `.wk-quicknav` / `.wk-group` / `.wk-line` / `.st-tile` / `.st-card` / `.st-filter` / `.rscp > .rscp-sec` / `.about-wrap > *` / `.pbody .sec` / `.pbody .a-end` / `.pbody .pager` / `.wk-main article > *:not(.wk-h1)` / `.pgbar` / `footer.site` 进入视口后加 `.fx-in`；首页卡片按 `--fx-i` 交错进场
- **卡片与控件 hover**：文献卡抬升、封面 1.045 轻推、标题转橙；统计/周报卡、FAB、返回顶部微动效；文献详情标题入场与封面轻推
- **页脚水印**：页脚追加巨型描边 `MACROBIODIV` 水印
- **无障碍**：`prefers-reduced-motion: reduce` 时进度线不渲染、全部动画/过渡/揭示关闭（早退并直接显示内容）
- 维护：`motion.js` 为纯原生 JS、零依赖；`scripts/build_site.py` 增 `fx_ticker` 与 `motion.js` 引入，修改后重跑构建即可

## 3. 页面设计

### 3.1 首页 `/`

- Header：logo + 大标题 → gh-note（「文献数据存储于 GitHub，访问需具备 GitHub 访问能力
  （点此查看仓库）」，整条为指向仓库的链接；2026-12-26 起为安静的小圆角胶囊，不再是蓝色告示框）→ lede（2026-10 移除其后原 meta-row 统计行
  「N 篇 · 标签 · 期刊 · 年份 · 点击卡片查看详情」，GSP 同步删除——与筛选区/分页条信息重复），页头前有 `kicker` 小标 `TOOLS · MACROBIODIV`（11px mono，与主站工具页一致）
- **筛选区（2026-12-26 工具风）**：工具条与筛选项合成**一张 14px 圆角卡**（搜索壳 + 每页 + 筛选▾ + 重置筛选项在顶行；搜索/下拉/日期高 38px、9px 圆角；chips 改药丸，选中为橙描边 + 淡橙底、橙字）；
- 筛选维度四行：**标签 / 期刊 / 类型 chips（多选模型）** + **时间区间**（时间 = online 发表
  日期）+ 排序（发表 新→旧【默认】、旧→新、**随机**——2026-10 由「被引 多→少」改来：
  站点不再携带被引数；**随机键 = hash(文献id + 会话种子)**，种子存 sessionStorage
  `mbd-rseed`：同一会话内详情页返回 / 刷新 / 翻页 / 筛选都不重排，点「随机」换新
  种子重洗，新开会话才是全新顺序。此前 Math.random 每次加载全新键，从详情页返回
  Home 随机顺序全变（2026-10-05 实际踩坑，GSP 路由 + 会话种子同修））；
  **类型行**（2026-10-13 新增）：按卡片徽章同口径 `display_type`（article_type 优先、
  Crossref 类型映射回落）统计分组成 chips，papers-data.js 的 `pt` 字段直接过滤；
  URL 参数 `?type=A|B` 可分享，STATE_PRESTATE 同步预置
  **排序胶囊首帧预置**（2026-10-11）：静态 HTML 把「新到旧」写死为按下态，papers.js
  加载后才按「URL ?sort= > localStorage 偏好」纠正，慢网下可见一瞬间默认态再跳变
  （?sort=rand 分享链接实测）——`STATE_PRESTATE` 内联脚本紧跟 sortseg 输出、解析期
  同步执行，按同一优先级预置 `aria-pressed` 消除闪烁；不写 localStorage，
  「URL 排序仅本次生效」语义不变（GSP 同款同修）。/search/ 全新着陆（无 ?q=）
  自动聚焦输入框（`preventScroll`，带查询恢复不抢焦点；浏览器原生 `autofocus`
  在部分内嵌环境不生效，由 papers.js 显式聚焦）。首页搜索框多词按 AND 分词
  （2026-11-01 与 /search/ 对齐：此前整串 indexOf，多词查询在首页静默零结果；单词不变），同日扩展为**全部筛选控件**：
  面板折叠（`mbd-filters`，按钮同步「筛选 ▾」；**窄屏 ≤640 无既有偏好时默认收起**
   ——期刊名长，竖排 chips 会把首张卡片推到两屏外；用户开合一次即写入偏好，
   桌面端不受影响。触控目标统一提级（chips ≥33px、周报翻页 `.wk-btn` ≥35px——
   注意媒体规则须排在基础规则之后，同优先级后者胜）；卡片补 `:active` 按下反馈
   （触屏无 hover，亮边框 + 6% accent 混底）；gh-note 横幅移动端收紧
   （13px 字号 / margin 12px，省 ~20px 首屏高度）；输入控件移动端 16px——
   iOS 对 <16px 输入框聚焦自动放大整页，属经典移动端反模式）、搜索词与日期区间回填输入框、
  tag/journal chips 多选按 URL 值预置——静态默认态与 JS 纠正态之间不再有任何
  可见跳变（卡片网格本身的重排为静态首屏设计的固有行为，不在消除之列）；
  **搜索页同享预置**（2026-10-11）：`STATE_PRESTATE` 同时注入 `/search/`，
  `?q=` 在首帧前回填 `#spage-q`（该页输入框 id 与首页不同）
- **chips 多选语义（正向选择，2026-10-14 与 RSS 配置页统一、GSP 同步）**：默认
  **全不选**（构建期 `aria-pressed="false"`）= 不筛选（state[key]=null）；点击某枚
  = **选中**（accent 实底，旧版「剔除划掉」语义已废）；选中值之间 **OR**（任一命中
  即显示）；行尾固定两枚虚线胶囊「全选」（全亮 = 等同不过滤，链接/URL 自动省略
  参数）「反选」（翻转）；计数徽标 `<i class="n">` 为 chip 内 mini 胶囊（`--line` 底、
  `min-width:22px` 定宽、`tabular-nums`）。状态矩阵：未选中=灰描边；选中=accent
  实底 + `--bg` 字；hover=accent-soft 预选。**旧分享链接天然兼容**——URL 参数
  （`?tag=A|B`）新旧语义同为「显示这些」；重置 = 全部写回 pressed=false。
  chips 的 `aria-pressed` 是唯一状态真源；筛选摘要显示选中值列表（≤3 全列，
  更多取前 3 + 计数）。**标签行在 tags 数据为空时整行不输出**（管理员在后台
  补录 tags 后自动出现）——期刊/类型同理走同一组件
- 文献卡片（`.card`，GeoSciPlot 瀑布流同源语言）：**封面通栏顶图**（自然宽高比不裁切，
  底色作加载占位；**有 `cover_thumb` 时优先引用图床缩略外链**（`ct`/`data-full` 静态与
  JS 渲染一致），**`img` 带 width/height 预留位 + `.c-covbox::before`「加载中」呼吸层**——
  加载前按缩略图真实比例撑出占位区零抖动，图片画出来后自然盖住；加载失败先回退原图
  外链再降级；无封面或全部失败时换成期刊缩写占位块
  `.c-ph`（连 c-covbox 一起替换，撤掉加载层）——jsdelivr 多源降级耗尽后由
  `__coverPlaceholder` 兜底，不留破图，版式不塌；**`cover_src("")` 返回空串**
  （2026-11-03 补：此前空 cover 拼出 `assets/?v=…` 死链，JS 渲染的卡片每个
  无封面条目必 404 一次才落到占位块——静态首屏本有 `elif cov:` 守卫不受影响）；
  说明区 `.c-cap` = 徽章行（文章类型 + 期刊）+ 主标题（**中文优先**，悬停显示另一语言
  原题，3 行截断）
- 瀑布流 **CSS multi-columns**：**4 列**（1320 宽屏下每列约 300px）、列距 18px；≤1199px 3 列、≤760px 2 列（列距 12px）、≤430px 1 列（2026-12-26 宽屏二期由 3 列恢复 4 列）；
  `break-inside:avoid` 防卡片跨列截断；卡片 14px 圆角、描边 `--line`；hover 仅边框变橙（2026-12-26 起；此前蓝，无阴影）；
  **首屏 30 张由 Python 静态输出**（爬虫/AI 引擎友好），翻页与筛选由 JS 重渲染，两者输出必须完全一致（构建期 `sort_items` 与 JS `cmp` 同序；封面字段 `cv` 构建期写死带 `?v=`，静态与 JS 渲染同源）
- 分页 20/30/50；页码窗口随视口收窄；**页码窗口规则三处统一**（2026-10-11）：首页/搜索
  （papers.js `paintNums`）、周报列表（静态只渲染第 1 页窗口 + `paintWkNums` 切页重建，
  事件委托在 `#wk-pgbar` 上不受重建影响）、管理后台 `renderPager`——均为
  「首尾 + 当前 ±2 + `…` 省略」，全罗列会随月份/文献量线性溢出换行；
  筛选/排序状态可记 localStorage（`mbd-per/mbd-sort2/mbd-filters`）；URL 参数 `?q=&tag=A|B|C&journal=A|B&from=&to=&sort=&page=` 可分享（`encodeURIComponent`，
  多值 `|` 分隔，**旧单值链接天然兼容**；全部选中时该参数无意义，分享链接按选中集还原）。
  **GSP 同款双向路由（2026-10-05 起）**：render 末尾 `syncUrl()` 把全部状态 replaceState
  进 URL（不新增历史）并镜像到 sessionStorage `mbd-back`，URL 变化时也回读
  （含 `page`）——返回 / 刷新 / 分享都停在离开时的筛选、排序与页码；
  详情页「返回全部」按 `mbd-back` 跳回（直链打开保持 `../` 兜底）

### 3.2 详情页 `/{id}/`（公众号推文式分节阅读，2026-10 对齐「浩瀚地学」文献精选排版）

排版语言移植自公众号「浩瀚地学」文献精选推文（`mp.weixin.qq.com` 实测规格），
色值仍走本站 token：**正文窄栏 677px 居中**（`.pbody`）· 标题块**居中** + accent **通栏底线**
· 节标题 = accent **5px 左竖线** + 18px 加粗（无底线）· 信息区为**「字段名：值」同行字段行**
· 摘要 15px/1.8 **左对齐** · 图表图片撑栏无圆角带**淡蓝光晕**（rgba(133,161,201,.5) 0 0 5px）

```
返回全部（左上，窄栏外）
┄ 窄栏 677px ┄
标题块 .p-head（居中，底部强调色通栏线 —— 颜色随渲染样式切换，见 §3.4）
  徽章行（期刊 · 年份 · 类型 · 行尾渲染颜色切换圆点×5）
  大标题（中文优先）→ 另一语言原题（副行）→ 作者（**最多两行**，papers.js 检测溢出后
          折叠为「展开全部 N 位作者 / 收起作者」；两行内或无 JS 完整展示）
1. 信息   字段行（字段名：值 同行）：DOI / 期刊（+缩写）/ 类型 / 发表（online 标注）
          / 卷期页 / 收录 / 被浏览 / 关键词 / 标签（可跳转 pills）
          —— DOI、类型、卷期页、关键词、标签有值才输出该行（无标签曾渲染
          「标签：—」孤行，2026-10-13 修）
          （出版商 / 被引不展示：cited_by 仅随抓取入库存档，管理端与站点均不展示
          —— papers-data.js 不含 cited 字段，排序用随机替代）
2. 摘要   中文摘要为主阅读区（15px / 1.8 行高 / 左对齐）
          英文原文摘要收合折叠；无中文时英文直接作为主阅读区
          备注（accent 左边线强调块）
3. 图表   封面图（可选字段，仅在有图时出现，编号顺延；图片撑栏 + 淡蓝光晕）
3/4. 引用 GB/T 7714 引用条（mono 卡片）+ 「复制引用」「复制 BibTeX」
          （data-copy 通用复制机制）+ BibTeX 折叠查看
· END ·
上一篇 / 下一篇（等宽卡片，中文标题 + 期刊·年份）
```

- **图片灯箱**（2026-10-13 接入，同源移植 GeoSciPlot 的
  `assets_src/image-lightbox.js`（编译自 `lib/image-lightbox.ts`，零依赖）——
  两站保持镜像，GSP 更新后可直接覆盖同步）：源文件随 assets 拷贝循环自动入
  `site/assets/`；**挂载方式 = GSP 同款 body 级接管**：`page_shell` 尾部一行
  `attachImageLightbox(document.body, {exclude: ".mnav-brand img"})`（菜单栏
  brand logo 排除），脚本经 `extra_assets` 仅注入文献详情页（封面 `figure.p-cover`
  参与）与周报文章页（正文 `.wk-content` 图表图参与），其余页面不加载该脚本、
  `window.ImageLightbox` 未定义由 if 守卫安全跳过 —— 首页 / 搜索 / 周报列表的
  卡片封面都在链接内，模块默认不劫持（维持跳转，`data-lightbox="on"` 可强制、
  `data-no-lightbox` 反向排除）；点击图片放大、同容器多图切换（箭头 / 方向键 /
  触摸滑动）、滚轮以光标为锚点缩放、双击 / 双指捏合、拖拽平移、Esc / 点空白
  关闭、相邻图预加载、背景滚动锁定（带滚动条补偿）；`data-lightbox-src` 指定
  灯箱内加载的高清版；样式运行时自动注入、类名 `lbx-` 前缀，不污染站点样式
  （配色可经 `--lbx-backdrop / --lbx-accent / --lbx-fg` 覆盖，默认值即本站
  暗色 token）
- **文章 TOC**（2026-10 新增，拷自 mystation：数据层 `md-shared.ts` 的 slugify /
  extractTOC + 组件 BlogTOC 改写为原生 JS → `assets_src/article-toc.js`，样式类
  v3-side-hd / v3-side-link / v3-toc-link / v3-noscrollbar / toc-fab 拷入 style.css，
  CSS 变量已映射本站 token）：详情页节标题原本无 id —— JS 用 slugify+去重现补
  （`1-信息` 这类锚点）；当前小节高亮走 IntersectionObserver（rootMargin
  `-80px 0px -66% 0px`，标题进入视口上部 1/3 点亮），点击平滑滚动 + pushState 更新 hash。
  分端行为：周报文章页桌面端沿用服务端渲染的 `.wk-toc` 侧栏（组件只做增强，active 态
  同步点亮），<1280px 出 FAB（≤640px 抬到 bottom:62px 避让底部横排 .fab 工具排）+
  全高右抽屉；文献详情页 ≥1280px 出 fixed 右侧栏（right:70px 避让竖排 .fab），
  <1280px 同款 FAB + 抽屉；配套给 `.sec-h` 补 `scroll-margin-top:80px`
  （修锚点跳转被吸顶导航遮挡，也让高亮观察带能命中）。仅这两种文章页注入

### 3.2.1 分享与收录（SEO / GEO）

全部 head 元素集中在 `page_shell()` 一处输出（所有页面共用），按页面差异传参：
`keywords`（meta keywords）、`og_article`（article:* 语义）、`og_image_alt`。

- 页面输出 Open Graph 标签（og:title/description/type/url/site_name/**locale=zh_CN**）：
  详情页与周报文章页 `og:type=article`，配置 `site_url` 后自动生成，聊天工具分享出卡片；
  **详情页有封面时附 `og:image`（绝对 URL）+ `og:image:alt`**，分享卡片带封面；
  **无封面页 og:image 用站点 logo 兜底**（2026-10-11，`{base}/assets/logo.png?v=`）——
  首页/搜索/统计/关于/无封面文献的分享卡片不再空成灰底块，twitter 卡随之升为
  `summary_large_image`
- **`og:type=article` 的配套语义**（2026-10-10）：`article:published_time` /
  `article:section`（期刊名或「每周速递」）/ `article:tag`（关键词+标签，至多 8 个）——
  声明了 article 类型却不给 article:* 是半成品，分享端与 AI 引擎都读这几个
- **Twitter Card**（2026-10-10）：`twitter:card`（有图 `summary_large_image`，无图 `summary`）
  + title/description/image，**值全部从 OG 派生**，不引入第二套数据源
- **theme-color 双条**（2026-10-10）：深 `#0d1117` / 浅 `#ffffff` 与 `:root` token 同值，
  按 `prefers-color-scheme` 分条声明，移动端浏览器地址条不再固定深色；
  另补 `apple-touch-icon`（复用 favicon.png）
- **canonical 全页输出**（2026-10）：`page_shell` 在配置了 `site_url` 时为每页输出
  `<link rel="canonical">`（与 og:url 同值）——多入口/带参数访问时搜索引擎只认这一份
- **详情页 title / description 中文优先**（2026-10-10 修正）：此前两者都用 Crossref
  英文原题，而卡片、H1、llms.txt 全是中文优先——权重最高的 title 对中文查询零命中。
  现统一为 `中文题名 · 期刊缩写`；description 为 `中文题名｜期刊 年：摘要节选`，
  摘要节选优先落在句末（110 字窗口内找 `。`/`. `，超长首句则加「…」明示截断），
  **不带 DOI**（整条要控制在 og:description 的 200 字裁剪线内，否则尾巴被砍更难看）。
  英文原题仍在 H1 副行、JSON-LD `name` 与正文出现，英文检索由页面正文命中
- **meta keywords**（2026-10-10）：详情页取 关键词+标签 前 10 个，周报页给站点主题词
  （Google 侧无权重，中文引擎与站内搜索解析仍会用，成本两行）
- 详情页内嵌 Schema.org **ScholarlyArticle JSON-LD**（2026-10-10 大幅补全，字段全部来自
  papers.json 已有值，无值即不输出、不编造）：
  - `name` 英文原题 + `headline` 同值（兼容只读 headline 的引擎）+ **`alternateName` 中文译名**
  - **`description` = 中文摘要（无中文时英文摘要）**——这是答案引擎最常整段引用的字段，此前缺失
  - **`url` 指本页 canonical**（此前误写 `https://doi.org/{doi}`，等于告诉引擎"这篇文献住在别处"）；
    DOI 改走 `identifier`（`PropertyValue` + `propertyID: doi`）与 `sameAs`
  - `isPartOf` 由裸字符串升级为 `Periodical`（含 `issn`）；`publisher` 升级为 `Organization`
  - 补 `genre`（article_type）/ `volume` / `pagination`（pages）；`inLanguage` 保持 `"en"`
    ——它描述的是**原论文**的语言，页面自身语言由 `<html lang="zh-CN">` 表达
  - **不加 `dateModified`**：库里没有逐条"最后修订时间"，用 `added` 冒充会断言错误事实
- 首页内嵌 **WebSite JSON-LD**（2026-10，`name` + `alternateName` 中英双名），
  2026-10-10 补 **`SearchAction`**（`urlTemplate = {base}/search/?q={search_term_string}`，
  站点确有全文检索页）
- **周报文章页结构化数据**（2026-10-10 新增）：39 期内容最厚却一个 JSON-LD 都没有——
  现输出 `BlogPosting`（headline/description/datePublished/url/author/publisher/image/
  articleSection/keywords），title 补 ` · MacroBiodiv` 站点名后缀（长标题被 SERP 截断后
  仍认得出出处）
- **图片 alt 携带题名**（2026-10-10）：卡片 `alt="《题名》封面图"`、详情页
  `alt="《题名》文章图表 / 图形摘要"`（截 40 字防超长中文标题）——此前全是「封面图」，
  图片检索与无障碍拿不到任何信息
- 构建时生成 **robots.txt + sitemap.xml** 与 RSS 双 feed（见下方「RSS 双源订阅」），
  同样依赖 `site_url` 配置：
  - robots.txt 含 **AI 爬虫白名单**（与主站 zbhgis.com robots.ts 同一份 UA 清单），
    2026-10-10 补 **中文搜索引擎**（Baiduspider / 360Spider / YisouSpider）与
    Omgilibot / YouBot / Diffbot / Bytedance；**Sogou 不列**——其 UA 名含空格，不符合
    RFC 9309 的 UA-name 字符集（写了会被忽略），通配 `*` 已允许其抓取
  - sitemap 的 **lastmod 用真实日期**：文献页=收录日 `added`、首页=最新收录日、
    搜索/统计/周报页=构建日——不用构建时间冒充全站更新（引擎会学会忽略该字段）；
    **2026-10-10 补 `changefreq` + `priority`**：首页 weekly/1.0、文献页 monthly/0.8、
    周报列表 weekly/0.8、周报文章 yearly/0.7（一经发布不再变动）、统计 monthly/0.5、
    搜索 monthly/0.4、关于 yearly/0.3
  - **不加 hreflang**：站点没有英文页面变体，自指声明只是噪声
  - **`/search/` 与 `/statistics/` 的收录策略本轮保持现状**（可索引且在 sitemap 中，
    尽管正文由 JS 渲染）——2026-10-10 明确决定不动
- **atom.xml 补全**（2026-10-10）：feed 级 `rel="alternate"`（指首页）+ `rel="self"`
  （指自身）+ feed 级 `author`；entry 补 `rel="alternate"` 的 type/href、`published`、
  `category`（期刊名，无期刊则不输出）；日期时区教训链：先硬写 `Z`（把中文语境的日期
  谎称成 UTC 早 8 小时）→ 改标 `+08:00` 的整点时间戳 → **改纯日期（2026-10-14，现状）**
- **RSS 双源订阅**（2026-10-14 重构口径，构建期生成 Atom）：**atom.xml = 文献更新**
  （最近 3 期周报对应的卡片，跨期 DOI 去重、期新→旧、期内按 md 顺序，category 补
  display_type 体裁；无周报索引时兜底 added 最新 10 篇）+
  **weekly.xml = 每周速递更新**（最近 3 期、每期 1 条 entry，content type="html" =
  期简介 + 文献清单「中文标题 — 摘要首句」，published/updated 用周区间日期）。
  **published 与 updated 都用论文 online 发表日**（缺则回落收录日）——Zotero 的
  「日期」字段读 updated 而非 published（2026-10-14 实证），两个都给 online 日
  才能让阅读器显示用户期望的日期。**两个 feed 的全部日期均为纯日期**（`2026-03-25`，
  feed 级 updated 同）：带时区的整点时间戳（`T00:00:00+08:00`）会被 Zotero 换算成
  本地时刻显示成「2026-03-25 16:00:00」（同日实证），RFC 3339 date-only 各阅读器
  均只显示日期；动态 feed（backend）同规则。
  **guid 按订阅变体命名空间化**（2026-10-14）：Zotero 对 feed 条目按 guid **全局**
  去重（跨订阅源）——三个订阅（静态 atom.xml、j=NC 动态、t=Review 动态）曾共用
  `urn:doi:{doi}`，同一篇先被谁收录其他订阅就静默丢条目（实证：静态源缺的恰是
  t=Review 先收走的三篇 Review；nginx 日志见 Zotero 刷新全程 200 拿到完整内容，
  排除服务端）。现静态源 `urn:mbd:atom:{doi}`、动态源 `urn:mbd:{过滤参数 md5
  签名}:{doi}`（签名含 j/t/lang、不含 n——改条数不该全量重推），同一订阅 guid
  稳定不重复推送、跨订阅互不冲突。代价：方案切换一次，老订阅会整批重灌一遍
  （旧 guid 条目残留在 Zotero 可手动清理）。
  **口径收敛到最近 3 期**是刻意设计：首次订阅时阅读器会把 feed 现有条目整批拉走，
  只放近 3 期把首订噪音压到最小（初版 1 期、同日扩为 3 期）；条目滚出 feed 后
  已订阅用户的阅读器仍保留（按 guid 去重——文献 `urn:mbd:*:{doi}` / 周报永久 URL），
  网站归档始终是完整入口。**文献源面向 Zotero 等文献管理器补全元数据**（2026-10-14）：
  DC/PRISM 命名空间（Nature/Science 官方 feed 同款惯例）——`dc:source` +
  `prism:publicationName` 期刊名（Zotero「出版物」字段读 dc:source，此前只放
  category 管理器读不到）、`prism:volume/number/pageRange` 卷期页（有值才输出）。
  文字/译文修改不会触发推送（id 与日期字段均稳定，见「重传自愈」约定）。
  自动发现链接双份（`page_shell` head：`atom.xml` 文献更新 + `weekly.xml`
  每周速递更新，title 区分），llms.txt 索引行同步双源；页脚 RSS 链接曾加即撤
  （2026-10-14，首页已有显眼入口，页脚重复）——**首页订阅入口**：header 右上角
  accent 实底胶囊「订阅 RSS」按钮（全站唯一实底 CTA，刻意显眼；≤760px 转流式
  右对齐，≤640px（与菜单栏汉堡同断点）收紧为仅图标的圆胶囊，不与 clamp 大标题
  抢宽度）→ `<dialog>` 原生弹窗（showModal 自带遮罩/Esc/焦点圈；两行订阅源
  各带「复制」按钮，复用 papers.js 的 data-copy 通用机制；遮罩点击用几何判定
  关闭 —— ::backdrop 的点击 target 归属跨浏览器不一致，坐标落在 dialog 矩形
  外即关），点 × / Esc / 遮罩均可关闭
- **RSS 定制订阅 v3**（2026-10-14，动态版——用户裁定架构）：菜单栏新增「RSS 订阅」
  （每周速递/全站统计/**RSS 订阅**/关于本站/更多▾，汉堡面板同步）→ `/rss/` 静态
  配置页：期刊 chips、体裁 chips（**正向多选**「选中=订阅」，与首页筛选的全选剔除
  相反，故用页面内联脚本不用 papers.js 的 chips 机制）+ 标题语言（中/英）+
  条数（10/20/30/50），实时拼动态链接（data-copy 复制）；页底保留两个预设源。
  **feed 生成 = 服务器动态层**：构建期生成 `assets/feed-pool.json`（items 带
  预计算 dt 体裁，~875KB，随发布整体上传——同步零新增步骤），mystation backend
  新增 `/api/v1/mbd/feed.atom`（读池 mtime 缓存 → 过滤 → 拼 Atom，元数据与静态
  源同构），nginx `location = /rss/feed.atom` 反代（conf 副本 deploy/，改后需
  scp + reload）。首页右上角 RSS 按钮/弹窗已删（入口统一到菜单栏）
- **页面内 atom 自动发现链接**（2026-10-10）：`<link rel="alternate" type="application/atom+xml">`
  ——feed 早就在生成，但没有任何页面引用它，等于不可发现
- **llms.txt / llms-full.txt（GEO，2026-10-10 分两层）**，遵循 llms.txt 规范"索引小文件 +
  全文大文件"的分工：
  - `llms.txt`（索引，~48KB）：定位引言（含篇数/期数/最近更新日期）+ **栏目**（首页/搜索/
    周报/统计/关于/**Atom**）+ **主题标签**（按篇数 Top 12，链到 `/?tag=`）+ 全量题录
    （中文标题 + 链接 + 期刊年份 + DOI）+ **每周速递 39 期清单**（日期 + 摘要节选）
    + 指向 llms-full.txt 的说明
  - `llms-full.txt`（全文，~870KB）：每篇一段固定字段序（中文题名 / 链接 / 英文题名 /
    出处含卷期页 / 在线发表 / DOI 双写法 / 体裁 / **全部作者** / 关键词 / **中文摘要** /
    **英文原文摘要**），摘要**不截断**——这一层的全部意义就是让引擎拿到可引用原文；
    文末附 39 期周报正文（每期截 4000 字）。文件头声明"中文摘要为 AI 辅助翻译，
    引用请以 DOI 原文为准"，把可核验性写给引擎
- **404.html**：构建产出带 `noindex` 的 404 页；nginx 侧 `try_files` 末段用
  `=404`（`deploy/nginx-macrobiodiv.conf` 已同步）——旧写法兜底 `/index.html` 会把所有坏链
  变成 200 首页（软 404），引擎会索引一堆内容相同的 URL

### 3.3 全站搜索 `/search/`

- 无检索后端：在 `papers-data.js` 全量元数据 + `weekly-data.js` 周报全文上做客户端匹配，
  多词空格分隔 = AND（两份来源分别命中、分组展示）
- 检索域（`se`，构建期算好）：id / DOI / 标题(中英) / 作者 / 期刊 / 年月 / 收录日 / 备注 / 出版商 / 类型 / 关键词 / 标签 / **摘要全文(中英)**
- **每周速递检索**（2026-10 新增）：`build_weekly` 产出 `site/assets/weekly-data.js`
  （u 路径 / t 标题 / d 日期 / s 摘要行 / w 字数 / x = `parse_md` 的 plain 全文，
  **截 30000 字符**防无限增长，`<`→`\u003c` 防 `</script>` 截断；仅 /search/ 页经
  `page_shell` 的 `extra_assets` 注入，其他页面零开销）；计数行双口径
  「N 篇文献 · N 期周报」，周报结果行 = 期标题（高亮）+ 日期·收录摘要·字数 + 正文
  命中片段（`wkSnip` 在正文自身内定位首个命中词、前后各取 50/90 字符、`<mark>` 高亮、
  2 行截断），置于「每周速递」分组标题下
- 结果行：主标题（中文优先，命中高亮）+ 元信息行（作者·期刊·年份·DOI·英文原题，可高亮）；`?q=` 可分享

### 3.3.1 全站统计 `/statistics/`（2026-10 新增）

- 数据层 `build_stats_data` → `site/assets/stats-data.js`（window.MBD_STATS）：只带统计所需的
  **英文原文与分面字段**（t 英文原题 / ab 英文摘要 / kw 关键词 / j 期刊 / at 体裁 / y 年份 /
  po 发表日期）—— 中文翻译字段、作者、每周速递一律不进数据；`<`→`\u003c` 防 script 截断；
  仅 /statistics/ 页经 `extra_assets` 注入（stats-data.js + stats.js）
- **访客向数据面板**（2026-10 重设计；此前为筛选+六张纯 CSS 条形卡的管理口径版）：
  页面流 = **hero 总览四 tile**（收录文献/来源期刊/研究关键词，数字滚动 count-up 700ms
  ease-out，reduced-motion 直落；「文献被浏览」来自统计服务）→ **访问量 Top 5** →
  筛选行 → 图表网格 → 末尾「去全站搜索 / 回首页」CTA 行
- **hero / 访问量榜为全量口径**，不随筛选重算：一次 fetch `/api/v1/stats/views?prefix=/macrobiodiv/`
  同时喂 hero「文献被浏览」累计与访问量榜（正则 `/^\/macrobiodiv\/[^/]+\/$/` 只留文献卡片页，
  **每周速递两段路径被排除**）；访问量榜排序 = 浏览数降序、**同数随机**（`Math.random()` 键），
  行内淡色底条 `--w` = 浏览量占比，No.1 实心章 / 2·3 描边章（`.top/.pod`），副行显示期刊·年份；
  localhost / 无统计服务时 hero 显示「—」、访问量榜显示本地预览提示，不发起请求
- **筛选 → 实时重算**（简化版即席查询：全站数据打底，不做 URL 分享与下钻）：
  期刊下拉 / 类型下拉 / **时间区间（两个原生 `type=date` 输入，按 online 发表日期
  年月日比较）** / 重置；筛选行与首页 fgroup 同语言（mono 小标签分组 + 胶囊控件 +
  描边重置，2026-10-05 重设计——此前重置按钮无样式掉浏览器默认外观、年份是
  number 输入）；**月精度的发表日期（YYYY-MM，Crossref 只给到月）按整月区间
  [月初, 月底] 与筛选区间取重叠匹配**（首页日期筛选同口径）；选项来自全量数据；
  过滤 → 聚合 → 图表重渲染，全部客户端完成；命中 0 时隐藏图表网格并出空态
- 图表网格（两栏 grid，≤860px 单栏；`.st-wide` 通栏卡）：
  ① **Online 发表动态**（通栏）：按文献 **online 发表日期**（`po` = `published` 字段；
  注意 `published_online` 在数据里是布尔标注而非日期）逐日累计的 **SVG 面积图**
  （accent 渐变填充），JS 按容器实测像素构建（文字不变形），resize 防抖 180ms 重绘；
  仅真实发表日出点，hover 显示「MM-DD · 累计 N 篇（+K）」（绝对定位 tip，
  getBoundingClientRect 定位）；x 轴刻度首/尾/中三档，端点优先 + 索引去重 +
  中点 44px 间距门槛（跨度 ≤1 天不叠字）
  ② **文章类型构成**：**SVG 环形图**（`r=15.9155` → 周长恰 100，dasharray 直接用百分比；
  中心合计「N 篇 · M 类」），段与图例**双向联动高亮**（互斥 off/加粗 big）；
  图例百分数**最大余数法**（2026-11-01：逐项四舍五入合计 99/101 读感不自洽，扇区
  几何本就用精确百分比无漂移）；
  **画前 5 类 + 其余合并为「其他」扇区**（2026-10-05 起）——调色板 6 色，
  此前 topN=6 直接截断，第 7 类起的文献不进扇区也不进中心合计，
  出现「hero 103 vs 环形图 102」的口径分裂（实测踩过）；中心 M 类 = 真实类目数
  ③ **期刊 Top 10**：CSS 条形（细轨 + 进场 `stgrow` 生长动画，innerHTML 重建即触发；
  reduced-motion 关闭）
  ④ **研究热词**（通栏 tab 卡）：关键词 / 标题·摘要 两枚胶囊 tab 切换两张词云
  （均随筛选重渲染，tab 仅显隐；**`.st-cloud[hidden]` 需显式 display:none** ——
  作者 display:flex 会压过 UA 的 hidden 隐藏，实测踩过）
  **词云 v2 螺旋布局**（2026-10-04 重做，替代 flex 流式排布）：定高 300px 相对容器
  （≤480px 240px），词沿**阿基米德螺旋**外溢 —— 半径按容器实测宽高归一（宽卡铺满
  不留大空白），**DOM 实测 offsetWidth/Height 包围盒**精确碰撞（PAD 3px，放不下
  缩 15% 重试，兜底左上角）；字号按频次**对数**映射 11–34px（Top 32，窄屏 16 词）；
  颜色按名次分档（头 2 词 accent 蓝 → 绿 → 紫 → 橙 → 长尾 `--faint` 灰阶），
  中后段长词（i≥8 且 i%6=4 且宽>2.2 倍高）**竖排** rotate(-90°)（碰撞盒换轴）；
  布局**完全确定性**（不用 Math.random，主题切换/筛选重绘形状不跳变）；
  入场逐词淡入（stwin 45ms 级联，reduced-motion 关闭），hover 光晕 + 全亮；
  hidden 卡 display:none 无法测量 —— 渲染前临时 `visibility:hidden + display:block`
  展开、完成后复原（`unhideBox`）
  ~~年度发文分布、作者 Top 10 已按 2026-10-04 要求移除~~
  （高频词 = 小写化 → `[^a-z]+` 切词 → 停用词表剪除 → 长度 ≥3）
- **分类调色板**（环形图/图例/hero 顶条共用，`PAL` 6 组暗亮双值，站点 token 同源）：
  #58a6ff/#0969da · #3fb950/#1a7f37 · #a371f7/#8250df · #f0883e/#bc4c00 · #db61a2/#a2306e ·
  #39c5cf/#0a7c84；SVG 颜色构建时写死，**监听 `documentElement` 的 data-theme
  MutationObserver 整页重绘**（主题切换后图表换色）
- 导航「全站统计」占位链接改为真实 `/statistics/`（`is_stats` 按 path 标 active），sitemap 收录

### 3.4 每周速递 `/weekly/`（2026-10 新增，布局移植 mystation 博客）

内容源 `content/weekly/*.md`（front matter：title/date/categoryTags/subCategoryTags，
**date 是补录日期，仅作标题缺期号区间时的兜底，不参与展示**——见下方口径；
正文 `# 文献N` → `## 1.信息/2.摘要/3.图表`，图片为 jsdelivr CDN 外链）。md 经
`scripts/render_md.py`（**标准库迷你渲染器**：标题降级映射 `h2.md-h1`/`h3.md-h2` 带 anchor、
粗/斜体、独立图片行 → `.wk-img` 懒加载、裸 DOI URL 自动链接；先转义再套内联标记，未知语法纯文本兜底；图片 src 走属性位转义（quote=True，2026-10-31 修复引号逃逸）。front matter 的 date 先经源头字符集校验（非 `\d{4}-\d{2}-\d{2}` 一律作废置空，HTML 属性位/XML/sitemap 全部出口共用该防线，weekly.xml/sitemap 无该期日期时回落构建日），展示插值再经 `esc()` 双重兜底（2026-10-31）。）。

- 口径（2026-10-04 起；**2026-10-05 起日期与年月统一自动识别自标题期号区间**）：
  **标题 = 正文第一个一级标题**（TOC 的 `doc-1` 条目，
  文件直接以「文献N」开头时回退 frontmatter title/文件名）；**期号区间从标题提取**
  （`260330-0405`，正则 `(?<!\d)(\d{2})(0[1-9]|1[0-2])(\d{2})-(0[1-9]|1[0-2])(\d{2})(?!\d)`，
  YYMMDD-MMDD、同年省略年份）：**年月标签 = 区间起始月**（`2026年3月`）、
  **展示日期 = 区间起始日**（= 收录周周一，列表行 / 搜索结果 / 排序 / `<time>` 均用它）、
  **详情页「收录周期」= `2026-03-30 ~ 04-05`**——跨月的期不会再出现「3月胶囊配 4月日期」；
  标题无日期段时全部回退 frontmatter date（展示文案退回「创建于」）；
  slug = `weekly-{期号}`（标题正则 `精选(\d+)`）；
  字数 = 去标记字符数（**不含 front matter**）；阅读时长 = `ceil(字数/200)` 分钟（主站同口径）；
  摘要 = 「本期收录 N 篇 · 期刊去重」；**front matter（title/date/categoryTags/subCategoryTags）
  一律不作为渲染与标签来源**——FM_RE 容忍 BOM/前导空白行，parse_md 的纯文本也取剥离后的正文
- **标签行只保留年月**（2026-10-04 起）：文章页 tags 行与列表页条目右侧 tags 均只渲染
  一个 `wk-tag`（年月），`categoryTags`/`subCategoryTags` 不再输出
- **列表页**（2026-10-14 版式并入次级路由统一，见 §2.2）：`header.site`（`kicker`
  「MACROBIODIV · WEEKLY」+ `spage-title` + `.lede`）+ 全宽 `.wrap` 内容——旧
  `wk-col` 760px 居中容器与 `wk-head/wk-kicker/wk-lede` 已废（文章页仍用 `wk-deco`）→
  `wk-quicknav` 月份锚点 chip（`wk-btn` 带计数）→ 按月倒序分组：`wk-label`（月份 + N 篇）→
  `wk-line` 条目（标题 hover 变 accent + 摘要两行截断 + 右侧 tags（分类 accent + 月份）+ 日期 mono）
  → **翻页**（2026-10-10）：分组按**每页最多 3 个月**切片（`data-page` 构建期写死 + 页外组
  `hidden`），`wk-pgbar` 页码条（上一页/页码/下一页，复用 `wk-btn` 胶囊、当前页 accent 亮）；
  JS（papers.js 尾部守卫块）只做切换 + `#pN` hash 记位（刷新保持），chips 点击 = 跳到目标月
  所在页并滚动到分组（`scroll-margin-top:80px` 避让吸顶）；无 JS 时 noscript 展开全部分组，
  行为同旧版长页（渐进兜底）
- **文章页**：三栏 `wk-shell`（max-1400）—— 左 `wk-side` 250px「文章导航」（sticky、
  <1024px 隐藏、全部 14 篇 `wk-side-link`，当前篇构建期写死 `data-active`）；中 `wk-main`
  760px（`wk-deco` 大标题 → tags 行 → meta 行（作者/字数/时长，12.5px 图标行；
  **作者「zbhgis 浩瀚地学」为外链** → GitHub 主页 github.com/zbhgis，新窗口打开，
  hover 变 accent，2026-10-15）→ 日期行 →
  `wk-content` 正文 → `wk-prevnext` 上一篇/下一篇双栏卡 + 虚线空位）；右 `wk-toc` 180px
  「此页内容」（<1280px 隐藏、`wk-toc-link` data-lv 层级缩进 + 导轨竖线、静态锚点无 scrollspy）
- **正文排版 `wk-content`**（blog-content 同源）：`h2.md-h1` 24px border-b、`h3.md-h2` 20px、
  p 16px/1.75、`strong var(--text)`（2026-12-26 由硬编码 `#85a4ff` 改回正文色）、img 圆角+描边、blockquote 左线斜体
- CSS `wk-*` 全部移植自 `mystation/frontend/app/globals.css` 的 v3-*/blog-content，token 换名：
  `--text-primary→--text`、`--text-secondary/muted→--dim`、`--text-faint→--faint`、
  `--hairline→--line`、`--hairline-strong/--border→--line2`、`accent-soft-fade→transparent`
- **静态裁剪**（零 JS）：ViewToggle/RSS、分组分页 Pager/查看更多、侧栏手风琴、TOC scrollspy
  与移动端抽屉不做；**仅文章页** `page_shell(bare=True)` 让正文绕开 `.wrap`（全宽三栏
  自管容器）——列表页 2026-10-14 起回归 `.wrap`（次级路由统一）
- **渲染颜色切换**（2026-10 新增，与 §3.2 文献详情页共用）：meta 行尾五枚小圆点
  （透明斜杠圈 = plain 普通样式：系统色标题无装饰，本页默认；蓝/绿/淡紫/橘实心圈 =
  对应强调色渲染：标题与左竖线换色，去 md-h1 底线，即文献详情的公众号式同构）。
  强调色经 `--rs` 变量统一驱动（详情页的节标题竖线与文字、标题底线、备注线一并换色）：
  蓝沿用 `--accent`；绿 `#3fb950`（亮 `#1a7f37`）· 淡紫 `#a371f7`（亮 `#8250df`）·
  橘 `#f0883e`（亮 `#bc4c00`，亮色取深一档保证对比度）。
  偏好存 localStorage `mbd-rstyle`，**两页共享** —— 任一页切换，另一页下次打开即跟随；
  `<head>` 内联脚本渲染前置位防闪烁，点击后 `location.reload()` 整页重渲染。
  **换色范围 = 正文全部文字相关强调色**：除标题/竖线/底线/备注线外，
  正文作用域（`.pbody` / `.wk-main` / `.back`）内的 `--accent` 整体重映射为 `--rs` ——
  内容链接（含裸 DOI 自动链接）、DOI 与标签胶囊 hover、期刊徽章、周报分类 chip、
  周报加粗字（原主站同源硬编码 #85a4ff）一并跟随；导航/页脚/切换圆点不受影响
  （切换按钮的四枚彩色圆点用字面色值固定，蓝点不随页面换色）。
  CSS 键：`html[data-rstyle=…]` 定义 `--rs` + 作用域覆盖（`.sec-h` ↔ `.wk-content .md-h1/.md-h2`）
- **图片外链策略**（2026-10 定）：文章页图片保持 jsdelivr gh 直链外显（懒加载），不做
  构建期本地化 / 不入库 —— 几千张的量级入库会把 git 仓库撑到 GB 级；可靠性由**前端多源
  自动降级**保证：`page_shell` head 注入全局 `__imgFallback` + 捕获阶段 error 监听，
  gh/用户/仓库@分支/路径 两段式解析，失败按 cdn → fastly → gcore → raw.githubusercontent
  逐源切换（`data-orig-src` 记原始 URL、`data-src-try` 记游标）；非 jsdelivr 图不处理
- sitemap 追加 `/weekly/` 与各文章页；og:type=article + 正文首图 og:image

### 3.4.1 关于本站 `/about/`（2026-10-07 新增）

- 内容源 **`content/about.md`**（`render_md.parse_md` 渲染，与周报同一套迷你渲染器）——
  改文案只需编辑该 md 重新构建；缺文件 / 缺渲染器时页面只出标题不报错
- 版式：`header.site`（kicker + `.spage-title`）+ `.about-wrap`（**全宽**，prose 左缘与
  标题/kicker 同线、宽度以统计页 `.wrap` 为准，2026-10-14 起；旧 760px 窄栏已废）内
  `.wk-content` prose
  （复用周报正文排版：md-h1 降级剥离首个 `#` 标题避免与大标题重复、粗斜体、链接 accent）
- 菜单：桌面导航与 ≤640px 汉堡均在「全站统计」后加「关于本站」（lucide info 圈图标），
  按 `path.startswith("/about")` 构建期标 `data-active` + aria-current
- 收录：sitemap `/about/` + llms.txt 核心页面一行；过期清理器 keep-list 加 `"about"`

### 3.4.2 英文页 `/en/`、`/en/about/`、`/en/papers/` 与 `/en/paper/<id>/`（2026-12-30 起，2026-12-31 补齐交互库）

- **范围**：新增英文首页 `/en/`、英文简介 `/en/about/`、完整英文交互文献库 `/en/papers/` 与 421 个英文文献记录页 `/en/paper/<id>/`；中文站现有全部 URL 与界面均保持不动；`build_en.py` 独立生成，构建主流程在写完中文页后调用，过期清理 keep-list 已加入 `"en"`，每次构建前重建 `en/paper/` 避免残留旧记录
- **文案与字典**：可见文案、导航标签、首页各区块与未来界面词条统一放在 **`i18n/en.json`**；简介正文源为 **`content/about.en.md`**（`render_md.parse_md` 渲染，与中文 `/about/` 同一套排版）。英文页无任何中文可见字符
- **首页构成**：同源暗色主题与页头背景、`en-hero`（kicker / H1 / 导语 / 双 CTA / 四格统计 / 更新时间）→ 最近 12 篇英文文献卡片（原始英文标题、作者预览、类型、期刊徽章、封面图降级、DOI 外链，卡片指向 `/en/paper/<id>/`）→ 按期刊与文章类型筛选 chips（链接到 `/en/papers/?journal=`、`/?type=` 英文过滤视图）→ 三格功能说明
- **英文文献库 `/en/papers/`**：`assets_src/en-papers.js` 读取 `papers-data.js` 与注入的英文词条，支持全文搜索（标题/作者/期刊/DOI/年份/类型）、期刊/类型/年份筛选、排序（最新/最旧/标题/期刊/随机）、每页 24 篇分页与 URL 参数同步；首屏服务端静态输出 24 张卡片供爬虫与无 JS 场景使用；英文文献记录页 `/en/paper/<id>/` 输出英文标题、作者、类型、期刊、卷期页、DOI、英文摘要、关键词与引用文本，含 `ScholarlyArticle` + `BreadcrumbList` JSON-LD，并与中文 `/<id>/` 互指 hreflang
- **导航与控件**：英文导航为 `Overview / Library / About / zbhgis.com / ZH / More▾`（More 四项指向主站/文章/工具/关于的英文页），窄屏为汉堡菜单；右侧悬浮队列沿用主题/字号/GitHub/回顶，分别读写 `mbd-theme`、`mbd-fs`。中文站导航在「关于本站」后新增 `EN` 入口
- **SEO / GEO**：`/en/` 与 `/en/about/` canonical 自指并互指 `en` / `zh-CN` / `x-default`（`/` ↔ `/en/`、`/about/` ↔ `/en/about/`）；`/en/papers/` canonical 自指并输出全量英文 `ItemList` 的 `CollectionPage` JSON-LD；421 个 `/en/paper/<id>/` canonical 自指并与中文 `/<id>/` 互指 hreflang；`sitemap-en.xml` 收录英文首页、简介、文献库与 421 个英文记录页（共 424 条）并在 robots.txt 同时声明中英文 sitemap；`llms-en.txt` 输出全英文索引（指向 `/en/papers/` 与 `/en/paper/<id>/`），英文页 head 声明 `llms-en.txt`
- **样式**：英文页专用 `.en-page` 规则追加在各站 `assets_src/style.css` 末尾，新增 `.en-lib-*`（工具栏、结果计数、分页）与 `.en-record-*`（论文记录页）作用域样式，复用既有 token、页头、卡片、prose 与 `.fab`，不改动中文页样式；卡片网格 `align-items:start`，卡片自身不参与等高拉伸
- **限制**：中文摘要与中文交互库仍为中文；英文页只使用原始英文元数据与英文摘要，24 篇缺英文摘要的记录显示英文缺省提示

### 3.5 管理后台 `scripts/admin_ui.html`（127.0.0.1:5201）

沿用站点 token 与 GeoSciPlot 的 mono 工程风，按本站功能重新组织：

- **品牌头**：favicon 圆角图标 + 标题（与站点 logo 同源）
- **分节标题**：h2 带 accent 竖标（延续详情页 .sec-h 语言）
- **添加文献**：DOI 输入区（虚线框，粘贴 / 导入 .txt，**同时识别粘贴 / 拖入的图片**）
  → **封面待配区**（DOI 框下的缩略图条，抓取成功后按顺序自动配给新文献 —— GeoSciPlot
  「标准导入」同款配对；点缩略图移除）→ 抓取结果卡片（右列首位为封面区块）
  → 发布区（成组卡片 .pubbox，含提交信息与推送/同步开关）→ 任务日志（实时步骤）
- **封面图交互**：每篇卡片的封面区块支持拖拽 / Ctrl+V / 点选三种上传路径（共享 file input
  经 `coverPick` 定位目标，无目标则进待配区）；上传立即经 `POST /api/cover` 落盘
  （服务端**魔数嗅探**真实格式，PNG/JPEG/WebP/GIF、≤20MB、id 白名单防路径穿越），
  存 `assets_src/covers/{id}.{ext}`；预览走 `GET /api/cover/{id}`；
  「移除（不入库）」与删除文献都会连带删封面文件；文献管理编辑表单同样有封面区块，
  行列表有缩略图；发布 / 更新 / 重新抓取时服务端按 id **探测**封面文件写 `cover` 字段
  （不信任客户端路径，文件在才是真相；换格式上传自动清旧格式文件）
- **封面外链（2026-10 新增）**：封面区块第三枚按钮「外链」，贴 http/https 图片 URL
  直接写入 `cover` 字段（`set_cover_url`，与周报管线「外链直显」同模式，**不落盘**；
  本地旧封面文件一并清掉 —— 编辑保存以磁盘文件为准，留着文件外链不会生效）。
  已入库文献立即写 papers.json；新文献尚未入库时先记在条目上，发布时随条目写入
  （服务端仅在本地文件存在时才覆盖 `cover`）。预览：UI 对外链直接用 URL；
  行列表缩略图走 `GET /api/cover/{id}`，本地无文件时 **302 到外链**。
  「移除封面」= 删文件 + 清外链字段（`clear_cover_url`），否则保存后 URL 又会回来
- **抓取结果卡片**：左列 = 与站点卡片同一徽章语言（期刊徽章 + 体裁 chip + 日期顶行、
  英文标题粗体、中文标题副行、作者/卷期/id、**翻译状态徽章**
  「✓ 初译+审校 / ◑ 仅初译 / ✗ 失败」，悬停看原因，摘要 4 行截断）；
  右列 = 可编辑手动字段（中文标题 / 文章类型（datalist）/ 关键词 / 标签 / 中文摘要 / 备注）
- **文献管理**：行卡片同一徽章语言；标题中文优先 + 英文副行；
  操作：编辑 / 重新抓取 / 重新翻译 / 删除；筛选：搜索 + 标签 chips + 期刊下拉 + 日期区间；
  **列表翻页**（2026-10-10）：每页 20 条（`MP_PER`），`mRender` 按筛选切片渲染，
  `mFilterSig` 比对筛选条件变化自动回第 1 页；页码条 `#mPager`（上一页/页码/下一页 +
  「第 X / Y 页」注记，委托点击），**跨页勾选保留**（mSelected 按 id 存储与分页无关），
  「全选」语义不变（作用于全部筛选结果而非当前页）
- **多选批量删除**（2026-10 新增，文献管理与每周速递共用同款交互）：行首勾选框
  （`.mrow.msel` 三列网格，两类行通用）；文献勾选状态存 `mSelected`（按 id）、
  期次存 `wkSelected`（按文件名），跨筛选 / 重渲染保留，列表刷新后剔除已不存在的条目；
  「全选」文献侧只作用于当前筛选结果（期次列表无筛选即全部期次），
  部分选中时全选框呈 indeterminate；「删除所选」按钮随勾选数实时显数，
  经页内确认列出标题 / 期次清单（最多 8 条）后走与单条删除相同的后台任务 ——
  `POST /api/delete` 入参 `ids` 数组（兼容旧的单 `id`），`do_delete` 逐条移除
  papers.json 条目并连带删封面文件（assets_src/covers/ 五扩展名）与 images/ 三档
  本地图（rglob 按 fid 跨年份目录）；`POST /api/weekly-delete` 入参 `names` 数组
  （兼容旧的单 `name`），只删 content/weekly/*.md、已生成卡片保留。
  部分成功也算成功、逐条记日志；默认提交信息单期/单条沿用旧格式
  （`delete: 文献 {id}` / `weekly: 删除 {file}`），多条为
  `delete: 文献 N 篇（id…）` / `weekly: 删除 N 期（file…）`
- **每周速递**（2026-10 新增）：上传周报 md（点选 / 拖入，可多选）→ 三步自动流水线：
  ① md 落盘 `content/weekly/`（周报页随构建自动收录）；② 解析「# 文献N」小节
  （`render_md.parse_weekly_papers`，见 §3.4），新 DOI 走 Crossref+OpenAlex 抓取入库，
  **周报自带中文直接预填**（标题行首个 CJK 起为中文段 → title_zh；摘要节 → abstract_zh，
  **摘要节写「无 / 暂无」视为空缺**（2026-10-10）——原文无摘要的短文类周报就这么标，
  不归零会把占位符当正文渲染到详情页；「文献N」注记体裁 → article_type，不走大模型，
  空缺事后用「翻译缺中文的」回补）；
  **期次列表翻页**（2026-10-10）：每页 20 期，与文献管理共用 `renderPager`/`.mpager`；
  **已在库的 DOI 也不白过**（2026-10-10 补）：中文空缺（如先前经「添加文献」入库、
  LLM 未跑成）→ 重传同一期时自动从周报回填标题/摘要——只补空缺绝不覆盖已有译文
  （与封面升级同属「重传自愈」），周报标「无」的不生成；
  **回填防歧义保护**（2026-10-13 补）：同一期 md 内同 DOI 出现多条（典型笔误：后一条
  抄成前一条的 DOI）时，只按首条处理、重复条目整条跳过——导入循环里补封面/回填/抓取
  一律不做（日志记「DOI 与本期前文重复，疑似笔误」）；全库对账收集侧同规：该 DOI 在
  本期整体弃用不进 weekly_map。防的是错条摘要灌进首条对应的库内条目（实证：精选 37
  生长速率篇 DOI 错抄战争篇，战争篇「摘要：无」被灌入生长速率篇译文，本次修复并清污）
  **「从周报补全中文」批量回填**（2026-10-10 新增）：扫描所有 `content/weekly/*.md`，
  对库里已有但 title_zh / abstract_zh 空缺的条目，从周报解析结果回填——幂等操作，
  只填空缺不覆盖；按钮位于每周速递标签页期次列表上方；
  **上传即全库对账**（2026-10-11 起）：每次上传周报在收录完成后自动执行一轮上述
  全库回填（`do_weekly_and_finish` 内置，日志记「补中文 …」步骤）——导入时 md 可能
  还是缺摘要节的早期版本，事后本地完善即可，下次上传任意一期自动补齐，
  无需重传旧期或手动点按钮（按钮保留作手动触发入口）
  ③ 封面：图表图**外链直显**（2026-10 由「下载落盘」改为 cover 字段存完整 jsdelivr URL，
  不下载不入库 —— 可靠性靠前端 `__imgFallback` 多源降级：cdn → fastly → gcore →
  raw.githubusercontent；**图表为无 → 站点 logo 兜底**，`assets_src/logo.png` 复制为
  `covers/{id}.png`，字节与 logo 相同即「兜底标记」—— 同期重传时若解析到图表图，
  已入库条目的封面自动升级为外链）。上传前先 `/api/weekly-parse`
  同步预解析出确认弹窗（新 N 篇 / 跳过 N 篇 / 封面策略 / 期号冲突警告），确认后进
  后台任务（构建 + 推送 / 同步沿用发布区开关）。期次列表显示每篇 DOI 的收录状态
  （● 已入库 · ○ 待生成 · × 无 DOI）；同名文件重传 = 覆盖更新该期（库内 DOI 自动跳过）；
  「删除此期」与勾选多选「删除所选」（见上方多选批量删除）只删周报页，已生成卡片需到文献管理单独删
- **期次在线编辑与回收站**（2026-10-24 新增，mystation admin-server 同款交互）：
  期次行新增「编辑」按钮 → 浮层编辑器（`#editorMask` 全屏 mask + textarea）：**正文框只改正文**，
  frontmatter 由 `_split_fm` 三段拆分（fm 块 / `---` 行尾换行 / 正文）原样保留——
  存量周报 closing `---` 后的空行也逐字节保真，重写元数据不吃分隔；保存前备份同名 `.bak`
  （`*.md.bak` 已 gitignore），**mtime 乐观锁**（`expectedMtimeMs` 与当前 mtime 差 >1ms 即 409 语义拒绝，
  防两处编辑互相静默覆盖）；上方元数据条可改 标题 / 日期 / 两级标签（`/api/weekly/meta` 重写
  frontmatter，正文原样保留；标题「精选N」期号决定线上 slug，改期号 UI 提示 URL 将变）。
  编辑接口 `/api/weekly/save`、`/api/weekly/meta` 为同步本地文件写（毫秒级），**有后台任务运行时
  拒绝**（`jobs_running()` 查 JOBS 表——构建 / 收录可能正读写 content/weekly 与 papers.json），
  线上更新随发布流水线生效。**「删除此期」改为软删除**：md 移入本机回收站
  `content/.trash/weekly/`（gitignore，已发布周报在 git 历史仍有底；`.bak` 随行），
  `/api/weekly` 响应带 `trash` 数组；页签下方「回收站」面板列出可**恢复**——
  `POST /api/weekly-restore` 后台任务移回文件（改名冲突用 `.restored-<时间戳>` 兜底）并走完整
  流水线重建上线；**md 与 .bak 的落点统一走 `_unique_dest` 不重名兜底（2026-11-03）**——
  此前 Windows 下回收站已有同名 `.bak` 时 rename 抛错被当作整条失败：md 已移走却
  记 removed=0 → 任务 ok=False → **重建被跳过（线上僵尸周报页）**，孤儿 `.bak` 还会
  连锁让恢复半完成；现在备份移动失败只加注不推翻主文件的成功；「从周报补全中文」
  （`/api/weekly-backfill-zh`）同样受 `jobs_running()` 门禁（此前可与导入并发，
  半写 md 的残缺中文会永久入库）；上传校验补 2MB 上限与 Windows 保留设备名拒收；
  期次列表另加搜索框（`wkFilter`，文件名 / 标题 / slug），「全选」仍作用于全部期次
- **通用组件**：页内确认弹窗（替代原生 confirm，支持取消回调）、toast、任务日志步骤条
  （…/✓/✗，日志区两个：全局区 + 每周速递独立区）、同批重复 DOI 客户端即时标出；
  **任务进度区全局置顶**（2026-10-10）：日志区从「添加文献」底部移至标签页上方
  `#jobZone`（sticky top:10，长列表滚动也钉在视口顶），「添加文献 / 文献管理」共用、
  跨页可见，空态经 `:has(#log:empty)` 整体隐藏，相关按钮文案同步「上方看实时进度」；
  **周报日志区同步上移**（2026-10-10）：`#wkJobZone` 从期次列表最底部（39 期长列表之后，
  每次都要划到底）移到「上传周报」下方、期次列表上方，同样 sticky 置顶、空态经
  `:has(#wkLog:empty)` 隐藏；不并入全局区——后台任务无并行锁，两区分开日志才不会
  互相覆盖
- **封面兜底可视化**（2026-10 新增）：封面为 logo 兜底的条目处处可辨 —— `/api/items` 逐篇
  附 `coverLogo`、`/api/weekly` 逐期附 `nLogo`；文献管理行卡片挂橙色「logo 兜底」chip +
  指引行（重传该期周报自动补真图），期次列表显示「⚠ N 篇封面为 logo 兜底」，
  未上传封面显示中性「无封面」chip（站点卡片为占位块，非故障）
- **任务运行提示**：上传周报的确认弹窗写明耗时与「勿关本页面 / 后台程序」（任务在
  daemon 线程，进程一关即中断、索引不落盘）；任务执行期间日志区底部常驻
  「⏳ 后台任务执行中」提示行，完成与否以「收录完成」步骤为准
- 明暗主题跟随系统（prefers-color-scheme）；只监听 127.0.0.1 免登录

## 4. 数据模型 `meta/papers.json`

```jsonc
{
  "generated": "2026-09-19", "count": 6,
  "items": [{
    "id": "548b53c99e",              // sha1(doi.lower())[:10]，目录名 = id
    "doi": "10.1038/s41586-...",     // 规范化（无 URL 前缀）
    // ── API 自动字段（重新抓取会更新）──
    "title": "...", "subtitle": "", "authors": ["Given Family", ...],
    "journal": "...", "journal_short": "...", "publisher": "...",
                                     // journal_short = 徽章缩写（Crossref
                                     // short-container-title）。各出版社点号风格不一
                                     // （Nat. Clim. Chang. vs Nat Commun），已统一为
                                     // **无点 NLM 风格**（数据迁移 + journal_badge 显示层
                                     // 兜底去点，新入库条目自动规整）
    "type": "journal-article",       // Crossref 粗类型
    "oa_type": "article",            // OpenAlex 体裁提示（喂给 LLM）
    "year": "2023", "published": "2023-03-15",   // 时间口径 = online 优先
                                     // （Elsevier/AAAS 无 published-online 时以
                                     // created 即真实在线日兜底，见 §5 时间口径）
    "published_online": true,        // published 是否确为 online 日期（created 兜底也算）
    "volume": "", "issue": "", "pages": "", "issn": "", "url": "",
    "abstract": "...", "cited_by": 246, "source": "crossref+openalex",
    // ── LLM 生成字段（重新翻译时重写）──
    "title_zh": "...", "abstract_zh": "...", "article_type": "Research Article",
    // ── 手动字段（永不被自动流程覆盖）──
    "keywords": ["sea ice", ...],    // 抓取自动预填（OpenAlex 词表截前 10，
                                     // Crossref subject 兜底），可手动修改；
                                     // 重新抓取只回填空缺、不覆盖已填值
    "tags": ["样点分布图"], "note": "",
    "cover": "covers/{id}.png",      // 封面图（可选），两种取值：
                                     // ① 本地：相对 assets/ 的路径（上传/周报 logo 兜底），
                                     //    服务端按 assets_src/covers/ 实际文件探测得出，
                                     //    上传/移除即落盘，发布/更新/重抓时自动增删此字段
                                     // ② 外链：完整 http(s) URL（周报图表图直显，
                                     //    不落盘；探测不到本地文件也不会被清除，
                                     //    前端 __imgFallback 提供多源降级）
    "cover_thumb": "https://cdn.jsdelivr.net/gh/zbhgis/MacroBiodiv@main/images/thumb/{id}.webp",
                                     // 缩略外链（可选，2026-10-05 新增）：本仓库 images/
                                     // thumb/ 的 webp 缩略图（经 jsDelivr），**卡片优先引用**
                                     // （详情页/og:image 保持原图）；由
                                     // scripts/prepare_thumbs.py 生成并写回；
                                     // 缺失时卡片回退 cover（行为与历史版本一致）
    "cover_thumb_w": 480, "cover_thumb_h": 327,
                                     // 缩略图像素尺寸（prepare_thumbs 写回）：卡片
                                     // <img width/height> 预留位用 —— 加载前浏览器
                                     // 按同比例撑出「加载中」占位层，零抖动
    // ── 统计 ──
    "added": "2026-09-19"
  }]
}
```

字段优先级规则：**手动 > LLM > 自动回落**。GeoSciPlot 的 titles.csv 副本被有意去掉，
papers.json 单一数据源避免双写不同步。
**写入路径**（admin.save_papers）：tmp+replace 原子落盘 + `meta/.papers.lock` 跨进程互斥 +
**乐观指纹校验**（2026-11-03 补）：load_papers 记录载入时文件 sha1，save_papers 在锁内
比对——本任务的分钟级读-改-写窗口（翻译/刷新/周报导入）内若有其他进程写过（手动跑
prepare_thumbs、Windows SO_REUSEADDR 误双开管理台），拒绝写回并响亮报错，把
「慢快照整包静默覆盖他人改动」变成可重试的失败；进程内写入全部经 DATA_LOCK 串行，
不会误伤。

#### 封面图管线（GeoSciPlot 图片上传的同源移植）

```
粘贴/拖拽/点选图片 → base64 → POST /api/cover → 魔数校验 → assets_src/covers/{id}.{ext}
                                                                    │（随 git 入库）
发布/更新时 detect_cover(id) ←──── 同 id 一一对应 ────┘
        ↓ 写 papers.json 的 cover 字段
build_site.py：整体拷到 site/assets/covers/（镜像式，删除不残留）
        ↓
卡片自然比例通栏顶图（无图占位块） · 详情页大图 · og:image · JSON-LD image
```

- 一篇文献至多一张封面（文章封面 / 图形摘要语义），重传即覆盖；id 由 DOI 派生，
  封面与文献的关联天然稳定，无需额外索引
- **原图不压缩/转码**：零第三方依赖约束下，站点构建（build_site.py）与管理后台
  （admin.py）不引 Pillow，原图原样入库（20MB 上限兜底，周报图表原图常超 10MB）；
  体积优化交给**缩略图管线**（下条）
- **封面图片本地化管线（2026-10-05 起，学 GeoSciPlot images/ 存储）**：原图 + 缩略图
  全部收进**本仓库**（此前缩略图推 BlogImg 图床，已改）：
  `images/full/{入库年}/{id}.{ext}`（原图逐字节复制，魔数嗅探扩展名；2026-10 起按年分目录）+
  `images/thumb/{入库年}/{id}.webp`（**长边 ≤480 · quality 78 · LANCZOS · EXIF 转正 · 透明垫白**，
  实测 2MB PNG → 30-60KB）。`scripts/prepare_thumbs.py` 增量运行：外链封面下载原图
  入库、缩略图优先复用旧图床克隆（`E:/AAAproject/BlogImg/blog/thumb/`，仅作历史备份）、
  并把 `cover` / `cover_thumb` / `cover_thumb_w/h` 改写为本仓库 jsDelivr 链接
  （`cdn.jsdelivr.net/gh/zbhgis/MacroBiodiv@main/images/...`）。
  **写回与 admin.save_papers 共用 `meta/.papers.lock` 跨进程互斥**（scripts/fslock.py，
  msvcrt/fcntl 零依赖）：下载在锁外，写回前锁内重读最新数据只按 id 合并本次字段、
  tmp+replace 原子落盘 —— 整快照回写会吞掉下载窗口期间管理台的并发写入；
  **合并前逐条比对 cover**：下载窗口内用户经 /api/cover 换了封面/清了封面
  （fresh 的 cover ≠ 下载时的 orig）即放弃该条目改写，宁下次发布重试也不
  静默回滚用户改动（2026-11-03 补）。原图**分块下载、64MB 上限**（防误链超大
  文件在 6 线程并发下拖爆内存）；**魔数嗅探不认识的格式走 PIL 探测**，浏览器
  不可直出的格式（TIFF/AVIF 等）报错保留外链——绝不误存 .png（字节与扩展名
  不符会渲染失败且已本地化判定永不自愈，2026-11-03 补）；展示档判定
  `needs_disp` 传本地 full 路径读真实尺寸，小体积大尺寸线稿 PNG 不再漏判。
  **admin 侧五条 cover 变更路径**（编辑保存/重抓/设外链/清外链/补封面）经
  `prune_stale_thumb` 做同源校验，cover 与 thumb/disp 基名不一致即清除六字段，
  卡片自动回退封面原图。**Pillow 仅此工具需要**
  （site 构建/管理后台仍零依赖）；脚本不做 git 操作——images/ 由发布流程的
  `git add -A` 统一提交，jsDelivr 对新路径即时生效。
  **已并入发布任务自动执行**：`pipeline_after_content` 第一步以 `--quiet` 调用
  （超时 580s），在 build 之前本地化新封面；失败不阻断发布（卡片回退原图外链），
  下次发布自动重试。手动运行仅作应急/全量重建：`python scripts/prepare_thumbs.py`
  ⚠ 同路径重传封面（--force/换图）受 jsDelivr 缓存影响可能滞后 12h+ 才更新

## 5. DOI 抓取管线（fetch_doi.py）

1. **规范化**：从任意文本提取 DOI（`10.x/...`，剥 doi.org 前缀），按「DOI 只含 ASCII」
   截断防全角标点混入，URL 侧再做一次 quote 兜底；`_get_json` 统一防御非 JSON 响应
   （200+HTML 的代理/CDN 劫持页转 FetchError 逐条记错，2026-11-03 补——裸抛
   JSONDecodeError 曾让 CLI 批量整批中断）
2. **分层**：Crossref（`works/{doi}`，mailto 礼貌池）主力 → OpenAlex（`works/doi:{doi}`）补
   摘要（还原倒排索引）/ 关键词 / 被引 / 体裁提示；**不抓出版社页面**（Cloudflare 反爬，稳定优先）；
   **唯一例外**：`10.1038`（Nature 系）在双源皆无摘要时抓 `nature.com/articles/{后缀}` 页面的
   `<meta name="dc.description">`（2026-10-10 实测可直接 GET，成功后 source 标 `+nature`；
   npj 系新刊普遍不向 Crossref deposit 摘要）——其余出版社页面结构各异且反爬风险高，不通用化；
   **第四层**：学术聚合 API 三连（Semantic Scholar → Europe PMC → PubMed，2026-10-10）——
   兜住「出版方不 deposit 但已被学术索引收录」的（source 标 `+s2/+epmc/+pubmed`）。
   三家 URL 口径各异（2026-11-01 live 逐一对照定案）：S2 原样 DOI 进路径；
   EPMC/PubMed 的 DOI 编码进查询串，且 EPMC 的引号必须编码为 `%22`（裸 `"` 被
   EBI 前端 400）；`_get_text` 不做 re-quote，编码由调用方自行完成——曾因对整条
   URL re-quote 把 `%22` 二次编码，EPMC 层自上线起 0 命中（修复前的历史故障）；
   仍有滞后的（如 One Earth / Science 当月新文）各家都无，等索引收录或人工补
3. **时间口径**：`published-online` → `created`（早于 published 时）→ `published` → `issued`
   （一篇文献有多个日期，全站统一以 online 为准）。Elsevier（Cell Press 系 One Earth /
   Trends）与 AAAS（Science Advances）不给 Crossref deposit `published-online`，其
   `published` 只是期号封面月（比真实在线发表晚 2 周~1 月）——此时以 `created`（DOI 首次
   注册日，实测与 OpenAlex publication_date 逐日一致，即真实在线日）兜底，并照实标
   `published_online`；`created` 不早于 `published` 时维持原回落
4. **关键词**：OpenAlex keywords（基于标题 / 摘要抽取的词表，与作者关键词高度重合，
   截前 10 个防长尾）自动采集，Crossref subject（出版社学科分类，多数不填）兜底；
   管理端可手动修改 —— keywords 仍属手动字段，重新抓取只在空缺时回填、绝不覆盖
5. **HTML 实体反转义**：部分出版社的 deposit 元数据自带 HTML 实体（如期刊名
   「Nature Ecology &amp; Evolution」），`_finalize` 对全部字符串字段统一
   `html.unescape`（摘要此前已在 `_clean_abstract` 处理）；title/subtitle 入库经
   `_clean_title` 剥 JATS 行内标记并压空白（2026-11-01：含 `<i>` 标记与 ` ` 的
   Crossref deposit 曾把字面标记带进引用行/JSON-LD，` ` 曾破坏搜索子串匹配），避免站点 `esc()`
   二次转义出现「&amp;amp;」；BibTeX 输出（`_bib_escape`）也随之拿到干净的 `&`
6. **期刊名规范化**（2026-10-13）：AAAS 把 Science 新闻类文章（10.1126/science.zd…
   等，`type` 为 dataset/其他非 journal-article）挂在「AAAS Articles DO Group」这个
   DOI 组名下，Crossref container-title 原样返回它 —— `_finalize` 里统一改写
   journal=Science（journal_short 空缺时一并补），期刊标签/期刊页不再显示组名；
   存量 1 篇（ba08ef6ab3，亚马逊监测新闻篇）已同步修正
7. **体裁归一化**（2026-10-13）：article_type 三个来源（周报注记 / 大模型判定 /
   手动填写）同一体裁常以大小写、单复数、markdown 粗体变体出现（实测 Comment/
   Comments、Perspective/Perspectives、`**Review**`），统计环形图与搜索按原串
   分组会被拆成多块 —— admin.py `normalize_article_type()` 白名单归一（casefold
   命中 → 规范名，未命中仅去粗体标记与首尾空白不误伤新体裁），接入全部四个写入
   点（添加文献 LLM 翻译、重新抓取/翻译、周报导入注记、管理端手动保存）；
   **语义归并**（2026-10-13 二次修订，用户裁定）：Commentary 并入 Comment（评论类）；
   Research Article / Article 归并为 Article —— 研究论文不特殊标注，与 Crossref
   journal-article 的回落名同组（首页类型 chips 不再出现 Research Article 孤类）；
   存量 7 条已清洗（Perspectives×3→Perspective、Editorials×1→Editorial、
   `**Review**`→Review、`**Science & Society**` 去 星号、Matters arising→
   Matters Arising），二次重洗 2 条（Commentary→Comment、Research Article→Article）

## 6. LLM 中文化（llm.py）

- 配置：环境变量 `LLM_API_KEY / LLM_BASE_URL / LLM_MODEL_NAME` → Windows 注册表
  HKCU\Environment 兜底（老进程读不到新设的 User 变量）
- **两重处理**：初译（`_TRANSLATOR_SYSTEM`）→ 审校（`_REVIEWER_SYSTEM`）；两重同时判定
  `article_type`（按出版社惯例：Nature 系 Perspective/News & Views、Science 系 Research
  Article/Report、Cell 系 Spotlight……，元数据体裁作提示，拿不准选保守通用体裁）
- 固定 prompt 原则：忠实完整、术语以「术语在线」规范为锚（`_GLOSSARY` 锚点表）、
  拉丁学名/单位/同位素/引用标记保留原样、缩写首现「中文全称（缩写）」、标题不加句号；
  **短摘要禁止扩写**（2026-10 加）：摘要只有一两句（如 Science 系编辑导读）时只译字面，
  严禁凭对论文的了解补写背景/方法/结论，审校同权裁剪——模型常认得知名论文，短输入下
  会凭训练语料复述其真实内容，产出远超原文信息量的译文
- 输出：严格 JSON + `_extract_json` 容错（剥围栏）+ 解析失败自动重试一次；
  **JSON 修复梯**（2026-10-11）：纯解析坏法在重试前先走 `strict=False`（容忍字符串值
  内裸换行/制表符——长中文摘要被模型排成多行的高频坏法）→ 去尾逗号再各试一次，
  实测「审校失败回退初译」大幅减少（结构性坏 JSON 仍回退初译兜底）；
  `max_tokens: 16384`（推理模型思考链计入输出配额，实测可吃 1000+ tokens）
- **限流与回退分层**（详见 usage.md「大模型」节）：请求节流（**预约制**：锁内只占坑
  下一个可发时刻、锁外睡眠——持锁睡眠会拖住 cooling_down() 状态查询最长 2s，
  2026-11-03 改）→ 429 指数退避 + Retry-After →
  断路器（120s 内 2 次全败冷却 60s）→ 审校失败降级「仅初译」→ 初译失败留空正常入库 →
  「翻译缺中文的」批量幂等补译（只补空缺不覆盖手改）。429 与非 429 错误各持独立
  重试配额互不挤占（2026-10-31）；耗时预算放弃同样记入断路器
- 预算分级：抓取同步路径 200s（浏览器在等）/ 批量任务 600s
- **空结果不落盘**（2026-10-10）：无英文摘要时 `translate_paper` 的 `abstract_zh` 返回
  `""`，抓取（`do_fetch`）与批量翻译（`do_translate`）两条写入路径都必须 `if res.get(...)`
  再赋值——否则空串会抹掉周报预填的中文摘要（历史上 57 篇因此空缺，见 §5 每周速递回填）。
  写库前另有内容守卫（2026-10-31）：译文须含 CJK（防英文回显）、摘要≠标题（防标题灌
  摘要字段），守卫拒收在任务日志标注并保留原值；`do_translate` 以调用前的空缺状态
  决定 only_missing 模式的写入字段——标题已有中文（哪怕因摘要缺译被选中重译）绝不动

## 7. 部署

- 数据与索引随 GitHub 仓 `zbhgis/MacroBiodiv`；封面图存 `assets_src/covers/` 同样入库，
  构建时拷入 `site/assets/covers/`，生产包为 HTML/JS + 封面图片
- **图片流量不经站点服务器（2026-10-05 起）**：卡片优先引用本仓库缩略外链
  （`zbhgis/MacroBiodiv@main/images/thumb/{id}.webp`，经 jsDelivr），详情页大图为
  本仓库原图外链——nginx 只出 HTML/JS/JSON 与本地封面兜底文件；封面图片由
  `scripts/prepare_thumbs.py` 增量收进本仓库 `images/`（随发布提交推送），
  详见「封面图管线」小节
- nginx：`deploy/nginx-macrobiodiv.conf`（webroot /var/www/macrobiodiv，/api/ 反代主站
  FastAPI 做浏览统计；安全响应头 nosniff / SAMEORIGIN / Referrer-Policy；
  /assets/ 因带 ?v= 版本号放行 30d 长缓存）；DNS / 证书步骤见 `deploy/部署操作手册.md`
- 端口约定：**管理后台 5201**（5200 被 MultiColor 的管理后台占用），本地预览 7332
- 浏览统计沿用主站 tracker：打点 `/macrobiodiv/{path}`，读取 `?prefix=/macrobiodiv/`

## 8. 设计决策记录

| 决策 | 原因 |
|---|---|
| 纯标准库 + 静态站，无框架 | 与 GeoSciPlot 同构，零运维，服务器只跑 nginx |
| 首页卡片瀑布流（CSS multi-columns，2026-10 由等宽 grid 改入） | 封面升级为卡片常规要素（封面+标题+类型+期刊），自然比例错落成瀑布流，与 GeoSciPlot 保持同源；无封面用期刊缩写占位块兜底版式 |
| 封面存 assets_src/covers + 探测式写库；周报图表封面走外链（2026-10） | site/ 是构建产物不入库；本地封面由服务端按磁盘文件探测，杜绝客户端伪造路径与状态漂移；周报图表图量大会撑爆仓库 → cover 存 jsdelivr URL 外链直显（探测保 URL 不清除），前端多源降级 |
| 封面原图不压缩/转码，原图+缩略图本地化进本仓库 images/（2026-10-05 起，GeoSciPlot images/ 同款） | 零第三方约束限定在站点构建与管理后台（不引 Pillow），压缩交给独立工具 `scripts/prepare_thumbs.py`（Pillow 仅此工具需要）；原图逐字节复制存 images/full、缩略图长边 480 webp 存 images/thumb，引用走本仓库 jsDelivr 链接（首屏图片流量 60MB → 0.7MB），缺失时回退原图直显 |
| 首屏静态输出 + JS 重渲染双轨 | 爬虫/AI 引擎可见 + 交互灵活；两者排序逻辑必须一致 |
| 文章图片外链直显 + 前端多源降级（2026-10 定） | 几千张规模：入库/本地化会把仓库或部署包撑到 GB 级；外链零存储负担，可靠性靠 cdn → fastly → gcore → raw 逐源自动切换 |
| 菜单栏 active 构建期静态判定 | `path` 在生成时已知，无需 JS 参与；静态首屏与 JS 渲染天然一致 |
| 菜单栏右端只放一枚占位按钮 | 用户要求预留（功能未定）；样式取主站 `.v3-nav-icon` 语言，之后挂功能只动 `page_shell` 一处 |
| 视觉统一为工具风（2026-12-26） | 主站、文章站与各工具页共用同一套深暖橙语言（近黑底 / 暖白字 / 遥感橙 / IBM Plex Mono / 1320 宽屏 / 面包屑细顶栏 / 9px 直角控件 + 14px 圆角卡）；两个子站（MacroBiodiv、GeoSciPlot）一次性对齐，样式真源仍是各自 `assets_src/style.css`，覆盖块集中在文件末尾「工具风统一」一节，便于日后对照主站 `tool.css` 维护 |
| 详情页中文标题/摘要优先 | 站点受众为中文读者；英文原题保留（副行/折叠/悬停）保证溯源 |
| 不抓出版社页面 | Cloudflare 反爬不可靠；代价是出版社精确栏目名需手动补（关键词已改由 OpenAlex 词表自动采集） |
| 去掉 titles.csv | 条目少结构稳，papers.json 单源比双写可靠 |
| 时间以 online 为准 | print/online/issued 多日期中 online 最早最常用，全站（徽章/筛选/排序）统一 |
| admin 只监听 127.0.0.1 | 免登录；发布用本机 git 凭据，服务器不存 token |
| 封面加展示档 disp/（≤1200px webp，2026-10-24） | 详情页 LCP 此前直拉 MB 级原图（极值 13.6MB）；disp 供正文与 og:image（部分平台拒收 >8MB 原图），灯箱 data-lightbox-src 与下载仍走原图；仅 >1200px 或 >512KB 生成（221/329 张），小图直用原图。工具 `prepare_thumbs.py --backfill-disp` |
| papers-data.js 按页注入 + weekly-data 懒加载（2026-10-24） | 1.4MB 数据只有首页网格/搜索页消费，404/关于/详情页等零下载；`sub`/`ab` 死字段删除；搜索页周报全文 488KB 改首次聚焦/输入时按 `data-wk`（内容 hash URL）动态注入，输入 160ms 防抖 |
| se 检索索引拆分（2026-10-24 二轮） | 全文 haystack（占数据 70%）独立成 search-data.js 仅 /search/ 注入，papers-data.js 1.4MB→221KB、首页首访省 ~1.2MB；首页搜索框改按展示字段匹配（GSP 同语义），零结果给「去全站搜索」引导 |
| JS/CSS 构建期注释剥离（2026-10-24 二轮） | 中文注释每字 3 字节，整行剥离平均省 25-30%；带字面量状态机（字符串/模板/正则感知），产物逐个过 node --check；保留一行一语句便于线上排错 |
| `?v=` 按内容 hash + 构建期预生成 .gz（2026-10-24） | 时间戳版本号每次发布全站缓存失效；hash 后未改文件跨发布命中（nginx /assets/ immutable 年缓存，HTML no-cache+304）；文本产物同名 .gz 由 gzip_static 直出，低带宽云盘省动态压缩 CPU |
| 周报图构建期探测尺寸 + alt 合成（2026-10-24） | `![img](…)` 无信息量 alt 在构建期按「期标题 · 图 N」合成；尺寸 HTTP Range 探测头部（缓存 meta/wk-img-dims.json，稳态零请求），`<img>` 带宽高预留位防长页滚动 CLS |
| 公众号导流模板整段剔除（2026-10-24，mystation 移植） | parse_md 入口按行签名删段（匹配前剥 * 号免疫 **加粗** 形态）；正文/搜索全文/llms-full/字数同源生效，新期次导入自动免疫 |
| 主题默认全暗色 + theme-color 单值同步（2026-10-24 定稿） | 图库类站点以暗色为基调；未手动切换的访客一律暗色（不跟随系统）；theme-color meta 固定深色、手动切浅色时 JS 同步改写，消除「暗页面 + 浅地址条」错配；rstyle 渲染色切换改属性热切换不再整页 reload |

## 9. 维护约定

- **改动即更新**：视觉样式、页面结构、交互、`papers.json` 字段、抓取管线、LLM 行为
  有任何变化 → 更新本文档对应小节 + 检查 usage.md / README.md；仓库根的 `AGENTS.md` 已约定
  后续维护会话自动遵守
- 站点样式/脚本源文件外置于 **`assets_src/style.css` 与 `assets_src/papers.js`**
  （2026-10-11 起，与 GeoSciPlot 同构；此前内嵌在 `build_site.py` 的 `CSS`/`JS`
  字符串里）——构建时模块级读入：style.css 原样写出，papers.js 由构建在头部注入
  `window.MBD` 配置（tracker/api，源文件不含配置）；两文件属构建特殊处理件，
  拷贝循环经 `GENERATED` 集合排除、不会被原样覆盖。与 GeoSciPlot 共享的部分
  （token、fab 队列、分页条、搜索页版式）修改前先比对原站，保持同源语言
- **前端逻辑全部外置**（2026-10-15）：`build_site.py` 内联的浏览器端代码已按同一
  模式抽出——`assets_src/img-fallback.js`（外链图多源降级 + 封面占位，head 同步
  外链、parser-blocking 执行时机与内联等价，全部页面）与 `assets_src/rss.js`
  （RSS 配置页交互，/rss/ 页 `extra_assets` 注入，站点 base 经 `.rscp[data-base]`
  构建期写入，文件本身零构建依赖原样拷贝）。**渲染路径脚本刻意保持内联**：
  主题/字号预置、rstyle、`STATE_PRESTATE`（筛选首帧预置）必须在首帧前同步执行，
  外置会引入请求延迟与闪烁窗口；灯箱挂载一行守卫亦留内联
- 资源引用统一带 `?v=构建时间戳` 防缓存（含 `<link rel="icon">`，2026-10-11 补齐）；
  改 CSS/JS 后必须重新 build_site.py
- logo/图标：优先用户源图 —— `assets_src/logo_source.png` 存在时，`gen_logo.py`
  由它派生 `logo.png`（居中裁方、保持原分辨率）与 `favicon.png`（64），重跑不会覆盖
  用户 logo；源图不存在时回落纯几何绘制（4x 超采样）。站点 header 的 `.logo` 出
  `border-radius:12px` 圆角贴纸观感（admin 品牌头 10px 同语言）

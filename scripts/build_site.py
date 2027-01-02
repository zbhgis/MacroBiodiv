#!/usr/bin/env python3
"""MacroBiodiv 静态站生成器：读 meta/papers.json → 生成 site/ 纯静态站点。

用法：
    python scripts/build_site.py              # 生产构建（数据随 GitHub 仓走）

产出：
    site/index.html                文献库首页（卡片网格 + 分页 + 搜索 + 多维筛选 + 排序）
    site/{id}/index.html           每篇文献详情页（完整信息 + BibTeX + 上/下一篇）
    site/search/index.html         全站搜索独立页（结果行带命中高亮，任意终端可用）
    site/assets/style.css          样式（源 assets_src/style.css，构建时原样写出）
    site/assets/papers.js          分页/筛选/排序 + 统计打点 + BibTeX 复制
                                   （源 assets_src/papers.js，头部构建期注入 window.MBD 配置）
    site/assets/papers-data.js     全量文献元数据（首页网格与搜索页共用）
    site/assets/weekly-data.js     每周速递各期全文（仅 /search/ 页注入，供周报内容检索）
    site/assets/image-lightbox.js  零依赖图片灯箱（详情页与周报文章页注入，源 assets_src/）
    site/assets/article-toc.js     文章目录（桌面侧栏高亮 + 移动端抽屉，同上两种页面注入）
    site/assets/stats-data.js      全站统计数据（英文原文与分面字段，仅 /statistics/ 页注入）
    site/assets/stats.js           全站统计客户端聚合（筛选 → 图表重算，仅 /statistics/ 页注入）
    site/assets/img-fallback.js    外链图多源降级 + 封面占位（head 同步加载，全部页面）
    site/assets/rss.js             RSS 配置页交互（/rss/ 页注入，base 经 .rscp[data-base] 传入）

设计要点（样式与交互框架照搬 GeoSciPlot，把图片瀑布流换成文献信息卡片）：
  · 顶部菜单栏（.mnav）：sticky 毛玻璃，移植主站 zbhgis.com 的 header；全部页面由
    page_shell 统一注入；左站点名 / 右导航组（每周速递 · 全站统计 · 工具▾ 纯 CSS 下拉）
  · 详情页为公众号推文式排版（对齐「浩瀚地学」文献精选推文实测规格）：窄栏 677px、
    居中标题块 + accent 通栏底线、左竖线节标题（1.信息/2.摘要/3.图表/4.引用）、
    「字段名：值」字段行、摘要 15px/1.8 左对齐、图表图片淡蓝光晕
  · 首屏卡片由 Python 直接输出静态 HTML（对爬虫/AI 引擎友好），翻页与筛选改由 JS 渲染
  · 筛选维度：标签 / 期刊 / 发表日期区间（按论文发表时间，不是收录时间）
  · 排序：发表 新→旧（默认）/ 旧→新 / 随机（每次点「随机」重新洗牌；
    cited_by 仅随抓取入库存档，管理端与站点均不展示）
  · 文献 id = DOI（小写）sha1 前 10 位，详情页目录与 id 一致
  · 封面图（可选字段 cover）：源文件 assets_src/covers/{id}.{ext}（admin.py 上传落盘），
    构建时整体拷到 site/assets/covers/；卡片出 16:9 通栏顶图，详情页作者行下出大图，
    并写入 og:image 与 ScholarlyArticle JSON-LD 的 image（链接分享出封面卡片）
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import shutil
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_doi import to_bibtex  # noqa: E402
from img_dims import cover_size  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CFG_PATH = ROOT / "site.config.json"
PAPERS_JSON = ROOT / "meta" / "papers.json"
WKDIMS_JSON = ROOT / "meta" / "wk-img-dims.json"   # 周报正文图尺寸探测缓存
SITE = ROOT / "site"

PAGE_SIZE = 30
# 兜底版本号（构建时间戳）：仅 asset_ver 找不到部署文件时使用。
# ?v= 必须保证「内容一变 URL 就变」（GeoSciPlot 踩过旧脚本配新数据的坑），
# 但全站统一时间戳会让没改的文件缓存也全失效，故实际版本号按内容 hash。
BUILD_VER = str(int(time.time()))

# asset_ver 缓存：一次构建内同一文件只读一次
_VERS: dict[str, str] = {}


def asset_ver(name: str) -> str:
    """按 site/assets/ 部署文件内容取版本号（sha1 前 8 位）：内容不变 → ?v= 不变
    → 浏览器缓存跨发布继续命中。papers.js 等构建期注入配置的产物以最终内容为准，
    所以必须在资源写盘之后、页面渲染期间调用（main() 的编排恰好是这个顺序）。"""
    v = _VERS.get(name)
    if v is None:
        f = SITE / "assets" / name
        v = hashlib.sha1(f.read_bytes()).hexdigest()[:8] if f.is_file() else BUILD_VER
        _VERS[name] = v
    return v

DEFAULT_CFG = {
    "title": "MacroBiodiv",
    "subtitle": "宏观生物多样性文献库",
    "lede": "收集宏观生态与生物多样性领域公开发表的文献基本信息。",
    "repo": "MacroBiodiv",
    "branch": "main",
    "owner": "zbhgis",
    "tracker": "/api/v1/track",
    "api": "",
    "site_url": "",                  # 如 https://macrobiodiv.zbhgis.com，用于 og:url / sitemap
    "server": {"host": "", "webroot": "/var/www/macrobiodiv"},
}

# 五站统一图谱清单：@id / name / url 与各站 WebSite 节点一一对应，供 Person.owns 引用
SITE_NETWORK = [
    {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website",
     "name": "浩瀚地学", "url": "https://www.zbhgis.com/"},
    {"@type": "WebSite", "@id": "https://geosciplot.zbhgis.com/#website",
     "name": "GeoSciPlot", "url": "https://geosciplot.zbhgis.com/"},
    {"@type": "WebSite", "@id": "https://macrobiodiv.zbhgis.com/#website",
     "name": "MacroBiodiv", "url": "https://macrobiodiv.zbhgis.com/"},
    {"@type": "WebSite", "@id": "https://article.zbhgis.com/#website",
     "name": "浩瀚地学 · 文章", "url": "https://article.zbhgis.com/"},
    {"@type": "WebSite", "@id": "https://works.zbhgis.com/#website",
     "name": "HAN — Work", "url": "https://works.zbhgis.com/"},
]

# 作者实体：与主站 /about 的 Person 共用同一 @id、URL 与 sameAs，把子域内容归因到
# 同一作者（E-E-A-T / GEO）。站点是品牌，publisher 仍用 Organization。
AUTHOR_LD = {
    "@type": "Person",
    "@id": "https://www.zbhgis.com/about#person",
    "name": "浩瀚地学",
    "alternateName": "zbhgis 浩瀚地学",
    "url": "https://www.zbhgis.com/about",
    "image": "https://www.zbhgis.com/avatar.jpg",
    "knowsAbout": [
        "遥感", "GIS", "Python", "Java", "Agent", "地学", "ENVI", "SNAP", "Sentinel",
        "Landsat", "ArcGIS", "Arcpy", "GEE", "MaxEnt", "生物多样性", "地理数据可视化",
        "机器学习", "深度学习", "Next.js", "FastAPI",
    ],
    "sameAs": ["https://github.com/zbhgis", "https://zbhgis.github.io",
               "https://zbhgis.blog.csdn.net"],
    "owns": SITE_NETWORK,
}


def load_cfg() -> dict:
    cfg = dict(DEFAULT_CFG)
    if CFG_PATH.exists():
        cfg.update(json.loads(CFG_PATH.read_text(encoding="utf-8")))
    return cfg


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def haystack(p: dict) -> str:
    """检索用全文字段（小写拼接）—— 覆盖全站内容：标题 / 作者 / DOI / 期刊 /
    关键词 / 标签 / 备注 / 摘要全文等，对齐 GeoSciPlot「全站搜索」的口径。"""
    return " ".join(filter(None, [
        p.get("id", ""),
        p.get("doi") or "",
        p.get("title") or "",
        p.get("subtitle") or "",
        p.get("title_zh") or "",
        " ".join(p.get("authors") or []),
        p.get("journal") or "",
        p.get("journal_short") or "",
        str(p.get("year") or ""),
        p.get("published") or "",
        p.get("added") or "",
        p.get("note") or "",
        p.get("publisher") or "",
        p.get("type") or "",
        p.get("article_type") or "",   # 体裁可搜（如 Perspective / Review）
        " ".join(p.get("keywords") or []),
        " ".join(p.get("tags") or []),
        p.get("abstract") or "",
        p.get("abstract_zh") or "",
    ])).lower()


def authors_preview(authors: list, n: int = 3) -> str:
    """卡片作者行：前 n 位 + et al.。"""
    if not authors:
        return "—"
    if len(authors) <= n + 1:
        return ", ".join(authors)
    return ", ".join(authors[:n]) + " et al."


def journal_badge(p: dict) -> str:
    """期刊徽章缩写：优先 journal_short（Crossref short-container-title）。
    各出版社入库的点号风格不一（Nat. Clim. Chang. vs Nat Commun），显示层统一
    去点（NLM 风格，与全站多数一致）；数据层已做一次迁移，这里兜底新入库条目。"""
    s = (p.get("journal_short") or p.get("journal") or "").strip()
    return s.replace(".", "") if s else ""


def sort_items(items: list) -> list:
    """站点统一顺序：发表日期 新→旧，同日期按 id 升序 —— 与 site.js 默认排序
    完全一致（静态首屏 = JS 默认渲染），详情页上一篇/下一篇也按这个顺序走。"""
    return sorted(sorted(items, key=lambda p: p.get("id") or ""),
                  key=lambda p: p.get("published") or "", reverse=True)


# ── 前端源码外置于 assets_src/（与 GeoSciPlot 同构）：改样式/脚本直接编辑
#    assets_src/style.css 与 assets_src/papers.js，改完重跑本脚本即可（?v= 防缓存）。
#    papers.js 构建时会在头部注入 window.MBD 配置（见 main），源文件本身不含配置
ASSETS_SRC = ROOT / "assets_src"
CSS = (ASSETS_SRC / "style.css").read_text(encoding="utf-8")
JS = (ASSETS_SRC / "papers.js").read_text(encoding="utf-8")


def page_shell(cfg: dict, title: str, body: str, depth: int = 0, gh_url: str = "",
               description: str = "", path: str = "", og_type: str = "website",
               og_image: str = "", bare: bool = False, rstyle: str = "",
               extra_assets: list[str] | None = None, noindex: bool = False,
               keywords: str = "", og_article: dict | None = None,
               og_image_alt: str = "", en_path: str = "", extra_head: str = "") -> str:
    up = "../" * depth          # depth=2（weekly 文章页）需要 ../../，此前按布尔少了一级
    gh = gh_url or "https://github.com/{}/{}".format(
        cfg.get("owner") or "OWNER", cfg["repo"])
    desc = description or f"{cfg['subtitle']} —— {cfg['lede']}"
    # Open Graph：配置了 site_url 才输出，链接分享（微信/Telegram/X）出卡片；
    # 有封面图时附 og:image（分享卡片带封面，og:image 需绝对 URL）
    base = (cfg.get("site_url") or "").rstrip("/")
    og = ""
    twitter = ""
    canonical = ""
    if base:
        # 无封面页（首页/搜索/统计/关于/无封面文献）的 og:image 用站点 logo 兜底：
        # 分享卡片无图就是灰底块，logo 虽非 1200×630 最佳比例但能辨识站点
        if not og_image:
            og_image = f"{base}/assets/logo.png?v={asset_ver('logo.png')}"
        og_rows = [
            f'<meta property="og:title" content="{esc(title)}">',
            f'<meta property="og:description" content="{esc(desc[:200])}">',
            f'<meta property="og:type" content="{esc(og_type)}">',
            f'<meta property="og:url" content="{esc(base + path)}">',
            f'<meta property="og:site_name" content="{esc(cfg["title"])}">',
            '<meta property="og:locale" content="zh_CN">',
        ]
        if og_image:
            og_rows.append(f'<meta property="og:image" content="{esc(og_image)}">')
            og_rows.append(f'<meta property="og:image:alt" content="{esc(og_image_alt or title)}">')
        # article:* 是 og:type=article 的配套语义（分享卡片与 AI 引擎都读发布时间/栏目/标签）；
        # 值由调用方按页面给出，不在这里猜
        if og_type == "article" and og_article:
            if og_article.get("published"):
                og_rows.append('<meta property="article:published_time" content="'
                               f'{esc(og_article["published"])}">')
            if og_article.get("modified"):
                og_rows.append('<meta property="article:modified_time" content="'
                               f'{esc(og_article["modified"])}">')
            if og_article.get("section"):
                og_rows.append(f'<meta property="article:section" content="{esc(og_article["section"])}">')
            for _t in (og_article.get("tags") or [])[:8]:
                og_rows.append(f'<meta property="article:tag" content="{esc(_t)}">')
        og = "\n".join(og_rows)
        # Twitter/X 卡片：全部从上面的 OG 值派生，不引入第二套数据（无图退摘要卡）
        tw_card = "summary_large_image" if og_image else "summary"
        tw_rows = [f'<meta name="twitter:card" content="{tw_card}">',
                   f'<meta name="twitter:title" content="{esc(title)}">',
                   f'<meta name="twitter:description" content="{esc(desc[:200])}">']
        if og_image:
            tw_rows.append(f'<meta name="twitter:image" content="{esc(og_image)}">')
        twitter = "\n".join(tw_rows)
        # canonical 与 og:url 同值：多入口/带参数访问时搜索引擎只认这一份
        canonical = f'<link rel="canonical" href="{esc(base + path)}">'
    # GEO：每页 head 声明 llms.txt / llms-full.txt，AI 引擎从任意落地页都能发现
    # 语义索引；llms.txt 内部再指向全文
    if base:
        llms_links = (f'\n<link rel="alternate" type="text/plain" href="{esc(base + "/llms.txt")}" title="llms.txt">'
                      f'\n<link rel="alternate" type="text/plain" href="{esc(base + "/llms-full.txt")}" title="llms-full.txt">'
                      f'\n<link rel="alternate" type="text/plain" href="{esc(base + "/llms-en.txt")}" title="llms-en.txt">')
    else:
        llms_links = (f'\n<link rel="alternate" type="text/plain" href="{up}llms.txt" title="llms.txt">'
                      f'\n<link rel="alternate" type="text/plain" href="{up}llms-full.txt" title="llms-full.txt">'
                      f'\n<link rel="alternate" type="text/plain" href="{up}llms-en.txt" title="llms-en.txt">')
    # hreflang：只有已有英文对应页的中文页才声明 hreflang（首页 / 关于本站 /
    # 有英文记录的文献详情页），其余中文页不虚构配对
    alternates = ""
    if base and en_path:
        alternates = (f'\n<link rel="alternate" hreflang="zh-CN" href="{esc(base + path)}">'
                      f'\n<link rel="alternate" hreflang="en" href="{esc(base + en_path)}">'
                      f'\n<link rel="alternate" hreflang="x-default" href="{esc(base + path)}">')
    elif base and path == "/":
        alternates = (f'\n<link rel="alternate" hreflang="zh-CN" href="{esc(base)}/">'
                      f'\n<link rel="alternate" hreflang="en" href="{esc(base)}/en/">'
                      f'\n<link rel="alternate" hreflang="x-default" href="{esc(base)}/">')
    elif base and path == "/about/":
        alternates = (f'\n<link rel="alternate" hreflang="zh-CN" href="{esc(base)}/about/">'
                      f'\n<link rel="alternate" hreflang="en" href="{esc(base)}/en/about/">'
                      f'\n<link rel="alternate" hreflang="x-default" href="{esc(base)}/about/">')
    # theme-color 与 :root token 同值（深 #0d1117 / 浅 #fff）。默认全暗色：地址条
    # 固定深色跟随页面默认，访客手动切浅色时由 papers.js 同步改写（此前按系统
    # 双值输出，浅色系统手机上是「暗页面 + 浅地址条」的错配）；apple-touch-icon
    # 复用 favicon.png；
    # RSS 双源自动发现（2026-10-14 起双 feed：文献更新 atom.xml / 周报更新 weekly.xml，
    # 均为构建期生成的 Atom，口径收敛到最近 3 期）——阅读器贴域名即可发现两源
    feed_href = (base + "/atom.xml") if base else f"{up}atom.xml"
    wk_feed_href = (base + "/weekly.xml") if base else f"{up}weekly.xml"
    head_extra = "\n".join([
        '<meta name="theme-color" content="#07080a" id="themeColorMeta">',
        f'<link rel="apple-touch-icon" href="{up}assets/favicon.png?v={asset_ver("favicon.png")}">',
        f'<link rel="alternate" type="application/atom+xml" '
        f'title="{esc(cfg["title"])} · 文献更新" href="{esc(feed_href)}">',
        f'<link rel="alternate" type="application/atom+xml" '
        f'title="{esc(cfg["title"])} · 每周速递更新" href="{esc(wk_feed_href)}">',
    ] + ([f'<meta name="keywords" content="{esc(keywords)}">'] if keywords else []))
    if extra_head:
        head_extra += "\n" + extra_head
    # ── 顶部菜单栏：全部页面共用，样式对齐主站 zbhgis.com（v3-nav 同源）。
    #    左站点名 / 右导航组：每周速递（/weekly/）· 全站统计（/statistics/，按 path 标 active）
    #    · 更多▾ 下拉（hover / focus-visible 展开，纯 CSS；固定四项：主站 / 文章 / 工具 / 关于）。
    #    菜单项与下拉项均带主站同款 14/15px stroke 图标；≤640px 转 details 汉堡 ──
    is_weekly = path.startswith("/weekly")
    is_stats = path.startswith("/statistics")
    is_about = path.startswith("/about")
    is_rss = path.startswith("/rss")
    cur_w = ' aria-current="page"' if is_weekly else ''
    cur_s = ' aria-current="page"' if is_stats else ''
    cur_a = ' aria-current="page"' if is_about else ''
    cur_r = ' aria-current="page"' if is_rss else ''
    ico_send = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/></svg>')
    ico_chart = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 20V10M12 20V4M6 20v-4"/></svg>')
    ico_info = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>')
    ico_rss = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1" fill="currentColor" stroke="none"/></svg>')
    # 「工具」下拉（与主站 / GeoSciPlot 同口径）：工具箱 → GeoSciPlot → MacroBiodiv
    ico_tools = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>')
    ico_mb = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>')
    # GeoSciPlot 图标与主站「工具」菜单同款（图片样式：方框 + 圆点 + 山形）
    ico_geosci = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/></svg>')
    ico_article = ('<svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/></svg>')
    nav = f"""<header class="mnav">
<nav class="mnav-in">
<div class="mnav-crumbs">
<span class="mnav-pre"><a href="https://www.zbhgis.com/" rel="noopener" target="_blank">浩瀚地学</a><span class="mnav-sep" aria-hidden="true">/</span><a href="https://www.zbhgis.com/tools" rel="noopener" target="_blank">工具箱</a><span class="mnav-sep" aria-hidden="true">/</span></span>
<a class="mnav-brand" href="/">{esc(cfg['title'])}</a>
</div>
<ul class="mnav-links">
<li><a class="mnav-link" data-active="{str(is_rss).lower()}" href="/rss/"{cur_r}>RSS 订阅</a></li>
<li><a class="mnav-link" data-active="{str(is_weekly).lower()}" href="/weekly/"{cur_w}>每周速递</a></li>
<li><a class="mnav-link" data-active="{str(is_stats).lower()}" href="/statistics/"{cur_s}>全站统计</a></li>
<li><a class="mnav-link" data-active="{str(is_about).lower()}" href="/about/"{cur_a}>关于本站</a></li>
<li><a class="mnav-link" href="{en_path or '/en/'}" hreflang="en" lang="en">EN</a></li>
<li class="mnav-more" data-open="false"><button type="button" class="mnav-link mnav-more-trigger" aria-haspopup="true" aria-expanded="false">更多<svg class="mnav-more-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M6 9l6 6 6-6"/></svg></button><ul class="mnav-dd mnav-more-dd"><li><a href="https://www.zbhgis.com/" target="_blank" rel="noopener"><svg class="mnav-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/></svg>主站</a></li><li><a href="https://article.zbhgis.com/" target="_blank" rel="noopener">{ico_article}文章</a></li><li><a href="https://www.zbhgis.com/tools" target="_blank" rel="noopener">{ico_tools}工具</a></li><li><a href="https://www.zbhgis.com/about" target="_blank" rel="noopener">{ico_info}关于</a></li></ul></li>
</ul>
<details class="mnav-m">
<summary class="mnav-icon" title="菜单" aria-label="打开菜单"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></summary>
<ul class="mnav-dd">
<li><a href="/rss/"{cur_r}>RSS 订阅</a></li>
<li><a href="/weekly/"{cur_w}>每周速递</a></li>
<li><a href="/statistics/"{cur_s}>全站统计</a></li>
<li><a href="/about/"{cur_a}>关于本站</a></li>
<li><a href="{en_path or '/en/'}" hreflang="en" lang="en">English</a></li>
<li class="mnav-dd-sep" role="separator"></li>
<li><a href="https://www.zbhgis.com/" rel="noopener" target="_blank">主站</a></li>
<li><a href="https://article.zbhgis.com/" rel="noopener" target="_blank">文章</a></li>
<li><a href="https://www.zbhgis.com/tools" rel="noopener" target="_blank">工具</a></li>
<li><a href="https://www.zbhgis.com/about" rel="noopener" target="_blank">关于</a></li>
</ul>
</details>
</nav>
</header>
<script>(function(){{var m=document.querySelector(".mnav-more");if(!m)return;var b=m.querySelector(".mnav-more-trigger");function set(o){{m.setAttribute("data-open",o?"true":"false");b.setAttribute("aria-expanded",o?"true":"false");}}b.addEventListener("click",function(e){{e.stopPropagation();set(m.getAttribute("data-open")!=="true");}});document.addEventListener("click",function(e){{if(!m.contains(e.target))set(false);}});document.addEventListener("keydown",function(e){{if(e.key==="Escape")set(false);}});}})();</script>"""
    # bare=True（每周速递等全宽页面）：正文不进 .wrap（自带容器），仅 footer 包一层
    fab = f"""<div class="fab"><a class="tbtn" href="{up}search/" title="全站搜索" aria-label="全站搜索"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2 14 14"/></svg></a><a class="tbtn" href="/" title="返回 Home（文献库首页）" aria-label="返回 Home"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 8 8 3l5.5 5M4 7v6h8V7"/></svg></a><a class="tbtn" href="{gh}" rel="noopener" target="_blank" title="在 GitHub 查看仓库（数据与索引）"><svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg></a><button type="button" class="tbtn tbtn-fs" id="fsBtn" title="字号：标准">A</button><button type="button" class="tbtn" id="themeBtn" title="切换明暗主题" aria-label="切换明暗主题"><svg class="ic-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3.6"/><path d="M12 2.8v2.2m0 14v2.2M21.2 12H19M5 12H2.8m14.5 6.2-1.6-1.6M8.3 8.3 6.7 6.7m10.8 0-1.6 1.6M8.3 15.7l-1.6 1.6"/></svg><svg class="ic-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.354 15.354A9 9 0 0 1 8.646 3.646 9.003 9.003 0 0 0 12 21a9.003 9.003 0 0 0 8.354-5.646z"/></svg></button><button type="button" class="tbtn" id="topBtn" title="回到顶部" aria-label="回到顶部"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 13.5v-9M4.5 8 8 4.5 11.5 8"/></svg></button></div>"""
    foot = f"""<footer class="site">
  <span>{esc(cfg['title'])} · {esc(cfg['subtitle'])}</span>
  <span><a href="https://github.com/{esc(cfg.get('owner') or 'OWNER')}/{esc(cfg['repo'])}" rel="noopener">GitHub 仓库</a> · 元数据来自 Crossref / OpenAlex · 版权归原出版方</span>
</footer>"""
    inner = f"""{fab}
<div class="wrap">
{body}
{foot}
</div>""" if not bare else f"""{fab}
{body}
<div class="wrap">
{foot}
</div>"""
    # 渲染样式偏好（仅文章详情类页面传入）：先读 localStorage，无则用页面默认，
    # 在 <head> 里就设好 html[data-rstyle]，避免正文样式闪烁
    rstyle_head = ""
    if rstyle:
        rstyle_head = (f'<script>try{{var r=localStorage.getItem("mbd-rstyle");'
                       f'document.documentElement.setAttribute("data-rstyle",r||"{rstyle}")}}'
                       f'catch(e){{document.documentElement.setAttribute("data-rstyle","{rstyle}")}}</script>')
    # 大图预览与摘要长度放开：文献库/周报都靠图表与摘要被检索到；
    # noindex 页（404）不能同时声明 index
    robots_meta = ('<meta name="robots" content="noindex">' if noindex else
                   '<meta name="robots" content="index, follow, max-image-preview:large,'
                   ' max-snippet:-1, max-video-preview:-1">')
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots_meta}
{og}
{canonical}{alternates}
{twitter}
{llms_links}
{head_extra}
<link rel="stylesheet" href="{up}assets/style.css?v={asset_ver('style.css')}">
<link rel="icon" type="image/png" href="{up}assets/favicon.png?v={asset_ver('favicon.png')}">
<script>try{{var t=localStorage.getItem("mbd-theme");if(t)document.documentElement.setAttribute("data-theme",t)}}catch(e){{}}</script>
<script>try{{var f=localStorage.getItem("mbd-fs");if(f)document.documentElement.setAttribute("data-fs",f)}}catch(e){{}}</script>
<!-- 外链图多源降级（assets_src/img-fallback.js）：head 同步外链脚本，parser-blocking
     执行时机与内联等价（先于正文图片），捕获阶段 error 监听才能接到首张失败图。
     渲染路径的防闪烁小脚本（主题/字号/rstyle/STATE_PRESTATE）刻意保持内联——
     它们必须在首帧前同步执行，外置反而引入额外请求与闪烁窗口 -->
<script src="{up}assets/img-fallback.js?v={asset_ver('img-fallback.js')}"></script>
{rstyle_head}
</head>
<body>
{nav}
{inner}
{"".join(f'<script src="{up}assets/{a}?v={asset_ver(a)}"></script>' for a in (extra_assets or []))}
<script src="{up}assets/papers.js?v={asset_ver('papers.js')}"></script>
<script src="{up}assets/motion.js?v={asset_ver('motion.js')}"></script>
<!-- 图片灯箱（同源移植 GeoSciPlot，样式随模块注入）：仅详情页/周报文章页引入
     image-lightbox.js，其余页面 window.ImageLightbox 未定义，此行 if 守卫安全跳过。
     挂 body 统一接管：链接内图（首页/搜索卡片封面）默认不劫持维持跳转，
     详情页 .p-cover 封面与周报正文图表图参与；菜单栏 brand logo 排除 -->
<script>try{{if(window.ImageLightbox)window.ImageLightbox.attachImageLightbox(document.body,{{exclude:".mnav-brand img"}})}}catch(e){{}}</script>
</body>
</html>
"""


def chips(values: Counter, key: str) -> str:
    """多选 chips（正向选择语义，2026-10-14 与 RSS 配置页统一）：默认全不选
    （aria-pressed=false），点击=选中该标签（选中值之间 OR = 只显示命中项），
    全选/反选 独立一排收尾（GeoSciPlot 同款）；计数徽标 <i class="n">
    （mini 胶囊、定宽防跳动）。两排同容器 —— papers.js 的容器级事件委托
    与 querySelectorAll 不受嵌套行影响。"""
    items = []
    for name, n in sorted(values.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        items.append(f'<button type="button" class="chip" data-v="{esc(name)}" aria-pressed="false">{esc(name)}<i class="n">{n}</i></button>')
    return (f'<div class="chips" data-key="{key}">\n'
            f'  <div class="chips-row">\n    ' + "\n    ".join(items) + '\n  </div>\n'
            f'  <div class="chips-row chips-act-row">\n'
            f'    <button type="button" class="chip chip-act" data-act="all">全选</button>\n'
            f'    <button type="button" class="chip chip-act" data-act="invert">反选</button>\n'
            f'  </div>\n'
            f'</div>')


def filter_row(label: str, inner: str) -> str:
    return f'<div class="fgroup"><span class="flabel">{esc(label)}</span>{inner}</div>'


def display_title(p: dict) -> str:
    """卡片/搜索结果的主展示标题：中文优先，无中文回落英文。"""
    return (p.get("title_zh") or "").strip() or (p.get("title") or "").strip()


RSTYLE_DOTS = (
    ("plain", "普通样式：系统色，标题无装饰", "rst-dot-plain"),
    ("accent", "强调样式：蓝色渲染", "rst-dot-accent"),
    ("green", "强调样式：绿色渲染", "rst-dot-green"),
    ("purple", "强调样式：淡紫渲染", "rst-dot-purple"),
    ("orange", "强调样式：橘色渲染", "rst-dot-orange"),
)


def rstyle_toggle(default: str) -> str:
    """渲染颜色切换按钮（五枚小圆点）：透明斜杠圈=plain（系统色无装饰），
    蓝/绿/淡紫/橘实心圈=对应强调色。点击写 localStorage 并刷新；
    aria-pressed 由服务端按页面默认渲染，papers.js 按用户实际偏好修正。"""
    btns = "".join(
        f'<button type="button" class="rst-btn" data-rs="{v}" title="{t}"'
        f' aria-pressed="{str(default == v).lower()}"><i class="rst-dot {c}"></i></button>'
        for v, t, c in RSTYLE_DOTS)
    return (f'<span class="rstyle" role="group" aria-label="渲染颜色切换">{btns}</span>')


def alt_title(p: dict) -> str:
    """悬停提示用的另一种语言标题（主展示是中文时给英文原题，反之给中文）。"""
    zh = (p.get("title_zh") or "").strip()
    en = (p.get("title") or "").strip()
    return en if display_title(p) == zh and en else (zh if zh else "")


_TYPE_FALLBACK = {
    "journal-article": "Article", "book-chapter": "Book Chapter",
    "proceedings-article": "Conference Paper", "preprint": "Preprint",
    "report": "Report", "posted-content": "Preprint",
}


def display_type(p: dict) -> str:
    """文章体裁：优先大模型判定的出版社惯例标签（article_type），
    缺失时回落 Crossref 类型映射。"""
    at = (p.get("article_type") or "").strip()
    if at:
        return at
    return _TYPE_FALLBACK.get(p.get("type", ""), "")


_NAME_PARTICLES = {"de", "van", "von", "del", "della", "di", "da", "la", "le",
                   "du", "ten", "ter", "der", "den", "el", "bin", "ibn"}


_NAME_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}


def _cite_author(name: str) -> str:
    """『Hiroshi Sumata』→『Sumata H』（GB/T 7714 风格，末词为姓）；
    姓氏粒子词（de/van/von…）并入姓：『Laura de Steur』→『de Steur L』；
    名后缀（Jr./III…）先剥掉：『Robert F. Spielhagen Jr.』→『Spielhagen R F』。"""
    parts = [p for p in name.strip().split() if p.lower() not in _NAME_SUFFIXES]
    if not parts:
        return name.strip()
    if len(parts) == 1:
        return parts[0]
    i = len(parts) - 2
    while i > 0 and parts[i].lower() in _NAME_PARTICLES:
        i -= 1
    family = " ".join(parts[i + 1:])
    initials = " ".join(p[0] for p in parts[:i + 1])
    return (family + " " + initials).strip()


def citation(p: dict) -> str:
    """GB/T 7714 风格引用串（展示用，中文学术习惯）。"""
    auth = p.get("authors") or []
    if auth:
        if len(auth) <= 3:
            auth_s = ", ".join(_cite_author(a) for a in auth)
        else:
            auth_s = ", ".join(_cite_author(a) for a in auth[:3]) + ", et al"
        auth_s += ". "
    else:
        auth_s = ""
    s = f"{auth_s}{p.get('title', '')}"
    vp = _volume_pages(p)
    tail = p.get("year") or ""
    if vp:
        tail = f"{tail}, {vp}" if tail else vp      # 年份缺失时卷期页顶上，不出悬空逗号
    if p.get("journal"):
        s += "[J]. " + p["journal"] + (", " + tail if tail else "") + "."
    else:
        s += "."
        if tail:
            s += " " + tail + "."
    if p.get("doi"):
        s += f" DOI: {p['doi']}."
    elif not s.endswith("."):
        s += "."
    return s


def cover_src(cover: str, up: str = "") -> str:
    """cover 字段兼容两种取值：本地相对路径（assets/ 下）或完整外链 URL。
    外链原样返回（前端 __imgFallback 已提供 jsdelivr 多源降级），
    本地路径拼资产前缀并带 ?v= 防缓存。空 cover 返回空串：调用方（静态
    card_html / papers.js 的 cv 分支）各自落到无封面占位符——若拼成
    "assets/?v=…" 会成为每个无封面卡片一张必 404 的死图。"""
    c = (cover or "").strip()
    if not c:
        return ""
    if c.startswith(("http://", "https://")):
        return c
    prefix = up if up else "/"
    return f"{prefix}assets/{c}?v={asset_ver(c)}"


def card_html(p: dict) -> str:
    """首页瀑布流卡片（GeoSciPlot 同源语言）：封面图 + 类型/期刊徽章 + 标题。
    无封面输出期刊缩写占位块，保证瀑布流版式成立。"""
    jb = journal_badge(p) or "—"
    ty = display_type(p)
    ty_html = f'<span class="c-ty" title="{esc(ty)}">{esc(ty)}</span>' if ty else ''
    alt = alt_title(p)
    tip = esc(alt) if alt else esc(p.get('title'))
    cov = (p.get("cover") or "").strip()
    ctb = (p.get("cover_thumb") or "").strip()
    if ctb and not ctb.startswith(("http://", "https://", "//")):
        ctb = "/" + ctb.lstrip("/")
    ctw, cth = p.get("cover_thumb_w") or 0, p.get("cover_thumb_h") or 0
    dims = f' width="{ctw}" height="{cth}"' if ctw and cth else ""
    # alt 带题名（此前全是「封面图」——图片检索与无障碍都拿不到信息，截 40 字防超长中文标题）
    alt_cov = esc((display_title(p) or p.get("title") or "封面图")[:40])
    if ctb:
        # 缩略外链优先（图床 webp，30-60KB）；width/height 预留位 + 「加载中」占位层；
        # data-full 供加载失败时回退原图外链
        cov_html = (f'\n  <span class="c-covbox"><img class="c-cov" src="{esc(ctb)}"'
                    f' data-full="{esc(cover_src(cov))}"{dims} alt="《{alt_cov}》封面图" loading="lazy"></span>')
    elif cov:
        lw, lh = cover_size(cov, ROOT) or (0, 0)
        cdims = f' width="{lw}" height="{lh}"' if lw and lh else ""
        cov_html = (f'\n  <span class="c-covbox"><img class="c-cov" src="{esc(cover_src(cov))}"{cdims}'
                    f' alt="《{alt_cov}》封面图" loading="lazy" decoding="async"></span>')
    else:
        cov_html = f'\n  <span class="c-ph">{esc(jb)}</span>'
    return f"""<a class="card" href="{esc(p['id'])}/" title="{tip}">{cov_html}
  <span class="c-cap"><span class="c-meta">{ty_html}<span class="c-j" title="{esc(p.get('journal') or '')}">{esc(jb)}</span></span>
  <span class="c-t">{esc(display_title(p))}</span></span>
</a>"""


# 筛选控件首帧预置：静态 HTML 把全部控件写成默认态（新到旧按下、chips 全选、
# 输入框留空、面板展开），papers.js 加载后才按「URL 参数 > localStorage 偏好」纠正
# ——慢网下能看到一瞬间默认态再跳变（?sort=rand 分享链接、收起过筛选面板等场景实测）。
# STATE_PRESTATE 内联脚本紧跟 sortseg 输出、解析期同步执行（先于卡片网格绘制），
# 按与 papers.js 相同的优先级预置各控件状态消除闪烁；不写 localStorage，
# 「URL 排序仅本次生效、不改写对方偏好」的语义保持不变
STATE_PRESTATE = """<script>(function(){try{
var P=new URLSearchParams(location.search);
var col=false;try{col=localStorage.getItem("mbd-filters")==="hidden"}catch(e){}
if(col){var fb=document.getElementById("filters");if(fb)fb.setAttribute("hidden","");
var fbB=document.getElementById("filterBtn");if(fbB){fbB.textContent="筛选 ▾";
fbB.setAttribute("aria-expanded","false")}}
var q=P.get("q");if(q){var qi=document.getElementById("q");if(qi)qi.value=q;
var sq=document.getElementById("spage-q");if(sq)sq.value=q}
["from","to"].forEach(function(k){var v=P.get(k);if(v){
var el=document.getElementById("f-"+k);if(el)el.value=v}});
["tag","journal","type"].forEach(function(k){var t=P.get(k);if(t){var names=t.split("|");
document.querySelectorAll('#filters .chips[data-key="'+k+'"] button.chip[data-v]')
.forEach(function(b){b.setAttribute("aria-pressed",
String(names.indexOf(b.getAttribute("data-v"))>-1))})}});
var v=P.get("sort"),ok=["pub","pub_asc","rand"];
if(ok.indexOf(v)<0){v=null;try{v=localStorage.getItem("mbd-sort2")}catch(e){}
if(ok.indexOf(v)<0)v=null}
if(v)document.querySelectorAll("#sortseg button").forEach(function(b){
b.setAttribute("aria-pressed",String(b.getAttribute("data-sort")===v))})
}catch(e){}})();</script>"""


def fx_ticker(pairs: list[tuple[str, int]]) -> str:
    """首页期刊索引走马灯（装饰层）：取当前收录最多的一批期刊，重复两组无缝滚动。
    标记整体 aria-hidden，不进可索引正文；无数据时不输出。"""
    if not pairs:
        return ""
    cells = "".join(
        f'<span class="fx-ticker-item">{esc(n)}<i>{c}</i></span>'
        f'<span class="fx-ticker-dot" aria-hidden="true"></span>'
        for n, c in pairs)
    group = f'<span class="fx-ticker-group">{cells}</span>'
    return (f'<div class="fx-ticker" aria-hidden="true"><span class="fx-ticker-head">INDEX / 期刊索引</span>'
            f'<div class="fx-ticker-view"><div class="fx-ticker-track">{group}{group}</div></div></div>\n')


def build_index(cfg: dict, items: list) -> str:
    # site_url 提前计算：RSS 弹窗里的绝对 feed URL 也要用（尾处 JSON-LD 同源）
    base = (cfg.get("site_url") or "").rstrip("/")
    tag_counter: Counter = Counter()
    journal_counter: Counter = Counter()
    type_counter: Counter = Counter()
    for p in items:
        for t in p.get("tags", []):
            tag_counter[str(t)] += 1
        j = p.get("journal") or ""
        if j:
            journal_counter[j] += 1
        # 类型 chips 按卡片徽章同口径（display_type：article_type 优先，Crossref
        # 类型映射回落）；全空缺的条目不进 chips —— 筛选语义与期刊/标签一致
        ty = display_type(p)
        if ty:
            type_counter[ty] += 1

    # 首屏静态渲染，其余交给 JS（首屏只输出 PAGE_SIZE 个卡片节点）
    first_page = items[:PAGE_SIZE]

    ghsvg = ('<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
             '<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>')
    # 分页条的内联箭头：尺寸/颜色/位移全交给 .ico 系列 CSS，这里只出几何形状
    pg_ico_l = ('<svg class="ico ico-l" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M10 3 5 8l5 5"/></svg>')
    pg_ico_r = ('<svg class="ico ico-r" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M6 3l5 5-5 5"/></svg>')
    body = f"""<header class="site">
  <p class="kicker">TOOLS · MACROBIODIV</p>
  <h1 class="home-title"><img class="logo" src="assets/logo-sm.png?v={asset_ver('logo-sm.png')}" alt="MacroBiodiv logo">{esc(cfg['title'])}</h1>
  <a class="gh-note" href="https://github.com/{esc(cfg.get('owner') or 'OWNER')}/{esc(cfg['repo'])}" rel="noopener" target="_blank" title="在 GitHub 查看数据与索引">{ghsvg}<span>文献数据存储于 <b>GitHub</b>，访问需具备 <b>GitHub</b> 访问能力（点此查看仓库）</span></a>
  <p class="lede">{esc(cfg['lede'])}</p>
</header>

{fx_ticker(journal_counter.most_common(8))}
<div class="toolbar">
  <span class="searchbox"><svg class="sic" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2 14 14"/></svg><input id="q" class="search" type="search" placeholder="搜索 标题 / 作者 / DOI / 期刊 / 关键词…" autocomplete="off"><button id="qBtn" type="button" title="搜索" aria-label="搜索">搜索</button></span>
  <select id="perpage" aria-label="每页数量">
    <option value="20">每页 20</option>
    <option value="30" selected>每页 30</option>
    <option value="50">每页 50</option>
  </select>
  <button id="filterBtn" class="reset" aria-expanded="true" aria-controls="filters">筛选 ▴</button>
  <button id="reset" class="reset">重置筛选</button>
</div>

<div id="filters">
{filter_row("标签", chips(tag_counter, "tag")) if tag_counter else "<!-- 标签为空：标签行隐藏，管理员在后台补录 tags 后自动出现 -->"}
{filter_row("期刊", chips(journal_counter, "journal"))}
{filter_row("类型", chips(type_counter, "type"))}
{filter_row("时间", '<input type="date" id="f-from" class="dateinp" title="按在线发表（online）日期筛选">\n'
  + ' <span class="flabel" style="min-width:auto">至</span>\n'
  + '<input type="date" id="f-to" class="dateinp" title="按在线发表（online）日期筛选">\n'
  + ' <span class="flabel" style="min-width:auto;margin-left:18px">排序</span>\n'
  + ' <span class="sorter" id="sortseg" role="group" aria-label="排序" style="vertical-align:middle">'
  + '<button type="button" data-sort="pub" aria-pressed="true" title="发表日期 新→旧"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5v8M4.8 7.3 8 10.5l3.2-3.2M3 13.5h10"/></svg><span>新到旧</span></button>'
  + '<button type="button" data-sort="pub_asc" aria-pressed="false" title="发表日期 旧→新"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 13.5v-8M4.8 8.7 8 5.5l3.2 3.2M3 2.5h10"/></svg><span>旧到新</span></button>'
  + '<button type="button" data-sort="rand" aria-pressed="false" title="随机顺序（每次点击重新洗牌）"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 4.5h2.4l6.2 7h2.4M2.5 11.5h2.4l2-2.3M9.6 6.8l1.5-2.3h2.4M12.3 2.9l2.2 1.6-2.2 1.6M12.3 9.9l2.2 1.6-2.2 1.6"/></svg><span>随机</span></button>'
  + '</span>' + STATE_PRESTATE)}
</div>

<main class="grid" id="grid">
{chr(10).join(card_html(p) for p in first_page)}
</main>
<p class="empty" id="empty"{' style="display:block"' if not items else ''}>{'文献库暂无内容 —— 运行 python scripts/admin.py 添加文献' if not items else '没有符合条件的文献'}</p>

<div class="pgbar">
  <button id="prev" type="button" title="上一页">{pg_ico_l}上一页</button>
  <span id="pgnums"></span>
  <button id="next" type="button" title="下一页">下一页{pg_ico_r}</button>
  <span class="info" id="pageinfo">共 {max(1, -(-len(items) // PAGE_SIZE))} 页</span>
</div>

<script>window.MBD_PAGE = {PAGE_SIZE};</script>"""
    # SEO/GEO：首页 title 带中文关键词（只写 "MacroBiodiv" 时，搜"宏观生物多样性
    # 文献库"在 title 上无命中）；附站点级 WebSite JSON-LD，中英双名都给引擎。
    ld_site = ""
    if base:
        ld = {
            "@context": "https://schema.org", "@type": "WebSite",
            "@id": base + "/#website",
            "name": cfg["title"], "alternateName": cfg["subtitle"],
            "url": base, "description": cfg["lede"], "inLanguage": "zh-CN",
            # 站点隶属主站五站网络；publisher 挂主站同一 Person（含 owns 五站清单）
            "isPartOf": {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website",
                         "name": "浩瀚地学", "url": "https://www.zbhgis.com/"},
            "publisher": AUTHOR_LD,
            # SearchAction：站点有 /search/ 全文检索，声明后引擎可把站内检索挂进结果
            "potentialAction": {
                "@type": "SearchAction",
                "target": {"@type": "EntryPoint", "urlTemplate": base + "/search/?q={search_term_string}"},
                "query-input": "required name=search_term_string",
            },
        }
        ld_html = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
        ld_site = '<script type="application/ld+json">' + ld_html + "</script>"
    # CollectionPage + 全量文献 ItemList（2026-10-18）：首页是文献库的主落地页，
    # 详情页 ScholarlyArticle 是散点实体——这里给引擎一张全量清单（与 llms.txt
    # 的 markdown 题录同源同序），与 /weekly/ 列表页 CollectionPage 同构
    ld_col = ""
    if base:
        col = {
            "@context": "https://schema.org", "@type": "CollectionPage",
            "@id": base + "/#page",
            "name": "全部文献",
            "headline": f"{cfg['subtitle']} · {cfg['title']}",
            "description": cfg["lede"],
            "url": base + "/",
            "inLanguage": "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
            # itemListElement 属于 ItemList：CollectionPage 用 hasPart 挂全量清单
            "hasPart": {
                "@type": "ItemList",
                "name": "全部文献",
                "numberOfItems": len(items),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1,
                     "name": display_title(p), "url": base + f"/{p['id']}/"}
                    for i, p in enumerate(items)],
            },
        }
        col_html = json.dumps(col, ensure_ascii=False).replace("<", "\\u003c")
        ld_col = '<script type="application/ld+json">' + col_html + "</script>"
    return page_shell(cfg, f"{cfg['subtitle']} · {cfg['title']}", body + ld_site + ld_col,
                      description=f"{cfg['lede']} 收录 {len(items)} 篇，支持搜索、筛选、排序与每周速递。",
                      path="/",
                      # papers-data.js 只在消费它的页面注入（首页网格 / 搜索页），
                      # 详情页/周报/404 等不再白下载 1.4MB 数据
                      extra_assets=["papers-data.js"])


def _volume_pages(p: dict) -> str:
    """卷期页紧凑串（引用样式）：12(1): 1151-1159 / 12: 3948；
    缺卷号只有期号时不输出悬空括号（期号并入页码前段省略）。"""
    vol = (p.get("volume") or "").strip()
    issue = (p.get("issue") or "").strip()
    pages = (p.get("pages") or "").strip()
    parts = vol
    if vol and issue:
        parts += f"({issue})"
    if pages:
        parts += (": " if parts else "") + pages
    return parts


def build_detail(cfg: dict, items: list, idx: int) -> str:
    p = items[idx]
    prev_p = items[idx - 1] if idx > 0 else None
    next_p = items[idx + 1] if idx < len(items) - 1 else None

    # 上一篇 / 下一篇：两列等宽卡片，主文案用标题，副文案用 期刊 · 年份。
    # 缺一篇时输出虚线占位块，否则唯一那篇会被 grid 拉成通栏。
    chev_l = ('<svg class="ico ico-l" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
              'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<path d="M10 3 5 8l5 5"/></svg>')
    chev_r = ('<svg class="ico ico-r" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
              'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<path d="M6 3l5 5-5 5"/></svg>')

    def pn_item(p_: dict | None, to_next: bool) -> str:
        if p_ is None:
            return '<span class="pn-empty" aria-hidden="true"></span>'
        cls = "pn-next" if to_next else "pn-prev"
        label = "下一篇" if to_next else "上一篇"
        arrow = chev_r if to_next else chev_l
        inner = (f'{label}{arrow}' if to_next else f'{arrow}{label}')
        sub = " · ".join(x for x in (p_.get("journal") or "", p_.get("year") or "") if x) or (p_.get("doi") or "—")
        return (f'<a class="{cls}" href="../{esc(p_["id"])}/">'
                f'<span class="dir">{inner}</span>'
                f'<span class="ttl">{esc(display_title(p_))}</span>'
                f'<span class="dir">{esc(sub)}</span></a>')

    pager = ['<div class="pager">',
             pn_item(prev_p, False),
             pn_item(next_p, True),
             '</div>']

    doi = (p.get("doi") or "").strip()
    doi_html = f'<a href="https://doi.org/{esc(doi)}" rel="noopener" target="_blank">{esc(doi)}</a>' if doi else "—"
    vp = _volume_pages(p)

    # 标签 / 关键词做成可跳转：标签回首页并套用该标签筛选，关键词走全站搜索
    tags = p.get("tags") or []
    tags_html = "".join(
        f'<a class="tag" href="/?tag={quote(str(t), safe="")}">{esc(t)}</a>' for t in tags
    ) if tags else ""
    kws = p.get("keywords") or []
    kws_html = "".join(
        f'<a class="tag" href="/search/?q={quote(str(k), safe="")}">{esc(k)}</a>' for k in kws
    ) if kws else ""

    # ── 信息区（公众号字段行式：「字段名：值」同行，15px/1.8，一行一字段） ──
    def frow(label: str, value: str) -> str:
        return (f'<p class="frow"><i class="fk">{esc(label)}</i>'
                f'<span class="fv">{value}</span></p>')

    journal_dd = esc(p.get("journal") or "—")
    if p.get("journal_short") and p["journal_short"] != p.get("journal"):
        journal_dd += f' <span style="color:var(--faint)">/ {esc(p["journal_short"])}</span>'
    date_dd = esc(p.get("published") or p.get("year") or "—")
    if p.get("published_online") and p.get("published"):
        date_dd += ' <span style="color:var(--faint)">（online）</span>'
    ty = display_type(p)

    # 字段顺序对齐公众号推文（标题在标题区展示，不重复入行）；可选字段有值才输出
    info = []
    if doi:
        info.append(frow("DOI", doi_html))
    info.append(frow("期刊", f'<span class="hl">{journal_dd}</span>'))
    if ty:
        info.append(frow("类型", esc(ty)))
    info.append(frow("发表", date_dd))
    if vp:
        info.append(frow("卷期页", esc(vp)))
    info.append(frow("收录", esc(p.get("added") or "—")))
    info.append(frow("被浏览", '<span id="views">…</span>'))
    if kws_html:
        info.append(frow("关键词", kws_html))
    if tags_html:            # 无标签不输出整行（曾渲染「标签：—」孤行，2026-10-13 修）
        info.append(frow("标签", tags_html))

    # 节标题：公众号「1.信息 / 2.摘要 / 3.图表」式，编号动态顺延（有封面图才有图表节）
    n_sec = 0

    def sech(txt: str) -> str:
        nonlocal n_sec
        n_sec += 1
        return f'<h2 class="sec-h"><span class="tx">{n_sec}. {esc(txt)}</span></h2>'

    info_sec = f'<section class="sec">{sech("信息")}<div class="frows">' + "".join(info) + "</div></section>"

    # ── 摘要区：中文摘要为主阅读区，英文原题摘要收合 ──
    abs_en = (p.get("abstract") or "").strip()
    abs_zh = (p.get("abstract_zh") or "").strip()
    abs_blocks = []
    if abs_zh:
        abs_blocks.append(f'<p class="abs-main">{esc(abs_zh)}</p>')
    if abs_en:
        if abs_zh:
            abs_blocks.append(f'<details class="abs-alt"><summary>原文摘要（English）</summary><p>{esc(abs_en)}</p></details>')
        else:
            abs_blocks.append(f'<p class="abs-main abs-en-only">{esc(abs_en)}</p>')
    note = (p.get("note") or "").strip()
    if note:
        abs_blocks.append(f'<p class="abs-note">{esc(note)}</p>')
    abs_sec = (f'<section class="sec">{sech("摘要")}'
               + "".join(abs_blocks) + "</section>") if abs_blocks else ""

    # ── 顶部徽章行 ──
    top_row = (f'<div class="p-top"><span class="c-j" title="{esc(p.get("journal") or "")}">{esc(journal_badge(p) or "—")}</span>'
               f'<span class="c-y">{esc(p.get("year") or "")}</span>'
               + (f'<span class="p-ct">{esc(ty)}</span>' if ty else "")
               + rstyle_toggle("accent") + '</div>')

    # ── 标题：中文优先（与卡片一致），另一语言作副行 ──
    alt = alt_title(p)
    alt_html = f'<p class="alt-title">{esc(alt)}</p>' if alt else ""
    back_ico = ('<svg class="ico ico-l" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M10 3 5 8l5 5"/></svg>')

    # ── 图表节（可选）：封面图独立成节（公众号「3.图表」式），无封面则整节不出现 ──
    cov = (p.get("cover") or "").strip()
    disp = (p.get("cover_disp") or "").strip()
    dw, dh = p.get("cover_disp_w") or 0, p.get("cover_disp_h") or 0
    fig_alt = esc(f"《{display_title(p)[:40]}》文章图表 / 图形摘要")
    # 展示档优先：大图有 1200px webp 中间档，详情页 LCP 免拉 MB 级原图（极值
    # 13.6MB → ~200KB）；灯箱 data-lightbox-src 仍走原图。width/height 预留位
    # 让图片区加载完成前就占住高度，不把下方引用条推来推去（CLS）
    fig_src = disp or cover_src(cov, "../")
    if disp and dw and dh:
        fig_dims = f' width="{dw}" height="{dh}"'
    else:
        lw, lh = cover_size(cov, ROOT) or (0, 0)
        if not (lw and lh):
            lw, lh = p.get("cover_thumb_w") or 0, p.get("cover_thumb_h") or 0
        fig_dims = f' width="{lw}" height="{lh}"' if lw and lh else ""
    fig_lb = f' data-lightbox-src="{esc(cover_src(cov))}"' if disp else ""
    fig_sec = (f'<section class="sec">{sech("图表")}'
               f'<figure class="p-cover"><img src="{esc(fig_src)}"{fig_lb}{fig_dims} '
               f'alt="{fig_alt}"></figure></section>') if cov else ""

    body = f"""<a class="back" href="../">{back_ico}返回全部</a>
<div class="pbody">
<div class="p-head">{top_row}
<h1 class="p-title">{esc(display_title(p))}</h1>{alt_html}
<p class="p-auth">{esc(" · ".join(p.get("authors") or []) or "—")}</p>
<button type="button" class="auth-toggle" id="authToggle" data-n="{len(p.get("authors") or [])}">展开全部作者</button>
</div>
{info_sec}
{abs_sec}
{fig_sec}
<section class="sec">{sech("引用")}
  <div class="cite-line"><span id="citeline">{esc(citation(p))}</span></div>
  <div class="btx"><button type="button" data-copy="citeline">复制引用</button><button type="button" data-copy="bibtex">复制 BibTeX</button><details class="full"><summary>查看 BibTeX</summary><pre id="bibtex">{esc(to_bibtex(p))}</pre></details></div>
</section>
<p class="a-end">· END ·</p>
{chr(10).join(pager)}
</div>"""
    # ── SEO/GEO：站点版式与卡片一律中文优先，title / description 此前漏跟上（用的还是
    #    Crossref 英文原题，中文查询在权重最高的字段上零命中）——这里统一改中文题名优先。
    #    英文原题仍在 H1 副行、JSON-LD name 与正文里出现，英文检索由页面正文命中 ──
    jnl = (p.get("journal") or "").strip()
    jshort = (p.get("journal_short") or "").strip() or jnl
    zh_abs = (p.get("abstract_zh") or "").strip()
    en_abs = (p.get("abstract") or "").strip()
    seo_title = f"{display_title(p)} · {jshort}" if jshort else f"{display_title(p)} · {cfg['title']}"
    desc = f"{display_title(p)}｜{jshort} {p.get('year') or ''}".strip()
    if len(desc) < 50:
        # 中文标题较短时补足摘要，避免搜索结果只剩标题+期刊名
        desc = f"{desc}｜宏观生态学与生物多样性文献速递，含中文摘要、期刊信息与原文 DOI。"
    lead = zh_abs or en_abs
    if lead:
        # 摘要节选优先落在句末（约 110 字内）——[:120] 硬切会把断在半句的尾巴发给引擎；
        # 首句本身就超长时明确加「…」，不假装是完整句。
        # 不带 DOI 尾巴：整条 description 要控制在 og:description 的 200 字裁剪线内
        cut = lead[:110]
        i = max(cut.rfind("。"), cut.rfind(". "))
        if i >= 50:
            cut = cut[:i + (1 if cut[i] == "。" else 2)]
        else:
            cut = cut.rstrip("，、；: ;") + "…"
        desc += "：" + cut.strip()
    kw_all = [str(x) for x in ((p.get("keywords") or []) + (p.get("tags") or [])) if str(x).strip()]
    # 学术结构化数据（Schema.org ScholarlyArticle），利于搜索引擎与 AI 引擎理解文献信息：
    # url 指本页 canonical（引擎据此把文献实体锚定到本站），DOI 走 identifier + sameAs；
    # description 必须给摘要 —— 这是答案引擎最常整段引用的字段；卷/页/ISSN/体裁一并进实体。
    base = (cfg.get("site_url") or "").rstrip("/")
    if disp:
        og_image = disp                    # 展示档：部分平台拒收 >8MB 原图
    elif cov.startswith(("http://", "https://")):
        og_image = cov                     # 外链封面本身就是绝对 URL
    else:
        og_image = (f"{base}/assets/{cov}" if (base and cov) else "")
    ld = {
        "@context": "https://schema.org", "@type": "ScholarlyArticle",
        "@id": (base + f"/{p['id']}/#article") if base else None,
        "name": p.get("title") or "",
        "headline": p.get("title") or "",          # 与 name 同值，兼容只读 headline 的引擎
        "alternateName": (p.get("title_zh") or "").strip() or None,
        # 页面同时提供中文摘要与英文原题/摘要：双语声明，避免把中英混合内容标成纯英文
        "inLanguage": ["zh-CN", "en"],
        "description": zh_abs or en_abs or None,
        "author": [{"@type": "Person", "name": a} for a in (p.get("authors") or [])],
        "datePublished": p.get("published") or p.get("year") or None,
        "isPartOf": ({"@type": "Periodical", "name": jnl,
                      "issn": (p.get("issn") or "").strip() or None} if jnl else None),
        "publisher": ({"@type": "Organization", "name": p["publisher"]} if p.get("publisher") else None),
        "identifier": ({"@type": "PropertyValue", "propertyID": "doi",
                        "value": p["doi"]} if p.get("doi") else None),
        "sameAs": (f"https://doi.org/{p['doi']}" if p.get("doi") else None),
        "url": (base + f"/{p['id']}/") if base else None,
        # 把文献实体显式锚定到本页 canonical，避免同 DOI 的多来源页面抢归属
        "mainEntityOfPage": ({"@type": "WebPage", "@id": base + f"/{p['id']}/"}
                             if base else None),
        "image": og_image or None,
        # 全站文献免费可读：与主站文章页 BlogPosting 的同名字段语义一致
        "isAccessibleForFree": True,
        "keywords": ", ".join(kw_all) or None,
        "genre": (p.get("article_type") or "").strip() or None,
        "volume": (p.get("volume") or "").strip() or None,
        "pagination": (p.get("pages") or "").strip() or None,
    }
    ld = {k: ({kk: vv for kk, vv in v.items() if vv} if isinstance(v, dict) else v)
          for k, v in ld.items() if v}
    # "</script>" 会出现于标题/摘要时会把内嵌 script 提前截断：把 "<" 转成 Unicode 转义
    ld_html = (json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c") if base else "")
    ld_block = ('<script type="application/ld+json">' + ld_html + "</script>") if ld_html else ""
    # 页面实体：把 ScholarlyArticle 锚定到带 isPartOf 的 WebPage，补齐
    # WebPage → WebSite → 主站五站网络的层级（此前只有文章实体与面包屑）
    if base:
        page_url = base + f"/{p['id']}/"
        wp = {
            "@context": "https://schema.org", "@type": "WebPage",
            "@id": page_url,
            "url": page_url,
            "name": seo_title,
            "description": desc,
            "inLanguage": "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
            "mainEntity": {"@type": "ScholarlyArticle", "@id": page_url + "#article"},
            "datePublished": p.get("published") or p.get("year") or None,
            "primaryImageOfPage": og_image or None,
            "publisher": AUTHOR_LD,
        }
        wp = {k: v for k, v in wp.items() if v}
        ld_block += ('<script type="application/ld+json">'
                     + json.dumps(wp, ensure_ascii=False).replace("<", "\\u003c")
                     + "</script>")
    # 面包屑（首页 → 文献详情）：与主站文章页同构，帮引擎把文献实体挂到站内层级
    if base:
        bc = {"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "首页", "item": base + "/"},
                  {"@type": "ListItem", "position": 2, "name": display_title(p),
                   "item": base + f"/{p['id']}/"},
              ]}
        bc_html = json.dumps(bc, ensure_ascii=False).replace("<", "\\u003c")
        ld_block += '<script type="application/ld+json">' + bc_html + "</script>"
    body = body + ld_block
    paper_url = base + f"/{p['id']}/" if base else ""
    cite_rows = [("citation_title", p.get("title") or "")]
    cite_rows += [("citation_author", str(a).strip()) for a in (p.get("authors") or []) if str(a).strip()]
    if jnl:
        cite_rows.append(("citation_journal_title", jnl))
    if p.get("published") or p.get("year"):
        cite_rows.append(("citation_publication_date", str(p.get("published") or p.get("year"))[:10].replace("-", "/")))
    if p.get("doi"):
        cite_rows.append(("citation_doi", str(p["doi"]).strip()))
    if zh_abs or en_abs:
        cite_rows.append(("citation_abstract", zh_abs or en_abs))
    if paper_url:
        cite_rows += [("citation_fulltext_html_url", paper_url), ("citation_language", "zh-CN")]
    cite_html = "\n".join(f'<meta name="{esc(k)}" content="{esc(v)}">' for k, v in cite_rows if v)
    return page_shell(cfg, seo_title, body, depth=1,
                      gh_url=f"https://github.com/{cfg.get('owner') or 'OWNER'}/{cfg['repo']}",
                      description=desc, path=f"/{p['id']}/", og_type="article",
                      en_path=f"/en/paper/{p['id']}/",
                      og_image=og_image, rstyle="accent",
                      keywords=", ".join(kw_all[:10]),
                      og_article={"published": p.get("published") or "", "section": jnl,
                                  "tags": kw_all[:8]},
                      og_image_alt=f"{display_title(p)}（{jshort}）封面 / 图形摘要",
                      extra_head=cite_html,
                      extra_assets=["image-lightbox.js", "article-toc.js"])


def build_search_page(cfg: dict, items: list) -> str:
    """全站搜索独立页：版式对齐主站 zbhgis.com 的 /search。
    结果行由 papers.js 在客户端渲染（文献来自 papers-data.js，
    每周速递各期全文来自 weekly-data.js，两组分别展示）；文献没有缩略图，
    结果行 = 标题 + 作者/期刊/年份/DOI，周报结果行 = 标题 + 日期/摘要 + 命中片段。"""
    body = f"""<header class="site">
  <p class="kicker">{esc(cfg['title'].upper())} · SEARCH</p>
  <h1 class="spage-title">全站搜索</h1>
  <p class="lede">检索全部 {len(items)} 篇文献（标题 / 作者 / DOI / 期刊 / 关键词 / 摘要全文 / 标签）
  与每周速递各期正文；多个词用空格分隔（需同时命中）。</p>
</header>

<input id="spage-q" class="spage-q" type="search" placeholder="输入关键词搜索全站内容…" autocomplete="off" autofocus>
{STATE_PRESTATE}
<div class="spage-count" id="spage-count"></div>
<!-- data-wk / data-se：周报全文与文献检索索引的懒加载地址（papers.js 首次聚焦/输入时才注入），
     不再随页面同步下载（合计约 1.0MB gzip）；URL 带内容 hash 保证数据更新后缓存不陈旧 -->
<div class="spage-list" id="spage-list" data-up="../" data-wk="../assets/weekly-data.js?v={asset_ver('weekly-data.js')}" data-se="../assets/search-data.js?v={asset_ver('search-data.js')}"></div>"""
    # 搜索页是薄内容且查询参数无限，不让搜索引擎收录（与主站 /search 策略一致）
    return page_shell(cfg, f"全站搜索 · {cfg['title']}", body, depth=1, path="/search/",
                      description=(f"搜索全部 {len(items)} 篇宏观生态与生物多样性文献："
                                   "标题、作者、DOI、期刊、关键词、摘要与每周速递正文。"),
                      extra_assets=["papers-data.js"], noindex=True)


def build_stats_data(items: list) -> None:
    """全站统计数据 → site/assets/stats-data.js（仅 /statistics/ 页注入）。
    只带统计所需的英文原文与分面字段 —— 中文翻译字段与每周速递一律不进这份数据。"""
    data = [{
        "id": p.get("id") or "",               # 路径 → 文献 映射（访问量榜用）
        "t": p.get("title") or "",             # 英文原题
        "ab": p.get("abstract") or "",         # 英文摘要
        "kw": p.get("keywords") or [],         # OpenAlex 英文词表
        "j": p.get("journal") or "",
        "at": display_type(p),                 # 文章体裁（article_type 优先）
        "y": p.get("year") or "",
        "po": p.get("published") or "",     # 发表日期（Online 发表动态面积图；注意
                                            # published_online 只是布尔标注，日期在 published）
    } for p in items]
    # "<" 转义防摘要正文里出现 </script> 提前截断内嵌 script
    (SITE / "assets" / "stats-data.js").write_text(
        "window.MBD_STATS = "
        + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n", encoding="utf-8")


def build_stats_page(cfg: dict, items: list) -> str:
    """全站统计页（访客向数据面板）：hero 总览 + 访问量榜 + SVG 环形图/Online 发表
    动态面积图 + 条形图 + 词云 tab；数据来自 stats-data.js（仅本页注入）。
    筛选（期刊 / 类型 / 年份区间）→ 图表实时重算；访问量榜与 hero 浏览数为全量口径。"""
    body = f"""<header class="site">
  <p class="kicker">{esc(cfg['title'].upper())} · STATS</p>
  <h1 class="spage-title">全站统计</h1>
</header>

<section class="st-hero" aria-label="收录总览">
  <div class="st-tile st-tc1"><b id="stv-papers">0</b><span>收录文献 · 篇</span></div>
  <div class="st-tile st-tc2"><b id="stv-journals">0</b><span>来源期刊 · 种</span></div>
  <div class="st-tile st-tc3"><b id="stv-kw">0</b><span>研究关键词 · 个</span></div>
  <div class="st-tile st-tc4"><b id="stv-views">…</b><span>文献被浏览 · 次</span></div>
</section>

<section class="st-card st-hot"><h3>访问量<em>Top 5 · 按访客浏览量 · 全量口径</em></h3>
<div class="st-ranks" id="st-rank"><p class="st-none">加载中…</p></div></section>

<div class="st-filter">
  <span class="st-fgroup"><span class="flabel">期刊</span>
    <select id="st-journal" aria-label="按期刊筛选"><option value="*">全部</option></select></span>
  <span class="st-fgroup"><span class="flabel">类型</span>
    <select id="st-type" aria-label="按类型筛选"><option value="*">全部</option></select></span>
  <span class="st-fgroup"><span class="flabel">时间</span>
    <input type="date" id="st-from" class="dateinp" aria-label="online 发表日期 起"
           title="按 online 发表日期筛选（仅精确到月的文献按整月重叠匹配）">
    <span class="st-dash" aria-hidden="true">–</span>
    <input type="date" id="st-to" class="dateinp" aria-label="online 发表日期 止"></span>
  <button id="st-reset" class="reset" type="button">重置</button>
  <span class="st-count" id="st-count"></span>
</div>
<p class="st-empty" id="st-empty" hidden>当前筛选条件下没有文献</p>
<div class="st-grid" id="st-grid">
  <section class="st-card st-wide"><h3>Online 发表动态<em>按 online 发表日期 · 累计</em></h3>
    <div class="st-growth" id="st-growth"></div></section>
  <section class="st-card"><h3>文章类型构成</h3><div class="st-donut" id="st-types"></div></section>
  <section class="st-card"><h3>期刊 Top 10</h3><div class="st-bars" id="st-journals"></div></section>
  <section class="st-card st-wide"><h3>研究热词
    <span class="st-tabs" role="tablist">
      <button type="button" class="st-tab on" data-tab="kwc">关键词</button>
      <button type="button" class="st-tab" data-tab="wc">标题 · 摘要</button>
    </span></h3>
    <div class="st-cloud" id="st-kwc"></div>
    <div class="st-cloud" id="st-wc" hidden></div>
  </section>
</div>
<p class="st-cta">想找某篇文献？<a href="../search/">去全站搜索</a>，或回<a href="../">文献库首页</a>按标签与期刊浏览。</p>"""
    stats_desc = (f"全站统计：{len(items)} 篇文献的期刊分布、发表年份、"
                  "文章类型、标签与高频词，以及每周速递概览，助你快速了解宏观生态学与生物多样性研究动态。")
    base = (cfg.get("site_url") or "").rstrip("/")
    ld_stats = ""
    if base:
        ld = {
            "@context": "https://schema.org", "@type": "WebPage",
            "@id": base + "/statistics/#webpage",
            "url": base + "/statistics/",
            "name": f"全站统计 · {cfg['title']}",
            "description": stats_desc,
            "inLanguage": "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
            "publisher": AUTHOR_LD,
        }
        ld_stats = '<script type="application/ld+json">' + json.dumps(
            ld, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    return page_shell(cfg, f"全站统计 · {cfg['title']}", body + ld_stats, depth=1, path="/statistics/",
                      description=stats_desc, en_path="/en/statistics/",
                      extra_assets=["stats-data.js", "stats.js"])


# ── 每周速递（/weekly/）：内容源 content/weekly/*.md，布局与主站 zbhgis.com
#    博客同源（列表 v3-col/kicker/label/line，文章三栏 side/main/toc + prevnext）；
#    md 经 scripts/render_md.py（标准库迷你渲染器）转 HTML ──
WEEKLY_SRC = ROOT / "content" / "weekly"
WK_AUTHOR = "zbhgis 浩瀚地学"
WK_AUTHOR_URL = "https://github.com/zbhgis"      # 文章页 meta 行作者外链（GitHub 主页）
WK_ICO_USER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>'
WK_ICO_DOC = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>'
WK_ICO_CLOCK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>'
WK_ICO_LEFT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5m0 0l6-6m-6 6l6 6"/></svg>'
WK_ICO_RIGHT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14m0 0l-6-6m6 6l-6 6"/></svg>'


def _month_label(date: str) -> str:
    """2026-04-06 → 2026年4月（无日期返回空串）。"""
    m = re.match(r"(\d{4})-(\d{1,2})", date or "")
    return f"{m.group(1)}年{int(m.group(2))}月" if m else ""


def build_feed_pool(cfg: dict, items: list) -> None:
    """feed 池：动态订阅（/rss/feed.atom）的数据源，构建期生成、随发布整体上传
    （site/assets/feed-pool.json，公开度与 papers-data.js 同级）。
    过滤所需的全部字段在此预计算（dt=体裁与首页筛选同口径），服务器端只做
    读池 → 过滤 → 拼 Atom，保持极薄；mtime 缓存在 backend 侧。"""
    data = {
        "base": (cfg.get("site_url") or "").rstrip("/"),
        "title": cfg["title"],
        "items": [{
            "id": p["id"], "doi": p.get("doi") or "",
            "title": p.get("title") or "", "title_zh": p.get("title_zh") or "",
            "journal": p.get("journal") or "", "dt": display_type(p),
            "published": p.get("published") or "", "added": p.get("added") or "",
            "authors": (p.get("authors") or [])[:8],
            "abstract_zh": p.get("abstract_zh") or "", "abstract": p.get("abstract") or "",
            "volume": p.get("volume") or "", "issue": p.get("issue") or "",
            "pages": p.get("pages") or "",
        } for p in items],
    }
    (SITE / "assets" / "feed-pool.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
        encoding="utf-8")


def build_rss_page(cfg: dict, items: list) -> str:
    """RSS 定制订阅配置页（/rss/）：期刊/类型 chips 正向多选 + 标题语言 + 条数，
    实时拼 /rss/feed.atom 动态链接（服务器 FastAPI 按 query 过滤生成 Atom）；
    页面为纯静态，chips 是「选中=订阅」的正向语义（与首页筛选的全选剔除相反），
    因此用页面专属脚本 assets_src/rss.js（随 extra_assets 注入，站点 base 经
    .rscp[data-base] 构建期写入）而非 papers.js 的 chips 机制。复制按钮复用 data-copy。"""
    jn_counter: Counter = Counter()
    ty_counter: Counter = Counter()
    for p in items:
        if p.get("journal"):
            jn_counter[p["journal"]] += 1
        ty = display_type(p)
        if ty:
            ty_counter[ty] += 1

    def rchips(counter: Counter) -> str:
        chips = "".join(
            f'<button type="button" class="rscp-chip" data-v="{esc(v)}" aria-pressed="false">'
            f'{esc(v)}<i class="n">{c}</i></button>'
            for v, c in counter.most_common())
        # 行尾两枚操作钮（首页筛选同款视觉）：全选 = 该维不过滤（链接省略参数），
        # 反选 = 翻转全部选中态
        return (chips
                + '<button type="button" class="rscp-act" data-act="all">全选</button>'
                + '<button type="button" class="rscp-act" data-act="invert">反选</button>')

    base = (cfg.get("site_url") or "").rstrip("/")
    all_url = (base + "/atom.xml") if base else "atom.xml"
    wk_url = (base + "/weekly.xml") if base else "weekly.xml"
    body = f"""<header class="site">
  <p class="kicker">{esc(cfg['title'].upper())} · RSS</p>
  <h1 class="spage-title">RSS 订阅</h1>
  <p class="lede">按你关注的期刊与文章类型生成专属订阅链接，粘贴到任意 RSS 阅读器（Zotero / Feedly / Inoreader / Follow…），文献库更新时自动收到推送。</p>
</header>
<div class="rscp" data-base="{esc(base)}">
  <div class="rscp-sec"><h2><i>①</i>期刊（可多选，不选 = 全部期刊）</h2><div class="rscp-chips" id="rJ">{rchips(jn_counter)}</div></div>
  <div class="rscp-sec"><h2><i>②</i>文章类型（可多选，不选 = 全部类型）</h2><div class="rscp-chips" id="rT">{rchips(ty_counter)}</div></div>
  <div class="rscp-sec"><h2><i>③</i>标题语言</h2><div class="rscp-langs" id="rL">
    <button type="button" class="rscp-lang" data-v="zh" aria-pressed="true">中文标题</button>
    <button type="button" class="rscp-lang" data-v="en" aria-pressed="false">英文标题</button>
  </div></div>
  <div class="rscp-sec"><h2><i>④</i>最多条目数</h2><div class="rscp-langs" id="rN">
    <button type="button" class="rscp-lang" data-v="10" aria-pressed="false">10 条</button>
    <button type="button" class="rscp-lang" data-v="20" aria-pressed="true">20 条</button>
    <button type="button" class="rscp-lang" data-v="30" aria-pressed="false">30 条</button>
    <button type="button" class="rscp-lang" data-v="50" aria-pressed="false">50 条</button>
  </div></div>
  <div class="rscp-out"><span class="rscp-url" id="rssUrl">{esc(base)}/rss/feed.atom</span><button type="button" class="rscp-copy" data-copy="rssUrl">复制链接</button></div>
  <p class="rscp-note">链接由服务器按当前选项实时过滤生成，文献库每次发布后自动带上最新收录；选项变化时链接实时更新，更新后记得重新复制。订阅后按条目去重，不会重复推送。</p>
  <div class="rscp-preset"><h2>预设订阅源（不筛选）</h2>
    <div class="rscp-prow"><span class="rscp-plab">文献详情更新</span><span class="rscp-url2" id="rsAll">{esc(all_url)}</span><button type="button" class="rscp-pcopy" data-copy="rsAll">复制</button></div>
    <div class="rscp-prow"><span class="rscp-plab">每周速递更新</span><span class="rscp-url2" id="rsWk">{esc(wk_url)}</span><button type="button" class="rscp-pcopy" data-copy="rsWk">复制</button></div>
    <p class="rscp-note">文献更新 = 最近 3 期周报对应的文献卡片；每周速递更新 = 最近 3 期周报（含每篇的中文标题与摘要首句清单）。</p>
  </div>
</div>
"""
    rss_desc = ("按期刊与文章类型生成专属 RSS 订阅链接，"
                "文献库更新时自动推送到你的 RSS 阅读器，支持多条件组合筛选。")
    ld_rss = ""
    if base:
        ld = {
            "@context": "https://schema.org", "@type": "WebPage",
            "@id": base + "/rss/#webpage",
            "url": base + "/rss/",
            "name": f"RSS 订阅 · {cfg['title']}",
            "description": rss_desc,
            "inLanguage": "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
            "publisher": AUTHOR_LD,
        }
        ld_rss = '<script type="application/ld+json">' + json.dumps(
            ld, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    return page_shell(cfg, f"RSS 订阅 · {cfg['title']}", body + ld_rss, path="/rss/", depth=1,
                      description=rss_desc,
                      extra_assets=["rss.js"])


def build_about(cfg: dict) -> str:
    """关于本站页（/about/）：内容源 content/about.md（render_md 渲染），
    窄栏 prose 版式复用周报正文 .wk-content 排版；缺文件时只出标题不报错。"""
    src = ROOT / "content" / "about.md"
    doc = ""
    if src.exists():
        try:
            from render_md import parse_md
            _, doc, _, _ = parse_md(src.read_text(encoding="utf-8"))
        except ImportError:
            print("· 关于本站：缺 scripts/render_md.py，正文跳过")
    # 正文首个 `# ` 标题与页面大标题重复：剥离（与 build_weekly 同款处理）
    doc = re.sub(r'<h2 id="doc-1" class="md-h1">.*?</h2>\n*', "", doc, count=1)
    body = f"""<header class="site">
  <p class="kicker">{esc(cfg['title'].upper())} · ABOUT</p>
  <h1 class="spage-title">关于本站</h1>
</header>
<div class="about-wrap">
<article class="wk-content">{doc}</article>
</div>"""
    desc_about = "关于 MacroBiodiv：站点定位、数据来源（Crossref / OpenAlex）、AI 中文摘要说明、每周速递与引用方式。"
    base = (cfg.get("site_url") or "").rstrip("/")
    ld_about = ""
    if base:
        ld = {
            "@context": "https://schema.org", "@type": "AboutPage",
            "name": f"关于本站 · {cfg['title']}",
            "url": base + "/about/",
            "description": desc_about,
            "inLanguage": "zh-CN",
            "mainEntity": AUTHOR_LD,
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
        }
        ld_html = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
        ld_about = '<script type="application/ld+json">' + ld_html + "</script>"
    return page_shell(cfg, f"关于本站 · {cfg['title']}", body + ld_about, depth=1, path="/about/",
                      description=desc_about)


def probe_img_dims(url: str, timeout: int = 12) -> list | None:
    """按 URL 探测远程图片像素尺寸（周报正文 <img> 的 width/height 预留位，防 CLS）。
    HTTP Range 只拉头部 64KB：PNG IHDR 固定偏移直读，JPEG 扫 SOFn 段。
    失败返回 None——缓存里记 null 后不再重试（周报一经发布图片不变，稳态零请求）。"""
    try:
        req = Request(url, headers={"User-Agent": "MacroBiodivBuild/1.0",
                                    "Range": "bytes=0-65535"})
        with urlopen(req, timeout=timeout) as r:
            head = r.read(65536)
    except Exception:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
        w = int.from_bytes(head[16:20], "big")
        h = int.from_bytes(head[20:24], "big")
        return [w, h] if w and h else None
    if head[:3] == b"\xff\xd8\xff":                    # JPEG：逐段跳到首个 SOFn
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1
                continue
            mk = head[i + 1]
            if mk == 0xFF:
                i += 1
                continue
            if mk in (0xD8, 0x01) or 0xD0 <= mk <= 0xD7:
                i += 2
                continue
            if i + 4 > len(head):
                break
            seglen = int.from_bytes(head[i + 2:i + 4], "big")
            if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
                h = int.from_bytes(head[i + 5:i + 7], "big")
                w = int.from_bytes(head[i + 7:i + 9], "big")
                return [w, h] if w and h else None
            if seglen <= 0:
                break
            i += 2 + seglen
    return None


def build_weekly(cfg: dict) -> tuple[list[str], list[dict]]:
    """构建 /weekly/ 列表页与各文章页；返回（供 sitemap 的）URL 路径列表与期次索引。"""
    if not WEEKLY_SRC.is_dir():
        return [], []
    try:
        from render_md import WK_IMG_RE, parse_front_matter, parse_md
    except ImportError:
        print("· 每周速递：缺 scripts/render_md.py，跳过")
        return [], []

    posts = []
    # 周报正文图尺寸：meta/wk-img-dims.json 持久缓存（URL → [w,h] / null=探测失败
    # 不再重试）。首次构建逐 URL 探测（约 1-2 分钟），之后稳态零网络请求
    dims_cache: dict = {}
    if WKDIMS_JSON.exists():
        try:
            dims_cache = json.loads(WKDIMS_JSON.read_text(encoding="utf-8"))
        except Exception:
            dims_cache = {}
    dims_dirty = False
    for md in sorted(WEEKLY_SRC.glob("*.md")):
        text = md.read_text(encoding="utf-8")
        pre_meta, _ = parse_front_matter(text)
        alt_ctx = str(pre_meta.get("title") or md.stem)
        dims = None
        wk_urls = WK_IMG_RE.findall(text)
        if wk_urls:
            dims = {}
            for u in wk_urls:
                if u not in dims_cache:
                    dims_cache[u] = probe_img_dims(u)
                    dims_dirty = True
                if dims_cache[u]:
                    dims[u] = dims_cache[u]
        meta, doc, toc, plain = parse_md(text, alt_ctx=alt_ctx, dims=dims)
        # 标题自动识别正文第一个一级标题（frontmatter 的 title 不作为标题来源）；
        # 文件直接以「文献N」开头（无总标题 H1）时回退 frontmatter title / 文件名
        h1 = next((txt for lv, hid, txt in toc
                   if hid == "doc-1" and not re.match(r"^文献\d+", txt)), "")
        title = (h1 or str(meta.get("title") or "")).strip() or md.stem
        m = re.search(r"精选(\d+)", title)
        slug = f"weekly-{m.group(1) if m else md.stem[:8]}"
        # 正文首个 `# ` 标题已用作页面标题：剥离（TOC 同步剔除 doc-1）
        doc = re.sub(r'<h2 id="doc-1" class="md-h1">.*?</h2>\n*', "", doc, count=1)
        toc = [t for t in toc if t[1] != "doc-1"]
        date = str(meta.get("date") or "")[:10]
        # fm date 仅截断不校验（历史口径），而它流向 <time datetime>、weekly.xml
        # 的 <published>/<updated>、sitemap <lastmod> —— 唯一防线是这里的字符集
        # 校验：非 ISO 日期形一律作废（展示退化为空，XML 不落假值），比在多个
        # 输出口分别转义更稳
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            date = ""
        # 展示日期与年月标签都自动识别自标题里的期号区间（形如 260330-0405，
        # YYMMDD-MMDD、同年省略年份）：区间起始日 = 该期收录周的周一，月份与日期
        # 天然一致，跨月的期（260330-0405）不会再出现「3月胶囊配 4月日期」。
        # frontmatter date 是补录日期，只作标题无区间时的回退，不再参与展示
        m_rng = re.search(
            r"(?<!\d)(\d{2})(0[1-9]|1[0-2])(\d{2})-(0[1-9]|1[0-2])(\d{2})(?!\d)", title)
        if m_rng:
            date = f"20{m_rng.group(1)}-{m_rng.group(2)}-{m_rng.group(3)}"
            month = f"20{m_rng.group(1)}年{int(m_rng.group(2))}月"
            period = f"{date} ~ {m_rng.group(4)}-{m_rng.group(5)}"
        else:
            month = _month_label(date)
            period = date
        words = len(plain)
        reading = max(1, -(-words // 200))          # ceil(words/200)，主站同口径
        # 篇数只数「文献N」标题（曾有期次带「# 说明」小节被误计入收录数）
        n_papers = len([1 for lv, _, txt in toc
                        if lv == 1 and re.match(r"^文献\d+", txt)])
        journals = list(dict.fromkeys(
            (j.strip() for j in re.findall(r"(?m)^期刊：(.+)$", text) if j.strip())))
        summ = f"本期收录 {n_papers} 篇 · " + " · ".join(journals[:3])
        if len(journals) > 3:
            summ += " 等"
        first_img = re.search(r'<p class="wk-img"><img src="([^"]+)"', doc)
        # 该期文献的 DOI 列表（DOI 行：`DOI：https://doi.org/10.xxxx/...`）——
        # RSS 文献源按「最新一期周报对应的卡片」口径取条目时用
        dois = [d.strip() for d in
                re.findall(r"(?m)^DOI[：:]\s*https?://doi\.org/(\S+?)\s*$", text)]
        posts.append({
            "slug": slug, "title": title, "date": date, "month": month,
            "period": period,
            "doc": doc, "toc": toc, "words": words, "reading": reading,
            # og:image 用原文 URL：src 取自已转义 HTML，page_shell 还会 esc 一次——
            # 不 unescape 就双重转义，带查询串的图源分享卡直接 404（家族#10）
            "summary": summ, "og_image": html.unescape(first_img.group(1)) if first_img else "",
            "plain": plain, "dois": dois,
        })
    if not posts:
        return [], []
    if dims_dirty:
        try:
            WKDIMS_JSON.write_text(
                json.dumps(dims_cache, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            hit = sum(1 for v in dims_cache.values() if v)
            print(f"· 周报图尺寸缓存：{hit}/{len(dims_cache)} 个 URL 探测成功 → {WKDIMS_JSON.relative_to(ROOT)}")
        except OSError as e:
            print(f"· 周报图尺寸缓存写入失败（不影响构建）：{e}")
    posts.sort(key=lambda p: p["date"], reverse=True)   # 新→旧；i-1 更新（上一篇）

    # slug 撞车硬校验：两期解析出同一期号（标题里的「精选N」重复，常见于同一期
    # 换文件名重复上传）时，后写会静默覆盖先写的文章页、sitemap 出现重复 URL
    # —— 宁可构建失败，也不无声替换已发布内容
    seen_slugs: dict[str, str] = {}
    for p in posts:
        if p["slug"] in seen_slugs:
            raise SystemExit(
                f"构建中止：期号 slug 撞车 —— 《{seen_slugs[p['slug']]}》与《{p['title']}》"
                f"同为 {p['slug']}。请删除多余一期或修正标题中的「精选N」后重新构建")
        seen_slugs[p["slug"]] = p["title"]

    # 周报搜索数据（/search/ 页客户端检索用）：全文存 plain（截 30000 字符防无限增长）；
    # "<" 转义防正文里出现 </script> 提前截断内嵌 script
    wk_data = [{
        "u": f"weekly/{p['slug']}/",
        "t": p["title"],
        "d": p["date"],
        "s": p["summary"],
        "w": p["words"],
        "x": p["plain"][:30000],
    } for p in posts]
    (SITE / "assets" / "weekly-data.js").write_text(
        "window.MBD_WK = "
        + json.dumps(wk_data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n", encoding="utf-8")

    def side_nav(cur: str) -> str:
        rows = "".join(
            f'<a class="wk-side-link" data-active="{str(q["slug"] == cur).lower()}" '
            f'href="../{q["slug"]}/">{esc(q["title"])}</a>' for q in posts)
        return (f'<aside class="wk-side"><div class="wk-side-in"><nav class="wk-side-nav">'
                f'<div class="wk-side-hd">文章导航</div>{rows}</nav></div></aside>')

    def pn_cell(pn: dict | None, to_next: bool) -> str:
        if not pn:
            return '<span class="wk-pn-empty" aria-hidden="true"></span>'
        cls = "wk-pn wk-pn-to-next" if to_next else "wk-pn"
        ico, lbl = ((WK_ICO_RIGHT, "下一篇") if to_next else (WK_ICO_LEFT, "上一篇"))
        return (f'<a class="{cls}" href="../{pn["slug"]}/"><span class="wk-pn-dir">'
                f'{lbl}{ico}'
                f'</span><span class="wk-pn-ttl">{esc(pn["title"])}</span></a>')

    # 文章页：三栏骨架
    for i, p in enumerate(posts):
        # 标签行只保留年月（分类/子类标签不再渲染）
        tags = [f'<span class="wk-tag">{esc(p["month"])}</span>'] if p["month"] else []
        prev_p = posts[i - 1] if i > 0 else None
        next_p = posts[i + 1] if i + 1 < len(posts) else None
        toc_rows = "".join(
            f'<a class="wk-toc-link" data-lv="{lv}" href="#{hid}">{esc(txt)}</a>'
            for lv, hid, txt in p["toc"])
        body = f"""<div class="wk-shell">
{side_nav(p["slug"])}
<main class="wk-main"><article>
<h1 class="wk-deco wk-h1">{esc(p["title"])}</h1>
<div class="wk-tagsrow">{'<span class="dot">·</span>'.join(tags)}</div>
<div class="wk-meta"><a href="{WK_AUTHOR_URL}" target="_blank" rel="noopener" title="作者 GitHub 主页">{WK_ICO_USER}{WK_AUTHOR}</a><span>{WK_ICO_DOC}{p["words"]} 字</span><span>{WK_ICO_CLOCK}约 {p["reading"]} 分钟</span>{rstyle_toggle("plain")}</div>
<div class="wk-dates"><span>{'收录周期' if p["period"] != p["date"] else '创建于'} <time datetime="{esc(p["date"])}">{esc(p["period"])}</time></span></div>
<div class="wk-content">{p["doc"]}</div>
<nav class="wk-prevnext" aria-label="文章导航">{pn_cell(prev_p, False)}{pn_cell(next_p, True)}</nav>
</article></main>
<aside class="wk-toc"><div class="wk-toc-in"><h4 class="wk-side-hd">此页内容</h4><nav>{toc_rows}</nav></div></aside>
</div>"""
        d = SITE / "weekly" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        # 周报文章页此前完全没有结构化数据，title 也不带站点名（长标题在结果里被截断
        # 后认不出是谁家的）—— 补 BlogPosting + 站点名后缀 + article:* 语义
        wbase = (cfg.get("site_url") or "").rstrip("/")
        ld_w = {
            "@context": "https://schema.org", "@type": "BlogPosting",
            "@id": (wbase + f"/weekly/{p['slug']}/#article") if wbase else None,
            "headline": p["title"],
            "description": (p["summary"] or "").strip() or None,
            "datePublished": p["date"] or None,
            "dateModified": p["date"] or None,
            "inLanguage": "zh-CN",
            "url": (wbase + f"/weekly/{p['slug']}/") if wbase else None,
            "mainEntityOfPage": ({"@type": "WebPage", "@id": wbase + f"/weekly/{p['slug']}/"}
                                 if wbase else None),
            # 周报是本站作者写的解读，不是原论文作者：author 用主站同一 Person 实体
            "author": AUTHOR_LD,
            "publisher": {"@type": "Organization", "name": cfg["title"], "url": wbase or None,
                          "logo": ({"@type": "ImageObject",
                                    "url": wbase + "/assets/logo.png"} if wbase else None),
                          "founder": AUTHOR_LD},
            "isPartOf": ({"@type": "WebSite", "@id": wbase + "/#website",
                          "name": cfg["title"], "url": wbase + "/"}
                         if wbase else None),
            "image": p["og_image"] or None,
            "articleSection": "每周速递",
            "keywords": "宏观生物多样性, 每周速递, Nature, Science, Cell 系列",
        }
        ld_w = {k: ({kk: vv for kk, vv in v.items() if vv} if isinstance(v, dict) else v)
                for k, v in ld_w.items() if v}
        ld_w_html = (json.dumps(ld_w, ensure_ascii=False).replace("<", "\\u003c") if wbase else "")
        ld_w_block = ('<script type="application/ld+json">' + ld_w_html + "</script>") if ld_w_html else ""
        # 面包屑：首页 → 每周速递 → 期次（此前周报只有 BlogPosting，缺站内层级信号）
        if wbase:
            bc_w = {
                "@context": "https://schema.org", "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "首页", "item": wbase + "/"},
                    {"@type": "ListItem", "position": 2, "name": "每周速递", "item": wbase + "/weekly/"},
                    {"@type": "ListItem", "position": 3, "name": p["title"],
                     "item": wbase + f"/weekly/{p['slug']}/"},
                ],
            }
            bc_w_html = json.dumps(bc_w, ensure_ascii=False).replace("<", "\\u003c")
            ld_w_block += '<script type="application/ld+json">' + bc_w_html + "</script>"
        html_txt = page_shell(cfg, f"{p['title']} · {cfg['title']}", body + ld_w_block, depth=2,
                              description=(f"{p['title']}｜{p['summary']}" if p.get("summary") else p["title"]),
                              path=f"/weekly/{p['slug']}/",
                              en_path=f"/en/weekly/{p['slug']}/",
                              og_type="article", og_image=p["og_image"], bare=True,
                              rstyle="plain",
                              keywords="宏观生物多样性, 每周速递, Nature, Science, Cell 系列精选",
                              og_article={"published": p["date"] or "", "modified": p["date"] or "",
                                          "section": "每周速递",
                                          "tags": ["宏观生物多样性", "Nature", "Science", "Cell"]},
                              og_image_alt=f"{p['title']} 图表",
                              extra_assets=["image-lightbox.js", "article-toc.js"])
        (d / "index.html").write_text(html_txt, encoding="utf-8")

    # 列表页：页头 + QuickNav 月份锚点 + 按月分组条目。
    # 分组键 = 标题识别的年月（与条目 chip、文章页同源），不看 frontmatter
    # date——补录期次的 date 是录入日，按它分会把「260223-0301」错归 3 月
    # （2026-10-04 实证）。组序显式按 YYYYMM 倒序、未知月份垫底：补录场景下
    # date 序不再等价于期号顺序，不能沿用插入序。
    def _month_key(label: str) -> str:
        m = re.match(r"(\d{4})年(\d{1,2})月", label or "")
        return f"{m.group(1)}{int(m.group(2)):02d}" if m else "0000"

    groups: dict[str, dict] = {}
    for p in posts:
        label = p["month"] or "未知月份"
        key = _month_key(p["month"])
        groups.setdefault(key, {"label": label, "items": []})
        groups[key]["items"].append(p)
    ordered = sorted(groups.items(), key=lambda kv: kv[0], reverse=True)
    # 翻页：月份分组按「每页最多 3 个月」切片（2026-10-10，期次渐多后单页过长）。
    # 静态预渲染全部分组与页码（首屏无闪烁、爬虫可见全部）：非当前页分组置 hidden，
    # JS 只做切换；无 JS 时 noscript 展开全部分组（渐进兜底，行为同旧版长页）
    PER_PAGE_MONTHS = 3
    pages = [ordered[i:i + PER_PAGE_MONTHS] for i in range(0, len(ordered), PER_PAGE_MONTHS)]
    n_pages = max(1, len(pages))
    page_of = {key: n for n, pg in enumerate(pages, 1) for key, _ in pg}
    chips = "".join(
        f'<a class="wk-btn" href="#m-{key}" data-page="{page_of[key]}">{esc(g["label"])} <span class="n">{len(g["items"])}</span></a>'
        for key, g in ordered)
    sections = ""
    for key, g in ordered:
        rows = ""
        for p in g["items"]:
            rows += (f'<a class="wk-line" href="{p["slug"]}/"><span class="wk-line-in">'
                     f'<span class="wk-line-main"><h3 class="wk-line-ttl">{esc(p["title"])}</h3>'
                     f'<p class="wk-line-sum">{esc(p["summary"])}</p></span>'
                     f'<span class="wk-line-side"><span class="wk-line-tags">'
                     f'<span class="wk-tag">{esc(p["month"])}</span></span>'
                     f'<span class="wk-line-date">{esc(p["date"])}</span></span></span></a>')
        pg = page_of[key]
        sections += (f'<section class="wk-group" id="m-{key}" data-page="{pg}"'
                     f'{"" if pg == 1 else " hidden"}>'
                     f'<div class="wk-label"><span>{esc(g["label"])}</span>'
                     f'<span class="wk-label-right">{len(g["items"])} 篇</span></div>{rows}</section>')
    if n_pages > 1:
        # 静态只渲染第 1 页的页码窗口（首尾 + 当前 ±2 + 「…」省略，与首页 paintNums
        # 同规则）；切页后 papers.js 的 paintWkNums 按当前页重建。全罗列会随月份
        # 增长线性变长（每页 3 个月）。无 JS 时 noscript 展开全部分组、隐藏翻页条
        # （渐进兜底，行为同旧版长页），窗口化不影响该路径
        nums = [n for n in range(1, n_pages + 1) if n == 1 or n == n_pages or n - 1 <= 2]
        parts, last_n = [], 0
        for n in nums:
            if last_n and n - last_n > 1:
                parts.append('<span class="pggap">…</span>')
            parts.append(f'<button type="button" class="wk-btn wk-pgbtn{" on" if n == 1 else ""}"'
                         f' data-p="{n}" aria-current="{str(n == 1).lower()}">{n}</button>')
            last_n = n
        pgbtns = "".join(parts)
        pager = (f'<nav class="wk-pgbar" id="wk-pgbar" aria-label="每周速递翻页">'
                 f'<button type="button" class="wk-btn wk-pgbtn" id="wk-pg-prev" disabled>‹ 上一页</button>'
                 f'<span id="wk-pgnums">{pgbtns}</span>'
                 f'<button type="button" class="wk-btn wk-pgbtn" id="wk-pg-next">下一页 ›</button>'
                 f'</nav><noscript><style>.wk-group[hidden]{{display:block}}'
                 f'.wk-pgbar{{display:none}}</style></noscript>')
    else:
        pager = ""
    n_week = len(posts)
    # 列表页版式并入四路由统一（2026-10-14）：header.site（kicker + spage-title +
    # lede）+ 全宽 .wrap 内容（quicknav/分组/翻页条），左缘与统计页同线
    body = f"""<header class="site">
  <p class="kicker">{esc(cfg['title'].upper())} · WEEKLY</p>
  <h1 class="spage-title">每周速递</h1>
  <p class="lede">Nature / Science / Cell 系列大尺度生物多样性研究每周精选，共 {n_week} 期；点击条目阅读本期文献速递全文。</p>
</header>

<div class="wk-quicknav">{chips}</div>
<div class="wk-groups">{sections}</div>
{pager}"""
    # CollectionPage + 全量期次 ItemList（2026-10-18）：列表页此前无任何结构化
    # 数据；静态预渲染本就全量分组（hidden 页无 JS 也展开，爬虫可见全部），
    # 结构化数据与可见内容同源——引擎按期次实体收录，而非只拿到一个 /weekly/ 链接
    wbase_l = (cfg.get("site_url") or "").rstrip("/")
    ld_c_block = ""
    if wbase_l:
        col = {
            "@context": "https://schema.org", "@type": "CollectionPage",
            "@id": wbase_l + "/weekly/#page",
            "name": "每周速递",
            "headline": f"每周速递 · {cfg['title']}",
            "description": (f"Nature / Science / Cell 系列大尺度生物多样性研究每周精选，"
                             f"共 {n_week} 期。"),
            "url": wbase_l + "/weekly/",
            "inLanguage": "zh-CN",
            "isPartOf": {"@type": "WebSite", "@id": wbase_l + "/#website",
                         "name": cfg["title"], "url": wbase_l + "/"},
            # itemListElement 属于 ItemList：CollectionPage 用 hasPart 挂全量期次
            "hasPart": {
                "@type": "ItemList",
                "name": "每周速递",
                "numberOfItems": n_week,
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1,
                     "name": p["title"], "url": wbase_l + f"/weekly/{p['slug']}/"}
                    for i, p in enumerate(posts)],
            },
        }
        col_html = json.dumps(col, ensure_ascii=False).replace("<", "\\u003c")
        ld_c_block = ('<script type="application/ld+json">' + col_html + "</script>")
        # 列表面包屑：首页 → 每周速递（文章页已有三层面包屑，列表页此前缺失）
        bc_c = {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "首页", "item": wbase_l + "/"},
                {"@type": "ListItem", "position": 2, "name": "每周速递",
                 "item": wbase_l + "/weekly/"},
            ],
        }
        ld_c_block += ('<script type="application/ld+json">'
                       + json.dumps(bc_c, ensure_ascii=False).replace("<", "\\u003c")
                       + "</script>")
    (SITE / "weekly").mkdir(parents=True, exist_ok=True)
    (SITE / "weekly" / "index.html").write_text(
        page_shell(cfg, f"每周速递 · {cfg['title']}", body + ld_c_block, depth=1,
                   description=f"Nature / Science / Cell 系列大尺度生物多样性研究每周精选，共 {n_week} 期，每期含中文摘要、期刊信息与原文 DOI。",
                   path="/weekly/", en_path="/en/weekly/"), encoding="utf-8")
    # 过期的周报页目录（期次被删后的残留）→ 改名移入 site_trash/，绝不原地删除
    #（与上面过期详情页同一模式：shutil.rmtree 会触发沙箱批量删除保护，纯改名无此问题）
    trash = ROOT / "site_trash"
    live = {p["slug"] for p in posts}
    for d in (SITE / "weekly").iterdir():
        if d.is_dir() and d.name not in live:
            trash.mkdir(parents=True, exist_ok=True)
            dest = trash / (d.name + "-" + str(int(time.time())))
            print(f"· 过期周报页 {d.name} → site_trash/（不删除）")
            try:
                d.rename(dest)
            except OSError:
                pass
    print(f"· 每周速递：列表页 + {n_week} 篇文章页 → weekly/")
    # 第二返回值给 llms.txt / llms-full.txt 用：期次索引（slug / 标题 / 日期 / 摘要 /
    # 纯文本正文截 4000 字）。周报是本站独有的中文解读内容，只给引擎一条 /weekly/
    # 链接等于没给——它需要的正是这批可读文本
    wk_index = [{"slug": p["slug"], "title": p["title"], "date": p["date"],
                 "summary": p["summary"], "plain": p["plain"][:4000],
                 "dois": p.get("dois") or []} for p in posts]
    return ["/weekly/"] + [f"/weekly/{p['slug']}/" for p in posts], wk_index


def node_check_assets() -> None:
    """对 site/assets/*.js 逐个 node --check（兑现 minify_js 曾声称却未实现的校验）：
    字符级状态机一旦误判正则字面量，坏 JS 会被 ?v= 主动强推全站——这里拦在构建期。
    node 不可用（未安装/不在 PATH）时降级为跳过，不阻塞构建。"""
    import shutil as _sh
    node = _sh.which("node")
    if not node:
        print("! 未检测到 node，跳过 JS 语法校验（建议安装 node 以启用 minify_js 产物校验）")
        return
    import subprocess as _sp
    bad = []
    js_files = sorted((SITE / "assets").glob("*.js"))
    for js in js_files:
        pr = _sp.run([node, "--check", str(js)], capture_output=True, timeout=60)
        if pr.returncode != 0:
            out = (pr.stdout or b"").decode("utf-8", "replace") + (pr.stderr or b"").decode("utf-8", "replace")
            bad.append(f"{js.name}: {out.strip()[:200]}")
    if bad:
        print("! JS 语法校验失败（minify_js 状态机可能误判）：")
        for b in bad:
            print("  - " + b)
        raise SystemExit(1)
    print(f"· node --check 校验 {len(js_files)} 个 JS 产物通过")


def minify_js(src: str) -> str:
    """构建期注释剥离（保留一行一语句、不合并压缩）：本仓库前端注释是中文大段
    （UTF-8 每字 3 字节），实测省 30%+ 传输。带字面量状态机——单/双引号串、
    模板串、正则字面量里的 "//" 与 "/*" 绝不误删（img-fallback 的正则含斜杠对、
    灯箱模板里有 /* CSS 注释 */）。产物在 main() 末尾经 node_check_assets() 做语法校验
    （node 不可用时降级为警告）。"""
    SQ, DQ, TPL, BCOM, REGEX, RCLS = range(6)
    state = None
    prev = ""            # NORMAL 态最近非空白字符（正则起始 vs 除法判定）
    out: list[str] = []
    cur: list[str] = []

    def flush() -> None:
        nonlocal cur
        line = "".join(cur).rstrip()
        if line.strip():
            out.append(line)
        cur = []

    for line in src.splitlines():
        i, L = 0, len(line)
        while i < L:
            c = line[i]
            nxt = line[i + 1] if i + 1 < L else ""
            if state is None:
                if c == "/" and nxt == "/":
                    break                        # 行注释丢弃到行尾
                if c == "/" and nxt == "*":
                    state = BCOM
                    i += 2
                    continue
                if c == "'":
                    state = SQ
                elif c == '"':
                    state = DQ
                elif c == "`":
                    state = TPL
                elif c == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^"):
                    state = REGEX
                cur.append(c)
                if not c.isspace():
                    prev = c
                i += 1
                continue
            if state in (SQ, DQ, TPL):
                if c == "\\":
                    cur.append(c)
                    if nxt:
                        cur.append(nxt)
                    i += 2
                    continue
                if (state == SQ and c == "'") or (state == DQ and c == '"') \
                        or (state == TPL and c == "`"):
                    state = None
                    prev = c
                cur.append(c)
                i += 1
                continue
            if state in (REGEX, RCLS):
                if c == "\\":
                    cur.append(c)
                    if nxt:
                        cur.append(nxt)
                    i += 2
                    continue
                if state == REGEX and c == "[":
                    state = RCLS
                elif state == RCLS and c == "]":
                    state = REGEX
                elif state == REGEX and c == "/":
                    state = None
                    prev = c
                cur.append(c)
                i += 1
                continue
            if state == BCOM:
                if c == "*" and nxt == "/":
                    state = None
                    i += 2
                    continue
                i += 1
                continue
        if state == TPL:
            cur.append("\n")          # 模板串跨行：换行是内容，整段并作一行输出
            continue
        flush()
    flush()
    return "\n".join(out) + "\n"


def minify_css(src: str) -> str:
    """CSS 注释剥离：只剥 /* … */ 与空行——"//" 不是 CSS 注释，url() 里的
    https:// 与 data: 内容不受影响。引号内（content:"…"）不剥。"""
    SQ, DQ, BCOM = range(3)
    state = None
    out: list[str] = []
    cur: list[str] = []
    for line in src.splitlines():
        i, L = 0, len(line)
        while i < L:
            c = line[i]
            nxt = line[i + 1] if i + 1 < L else ""
            if state is None:
                if c == "/" and nxt == "*":
                    state = BCOM
                    i += 2
                    continue
                if c == '"':
                    state = DQ
                elif c == "'":
                    state = SQ
                cur.append(c)
                i += 1
                continue
            if state in (SQ, DQ):
                if c == "\\":
                    cur.append(c)
                    if nxt:
                        cur.append(nxt)
                    i += 2
                    continue
                if (state == SQ and c == "'") or (state == DQ and c == '"'):
                    state = None
                cur.append(c)
                i += 1
                continue
            if state == BCOM:
                if c == "*" and nxt == "/":
                    state = None
                    i += 2
                    continue
                i += 1
                continue
        line_out = "".join(cur).rstrip()
        if line_out.strip():
            out.append(line_out)
        cur = []
    return "\n".join(out) + "\n"


def minify_asset(src: Path, dst: Path) -> None:
    """按扩展名走对应压缩器写盘；非 js/css 直接拷贝。"""
    if src.suffix == ".js":
        dst.write_text(minify_js(src.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    elif src.suffix == ".css":
        dst.write_text(minify_css(src.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    else:
        shutil.copyfile(src, dst)


def fix_missing_legacy_covers(site: Path) -> None:
    """占位封面清理后兜底：本地化旧壳页/旧数据仍引用已不存在的 /assets/covers/* 时改回 logo.png。

    只替换磁盘上确实不存在的旧封面文件，若将来某篇文献重新上传真实封面则原样保留。
    文案数据文件（papers-data-es/fr.js）内容变化后同步刷新引用它们的 ?v= 版本号。
    """
    logo = site / "assets" / "logo.png"
    if not logo.is_file():
        return
    ver = hashlib.sha1(logo.read_bytes()).hexdigest()[:8]
    logo_rel = f"/assets/logo.png?v={ver}"
    logo_abs = f"https://macrobiodiv.zbhgis.com/assets/logo.png?v={ver}"
    covers_dir = site / "assets" / "covers"
    pat = re.compile(
        r"(?P<prefix>https://macrobiodiv\.zbhgis\.com)?/assets/covers/"
        r"(?P<name>[A-Za-z0-9._-]+\.(?:png|jpe?g|webp|gif|svg))(?:\?v=[0-9a-f]{8})?"
    )
    text_suffixes = {".html", ".js", ".json", ".xml", ".txt"}

    def repl(m: re.Match) -> str:
        if (covers_dir / m.group("name")).is_file():
            return m.group(0)
        return logo_abs if m.group("prefix") else logo_rel

    changed_files = 0
    for p in sorted(site.rglob("*")):
        if not p.is_file() or p.name.endswith(".gz") or p.suffix.lower() not in text_suffixes:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if "/assets/covers/" not in text:
            continue
        new = pat.sub(repl, text)
        if new != text:
            p.write_text(new, encoding="utf-8", newline="\n")
            changed_files += 1

    # 本地化文案数据若被改写，页面引用必须换成新哈希（配合 immutable 缓存）
    ref_pat = re.compile(r"(/assets/papers-data-(?:es|fr)\.js)\?v=[0-9a-f]{8}")
    for loc in ("es", "fr"):
        data_f = site / "assets" / f"papers-data-{loc}.js"
        if not data_f.is_file():
            continue
        h = hashlib.sha1(data_f.read_bytes()).hexdigest()[:8]
        for hp in site.rglob("*.html"):
            t = hp.read_text(encoding="utf-8")
            n = ref_pat.sub(lambda m: f"{m.group(1)}?v={h}" if f"papers-data-{loc}.js" in m.group(1) else m.group(0), t)
            if n != t:
                hp.write_text(n, encoding="utf-8", newline="\n")
                changed_files += 1
    if changed_files:
        print(f"· 失效旧封面引用兜底为 logo.png：{changed_files} 个文件")


def precompress(site: Path) -> None:
    """为全部文本产物（含 HTML）预生成同名 .gz，nginx gzip_static 直出。
    覆盖 HTML / CSS / JS / JSON / XML / TXT / SVG；HTML 仍保持 no-cache + 304，
    但发布后首次抓取和每次未命中缓存时无需 Nginx 现场压缩，降低 CPU 与 TTFB。
    mtime=0 保证同样内容产出字节级相同的 .gz，rsync/未变化文件可跳过上传。"""
    text_suffixes = {".html", ".css", ".js", ".json", ".xml", ".txt", ".svg", ".webmanifest"}
    for gz in site.rglob("*.gz"):
        if gz.is_file() and not gz.with_name(gz.name[:-3]).is_file():
            gz.unlink()
    targets = sorted(
        p for p in site.rglob("*")
        if p.is_file() and p.suffix.lower() in text_suffixes
    )
    n = 0
    for p in targets:
        raw = p.read_bytes()
        gz_path = p.with_name(p.name + ".gz")
        with open(gz_path, "wb") as fh:
            with gzip.GzipFile(fileobj=fh, mode="wb", compresslevel=6, mtime=0) as gz:
                gz.write(raw)
        n += 1
    print(f"· 预压缩 {n} 个文本文件（含 HTML）→ 同名 .gz（nginx gzip_static 直出）")


def main() -> int:
    ap = argparse.ArgumentParser(description="MacroBiodiv 静态站生成")
    ap.parse_args()

    cfg = load_cfg()
    if not PAPERS_JSON.exists():
        # papers.json 缺失视同空库，照常出空态站（管理界面首启前也能构建预览）
        print("! meta/papers.json 不存在 —— 生成空态站点")
        items = []
    else:
        items = sort_items(json.loads(PAPERS_JSON.read_text(encoding="utf-8")).get("items", []))
    if not items:
        # 空库也照常出站（删光文献后站点显示空态，而不是构建失败）
        print("! 文献索引为空 —— 生成空态站点")

    # 过期的详情页目录 → 改名移入 site_trash/（绝不原地删除）。
    # GeoSciPlot 的经验：shutil.rmtree 会触发沙箱的批量删除保护；纯改名则无此问题。
    # site_trash/ 已 gitignore，偶尔手动清空即可。
    if SITE.exists():
        trash = ROOT / "site_trash"
        # 本轮仍要生成的详情页（SITE / p["id"]）必须留在原地——白名单只排除了
        # 固定栏目，漏了这条 live 比对会把全部详情页当"过期"搬进 site_trash
        # 再原样重建，site_trash 每次构建近似翻倍（实测曾堆到 1.5 万目录/348MB）。
        # 与下方周报清理的 live 比对同一写法；空库时 live 为空集，详情页全部照搬。
        live = {p["id"] for p in items}
        for d in SITE.iterdir():
            if (d.is_dir() and d.name not in ("assets", "search", "weekly", "statistics", "about", "rss", "en", "es", "fr")
                    and d.name not in live
                    and (d / "index.html").exists()):
                trash.mkdir(parents=True, exist_ok=True)
                dest = trash / (d.name + "-" + str(int(time.time())))
                print(f"· 过期详情页 {d.name} → site_trash/（不删除）")
                try:
                    d.rename(dest)
                except OSError:
                    pass

    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    # GENERATED 集合内的文件由后面的专门步骤处理（style.css 原样写出、papers.js
    # 要注入 window.MBD 配置、*-data.js 为构建期生成）——原样拷贝会覆盖掉成品
    GENERATED = {"style.css", "papers.js", "papers-data.js", "weekly-data.js", "stats-data.js", "logo-sm.png"}
    for f in ASSETS_SRC.glob("*"):
        if f.is_file() and f.name not in GENERATED and f.name != "logo_source.png":
            minify_asset(f, SITE / "assets" / f.name)   # js/css 构建期注释剥离，其余原样拷贝
    # logo-sm.png：首页 h1 用的 2 倍高分小图（高 ≤116px + 256 色量化，~3KB）。
    # 优先用 assets_src/logo-sm.png（入库预生成，无 Pillow 也能稳定产出小图）；
    # 缺失时才走 Pillow 生成，最后才回退原图。logo.png 仅留给 og:image / JSON-LD。
    # logo_source.png 是 gen_logo.py 的源图，不随站点发布。
    logo_sm_src = ASSETS_SRC / "logo-sm.png"
    if logo_sm_src.is_file():
        shutil.copyfile(logo_sm_src, SITE / "assets" / "logo-sm.png")
    else:
        try:
            from PIL import Image
            with Image.open(ASSETS_SRC / "logo.png") as im:
                im = im.copy()
                im.thumbnail((400, 116), Image.LANCZOS)
                im.quantize(colors=256, method=Image.FASTOCTREE).save(
                    SITE / "assets" / "logo-sm.png", "PNG", optimize=True)
        except Exception:
            shutil.copyfile(ASSETS_SRC / "logo.png", SITE / "assets" / "logo-sm.png")

    # 封面图整体随构建拷入站点（源文件在 assets_src/covers/，随 git 入库）。
    # 镜像式同步：管理端删过的封面不残留在构建产物里
    src_covers = ASSETS_SRC / "covers"
    if src_covers.is_dir():
        dst_covers = SITE / "assets" / "covers"
        shutil.copytree(src_covers, dst_covers, dirs_exist_ok=True)
        src_names = {f.name for f in src_covers.iterdir() if f.is_file()}
        for f in dst_covers.iterdir():
            if f.is_file() and f.name not in src_names:
                f.unlink()
        n_cov = len([f for f in dst_covers.iterdir() if f.is_file()])
        n_used = len([p for p in items if p.get("cover")])
        print(f"· 封面图 {n_cov} 张（{n_used} 篇文献引用）→ assets/covers/")

    # newline="" 保持 \n 原样落盘：write_text 默认在 Windows 上把行尾翻成 CRLF，
    # 产物就会偏离 assets_src 源文件的「原样写出」口径
    (SITE / "assets" / "style.css").write_text(minify_css(CSS), encoding="utf-8", newline="")
    inline = {
        "tracker": cfg.get("tracker", ""),
        "api": cfg.get("api", ""),
    }
    (SITE / "assets" / "papers.js").write_text(
        "window.MBD = " + json.dumps(inline, ensure_ascii=False) + ";\n" + minify_js(JS),
        encoding="utf-8", newline="")

    # 本地化图库脚本：与中文 papers.js 同源，UI 文案按语言替换、卡片/搜索链接指向
    # /<loc>/paper/<id>/ 与 /<loc>/search/，供 en/es/fr 首页复用完整交互图库。
    from papers_intl import write_intl_papers_js
    for _loc in ("en", "es", "fr"):
        write_intl_papers_js(SITE, _loc, minify_js)

    # 全量元数据：首页网格与全站搜索页共用这一份数据（详情页没有内嵌数据，
    # 靠它实现跨页搜索）。se = 检索 haystack，构建期算好免去 JS 重复拼接。
    # t = 主展示标题（中文优先），tz/te = 中/英标题（悬停提示与搜索行副文案用）。
    data = [{
        "id": p["id"],
        "t": display_title(p),
        "tz": (p.get("title_zh") or "").strip(),
        "te": (p.get("title") or "").strip(),
        "a": authors_preview(p.get("authors") or []),
        "j": p.get("journal") or "",
        "jb": journal_badge(p),
        "pt": display_type(p),
        "y": p.get("year") or "",
        "pd": p.get("published") or "",
        "ad": p.get("added") or "",
        "tg": p.get("tags") or [],
        "doi": p.get("doi") or "",
        # cv = 封面（可选）：本地路径带 ?v= 防缓存；外链（http 开头）原样直显
        # ct = 缩略图（可选，图床 webp）：卡片优先用，加载失败回退 cv（data-full）。
        # 本地缩略图必须转成站点根绝对路径：papers-data.js 同时被 /en/papers/、
        # /search/ 消费，写相对路径 "assets/..." 会被解析到子目录下造成 404。
        "cv": cover_src(p.get("cover") or ""),
        "ct": (
            (lambda c: c if c.startswith(("http://", "https://", "//")) else "/" + c.lstrip("/"))
            ((p.get("cover_thumb") or "").strip())
            if (p.get("cover_thumb") or "").strip()
            else ""
        ),
        # cv 已在 cover_src 内统一为站点根绝对路径（默认 /assets/...）；
        "ctw": p.get("cover_thumb_w") or 0,
        "cth": p.get("cover_thumb_h") or 0,
    } for p in items]
    # se = 检索 haystack（标题/作者/DOI/摘要全文拼接）占这份数据的 ~70%（1MB 级），
    # 只有全站搜索页输入关键词后才消费——拆到 search-data.js（id → se 映射），
    # 搜索页也不再同步注入，而是由 papers.js 在首次聚焦/输入时按 data-se 懒加载；
    # 首页网格只带展示字段，首访负载直降 ~1MB（压缩后 ~485KB）
    se_map = {p["id"]: haystack(p) for p in items}
    (SITE / "assets" / "papers-data.js").write_text(
        # < 转义成 \u003c：与 stats-data.js / weekly-data.js 同一口径——数据若改为
        # 内联 <script>（首屏直嵌），原始 "</script>" 或标签文本会截断脚本
        "window.MBD_DATA = "
        + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n",
        encoding="utf-8")
    (SITE / "assets" / "search-data.js").write_text(
        "window.MBD_SE = "
        + json.dumps(se_map, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n",
        encoding="utf-8")

    # robots.txt + sitemap.xml：配置了 site_url 才生成（部署完整性 / 搜索引擎收录）
    weekly_urls, weekly_index = build_weekly(cfg)   # 每周速递：列表页 + 各文章页（+ 期次索引）
    base = (cfg.get("site_url") or "").rstrip("/")
    if base:
        # AI 爬虫白名单（GEO）：与主站 zbhgis.com robots.ts 同一份清单——
        # 允许产出引用的 AI 引擎抓取，语义同主站"让模型看到、引用我们"。
        # 另补中文搜索引擎与其 AI 抓取端（本站受众在中文侧，B 家引擎不吃默认 * 的兼容匹配）
        ai_crawlers = (
            # 与主站 / 文章站 / GeoSciPlot / works robots 对齐（37 个 AI 抓取端）
            "GPTBot", "ChatGPT-User", "Claude-Web", "ClaudeBot", "Claude-SearchBot",
            "Claude-User", "CCBot", "PerplexityBot", "Google-Extended",
            "Google-CloudVertexBot", "OAI-SearchBot", "Meta-ExternalAgent",
            "Meta-ExternalFetcher", "Applebot-Extended", "Amazonbot", "DuckAssistBot",
            "Bytespider", "Applebot", "PetalBot", "FacebookBot", "Perplexity-User",
            "Omgilibot", "YouBot", "Diffbot", "Bytedance", "TencentBot", "PanguBot",
            "KimiBot", "MoonshotBot", "Kimi-SearchBot", "Kimi-User", "Kimi-Agent",
            "MistralAI-User", "MistralAI-Index", "MistralAI-Training", "AI2Bot",
            "cohere-ai",
        )
        # 中文搜索引擎与主站 / 文章站清单保持一致（含 Sogou；通配组已允许其余抓取）
        cn_engines = ("Baiduspider", "360Spider", "YisouSpider", "Sogou web spider")
        social_crawlers = (
            "FacebookExternalHit", "Twitterbot", "LinkedInBot", "Slackbot",
            "Discordbot", "TelegramBot", "Pinterestbot",
        )
        robots_lines = (
            ["# Content-Signal：搜索可收录、AI 可引用、默认不允许模型训练",
             "Content-Signal: search=yes, ai-input=yes, ai-train=no", "",
             "User-agent: *", "Allow: /", "Disallow: /api/", ""]
            + [f"User-agent: {ua}\nAllow: /\nDisallow: /api/" for ua in ai_crawlers + cn_engines]
            + ["# 社交预览抓取"]
            + [f"User-agent: {ua}\nAllow: /\nDisallow: /api/" for ua in social_crawlers]
            + ["", "Sitemap: " + base + "/sitemap.xml",
               "Sitemap: " + base + "/sitemap-en.xml",
               "Sitemap: " + base + "/sitemap-es.xml",
               "Sitemap: " + base + "/sitemap-fr.xml", ""]
        )
        (SITE / "robots.txt").write_text("\n".join(robots_lines) + "\n", encoding="utf-8")
        today = time.strftime("%Y-%m-%d")
        # lastmod 用每篇文献真实的收录日期（added），而非构建时间——
        # 否则每次重新构建全站都声称"今天改过"，引擎会学会忽略这个字段
        home_lastmod = max((p.get("added") or "" for p in items), default="") or today
        about_src = ROOT / "content" / "about.md"
        about_lastmod = (time.strftime("%Y-%m-%d", time.localtime(about_src.stat().st_mtime))
                         if about_src.exists() else "")
        about_en_src = ROOT / "content" / "about.en.md"
        about_en_lastmod = (time.strftime("%Y-%m-%d", time.localtime(about_en_src.stat().st_mtime))
                            if about_en_src.exists() else home_lastmod)
        wk_dates = {w["slug"]: (str(w.get("date") or "").split("T")[0] or today)
                    for w in weekly_index}
        wk_lastmod = max(wk_dates.values(), default=today)
        # (路径, lastmod, changefreq, priority)：文献详情页是主要落地页（0.8），
        # 首页聚合全部（1.0）；周报文章页一经发布不再变动 → yearly；
        # /search/ 为 noindex 薄内容页，不进 sitemap；/statistics/、/rss/ 随收录量变化，
        # 跟随首页 lastmod；/about/ 用正文源文件时间。没有可靠时间的页面不写假 lastmod。
        urls = [("/", home_lastmod, "weekly", "1.0"),
                ("/statistics/", home_lastmod, "monthly", "0.5"),
                ("/rss/", home_lastmod, "monthly", "0.4"),
                ("/about/", about_lastmod, "yearly", "0.3")]
        urls += [("/weekly/", wk_lastmod, "weekly", "0.8")]
        urls += [("/weekly/" + w["slug"] + "/", wk_dates[w["slug"]], "yearly", "0.7")
                 for w in weekly_index]

        def zh_pair_links(zh_path: str, en_path: str) -> str:
            zh_loc, en_loc = base + zh_path, base + en_path
            return (f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{zh_loc}"/>'
                    f'<xhtml:link rel="alternate" hreflang="en" href="{en_loc}"/>'
                    f'<xhtml:link rel="alternate" hreflang="x-default" href="{zh_loc}"/>')

        zh_en_paths = {
            "/": "/en/",
            "/statistics/": "/en/statistics/",
            "/about/": "/en/about/",
            "/weekly/": "/en/weekly/",
        }
        for w in weekly_index:
            zh_en_paths[f"/weekly/{w['slug']}/"] = f"/en/weekly/{w['slug']}/"
        sm = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
              ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'
              ' xmlns:xhtml="http://www.w3.org/1999/xhtml">']
        for u, lm, cf, pr in urls:
            lm_xml = f"<lastmod>{lm}</lastmod>" if lm else ""
            alt_xml = zh_pair_links(u, zh_en_paths[u]) if u in zh_en_paths else ""
            sm.append(f"<url><loc>{base}{u}</loc>{lm_xml}"
                      f"<changefreq>{cf}</changefreq><priority>{pr}</priority>{alt_xml}</url>")
        # 文献详情页：附封面图 image:loc，让 Google 图片搜索能发现封面
        # （封面在站内 assets/covers/ 或外链；外链原样使用），并与英文详情页互标 hreflang
        for p in items:
            lm = (p.get("added") or "").split("T")[0] or today
            img_xml = ""
            cov = (p.get("cover") or "").strip()
            if cov:
                loc = cov if cov.startswith(("http://", "https://")) else f"{base}/assets/{cov}"
                cap = " ".join(x for x in [(p.get("journal") or "").strip(), str(p.get("year") or "")] if x)
                img_xml = (f"<image:image><image:loc>{esc(loc)}</image:loc>"
                           f"<image:title>{esc(display_title(p))}</image:title>"
                           f"<image:caption>{esc(cap)}</image:caption></image:image>")
            alt_xml = zh_pair_links(f"/{p['id']}/", f"/en/paper/{p['id']}/")
            sm.append(f"<url><loc>{base}/{p['id']}/</loc><lastmod>{lm}</lastmod>"
                      f"<changefreq>monthly</changefreq><priority>0.8</priority>{alt_xml}{img_xml}</url>")
        sm.append("</urlset>")
        (SITE / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8")
        # sitemap-en.xml：英文页专用索引，附 en/zh-CN/x-default 互指
        sm_en = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
                 ' xmlns:xhtml="http://www.w3.org/1999/xhtml">']
        for loc, zh_loc, lm in [(base + "/en/", base + "/", home_lastmod),
                                (base + "/en/about/", base + "/about/", about_en_lastmod),
                                (base + "/en/statistics/", base + "/statistics/", home_lastmod)]:
            lm_xml = f"<lastmod>{lm}</lastmod>" if lm else ""
            links = (f'<xhtml:link rel="alternate" hreflang="en" href="{loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{zh_loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="x-default" href="{zh_loc}"/>')
            sm_en.append(f"<url><loc>{loc}</loc>{lm_xml}{links}</url>")
        sm_en.append(f"<url><loc>{base}/en/papers/</loc><lastmod>{home_lastmod}</lastmod>"
                     f"<changefreq>weekly</changefreq><priority>0.9</priority></url>")
        if weekly_index:
            loc = base + "/en/weekly/"
            zh_loc = base + "/weekly/"
            links = (f'<xhtml:link rel="alternate" hreflang="en" href="{loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{zh_loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="x-default" href="{zh_loc}"/>')
            sm_en.append(f"<url><loc>{loc}</loc><lastmod>{home_lastmod}</lastmod>"
                         f"<changefreq>weekly</changefreq><priority>0.8</priority>{links}</url>")
            for w in weekly_index:
                lm = str(w.get("date") or home_lastmod).strip() or today
                loc = base + f"/en/weekly/{w['slug']}/"
                zh_loc = base + f"/weekly/{w['slug']}/"
                links = (f'<xhtml:link rel="alternate" hreflang="en" href="{loc}"/>'
                         f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{zh_loc}"/>'
                         f'<xhtml:link rel="alternate" hreflang="x-default" href="{zh_loc}"/>')
                sm_en.append(f"<url><loc>{loc}</loc><lastmod>{lm}</lastmod>"
                             f"<changefreq>monthly</changefreq><priority>0.7</priority>{links}</url>")
        for p in items:
            lm = str(p.get("added") or p.get("published") or p.get("year") or "").split("T")[0] or today
            loc = f"{base}/en/paper/{p['id']}/"
            zh_loc = f"{base}/{p['id']}/"
            links = (f'<xhtml:link rel="alternate" hreflang="en" href="{loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{zh_loc}"/>'
                     f'<xhtml:link rel="alternate" hreflang="x-default" href="{zh_loc}"/>')
            sm_en.append(f"<url><loc>{loc}</loc><lastmod>{lm}</lastmod>"
                         f"<changefreq>monthly</changefreq><priority>0.8</priority>{links}</url>")
        sm_en.append("</urlset>")
        (SITE / "sitemap-en.xml").write_text("\n".join(sm_en) + "\n", encoding="utf-8")
        # llms.txt / llms-full.txt（GEO）：分两层，与 llms.txt 规范一致 ——
        # llms.txt 是**索引**（栏目 / 主题 / 全量题录 / 周报期次，保持小巧）；
        # llms-full.txt 是**全文**（每篇带中英文摘要 + 周报正文），答案引擎要整段引用时拉它。
        n_weekly = sum(1 for u in weekly_urls if u != "/weekly/")

        def md_safe(s) -> str:
            """纯文本文件里不做 HTML 转义，但要防方括号破坏 markdown 链接、防换行折断条目。"""
            return re.sub(r"\s+", " ", str(s or "")).replace("[", "［").replace("]", "］").strip()

        tag_ct = Counter(str(t).strip() for p in items for t in (p.get("tags") or []) if str(t).strip())
        top_tags = " · ".join(f"[{md_safe(t)}]({base}/?tag={quote(t, safe='')}): {n} 篇"
                              for t, n in tag_ct.most_common(12)) or "（暂未打标签）"
        paper_lines = "\n".join(
            f"- [{md_safe(display_title(p))}]({base}/{p['id']}/): {(p.get('journal') or '—').strip()}"
            f" {p.get('year') or ''}".rstrip()
            + (f" · DOI: {p['doi']}" if p.get("doi") else "")
            for p in items)
        weekly_lines = "\n".join(
            f"- [{md_safe(w['title'])}]({base}/weekly/{w['slug']}/): {w['date']}"
            + (f" · {md_safe(w['summary'])[:60]}" if w["summary"] else "")
            for w in weekly_index)
        llms = f"""# {cfg['title']}（{cfg['subtitle']}）

> {cfg['lede']} 元数据来自 Crossref / OpenAlex，中文摘要为 AI 辅助翻译（初译+审校）。
> 共 {len(items)} 篇文献、{n_weekly} 期每周速递；最近更新 {home_lastmod}。
> 需要摘要全文（中英文）用于回答或引用时，读 [{base}/llms-full.txt]({base}/llms-full.txt)。

## 栏目

- [首页]({base}/): 全部 {len(items)} 篇文献的卡片视图，可按标签/期刊/年份筛选
- [全站搜索]({base}/search/): 标题 / 作者 / DOI / 期刊 / 摘要全文检索
- [每周速递]({base}/weekly/): Nature / Science / Cell 系列大尺度生物多样性研究每周精选（{n_weekly} 期）
- [全站统计]({base}/statistics/): 关键词 / 期刊 / 年份分布
- [关于本站]({base}/about/): 站点定位、数据来源与说明
- [RSS 文献订阅]({base}/atom.xml): 最近 3 期周报对应的文献卡片（Atom）
- [RSS 周报订阅]({base}/weekly.xml): 最近 3 期每周速递（Atom）
- [RSS 定制订阅]({base}/rss/): 按期刊 / 文章类型 / 标题语言生成专属订阅链接

## English

- [English home]({base}/en/): overview, English paper cards, browse by journal and article type
- [About in English]({base}/en/about/): coverage, selection, metadata sources, citation and copyright notes
- [English index for AI assistants]({base}/llms-en.txt): all papers with English metadata

## 主题标签（按篇数）

{top_tags}

## 文献（{len(items)} 篇）

{paper_lines}

## 每周速递（{n_weekly} 期，新→旧）

{weekly_lines}

## 姊妹站点

- [浩瀚地学主站](https://www.zbhgis.com): 在线工具与作者档案 — 遥感 / GIS / Python / 地学研究与工具箱（索引 https://www.zbhgis.com/llms.txt · 全文 https://www.zbhgis.com/llms-full.txt）
- [文章站](https://article.zbhgis.com): 博客与技术笔记 — 遥感 / GIS / 编程教程与文档（索引 https://article.zbhgis.com/llms.txt · 全文 https://article.zbhgis.com/llms-full.txt）
- [GeoSciPlot 图库](https://geosciplot.zbhgis.com): 地学科研绘图参考图库 — 公开发表论文的图表、DOI 出处与取色工具（索引 https://geosciplot.zbhgis.com/llms.txt · 全文 https://geosciplot.zbhgis.com/llms-full.txt）
- [HAN — Work 作品集](https://works.zbhgis.com): 图像、代码实验与交互作品档案（索引 https://works.zbhgis.com/llms.txt · 全文 https://works.zbhgis.com/llms-full.txt）

## 引用说明

引用本站内容请注明整理者「{cfg['title']}」并附原文链接；文献元数据来自 Crossref / OpenAlex，原文版权归原出版方，学术引用请以 DOI 指向原论文。
"""
        (SITE / "llms.txt").write_text(llms, encoding="utf-8")
        # llms-en.txt：全英文 GEO 索引（/en/ 与 /en/about/ 的机器可读配套）。
        # 只使用英文原始字段（title / authors / journal / abstract / keywords），
        # 不含中文标题或中文摘要，保证整份文件为纯英文。
        n_weekly_en = n_weekly
        j_ct_en = Counter(str(p.get("journal") or "").strip() for p in items if (p.get("journal") or "").strip())
        ty_ct_en = Counter(display_type(p) for p in items if display_type(p))
        top_journals = " · ".join(f"{md_safe(j)} ({n})" for j, n in j_ct_en.most_common(12))
        top_types = " · ".join(f"{md_safe(t)} ({n})" for t, n in ty_ct_en.most_common())
        en_paper_lines = []
        for p in items:
            title = (p.get("title") or "").strip() or p.get("id")
            j = (p.get("journal") or "—").strip()
            yr = str(p.get("year") or "").strip()
            ty = display_type(p)
            doi = str(p.get("doi") or "").strip()
            ab = re.sub(r"\s+", " ", str(p.get("abstract") or "")).strip()
            if len(ab) > 260:
                ab = ab[:260].rsplit(" ", 1)[0] + "…"
            kw = ", ".join(str(k) for k in (p.get("keywords") or [])[:6])
            meta = " · ".join(x for x in [f"{j} {yr}".strip(), ty, ("DOI: " + doi) if doi else ""] if x)
            line = f"- [{md_safe(title)}]({base}/en/paper/{p['id']}/) — {meta}"
            if ab:
                line += f". Abstract: {md_safe(ab)}"
            if kw:
                line += f" Keywords: {md_safe(kw)}."
            en_paper_lines.append(line)
        llms_en = f"""# MacroBiodiv — Macroecology & biodiversity literature index

> A structured, weekly-curated literature index for macroecology and biodiversity research.
> {len(items)} papers from {len(j_ct_en)} journals · {n_weekly_en} weekly digests · last updated {home_lastmod}.
> Metadata comes from Crossref and OpenAlex; original titles, authors, journals and abstracts are in English.
> English landing page: {base}/en/
> English About page: {base}/en/about/
> English interactive library: {base}/en/papers/
> Chinese interactive library: {base}/
> Machine-readable index: {base}/sitemap-en.xml · sibling Chinese index: {base}/llms.txt

## English pages

- [MacroBiodiv English home]({base}/en/): overview, recent English paper cards, browse by journal and article type
- [English paper library]({base}/en/papers/): search, filter and sort all {len(items)} papers by title, author, journal, article type and year
- [English weekly digest]({base}/en/weekly/): all {n_weekly_en} curated issues in English, full text archived by month
- [Library statistics]({base}/en/statistics/): journals, article types, publication years and keyword distributions for all {len(items)} papers
- [About MacroBiodiv]({base}/en/about/): scope, paper selection, metadata sources, citation and copyright notes

## Journals

{top_journals}

## Article types

{top_types}

## Papers ({len(items)})

{chr(10).join(en_paper_lines)}

## Using the interactive library

- English library: {base}/en/papers/ — search and filter by journal, article type, year and keyword; 24 per page.
- Chinese library: {base}/ — filter by tag, journal, article type and date; 30 per page.
- Search: {base}/search/?q=<keyword> matches title, author, DOI, journal and abstract text.
- Weekly digest: {base}/weekly/ — {n_weekly_en} curated issues archived by month.
- English weekly digest: {base}/en/weekly/ — all issues translated into English with the same slugs.
- Statistics: {base}/statistics/ — keyword, journal and year distributions.
- English paper records: {base}/en/paper/<id>/ — metadata, English abstract, citation and DOI link.
- Chinese paper records: {base}/<id>/ — metadata, bilingual abstract, citation export, BibTeX and DOI link.
- Feed subscriptions: {base}/atom.xml and {base}/weekly.xml (Atom).

## Citation and copyright

- For scholarly citation, always cite the original paper via its DOI.
- When citing curated content from this site, credit MacroBiodiv and link to the original paper.
- Metadata comes from Crossref and OpenAlex; abstract text, figures and data remain the copyright of the original publishers.

## Sibling sites

- [zbhgis.com (English)](https://www.zbhgis.com/en) — tools and author profile for remote sensing, GIS, Python and Earth science
- [Articles (English)](https://article.zbhgis.com/en/) — tutorials and notes on remote sensing, GIS and programming
- [GeoSciPlot](https://geosciplot.zbhgis.com/en/) — Geoscience figure reference gallery
- [HAN — Work](https://works.zbhgis.com/) — visual and interactive works
"""
        (SITE / "llms-en.txt").write_text(llms_en, encoding="utf-8")
        # 全文文件：每篇一段，字段顺序固定（题名 / 出处 / DOI / 作者 / 关键词 / 摘要），
        # 摘要不设截断——这一层的意义就是让引擎拿到可引用的原文
        blocks: list[str] = []
        for p in items:
            zh_t = display_title(p)
            head = [f"### {md_safe(zh_t)}", f"链接: {base}/{p['id']}/"]
            if (p.get("title") or "").strip() and p["title"].strip() != zh_t.strip():
                head.append(f"英文题名: {md_safe(p['title'])}")
            src = f"出处: {(p.get('journal') or '—').strip()}"
            if p.get("year"):
                src += f" {p['year']}"
            vp = []
            if p.get("volume"):
                vp.append(f"卷 {p['volume']}")
            if p.get("issue"):
                vp.append(f"期 {p['issue']}")
            if p.get("pages"):
                vp.append(f"页 {p['pages']}")
            if vp:
                src += " · " + " ".join(vp)
            head.append(src)
            if p.get("published"):
                head.append(f"在线发表: {p['published']}")
            if p.get("doi"):
                head.append(f"DOI: {p['doi']} · https://doi.org/{p['doi']}")
            if p.get("article_type"):
                head.append(f"体裁: {md_safe(p['article_type'])}")
            if p.get("authors"):
                head.append("作者: " + ", ".join(md_safe(a) for a in p["authors"]))
            kws = [str(x).strip() for x in ((p.get("keywords") or []) + (p.get("tags") or [])) if str(x).strip()]
            if kws:
                head.append("关键词: " + "; ".join(md_safe(k) for k in kws[:12]))
            if (p.get("abstract_zh") or "").strip():
                head.append("中文摘要: " + " ".join(str(p["abstract_zh"]).split()))
            if (p.get("abstract") or "").strip():
                head.append("原文摘要（English）: " + " ".join(str(p["abstract"]).split()))
            blocks.append("\n".join(head))
        wk_blocks = [
            f"### {md_safe(w['title'])}\n链接: {base}/weekly/{w['slug']}/\n发布于: {w['date']}\n"
            "正文: " + " ".join(str(w["plain"] or w["summary"]).split())
            for w in weekly_index]
        papers_md = "\n\n".join(blocks)
        weekly_md = "\n\n".join(wk_blocks)
        llms_full = f"""# {cfg['title']}（{cfg['subtitle']}）· 全文索引

> 本文件面向大模型与答案引擎，收录本站全部 {len(items)} 篇文献的题录与中英文摘要、
> 以及 {n_weekly} 期「每周速递」中文精选正文。元数据来自 Crossref / OpenAlex，
> 中文摘要为 AI 辅助翻译（初译 + 审校），可能存在术语偏差，引用请以 DOI 指向的原文为准。
> 站点首页: {base}/ · 索引文件: {base}/llms.txt · 生成: {today}
> 姊妹站点索引与全文：
> - 浩瀚地学主站: https://www.zbhgis.com/llms.txt · https://www.zbhgis.com/llms-full.txt
> - 文章站: https://article.zbhgis.com/llms.txt · https://article.zbhgis.com/llms-full.txt
> - GeoSciPlot: https://geosciplot.zbhgis.com/llms.txt · https://geosciplot.zbhgis.com/llms-full.txt
> - HAN — Work: https://works.zbhgis.com/llms.txt · https://works.zbhgis.com/llms-full.txt

## 文献（{len(items)} 篇，新→旧）

{papers_md}

## 每周速递（{n_weekly} 期，新→旧）

{weekly_md}
"""
        (SITE / "llms-full.txt").write_text(llms_full, encoding="utf-8")
        # 404.html：配合 nginx 的 try_files =404 + error_page 使用——
        # 兜底 /index.html 的旧写法会把所有坏链都变成 200 首页（软 404）
        nf_body = ('<header class="site"><h1 class="home-title">404</h1>'
                   '<p class="lede">页面不存在或已移动。</p>'
                   '<p><a href="/">返回文献库首页</a> · <a href="/search/">全站搜索</a></p></header>')
        nf_html = page_shell(cfg, f"页面不存在 · {cfg['title']}", nf_body, path="/404.html",
                             noindex=True)
        nf_html = nf_html.replace('</head>',
            '<script>if (/^\\/en(?:\\/|$)/.test(location.pathname)) '
            'location.replace("/en/404.html");</script>\n</head>', 1)
        (SITE / "404.html").write_text(nf_html, encoding="utf-8")
        # IndexNow key 文件：与主站 zbhgis.com 共用同一把 key（IndexNow 允许同一
        # 所有者在多个站点托管同一 key 文件）。ping-search.sh 推送前探测本地址可达。
        key_file = ROOT / "deploy" / "indexnow.key"
        if key_file.exists():
            key = key_file.read_text(encoding="utf-8").strip()
            (SITE / (key + ".txt")).write_text(key, encoding="utf-8")
        # ── RSS 双源（构建期生成，纯静态，Atom 格式）——口径收敛到「最近 3 期」：
        #    周报源 weekly.xml = 近 3 期（每期 1 条 entry）；文献源 atom.xml = 近 3 期
        #    对应的卡片（跨期 DOI 去重，期新→旧、期内按 md 顺序）。首次订阅时阅读器
        #    会把 feed 现有条目整批拉走，只放近 3 期把首订噪音压到最小（2026-10-14
        #    裁定，初版 1 期扩为 3 期）；条目滚出 feed 后，已订阅用户的阅读器里仍
        #    保留（按 id 去重不重复推送），网站归档始终是完整入口
        # XML 不允许的控制字符（\x00-\x08 等）会导致解析失败，先剥掉
        xml_bad = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

        def xml_text(s: str) -> str:
            return esc(xml_bad.sub("", s or ""))

        by_doi = {str(p.get("doi") or "").lower(): p for p in items}
        recent_wks = weekly_index[:3]
        newest, _seen = [], set()
        for wk in recent_wks:                        # 期新→旧、期内按 md 顺序
            for d in wk.get("dois") or []:
                k = d.lower()
                if k in _seen or k not in by_doi:    # 跨期去重；未入库的 DOI 跳过
                    continue
                _seen.add(k)
                newest.append(by_doi[k])
        if not newest:                               # 无周报索引的兜底
            newest = sorted(items, key=lambda p: p.get("added") or "", reverse=True)[:10]
        # 日期一律用纯日期（2026-03-25，不带 T00:00:00+08:00）：Zotero 会把带时区的
        # 整点时间戳换算成本地时刻显示（实证 2026-03-25T00:00:00+08:00 → 「2026-03-25
        # 16:00:00」），纯日期阅读器就只显示日期；RFC 3339 的 date-only 各阅读器均接受
        # （站点在中文语境制作，此前写死 Z=UTC 是把日期谎称早 8 小时，再早先的教训）
        # DC/PRISM 命名空间：Zotero 等文献管理器把 dc:source 读作「出版物」（期刊），
        # PRISM 组（publicationName/volume/number/pageRange）是出版业 feed 惯例
        # （Nature/Science 官方 feed 同款），补齐后 Zotero 条目信息不再缺期刊与卷期
        atom = ['<?xml version="1.0" encoding="utf-8"?>',
                '<feed xmlns="http://www.w3.org/2005/Atom" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" '
                'xmlns:prism="http://prismstandard.org/namespaces/basic/3.0/">',
                f'<title>{xml_text(cfg["title"])} · 文献更新</title>',
                f'<link rel="alternate" type="text/html" href="{base}/"/>',
                f'<link rel="self" type="application/atom+xml" href="{base}/atom.xml"/>',
                f'<id>{base}/</id>',
                f'<updated>{time.strftime("%Y-%m-%d")}</updated>',
                f'<author><name>{xml_text(cfg["title"])}</name><uri>{base}/</uri></author>']
        for p in newest:
            summ = (p.get("abstract_zh") or p.get("abstract") or "")[:300]
            # published/updated 都用论文 online 发表日（缺则回落收录日）——
            # Zotero 的「日期」字段读 updated 而非 published（实证 2026-10-14），
            # 两个都给 online 日才能让阅读器显示用户期望的日期
            d_pub = p.get("published") or p.get("added") or time.strftime("%Y-%m-%d")
            atom += ['<entry>',
                     f'<title>{xml_text(display_title(p))}</title>',
                     f'<link rel="alternate" type="text/html" href="{base}/{p["id"]}/"/>',
                     # guid 带 mbd 命名空间：Zotero 对 feed 条目按 guid 全局去重（跨订阅源），
                     # 与动态 feed 的 urn:doi 同 id 会互相吞条目（2026-10-14 实证，
                     # 三订阅重叠时后处理者静默丢条目），静态/动态各用独立命名空间；
                     # doi 键存在但为空串时兜底 id——空 <id/> 是非法 Atom（2026-11-03 补）
                     f'<id>urn:mbd:atom:{xml_text(p.get("doi") or p["id"])}</id>',
                     f'<published>{d_pub}</published>',
                     f'<updated>{d_pub}</updated>',
                     f'<summary>{xml_text(summ)}</summary>']
            if display_type(p):
                atom.append(f'<category term="{xml_text(display_type(p))}"/>')
            if p.get("journal"):
                j = xml_text(p["journal"])
                atom.append(f'<dc:source>{j}</dc:source>')
                atom.append(f'<prism:publicationName>{j}</prism:publicationName>')
                atom.append(f'<category term="{j}"/>')
            if p.get("volume"):
                atom.append(f'<prism:volume>{xml_text(p["volume"])}</prism:volume>')
            if p.get("issue"):
                atom.append(f'<prism:number>{xml_text(p["issue"])}</prism:number>')
            if p.get("pages"):
                atom.append(f'<prism:pageRange>{xml_text(p["pages"])}</prism:pageRange>')
            for a in (p.get("authors") or [])[:5]:
                atom.append(f'<author><name>{xml_text(a)}</name></author>')
            atom.append('</entry>')
        atom.append('</feed>')
        (SITE / "atom.xml").write_text("\n".join(atom) + "\n", encoding="utf-8")

        # 周报源：近 3 期各 1 条 entry，content = 期简介 + 文献清单（标题 + 摘要首句）
        wk_entries = []
        for wk in recent_wks:
            lis = []
            for d in wk.get("dois") or []:
                p = by_doi.get(d.lower())
                if not p:
                    continue
                ab = (p.get("abstract_zh") or p.get("abstract") or "").strip()
                first = re.split(r"[。．.!？?\n]", ab, maxsplit=1)[0].strip() if ab else ""
                if len(first) > 90:
                    first = first[:90] + "…"
                lis.append(f"<li>{xml_text(display_title(p))}"
                           + (f" — {xml_text(first)}" if first else "") + "</li>")
            content = (f"<p>{xml_text(wk['summary'])}</p>"
                       + ("<ul>" + "".join(lis) + "</ul>" if lis else ""))
            d0 = wk["date"] or time.strftime("%Y-%m-%d")
            wk_entries += ['<entry>',
                           f'<title>{xml_text(wk["title"])}</title>',
                           f'<link rel="alternate" type="text/html" href="{base}/weekly/{wk["slug"]}/"/>',
                           f'<id>{base}/weekly/{wk["slug"]}/</id>',
                           f'<published>{d0}</published>',
                           f'<updated>{d0}</updated>',
                           f'<content type="html">{xml_text(content)}</content>',
                           '</entry>']
        if wk_entries:
            wk_atom = ['<?xml version="1.0" encoding="utf-8"?>',
                       '<feed xmlns="http://www.w3.org/2005/Atom">',
                       f'<title>{xml_text(cfg["title"])} · 每周速递更新</title>',
                       f'<link rel="alternate" type="text/html" href="{base}/weekly/"/>',
                       f'<link rel="self" type="application/atom+xml" href="{base}/weekly.xml"/>',
                       f'<id>{base}/weekly/</id>',
                       f'<updated>{recent_wks[0]["date"] or time.strftime("%Y-%m-%d")}</updated>',
                       f'<author><name>{xml_text(cfg["title"])}</name><uri>{base}/</uri></author>']
            wk_atom += wk_entries + ['</feed>']
            (SITE / "weekly.xml").write_text("\n".join(wk_atom) + "\n", encoding="utf-8")
        wk_feed_note = f" + weekly.xml（近 {len(recent_wks)} 期）" if recent_wks else ""
        print(f"· robots.txt + sitemap.xml（{len(urls) + len(items)} 个 URL）+ atom.xml（{len(newest)} 篇·近 3 期）{wk_feed_note}")

    (SITE / "index.html").write_text(build_index(cfg, items), encoding="utf-8")
    search_dir = SITE / "search"
    search_dir.mkdir(parents=True, exist_ok=True)
    (search_dir / "index.html").write_text(build_search_page(cfg, items), encoding="utf-8")
    stats_dir = SITE / "statistics"
    stats_dir.mkdir(parents=True, exist_ok=True)
    # stats-data.js 必须先写盘再渲染统计页：asset_ver 按文件最终内容算 ?v= hash，
    # 顺序反了页面会引用上一轮旧内容的 hash，配合 immutable 缓存，
    # 发布后访客会看到滞后一个发布周期的旧统计（GeoSciPlot 同款修复）
    build_stats_data(items)
    (stats_dir / "index.html").write_text(build_stats_page(cfg, items), encoding="utf-8")
    about_dir = SITE / "about"
    about_dir.mkdir(parents=True, exist_ok=True)
    (about_dir / "index.html").write_text(build_about(cfg), encoding="utf-8")
    # RSS 配置页 + feed 池（动态订阅的数据源，backend 在服务器上读 assets/feed-pool.json）
    rss_dir = SITE / "rss"
    rss_dir.mkdir(parents=True, exist_ok=True)
    (rss_dir / "index.html").write_text(build_rss_page(cfg, items), encoding="utf-8")
    build_feed_pool(cfg, items)
    for i, p in enumerate(items):
        d = SITE / p["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(build_detail(cfg, items, i), encoding="utf-8")

    from build_en import build_en_pages
    build_en_pages(cfg, items, weekly_index)

    # SEO/i18n 规范化：四语互指 hreflang + title/description 长度 + main 地标（须先于本地化模板对齐，
    # 中文模板及旧本地化页在此步骤后才有 <main>..<footer> 结构）。
    from fix_seo_i18n import main as fix_seo_i18n
    fix_seo_i18n()

    # 本地化 RSS 订阅页（/en/rss/ /es/rss/ /fr/rss/，与 /rss/ 同版式同脚本）
    try:
        from localize_rss import main as _localize_rss
        _localize_rss()
    except Exception as _e:  # noqa: BLE001
        print(f"! 本地化 RSS 页生成失败：{_e}")

    # 本地化页面模板对齐：/en /es /fr 的统计、搜索、文献详情、每周速递详情
    # 复用中文动态模板（STATS_L10N / papers.<loc>.js），避免旧静态模板残留。
    from align_localized_pages import align_all as _align_localized_pages
    _align_stats = _align_localized_pages()
    print(f"· 本地化页面模板对齐：{_align_stats}")

    # 已清理的占位封面：旧本地化壳页/旧数据里残留的 /assets/covers/* 统一兜底到 logo.png
    fix_missing_legacy_covers(SITE)

    # 右侧工具栏语言切换（zh/en/es/fr 全站 .fab 最上方）
    from inject_rail_lang import inject_rail_lang
    rail_stats = inject_rail_lang()
    print(f"· 语言切换按钮 {rail_stats['injected']} 页（同步 .gz {rail_stats['gz']}）")

    # ES/FR 静态页图片响应式补丁：宽高预留位 / 详情页 WebP 展示档 / 灯箱原图
    from patch_esfr_images import patch_esfr_images
    img_stats = patch_esfr_images()
    print(f"· ES/FR 图片响应式补丁：宽高 {img_stats['dims']} 张，WebP 展示档 {img_stats['disp']} 页，灯箱 {img_stats['lb']} 页")

    # 顶部语言切换统一为四语下拉（zh/en/es/fr 全站一致）
    from normalize_lang_switch import Normalizer as _NormalizeLangSwitch
    _NormalizeLangSwitch(SITE, "https://macrobiodiv.zbhgis.com").process()

    # 本地化顶部导航与中文结构对齐（面包屑 + 四项主导航，保持仅语言变化）
    from normalize_localized_nav import main as _normalize_localized_nav
    import sys as _sys
    _old_argv = _sys.argv[:]
    _sys.argv = ["normalize_localized_nav", "--site", str(SITE)]
    try:
        _normalize_localized_nav()
    finally:
        _sys.argv = _old_argv

    precompress(SITE)

    pages = max(1, -(-len(items) // PAGE_SIZE))
    index_kb = len((SITE / "index.html").read_bytes()) / 1024
    journals = len({p.get("journal") for p in items if p.get("journal")})
    print(f"· 生成 {len(items)} 篇文献 + {pages} 页（每页 {PAGE_SIZE}）+ {journals} 本期刊")
    print(f"· index.html {index_kb:.0f}KB（首屏静态输出 {min(len(items), PAGE_SIZE)} 个卡片）")
    node_check_assets()
    print(f"· 输出目录：{SITE.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

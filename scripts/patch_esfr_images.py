"""ES/FR 静态页图片响应式补丁（幂等）。

MacroBiodiv 的 ES/FR 页面为历史静态产物，不经过 build_site/build_en 的模板渲染，
但会随每次构建被 SEO 规范化与 rail 注入重写。本模块在每次构建末尾补齐：
1. 首页/图书馆卡片与详情页封面图的 width/height 预留位（防 CLS）；
2. 详情页有 cover_disp 展示档时改用 1200px WebP，灯箱保留原图；
3. ES/FR 周报正文图按 meta/wk-img-dims.json 补 width/height；
4. 需要灯箱的 ES/FR 页面补齐本地化 image-lightbox.{loc}.js 与挂接调用。
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

from img_dims import cover_size

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LOCALES = ("es", "fr")

_IMG_RE = re.compile(r"<img\b[^>]*>", re.I)
_ATTR_RE = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*"([^"]*)"')


def _attr(tag: str, name: str) -> str:
    m = re.search(rf'\b{re.escape(name)}="([^"]*)"', tag)
    return m.group(1) if m else ""


def _insert_attr(tag: str, name: str, value: str) -> str:
    if re.search(rf"\b{re.escape(name)}=", tag):
        return tag
    return re.sub(r"\s*/?>$", f' {name}="{html.escape(str(value), quote=True)}">', tag, count=1)


def _replace_attr(tag: str, name: str, value: str) -> str:
    pat = re.compile(rf'\b{re.escape(name)}="[^"]*"')
    if pat.search(tag):
        return pat.sub(f'{name}="{html.escape(str(value), quote=True)}"', tag, count=1)
    return _insert_attr(tag, name, value)


def _asset_ver(name: str) -> str:
    f = SITE / "assets" / name
    return hashlib.sha1(f.read_bytes()).hexdigest()[:8] if f.is_file() else ""


def _ensure_lightbox(doc: str, loc: str, add_script: bool) -> tuple[str, bool]:
    """给文档补齐本地化灯箱脚本与挂接调用（已存在则不动）。返回 (doc, changed)。"""
    changed = False
    script_name = f"image-lightbox.{loc}.js"
    if add_script and f'/assets/{script_name}' not in doc:
        ver = _asset_ver(script_name)
        tag = f'<script src="/assets/{script_name}?v={ver}"></script>\n'
        if "</body>" in doc:
            doc = doc.replace("</body>", tag + "</body>", 1)
            changed = True
    if f'/assets/{script_name}' in doc and "attachImageLightbox" not in doc:
        attach = (
            '<script>document.addEventListener("DOMContentLoaded",function(){'
            'try{if(window.ImageLightbox)window.ImageLightbox.attachImageLightbox('
            'document.body,{exclude:".mnav-brand img"})}catch(e){}});</script>\n'
        )
        if "</body>" in doc:
            doc = doc.replace("</body>", attach + "</body>", 1)
            changed = True
    return doc, changed


def patch_esfr_images() -> dict:
    papers_path = ROOT / "meta" / "papers.json"
    raw = json.loads(papers_path.read_text(encoding="utf-8"))
    items = raw.get("items") if isinstance(raw, dict) else raw
    papers = {str(p.get("id")): p for p in (items or []) if p.get("id")}

    wk_dims: dict = {}
    wk_path = ROOT / "meta" / "wk-img-dims.json"
    if wk_path.exists():
        try:
            wk_dims = json.loads(wk_path.read_text(encoding="utf-8"))
        except Exception:
            wk_dims = {}

    stats = {"dims": 0, "disp": 0, "lb": 0}

    for loc in LOCALES:
        base = SITE / loc
        if not base.is_dir():
            continue

        # 1) 列表/首页卡片 + 详情页封面
        for p in base.rglob("index.html"):
            rel = p.relative_to(base).parts
            top = rel[0] if rel else ""
            if top == "weekly":
                continue
            doc = p.read_text(encoding="utf-8")
            orig = doc

            if top == "paper" and len(rel) >= 3 and rel[1] in papers:
                paper = papers[rel[1]]
                cov = (paper.get("cover") or "").strip()
                disp = (paper.get("cover_disp") or "").strip()
                dw = int(paper.get("cover_disp_w") or 0)
                dh = int(paper.get("cover_disp_h") or 0)

                def fix_cover(m: re.Match) -> str:
                    nonlocal doc
                    head, tag = m.group(1), m.group(2)
                    alt = _attr(tag, "alt")
                    if disp and dw and dh:
                        new = (
                            f'<img src="{html.escape(disp, quote=True)}" width="{dw}" height="{dh}" '
                            f'data-lightbox-src="{html.escape(cov, quote=True)}" '
                            f'alt="{alt}" loading="eager" decoding="async">'
                        )
                        stats["disp"] += 1
                    else:
                        if cov and not cov.startswith(("http://", "https://")):
                            size = cover_size(cov, ROOT)
                        else:
                            size = None
                        if not size:
                            tw, th = int(paper.get("cover_thumb_w") or 0), int(paper.get("cover_thumb_h") or 0)
                            size = (tw, th) if tw and th else None
                        new = tag
                        if size:
                            new = _insert_attr(new, "width", size[0])
                            new = _insert_attr(new, "height", size[1])
                        new = _insert_attr(new, "decoding", "async")
                        if "loading=" not in new:
                            new = _insert_attr(new, "loading", "eager")
                    return head + new

                doc = re.sub(
                    r'(<figure class="en-record-cover">\s*)(<img\b[^>]*>)',
                    fix_cover, doc, count=1, flags=re.I,
                )

            # 列表卡片本地封面（class="c-cov" src="/assets/covers/<id>.png"）
            def fix_card(m: re.Match) -> str:
                nonlocal doc
                tag = m.group(0)
                if re.search(r"\bwidth=", tag) and re.search(r"\bheight=", tag):
                    return tag
                src = _attr(tag, "src")
                mm = re.match(r"/assets/covers/([^\"?]+)", src)
                if not mm:
                    return tag
                size = cover_size("covers/" + mm.group(1), ROOT)
                if not size:
                    return tag
                tag = _insert_attr(tag, "width", size[0])
                tag = _insert_attr(tag, "height", size[1])
                stats["dims"] += 1
                return tag

            doc = re.sub(r'<img\b[^>]*\bclass="c-cov"[^>]*>', fix_card, doc)

            if doc != orig:
                p.write_text(doc, encoding="utf-8")

            # 详情页有展示档时启用本地化灯箱
            if top == "paper" and "data-lightbox-src" in doc:
                new_doc, lb_changed = _ensure_lightbox(doc, loc, add_script=True)
                if lb_changed:
                    p.write_text(new_doc, encoding="utf-8")
                    stats["lb"] += 1

        # 2) 周报正文图补宽高；已有本地化灯箱脚本则补齐挂接
        wk_root = base / "weekly"
        if wk_root.is_dir():
            for p in wk_root.rglob("index.html"):
                doc = p.read_text(encoding="utf-8")
                orig = doc

                def fix_wk_img(m: re.Match) -> str:
                    nonlocal doc
                    tag = m.group(0)
                    if re.search(r"\bwidth=", tag) and re.search(r"\bheight=", tag):
                        return tag
                    src = html.unescape(_attr(tag, "src"))
                    wh = wk_dims.get(src)
                    if not wh or not wh[0] or not wh[1]:
                        return tag
                    tag = _insert_attr(tag, "width", wh[0])
                    tag = _insert_attr(tag, "height", wh[1])
                    stats["dims"] += 1
                    return tag

                doc = re.sub(r"<img\b[^>]*>", fix_wk_img, doc)
                doc, lb_changed = _ensure_lightbox(doc, loc, add_script=False)
                if lb_changed:
                    stats["lb"] += 1
                if doc != orig:
                    p.write_text(doc, encoding="utf-8")

    return stats


if __name__ == "__main__":
    print(patch_esfr_images())

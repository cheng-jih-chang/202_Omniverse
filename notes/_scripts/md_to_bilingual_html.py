# -*- coding: utf-8 -*-
"""Convert a project zh_tw Markdown note into bilingual offline HTML."""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path


def load_template_parts(template_path: Path) -> tuple[str, str]:
    text = template_path.read_text(encoding="utf-8")
    style_m = re.search(r"<style>\n(.*?)</style>", text, re.S)
    script_m = re.search(r"<script>\n(.*?)</script>\s*</body>", text, re.S)
    if not style_m or not script_m:
        raise RuntimeError("Template missing style or script block")
    return style_m.group(1), script_m.group(1)


EN_TITLES = {
    "目錄": "Contents",
    "OpenUSD 是什麼": "What is OpenUSD",
    "Stage 不是單一檔案": "Stage is not a single file",
    "OpenUSD 與 Omniverse 的關係": "OpenUSD and Omniverse",
    "USD 相關副檔名比較": "USD extension comparison",
    "與其他相關格式比較": "Comparison with other formats",
    "Omniverse 如何讀取檔案": "How Omniverse loads files",
    "開啟不同格式時的差異": "Differences by format",
    "Asset Resolver 與相對路徑": "Asset Resolver and relative paths",
    "Sublayer、Reference、Payload 讀檔差異": "Sublayer / Reference / Payload",
    "載入 Payload": "Loading payloads",
    "Stage、Layer 與檔案儲存": "Stage, Layer, and saving",
    "本專案建議的檔案工作流": "Recommended project workflow",
    "常見讀檔問題": "Common loading issues",
    "重點摘要與延伸閱讀": "Summary and further reading",
    "USDA 是什麼": "What is USDA",
    "USDA 整體架構": "USDA overall structure",
    "檔案格式宣告 `#usda 1.0`": "File format declaration",
    "Layer Metadata": "Layer Metadata",
    "Prim 基本語法": "Prim basics",
    "Attribute 與資料型別": "Attributes and types",
    "Prim Metadata 與 Attribute Metadata": "Prim / Attribute metadata",
    "Transform": "Transform",
    "Cube 與矩形柱": "Cube and rectangular columns",
    "Cube 與矩形柱（重要，容易算錯）": "Cube and rectangular columns",
    "Mesh": "Mesh",
    "Primvar 與 displayColor": "Primvars and displayColor",
    "Relationship vs Attribute": "Relationship vs Attribute",
    "String／Prim Path／Asset Path 比較": "String / Path / Asset Path",
    "Sublayer": "Sublayer",
    "Reference": "Reference",
    "Payload": "Payload",
    "Inherit 與 Specialize": "Inherit and Specialize",
    "Variant Set": "Variant Set",
    "Time Samples": "Time Samples",
    "List Editing": "List Editing",
    "BIM 自訂 Attribute": "BIM custom attributes",
    "完整 BIM USDA 範例": "Full BIM USDA example",
    "USDA 閱讀順序": "How to read USDA",
    "常見錯誤": "Common mistakes",
    "驗證方法": "Validation",
    "結尾：快速參考": "Quick reference",
}


def zh_en(zh: str, en: str | None = None) -> str:
    en_text = en if en is not None else zh
    return (
        f'<span class="lang-zh">{html.escape(zh)}</span>'
        f'<span class="lang-en">{html.escape(en_text)}</span>'
    )


def inline_md(text: str) -> str:
    """Convert inline markdown; return HTML (already escaped where needed)."""

    def code_repl(m: re.Match[str]) -> str:
        return f"<code>{html.escape(m.group(1))}</code>"

    text = re.sub(r"`([^`]+)`", code_repl, text)

    def link_repl(m: re.Match[str]) -> str:
        label, href = m.group(1), m.group(2)
        href_out = href
        label_out = label
        if href.endswith(".zh_tw.md"):
            href_out = href.replace(".zh_tw.md", ".html")
            if label.endswith(".zh_tw.md"):
                label_out = label.replace(".zh_tw.md", ".html")
        return f'<a href="{html.escape(href_out)}">{html.escape(label_out)}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, text)

    # bold / italic after links/code
    parts: list[str] = []
    i = 0
    while i < len(text):
        if text.startswith("<", i):
            end = text.find(">", i)
            if end == -1:
                parts.append(html.escape(text[i:]))
                break
            # keep raw tags already produced (code/a)
            tag = text[i : end + 1]
            if tag.startswith("<code") or tag.startswith("</code") or tag.startswith("<a ") or tag.startswith("</a"):
                # find full element
                if tag.startswith("<code"):
                    close = text.find("</code>", i)
                    parts.append(text[i : close + 7])
                    i = close + 7
                    continue
                if tag.startswith("<a "):
                    close = text.find("</a>", i)
                    parts.append(text[i : close + 4])
                    i = close + 4
                    continue
            parts.append(html.escape(text[i : end + 1]))
            i = end + 1
            continue
        # bold
        if text.startswith("**", i):
            end = text.find("**", i + 2)
            if end != -1:
                parts.append(f"<strong>{html.escape(text[i + 2 : end])}</strong>")
                i = end + 2
                continue
        parts.append(html.escape(text[i]))
        i += 1
    return "".join(parts)


def wrap_block_bilingual(inner_html: str) -> str:
    """Duplicate block content for both languages (technical parity)."""
    return (
        f'<div class="lang-zh">{inner_html}</div>'
        f'<div class="lang-en">{inner_html}</div>'
    )


def callout_class(kind: str) -> str:
    mapping = {
        "提示": "callout-open",
        "注意": "callout-rebuild",
        "警告": "callout-rebuild",
        "重點": "callout-start",
    }
    return mapping.get(kind, "callout-open")


def parse_sections(md: str) -> tuple[str, str, list[tuple[str, str, str]]]:
    """Return (title, intro_md, [(sid, heading, body_md)...]). Skip TOC section."""
    lines = md.splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else "Note"
    i = 1
    intro_lines: list[str] = []
    while i < len(lines) and not lines[i].startswith("## "):
        intro_lines.append(lines[i])
        i += 1
    intro = "\n".join(intro_lines).strip()

    heading_idxs = [idx for idx, line in enumerate(lines) if line.startswith("## ")]
    sections: list[tuple[str, str, str]] = []
    for hi, hidx in enumerate(heading_idxs):
        heading = lines[hidx][3:].strip()
        end = heading_idxs[hi + 1] if hi + 1 < len(heading_idxs) else len(lines)
        body_lines = lines[hidx + 1 : end]
        sid = None
        # Anchor often sits immediately before this heading
        for j in range(hidx - 1, -1, -1):
            if not lines[j].strip():
                continue
            id_m = re.match(r'<a id="([^"]+)"></a>\s*$', lines[j].strip())
            if id_m:
                sid = id_m.group(1)
            break
        body_text = "\n".join(body_lines)
        id_in_body = re.search(r'<a id="([^"]+)"></a>', body_text)
        if sid is None and id_in_body:
            sid = id_in_body.group(1)
        body_text = re.sub(r'<a id="[^"]+"></a>\s*', "", body_text)
        body_text = re.sub(r"(?m)^---\s*$", "", body_text).strip()
        if heading == "目錄":
            continue
        if sid is None:
            num_m = re.match(r"^(\d+)\.", heading)
            sid = (
                f"s{num_m.group(1)}"
                if num_m
                else re.sub(r"[^\w\-]+", "-", heading).strip("-").lower()
            )
        sections.append((sid, heading, body_text))
    return title, intro, sections


def render_blocks(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]

        # skip empty / horizontal rules
        if not line.strip() or line.strip() == "---":
            i += 1
            continue

        # fenced code
        if line.startswith("```"):
            lang = line[3:].strip() or "text"
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            code = html.escape("\n".join(code_lines))
            out.append(f"<pre><code class=\"language-{html.escape(lang)}\">{code}</code></pre>")
            continue

        # callout blockquote
        if line.startswith("> "):
            buf = [line[2:]]
            i += 1
            while i < len(lines) and lines[i].startswith("> "):
                buf.append(lines[i][2:])
                i += 1
            text = " ".join(buf).strip()
            kind_m = re.match(r"\*\*(提示|注意|警告|重點)：\*\*\s*(.*)", text)
            if kind_m:
                kind, rest = kind_m.group(1), kind_m.group(2)
                out.append(
                    f'<div class="callout {callout_class(kind)}">'
                    f"<h3>{zh_en(kind + '：', {'提示': 'Tip: ', '注意': 'Note: ', '警告': 'Warning: ', '重點': 'Key: '}[kind])}</h3>"
                    f"<p>{wrap_inline_bilingual(rest)}</p></div>"
                )
            else:
                out.append(f"<blockquote><p>{wrap_inline_bilingual(text)}</p></blockquote>")
            continue

        # table
        if "|" in line and i + 1 < len(lines) and re.match(r"^\|?\s*-+", lines[i + 1]):
            rows: list[str] = []
            while i < len(lines) and "|" in lines[i]:
                rows.append(lines[i])
                i += 1
            out.append(render_table(rows))
            continue

        # heading ###
        if line.startswith("### "):
            h = line[4:].strip()
            out.append(f"<h3>{zh_en(h, EN_TITLES.get(h, h))}</h3>")
            i += 1
            continue

        # unordered list
        if re.match(r"^[-*] ", line):
            items: list[str] = []
            while i < len(lines) and re.match(r"^[-*] ", lines[i]):
                items.append(lines[i][2:].strip())
                i += 1
            lis = "".join(f"<li>{wrap_inline_bilingual(it)}</li>" for it in items)
            out.append(f"<ul>{lis}</ul>")
            continue

        # ordered list
        if re.match(r"^\d+\. ", line):
            items = []
            while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
                items.append(re.sub(r"^\d+\. ", "", lines[i]).strip())
                i += 1
            lis = "".join(f"<li>{wrap_inline_bilingual(it)}</li>" for it in items)
            out.append(f"<ol>{lis}</ol>")
            continue

        # paragraph (gather until blank)
        para = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(
            ("#", "```", "> ", "|", "- ", "* ")
        ) and not re.match(r"^\d+\. ", lines[i]):
            if lines[i].startswith("### "):
                break
            para.append(lines[i])
            i += 1
        text = " ".join(p.strip() for p in para)
        out.append(f"<p>{wrap_inline_bilingual(text)}</p>")

    return "\n".join(out)


def wrap_inline_bilingual(text: str) -> str:
    rendered = inline_md(text)
    return f'<span class="lang-zh">{rendered}</span><span class="lang-en">{rendered}</span>'


def render_table(rows: list[str]) -> str:
    def split_row(r: str) -> list[str]:
        r = r.strip().strip("|")
        return [c.strip() for c in r.split("|")]

    header = split_row(rows[0])
    body_rows = [split_row(r) for r in rows[2:] if not re.match(r"^\|?\s*-+", r)]
    thead = "<tr>" + "".join(f"<th>{wrap_inline_bilingual(c)}</th>" for c in header) + "</tr>"
    tbody = ""
    for br in body_rows:
        tbody += "<tr>" + "".join(f"<td>{wrap_inline_bilingual(c)}</td>" for c in br) + "</tr>"
    return f"<table><thead>{thead}</thead><tbody>{tbody}</tbody></table>"


def intro_to_html(intro: str) -> tuple[str, str]:
    """Return (lead_paragraph_html, banner_html_or_empty)."""
    # Strip link lines for cleaner intro; keep first prose paragraph
    paras = [p.strip() for p in re.split(r"\n\s*\n", intro) if p.strip()]
    lead = ""
    banner = ""
    for p in paras:
        if p.startswith("```") or p.startswith("雙語") or p.startswith("USDA") or p.startswith("相關") or p.startswith("格式"):
            continue
        if p.startswith("專案根目錄"):
            banner = (
                '<div class="banner callout-start">'
                f"<strong>{zh_en('專案根目錄', 'Project root')}</strong>"
                "<code>202_Omniverse</code></div>"
            )
            continue
        if not lead and not p.startswith("#"):
            lead = f"<p>{wrap_inline_bilingual(p.splitlines()[0] if p else p)}</p>"
    # Related links block
    link_bits = []
    for p in paras:
        if "http" in p or "](./" in p or p.startswith("雙語") or p.startswith("USDA") or p.startswith("相關") or p.startswith("格式"):
            # flatten markdown links in these lines into HTML
            flat = " ".join(line.strip() for line in p.splitlines() if line.strip() and not line.strip().startswith("```"))
            if flat:
                link_bits.append(f"<p class=\"muted\">{wrap_inline_bilingual(flat)}</p>")
    return (lead or "") + "".join(link_bits), banner


def build_html(
    title: str,
    intro: str,
    sections: list[tuple[str, str, str]],
    style: str,
    script: str,
    sibling_link: tuple[str, str],
) -> str:
    lead, banner = intro_to_html(intro)
    toc_items = []
    for sid, heading, _ in sections:
        short = re.sub(r"^\d+\.\s*", "", heading)
        en = EN_TITLES.get(short, EN_TITLES.get(heading, short))
        toc_items.append(
            f'<li><a href="#{html.escape(sid)}">{zh_en(short, en)}</a></li>'
        )
    toc_html = "\n".join(toc_items)

    body_sections = []
    for sid, heading, body in sections:
        short = re.sub(r"^\d+\.\s*", "", heading)
        en = EN_TITLES.get(short, EN_TITLES.get(heading, short))
        num_prefix = ""
        nm = re.match(r"^(\d+)\.\s*(.*)", heading)
        if nm:
            heading_zh = heading
            heading_en = f"{nm.group(1)}. {en}"
        else:
            heading_zh = heading
            heading_en = en
        body_sections.append(
            f'<section id="{html.escape(sid)}">\n'
            f"<h2>{zh_en(heading_zh, heading_en)}</h2>\n"
            f"<article>\n{render_blocks(body)}\n</article>\n"
            f"</section>"
        )

    sib_href, sib_label = sibling_link
    footer_extra = (
        f'<p>{zh_en("下一份／相關筆記：", "Related note: ")}'
        f'<a href="{html.escape(sib_href)}">{html.escape(sib_label)}</a></p>'
    )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant" data-theme="dark" data-lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
{style}
</style>
</head>
<body>
<a class="skip-link" href="#main">{zh_en("跳至主要內容", "Skip to main content")}</a>

<header class="site-header">
  <div class="header-inner">
    <p class="brand">{html.escape(title)}</p>
    <div class="header-actions">
      <div class="lang-switch" role="group" aria-label="Language">
        <button type="button" id="lang-zh" class="is-active" aria-pressed="true">中文</button>
        <button type="button" id="lang-en" aria-pressed="false">EN</button>
      </div>
      <button type="button" id="menu-toggle" aria-expanded="false" aria-controls="toc-mobile">{zh_en("目錄", "Contents")}</button>
      <button type="button" id="theme-toggle" aria-pressed="true" aria-label="Toggle light or dark theme">{zh_en("淺色主題", "Light theme")}</button>
    </div>
  </div>
</header>

<div class="layout">
  <nav id="toc-mobile" class="toc toc-mobile" aria-label="Table of contents" hidden>
    <h2>{zh_en("目錄", "Contents")}</h2>
    <ol>
{toc_html}
    </ol>
  </nav>

  <nav class="toc toc-desktop" aria-label="Table of contents">
    <h2>{zh_en("目錄", "Contents")}</h2>
    <ol>
{toc_html}
    </ol>
  </nav>

  <div class="content">
    <div class="page-intro">
      <h1>{html.escape(title)}</h1>
      {lead}
      {banner}
      <p class="muted">{zh_en("可離線雙擊開啟。內容與對應 Markdown 技術說明一致。", "Open offline by double-clicking. Technical content matches the Markdown note.")}</p>
    </div>

    <main id="main">
      <noscript>
        <p class="no-js-note">{zh_en("JavaScript 已停用：主題與語言切換不可用，但全部筆記內容仍可閱讀。預設為深色主題與中文。", "JavaScript is disabled: theme and language switching are unavailable, but all note content remains readable. Default is dark theme and Chinese.")}</p>
      </noscript>

{chr(10).join(body_sections)}
    </main>
  </div>
</div>

<footer>
  <div class="wrap">
    <p>{zh_en("專案根目錄：", "Project root:")} <code>202_Omniverse</code></p>
    {footer_extra}
    <p>{zh_en("離線自包含技術文件 · 無外部 CSS／JS／字型／圖片", "Offline self-contained technical doc · No external CSS / JS / fonts / images")}</p>
  </div>
</footer>

<script>
{script}
</script>
</body>
</html>
"""


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: md_to_bilingual_html.py <note.zh_tw.md>")
        return 2
    md_path = Path(sys.argv[1])
    root = Path(__file__).resolve().parents[1]
    template = root / "_templates" / "bilingual-note.html"
    style, script = load_template_parts(template)
    md = md_path.read_text(encoding="utf-8")
    title, intro, sections = parse_sections(md)

    if title.startswith("02_"):
        sibling = ("03_USDA-Format-Guide.html", "03_USDA-Format-Guide")
    else:
        sibling = (
            "02_OpenUSD-Formats-and-Omniverse-Loading.html",
            "02_OpenUSD-Formats-and-Omniverse-Loading",
        )

    html_out = build_html(title, intro, sections, style, script, sibling)
    out_path = md_path.with_suffix("").with_suffix("").with_name(title + ".html")
    # md_path like Foo.zh_tw.md -> Foo.html
    stem = md_path.name.replace(".zh_tw.md", "")
    out_path = md_path.with_name(stem + ".html")
    out_path.write_text(html_out, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({len(html_out)} bytes, {len(sections)} sections)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

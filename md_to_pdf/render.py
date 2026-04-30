from __future__ import annotations

from typing import Optional

import mistune
from mistune.renderers.html import HTMLRenderer
from mistune.util import escape as escape_text
from playwright.sync_api import sync_playwright


class MermaidRenderer(HTMLRenderer):
    """通常のコードブロックはそのまま、`` ```mermaid `` は Mermaid 用の ``<pre>`` にする。"""

    def block_code(self, code: str, info: Optional[str] = None) -> str:
        if info is not None:
            lang = info.strip().split(None, 1)[0].lower()
            if lang == "mermaid":
                body = code.rstrip("\n")
                return '<pre class="mermaid">' + escape_text(body) + "</pre>\n"
        return super().block_code(code, info)


def _markdown_to_body(source: str) -> str:
    renderer = MermaidRenderer(escape=True)
    md = mistune.create_markdown(
        escape=True,
        renderer=renderer,
        plugins=["strikethrough", "footnotes", "table", "speedup", "url", "task_lists"],
    )
    return md(source)


def _wrap_html_document(inner_body: str) -> str:
    """Mermaid を CDN から読み込み、描画完了後に ``window.__PDF_READY__`` を立てる。"""
    inner = inner_body
    style = """
    body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
           line-height: 1.6; max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
           color: #222; font-size: 11pt; }
    pre:not(.mermaid) { background: #f6f8fa; padding: 0.75rem 1rem; overflow: auto;
                        border-radius: 6px; border: 1px solid #e1e4e8; }
    pre:not(.mermaid) code { font-family: ui-monospace, monospace; font-size: 0.9em; }
    pre.mermaid { background: transparent; border: none; padding: 1rem 0;
                  overflow: visible; text-align: center; }
    code:not(pre code) { background: #f6f8fa; padding: 0.15em 0.35em; border-radius: 4px;
                         font-family: ui-monospace, monospace; font-size: 0.9em; }
    table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
    th, td { border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }
    th { background: #f0f0f0; }
    blockquote { margin: 1rem 0; padding-left: 1rem; border-left: 4px solid #ddd;
                  color: #444; }
    img { max-width: 100%; height: auto; }
    h1, h2, h3, h4 { line-height: 1.25; }
    @media print { body { max-width: none; margin: 0; } }
    """
    # インライン script は信頼できる固定文字列のみ（ユーザー MD は body 内でエスケープ済み）
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>md-to-pdf</title>
<style>{style}</style>
</head>
<body>
<div class="markdown-body">
{inner}
</div>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>
async function pdfReady() {{
  function done() {{
    window.__PDF_READY__ = true;
  }}
  if (typeof mermaid === "undefined") {{
    done();
    return;
  }}
  mermaid.initialize({{ startOnLoad: false, theme: "neutral", securityLevel: "strict" }});
  const nodes = document.querySelectorAll("pre.mermaid");
  if (!nodes.length) {{
    done();
    return;
  }}
  try {{
    await mermaid.run({{ nodes: Array.from(nodes) }});
  }} catch (e) {{
    console.error(e);
    const err = document.createElement("pre");
    err.style.color = "crimson";
    err.style.whiteSpace = "pre-wrap";
    err.textContent = "Mermaid の描画に失敗しました: " + (e && e.message ? e.message : String(e));
    document.body.appendChild(err);
  }}
  requestAnimationFrame(() => requestAnimationFrame(done));
}}
pdfReady();
</script>
</body>
</html>"""


def markdown_to_pdf(markdown_source: str, *, timeout_ms: int = 120_000) -> bytes:
    """Markdown（Mermaid 対応）を PDF バイト列に変換する。"""
    body = _markdown_to_body(markdown_source)
    document = _wrap_html_document(body)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_content(document, wait_until="networkidle", timeout=timeout_ms)
            page.wait_for_function("window.__PDF_READY__ === true", timeout=timeout_ms)
            return page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "18mm", "bottom": "18mm", "left": "14mm", "right": "14mm"},
            )
        finally:
            browser.close()

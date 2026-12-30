from __future__ import annotations

from typing import List, Dict
import json
import csv
import io
from datetime import datetime, timezone

from .models import ModelPrice
from .aggregator import by_category, summarize


def _fmt_price(v):
    if v is None:
        return "-"
    # keep compact
    if abs(v) >= 100:
        return f"{v:.2f}"
    if abs(v) >= 1:
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return f"{v:.6f}".rstrip("0").rstrip(".")


def to_json(items: List[ModelPrice]) -> str:
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summarize(items),
        "items": [it.to_dict() for it in items],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def to_csv(items: List[ModelPrice]) -> str:
    buf = io.StringIO()
    fieldnames = [
        "category", "source", "model_id", "model_name",
        "input_price", "output_price", "price_unit", "currency",
        "context_window", "source_url",
    ]
    w = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    w.writeheader()
    for it in sorted(items, key=lambda x: (x.category, x.sort_key(), x.source, x.model_name.lower())):
        row = it.to_dict()
        w.writerow(row)
    return buf.getvalue()


def to_markdown(items: List[ModelPrice], title: str = "API Price Hub - 模型价格汇总") -> str:
    grouped = by_category(items)
    meta = summarize(items)
    lines: List[str] = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"> 生成时间(UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## 概览")
    lines.append("")
    lines.append(f"- 来源站点: {', '.join(meta['sources']) if meta['sources'] else '无'}")
    lines.append(f"- 模型总数: {meta['total_models']}")
    cats = ", ".join([f"{k}({v})" for k, v in meta["categories"].items()]) or "无"
    lines.append(f"- 分类统计: {cats}")
    lines.append("")
    lines.append("> 价格单位默认 `USD/1M tokens`（输入/输出）；图片/视频/语音等模型可能使用 per image/minute/second/char/request，见 `price_unit` 列。")
    lines.append("")
    lines.append("## 目录")
    lines.append("")
    for cat in grouped:
        anchor = cat.lower().replace(" ", "-")
        lines.append(f"- [{cat}](#{anchor}) ({len(grouped[cat])})")
    lines.append("")

    for cat, arr in grouped.items():
        anchor = cat.lower().replace(" ", "-")
        lines.append(f"## {cat}")
        lines.append("")
        lines.append("| # | 模型 | 来源 | 输入价 | 输出价 | 单位 | 上下文 |")
        lines.append("|---:|---|---|---:|---:|---|---:|")
        for i, it in enumerate(arr, 1):
            name = it.model_name.replace("|", "\\|")
            src = f"[{it.source}]({it.source_url})" if it.source_url else it.source
            ctx = str(it.context_window) if it.context_window else "-"
            lines.append(
                f"| {i} | `{it.model_id}`<br>{name} | {src} | {_fmt_price(it.input_price)} | {_fmt_price(it.output_price)} | {it.price_unit} | {ctx} |"
            )
        lines.append("")
    lines.append("## 说明")
    lines.append("")
    lines.append("- 本工具仅采集各站点**公开**价格页面/接口信息，实际计费以各站点为准。")
    lines.append("- 同一模型可能在不同中转站有不同价格/计费单位，建议以 `price_unit` 为准对比。")
    lines.append("- 如需新增中转站，在 `api_price_hub/config.py` 的 `OPENAI_LIKE_SOURCES` 中添加配置即可。")
    lines.append("")
    return "\n".join(lines)


def to_html(items: List[ModelPrice], title: str = "API Price Hub - 模型价格汇总") -> str:
    grouped = by_category(items)
    meta = summarize(items)
    generated = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

    def esc(x):
        return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    cats = list(grouped.keys())
    nav = " ".join(
        [f'<a class="chip" href="#{esc(c.lower())}">{esc(c)} <span class="n">{len(grouped[c])}</span></a>' for c in cats]
    )
    sections = []
    for cat, arr in grouped.items():
        rows = []
        for i, it in enumerate(arr, 1):
            if it.source_url:
                src = f'<a href="{esc(it.source_url)}" target="_blank" rel="noopener">{esc(it.source)}</a>'
            else:
                src = esc(it.source)
            ctx = esc(it.context_window) if it.context_window else "-"
            rows.append(
                "<tr>"
                f"<td class='num'>{i}</td>"
                f"<td><div class='mid'>{esc(it.model_id)}</div><div class='mname'>{esc(it.model_name)}</div></td>"
                f"<td>{src}</td>"
                f"<td class='price'>{esc(_fmt_price(it.input_price))}</td>"
                f"<td class='price'>{esc(_fmt_price(it.output_price))}</td>"
                f"<td><span class='unit'>{esc(it.price_unit)}</span></td>"
                f"<td class='num'>{ctx}</td>"
                "</tr>"
            )
        body = "".join(rows) if rows else '<tr><td colspan="7" class="empty">暂无数据</td></tr>'
        sections.append(
            f'<section id="{esc(cat.lower())}" class="cat">'
            f'<div class="cat-head"><h2>{esc(cat)}</h2><span class="count">{len(arr)} 个模型</span></div>'
            f'<div class="table-wrap"><table>'
            f'<thead><tr><th>#</th><th>模型</th><th>来源</th><th>输入价</th><th>输出价</th><th>单位</th><th>上下文</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div></section>'
        )

    sources = ", ".join(meta["sources"]) if meta["sources"] else "无"
    summary = " / ".join([f"{esc(k)}: {v}" for k, v in meta["categories"].items()]) or "无"
    sections_html = "".join(sections) if sections else '<div class="panel"><p>暂无数据。请检查网络或数据源配置后重试。</p></div>'
    nav_html = nav if nav else '<span class="pill">暂无数据</span>'

    css = """
    :root{--bg:#f6f8fb;--card:#fff;--text:#1f2937;--muted:#6b7280;--line:#e5e7eb;--brand:#2563eb;--brand2:#eff6ff;}
    *{box-sizing:border-box} body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text);line-height:1.5}
    .wrap{max-width:1280px;margin:0 auto;padding:24px 16px 48px}
    .hero{background:linear-gradient(135deg,#1d4ed8,#2563eb);color:#fff;border-radius:16px;padding:28px 24px;margin-bottom:20px}
    .hero h1{margin:0 0 8px;font-size:28px} .hero p{margin:0;opacity:.92}
    .meta{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
    .meta .pill{background:rgba(255,255,255,.16);padding:6px 12px;border-radius:999px;font-size:13px}
    .panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-bottom:16px}
    .panel h3{margin:0 0 8px;font-size:15px} .panel p{margin:4px 0;color:var(--muted);font-size:14px}
    .chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
    .chip{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;background:var(--brand2);color:var(--brand);text-decoration:none;font-size:13px;border:1px solid #dbeafe}
    .chip .n{background:#fff;color:var(--brand);padding:0 6px;border-radius:999px;font-size:12px}
    .cat{margin-top:22px} .cat-head{display:flex;align-items:baseline;gap:10px;margin:0 0 10px}
    .cat h2{margin:0;font-size:22px} .count{color:var(--muted);font-size:13px}
    .table-wrap{overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}
    table{width:100%;border-collapse:collapse;min-width:860px}
    th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-size:14px}
    th{background:#f9fafb;color:#374151;font-weight:600;position:sticky;top:0}
    tr:hover td{background:#fafcff} .num{text-align:right;white-space:nowrap;width:56px}
    .price{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
    .mid{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#111827;word-break:break-all}
    .mname{color:var(--muted);font-size:12px;margin-top:2px}
    .unit{font-size:12px;color:#374151;background:#f3f4f6;padding:2px 8px;border-radius:999px;white-space:nowrap}
    a{color:var(--brand)} .empty{text-align:center;color:var(--muted);padding:24px}
    .footer{margin-top:28px;color:var(--muted);font-size:13px}
    @media (max-width:640px){.hero h1{font-size:22px}}
    """

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <style>{css}</style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>{esc(title)}</h1>
      <p>收集全网 API 中转站公开模型价格 · 按类别分类 · 按价格排序</p>
      <div class="meta">
        <span class="pill">生成时间：{esc(generated)}</span>
        <span class="pill">模型总数：{meta['total_models']}</span>
        <span class="pill">来源：{esc(sources)}</span>
      </div>
    </div>
    <div class="panel">
      <h3>分类统计</h3>
      <p>{summary}</p>
      <div class="chips">{nav_html}</div>
    </div>
    <div class="panel">
      <h3>说明</h3>
      <p>价格单位默认 <code>usd_per_1m_tokens</code>（输入/输出）；图片/视频/语音等模型可能使用 per image / minute / second / char / request，见“单位”列。实际计费以各站点为准。</p>
      <p>数据文件：<a href="prices.json">prices.json</a> · <a href="prices.csv">prices.csv</a> · <a href="prices.md">prices.md</a></p>
    </div>
    {sections_html}
    <div class="footer">由 API Price Hub 自动生成。仅采集公开价格信息。</div>
  </div>
</body>
</html>"""

from __future__ import annotations

from typing import List, Dict
import json
import csv
import io
from datetime import datetime, timezone

from .models import ModelPrice
from .aggregator import by_category, summarize


def _norm_model_key(model_id: str) -> str:
    # normalize for grouping across sources (strip common provider prefixes differences lightly)
    return (model_id or "").strip().lower()


def by_category_model(items: List[ModelPrice]):
    """Return {category: [(model_key, display_name, [items sorted by price asc])]}"""
    grouped = by_category(items)
    out = {}
    for cat, arr in grouped.items():
        buckets = {}
        for it in arr:
            key = _norm_model_key(it.model_id)
            if key not in buckets:
                buckets[key] = {"name": it.model_name or it.model_id, "items": []}
            buckets[key]["items"].append(it)
            # prefer a nicer display name
            if it.model_name and len(it.model_name) <= len(buckets[key]["name"]):
                buckets[key]["name"] = it.model_name
        rows = []
        for key, v in buckets.items():
            v["items"].sort(key=lambda x: (x.sort_key(), x.source.lower()))
            rows.append((key, v["name"], v["items"]))
        # sort models by cheapest offer
        rows.sort(key=lambda r: (min(i.sort_key() for i in r[2]), r[0]))
        out[cat] = rows
    return out


def by_source(items: List[ModelPrice]):
    """Return {source: {category: [items sorted by price asc]}}"""
    srcs = {}
    for it in items:
        srcs.setdefault(it.source, {"source": it.source, "source_url": it.source_url, "cats": {}})
        srcs[it.source]["cats"].setdefault(it.category or "other", []).append(it)
    # sort
    for s in srcs.values():
        for cat in s["cats"]:
            s["cats"][cat].sort(key=lambda x: (x.sort_key(), x.model_name.lower()))
    # order sources by name
    return dict(sorted(srcs.items(), key=lambda kv: kv[0].lower()))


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
    """
    Layout: by category -> list models -> suppliers sorted by price (cheapest first).
    This matches: 站点 | 分类(LLM/VL/Image/Video/...)  with "列出模型再排供应商".
    """
    grouped_models = by_category_model(items)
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
    lines.append("> 排列方式：按 **分类** 列出模型，再按 **供应商（站点）价格从低到高** 排序。")
    lines.append("> 价格单位见 `单位` 列（默认 `usd_per_1m_tokens`；图片/视频/语音可能为 per image/minute/second/char/request）。")
    lines.append("")
    lines.append("## 目录")
    lines.append("")
    for cat, rows in grouped_models.items():
        anchor = cat.lower().replace(" ", "-")
        lines.append(f"- [{cat}](#{anchor}) ({len(rows)} 个模型)")
    lines.append("")

    for cat, rows in grouped_models.items():
        anchor = cat.lower().replace(" ", "-")
        lines.append(f"## {cat}")
        lines.append("")
        lines.append("| 模型 | 供应商(站点) | 输入价 | 输出价 | 单位 | 上下文 |")
        lines.append("|---|---|---:|---:|---|---:|")
        for _key, model_name, offers in rows:
            # first row shows model name; subsequent supplier rows keep model cell blank for readability
            for idx, it in enumerate(offers):
                safe_name = model_name.replace("|", "\\|")
                model_cell = f"`{it.model_id}`<br>{safe_name}" if idx == 0 else ""
                src = f"[{it.source}]({it.source_url})" if it.source_url else it.source
                ctx = str(it.context_window) if it.context_window else "-"
                # mark cheapest
                rank = f"{idx+1}"
                src_cell = f"{rank}. {src}"
                lines.append(
                    f"| {model_cell} | {src_cell} | {_fmt_price(it.input_price)} | {_fmt_price(it.output_price)} | {it.price_unit} | {ctx} |"
                )
        lines.append("")

    # Also provide a site-centric summary table (rows = sites) as in the reference layout
    lines.append("## 按站点汇总（站点 x 分类）")
    lines.append("")
    src_map = by_source(items)
    cat_names = list(grouped_models.keys())
    header = "| 站点 | " + " | ".join(cat_names) + " |"
    sep = "|---|" + "|".join(["---" for _ in cat_names]) + "|"
    lines.append(header)
    lines.append(sep)
    for sname, info in src_map.items():
        row = [f"[{sname}]({info['source_url']})" if info.get("source_url") else sname]
        for cat in cat_names:
            arr = info["cats"].get(cat, [])
            if not arr:
                row.append("-")
            else:
                # show cheapest model in this category for the site
                best = arr[0]
                row.append(f"{best.model_id} ({_fmt_price(best.input_price)}/{_fmt_price(best.output_price)})")
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    lines.append("## 说明")
    lines.append("")
    lines.append("- 本工具仅采集各站点**公开**价格页面/接口信息，实际计费以各站点为准。")
    lines.append("- 同一模型在不同中转站价格/计费单位可能不同；对比时以 `单位` 为准。")
    lines.append("- 如需新增中转站，在 `api_price_hub/config.py` 的 `OPENAI_LIKE_SOURCES` 中添加配置即可。")
    lines.append("")
    return "\n".join(lines)


def to_html(items: List[ModelPrice], title: str = "API Price Hub - 模型价格汇总") -> str:
    """
    Layout matching reference sheet:
      - 按分类 (LLM / VL / ASR / TTS / Image / Video / other...)
      - 每类先列出模型，再列出各供应商(站点)报价，按价格从低到高排序
      - 另附一张“站点 x 分类”汇总表（对应原表站点在左侧、分类在上的排列）
    """
    grouped_models = by_category_model(items)
    meta = summarize(items)
    generated = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

    def esc(x):
        return (str(x).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))

    cats = list(grouped_models.keys())
    nav = " ".join(
        [f'<a class="chip" href="#{esc(c.lower())}">{esc(c)} <span class="n">{len(grouped_models[c])}</span></a>' for c in cats]
    )

    sections = []
    for cat, rows in grouped_models.items():
        blocks = []
        for _key, model_name, offers in rows:
            tr_list = []
            for idx, it in enumerate(offers):
                if it.source_url:
                    src = f'<a href="{esc(it.source_url)}" target="_blank" rel="noopener">{esc(it.source)}</a>'
                else:
                    src = esc(it.source)
                ctx = esc(it.context_window) if it.context_window else "-"
                best = " <span class='best'>最低</span>" if idx == 0 else ""
                model_cell = (
                    f"<div class='mid'>{esc(it.model_id)}</div><div class='mname'>{esc(model_name)}</div>"
                    if idx == 0 else ""
                )
                tr_list.append(
                    "<tr class='supplier-row'>"
                    f"<td class='model-col'>{model_cell}</td>"
                    f"<td><span class='rank'>{idx+1}</span> {src}{best}</td>"
                    f"<td class='price'>{esc(_fmt_price(it.input_price))}</td>"
                    f"<td class='price'>{esc(_fmt_price(it.output_price))}</td>"
                    f"<td><span class='unit'>{esc(it.price_unit)}</span></td>"
                    f"<td class='num'>{ctx}</td>"
                    "</tr>"
                )
            blocks.append("".join(tr_list))
        body = "".join(blocks) if blocks else '<tr><td colspan="6" class="empty">暂无数据</td></tr>'
        sections.append(
            f'<section id="{esc(cat.lower())}" class="cat">'
            f'<div class="cat-head"><h2>{esc(cat)}</h2><span class="count">{len(rows)} 个模型</span></div>'
            f'<div class="table-wrap"><table>'
            f'<thead><tr><th>模型</th><th>供应商（站点）· 报价从低到高</th><th>输入价</th><th>输出价</th><th>单位</th><th>上下文</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div></section>'
        )

    # 站点 x 分类汇总表（第一列站点，后续列为各分类下该站最便宜模型）
    src_map = by_source(items)
    matrix_rows = []
    for sname, info in src_map.items():
        cells = []
        for cat in cats:
            arr = info["cats"].get(cat, [])
            if arr:
                best = arr[0]
                cells.append(
                    f"<td><div class='mid'>{esc(best.model_id)}</div>"
                    f"<div class='mname'>报价：{_fmt_price(best.input_price)} / {_fmt_price(best.output_price)}</div></td>"
                )
            else:
                cells.append("<td>-</td>")
        src_link = (f"<a href='{esc(info['source_url'])}' target='_blank' rel='noopener'>{esc(sname)}</a>"
                    if info.get("source_url") else esc(sname))
        matrix_rows.append(f"<tr><td class='site-col'>{src_link}</td>{''.join(cells)}</tr>")
    matrix_head = "".join(f"<th>{esc(c)}</th>" for c in cats)
    empty_row = '<tr><td colspan="99" class="empty">暂无数据</td></tr>'
    matrix_html = (
        "<div class='table-wrap matrix'><table>"
        f"<thead><tr><th>站点</th>{matrix_head}</tr></thead>"
        f"<tbody>{''.join(matrix_rows) if matrix_rows else empty_row}</tbody></table></div>"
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
    .table-wrap{overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:12px;margin-bottom:12px}
    table{width:100%;border-collapse:collapse;min-width:820px}
    th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-size:14px}
    th{background:#f9fafb;color:#374151;font-weight:600}
    tr.supplier-row:hover td{background:#fafcff}
    .model-col{width:30%;min-width:220px;background:#fcfdff;border-right:2px solid #eef2f7}
    .site-col{font-weight:600;white-space:nowrap}
    .rank{display:inline-block;background:#eff6ff;color:#2563eb;border-radius:4px;padding:0 6px;font-size:12px;margin-right:4px}
    .best{display:inline-block;background:#dcfce7;color:#166534;border-radius:999px;padding:0 8px;font-size:11px;margin-left:6px}
    .num{text-align:right;white-space:nowrap;width:72px}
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
      <p>收集全网 API 中转站公开模型价格 · 按类别分类 · 列出模型再排供应商 · 按价格从低到高</p>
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
      <h3>站点 × 分类总览（各站点该分类最低报价模型）</h3>
      <p>点击分类标题可跳转到该分类下「先列模型、再排供应商报价」的明细表。</p>
    </div>
    {matrix_html}
    {sections_html}
    <div class="footer">由 API Price Hub 自动生成。仅采集公开价格信息，实际计费以各站点为准。</div>
  </div>
</body>
</html>"""

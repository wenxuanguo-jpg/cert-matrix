import argparse
import html
import json
import os

# Data for the page. Edit matrix.json to update; rerun this script.
data = json.load(open(os.path.join(os.path.dirname(__file__), "matrix.json"), encoding="utf-8"))

LABELS = ("VDE-AR-N", "TOR SEA", "C10/26", "NC RfG", "G98", "G99", "RfG Type A", "待确认")

def fmt(t):
    lines = t.split("\n")
    if len(lines) == 3 and lines[0].startswith(LABELS):
        cls = ["cert", "date", "mods"]
        return "<br>".join(f'<span class="{c}">{html.escape(l)}</span>' for c, l in zip(cls, lines))
    return "<br>".join(html.escape(l) for l in lines)

def cell(c):
    if isinstance(c, str):
        cls = "none" if c == "未查到" else ""
        return f'<td class="{cls}">{fmt(c)}</td>'
    return f'<td class="{c["s"]}">{fmt(c["t"])}</td>'

rows_html = "\n".join(
    "<tr>" + f'<td class="brand">{html.escape(r[0])}</td><td class="model">{html.escape(r[1])}</td>'
    + "".join(cell(c) for c in r[2:]) + "</tr>"
    for r in data["matrix"]
)
heads = "".join(f"<th>{html.escape(h).replace(chr(10), '<br>')}</th>" for h in data["headers"])
def split_bits(text):
    text = (text or "").strip()
    if not text or text in ("无", "本周无变化"):
        return []
    return [b.strip() for b in text.split("；") if b.strip() and b.strip() not in ("无", "本周无变化")]

def latest_change_row(rows):
    for w in reversed(rows or []):
        if w and len(w) >= 3 and w[1] != "基线":
            return w
    return None

latest = latest_change_row(data.get("weekly"))
if latest is None:
    change_class = "changes quiet"
    change_html = '<div class="changes quiet"><div class="changes-title">本周变化</div><p>还没有后续更新。</p></div>'
else:
    brand_bits = split_bits(latest[1])
    focus_bits = split_bits(latest[2])
    quiet = not brand_bits and not focus_bits
    change_class = "changes quiet" if quiet else "changes"
    parts = [f'<div class="{change_class}">',
             f'<div class="changes-title">本周变化<span>{html.escape(latest[0])}</span></div>']
    if quiet:
        parts.append("<p>本周无变化</p>")
    else:
        parts.append("<ul>")
        for b in brand_bits:
            parts.append(f"<li><b>品牌新机器</b>{html.escape(b)}</li>")
        for b in focus_bits:
            parts.append(f"<li><b>重点型号</b>{html.escape(b)}</li>")
        parts.append("</ul>")
    parts.append("</div>")
    change_html = "".join(parts)

def render_week_notes(notes):
    # 人工说明。每周抓取会重写「本周变化」，但不会删 matrix.json 里的 week_notes。
    blocks = []
    for note in notes or []:
        if not isinstance(note, dict):
            continue
        paragraphs = [str(p).strip() for p in (note.get("paragraphs") or []) if str(p).strip()]
        if not paragraphs:
            continue
        title = html.escape(note.get("title") or "本周说明")
        date = html.escape(note.get("date") or "")
        date_html = f"<span>{date}</span>" if date else ""
        body = "".join(f"<p>{html.escape(p)}</p>" for p in paragraphs)
        blocks.append(f'<div class="changes"><div class="changes-title">{title}{date_html}</div>{body}</div>')
    return "".join(blocks)

week_notes_html = render_week_notes(data.get("week_notes"))

weekly = "\n".join("<tr>" + "".join(f"<td>{html.escape(x)}</td>" for x in w) + "</tr>" for w in data["weekly"])
rules = "\n".join(f"<li>{html.escape(x)}</li>" for x in data["rules"])
notes = "\n".join(f"<li><b>{html.escape(a)}</b>{html.escape(b)}</li>" for a, b in data["notes"])

page = f"""<!DOCTYPE html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>重点友商型号 × 六国并网登记矩阵</title>
<style>
  body {{ font-family: -apple-system, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif; margin: 24px; color: #1f2328; background: #fff; }}
  h1 {{ font-size: 22px; margin: 0 0 6px; }}
  h2 {{ font-size: 17px; margin: 28px 0 10px; }}
  .sub {{ color: #57606a; font-size: 13px; margin-bottom: 14px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ border: 1px solid #d0d7de; padding: 8px; vertical-align: top; text-align: left; }}
  th {{ background: #f6f8fa; font-weight: 600; white-space: nowrap; }}
  td.brand, td.model {{ white-space: nowrap; font-weight: 600; }}
  td.code {{ white-space: nowrap; }}
  td.ok {{ background: #e2efda; }}
  td.pending {{ background: #fff2cc; }}
  td.none {{ background: #f2f2f2; color: #8c959f; }}
  .legend span {{ display: inline-block; padding: 2px 8px; border: 1px solid #d0d7de; margin-right: 6px; font-size: 12px; }}
  ul {{ line-height: 1.7; font-size: 13px; padding-left: 20px; }}
  li b {{ margin-right: 6px; }}
  td {{ line-height: 1.6; }}
  span.cert {{ font-weight: 600; }}
  span.date {{ color: #57606a; }}
  span.mods {{ font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12px; }}
  td.pending span.date {{ color: #57606a; }}
  .changes {{ border: 1px solid #d4a72c; background: #fff8c5; border-radius: 8px; padding: 12px 16px; margin: 8px 0 22px; }}
  .changes.quiet {{ border-color: #d0d7de; background: #f6f8fa; }}
  .changes-title {{ font-size: 16px; font-weight: 700; margin-bottom: 6px; }}
  .changes-title span {{ font-weight: 500; color: #57606a; font-size: 13px; margin-left: 8px; }}
  .changes ul {{ margin: 0; }}
  .changes p {{ margin: 0; font-size: 14px; line-height: 1.7; }}
  .changes p + p {{ margin-top: 8px; }}
</style>
</head>
<body>
<h1>重点友商型号 × 六国并网登记矩阵</h1>
<div class="sub">{html.escape(data["subtitle"])}</div>
{change_html}
{week_notes_html}
<h2>重点型号矩阵</h2>
<table><thead><tr>{heads}</tr></thead><tbody>
{rows_html}
</tbody></table>

<h2>每周更新记录</h2>
<table><thead><tr><th>更新日</th><th>品牌新机器</th><th>重点型号新增国家或状态变化</th></tr></thead><tbody>
{weekly}
</tbody></table>

<h2>每周判断口径</h2>
<ul>
{rules}
</ul>

<h2>口径说明</h2>
<ul>
{notes}
</ul>
</body>
</html>
"""
parser = argparse.ArgumentParser()
parser.add_argument("--output", default=os.path.join(os.path.dirname(__file__), "重点友商型号_六国并网登记矩阵.html"))
out = parser.parse_args().output
open(out, "w", encoding="utf-8").write(page)
print(out)

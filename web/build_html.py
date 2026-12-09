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
</style>
</head>
<body>
<h1>重点友商型号 × 六国并网登记矩阵</h1>
<div class="sub">{html.escape(data["subtitle"])}</div>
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

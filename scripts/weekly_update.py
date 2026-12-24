#!/usr/bin/env python3
"""每周抓取六国并网登记名单，和上一份比对，按三行格式更新重点型号矩阵。

用法:
  python3 scripts/weekly_update.py                  # 在线下载
  python3 scripts/weekly_update.py --from-snapshot snapshots/2026-12-09
  python3 scripts/weekly_update.py --init-state     # 只根据快照写入基线状态，不改矩阵

规则:
  - 某个国家下载或解析失败时，不用旧文件冒充新名单；该国矩阵格子保持上次内容，并在每周记录里写明。
  - 重点型号格子只有在匹配到的型号、认证、日期或状态变化时才改写。没变就保留原来的精简措辞。
  - 品牌新机器只看 Anker、Marstek、EcoFlow。同一型号只是多了功率档或子型号时，单独标明，不算新机器。
  - matrix.json 的 week_notes 按当周已记录的变化重写，生成页面时放在「本周变化」下面。没有变化时也改写当周说明，不沿用上一周。
"""
import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "data" / "state.json"
MATRIX_PATH = ROOT / "web" / "matrix.json"
UA = "Mozilla/5.0 (compatible; cert-matrix-weekly/1.0)"
TZ = ZoneInfo("Asia/Shanghai")

COUNTRIES = ["德国", "奥地利", "比利时", "波兰", "英国", "荷兰"]
SHORT = {"德国": "德", "奥地利": "奥", "比利时": "比", "波兰": "波", "英国": "英", "荷兰": "荷"}
WATCH_BRANDS = ("Anker", "Marstek", "EcoFlow")
BRAND_PATTERNS = {
    "Anker": re.compile(r"anker", re.I),
    "EcoFlow": re.compile(r"ecoflow", re.I),
    "Marstek": re.compile(r"marstek", re.I),
}

# 重点型号。pending 只用于英国 AE111GZ1：英国资料称 XE，是否即 Solarbank Max 未确认。
FOCUS = [
    {"brand": "Anker", "model": "Solarbank 4",
     "include": [r"^AE1033Z1", r"^AE1038Z1", r"^AE103SZ1", r"^AE1032Z1"], "pending": [], "exclude": []},
    {"brand": "Anker", "model": "Solarbank Max",
     "include": [r"^AE1113Z1", r"^AE1114Z1"], "pending": [r"^AE111GZ1"], "exclude": []},
    {"brand": "Anker", "model": "Solarbank Max AC",
     "include": [r"^A17E22Z1", r"^A17E23Z1", r"^A17E24Z1"], "pending": [], "exclude": [r"^A17E2GZ1"]},
    {"brand": "Marstek", "model": "Venus E 3.0",
     "include": [r"^MST-BIE5-2500", r"^MST-BIE5-0800"], "pending": [], "exclude": []},
    {"brand": "Marstek", "model": "Venus E 4.0",
     "include": [r"^MST-BIE5-3000"], "pending": [], "exclude": []},
    {"brand": "Marstek", "model": "Venus E Max",
     "include": [r"^MST-BIE10-3600"], "pending": [r"^MST-BIE10-\(0800-3600\)$", r"^MST-BEIE10-\(0800-3600\)$"], "exclude": [r"^MST-BIE2-1500"]},
    {"brand": "Marstek", "model": "Venus E Pro",
     "include": [r"^MST-HIE2-2000(?!\.)"], "pending": [], "exclude": [r"^MST-HIE2\.0-0800"]},
    {"brand": "EcoFlow", "model": "STREAM 5000",
     "include": [r"^EF-ST5K-HD"], "pending": [], "exclude": []},
    {"brand": "EcoFlow", "model": "STREAM AC 5000",
     "include": [r"^EFST5KAC", r"^EF-ST5K-AC"], "pending": [], "exclude": []},
]


def today():
    return dt.datetime.now(TZ).date().isoformat()


def log(msg):
    print(msg, flush=True)


def http_get(url, timeout=90, headers=None, data=None, retries=3):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError as e:
            last = e
            if attempt < retries - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise
    raise last


def brand_of(*vals):
    s = " ".join(str(v) for v in vals if v)
    for b, p in BRAND_PATTERNS.items():
        if p.search(s):
            return b
    return None


def clean_date(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    t = "" if v is None else re.sub(r"\s+", " ", str(v)).strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", t)
    return m.group(1) if m else ""


def split_models(text):
    text = "" if text is None else str(text)
    # 保留型号里的功率范围，如 MST-BIE10-(0800-3600)；其他括号说明去掉。
    kept = []
    def _keep(m):
        inner = m.group(1)
        if re.fullmatch(r"\d{2,4}\s*-\s*\d{2,4}", inner):
            kept.append(inner.replace(" ", ""))
            return f"(__KEEP{len(kept)-1}__)"
        return " "
    text = re.sub(r"\(([^)]*)\)", _keep, text)
    parts = re.split(r"[,;，；/]", text)
    out = []
    for p in parts:
        p = re.sub(r"\s+", "", p).upper()
        p = p.strip(" .")
        for i, inner in enumerate(kept):
            p = p.replace(f"(__KEEP{i}__)", f"({inner})")
        if p:
            out.append(p)
    return out


def norm_token(token):
    return re.sub(r"\s+", "", token or "").upper()


# ---------- downloads ----------

def download_germany(dest: Path):
    url = "https://app-zerez-weeu-gatewaysvc-prod-01.azurewebsites.net/graphql/"
    q = """query getUnitsForUnitsOverview($skip: Int, $take: Int) {
      unitOverview(skip: $skip, take: $take) {
        totalCount
        items {
          id
          modelName
          certificateHolderName
          certificateNumber
          certificateIssueDate
          certificateValidityStatusName
          certificateNormIssueDateDescriptions
          maxActivePower
        }
      }
    }"""
    items = []
    skip = 0
    take = 2000
    total = None
    while True:
        body = json.dumps({"query": q, "variables": {"skip": skip, "take": take}}).encode()
        status, raw, _ = http_get(url, data=body, headers={"Content-Type": "application/json"})
        payload = json.loads(raw)
        if payload.get("errors"):
            raise RuntimeError(str(payload["errors"])[:300])
        block = payload["data"]["unitOverview"]
        total = block["totalCount"]
        batch = block["items"] or []
        items.extend(batch)
        if not batch or len(items) >= total:
            break
        skip += take
    if total and len(items) < total * 0.95:
        raise RuntimeError(f"德国只拿到 {len(items)}/{total}")
    path = dest / "zerez_all.json"
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "detail": f"ZEREZ {len(items)} 条", "file": str(path)}


def download_austria(dest: Path):
    page = "https://www.wechselrichterliste.at/tor-sea-typ-a"
    _, html, _ = http_get(page)
    text = html.decode("utf-8", "ignore")
    links = re.findall(r'href="([^"]*Liste_TYP_A_TOR_ERZ\.xlsx)"', text, re.I)
    if not links:
        raise RuntimeError("奥地利下载页没有找到 Typ A 的 xlsx")
    def key(u):
        m = re.search(r"(20\d{2}-\d{2}-\d{2})", u)
        return m.group(1) if m else ""
    links = sorted(set(links), key=key)
    chosen = links[-1]
    if chosen.startswith("/"):
        chosen = "https://www.wechselrichterliste.at" + chosen
    _, data, _ = http_get(chosen)
    if len(data) < 10000:
        raise RuntimeError("奥地利文件过小")
    path = dest / "at_typA.xlsx"
    path.write_bytes(data)
    return {"ok": True, "detail": f"名单文件 {key(chosen) or chosen}", "file": str(path), "source_date": key(chosen)}


def download_belgium(dest: Path):
    urls = {
        "be_c1026.xlsx": "https://www.synergrid.be/images/downloads/c10_26_list_of_pgu_compliant_with_c10_11_ed2_1_12_2019.xlsx",
        "be_pnp.xlsx": "https://www.synergrid.be/images/downloads/Synergrid_Plug-and-play_lijst-liste_NL-FR.xlsx",
    }
    files = {}
    for name, url in urls.items():
        _, data, _ = http_get(url)
        if len(data) < 10000:
            raise RuntimeError(f"比利时 {name} 过小")
        path = dest / name
        path.write_bytes(data)
        files[name] = str(path)
    return {"ok": True, "detail": "C10/26 与 Plug&Play", "files": files}


def download_poland(dest: Path):
    page = "https://ptpiree.pl/kodeksy-sieci/wykaz-certyfikatow/"
    _, html, _ = http_get(page)
    text = html.decode("utf-8", "ignore")
    found = re.findall(r'https://ptpiree\.pl/wp-content/uploads/[^"\']*Wykaz-urzadzen_(1\.[23])\.pdf', text, re.I)
    # findall returns version only if one group... the pattern has group version, but full url?
    links = re.findall(r'https://ptpiree\.pl/wp-content/uploads/[^"\']*Wykaz-urzadzen_1\.[23]\.pdf', text, re.I)
    by_ver = {}
    for url in links:
        m = re.search(r"Wykaz-urzadzen_(1\.[23])\.pdf", url, re.I)
        if not m:
            continue
        ver = m.group(1)
        dm = re.search(r"(20\d{2}-\d{2}-\d{2})", url)
        date = dm.group(1) if dm else ""
        prev = by_ver.get(ver)
        if not prev or date >= prev[0]:
            by_ver[ver] = (date, url)
    if "1.2" not in by_ver or "1.3" not in by_ver:
        raise RuntimeError(f"波兰清单页缺少 1.2 或 1.3：{sorted(by_ver)}")
    files = {}
    for ver, (date, url) in by_ver.items():
        _, data, _ = http_get(url, timeout=180)
        if not data.startswith(b"%PDF"):
            raise RuntimeError(f"波兰 {ver} 不是 PDF")
        pdf = dest / f"pl_{ver}.pdf"
        pdf.write_bytes(data)
        tsv = dest / f"pl_{ver}.tsv"
        subprocess.run(["pdftotext", "-tsv", str(pdf), str(tsv)], check=True)
        files[ver] = {"pdf": str(pdf), "tsv": str(tsv), "source_date": date, "url": url}
    detail = "；".join(f"WiPWC {v} {by_ver[v][0]}" for v in ("1.2", "1.3"))
    return {"ok": True, "detail": detail, "files": files}


def download_uk(dest: Path):
    base = "https://hybrid.connect-direct.energynetworks.org/lct/v1/ttr-search"
    items = []
    skip = 0
    limit = 100
    total = None
    while True:
        url = f"{base}?skip={skip}&limit={limit}"
        status, raw, _ = http_get(url, headers={"Accept": "application/json"})
        payload = json.loads(raw)
        total = payload.get("total_results")
        batch = payload.get("data") or []
        items.extend(batch)
        if not batch or (total is not None and len(items) >= total):
            break
        skip += limit
        time.sleep(2)
    if total and len(items) < total * 0.95:
        raise RuntimeError(f"英国只拿到 {len(items)}/{total}")
    path = dest / "ena_ttr_full.json"
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "detail": f"ENA {len(items)} 条", "file": str(path)}


def download_netherlands(dest: Path):
    listing = "https://github.com/madisorg/gridfit/tree/main/data/registers/snapshots"
    _, html, _ = http_get(listing)
    text = html.decode("utf-8", "ignore")
    names = sorted(set(re.findall(r"(20\d{2}-\d{2}-\d{2})\.json\.gz", text)))
    if not names:
        raise RuntimeError("没有找到 GridFit 快照列表")
    latest = names[-1]
    url = f"https://raw.githubusercontent.com/madisorg/gridfit/main/data/registers/snapshots/{latest}.json.gz"
    _, data, _ = http_get(url, timeout=180)
    raw = gzip.decompress(data)
    obj = json.loads(raw)
    nl_meta = (obj.get("meta") or {}).get("NL") or {}
    source_date = nl_meta.get("source_date") or ""
    path = dest / f"nl_gridfit_snapshot_{latest}_source_{source_date or 'unknown'}.json"
    path.write_bytes(raw)
    return {
        "ok": True,
        "detail": f"GridFit 转存 {latest}，荷兰名单日期 {source_date or '未标'}",
        "file": str(path),
        "snapshot": latest,
        "source_date": source_date,
    }


DOWNLOADERS = {
    "德国": download_germany,
    "奥地利": download_austria,
    "比利时": download_belgium,
    "波兰": download_poland,
    "英国": download_uk,
    "荷兰": download_netherlands,
}


# ---------- parsers ----------

def add_record(records, **kwargs):
    records.append(kwargs)


def parse_germany(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("data", {}).get("unitOverview", {}).get("items") or data.get("items") or []
    records = []
    seen = set()
    for o in data:
        if not isinstance(o, dict) or "modelName" not in o:
            continue
        key = o.get("id") or json.dumps(o, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        b = brand_of(o.get("certificateHolderName"), o.get("modelName"))
        if b not in WATCH_BRANDS:
            continue
        norms = o.get("certificateNormIssueDateDescriptions") or ""
        cert = "VDE-AR-N 4105" if "4105" in str(norms) else (re.sub(r"\s+", " ", str(norms)).strip() or "VDE-AR-N 4105")
        status = o.get("certificateValidityStatusName") or ""
        for token in split_models(o.get("modelName")):
            add_record(records, country="德国", brand=b, model=token, cert=cert,
                       date=clean_date(o.get("certificateIssueDate")), status=status,
                       institution="ZEREZ", list_name="", power=str(o.get("maxActivePower") or ""))
    return records


def parse_austria(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["Export"]
    records = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        b = brand_of(row[0] if row else None)
        if b not in WATCH_BRANDS:
            continue
        status = "" if len(row) < 7 or row[6] is None else str(row[6]).strip()
        power = "" if len(row) < 3 or row[2] is None else str(row[2]).strip()
        for token in split_models(row[1] if len(row) > 1 else ""):
            add_record(records, country="奥地利", brand=b, model=token, cert="TOR SEA Typ A",
                       date="", status=status, institution="Wechselrichterliste", list_name="", power=power)
    return records


def parse_belgium(c1026, pnp):
    import openpyxl
    records = []
    wb = openpyxl.load_workbook(c1026, read_only=True, data_only=True)
    for sh, label in [("C10-26 power-generating units", "有效"), ("C10-26 expired homologations", "已过期")]:
        if sh not in wb.sheetnames:
            continue
        ws = wb[sh]
        for row in ws.iter_rows(values_only=True):
            if not row or len(row) < 5 or not row[1] or not str(row[1]).startswith("GLV"):
                continue
            b = brand_of(row[2], row[3])
            if b not in WATCH_BRANDS:
                continue
            date = clean_date(row[28]) if label == "有效" and len(row) > 28 else ""
            for token in split_models(row[4]):
                add_record(records, country="比利时", brand=b, model=token, cert="C10/26",
                           date=date, status=label, institution="Synergrid C10/26", list_name="", power="")
    wb = openpyxl.load_workbook(pnp, read_only=True, data_only=True)
    ws = wb["La liste"]
    for row in ws.iter_rows(min_row=5, values_only=True):
        if not row or not row[0] or not str(row[0]).startswith("GLV"):
            continue
        b = brand_of(row[1] if len(row) > 1 else None, row[2] if len(row) > 2 else None)
        if b not in WATCH_BRANDS:
            continue
        for token in split_models(row[3] if len(row) > 3 else ""):
            add_record(records, country="比利时", brand=b, model=token, cert="Plug&Play",
                       date="", status="已列入 Plug&Play 清单", institution="Synergrid Plug&Play",
                       list_name="Plug&Play", power="")
    return records


def _poland_pages(tsv):
    pages = defaultdict(list)
    with open(tsv, encoding="utf-8") as f:
        rd = csv.DictReader(f, delimiter="\t")
        for row in rd:
            if row["level"] != "5":
                continue
            pages[int(row["page_num"])].append((
                float(row["left"]), float(row["top"]), float(row["width"]), float(row["height"]), row["text"]
            ))
    return pages


def _gutter_bounds(pages):
    bins = [0] * 620
    for words in pages.values():
        for x, y, w, h, t in words:
            if y < 115 or y > 810:
                continue
            a = max(0, int(x))
            b = min(619, int(x + w))
            for i in range(a, b + 1):
                bins[i] += 1
    mx = max(bins) or 1
    thr = max(2, int(mx * 0.01))
    gaps = []
    in_low = False
    start = 0
    for i, v in enumerate(bins):
        if v <= thr:
            if not in_low:
                start = i
                in_low = True
        elif in_low:
            if i - start >= 3:
                gaps.append((start + i - 1) / 2.0)
            in_low = False
    bounds = [0.0] + gaps + [10000.0]
    cleaned = [bounds[0]]
    for b in bounds[1:]:
        if b - cleaned[-1] > 8:
            cleaned.append(b)
    return cleaned


def _col_of(x, bounds):
    for i in range(len(bounds) - 1):
        if bounds[i] <= x < bounds[i + 1]:
            return i
    return len(bounds) - 2


def parse_poland_tsv(tsv, version):
    pages = _poland_pages(tsv)
    bounds = _gutter_bounds(pages)
    # Identify model column from header "Typ" on page 1, using word center.
    header = []
    for x, y, w, h, t in pages.get(1, []):
        if y < 112:
            header.append((x + w / 2, t))
    typ_x = min((x for x, t in header if t == "Typ"), default=None)
    model_col = _col_of(typ_x, bounds) if typ_x is not None else None
    rows = []
    for p in sorted(pages):
        words = pages[p]
        anchors = []
        for x, y, w, h, t in words:
            if x < 42 and re.fullmatch(r"\d{1,6}", t) and 115 < y < 820:
                anchors.append((y + h / 2, int(t)))
        anchors.sort()
        segs = []
        for i, (cy, lp) in enumerate(anchors):
            top = (anchors[i - 1][0] + cy) / 2 if i else cy - 30
            bot = (anchors[i + 1][0] + cy) / 2 if i + 1 < len(anchors) else cy + 30
            segs.append([top, bot, lp, defaultdict(list)])
        for x, y, w, h, t in words:
            cy = y + h / 2
            if y > 815 or y < 115:
                continue
            for s in segs:
                if s[0] <= cy < s[1]:
                    s[3][_col_of(x + w / 2, bounds)].append((round(y, 1), x, t))
                    break
        for top, bot, lp, cols in segs:
            texts = []
            for c in range(len(bounds) - 1):
                ws = sorted(cols.get(c, []))
                texts.append(" ".join(t for _, _, t in ws))
            model = texts[model_col] if model_col is not None and model_col < len(texts) else ""
            blob = " ".join(texts)
            rows.append({"lp": lp, "model": model, "blob": blob})
    records = []
    for r in rows:
        b = brand_of(r["blob"])
        if b not in WATCH_BRANDS:
            continue
        for token in split_models(r["model"]):
            add_record(records, country="波兰", brand=b, model=token,
                       cert=f"NC RfG（WiPWC {version} 清单）", date="", status="在列",
                       institution=f"PTPiREE WiPWC {version}", list_name=version, power="")
    return records


def parse_uk(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("data") or []
    records = []
    seen = set()
    for o in data:
        if not isinstance(o, dict) or "ModelNo" not in o:
            continue
        if o.get("DeletedDate"):
            continue
        flat_key = (o.get("DeviceID"), o.get("ModelNo"), o.get("PublishedDate"))
        if flat_key in seen:
            continue
        seen.add(flat_key)
        manuf = o.get("TTRManufacturer") or ""
        b = brand_of(manuf, o.get("ModelNo"))
        if not b and re.search(r"getgreen|o&c trading", str(manuf), re.I):
            b = "Marstek"
        if b not in WATCH_BRANDS:
            continue
        flags = []
        if str(o.get("FTT_G98")) == "Y":
            flags.append("G98")
        if any(str(o.get(k)) == "Y" for k in ("FTT_G99A", "FTT_G99B", "FTT_G99C", "FTT_G99D")):
            flags.append("G99")
        if str(o.get("FTT_G100")) == "Y":
            flags.append("G100")
        cert = "、".join(flags) if flags else "ENA 登记"
        for token in split_models(o.get("ModelNo")):
            add_record(records, country="英国", brand=b, model=token, cert=cert,
                       date=clean_date(o.get("PublishedDate")), status=o.get("TTRComplianceStatus") or "",
                       institution="ENA Connect Direct", list_name="", power=str(o.get("RegisteredCapacity") or ""))
    return records


def parse_netherlands(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    records = []
    for e in obj.get("entries") or []:
        if e.get("reg") != "NL":
            continue
        b = brand_of(e.get("maker"), e.get("maker_raw"), e.get("model_raw"))
        if b not in WATCH_BRANDS:
            continue
        extra = e.get("extra") or {}
        lst = extra.get("list") or ""
        for token in split_models(e.get("model_raw")):
            add_record(records, country="荷兰", brand=b, model=token, cert="RfG Type A",
                       date="", status=e.get("status") or "", institution="Netbeheer NL",
                       list_name=lst, power="")
    return records


def locate_snapshot(snapshot: Path):
    files = {}
    files["德国"] = snapshot / "zerez_all.json"
    files["奥地利"] = snapshot / "at_typA.xlsx"
    files["比利时"] = [snapshot / "be_c1026.xlsx", snapshot / "be_pnp.xlsx"]
    pl = {}
    for ver in ("1.2", "1.3"):
        tsv = snapshot / f"pl_{ver}.tsv"
        pdf = snapshot / f"pl_{ver}.pdf"
        pl[ver] = {"tsv": tsv if tsv.exists() else None, "pdf": pdf if pdf.exists() else None}
    files["波兰"] = pl
    files["英国"] = snapshot / "ena_ttr_full.json"
    nl = sorted(snapshot.glob("nl_gridfit_snapshot_*.json"))
    files["荷兰"] = nl[-1] if nl else None
    return files


def ensure_poland_tsv(pl_files, work: Path):
    out = {}
    for ver, info in pl_files.items():
        tsv = info.get("tsv")
        pdf = info.get("pdf")
        if tsv and Path(tsv).exists():
            out[ver] = Path(tsv)
            continue
        if pdf and Path(pdf).exists():
            dest = work / f"pl_{ver}.tsv"
            subprocess.run(["pdftotext", "-tsv", str(pdf), str(dest)], check=True)
            out[ver] = dest
    return out


# ---------- compare ----------

def record_key(r):
    return (r["country"], r["brand"], r["model"], r.get("institution", ""), r.get("cert", ""),
            r.get("date", ""), r.get("status", ""), r.get("list_name", ""))


def dedupe(records):
    seen = set()
    out = []
    for r in records:
        k = record_key(r)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def family_stem(model):
    """去掉末尾子型号序号和功率档，用来判断是不是同一型号的新功率档。"""
    t = norm_token(model)
    # drop trailing -1..-9 subvariant if preceded by a power-like numeric segment or region
    t2 = re.sub(r"-([1-9])$", "", t)
    # drop trailing power rating
    t3 = re.sub(r"-(EU|UK)$", "", t2)
    t4 = re.sub(r"-(\d{2,4})$", "", t3)
    t5 = re.sub(r"-(EU|UK)$", "", t4)
    return t5 or t


def focus_match(token, spec):
    t = norm_token(token)
    for ex in spec["exclude"]:
        if re.search(ex, t):
            return None
    for p in spec["pending"]:
        if re.search(p, t):
            return "pending"
    for p in spec["include"]:
        if re.search(p, t):
            return "ok"
    return None


def focus_signature(records, spec, country):
    matched = []
    for r in records:
        if r["country"] != country or r["brand"] != spec["brand"]:
            continue
        kind = focus_match(r["model"], spec)
        if not kind:
            continue
        matched.append((kind, r))
    if not matched:
        return {"presence": "none", "models": [], "certs": [], "dates": [], "statuses": [], "lists": []}
    kinds = {k for k, _ in matched}
    presence = "ok" if "ok" in kinds else "pending"
    models = sorted({norm_token(r["model"]) for k, r in matched})
    certs = sorted({r.get("cert") or "" for _, r in matched if r.get("cert")})
    # dates: prefer non-expired
    dates = sorted({r.get("date") or "" for _, r in matched if r.get("date")})
    statuses = sorted({r.get("status") or "" for _, r in matched if r.get("status")})
    lists = sorted({r.get("list_name") or "" for _, r in matched if r.get("list_name")})
    powers = sorted({r.get("power") or "" for _, r in matched if r.get("power")})
    return {
        "presence": presence,
        "models": models,
        "certs": certs,
        "dates": dates,
        "statuses": statuses,
        "lists": lists,
        "powers": powers,
    }


def sig_tuple(sig):
    return (
        sig.get("presence"),
        tuple(sig.get("models") or []),
        tuple(sig.get("certs") or []),
        tuple(sig.get("dates") or []),
        tuple(sig.get("statuses") or []),
        tuple(sig.get("lists") or []),
    )


def collapse_model_tokens(tokens):
    """把 -1..-5 子型号并回功率档，再按主型号合并功率档。"""
    cleaned = []
    for t in tokens:
        t = norm_token(t)
        t = re.sub(r"-([1-5])$", "", t) if re.search(r"-\d+-[1-5]$", t) else t
        cleaned.append(t)
    groups = defaultdict(set)
    singles = []
    for t in sorted(set(cleaned)):
        m = re.match(r"^(.*?)-(EU|UK)-(\d{2,4})$", t)
        if m:
            groups[f"{m.group(1)}-{m.group(2)}"].add(m.group(3))
            continue
        m = re.match(r"^(.*[A-Z])-(\d{1,3})$", t)
        # power tier like AE1113Z1-8, A17E23Z1-25, not MST-BIE5-2500? 
        # MST-BIE5-2500 is a product code including power. Keep as-is if base ends with digit group that is product family.
        if m and not re.search(r"MST-BIE|MST-HIE", t):
            groups[m.group(1)].add(m.group(2))
            continue
        singles.append(t)
    parts = []
    for base in sorted(groups):
        tiers = sorted(groups[base], key=lambda x: int(x))
        if len(tiers) == 1 and base + "-" + tiers[0] in cleaned:
            # still show tier
            parts.append(f"{base}（-{tiers[0]} 档）")
        else:
            parts.append(f"{base}（" + "/".join("-" + x for x in tiers) + " 档）")
    parts.extend(singles)
    return "、".join(parts)


def build_cell(country, sig, spec):
    if sig["presence"] == "none":
        return "未查到"
    pending = sig["presence"] == "pending"
    certs = [c for c in sig.get("certs") or [] if c]
    lists = sig.get("lists") or []
    if country == "德国":
        line1 = "VDE-AR-N 4105"
    elif country == "奥地利":
        line1 = "TOR SEA Typ A"
        statuses = " ".join(sig.get("statuses") or [])
        if "800" in statuses and "mit Einschränkung" not in statuses:
            # only mark 800W if every status mentions 800
            if all("800" in s for s in (sig.get("statuses") or []) if s):
                line1 = "TOR SEA Typ A（≤800 W）"
    elif country == "比利时":
        has_c = any(c == "C10/26" for c in certs)
        has_p = any(c == "Plug&Play" for c in certs)
        if has_c and has_p:
            line1 = "C10/26、Plug&Play"
        elif has_p:
            line1 = "Plug&Play"
        else:
            line1 = "C10/26"
    elif country == "波兰":
        vers = []
        for c in certs:
            m = re.search(r"1\.[23]", c)
            if m and m.group(0) not in vers:
                vers.append(m.group(0))
        if vers:
            line1 = "NC RfG（" + "、".join(f"WiPWC {v} 清单" for v in vers) + "）"
        else:
            line1 = "NC RfG"
    elif country == "英国":
        flags = []
        for c in certs:
            for f in ("G98", "G99", "G100"):
                if f in c and f not in flags:
                    flags.append(f)
        line1 = "、".join(flags) if flags else "ENA 登记"
    elif country == "荷兰":
        kinds = set(lists)
        if kinds == {"generation", "storage"}:
            line1 = "RfG Type A（发电、储能）"
        elif kinds == {"storage"}:
            line1 = "RfG Type A（仅储能）"
        elif kinds == {"generation"}:
            line1 = "RfG Type A（仅发电）"
        else:
            line1 = "RfG Type A"
    else:
        line1 = "、".join(certs)
    if pending:
        line1 = "待确认：" + line1

    dates = [d for d in sig.get("dates") or [] if d]
    if country == "德国":
        line2 = ("、".join(dates) + " 证书签发") if dates else "名单未标日期"
    elif country == "比利时":
        line2 = ("、".join(dates) + " 认可") if dates else "名单未标日期"
    elif country == "英国":
        line2 = ("、".join(dates) + " 登记") if dates else "名单未标日期"
    else:
        line2 = "名单未标日期"

    line3 = collapse_model_tokens(sig.get("models") or [])
    if pending and "AE111GZ1" in " ".join(sig.get("models") or []):
        if "未确认" not in line3:
            line3 = line3 + "（是否即 Solarbank Max 未确认）" if spec["model"] == "Solarbank Max" else line3
    models_joined = " ".join(sig.get("models") or [])
    if pending and spec["model"] == "Venus E Max" and "BIE10-(0800-3600)" in models_joined.replace(" ", ""):
        if "功率范围" not in line3:
            line3 = line3 + "（名单写的是 800–3600 W 范围，是否即 Venus E Max 未确认）"
    text = "\n".join([line1, line2, line3])
    return {"s": "pending" if pending else "ok", "t": text}


def cell_presence(cell):
    if isinstance(cell, str):
        return "none" if cell == "未查到" else "ok"
    return cell.get("s") or "ok"


def coverage_text(row):
    covered = []
    notes = []
    # columns 2..7 countries
    for i, country in enumerate(COUNTRIES):
        cell = row[2 + i]
        pres = cell_presence(cell)
        text = cell if isinstance(cell, str) else cell.get("t", "")
        if pres == "ok":
            label = SHORT[country]
            if country == "奥地利" and "800" in text:
                label = "奥（仅 800 W）"
            covered.append(label)
        elif pres == "pending":
            notes.append(f"{country}待确认")
    if not covered and not notes:
        return "0"
    if not covered and notes:
        return "0（" + "、".join(notes) + "）"
    s = f"{len(covered)}：" + "、".join(covered)
    if notes:
        s += "（" + "、".join(notes) + "）"
    return s


def brand_model_sets(records):
    out = defaultdict(set)
    for r in records:
        if r["brand"] in WATCH_BRANDS:
            out[(r["brand"], r["country"])].add(norm_token(r["model"]))
    return out


def describe_new_models(prev_records, new_records, failed_countries):
    prev = brand_model_sets(prev_records)
    new = brand_model_sets(new_records)
    prev_stems = defaultdict(set)
    for (brand, country), models in prev.items():
        for m in models:
            prev_stems[brand].add(family_stem(m))
    lines = []
    tier_lines = []
    for brand in WATCH_BRANDS:
        for country in COUNTRIES:
            if country in failed_countries:
                continue
            added = sorted(new.get((brand, country), set()) - prev.get((brand, country), set()))
            if not added:
                continue
            fresh = []
            tiers = []
            for m in added:
                if family_stem(m) in prev_stems[brand]:
                    tiers.append(m)
                else:
                    fresh.append(m)
            if fresh:
                lines.append(f"{brand} 在{country}新出现：" + "、".join(fresh))
            if tiers:
                tier_lines.append(f"{brand} 在{country}新增型号代码，前缀与已有型号相同，可能是功率档或子型号：" + "、".join(tiers))
    removed = []
    for brand in WATCH_BRANDS:
        for country in COUNTRIES:
            if country in failed_countries:
                continue
            gone = sorted(prev.get((brand, country), set()) - new.get((brand, country), set()))
            if gone:
                removed.append(f"{brand} 在{country}名单中不再出现：" + "、".join(gone))
    return lines, tier_lines, removed


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return None


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def rebuild_html():
    subprocess.run([sys.executable, str(ROOT / "web" / "build_html.py"), "--output", str(ROOT / "index.html")], check=True)
    subprocess.run([sys.executable, str(ROOT / "web" / "build_html.py")], check=True)


def update_subtitle(matrix):
    sub = matrix.get("subtitle") or ""
    sub = sub.replace("每周一更新", "每周五更新")
    matrix["subtitle"] = sub


def update_nl_note(matrix, source_date):
    if not source_date:
        return
    notes = matrix.get("notes") or []
    for i, pair in enumerate(notes):
        if pair and pair[0] == "荷兰":
            notes[i] = ["荷兰", f"官网无法下载，用第三方 GridFit 转存的荷兰名单 {source_date} 副本。"]
    matrix["notes"] = notes


BRAND_LABEL = {"Anker": "安克", "EcoFlow": "EcoFlow", "Marstek": "Marstek"}
ADD_NEW_RE = re.compile(r"^(\S+) 在(\S+)新出现：(.+)$")
ADD_TIER_RE = re.compile(r"^(\S+) 在(\S+)新增型号代码，前缀与已有型号相同，可能是功率档或子型号：(.+)$")
REMOVE_RE = re.compile(r"^(\S+) 在(\S+)名单中不再出现：(.+)$")
FAIL_RE = re.compile(r"本次未更新到：([^。]+)")


def split_weekly_bits(text):
    text = (text or "").strip()
    if not text or text in ("无", "本周无变化"):
        return []
    return [b.strip() for b in text.split("；") if b.strip() and b.strip() not in ("无", "本周无变化")]


def parse_model_list(text):
    return [norm_token(p) for p in re.split(r"[、,，]", text or "") if norm_token(p)]


def parse_power_kw(value):
    t = str(value or "").strip().replace(",", ".")
    if not t:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", t)
    if not m:
        return None
    num = float(m.group(1))
    if num > 100:  # 名单偶发用 W
        num = num / 1000.0
    return num


def format_kw(num):
    if num is None:
        return ""
    if num < 1 - 1e-9:
        return f"{int(round(num * 1000))} W"
    if abs(num - round(num)) < 1e-9:
        return f"{int(round(num))} kW"
    text = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{text} kW"


def records_for_model(model, records, country=None):
    wanted = norm_token(model)
    out = []
    for r in records:
        if norm_token(r.get("model")) != wanted:
            continue
        if country and r.get("country") != country:
            continue
        out.append(r)
    return out


def powers_for_model(model, records, country=None):
    wanted = norm_token(model)
    local, other = [], []
    for r in records:
        if norm_token(r.get("model")) != wanted:
            continue
        kw = parse_power_kw(r.get("power"))
        if kw is None:
            continue
        if country and r.get("country") == country:
            local.append(kw)
        else:
            other.append(kw)
    vals = local or other
    uniq = []
    for v in vals:
        if not any(abs(v - u) < 1e-6 for u in uniq):
            uniq.append(v)
    return uniq


def power_label(model, records, country=None):
    vals = powers_for_model(model, records, country)
    if len(vals) == 1:
        return format_kw(vals[0])
    # 主机代码没有功率时，试同一主机加电池后缀的记录
    if not vals:
        for i in range(1, 6):
            vals = powers_for_model(f"{norm_token(model)}-{i}", records, country)
            if len(vals) == 1:
                return format_kw(vals[0])
    return ""


def focus_identity(model):
    confirmed, pending, excluded = [], [], []
    t = norm_token(model)
    for spec in FOCUS:
        for ex in spec["exclude"]:
            if re.search(ex, t) and spec["model"] not in excluded:
                excluded.append(spec["model"])
        kind = focus_match(model, spec)
        if kind == "ok" and spec["model"] not in confirmed:
            confirmed.append(spec["model"])
        elif kind == "pending" and spec["model"] not in pending:
            pending.append(spec["model"])
    return confirmed, pending, excluded


def split_battery_suffix(model, siblings):
    """只在同一批代码出现主机 / 主机-1..-5 这种写法时，才把末尾 -1..-5 读成电池配置。"""
    t = norm_token(model)
    sibling_set = {norm_token(x) for x in siblings}
    m = re.match(r"^(.*-\d+)-([1-5])$", t)
    if m:
        return m.group(1), int(m.group(2))
    m = re.match(r"^(.*[A-Z0-9])-([1-5])$", t)
    if not m:
        return t, None
    base = m.group(1)
    related = base in sibling_set or any(f"{base}-{i}" in sibling_set for i in range(1, 6))
    if related:
        return base, int(m.group(2))
    return t, None


def family_and_tier(model, siblings):
    base, idx = split_battery_suffix(model, siblings)
    token = base if idx is not None else norm_token(model)
    m = re.match(r"^(.*?)-(EU|UK)-(\d{2,4})$", token)
    if m:
        return f"{m.group(1)}-{m.group(2)}", m.group(3), token
    # 安克功率档写在型号末尾，如 A17E23Z1-25、AE1113Z1-8。型号本身以数字结尾。
    m = re.match(r"^(.+Z\d)-(\d{1,3})$", token)
    if m:
        return m.group(1), m.group(2), token
    return token, "", token


def battery_indexes_by_base(models):
    grouped = defaultdict(set)
    unsuffixed = set()
    for model in models:
        base, idx = split_battery_suffix(model, models)
        if idx is None:
            unsuffixed.add(base)
        else:
            grouped[base].add(idx)
    return grouped, unsuffixed


def looks_like_battery_family(models):
    grouped, unsuffixed = battery_indexes_by_base(models)
    for base, indexes in grouped.items():
        if len(indexes) >= 3:
            return True
        if indexes and base in unsuffixed and len(indexes) >= 1:
            return True
    return False


def trailing_variant_note(models, records, country):
    """同一功率档只多出 -2 这类后缀、又不是电池配置时，说明名单看不出含义。"""
    grouped, unsuffixed = battery_indexes_by_base(models)
    notes = []
    country_models = {
        norm_token(r.get("model"))
        for r in records
        if r.get("country") == country
    }
    for base, indexes in grouped.items():
        family_models = [m for m in models if split_battery_suffix(m, models)[0] == base]
        if looks_like_battery_family(family_models):
            continue
        if len(indexes) == 1:
            idx = next(iter(indexes))
            prev = []
            if base in country_models:
                prev.append("主机代码")
            for i in range(1, 6):
                if i != idx and f"{base}-{i}" in country_models:
                    prev.append(f"-{i}")
            extra = f"-{idx} 具体代表什么，名单上看不出来"
            if prev:
                extra = f"同样功率此前已有 {'、'.join(prev)}。-{idx} 具体代表什么，名单上看不出来"
            if extra not in notes:
                notes.append(extra)
    return notes


def join_cn(items):
    items = [x for x in items if x]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return items[0] + " 和 " + items[1]
    return "、".join(items[:-1]) + " 和 " + items[-1]


def join_list(items):
    items = [x for x in items if x]
    return "、".join(items)


def uk_low_power_has_g100(records):
    for r in records:
        if r.get("country") != "英国":
            continue
        if "G100" not in (r.get("cert") or ""):
            continue
        kw = parse_power_kw(r.get("power"))
        model = norm_token(r.get("model"))
        if kw is not None and kw <= 0.8 + 1e-9:
            return True
        if re.search(r"-(8|800)(-[1-5])?$", model):
            return True
    return False


def parse_week_changes(weekly_row):
    brand_bits = split_weekly_bits(weekly_row[1] if weekly_row and len(weekly_row) > 1 else "")
    focus_bits = split_weekly_bits(weekly_row[2] if weekly_row and len(weekly_row) > 2 else "")
    added, removed, failed, focus = [], [], [], []
    for bit in brand_bits + focus_bits:
        m = FAIL_RE.search(bit)
        if m:
            failed.extend([c.strip() for c in re.split(r"[、,，]", m.group(1)) if c.strip()])
        m_new = ADD_NEW_RE.match(bit)
        m_tier = ADD_TIER_RE.match(bit)
        if m_new or m_tier:
            m = m_new or m_tier
            added.append({
                "brand": m.group(1),
                "country": m.group(2),
                "kind": "new" if m_new else "tier",
                "models": parse_model_list(m.group(3)),
            })
            continue
        m = REMOVE_RE.match(bit)
        if m:
            removed.append({
                "brand": m.group(1),
                "country": m.group(2),
                "models": parse_model_list(m.group(3)),
            })
            continue
        if bit.startswith("本次未更新到"):
            continue
        if bit:
            focus.append(bit)
    seen = set()
    failed_unique = []
    for c in failed:
        if c not in seen:
            seen.add(c)
            failed_unique.append(c)
    return added, removed, focus, failed_unique


def tier_sort_key(tier):
    try:
        return (0, int(tier))
    except (TypeError, ValueError):
        return (1, str(tier))


def describe_tier(base, tier, records, country):
    kw = power_label(base, records, country)
    if kw:
        return f"{kw} 档", True, kw.startswith("0.8") or tier in ("8", "800")
    if tier:
        return f"-{tier} 档", True, tier in ("8", "800")
    return "", False, False


def tier_phrase(base, tier, records, country):
    kw = power_label(base, records, country)
    if kw:
        return kw, True, kw.endswith(" W") or tier in ("8", "800")
    if tier:
        return f"-{tier} 档", True, tier in ("8", "800")
    return "", False, False


def family_power_labels(family, items, models, records, country):
    bases = []
    for model, tier, base in items:
        token = base or model
        if token not in bases:
            bases.append(token)
    bases = sorted(bases, key=lambda b: tier_sort_key(family_and_tier(b, models)[1]))
    labels = []
    saw_800 = False
    saw_tiers = False
    lone = ""
    for base in bases:
        _, tier, _ = family_and_tier(base, models)
        text, is_tier, is_800 = tier_phrase(base, tier, records, country)
        saw_tiers = saw_tiers or is_tier
        saw_800 = saw_800 or is_800
        if text:
            if text not in labels:
                labels.append(text)
        else:
            kw = power_label(base, records, country) or power_label(family, records, country)
            if kw:
                lone = kw
                if kw.endswith(" W"):
                    saw_800 = True
    return labels, lone, saw_800, saw_tiers


def describe_added_group(group, records):
    brand = group["brand"]
    country = group["country"]
    models = group["models"]
    label = BRAND_LABEL.get(brand, brand)
    n = len(models)
    battery = looks_like_battery_family(models)
    grouped = defaultdict(list)
    family_order = []
    for model in models:
        family, tier, base = family_and_tier(model, models)
        grouped[family].append((model, tier, base))
        if family not in family_order:
            family_order.append(family)

    product_labels = []
    product_tiers = {}
    unknown_powers = []
    unknown_codes = []
    saw_800 = False
    saw_tiers = False
    confirmed_tokens = set()

    for family in family_order:
        items = grouped[family]
        confirmed, pending, excluded = [], [], []
        for model, tier, base in items:
            c, p, e = focus_identity(model)
            for name in c:
                if name not in confirmed:
                    confirmed.append(name)
            for name in p:
                if name not in pending:
                    pending.append(name)
            for name in e:
                if name not in excluded:
                    excluded.append(name)
        labels, lone, group_800, group_tiers = family_power_labels(
            family, items, models, records, country
        )
        saw_800 = saw_800 or group_800
        saw_tiers = saw_tiers or group_tiers
        if confirmed and not pending and not excluded:
            for name in confirmed:
                if name not in product_labels:
                    product_labels.append(name)
                product_tiers.setdefault(name, [])
                for item in labels or ([lone] if lone else []):
                    if item not in product_tiers[name]:
                        product_tiers[name].append(item)
            for model, tier, base in items:
                confirmed_tokens.add(base or model)
                confirmed_tokens.add(model)
        else:
            power = join_list(labels) or lone
            if power and power not in unknown_powers:
                unknown_powers.append(power)
            if family not in unknown_codes:
                unknown_codes.append(family)

    focus_order = [spec["model"] for spec in FOCUS]
    product_labels.sort(key=lambda name: focus_order.index(name) if name in focus_order else 99)

    brand_week = f"{label}这周" if re.search(r"[\u4e00-\u9fff]$", label) else f"{label} 这周"
    if group["kind"] == "new":
        parts = [f"{brand_week}在{country}新出现的，"]
    else:
        parts = [f"{brand_week}在{country}新增的，不是 {n} 款新机器。"]

    product_bits = []
    shared = None
    if product_labels:
        first = product_tiers.get(product_labels[0]) or []
        if first and all((product_tiers.get(name) or []) == first for name in product_labels):
            shared = first
    def product_verb(names, verb):
        joined = join_cn(names) if isinstance(names, list) else names
        gap = " " if re.search(r"[A-Za-z0-9]$", joined) else ""
        return joined + gap + verb
    if shared:
        verb = "都登记了 " if len(product_labels) > 1 else "登记了 "
        product_bits.append(product_verb(product_labels, verb) + join_list(shared))
    else:
        for name in product_labels:
            tiers = product_tiers.get(name) or []
            if tiers:
                product_bits.append(product_verb(name, "登记了 ") + join_list(tiers))
            else:
                product_bits.append(name)
    if product_bits:
        if group["kind"] == "new":
            parts.append("是 " + "；".join(product_bits) + "。")
        else:
            parts.append("；".join(product_bits) + "。")
    elif group["kind"] == "new":
        parts.append("名单上看不出对应哪一款机器。")

    if battery:
        parts.append("区别是扩展电池数量：主机，以及主机加 1 到 5 块扩展电池。这意味着同一功率档按电池配置分开登记了。")
    else:
        variant_notes = trailing_variant_note(models, records, country)
        if variant_notes:
            parts.append("；".join(variant_notes) + "。")
        elif product_labels and any(split_battery_suffix(m, models)[1] is None for m in models):
            parts.append(f"{country}名单没有把主机和扩展电池分开登记。")

    if country == "比利时":
        pnp_labels, c10_labels = [], []
        for model in models:
            recs = records_for_model(model, records, country)
            certs = {r.get("cert") for r in recs}
            base, idx = split_battery_suffix(model, models)
            token = base if idx is not None else model
            if token not in confirmed_tokens and model not in confirmed_tokens:
                continue
            _, tier, _ = family_and_tier(token, models)
            text, _, _ = tier_phrase(token, tier, records, country)
            if not text:
                continue
            if "Plug&Play" in certs and text not in pnp_labels:
                pnp_labels.append(text)
            elif "C10/26" in certs and text not in c10_labels and text not in pnp_labels:
                c10_labels.append(text)
        def power_sort(label):
            kw = parse_power_kw(label)
            if kw is None:
                m = re.search(r"(\d+)", label or "")
                kw = (int(m.group(1)) / 10.0) if m and label.startswith("-") else 999
            elif "W" in label and "kW" not in label:
                kw = kw / 1000.0 if kw > 20 else kw
            return kw if kw is not None else 999
        pnp_labels = sorted(pnp_labels, key=power_sort)
        c10_labels = sorted(c10_labels, key=power_sort)
        if pnp_labels and c10_labels:
            parts.append(
                "其中 "
                + join_list(pnp_labels)
                + " 也在 Plug&Play 清单；更高功率档只在 C10/26。"
            )

    unknown = {
        "powers": unknown_powers,
        "codes": unknown_codes,
    }
    return "".join(parts), saw_800, battery, saw_tiers, unknown


def build_week_notes(run_date, weekly_row, records):
    added, removed, focus, failed = parse_week_changes(weekly_row or ["", "", ""])
    paragraphs = []
    saw_800 = False
    saw_tiers = False

    if not added and not removed and not focus:
        if failed:
            paragraphs.append(
                "本周没有记下新的品牌型号，也没有重点型号的国家或状态变化。"
                "本次未更新到：" + "、".join(failed) + "。这些国家的格子保持上次内容。"
            )
        else:
            paragraphs.append("本周没有新的品牌型号，也没有重点型号的国家或状态变化。")
        return [{"date": run_date, "title": "本周说明", "paragraphs": paragraphs}]

    unknown_powers = []
    unknown_codes = []
    for group in added:
        text, group_800, group_battery, group_tiers, unknown = describe_added_group(group, records)
        paragraphs.append(text)
        saw_800 = saw_800 or group_800
        saw_tiers = saw_tiers or group_tiers
        for power in unknown.get("powers") or []:
            if power not in unknown_powers:
                unknown_powers.append(power)
        for code in unknown.get("codes") or []:
            if code not in unknown_codes:
                unknown_codes.append(code)

    for group in removed:
        label = BRAND_LABEL.get(group["brand"], group["brand"])
        brand_week = f"{label}这周" if re.search(r"[\u4e00-\u9fff]$", label) else f"{label} 这周"
        paragraphs.append(
            f"{brand_week}在{group['country']}名单中不再出现这些登记。"
            "名单上看不出是证书到期、撤回，还是名单改写。"
        )

    closer = []
    if unknown_powers or unknown_codes:
        if unknown_powers:
            closer.append("另外还有 " + join_list(unknown_powers) + " 登记，名单上看不出对应哪一款机器。")
        else:
            closer.append("另外还有身份未确认的登记，名单上看不出对应哪一款机器。")
    if saw_tiers or saw_800:
        closer.append("同一系列按 800 W 等功率档分别登记，但名单看不出生产和出货是怎么分开的。")
    uk_changed = any(g.get("country") == "英国" for g in added)
    if (saw_tiers or saw_800 or uk_changed) and uk_low_power_has_g100(records):
        closer.append("功率分得更细，也不等于就不用做 G100：较早的低功率型号里，不少仍同时登记了 G100。")
    if closer:
        paragraphs.append("".join(closer))

    if failed:
        paragraphs.append("本次未更新到：" + "、".join(failed) + "。这些国家的格子保持上次内容。")

    paragraphs = [p.strip() for p in paragraphs if p and p.strip()]
    return [{"date": run_date, "title": "本周说明", "paragraphs": paragraphs}]


def current_week_row(weekly, run_date):
    for row in reversed(weekly or []):
        if row and row[0] == run_date and row[1] != "基线":
            return row
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-snapshot", default="")
    ap.add_argument("--init-state", action="store_true")
    ap.add_argument("--work", default="")
    args = ap.parse_args()

    work = Path(args.work) if args.work else Path("/tmp/cert-weekly")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    sources = {}
    records_by_country = {}
    failed = []

    if args.from_snapshot:
        snap = Path(args.from_snapshot)
        located = locate_snapshot(snap)
        for country in COUNTRIES:
            try:
                if country == "德国":
                    recs = parse_germany(located["德国"])
                    sources[country] = {"ok": True, "detail": "本地快照"}
                elif country == "奥地利":
                    recs = parse_austria(located["奥地利"])
                    sources[country] = {"ok": True, "detail": "本地快照"}
                elif country == "比利时":
                    recs = parse_belgium(*located["比利时"])
                    sources[country] = {"ok": True, "detail": "本地快照"}
                elif country == "波兰":
                    tsvs = ensure_poland_tsv(located["波兰"], work)
                    recs = []
                    for ver, tsv in tsvs.items():
                        recs.extend(parse_poland_tsv(tsv, ver))
                    if not tsvs:
                        raise RuntimeError("没有波兰文件")
                    sources[country] = {"ok": True, "detail": "本地快照 " + "、".join(sorted(tsvs))}
                elif country == "英国":
                    recs = parse_uk(located["英国"])
                    sources[country] = {"ok": True, "detail": "本地快照"}
                elif country == "荷兰":
                    if not located["荷兰"]:
                        raise RuntimeError("没有荷兰快照")
                    recs = parse_netherlands(located["荷兰"])
                    m = re.search(r"source_(\d{4}-\d{2}-\d{2})", Path(located["荷兰"]).name)
                    sources[country] = {"ok": True, "detail": "本地快照", "source_date": m.group(1) if m else ""}
                records_by_country[country] = dedupe(recs)
                log(f"{country}: {len(records_by_country[country])} 条关注品牌记录")
            except Exception as e:
                failed.append(country)
                sources[country] = {"ok": False, "detail": str(e)}
                log(f"{country} 失败: {e}")
    else:
        for country, fn in DOWNLOADERS.items():
            try:
                info = fn(work)
                sources[country] = {k: v for k, v in info.items() if k not in ("file", "files")}
                if country == "德国":
                    recs = parse_germany(info["file"])
                elif country == "奥地利":
                    recs = parse_austria(info["file"])
                elif country == "比利时":
                    recs = parse_belgium(info["files"]["be_c1026.xlsx"], info["files"]["be_pnp.xlsx"])
                elif country == "波兰":
                    recs = []
                    for ver, meta in info["files"].items():
                        recs.extend(parse_poland_tsv(meta["tsv"], ver))
                elif country == "英国":
                    recs = parse_uk(info["file"])
                elif country == "荷兰":
                    recs = parse_netherlands(info["file"])
                records_by_country[country] = dedupe(recs)
                log(f"{country}: 成功，{len(records_by_country[country])} 条关注品牌记录；{sources[country].get('detail')}")
            except Exception as e:
                failed.append(country)
                sources[country] = {"ok": False, "detail": str(e)}
                log(f"{country} 失败: {e}")

    prev_state = load_state()
    prev_records = (prev_state or {}).get("records") or []

    # merge failed countries from previous
    merged = []
    for country in COUNTRIES:
        if country in failed:
            merged.extend([r for r in prev_records if r["country"] == country])
        else:
            merged.extend(records_by_country.get(country, []))
    merged = dedupe(merged)

    if args.init_state:
        state = {
            "as_of": "2026-12-09",
            "sources": sources,
            "records": merged,
        }
        save_json(STATE_PATH, state)
        log(f"已写入基线状态 {STATE_PATH}，记录 {len(merged)}")
        return

    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    update_subtitle(matrix)

    focus_changes = []
    for spec in FOCUS:
        row = None
        for r in matrix["matrix"]:
            if r[0] == spec["brand"] and r[1] == spec["model"]:
                row = r
                break
        if row is None:
            continue
        before_cells = json.loads(json.dumps(row[2:8], ensure_ascii=False))
        for i, country in enumerate(COUNTRIES):
            if country in failed:
                continue
            new_sig = focus_signature(merged, spec, country)
            old_sig = None
            if prev_state:
                old_sig = focus_signature(prev_records, spec, country)
            if old_sig is not None and sig_tuple(old_sig) == sig_tuple(new_sig):
                continue
            # If no previous state, don't rewrite baseline cells.
            if old_sig is None:
                continue
            new_cell = build_cell(country, new_sig, spec)
            old_cell = row[2 + i]
            if json.dumps(old_cell, ensure_ascii=False) == json.dumps(new_cell, ensure_ascii=False):
                continue
            row[2 + i] = new_cell
            old_p = old_sig["presence"]
            new_p = new_sig["presence"]
            if old_p == "none" and new_p == "pending":
                focus_changes.append(f"{spec['brand']} {spec['model']} 在{country}出现待确认登记")
            elif old_p == "none" and new_p == "ok":
                focus_changes.append(f"{spec['brand']} {spec['model']} 在{country}新列入")
            elif old_p in ("ok", "pending") and new_p == "none":
                focus_changes.append(f"{spec['brand']} {spec['model']} 在{country}从名单中消失")
            else:
                focus_changes.append(f"{spec['brand']} {spec['model']} 在{country}的登记内容有变化")
        if row[2:8] != before_cells:
            row[8] = coverage_text(row)

    new_lines, tier_lines, removed_lines = describe_new_models(prev_records, merged, set(failed))

    brand_cell = "；".join(new_lines + tier_lines) if (new_lines or tier_lines) else "无"
    focus_cell = "；".join(focus_changes + removed_lines) if (focus_changes or removed_lines) else "无"
    if not new_lines and not tier_lines and not focus_changes and not removed_lines:
        brand_cell = "本周无变化"
        focus_cell = "本周无变化"
    if failed:
        fail_note = "本次未更新到：" + "、".join(failed) + "。这些国家的格子保持上次内容。"
        if focus_cell == "本周无变化":
            focus_cell = fail_note
        else:
            focus_cell = focus_cell + "。" + fail_note

    run_date = today()
    weekly = matrix.get("weekly") or []
    same_day = [w for w in weekly if w and w[0] == run_date and w[1] != "基线"]
    no_change = brand_cell == "本周无变化" and focus_cell == "本周无变化"
    if no_change and same_day and any(w[1] != "本周无变化" or w[2] != "本周无变化" for w in same_day):
        # 同一天已经记下变化时，重跑若没有新变化，不覆盖那一行。
        pass
    elif same_day and not no_change:
        prev = same_day[-1]
        def merge(a, b):
            if a == b:
                return a
            if a in ("无", "本周无变化"):
                return b
            if b in ("无", "本周无变化"):
                return a
            if b in a:
                return a
            return a + "；" + b
        weekly = [w for w in weekly if not (w and w[0] == run_date and w[1] != "基线")]
        weekly.append([run_date, merge(prev[1], brand_cell), merge(prev[2], focus_cell)])
    else:
        weekly = [w for w in weekly if not (w and w[0] == run_date and w[1] != "基线")]
        weekly.append([run_date, brand_cell, focus_cell])
    matrix["weekly"] = weekly

    nl_date = (sources.get("荷兰") or {}).get("source_date")
    if nl_date and "荷兰" not in failed:
        update_nl_note(matrix, nl_date)

    week_row = current_week_row(weekly, run_date) or [run_date, brand_cell, focus_cell]
    matrix["week_notes"] = build_week_notes(run_date, week_row, merged)

    save_json(MATRIX_PATH, matrix)
    rebuild_html()

    state = {
        "as_of": run_date,
        "sources": sources,
        "records": merged,
    }
    save_json(STATE_PATH, state)
    log("每周记录：")
    log(json.dumps(weekly[-1], ensure_ascii=False))
    if failed:
        log("失败国家：" + "、".join(failed))
        # non-zero so the workflow can still commit the note, but signal partial failure
        sys.exit(0)


if __name__ == "__main__":
    main()

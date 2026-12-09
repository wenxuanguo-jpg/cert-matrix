#!/usr/bin/env python3
"""把一份六国名单快照目录规整成统一的品牌登记表 brand_rows.csv。
用法: python3 normalize.py <snapshot_dir> <out_csv>
snapshot_dir 里应有: zerez_all.json, at_typA.xlsx, be_c1026.xlsx, be_pnp.xlsx,
pl_1.2_rows.json, pl_1.3_rows.json, ena_ttr_full.json (可选 nl_typeA.pdf)
"""
import sys, os, json, re, csv, datetime
import openpyxl
P = sys.argv[1].rstrip('/') + '/'
OUT = sys.argv[2]
BR = {'Anker': r'anker', 'EcoFlow': r'ecoflow', 'Growatt': r'growatt', 'Jackery': r'jackery', 'Marstek': r'marstek', 'Zendure': r'zendure'}
def brand_of(*vals):
    s = ' '.join(str(v) for v in vals if v is not None)
    for b, p in BR.items():
        if re.search(p, s, re.I):
            return b
    return None
def s(v):
    return '' if v is None else re.sub(r'\s+', ' ', str(v)).strip()
def d(v):
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime('%Y-%m-%d')
    t = s(v)
    m = re.match(r'(\d{4}-\d{2}-\d{2})', t)
    return m.group(1) if m else t
out = []
def add(**k):
    k['型号规范'] = re.sub(r'\s+', '', k.get('型号', '')).upper()
    out.append(k)

# 奥地利
if os.path.exists(P + 'at_typA.xlsx'):
    wb = openpyxl.load_workbook(P + 'at_typA.xlsx', read_only=True, data_only=True)
    ws = wb['Export']
    for row in ws.iter_rows(min_row=2, values_only=True):
        b = brand_of(row[0])
        if not b: continue
        add(国家='奥地利', 机构='Wechselrichterliste', 品牌=b, 型号=s(row[1]), 系列='', 登记日期='', 证书号='',
            状态=s(row[6]), 额定功率=f"{s(row[2])} kW" if row[2] is not None else '',
            备注=('固件限制: ' + s(row[7])) if len(row) > 7 and row[7] else '')
# 比利时 C10/26
if os.path.exists(P + 'be_c1026.xlsx'):
    wb = openpyxl.load_workbook(P + 'be_c1026.xlsx', read_only=True, data_only=True)
    for sh, label in [('C10-26 power-generating units', '有效'), ('C10-26 expired homologations', '已过期')]:
        if sh not in wb.sheetnames: continue
        ws = wb[sh]
        for row in ws.iter_rows(values_only=True):
            if not row[1] or not str(row[1]).startswith('GLV'): continue
            b = brand_of(row[2], row[3])
            if not b: continue
            add(国家='比利时', 机构='Synergrid C10/26', 品牌=b, 型号=s(row[4]), 系列=s(row[3]),
                登记日期=d(row[28]) if label == '有效' else '', 证书号=s(row[1]), 状态=label,
                额定功率=f"{s(row[8])} W", 备注=('固件: ' + s(row[5])) if row[5] else '')
# 比利时 Plug&Play
if os.path.exists(P + 'be_pnp.xlsx'):
    wb = openpyxl.load_workbook(P + 'be_pnp.xlsx', read_only=True, data_only=True)
    ws = wb['La liste']
    for row in ws.iter_rows(min_row=5, values_only=True):
        if not row[0] or not str(row[0]).startswith('GLV'): continue
        b = brand_of(row[1], row[2])
        if not b: continue
        add(国家='比利时', 机构='Synergrid Plug&Play', 品牌=b, 型号=s(row[3]), 系列=s(row[2]), 登记日期='',
            证书号=s(row[0]), 状态='已列入 Plug&Play 清单', 额定功率=f"{s(row[4])} W", 备注='')
# 德国 ZEREZ
if os.path.exists(P + 'zerez_all.json'):
    data = json.load(open(P + 'zerez_all.json'))
    def walk(o):
        if isinstance(o, dict):
            if 'modelName' in o: yield o
            for v in o.values(): yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    seen = set()
    for o in walk(data):
        key = o.get('id') or json.dumps(o, sort_keys=True)
        if key in seen: continue
        seen.add(key)
        b = brand_of(o.get('certificateHolderName'), o.get('modelName'))
        if not b: continue
        add(国家='德国', 机构='ZEREZ', 品牌=b, 型号=s(o.get('modelName')), 系列='',
            登记日期=d(o.get('certificateIssueDate')), 证书号=s(o.get('certificateNumber')),
            状态=s(o.get('certificateValidityStatusName')),
            额定功率=f"{o.get('maxActivePower')} kW" if o.get('maxActivePower') is not None else '',
            备注=s(o.get('certificateNormIssueDateDescriptions')))
# 波兰
for f, label in [('pl_1.2_rows.json', 'WiPWC 1.2'), ('pl_1.3_rows.json', 'WiPWC 1.3')]:
    if not os.path.exists(P + f): continue
    rows = json.load(open(P + f))
    for r in rows:
        # [page, lp, doc, date, manuf(+wos), addr, type, model, ppm, fw]
        if not isinstance(r, list) or len(r) < 8: continue
        manuf = re.sub(r'WOS \d{4}', '', s(r[4])).strip()
        b = brand_of(manuf)
        if not b: continue
        add(国家='波兰', 机构='PTPiREE ' + label, 品牌=b, 型号=s(r[7]), 系列='', 登记日期='',
            证书号=s(r[2]), 状态='在列', 额定功率='', 备注='证书文件日期: ' + s(r[3]))
# 英国 ENA
if os.path.exists(P + 'ena_ttr_full.json'):
    data = json.load(open(P + 'ena_ttr_full.json'))
    def walk2(o):
        if isinstance(o, dict):
            if 'ModelNo' in o: yield o
            for v in o.values(): yield from walk2(v)
        elif isinstance(o, list):
            for v in o: yield from walk2(v)
    seen = set()
    for o in walk2(data):
        flat = {k: v for k, v in o.items() if not isinstance(v, (dict, list))}
        key = json.dumps(flat, sort_keys=True)
        if key in seen: continue
        seen.add(key)
        manuf = ' '.join(s(v) for k, v in flat.items() if re.search(r'manuf', k, re.I))
        b = brand_of(manuf, flat.get('ModelNo'))
        inferred = ''
        if not b and re.search(r'getgreen|o&c trading', manuf, re.I):
            b = 'Marstek'; inferred = '品牌归属为推断（登记方 o&c trading t/a GetGreenEnergy）'
        if not b: continue
        ref = ''
        for k, v in flat.items():
            if re.search(r'systemreference|referenceno|registration', k, re.I) and v:
                ref = s(v); break
        add(国家='英国', 机构='ENA Connect Direct', 品牌=b, 型号=s(flat.get('ModelNo')), 系列='',
            登记日期=d(flat.get('PublishedDate')), 证书号=ref, 状态=s(flat.get('TTRComplianceStatus')),
            额定功率=f"{flat.get('RegisteredCapacity')} kW" if flat.get('RegisteredCapacity') is not None else '',
            备注=inferred)
cols = ['国家', '机构', '品牌', '型号', '型号规范', '系列', '登记日期', '证书号', '状态', '额定功率', '备注']
with open(OUT, 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for o in out:
        w.writerow({c: o.get(c, '') for c in cols})
import collections
c = collections.Counter((o['国家'], o['品牌']) for o in out)
for k, v in sorted(c.items()): print(k, v)

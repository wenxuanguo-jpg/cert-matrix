# 重点友商型号并网登记 · 每周监测

## 页面
矩阵网页（Canvas）：canvas_id = 8517b10e-0be7-4b0e-9865-64cb9172b9dd
链接：https://cursor.com/canvas/store-c3fd750c-602a-4cfa-985a-af5b4b30da9b/8517b10e-0be7-4b0e-9865-64cb9172b9dd

## 基线
/workspace/cert-research/snapshots/2026-12-09/  六国名单原始文件 + brand_rows.csv（规整后的品牌登记表）

## 重点型号与型号代码
| 品牌 | 重点型号 | 型号代码（前缀匹配） | 不计入 |
|---|---|---|---|
| Anker | Solarbank 4 (E5000 Pro) | AE1033Z1, AE1033Z1-20, AE1038Z1, AE103SZ1；英国 AE1032Z1 | |
| Anker | Solarbank Max（带 PV） | AE1113Z1, AE1114Z1 | 英国 AE111GZ1 英国资料称 XE，待确认，单独标注 |
| Anker | Solarbank Max AC | A17E22Z1, A17E23Z1, A17E24Z1 | A17E2GZ1（XE AC） |
| Marstek | Venus E 3.0 | MST-BIE5-2500, MST-BIE5-0800 | |
| Marstek | Venus E 4.0 | MST-BIE5-3000 | |
| Marstek | Venus E Max | MST-BIE10-3600 | MST-BIE2-1500（Venus E Mini） |
| Marstek | Venus E Pro | MST-HIE2-2000 | MST-HIE2.0-0800（Venus-A） |
| EcoFlow | STREAM 5000 | EF-ST5K-HD | |
| EcoFlow | STREAM AC 5000 | EFST5KAC, EF-ST5K-AC | |

## 名单来源
- 德国 ZEREZ：公开 GraphQL unitOverview，https://www.zerez.net/
- 奥地利 Wechselrichterliste：文件名带日期的 xlsx，从 https://www.wechselrichterliste.at/ 下载页找最新 `*_Liste_TYP_A_TOR_ERZ.xlsx`
- 比利时 Synergrid：https://www.synergrid.be/images/downloads/c10_26_list_of_pgu_compliant_with_c10_11_ed2_1_12_2019.xlsx 与 https://www.synergrid.be/images/downloads/Synergrid_Plug-and-play_lijst-liste_NL-FR.xlsx
- 波兰 PTPiREE：两份 PDF（WiPWC 1.2 / 1.3），链接形如 https://ptpiree.pl/wp-content/uploads/2026/12/2026-12-08-Wykaz-urzadzen_1.2.pdf ；用 pdftotext -tsv 转 tsv，再用 pages/pl_parse.py 解析（列边界需核对）
- 英国 ENA Connect Direct：API hybrid.connect-direct.energynetworks.org/lct/v1/ttr-search，请求过快会 403，间隔约 6 秒
- 荷兰：当前版下载接口 401，仅 2025-07 旧版，不作为监测依据

## 规整
python3 monitor/normalize.py <snapshot_dir> <out_csv>
输出列：国家、机构、品牌、型号、型号规范、系列、登记日期、证书号、状态、额定功率、备注

## 每周流程
1. 新建 snapshots/<日期>/ ，下载五国最新名单（荷兰能拿到新版也存）
2. 规整成 brand_rows.csv
3. 与上一份快照的 brand_rows.csv 比对：
   - 品牌新机器：Anker / Marstek / EcoFlow 新出现的型号代码（同一型号新功率档、新证书单独说明）
   - 重点型号：某国从“未查到”变“在列”；状态变化（Valid→Expired、新增 Plug&Play、被移除）
4. 更新矩阵网页：矩阵单元格 + “每周更新记录”追加一行
5. 给用户发简短中文结论；没有变化也发一句“本周无变化”

## 交付用网页（HTML，2026-12-09 新增）
用户说 Canvas 链接打不开，所以交付改为独立 HTML 文件。
- 数据：web/matrix.json
- 生成：python3 web/build_html.py
- 输出：web/重点友商型号_六国并网登记矩阵.html
每周更新时改 matrix.json，重新生成 HTML，把文件作为附件发给用户。Canvas 版同步保持一致。

## 荷兰补查（2026-12-09）
- 官网 energieleveren.nl 下载接口（发电、储能）仍返回 401 Unauthorized，用无头浏览器打开也一样，没有登录入口。
- 替代来源：GridFit（第三方）GitHub 公开转存的各国名单快照
  https://raw.githubusercontent.com/madisorg/gridfit/main/data/registers/snapshots/<日期>.json.gz
  荷兰：entries 中 reg == "NL"，extra.list = generation（发电）/ storage（储能）；meta.NL.source_date 为名单日期。
- 荷兰基线副本：snapshots/2026-12-09/nl_gridfit_snapshot_2026-12-01_source_2026-11-30.json（名单 2026-11-30，7167 行）。
- 结果：Solarbank 4（AE1033Z1、AE1033Z1-20，发电+储能）、Solarbank Max（AE1113Z1-8/-35/-46/-50，仅储能）、Solarbank Max AC（A17E23Z1-8/-35/-46/-50，发电+储能）、STREAM 5000（EF-ST5K-HD-EU 六档，发电+储能）、STREAM AC 5000（EF-ST5K-AC-EU 六档，发电+储能）在列；Marstek Venus 系列（BIE/HIE）荷兰无任何行。

## 单元格精简格式（用户 2026-12-09 16:13 要求）
矩阵去掉了“名单里的型号代码”列。每个国家格子固定三行（\n 分隔）：
1. 认证：德国 VDE-AR-N 4105；奥地利 TOR SEA Typ A；比利时 C10/26（含 Plug&Play 时注明）；波兰 NC RfG（WiPWC 1.2 清单）；英国按 ENA 记录的 FTT_G98 / FTT_G99A / FTT_G100 标志；荷兰 RfG Type A（发电、储能 / 仅储能）。
2. 时间：德国证书签发、比利时 C10/26 认可、英国登记发布；奥地利、波兰、荷兰名单无逐型号日期，写“名单未标日期”。
3. 型号：该国名单里的型号代码，功率档合并。
英国标准来源：ena_ttr_full.json 的 FTT_* 字段。德国标准来源：zerez_all.json 的 certificateNormIssueDateDescriptions。
精简前备份：web/matrix_before_simplify_2026-12-09.json、web/重点友商型号_六国并网登记矩阵_before_simplify.html

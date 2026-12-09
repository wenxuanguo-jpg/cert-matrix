# 重点友商型号 × 六国并网登记矩阵 · Codex 交接说明

交接日期：2026-12-09（北京时间）。项目负责人：郭文轩（疆海科技 / Zendure）。

## 1. 项目是什么
跟踪 Anker、Marstek、EcoFlow 的重点阳台储能型号，在欧洲六国并网登记名单里的情况：
德国 ZEREZ、奥地利 Wechselrichterliste、比利时 Synergrid、波兰 PTPiREE、英国 ENA Connect Direct、荷兰 Netbeheer Nederland。
交付物是一个矩阵网页，每周一更新一次，判断两件事：
- 品牌新机器：Anker、Marstek、EcoFlow 在六国名单里新出现的型号代码。
- 重点型号新区域或状态变化：九个重点型号在某国从“未查到”变成“在列”，或状态变化（证书过期、新增 Plug&Play、被移除）。

## 2. 下一步要做的事（用户 2026-12-09 提出）
1. 把这个项目放到 GitHub 上，用户自己的账号 `wenxuanguo-jpg`，新建一个单独的公开仓库（免费公开仓库即可），建议名 `cert-matrix`。
2. 同时把矩阵做成网页：开启 GitHub Pages，网址形如 `https://wenxuanguo-jpg.github.io/cert-matrix/`，网页文件用 `index.html`。
3. 以后每周更新都推到这个仓库，页面地址保持不变。

## 3. 文件说明
- `web/matrix.json`：网页数据（表头、九行矩阵、每周更新记录、判断口径、口径说明）。更新时只改这个文件。
- `web/build_html.py`：由 matrix.json 生成网页。运行：`python3 web/build_html.py`，输出 `web/重点友商型号_六国并网登记矩阵.html`。
- `web/重点友商型号_六国并网登记矩阵.html`：当前精简版网页（2026-12-09）。
- `monitor/README.md`：名单来源、重点型号与型号代码对应表、排除规则、规整脚本用法、每周流程。**接手后先读这个。**
- `monitor/normalize.py`：把各国原始名单规整成 brand_rows.csv。用法：`python3 monitor/normalize.py <snapshot_dir> <out_csv>`。
- `scripts/pl_parse.py`：解析波兰 PDF 转出的 tsv。
- `scripts/fetch.py`：荷兰 GridFit 转存副本的获取脚本。
- `snapshots/2026-12-09/`：基线快照，六国名单原始文件 + brand_rows.csv（规整后的品牌登记表）。
- `docs/primer.md`：六国认证/登记机构科普。
- `docs/competitors_summary.md`：品牌 × 国家的登记汇总。

## 4. 单元格格式（用户要求精简，必须沿用）
矩阵已去掉“名单里的型号代码”列。每个国家格子固定三行，用换行分隔：
1. 认证：该国的并网认证/登记标准。
   - 德国：VDE-AR-N 4105
   - 奥地利：TOR SEA Typ A
   - 比利时：C10/26（同时在 Plug&Play 子清单时写“C10/26、Plug&Play”）
   - 波兰：NC RfG（WiPWC 1.2 清单）
   - 英国：按 ENA 登记记录的 FTT_G98 / FTT_G99A / FTT_G100 标志写 G98 / G99 / G100
   - 荷兰：RfG Type A，并注明发电、储能两份名单中的哪几份
2. 时间：德国为证书签发日，比利时为 C10/26 认可日，英国为登记发布日，后面带“证书签发 / 认可 / 登记”。奥地利、波兰、荷兰名单没有逐型号日期，写“名单未标日期”。
3. 型号：该国名单里这个重点型号对应的型号代码，功率档合并写，如“AE1113Z1（-8/-25/-35/-46 档）”。

未查到的格子只写“未查到”。待确认的格子第 1 行以“待确认：”开头。
不要把证书号、固件限制、登记方说明、Valid/Compliant 这类状态词写进格子。
页面下方的每周更新记录和说明保持简短。
颜色：绿色在列，黄色待确认，灰色未查到。生成脚本会把三行分别显示为加粗、灰色、等宽字体。

## 5. 重点型号与型号代码
| 品牌 | 重点型号 | 型号代码 | 不计入 |
|---|---|---|---|
| Anker | Solarbank 4 | AE1033Z1, AE1033Z1-20, AE1038Z1, AE103SZ1；英国 AE1032Z1 | |
| Anker | Solarbank Max（带 PV） | AE1113Z1, AE1114Z1 | 英国 AE111GZ1 英国资料称 XE，是否等同未确认，标待确认 |
| Anker | Solarbank Max AC | A17E22Z1, A17E23Z1, A17E24Z1 | A17E2GZ1（Anker SOLIX XE AC） |
| Marstek | Venus E 3.0 | MST-BIE5-2500, MST-BIE5-0800（800 W 降额版） | |
| Marstek | Venus E 4.0 | MST-BIE5-3000 | |
| Marstek | Venus E Max | MST-BIE10-3600 | MST-BIE2-1500（Venus E Mini） |
| Marstek | Venus E Pro | MST-HIE2-2000 | MST-HIE2.0-0800（Venus-A） |
| EcoFlow | STREAM 5000 | EF-ST5K-HD | 第一代 STREAM |
| EcoFlow | STREAM AC 5000 | EFST5KAC, EF-ST5K-AC | 第一代 STREAM |

## 6. 名单来源
- 德国 ZEREZ：公开 GraphQL，https://www.zerez.net/ 。标准字段 certificateNormIssueDateDescriptions。
- 奥地利 Wechselrichterliste：https://www.wechselrichterliste.at/ 下载页找最新 `*_Liste_TYP_A_TOR_ERZ.xlsx`。基线文件 2026-12-04。
- 比利时 Synergrid：
  - https://www.synergrid.be/images/downloads/c10_26_list_of_pgu_compliant_with_c10_11_ed2_1_12_2019.xlsx
  - https://www.synergrid.be/images/downloads/Synergrid_Plug-and-play_lijst-liste_NL-FR.xlsx
- 波兰 PTPiREE：WiPWC 1.2 与 1.3 两份 PDF，如 https://ptpiree.pl/wp-content/uploads/2026/12/2026-12-08-Wykaz-urzadzen_1.2.pdf 。用 pdftotext -tsv 转 tsv，再用 scripts/pl_parse.py 解析（列边界需核对）。行内日期是证书被接受的截止日期，不是登记日期。
- 英国 ENA Connect Direct：API hybrid.connect-direct.energynetworks.org/lct/v1/ttr-search 。请求过快会 403，间隔约 6 秒。日期是 PublishedDate。
- 荷兰：官网 energieleveren.nl 下载接口返回 401，没有登录入口。改用第三方 GridFit 在 GitHub 公开转存的副本：
  https://raw.githubusercontent.com/madisorg/gridfit/main/data/registers/snapshots/<日期>.json.gz
  取 meta.NL.source_date 最新的一份，筛 entries 里 reg == "NL" 的行，extra.list 区分 generation（发电）/ storage（储能）。
  基线副本：snapshots/2026-12-09/nl_gridfit_snapshot_2026-12-01_source_2026-11-30.json（名单 2026-11-30）。页面要写明用的是转存副本和它的名单日期。

## 7. 当前基线结论（2026-12-09）
- Anker Solarbank 4：德、奥、比、英、荷在列；波兰未查到。覆盖 5。
- Anker Solarbank Max：德、荷（仅储能）在列；英国 AE111GZ1 待确认。覆盖 2。
- Anker Solarbank Max AC：德、比、英、荷在列。覆盖 4。
- Marstek Venus E 3.0：德、奥（仅 800 W）、比、波、英在列；荷兰未查到。覆盖 5。
- Marstek Venus E 4.0、Venus E Max、Venus E Pro：六国均未查到。
- EcoFlow STREAM 5000、STREAM AC 5000：德、英、荷在列。覆盖 3。
“未查到”只表示这些并网登记名单里没有该型号，不等于没有其他认证。

## 8. 每周更新流程（每周一北京时间上午）
1. 新建 snapshots/<今天日期>/，下载六国最新名单。荷兰先试官网；仍是 401 就取 GridFit 最新荷兰转存副本。某个名单下载失败时，不要用旧数据冒充新数据，要说明哪个国家这次没更新到。
2. 用 monitor/normalize.py 规整成 brand_rows.csv，和上一份快照的 brand_rows.csv 比对。荷兰转存副本单独和上一份荷兰副本比对。
3. 按第 1 节的两类判断，六国都看，遵守第 5 节的排除规则。
4. 按第 4 节三行格式修改 web/matrix.json 里受影响的格子（s 为 ok / pending / none）和覆盖国家数，在每周更新记录追加一行；没有变化也追加一行“无变化”。
5. 运行 python3 web/build_html.py 重新生成网页，截图检查显示正常。
6. 把更新后的 matrix.json、生成的网页（仓库里命名为 index.html）和本周快照提交并推送到 GitHub 仓库。
7. 用中文给出结论：有没有品牌新机器、有没有重点型号新增国家或状态变化；有变化逐条列出品牌、型号、国家、认证、日期；附上网页链接。

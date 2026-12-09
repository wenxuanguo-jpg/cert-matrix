# 欧洲六国并网认证/登记机构科普（阳台储能方向）

调研日期：2026-12-09（北京时间）。标注说明：**【已核实】** = 在机构官网或其发布的文件中直接看到；**【推断】** = 根据公开资料或数据特征推断，未经官方原文确认。

| 国家 | 机构 / 名单 | 运营方 | 性质 | 依据标准/法规 | 与阳台光伏/阳台储能的关系 |
|---|---|---|---|---|---|
| 德国 | ZEREZ（Zentrales Register für Einheiten- und Komponentenzertifikate） | FGW e.V.（风能促进协会）**【已核实：网页 meta 标注 "FGW - ZEREZ"】** | 发电单元/部件**证书的中央登记库**（不是新的认证，是把认证机构签发的单元证书集中登记，给一个 ZEREZ-ID） | VDE-AR-N 4105（低压）、4110（中压）、4120、4130；法律依据 §4 NELEV（2025-02-01 起） | 制造商自 2025-02-01 起须把证书登记进 ZEREZ；用户侧 ≤800 VA、组件 ≤2 kWp 的插电式阳台光伏只需在市场主数据登记册（MaStR）登记，不用向电网公司申报**【已核实：VDE FNN 页面】** |
| 奥地利 | wechselrichterliste.at（Wechselrichterliste，TOR SEA Typ A） | 项目组 "Qualitätssicherung dezentrale Erzeugungsanlagen"：奥地利配电运营商 + Österreichs E-Wirtschaft Service GmbH **【已核实】** | 逆变器**白名单**：列出凭检测报告证明符合 TOR SEA Typ A 第 8 章的逆变器，可免电网公司逐一审核 | TOR Stromerzeugungsanlagen Typ A（v1.4 于 2026-06-01 生效）、OVE R 25 检测准则 | 单台 ≤800 W 的"Kleinsterzeugungsanlage"不需电网公司批准，但须**至少提前 2 周书面告知**电网公司（E-Control）；插座直插仅在制造商/投放市场方做风险分析后"放行"时可以**【已核实：E-Control mini-pv 页面】**。名单里大量阳台储能标为 "Ja - <= 800W Anlage" |
| 比利时 | Synergrid — C10/26 名单 + Plug&Play 名单 | Synergrid（比利时电力/天然气电网运营商联合会）**【已核实】** | **型式认可（homologation）名单**：所有能与配电网并联运行的发电单元须先取得 C10/26 型式认可并列入名单，才能启动并网程序；Plug&Play 名单是 C10/26 的子集 | 技术规范 **C10/11 ed. 2.4（2025-10-15）** 附录 D；程序 C10/26 + S1/01 | 插电式（Plug&Play）设备自 **2025-04-17** 起允许接入，前提是已在 Synergrid 完成 C10/26 认可；佛兰德斯合计逆变器功率 ≥800 W 需在 30 天内向 Fluvius 申报，瓦隆/布鲁塞尔所有插电设备都要申报**【已核实：Synergrid Plug&Play 页面 FAQ】** |
| 波兰 | PTPiREE — Wykaz certyfikowanych urządzeń（认证设备清单） | PTPiREE（波兰输电与配电协会，主要配电运营商 OSD 的协会）**【已核实】** | **认证设备清单**：OSD 核验过、符合 NC RfG 及波兰 WOS 的发电单元；两份清单：WiPWC 1.2（接受到 2026-12-31）和 WiPWC 1.3（2024-11-01 起接受） | 欧盟 NC RfG（2016/631）、波兰 WOS（2018 / 2025）、2023-05-31 气候与环境部关于微型装置的条例、IRiESD | 波兰没有德国那样的插电阳台光伏特殊简化通道；阳台光伏一般按微型装置（mikroinstalacja）向 OSD 申报，逆变器若在清单内即可作为符合性依据**【推断：来自波兰行业网站的说法，未找到官方法规原文确认】** |
| 英国 | ENA Connect Direct — Live Device Register（型式试验登记 TTR） | ENA（Energy Networks Association，英国电网运营商协会）**【已核实】** | **G98/G99 型式试验登记库**：制造商登记设备，记录完全/部分型式试验对应的 G98、G99、G100（GB/NI）；2024-04-16 起取代原 ENA Type Test Register**【后者来自搜索摘要，未打开原页面确认】** | EREC G98（≤16 A/相）、G99、G100 | 英国自 **2026-08-27** 起插电式太阳能合法，单套 ≤800 W**【已核实：GOV.UK 2026-08-26 新闻稿】**；登记库新增了 "Plug-in Solar" 设备类型，Zendure、EcoFlow 等已有该类型条目 |
| 荷兰 | Netbeheer Nederland — "Goedgekeurde omvormers type A"（发电/储能两份） | Netbeheer Nederland（荷兰电网运营商协会）；名单文件由 energieleveren.nl 提供下载 | **已批准 RfG A 型逆变器清单**（非穷尽），登记安装时用来判断逆变器是否已证明符合 RfG | 欧盟 RfG、Netcode elektriciteit；低压对应 NEN-EN 50549-1 | energieleveren.nl 是**安装登记平台**：用户在此登记光伏/家用电池，填写逆变器品牌型号；在清单上的不用再交证书，不在的要上传 NEN-EN 50549-1 符合性证书**【来源：Netbeheer Nederland 页面 + Vereniging Eigen Huis 知识库】** |

## 荷兰：Netbeheer Nederland 与 energieleveren.nl 的关系

- 【已核实】Netbeheer Nederland 的 "Eisen voor opwekeenheden, opslag…" 页面（https://www.netbeheernederland.nl/requirements-generators）上，两份名单的下载链接指向 energieleveren.nl 的文件接口：
  - 发电：https://api.energieleveren.nl/api/v2/files/homologation-file/POWER_GENERATING
  - 储能：https://api.energieleveren.nl/api/v2/files/homologation-file/ELECTRICAL_STORAGE
- 【已核实】用 curl 直接访问这两个接口均返回 **HTTP 401 Unauthorized**；energieleveren.nl 首页同样返回 401。
- 【已核实】Netbeheer Nederland 自己域名下还能下载到一份旧版 PDF："Goedgekeurde omvormers type A"，**Versie 17 juli 2025**（https://www.netbeheernederland.nl/sites/default/files/2025-07/Goedgekeurde%20omvormers%20type%20A.pdf）。
- 【推断】结论：名单由 Netbeheer Nederland 维护/发布，文件托管在 energieleveren.nl 的后端；用户给的 netbeheernederland.nl 是名单的"发布入口"，energieleveren.nl 是"登记平台 + 名单文件托管"。第三方网站 GridFit 称当前版本为 2026-10-31，本次未能下载到该版本。

## 各名单的日期/编号字段含义（看数据时注意）

- 德国 ZEREZ：`certificateIssueDate` = 证书签发日期；`createdAt` = 该记录进入 ZEREZ 的时间；`certificateNumber` = 证书编号（不是单独的 "ZEREZ-ID" 字段）。
- 奥地利：名单**没有**登记日期或证书号字段；只有"允许/不允许"、固件限制、限期。
- 比利时 C10/26：`Synergrid homologation approval date` = 认可日期；`GLVxxx-yy-zzzz` = Synergrid 参考号。Plug&Play 子名单没有日期。
- 波兰：列 "Data akceptacji dokumentu" 是证书被接受的**截止**日期（页面原文：证书"będzie akceptowany w okresie do dnia wskazanego w kolumnie"），不是登记日期。
- 英国 ENA：`PublishedDate` = 登记发布日期；`DeviceRef` = 登记编号（如 ZENDU/21930/V1）。
- 荷兰旧版 PDF：只有品牌、型号、最大视在功率。

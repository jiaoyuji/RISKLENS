
## [10:55] - 功能实现: 报告页新手阅读动线优化

- **文件**: risklens/index.html
- **决策**: 报告页顶部新增「30 秒读懂」三步引导卡（结论→高关注维度→清单），配 expandHiRisks()/gotoList() 联动；「加工链路」「档位规则」两张机制卡改为 .fold 折叠组件（默认一行摘要，点击展开，答辩可现场点开讲）；清理 .pipe/.rule-card 幽灵样式
- **验证**: HTML 标签平衡 + node --check 通过；headless 截图验证默认态与交互态，无重叠溢出

## [11:45] - 功能实现: 报告头回填 + 术语白话注释 + 链接审计
- **文件**: risklens/index.html
- **决策**: collectForm() 回填站点/类目/描述/卖点(rSite/rCat/rDesc/rSell)；新增「术语白话小抄」折叠卡(FTO/UL998/ETL/Prop65) + .term 虚线锚点(4处静态HTML, onclick=openGlossary, 清单项内 stopPropagation)
- **审计**: 全部 <a> 均为 http 外链 + target=_blank；6 张真实线索卡全含链接；3 处演示数字均有「演示」角标（👍共6处=3演示+3真实）
- **验证**: STEP2_PASS 自动化回填测试通过；headless 截图确认无溢出。改动未同步线上（等用户确认）

## [11:58] - 功能实现: live 并入主站（Python 应用形态发布）
- **文件**: risklens/server.py（新建于站点根）、risklens/live.html（从 live/ 移入）、删除 live/ 目录
- **决策**: server.py 同时托管静态站点 + /api/search + /api/quota；监听 PORT/0.0.0.0；凭证=环境变量优先+回退沙箱受限文件(站外,HTTP 404 已验证)；index 检索页加绿色 live 入口；live.html 加返回主站链接
- **踩坑**: pkill -f 匹配自身命令行导致 SIGTERM；发布时本地 5055 占用导致 Address already in use，需先停本地实例
- **部署**: publish --language python --start-cmd "python3 server.py"，同链接 verified；线上 /api/quota、/api/search 实测真调成功；sharecode 门禁首访后放行 API
- **验证**: 本地 4 端点全通 + 路径穿越拦截；线上全通

## [11-26 13:05] - 功能实现: live 线索卡三层标签（对齐 index 口径）
- **文件**: risklens/live.html
- **决策**: render() 加规则启发式分层——类型(typeOf: 机构背书>真实案例>个人观点>经验帖)、可信度(credOf: SIG_PAT 6个具体风险签名做本批多源判定 ≥2命中=多源一致, 纠错语义=已修正, 其余=单来源待核验)、风险维度(dimsOf: 5维 purple chip 可多个)
- **关键修正**: 初版用宽泛 DIM_PAT 做多源判定导致 32/39 满屏共识 → 改为具体签名(跟卖同款/专利投诉下架/官方召回/发霉清洗/噪音虚标/认证门槛)；DIM_PAT 补 霉菌|抗菌 与签名对齐
- **验证**: node 单测跑 6 个 raw JSON 真实数据分布合理；headless 截图三层标签渲染正常；线上 shareLink 实测返回新版

## [11-26 13:20] - 视觉对齐: live.html → index 设计体系
- **决策**: 复用 index 设计 token(--purple/--radius:14px、.chip 规格 10px/6px、topbar 渐变盾牌结构、demo-banner 灰虚线+橙点、.boundary 米黄口径卡)；维度标签换 index 紫(--purple-l)；保留「‹ 返回主站」chip
- **文案口径**: 底部 boundary 卡=摘要非全文 + 疑似推广/三层标签为本地规则演示 + 不构成备货投资合规结论；标签规则详解降为 .meta 小字
- **验证**: headless 截图顶栏/banner/标签/底部边界卡全部对齐无溢出；线上即改即生效

## [11-29 23:10] - 最终修改: 按豆包方案完成 live 四项对齐 + 四规则修正
- **来源**: https://www.doubao.com/thread/xU9igvsXt0eMa6d8Z（AI 生成的 live/index 对齐方案）
- **规则修正**: ①AD_PAT 拆两级(AD_HARD 单条即判/AD_SOFT 同批≥2条才判) ②credOf 加机构背书分支(机构官方认证+权威≥3→cred-ok,国家电网样例验证通过) ③adInfo 改读 Title(原 Headline 恒空) ④统计条注明"多源判定仅在本批N条内有效"
- **新增**: 6 个预设词 chips(fillQ 即点即搜)、本批统计条(类型分布/疑似推广/可信度分布+复制结构化结果按钮)、cluesOf() 导出契约(cred 枚举 consensus/endorsed/corrected/single)、结果区底部研判衔接说明条
- **字段确认**: 返回标题字段为 Title（非 Headline），已按真实 raw JSON 核实
- **验证**: node 回归测试 5 个 raw JSON 通过；headless 截图预设chips/统计条/衔接条/规则说明全部渲染正常；线上生效

# 材质做旧 + Slate UI/推演剧场/语义笔刷 — 评估（第七、八份）

2026-12-24，Navi 转发第七份（顶点色 R/G/B 做旧材质节点）与第八份
（Slate UI + 推演剧场 HUD + 3D 笔刷语义选区）。落地
`parti/weathering.py` + `parti/selection.py` 契约原型。

## 第七份：做旧材质

**采纳为后端契约**：顶点色直连 Lerp 的喷枪渐变问题诊断正确；
FinalMask=Saturate((VC×Intensity-(1-Noise))×Contrast) 的
HeightLerp 破形公式已在 Python 钉为契约（height_lerp_mask+
测试）。R 雨渍竖向拉伸噪声（水平 0.4m/竖向 3.5m 尺度）、
G 青苔高度衰减+缝隙优先+独立 Moss Slab、B 边缘磨损高频
grunge+Power 收窄——参数映射表已落地
（weathering_params：StyleDNA weathering 三参数+palette
roughness → MID 参数）。一份 Master Material 注入参数的方向
采纳。

**接口预留/未实测**：Substrate 三层混合、Fuzz 参数、
HeightLerp 函数、HorizontalBlend/VerticalLayer 节点名——
UE 版本可用性与真实签名装机核实；「指令数降 50%」性能声称
未实测不采信。顶点色写入规则已原型化（檐下才写 R、墙脚
高度衰减写 G 且缝隙优先、锐边才写 B）。

**默认强度纪律**：做旧近零默认、用户可关（enabled=False 映射
精确零）。ArchViz 客户多半要新建筑；AI 默认脏旧审美绑架
设计是真风险，neo_chinese 预设的 0.4 雨渍是风格法则的显式
选择，不是全局默认。

## 第八份：UI 与推演剧场

**信息架构采纳**：右侧主控（StyleDNA 卡片+指标滑块+经济技术
指标）、Agent 对话 @wall_id 语义引用、底部快照时间轴点选
对比、左上四工具。指标滑块对应 StyleDNA 数值法则（patch
白名单即滑块集合）；@引用对应 selection 标签契约；时间轴
节点带**分列指标不带总分**（SnapshotNode 拒绝 merged score
字段），点选对比=候选比选纪律的 UI 形态，回滚是用户选
版本不是按分自动选。

**表演性边界**：推演剧场播真实设计日志（tool+reason+outcome），
可跳过、可 scrub；批注锚定降级/评审提案（PDI 线框+45° 引线+
等宽标签的工程美学采纳为 UE 呈现契约）；**淡出后自动局部
重编译改为经确认**——2.5 秒淡出不是确认，与视觉评审同一条
纪律。活跃 Agent 徽章/流式字幕只许呈现真实步骤，不演内心戏。

**笔刷语义反查采纳进 spike**：PolyGroup ID→Semantic ID 映射
是真工程（几何命中反查骨架段），悬停法线圆环/滚轮缩放/
AABBTree 射线查询为 UE 实现细节；松开弹输入框带语义胶囊=
package_selection 契约（未知段按名拒绝，不静默丢弃）。
Slate/ITF/UEdMode API 名与 60fps 声称未实测，装机核实。

## 本轮落地

weathering.py（mask 公式/参数映射/顶点色写入规则）、
selection.py（选区上下文打包/快照时间轴模型），测试
tests/test_weathering_selection.py。

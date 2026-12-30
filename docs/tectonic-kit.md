# TectonicKit 材质契约 v0（WP-9，增量 78）

`parti/tectonic_kit.py` 把 StyleDNA 已声明的语义材质
（`MaterialPalette` wall/roof/floor/accent）绑定到编译材质槽
（`compile.MATERIAL_SLOTS`：0 slab、1 primary_wall、2 glass、
3 roof_surface、4 trim），并为每槽给出 UE 母材质实例要消费的
PBR 起始参数：sRGB 基础色、粗糙度、金属度、世界对齐
triplanar 平铺尺寸（米）、法线强度、做旧易感度
（与 `weathering.py` 顶点色契约对接）；玻璃槽显式绑定透明
材质（IOR 1.52），调色板里没有玻璃这一事实不被掩盖。

规则：

- 13 套预设的全部 43 个语义材质名都在注册表内，无一静默
  回退；未知语义名以 `capability_gap` 具名降级 + 中性回退
  参数绑定，不静默替换。
- StyleDNA `material_roughness` 覆盖注册表粗糙度，绑定
  `source` 明示 `style_roughness_override`。
- 参数越界（粗糙度/金属度不在 [0,1]、平铺尺寸 ≤0、颜色非
  #RRGGBB、不透明材质声称折射、透明材质无 IOR）逐名拒绝，
  不钳制。
- 调色板墙本身是玻璃（high_tech `glass_curtain`）时墙槽
  保持透明并具名，不悄悄改不透明。
- 未知 style_id 报错，不静默回退 plain。

纲领 WP-9 的三套示范 kit 已可由 `demo_kits()` 导出为 JSON
（新中式 `neo_chinese`、地中海 `mediterranean_villa`、现代
极简即 `plain` 基准，具名如此、无独立传统）。

## 诚实边界

- 参数是按材质类别选的**起始值**，不是实测 albedo/粗糙度，
  更不是渲染结果；UE `Content/` 材质资产尚不存在、
  `Parti.uplugin` 的 `CanContainContent` 仍为 false，未在
  Lumen 下看过。WP-9 验收（UE 5.8 零调参即有真实砖石/木材/
  混凝土质感 + 透明反光玻璃）仍待真机轮次。
- `external_asset_hint` 只有 Megascans/Fab 检索关键词；
  `external_asset_path` 在 v0 恒为 `None`——编造用户资产库里
  不存在的路径是假成功。一键映射教程待真机资产包轮次。
- 借鉴：世界对齐 triplanar（生成几何无逐栋 UV 作者步骤的
  标准 ArchViz 做法，采纳为映射契约；`uv.py` 参考派生保留
  给导出路径）、母材质实例参数模式（沿 `weathering.py`）。
  拒绝：盲写二进制 `.uasset` 冒充验收、把手调色表说成实测。

## 增量 120：绑定进场景载荷、UE 消费声明参数（2026-12-28）

此前 UE 编译器按语义名子串猜颜色/粗糙度（`SemanticMaterialProps`
启发式），Python kit 契约从未被消费。本轮：

- 三条编译路径（form/typology/masterplan）的
  `HybridCompiledScene.tectonic_kits` 携带每 style 的绑定 +
  `ue_mid_application` 回执；未知 style_id 无 kit 条目并具名
  `capability_gap`，不静默换 plain。
- 回执分列 **requested**（Color 线性 RGB，由 sRGB 起始色在
  Python 一次换算；Roughness；Metallic）与
  **pending_master_material_params**（triplanar_tile_m /
  normal_strength / weathering_susceptibility，透明材质另加
  ior / opacity——kit 契约无 opacity 值，不发明）。
  requested 不是 applied：父材质未暴露的参数在 UE 里
  `SetScalarParameterValue` 静默 no-op，BasicShapeMaterial 是否
  暴露 Roughness/Metallic 只能真机判定。
- UE 解析器读 `tectonic_kits` 进 `FPartiTectonicBinding`；
  编译器逐槽优先 DataAsset 覆盖、其次 kit 绑定、最后语义
  启发式，三种来源逐槽进编译回执 Warnings 并附 pending
  参数清单；多 style 场景只用第一套 palette/kit 的既有
  限制由静默改具名。kit 玻璃不请求发明的 opacity。
- 边界：C++ 未在此编译、未进真机；`.uasset` 母材质、
  `CanContainContent`、Lumen 观感仍待 Navi UE 5.8.4 机器
  验收，WP-9 验收标准未达成、不冒充。

## 增量 140：母材质参数契约与暴露检查（2026-12-29）

`.uasset` 本体只能在真机上制作与判定（盲写二进制资产在增量 78
已拒绝）。本轮把可独立落地的契约面补齐，使真机制作成为照单
施工、验收成为机检：

- `MASTER_MATERIAL_PARAM_CONTRACT`：不透明/透明母材质必须暴露
  的 8 个参数（Color 向量；Roughness/Metallic/TriplanarTileM/
  NormalStrength/WeatheringSusceptibility 标量；IOR/Opacity
  仅透明），逐项注明类型、kit 值来源与适用范围。Opacity 是
  唯一无 kit 值的参数，契约明说其值由母材质作者默认值承担、
  不发明。
- `ue_mid_application` 每槽新增 `master_material_values`：
  此前 pending 的参数现在带值随场景载荷旅行（玻璃槽
  Opacity 显式 `null`，缺席不冒充有值）。
- `validate_master_material_manifest(declared)`：对候选父
  材质实际暴露的参数清单机检，缺失/类型不符/畸形条目逐名
  列出，多余参数单列不算错；`ready_for_kit_values` 只证
  参数存在且类型对，不证材质图真的使用它们、更不证 Lumen
  观感。
- UE 侧：解析器读 `master_material_values`（旧后端缺席具名，
  不填默认值）；编译器设置参数前先用
  `GetScalarParameterValue`/`GetVectorParameterValue` 问父
  材质是否暴露该参数，只设暴露的，缺失参数逐槽进编译回执
  具名——`Set*ParameterValue` 对未暴露参数的静默 no-op
  至此在回执里出声。kit 玻璃仍不请求发明的 opacity。
- 边界：C++ 未在此编译、未进真机；母材质 `.uasset` 制作、
  `CanContainContent`、Lumen 观感仍待 Navi UE 5.8.4 机器，
  WP-9 验收标准未达成、不冒充。真机轮次照契约建母材质后，
  把其参数清单喂 `validate_master_material_manifest` 即可
  机检是否齐套。

## 增量 144：母材质清单按 variant 机检与成对校验（2026-12-29）

增量 140 的契约明说不透明母材质无需暴露 IOR/Opacity，但其
校验器要求全部 8 个参数——照契约做对的不透明母材质永远判
不了 ready。本轮把校验口径与契约对齐：

- `validate_master_material_manifest(declared, variant=...)`：
  `opaque` 只要求 `required_for="all"` 的 6 个参数；
  `transparent` 要求全部 8 个；默认 `both` 保持增量 140
  行为（一张材质对全契约）。未知 variant 具名抛错不猜。
- 不透明材质上多暴露的 IOR/Opacity 进
  `present_but_not_required_for_variant`（带声明类型与契约
  类型对照），不静默丢弃、也不阻塞 ready——kit 不驱动它们，
  类型对错不冒充 kit 的问题。
- `validate_master_material_pair(opaque, transparent)`：
  WP-9 真机制作产出的是不透明+透明一对母材质，成对机检、
  缺哪张具名哪张（`incomplete_variants`），不平均、不互
  相掩盖；某侧清单未提供具名 `missing_manifest`，不按空
  清单蒙混。玻璃槽不能静默回退到不透明母材质。
- 边界不变：ready 只证参数暴露齐套且类型对，不证材质图
  真的使用它们、不证 Lumen 观感；`.uasset` 制作与判定仍
  待 Navi UE 5.8.4 真机，WP-9 验收标准未达成、不冒充。

## 增量 153：编译器优先加载插件母材质 + 真机清单第 6 项（2026-12-29）

- `PartiHybridCompiler.cpp` 先加载
  `/Parti/Materials/M_Parti_ArchPBR`（不透明）与
  `/Parti/Materials/M_Parti_ArchGlass`（透明），缺失才回退引擎
  `BasicShapeMaterial` / `M_SimpleTranslucent`；回执新增
  `WP-9 parent materials:` 一行具名实际父材质与回退原因，
  双向都不静默。逐槽参数暴露询问（增量 140）不变，母材质缺
  契约参数仍逐槽具名。
- `docs/ue-acceptance-checklist.md` 补第 6 项 WP-9 母材质制作
  与验收：资产路径与代码加载路径逐字一致、参数表与
  `MASTER_MATERIAL_PARAM_CONTRACT` 逐行一致（测试钉死）、
  `validate_master_material_pair` 机检、回执核对、Lumen 观感
  单独判定——机检 ready 不替代观感判定。资产落盘后才改
  `CanContainContent` 为 `true`。
- 边界不变：两个 `.uasset` 尚不存在，C++ 未进 UE 编译；
  `.uasset` 制作、材质图接通与 Lumen 观感仍待 Navi UE 5.8.4
  真机，WP-9 验收标准未达成、不冒充。真跑待 key。

## 增量 154：外部资产映射契约（Megascans/Fab，2026-12-29）

增量 78 把 `external_asset_hint` 留作检索关键词、
`external_asset_path` 恒为 `None`，一键映射教程待真机资产包
轮次。路径在用户自己的 UE 工程里，Python 仍不编造；本轮落地
教程中可机检的一半：

- `external_asset_mapping_plan()`：三套示范 kit 逐槽映射工作表
  （15 行：style/槽/语义/检索 hint/透明与否/所需父材质
  variant），路径恒 `None`、状态恒 `unmapped_named`，直到
  用户声明自有库中的真实路径。未知 style_id 报错，不静默
  换 plain。
- `validate_external_asset_mapping(declared)`：校验用户声明的
  语义→UE 资产路径映射。必需语义未映射、未知语义、畸形路径
  （非 UE 对象路径形状，如文件系统路径/含空格）逐名列出；
  同一路径同时服务透明与不透明语义具名 variant 冲突并阻塞
  ready（玻璃不能悄悄兼作墙）；同 variant 共用路径单列
  reuse；超出必需集的已知语义单列不算错。
- 边界不变：ready 只证每个必需语义声明了形状合法的 UE 资产
  路径且无 variant 冲突，不证资产在用户工程中存在、已授权
  使用或 Lumen 下观感正确；真实映射与判定仍待 Navi UE
  5.8.4 真机与自有资产库，WP-9 验收标准未达成、不冒充。
  真跑待 key。

## 增量 156：外部资产映射消费进载荷（2026-12-29）

增量 154 只机检声明映射，路径从未进 binding——机检 ready 后
UE 仍无路径可加载。本轮补消费一半：

- `external_asset_application_receipt(kit, declared)`：按 kit
  自身绑定语义应用声明路径；未知语义、畸形路径、透明/不透明
  variant 冲突逐名且**不应用**，未映射槽保留 kit 起始参数并
  逐槽 `kit_starting_parameters_named_fallback` + capability_gap
  出声；已应用槽标 `external_asset_declared_unverified`。
- `tectonic_kits_for_dnas/style_ids(..., external_asset_mapping=)`
  把已应用路径写进 binding 与 `ue_mid_application` 槽随场景
  载荷旅行；不传映射时载荷与此前逐字一致，不暗示已映射。
- UE 接线：`FPartiTectonicBinding.ExternalAssetPath`、解析器读
  `external_asset_path`、编译器逐槽 `LoadObject` 加载声明
  材质，加载成功回执具名、失败具名回退 kit 起始参数（不静默
  替换）；加载成功不落入语义启发式分支。
- 边界不变：已应用只证用户声明了形状合法路径，不证资产存在、
  已授权、能加载为材质或 Lumen 观感；C++ 未进 UE 编译，
  真实映射与观感仍待 Navi UE 5.8.4 真机与自有库（清单第 7
  项）。真跑待 key。

## 增量 157：外部资产映射接通编译路径与端点（2026-12-29）

增量 156 的消费只在 `tectonic_kits_for_dnas` 内部，没有任何
编译路径或端点接受映射——用户声明无从进入载荷。本轮补入口：

- 三条编译路径 `compile_typology_hybrid` /
  `compile_masterplan_hybrid` / `compile_form_recipe_hybrid`
  新增可选 `external_asset_mapping`（语义 -> UE 资产路径），
  总图一份映射适用于场景内全部 kit（逐风格映射不声称）；
  不传（None）载荷与此前逐字一致。
- server 三端点 `/v1/compile`、`/v1/masterplan`、
  `/v1/form/compile` 接受同名字段：缺席即未声明；显式空
  对象是已声明空映射（逐槽具名回退，不静默当默认）；非
  对象、非字符串键/值在请求边界具名拒绝不强转；对象内
  未知/畸形语义不整单拒绝，由应用回执逐槽具名（增量 156
  口径）。
- 边界不变：入口接通不证资产存在/授权/Lumen 观感，UE 面板
  填写映射的 UI 未做，真实映射仍待 Navi UE 5.8.4 真机与
  自有库（清单第 7 项）。真跑待 key。

## 增量 158：UE 面板外部资产映射填写（2026-12-29）

增量 157 接通端点后，编辑器里仍无处填写映射。本轮补面板入口：

- 文本格式契约 `parse_external_asset_mapping_text`：每行一条
  `semantic = /Game/...`，空行与 `#` 注释跳过并计数；空文本
  为未声明（不发字段、载荷不变，与 157 显式空对象区分）；
  任一畸形行、重复语义或畸形路径使整份文本 `invalid_named`
  并逐行列明全部问题——面板具名拒绝发送，不静默丢坏行拿
  部分映射编译。未知语义不在文本层拒绝，透传由应用回执
  逐槽具名（156 口径）。`external_asset_mapping_text_template`
  给出注释版工作表（路径留空不编造，本身解析为未声明）。
- C++ 镜像 `PartiExternalAssetMappingText.h` 无 UE 依赖，
  宿主机编译并与 Python 契约差分测试逐步一致（状态/映射/
  逐行错误/跳过计数）；面板多行文本框发送前预校验、Actor
  `ExternalAssetMappingText` 属性、后端客户端把解析结果附到
  `/v1/compile`、`/v1/masterplan`、`/v1/form/compile` 三请求。
- 边界不变：解析只证文本形状合法，不证资产存在/授权/Lumen
  观感；Slate/HTTP 接线 C++ 未进 UE 编译，面板手感与真实
  映射待 Navi UE 5.8.4 真机与自有库（清单第 7 项）；
  design-from-brief 端点暂不接受映射，面板文案明示未接入。
  真跑待 key。

## 增量 159：design-from-brief 接映射 + 修 158 错位（2026-12-29）

增量 158 面板明示 design-from-brief 未接入——AI 建筑师主路径
即使用户声明了映射也静默用 kit 起始参数。本轮补齐并修 bug：

- `DesignBrief.external_asset_mapping` 透传到单体/总图两条
  编译路径；快照携带映射（深拷贝），rollback 重导同一材质
  载荷不静默丢映射；候选选定经 `replace(brief)` 同样携带。
  `/v1/design`、`/v1/design/candidates` 接受同名字段，边界
  校验与 157 三端点同口径（畸形具名 422、缺席不变）。
- UE：面板 design 按钮发送前同法预校验并赋值 Actor，
  `RequestDesignFromPrompt` 附带映射、畸形具名不发送，
  面板文案更新为含 design-from-brief。
- 修 158 真 bug：总图请求的映射附带代码错位进
  `RequestCameraPlan`（该函数无 `Mapping` 变量，进 UE 编译
  会报错），而 `RequestMasterplan` 解析后从未附带、静默丢
  映射。158 的源码计数测试只数次数未钉位置故未抓到；本轮
  测试改为逐函数钉字段位置（总图/design 含、相机计划不含）。
- 边界不变：C++ 未进 UE 编译、真实映射/授权/Lumen 待 Navi
  真机与自有库（清单第 7 项），真跑待 key。

## 增量 160：critique/apply 接映射 + comparison 具名（2026-12-29）

159 的两项具名残留收口：

- `/v1/critique/apply` 接受 `external_asset_mapping` 并经
  `DesignBrief` 透传——审查提案重设计不再静默回到 kit
  起始参数；畸形同口径具名 422、缺席不变。UE 面板尚无
  critique/apply 客户端（只有 /v1/critique 审查），面板
  附带待该入口存在时同法接，不假装已接。
- 候选 comparison 新增 `external_asset_mapping` 回执：
  未选定时 `declared_not_applied_awaiting_selection`
  （候选是 plan 级评估、映射非区分项、未建任何东西，
  明说未应用）、选定后 `declared_applied_on_selection`
  且决策记录里的 comparison 同步更新不留旧状态；缺席
  `not_declared` 与空映射 `declared_empty_*` 分列。
- 边界不变：回执只证声明的去向，资产存在/授权/Lumen
  待 Navi 真机与自有库（清单第 7 项），真跑待 key。

## 增量 161：sculpt 重编译接映射（2026-12-29）

审计发现真缺口：带映射编译的场景在视口第一次拖拽后，
`/v1/form/sculpt` 重编译不带映射、外部资产路径静默消失
回到 kit 起始参数，且端点拒绝 `external_asset_mapping`
字段、UE 无从发送——156–160 接通的入口在 WP-6 拖拽
换场景这一步断链。

- `sculpt_and_compile(..., external_asset_mapping=None)`
  透传 form 编译器；`/v1/form/sculpt` 接受同名字段，
  畸形在请求边界具名拒绝（批次被拒也先验映射）、缺席
  载荷不变。
- UE：`RequestFormSculpt` 新增映射文本参数（同 158
  口径预校验、畸形具名不发送、空文本不发字段），Actor
  单次 `SculptFormNode` 与 live `SculptFormNodeLive`
  两条路径都传 `ExternalAssetMappingText`；测试逐函数
  钉位置（159 教训）。
- 边界不变：C++ 未进 UE 编译、真实映射/授权/Lumen 待
  Navi 真机与自有库（清单第 7 项），真跑待 key。

## 增量 163：CLI 映射文件入口（2026-12-29）

审计发现剩余入口缺口：面板（158）与全部场景端点
（157/159/160/161）都接受声明映射，唯独 CLI 的
`--masterplan` 与 `--typology --hybrid` 编译无处声明——
编辑器里填的映射无法在终端复现。本轮补齐：

- `--external-asset-mapping PATH` 读面板同格式文本文件
  （每行 `semantic = /Game/...`），复用
  `parse_external_asset_mapping_text` 同一契约：畸形行
  整单 `invalid_named` 逐行具名拒绝、不部分应用；文件
  不可读具名报错；空/纯注释文件为 `absent_empty_text`、
  明说未声明映射照常编译，不冒充已应用。
- 映射只适用于场景编译：给无场景模式（普通示例、
  无 `--hybrid/--style` 的 typology、serve/eval/demo 等
  先行分支）时具名拒绝并退出，不静默忽略用户声明。
- 编译后逐 kit 打印应用回执：状态、已应用路径（声明
  未验证）、未知语义未应用、未映射槽位具名回退 kit
  起始参数。
- 边界不变：已应用只证声明进入载荷，资产存在/授权/
  Lumen 待 Navi 真机与自有库（清单第 7 项），真跑待 key。

## 增量 173：declared_only 后缀（2026-12-30）

Mlin 2026-12-29 审核建议：映射「已应用」只是用户声明，
资产存在/授权/加载/Lumen 观感均未验证，字段名须带
`declared_only` 后缀防误读。本轮改名：回执字段
`applied_paths` → `applied_paths_declared_only`（回执
schema `parti-external-asset-application-v1` → `v2`）、
候选选定状态 `declared_applied_on_selection` →
`declared_applied_on_selection_declared_only`（空映射同法）、
零槽位状态 `no_external_applied_named_fallback` →
`no_external_path_declared_named_fallback`；CLI 打印与
degradation/not_claimed 文案同步。机检
（`tests/test_declared_only_naming.py`）：回执三状态与
源码字面量中裸 `applied`（无 `declared_only`/`not_applied`）
即红。UE 侧不读该回执字段，无 C++ 改动。边界不变：
改名只防误读，不产生验证；真实映射待 Navi 真机与自有库
（清单第 7 项），真跑待 key。

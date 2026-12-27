# Partial 基因逐设计表达信号盘点（增量 101，2026-12-27）

AI 建筑师推理层候选 n。增量 100 把「咨询后未在 capability_gaps
点名的 partial 焦点基因」记为 `unnamed_no_evidence`：深化了还是
忽略了不可区分，因为基因 `capability` 是基因集的静态分类、不是
逐设计测量。本增量先盘点 87 条 partial 基因里哪些有逐设计可查
的确定性信号，并落地一类：**编译场景发射**。

## 盘点结论

- 87 条 partial 中 **19 条**有场景发射信号：hybrid 编译器为其
  已表达部分发射具名产物——sweep kind（`lattice_screen` /
  `eave_bracket` / `perimeter_gallery` / `diagonal_strut` /
  `panel_joint`）、kit instance tag/role（`window_arched` /
  `window_pointed_arch` / `window_ribbon` /
  `abstracted_chiwen` / `column`）、shell face 的
  `semantic_id` 标记（`:loggia_`）。每条信号在注册表
  （`parti/gene_expression.py: EMISSION_SIGNALS`）里写明 scope：
  发射只证明基因的那一部分在场，基因仍是 partial，
  `gap_note` 点名的缺失部分不变。
- **68 条**无场景信号：其 `parti_fields` 是预设参数或空间/材料
  语义，没有逐设计测量。它们只能靠专用自报通道（LLM 输出新
  字段，需改 schema 与 translate 返回口径）证据深化——单独一
  增量评估，本增量不做。（增量 103 已落地该通道，见
  `docs/gene-deepening-self-report.md`。）nordic_timber 与 art_deco_tower 两站
  partial 全部无信号，如实为 0，不凑。
- 通用通道**故意不算信号**：`cornice` sweep 几乎每种风格都发，
  不能证明 classical `entablature_cornice`；实心 `plinth` 面
  不能证明 southeast `stilt_raised_living`（基因 gap_note 明说
  实心台基不冒充开放柱底）；`accent_light` 实例不能证明
  art_deco `night_lighting_crown`。拿通用产物冒充基因表达正是
  本项目拒绝的假成功。

## 做法

- `inventory_partial_gene_signals()` 逐条分类全部 87 条
  partial（`scene_emission` / `no_scene_signal`）；注册表若
  点名已不存在或已非 partial 的基因，具名拒绝——过期注册表
  不许静默声称信号。
- `partial_gene_expression_receipt(style_id, scene,
  degradations)` 对本设计的 partial 基因逐条出三态分列：
  `emitted`（计数）/ `not_emitted`（有信号但本设计零发射；
  降级里点名该特征的 detail 随附，区分被拒/被抑制与沉默）/
  `no_scene_signal`。无基因集的风格具名不查、不暗示。
- `ArchitectSession.design()` 每次编译后把回执写入
  `decision.partial_gene_expression`、assumptions 一行汇总、
  `design_log`，随快照进入决策记录。

## 逐站盘点（注册表生成，scope 见代码）

### chinese（partial 9：发射信号 4 / 无信号 5）
- `dougong_bracket` — sweep_kind `eave_bracket`
- `facade_bay_detail` — sweep_kind `lattice_screen`
- `corridor_gallery` — sweep_kind `perimeter_gallery`
- `ridge_ornament` — instance_kit_tag `abstracted_chiwen`
- 无场景信号：`axis_courtyard`, `roof_hierarchy`, `roof_curve_eave`, `bay_grid`, `plinth_tripartite`

### kyoto_machiya（partial 8：发射信号 1 / 无信号 7）
- `koshi_lattice` — sweep_kind `lattice_screen`
- 无场景信号：`unagi_nedoko`, `mise_no_ma`, `mushiko_mado`, `toribisashi_eave`, `timber_frame`, `tatami_ken_module`, `wabi_weathering`

### classical（partial 7：发射信号 1 / 无信号 6）
- `arched_openings` — instance_kit_tag `window_arched`
- 无场景信号：`axial_symmetry`, `tripartite_piano_nobile`, `intercolumniation_bay`, `entablature_cornice`, `low_pitch_roof`, `ornament_hierarchy`

### ando_concrete（partial 6：发射信号 1 / 无信号 5）
- `slit_openings_low_wwr` — instance_kit_tag `window_ribbon`
- 无场景信号：`enclosed_courtyard_void`, `pure_geometry_grid`, `flat_roof_slab`, `wall_as_structure`, `zero_ornament_shadow`

### mediterranean_villa（partial 8：发射信号 2 / 无信号 6）
- `loggia_threshold` — face_semantic_contains `:loggia_`
- `arched_openings` — instance_kit_tag `window_arched`
- 无场景信号：`courtyard_core`, `grown_asymmetry`, `low_pitch_terracotta_roof`, `thick_masonry_thermal_mass`, `small_deep_openings`, `restrained_trim_weathering`

### nordic_timber（partial 6：发射信号 0 / 无信号 6）
- 无场景信号：`compact_heat_core`, `low_sun_south_light`, `steep_snow_gable`, `raised_stone_plinth`, `falu_red_weathering_wood`, `restrained_craft_ornament`

### high_tech（partial 7：发射信号 2 / 无信号 5）
- `exposed_trusses_tie_rods` — sweep_kind `diagonal_strut`
- `industrial_kit_of_parts` — sweep_kind `panel_joint`
- 无场景信号：`inside_out_served_servant`, `column_free_flexible_plate`, `public_ground_plane`, `serviced_roof_maintenance`, `honest_materials_maintenance`

### islamic_courtyard（partial 8：发射信号 3 / 无信号 5）
- `iwan_threshold` — face_semantic_contains `:loggia_`
- `pointed_arch_structure` — instance_kit_tag `window_pointed_arch`
- `mashrabiya_screen` — sweep_kind `lattice_screen`
- 无场景信号：`sahn_courtyard_core`, `privacy_gradient`, `thick_masonry_thermal_mass`, `small_street_openings`, `lime_plaster_tile_material`

### gothic_stone（partial 7：发射信号 1 / 无信号 6）
- `pointed_arch_thrust` — instance_kit_tag `window_pointed_arch`
- 无场景信号：`vertical_light_gradient`, `lancet_window_grouping`, `tracery_and_rose_window`, `deep_reveal_wall_pier`, `ashlar_limestone_material`, `carved_ornament_program`

### southeast_asian_tropical（partial 7：发射信号 3 / 无信号 4）
- `veranda_threshold` — sweep_kind `perimeter_gallery`
- `timber_post_frame` — instance_role `column`
- `louvered_operable_openings` — sweep_kind `lattice_screen`
- 无场景信号：`stilt_raised_living`, `cross_ventilation_plan`, `timber_bamboo_weathering`, `carved_panel_density`

### art_deco_tower（partial 7：发射信号 0 / 无信号 7）
- 无场景信号：`zoning_setback_envelope`, `lobby_ritual_sequence`, `steel_frame_masonry_skin`, `narrow_tall_windows`, `streamline_variant`, `stone_metal_palette`, `night_lighting_crown`

### brutalist_monolith（partial 7：发射信号 1 / 无信号 6）
- `repeated_bay_relief_grid` — sweep_kind `panel_joint`
- 无场景信号：`social_housing_public_ground`, `flat_roof_public_terrace`, `horizontal_mass_emphasis`, `beton_brut_honesty`, `weathering_rain_streaks`, `no_ornament_sculptural_mass`

## 博采众长（批判评估）

- 采纳：可观测性工程的「信号注册表 + scope」做法——每个检查
  声明它测什么、不测什么；落为逐基因 scope 而非一个表达分。
- 拒绝：用预设字段非默认值（`preset_gene_report` 已有）冒充
  逐设计表达——那测的是预设不是本设计，LLM 程序根本不设
  StyleDNA。
- 拒绝：把 emitted 折进增量 100 的处置三态或合成表达率总分
  ——发射是预设/类型驱动，记到规划者头上就是假归因。

## 边界

- 发射只证明基因已表达部分在本设计几何里在场，**不证明
  规划者深化了它**（发射由风格预设与类型驱动，LLM 程序不设
  StyleDNA）；`unnamed_no_evidence` 不被发射计数改写，
  测试钉住。
- `not_emitted` 只说零发射（被拒/被抑制/不适用），降级点名
  时随附 detail，未点名时不猜原因。
- 68 条无信号基因的深化仍不可测；专用自报通道（LLM 输出
  新字段）是下一候选，须单独评估 schema 与 translate 口径。
- eval 基准尚未消费本回执（gene_expression 维度仍是静态
  计数），下一小步可接。

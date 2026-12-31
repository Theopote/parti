# UE 真机验收清单（2026-12-26，Navi 真机执行）

> 用途：在装有 Unreal Engine 的真机上，逐项验收 Parti UE 插件当前
> 声称的能力。每项写清操作步骤、通过判据、证据留存方式、失败时
> 记录什么。**判据不满足就记「未通过/缺口」，不要用相近功能的成功
> 替代**（例如用 Hybrid 场景生成成功替代 CompiledGeometry 导入，
> 或用预览壳烘焙成功声称整栋建筑已烘焙）。
>
> 本清单按 2026-12-25 仓库现状编写。两处已知边界先说清，验收时
> 按此判读，不要当成意外：
>
> 1. **Nanite 烘焙范围是预览壳 + 原生 ISM 组**：面板按钮
>    `Bake Native Nanite StaticMesh`（中文界面
>    `烘焙为原生 Nanite 静态网格 (可卸插件)`）取
>    `APartiBuildingActor::ShellMeshComponent` 的 DynamicMesh
>    烘为原生 Nanite StaticMesh，并把 Kit ISM 组复制为原生 ISM
>    （`ue-plugin/Parti/Source/PartiEditor/Private/UI/SPartiArchitectPanel.cpp`
>    的 `OnBakeNaniteClicked`，2026-12-27 verdict 第 1 项真机烘焙
>    成功）。灯光、独立玻璃网格不在烘焙范围内；烘焙成功不等于
>    拔插件重开已验（verdict 第 2 项截图仍待补）。
> 2. **CompiledGeometry 四例尚无 UE 导入入口**：截至本清单编写时，
>    `ue-plugin/` 源码里没有读取 `examples/compiled/*.json` 的
>    入口（UE 侧消费的是 Hybrid 场景，见
>    `PartiHybridParser`）。第 4 项若在真机构建里仍找不到导入
>    入口，结论就是「未通过：缺口」，把缺口记下来即可，这正是
>    本项要照出的事实；不要改走 Hybrid 生成再报通过。

## 验收前记录（四项共用）

先建证据目录（本地留存，不必提交二进制/截图进仓）：

```text
acceptance-evidence/2026-12-26/
  00-environment.txt      环境与版本记录
  01-build.log            构建完整日志
  02-plugin-load.png      插件加载截图
  02-output-log.txt       编辑器 Output Log 导出
  03-nanite-bake.png      烘焙资产与关卡截图
  03-uninstall-reopen.png 卸载插件后重开截图
  04-compiled-geometry.md 四例对账表（或缺口记录）
  05-live-drag.md         WP-6 live 拖拽状态行原文与录屏/截图
  06-master-materials.md  WP-9 母材质参数清单机检结果与 Lumen 截图
  07-external-asset-mapping.md WP-9 外部资产映射机检与逐路径核对
  08-critique-apply.md    critique 提案呈现与逐条确认应用状态行原文
  09-ui-v3-panel-state.md UI v3 三页/设置页、面板状态枚举、token 与后端选项状态行原文
  10-session-save-restore.md 会话保存/恢复状态行、409 原文与替换确认
  verdict.md              结论汇总（模板见文末）
```

`00-environment.txt` 至少记录：

- 日期、机器、Windows 版本；
- UE 实际版本（编辑器标题栏/About 里看到的原文，不要按 README
  声称的 5.8 预填；与声称不一致本身就是一条记录）；
- Parti 仓库提交：`git rev-parse HEAD` 与远程
  `git ls-remote https://github.com/Theopote/parti.git HEAD`
  两者原文；
- Python 版本与后端启动命令（第 3 项需要
  `python -m parti --serve 18765`，绑定 127.0.0.1:18765）；
- 测试基线：`python -m unittest discover -s tests` 的结果行
  （通过数/失败数原文）。测试不全过时照常验收，但结论里注明。

---

## 1. 构建日志（self-hosted / 本地构建成功记录）

**操作步骤**

1. 在仓库根目录运行同步脚本（路径按真机实际改）：
   ```powershell
   python scripts/sync_ue_plugin.py `
     --ue "C:\Program Files\Epic Games\UE_5.8" `
     --project "<你的 UE 项目目录>"
   ```
   脚本内部执行
   `RunUAT.bat BuildPlugin -Plugin=ue-plugin\Parti\Parti.uplugin
   -Package=Saved\PartiPluginBuild -TargetPlatforms=Win64 -Rocket`，
   成功后把产物同步到项目 `Plugins\Parti` 并把 `Installed` 置
   `true`、在 `.uproject` 中启用 `GeometryScripting` 与 `Parti`。
   **注意**：脚本同步时会先删除项目里已有的 `Plugins\Parti`
   目录；里面若有手工改动，先备份再跑。
   若走 self-hosted CI 构建，同样留存该次运行的完整日志与
   产物清单，判据相同。
2. 把控制台完整输出存为 `01-build.log`（不要只截最后几行）。
3. 记录退出码（PowerShell 里紧接着运行 `$LASTEXITCODE`）。

**通过判据**（全部满足才算通过）

- 退出码为 0，日志中 RunUAT 明确报告 BuildPlugin 成功；
- `Saved\PartiPluginBuild`（及项目 `Plugins\Parti`）下存在
  `PartiCore` 与 `PartiEditor` 两个模块的 Win64 二进制
  （`.dll`），且时间戳是本次构建的，不是旧产物；
- 日志中的 warning 逐条列入 `verdict.md`（warning 不自动判
  失败，但不许隐瞒；与 Parti 源码相关的 warning 要点名文件）。

**证据留存**：`01-build.log` 全文 + 产物目录清单
（`Get-ChildItem -Recurse Plugins\Parti\Binaries` 输出附进
`00-environment.txt` 或单独文件）。

**失败时记录**：退出码、日志里第一条 error 的原文（含文件/行号）、
是编译错误还是 RunUAT/环境错误（找不到 RunUAT、工具链缺失等
脚本以退出码 2 报告 `RunUAT.bat not found`）、UE 版本原文。
不要只写「构建失败」。

---

## 2. UE 插件加载（版本、加载截图/日志）

**操作步骤**

1. 用第 1 项同步后的项目打开 UE 编辑器；若弹出缺失模块/重建
   提示，先截图再选择，不要直接点掉。
2. 打开 `Edit -> Plugins`，搜索 Parti，确认插件条目：
   FriendlyName `Parti Architect`、VersionName `0.2.0`
   （以 `ue-plugin/Parti/Parti.uplugin` 为准；真机显示不同
   即记录差异）、已启用；同时确认依赖插件
   `GeometryScripting` 已启用。
3. 打开 `Window -> Parti Architect Studio`，确认面板出现。
4. 打开 Output Log，搜索 `LogPartiCore`，应能看到
   `PartiCore module started (Hybrid Thin Compiler v2).`。

**通过判据**

- 编辑器无缺失模块弹窗地打开（或弹窗内容已记录且与 Parti
  无关）；
- Plugins 窗口中 Parti 版本与 `Parti.uplugin` 一致、已启用，
  `GeometryScripting` 已启用；
- `Parti Architect Studio` 面板可打开；
- Output Log 中有 `LogPartiCore` 启动行，且无 Parti 相关的
  Error 行（有则逐条抄录，不自动判失败、但要进结论）。

**证据留存**：`02-plugin-load.png`（Plugins 窗口 Parti 条目 +
面板同框或分开两张）、`02-output-log.txt`（Output Log 导出，
至少含 `LogPartiCore` 相关行及全部 Error 行）。

**失败时记录**：弹窗原文截图、Output Log 里第一条 Parti 相关
Error 原文、编辑器日志文件路径（项目 `Saved\Logs\*.log`）并
把该文件一并留存、插件在 Plugins 窗口中的实际显示状态。

---

## 3. Nanite 烘焙与卸载验证

**操作步骤**

1. 启动后端 `python -m parti --serve 18765`，在面板里生成一栋
   预览建筑（任意 Brief；记录所用 Brief 原文），确认视口里有
   预览壳。没有预览时点烘焙，面板应提示
   `No generated Parti preview mesh found to bake.`——这条
   也可以顺手验一下并记录。
2. 点击 `Bake Native Nanite StaticMesh`（中文界面
   `烘焙为原生 Nanite 静态网格 (可卸插件)`）。
   面板状态应变为
   `Baked native Nanite StaticMesh -> /Game/PartiGenerated/SM_Parti_<时间戳>`，
   关卡中出现名为 `PartiBaked_<时间戳>` 的 StaticMeshActor。
3. 在 Content Browser 打开
   `/Game/PartiGenerated/SM_Parti_<时间戳>`，在 StaticMesh
   编辑器里确认 Nanite 已启用（Nanite 设置区显示启用状态，
   不是只看资产存在）；顺手记录三角面数显示值。
4. 保存关卡与资产，关闭编辑器。
5. **卸载验证**：把项目 `Plugins\Parti` 目录移走（改名或移到
   项目外，不要删烘焙资产），并在 `.uproject` 中禁用/移除
   `Parti` 条目（如编辑器因此弹窗，截图记录原文）；重新打开
   项目与刚才保存的关卡，确认 `PartiBaked_<时间戳>` 仍正常
   渲染、无缺失资产/缺失类报错。验完把插件目录移回、恢复
   `.uproject`。

**通过判据**

- 烘焙状态行与资产路径如上，资产存在且 Nanite 确认启用；
- 烘焙出的 Actor 在关卡中可见，位置与预览壳一致（截图对照）；
- 卸载插件重开后，烘焙 Actor 仍渲染、关卡无 Parti 相关的
  缺失报错。
- **范围判读**：通过只证明「预览壳 → 原生 Nanite 资产 →
  卸载后完好」这一条链。扫掠/ISM/灯光/玻璃未进烘焙资产，
  若验收期望是整栋建筑，结论应写「部分通过（仅预览壳）」
  并点名未烘焙部分，不要写整栋通过。

**证据留存**：`03-nanite-bake.png`（资产 Nanite 启用状态 +
关卡中烘焙 Actor）、`03-uninstall-reopen.png`（卸载后重开的
关卡画面）、所用 Brief 与资产路径记入 `verdict.md`。

**失败时记录**：面板状态行原文（失败时为
`Bake failed for <路径> (check Output Log).`）、Output Log
中对应 Error 原文、资产是否生成了一半（存在但 Nanite 未启用
也要如实记）、卸载重开时的弹窗/报错原文截图。

---

## 4. CompiledGeometry 消费（金标准四例导入、面数/面积对账、降级呈现）

金标准语料在 `examples/compiled/`，基准数以同目录
`manifest.json` 为准（下表为 2026-12-25 编写时数值；验收前
先核对 manifest，若已更新以下表为准重新对账，并在结论里注明
所用 manifest 的提交）。

| 例 | 文件 | 面数 face_count | 三角面数 | 总面积 m² | 降级数 | sha256 前 12 位 |
|---|---|---:|---:|---:|---:|---|
| cafe | `cafe.json` | 366 | 732 | 1115.354 | 2 | `a57e06cccdf5` |
| house | `house.json` | 414 | 828 | 1116.592562 | 2 | `0d170b68ad4d` |
| office | `office.json` | 360 | 720 | 1172.810434 | 3 | `2df310c50f16` |
| office2 | `office2.json` | 1098 | 2196 | 2010.712405 | 10 | `20b887f79597` |

**操作步骤**

1. 先确认真机构建的插件里是否存在 CompiledGeometry JSON
   导入入口（面板按钮/菜单/命令）。如文首所述，2026-12-25
   仓库源码里没有；若真机构建同样没有，本项直接记
   「未通过：UE 侧无 CompiledGeometry 导入入口」，附面板
   截图证明找过的位置，**不要**用 Hybrid 生成替代，验收
   到此为止。
2. 若入口存在（本地更新的构建），逐例导入上表四个文件，
   每例记录：UE 侧报告的面数/三角面数、总面积、包围盒、
   降级条目逐项文本（与 JSON 里 `degradations` 数组原文
   对照，条数须与上表降级数一致）。
3. 导入前先核对文件 sha256 与 manifest 一致，避免拿错文件
   对账（PowerShell `Get-FileHash`）。

**通过判据**（有导入入口时）

- 四例全部导入成功，无一例被静默跳过或部分导入未报告；
- 每例面数/三角面数与上表完全一致，总面积误差在浮点显示
  精度内（建议容差 0.01 m²，超差逐例记录实际值）；
- 每例降级逐项呈现在 UE 侧（面板/日志均可，但必须能看到
  每一项文本，不只是总数），条数与上表一致；
- 朝向/绕序目视正确：外墙法线朝外、无整栋镜像（对照
  `docs/compiled-geometry.md` 中 frame
  `ue_cm:x_east,y_south,z_up` 与绕序的 S0 待验说明；镜像或
  内外翻转即记未通过并截图）。

**证据留存**：`04-compiled-geometry.md` 四例对账表（基准值
vs UE 实测值 vs 差值）、每例降级呈现截图或日志摘录；无入口
时留面板截图与缺口记录。

**失败时记录**：缺口本身（无入口）或第一例失败的报错原文、
哪一例、面数/面积实际值、降级是少报还是未呈现。不要只写
「导入有问题」。

## 5. WP-6 live 拖拽（增量 151 接线，2026-12-29 补入本清单）

> 背景：增量 148–150 的节流/场景门/组合管线 C++ 镜像已在宿主机
> 编译并与 Python 契约差分一致，增量 151 把管线接进 EdMode
> （MouseMove offer 绝对 delta、100 ms 节流、due 只发送不换
> 场景、响应 Complete 后仅 swap_scene 才换场景、松手 Finish
> 尾沿+具名 correction、Esc Cancel 发单笔 applied 口径
> inverse、撤销按 drag 合并）。**整段 C++ 未进 UE 编译**，本项
> 就是照出它在真机上是否编译、是否跟手、状态行是否如实。
> ghost 盒只是被拖节点盒，不冒充重编译场景；拖拽中场景更新
> 只能来自 applied 响应换场景，不要用 ghost 跟手替代 live
> 换场景判通过。

**操作步骤**

1. 后端 `python -m parti --serve 18765`，面板生成一栋建筑，
   选中 Parti Actor，进入 sculpt EdMode（锚点应可见：锁定红、
   void 品红、实体青；拾取半径 14 px 屏幕空间，正交视图保留
   显式 60 cm 并具名）。
2. 按住一个面手柄（如 east）缓慢拖约 1 m 再松手。按下时状态行
   应含 `ghost box + live recompile every 100 ms`；拖拽中状态
   行含 `live pipeline offered` 与当前 delta；松手后应出现
   `finished drained: applied ... (final position reached)`，
   或先 `finished, awaiting backend responses` 后排空。记录
   拖拽中场景是否在松手前就已更新（live 换场景）、有无明显
   卡顿/跳变、最终体块位置与 ghost 是否一致。
3. 再拖一次，中途按 Esc。状态行应含 `cancelled; restoring
   swapped total via inverse`（已换过场景时）或 `nothing
   swapped, nothing owed`（未换过时）；等 2 秒确认体块回到
   拖拽前位置，不残留半截增量。
4. 快速连拖：松手后立刻再按下同一手柄。若上一拖拽未排空，
   应具名拒绝（状态行含 `previous live drag` 与 still 字样），
   不是静默吞掉或双发；排空后应可正常再拖。
5. 撤销粒度：一次完整拖拽（松手排空）后按一次 Ctrl+Z，应一
   步回到拖拽前（同 drag 撤销合并），不是逐增量回退；再
   Ctrl+Y 一步回终态。
6. 拖到 would-collapse（面拖使任一维 <0.3 m）：状态行/回执应
   具名，不静默钳制、不把反转盒当正常场景换上。

**通过判据**

- 插件在真机 UE 编译通过（第 1 项日志含 EdMode 新代码，无
  Parti 相关 error）；
- 拖拽中（松手前）场景至少更新一次且最终位置与 ghost 一致，
  松手状态行 applied 总量与手最终 delta 一致（lost 非零时
  必须具名 `final position NOT reached`，出现即记部分通过
  并抄原文，不许改判通过）；
- Esc 后回到拖拽前位置；未排空再按下具名拒绝；一次 Ctrl+Z
  回拖拽前、一次 redo 回终态；
- 全程无静默失败：任何 rejected/failed/correction 都在状态行
  具名（如 `divergence correction submitted`），出现 correction
  本身不判失败、未具名才判失败。

**证据留存**：`05-live-drag.md`（每步状态行原文、拖拽距离、
是否松手前更新、撤销步数）+ 一段录屏或拖拽中/松手后/Esc 后
三张截图。

**失败时记录**：编译 error 原文（含文件/行号）、状态行原文、
卡在第几步、场景与 ghost 的偏差量、后端是否收到请求（后端
日志）。不要只写「拖不动」。


## 6. WP-9 母材质 `.uasset` 制作与验收（增量 153，2026-12-29 补入）

> 背景：增量 140 定母材质参数契约、144 按 variant 机检清单，
> 153 起编译器优先加载插件母材质
> `/Parti/Materials/M_Parti_ArchPBR`（不透明）与
> `/Parti/Materials/M_Parti_ArchGlass`（透明玻璃），缺失时回退
> 引擎 `BasicShapeMaterial` / `M_SimpleTranslucent` 并在回执
> 具名（`WP-9 parent materials: ...` 一行）。**两个 `.uasset`
> 尚不存在**，本项就是在真机上把它们做出来并判定；参数暴露
> 齐套不等于材质图真的使用它们，更不等于 Lumen 观感达标，
> 三层分别记，不要用机检 ready 替代观感判定。

参数契约（与 `parti/tectonic_kit.py` 的
`MASTER_MATERIAL_PARAM_CONTRACT` 逐项一致，测试钉死防漂移；
`all` = 两张母材质都要暴露，`transparent` = 仅玻璃母材质）：

| 参数名 | 类型 | required_for | kit 来源字段 |
|---|---|---|---|
| `Color` | vector | all | base_color_srgb（Python 已转线性） |
| `Roughness` | scalar | all | roughness |
| `Metallic` | scalar | all | metallic |
| `TriplanarTileM` | scalar | all | triplanar_tile_m（世界对齐平铺米制） |
| `NormalStrength` | scalar | all | normal_strength |
| `WeatheringSusceptibility` | scalar | all | weathering_susceptibility |
| `IOR` | scalar | transparent | ior（玻璃 1.52） |
| `Opacity` | scalar | transparent | 无 kit 值，母材质作者默认值站岗，不发明 |

**操作步骤**

1. 在插件 `Content/Materials/` 下新建两张材质，命名与路径必须
   与代码加载路径逐字一致：`M_Parti_ArchPBR`、
   `M_Parti_ArchGlass`（即 `/Parti/Materials/M_Parti_ArchPBR`、
   `/Parti/Materials/M_Parti_ArchGlass`）。资产落盘后把
   `Parti.uplugin` 的 `CanContainContent` 改为 `true`（资产不
   存在时不要先改）。
2. `M_Parti_ArchPBR`：暴露上表 6 个 `all` 参数并真实接进材质
   图——`Color`→Base Color、`Roughness`/`Metallic` 直连、
   `TriplanarTileM` 驱动世界对齐 triplanar 平铺（程序化微纹理
   或贴图均可，零外部贴图版权风险优先）、`NormalStrength`
   缩放法线细节、`WeatheringSusceptibility` 缩放顶点色做旧
   （weathering 契约）。参数建了但没接图 = 未通过，逐个记。
3. `M_Parti_ArchGlass`：暴露全部 8 个参数，Blend Mode 半透明、
   `IOR` 接折射、`Opacity` 接不透明度（默认值由作者定并记录，
   kit 不给值）、菲涅尔反射。玻璃槽不能静默回退不透明母材质。
4. 机检清单：把两张材质实际暴露的参数名/类型抄成清单，跑
   `validate_master_material_pair(opaque, transparent)`
   （`parti.tectonic_kit`），结果须 `ready` 且
   `incomplete_variants` 为空；不 ready 时把缺失/类型不符原文
   记下，不许改清单凑 ready。
5. 重启编辑器、重新生成一栋建筑（建议新中式与现代极简各一
   栋），看编译回执 `WP-9 parent materials:` 一行应报两张
   `/Parti/Materials/...` 而非 engine fallback；逐槽警告里
   missing 参数应为 `none`，非 none 逐槽抄原文。
6. Lumen 默认天光下零手动调参截图：砖石/木材/混凝土质感、
   透明反光玻璃、室内外光影。观感判定写明是主观判定并附图，
   不与机检 ready 混为一谈。

**通过判据**

- 两张 `.uasset` 路径与代码加载路径逐字一致，
  `CanContainContent` 已改 `true` 且插件重开无 content 报错；
- `validate_master_material_pair` 机检 ready（参数齐套且类型
  对），且每个参数在材质图里真实接通（逐个核对，非仅暴露）；
- 生成回执报两张插件母材质、逐槽 missing 为 `none`；任一槽
  回退引擎材质或 missing 非空，记部分通过并抄原文；
- Lumen 截图判定单独记通过/部分通过/未通过并附图；机检
  ready 但观感塑料感仍在 = 本项部分通过，不许改判通过。

**证据留存**：`06-master-materials.md`（两张材质参数清单原文、
机检结果、回执 `WP-9 parent materials:` 行与逐槽警告原文、
Opacity 作者默认值）+ Lumen 截图（两栋）+ 材质图截图。

**失败时记录**：哪张材质、缺哪个参数或哪个参数没接图、机检
原文、回执原文、截图。不要只写「材质不好看」。


## 7. WP-9 外部资产映射（增量 154 契约，2026-12-29 补入本清单）

> 背景：增量 154 备了示范 kit 外部资产映射计划与机检
> （`parti.tectonic_kit` 的 `external_asset_mapping_plan()` /
> `validate_external_asset_mapping(declared)`）：三套示范 kit
> （`neo_chinese` / `mediterranean_villa` / `plain`）逐槽 15 行
> 工作表，每行给 semantic、Megascans/Fab 检索 hint 与所需母材质
> variant（`opaque` / `transparent`），`external_asset_path`
> 恒为 `None`、状态 `unmapped_named`——路径在你的资产库里，
> Python 不编造。机检 `ready`（状态 `mapping_ready_named`）只证
> 每个必需 semantic 都声明了形状合法的 UE 对象路径且无 variant
> 冲突，**不证资产存在、授权可用或 Lumen 下好看**，三层分别记。

必需 semantic 共 13 个（15 行逐槽、去重后）：`aged_timber`、
`blackened_steel`、`charred_cedar_wood`、`dark_timber`、
`glass`、`matte_grey_clay_tile`、`oak`、`render_white`、
`standing_seam_grey`、`terracotta_tile`、`travertine`、
`warm_stucco`、`white_lime_plaster`。其中 `glass` 为透明槽，
其余为不透明槽。

**操作步骤**

1. 跑 `external_asset_mapping_plan()` 打印 15 行工作表，逐行按
   `external_asset_hint` 在自有 Megascans/Fab 库里检索选资产；
   hint 只是检索关键词，选哪件、授权范围由你判定并记录。
2. 把选定资产导入/挂载进 UE 工程，抄下每件的 UE 对象路径
   （形如 `/Game/...`），组 semantic → 路径的 `declared` 字典。
   路径从编辑器资产上抄，不凭记忆拼写。
3. 跑 `validate_external_asset_mapping(declared)`：须
   `mapping_ready_named`，且 `unmapped_required_semantics`、
   `unknown_semantics`、`malformed_paths`、`variant_conflicts`
   四栏全空。不 ready 时把四栏原文记下逐项修，不许删 semantic
   凑 ready；`shared_path_reuse`（同 variant 共用一件）与
   `extra_mapped_semantics_not_required` 单列确认是有意为之，
   尤其透明 `glass` 不得与不透明槽共用同一路径（variant 冲突
   即阻塞，不是警告）。
4. 在编辑器里逐个打开映射路径确认资产真实存在、能加载（机检
   只查路径形状，这一步才是存在性证据）；缺失/重定向失效的
   逐个抄原文。
5. 用映射资产实际生成/替换一栋建筑（建议新中式一栋），Lumen
   默认天光下零手动调参截图；未映射槽仍走 kit 起始参数，
   截图说明里逐槽注明哪些是外部资产、哪些是起始参数，不混标。
6. sculpt 拖拽后映射保持（增量 161 的真机验收步）：在带映射
   的 form 场景上拖拽一个节点换场景——单次松手重编译
   （`SculptFormNode`）与 live 拖拽中换场景
   （`SculptFormNodeLive`）各做一次。拖拽前已是外部资产的槽，
   换场景后仍须是同一外部资产路径，不得静默回退到 kit
   起始参数（增量 161 前 `/v1/form/sculpt` 拒绝
   `external_asset_mapping` 字段、第一次拖拽即丢映射）；面板
   映射文本框留空时拖拽不发该字段、场景按未声明处理，不算
   映射保持通过。两次拖拽各截图并逐槽标注，与第 5 步截图
   对照同一槽。

**通过判据**

- 机检 `mapping_ready_named` 且四栏问题全空，reuse/extra
  已逐项确认有意；
- 13 个必需 semantic 的路径在编辑器里逐个打开存在且可加载；
  任一路径不存在 = 部分通过并抄原文，不许以机检 ready 抵；
- 截图判定单独记通过/部分通过/未通过并附图，逐槽标注外部
  资产与起始参数；机检 ready 但观感不达标 = 部分通过。
- sculpt 单次与 live 两次拖拽换场景后，拖拽前外部资产槽
  仍为同一路径；任一次拖拽后外部槽回退 kit 起始参数 =
  部分通过并抄状态行原文，不许以拖拽前截图抵。

**证据留存**：`07-external-asset-mapping.md`（15 行工作表、sculpt 单次/live 拖拽前后对照截图、
`declared` 字典原文、机检结果全文、逐路径存在性核对记录、
每件资产来源与授权范围）+ Lumen 截图。

**失败时记录**：哪个 semantic、机检四栏原文、sculpt 哪条路径（单次/live）拖拽后哪个槽回退及状态行原文、哪条路径在
编辑器里不存在或加载报错原文、截图。不要只写「资产不好看」。

## 8. critique 提案呈现与逐条确认应用（增量 165 客户端，2026-12-30 补入）

> 背景：增量 165 前审查提案与 `degradation_notes` 在 UE 呈现端
> 被静默丢弃、确认门在编辑器里够不着；165 起面板有
> `Capture & 5-Dim Critique`（中文 `截屏并五维建筑审查`）与
> `Confirm & Apply Next Critique Proposal`（中文
> `确认应用下一条审查提案`）两个按钮，提案逐条呈现、一次点击
> 只确认一条、永不自动应用。**整段 C++ 未进 UE 编译**，本项
> 照出它在真机上是否编译、呈现是否完整、确认门是否守住。
> 诚实边界先说清：后端 `/v1/critique` 现为确定性审计
> （`source=deterministic_audit`），截屏只登记不打开、没有
> 视觉模型看过图；本项通过只证明呈现与确认链，不证明
> LLM 视觉审查质量，更不证明提案的设计判断是对的。

**操作步骤**

1. 后端 `python -m parti --serve 18765`，面板生成一栋建筑并
   截图留底。先在未跑 critique 时点一次
   `Confirm & Apply Next Critique Proposal`：状态行应为
   `No critique proposals pending: run Capture & Critique first; proposals never auto-apply.`
   （中文界面对应中文句），场景不变。
2. 面板 typology 选 `bar`、style 选 `plain`（当前确定性审计
   对此组合出两条提案：`prop_courtyard_upgrade`
   [`change_typology`] 与 `prop_apply_neo_chinese`
   [`switch_style`]；实际条数/内容与此不同就抄原文记录，
   不要改选组合凑数），点 `Capture & 5-Dim Critique`。
   状态区应出现 `Architectural Critique (deterministic_audit):`
   五维逐条、每条提案一行
   `Proposal <id> [<action>] <summary> (requires_confirmation=true; not applied)`、
   以及 `Degradation: ...` 行——含截屏未被检查的具名注记
   （`capture(s) received but NOT inspected` 一类原文）。
   与第 1 步截图对照：**跑完 critique 场景必须原样未变**，
   提案只是呈现。若提案为零，状态行应明说
   `Proposals: none offered by this critique; nothing to confirm-apply.`，
   此时确认链未验到，记部分通过、不要拿零提案冒充通过。
3. 点一次 `Confirm & Apply Next Critique Proposal`：状态行先
   `Confirm-applying critique proposal <id> [<action>] (1/2)...`，
   成功后 `Critique proposal <id> [<action>] confirm-applied; scene updated.`
   且场景只变第一条提案对应的那一处（typology 变
   `u_courtyard`），第二条不得被顺带应用。
4. 失败可重试：停掉后端，再点确认按钮应用第二条，状态行应
   含 `NOT applied:` 与
   `(still pending, click again to retry)`，场景不变；重启
   后端再点一次，应应用的仍是同一条第二条提案（失败不推进
   序号），成功后场景为 `u_courtyard` + `neo_chinese`
   两处变化都在——第二条从已应用状态出发、不得把第一条的
   typology 变化打回去。
5. 两条都应用后再点一次确认按钮：状态行应为
   `All 2 critique proposal(s) already confirm-applied; run critique again for new proposals.`
   （条数按实际），不重复发送、不再改场景。
6. 若第 7 项的映射文本框已填有效映射：确认应用后外部资产
   槽仍须同一路径（apply 携带 `external_asset_mapping`），
   不得静默回退 kit 起始参数；映射文本留空时不算此步通过，
   在证据里明说未声明。

**通过判据**

- 插件在真机 UE 编译通过（第 1 项日志含 165 新代码，无
  Parti 相关 error）；
- critique 后提案与 degradation 逐条可见、场景未变；
  `source` 原文为 `deterministic_audit` 且截屏未检查注记
  在场——若注记缺席或被写成视觉模型已审，记未通过并抄
  原文，不许以「审查跑通了」抵；
- 一次点击只应用一条、顺序与呈现一致；失败不推进序号且
  可重试同一条；全部应用后再点具名拒绝不重发；
- 第二条应用后第一条的变化仍在（基底随已应用状态更新）；
  填了映射时外部槽路径保持不变。

**证据留存**：`08-critique-apply.md`（每步状态行原文、
critique 全文、所选 typology/style 与提案条数）+ critique
前/后、第一条应用后、第二条应用后四张截图对照。

**失败时记录**：编译 error 原文（含文件/行号）、卡在第几步、
状态行原文、场景与预期差在哪一处、后端是否收到
`/v1/critique` 与 `/v1/critique/apply` 请求（后端日志）。
不要只写「审查按钮没反应」。

---

## 9. UI v3 三页工作流与面板状态枚举（增量 182/183/190 + Navi UI v3，2026-12-31 补入）

> 背景：Navi 2026-12-30 本人验收推送 UI v3（三页+设置页，自报
> UE 5.8.4 三目标真机编译与 Gemini 实测），但清单此前没有这一面
> 的逐项 verdict 步；增量 182 的每次启动随机 token 鉴权、183 的
> 面板选项从后端读、190 的面板状态枚举+代次同样只有源码与宿主机
> 契约、没有真机判定步。本项把四者一次验清。诚实边界：三页能
> 切换、按钮能点只证呈现与接线，不证设计质量；token 链路通过只
> 证本机回环请求带对了 token，不证公网安全；下拉选项来自后端
> 只证单一事实源接通，不证选项语义正确。

**操作步骤**

1. 面板启动本地后端：状态行应含
   `已启动本地 Parti 后端（127.0.0.1:18765，本次启动随机 token 鉴权已启用）`
   （英文界面对应英文句），随后自动检查连接；连接成功后六组下拉
   （程序/体块/风格/总图布局/形体预设/屋顶）应为后端
   `panel_options` 的完整列表而非离线默认单值。若后端未提供
   选项，状态行须具名
   `Panel options not provided by backend: panel_options (offline defaults kept, named)`，
   不许静默停在默认单值冒充已加载。
2. 三页与设置页：顶部依次有 `设计`、`比选`、`回执与交付` 三个
   页签（有候选/回执时带计数，如 `比选 (3)`），右上 `设置` 进
   设置页、页内有 `常规设置与本地后端` 与 LLM provider/key
   设置，`返回` 回三页。逐页截图，记录 420 宽停靠下有无控件
   截断/重叠（截断逐处记，不许只写「界面正常」）。
3. 设计页生成终局回镜像：在设计页填一句 brief 点
   `AI 按描述设计`，等待中状态行显示规划中，完成后状态行须
   回到终局（成功含编译/场景更新字样、失败具名原因），不得
   永远停在「正在规划」。总图范围与形体配方两条派发同法各跑
   一次，三条派发都须回镜像终局（增量 190 前后两条从不回）。
4. 等待中被取代具名停等：再发一次生成、响应回来前做一次同步
   换场景（撤销或清除），面板应具名停等，状态行含
   `Awaited generation superseded by a later operation`（含
   代次 from->to），旧响应回来后不得换场景、不得覆盖当前
   状态；Output Log 里应有
   `Parti async response discarded: generation` 具名丢弃行。
5. 比选页：点 `先比选 3 个方案`（或比选页
   `生成 3 个比选方案`），三候选呈现后逐个看空间组织说明与
   分项数据（面积/未满足邻接/降级条数分列、不合成总分），
   选一个并按选中方案生成，场景应为所选候选；选择理由应记入
   决策记录（回执页可见）。未生成候选时比选页应明说
   `尚未生成比选方案`，不许空白冒充加载中。
6. 回执与交付页：生成后切到该页，降级逐条人话呈现、推敲
   决策链与 capability_gap 汇总可见，烘焙/撤销入口在场且
   烘焙明说灯光不包含（与第 3 项范围判读一致）。

**通过判据**

- token 状态行、连接后六组下拉为后端完整列表（或缺席具名
  保留默认），无静默默认冒充；
- 三页+设置页可达、420 宽无未记录的截断/重叠；
- 三条派发都回镜像终局、无永久「正在规划」；等待中被取代
  具名停等且旧响应不换场景不覆盖状态；
- 比选三候选分项数据分列无合成总分、选中生成与所选一致、
  选择理由进决策记录；回执页降级/决策链/gap 汇总可见。
- 任一步状态行与上述原文不符，抄原文记部分通过，不许以
  「能用」抵原文差异；三页呈现通过不替代第 5–8 项各自判定。

**证据留存**：`09-ui-v3-panel-state.md`（每步状态行原文、
六组下拉选项数、被取代代次行、Output Log 丢弃行）+ 三页与
设置页截图（420 宽）+ 比选页与回执页截图。

**失败时记录**：卡在第几步、状态行原文、哪组下拉停在默认、
哪条派发没回终局、旧响应是否换了场景、后端是否收到请求
（后端日志）。不要只写「界面有问题」。

---

## 10. 会话保存/恢复（增量 219 端点 + 220 面板接线，2026-12-31 补入）

> 背景：增量 219 给后端加了 `/v1/session/export` 与
> `/v1/session/restore`（严格校验、默认不覆盖活会话），增量 220
> 把面板接上：回执与交付页版本行下有 `保存会话` / `恢复会话`
> 两钮。诚实边界：保存/恢复只搬决策记录（锁定/快照/设计日志/
> 携带记忆），快照不存 LLM 程序，恢复后回滚确定性重推并具名
> 降级，与活会话同口径；面板锁定开关不从恢复文档重同步（回执
> 只报锁定条数），恢复后锁定呈现以状态行条数为准、开关镜像
> 可能与后端不一致，须记录不要当已同步。

**操作步骤**

1. 生成至少一版并锁定一个条件后，在回执与交付页点 `保存会话`，
   在文件对话框选位置保存；状态行应含
   `Session 'ue_editor' saved to` 与保存路径，文件为 JSON 且含
   `parti-architect-session-state/v1`，不含任何 key/token 字段。
   再点一次保存并在对话框取消，状态行须具名
   `已取消保存会话，未写入任何文件。`，不得静默无事发生。
2. 重启后端（或换一台后端进程）后点 `恢复会话` 选刚保存的文件：
   若后端已有同 id 活会话，第一次恢复不得覆盖，状态行须含后端
   409 原文与 `再次点击「恢复会话」将显式替换当前活会话。`，
   且恢复钮文案变为 `替换活会话`；再点一次才真正替换，状态行
   含 `restored at v` 与快照/锁定条数，版本行同步为恢复版本。
   若后端无同 id 活会话，第一次恢复直接成功，同判状态行。
3. 恢复后回退到恢复文档中的一个旧版本：场景应按确定性重推
   恢复；若该版本原为 LLM 规划，降级须具名出现，不许静默
   呈现为与原版完全一致。
4. 负例：把保存文件改坏一处（如删一个字段或改 schema 值）再
   恢复，状态行须含后端具名拒绝原文、活会话未动；恢复一个
   不存在的会话文件同理具名，不许伪造空会话报成功。

**通过判据**

- 保存成功状态行含路径、文件含 schema 且无凭据字段；取消
  保存/取消恢复均具名且未写文件/未动活会话；
- 同 id 活会话存在时第一次恢复只报 409 不覆盖、钮变
  `替换活会话`，第二次点击才替换且版本行同步；
- 恢复后回退可用、LLM 版本降级具名；改坏文件具名拒绝。
- 本项通过只证会话文档跨后端重启可搬运，不证恢复后的设计
  质量与原会话等价，也不替代第 5–9 项各自判定。

**证据留存**：`10-session-save-restore.md`（每步状态行原文、
保存文件路径与 schema 行、409 原文与钮文案变化、恢复后回退
状态行、改坏文件拒绝原文）+ 回执页保存/恢复钮截图。

**失败时记录**：卡在第几步、状态行原文、文件是否写出/写到
哪、第一次恢复是否覆盖了活会话、版本行是否同步、后端日志
是否收到 export/restore 请求。不要只写「保存不了」。

---

## 结论汇总模板（verdict.md）

```markdown
# UE 真机验收结论 2026-12-26
- UE 版本（原文）：< >
- Parti 提交（本地/远程）：< > / < >
- Python 测试基线：<通过数/总数，失败点名>

| 项 | 结论（通过/部分通过/未通过） | 证据文件 | 一句话说明 |
|---|---|---|---|
| 1 构建日志 |  | 01-build.log |  |
| 2 插件加载 |  | 02-plugin-load.png, 02-output-log.txt |  |
| 3 Nanite 烘焙与卸载 |  | 03-nanite-bake.png, 03-uninstall-reopen.png | 注明仅预览壳或整栋 |
| 4 CompiledGeometry 消费 |  | 04-compiled-geometry.md | 无入口即未通过：缺口 |
| 5 WP-6 live 拖拽 |  | 05-live-drag.md | ghost 跟手不替代 live 换场景；lost 非零具名即部分通过 |
| 6 WP-9 母材质 |  | 06-master-materials.md | 机检 ready 不替代 Lumen 观感判定；回退引擎材质即部分通过 |
| 7 WP-9 外部资产映射 |  | 07-external-asset-mapping.md | 机检 ready 不证资产存在/授权/观感；路径不存在即部分通过 |
| 8 critique 确认应用 |  | 08-critique-apply.md | 确定性审计非视觉审查；提案自动应用或失败推进序号即未通过 |
| 9 UI v3 与面板状态 |  | 09-ui-v3-panel-state.md | 三页呈现不替代第 5–8 项；旧响应换场景或永久规划中即未通过 |
| 10 会话保存/恢复 |  | 10-session-save-restore.md | 第一次恢复覆盖活会话或取消静默即未通过；锁定开关镜像未同步须记录 |

## 失败/缺口清单（逐条，含原文报错）
- < >

## Warning 清单（构建与加载）
- < >
```

结论写完后把 `verdict.md` 内容发回 Muse，据此更新
roadmap 的 M1 完成声称与证据对齐（队列下一项），不凭口头
「跑通了」改状态。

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
  verdict.md              四项结论汇总（模板见文末）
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

## 失败/缺口清单（逐条，含原文报错）
- < >

## Warning 清单（构建与加载）
- < >
```

结论写完后把 `verdict.md` 内容发回 Muse，据此更新
roadmap 的 M1 完成声称与证据对齐（队列下一项），不凭口头
「跑通了」改状态。

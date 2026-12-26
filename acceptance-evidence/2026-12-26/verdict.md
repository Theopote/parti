# UE 真机验收结论 2026-12-26
- UE 版本（原文）：`5.8.4-58902052+++UE5+Release-5.8`（Compatible Engine Version `5.8.0-55116800+++UE5+Release-5.8`，取自 `Engine/Build/Build.version` 与 `02-output-log.txt`）
- Parti 提交（本地/远程）：`57bc3dbac575f664efa26be18776402aec08e4fb` / `57bc3dbac575f664efa26be18776402aec08e4fb`（含 `cfe6907` 之后的通用原语与整栋烘焙提交；工作区干净）
- Python 测试基线：640/641 通过，1 项失败：`test_golden.TestGoldenCorpus.test_manifest_hashes_and_counts_recount`（本机 Windows CRLF 检出导致 `cafe.json` 原始字节 sha256 为 `b091501dc9c3...`，manifest LF 基准为 `a57e06cccdf5...`）

| 项 | 结论（通过/部分通过/未通过） | 证据文件 | 一句话说明 |
|---|---|---|---|
| 1 构建日志 | **通过** | `01-build.log`, `00-environment.txt` | `sync_ue_plugin.py` / `RunUAT BuildPlugin` 退出码 0、0 Warning，生成全新 Win64 `PartiCore`（377KB）与 `PartiEditor`（636KB）DLL，同时通过 `test_byok_boundary`（4/4，BYOK 隔离出 Runtime） |
| 2 插件加载 | **通过** | `02-plugin-load.png`, `02-studio-panel.png`, `02-output-log.txt` | `Parti Architect 0.2.0` 已启用、`Parti Architect Studio` 面板正常打开、`UnrealEditor-Cmd.exe` 日志证实挂载 `GeometryScripting` 与 `Parti` 并打印 `LogPartiCore: PartiCore module started (Hybrid Thin Compiler v2).`，零 Parti 报错 |
| 3 Nanite 烘焙与卸载 | **未执行（待 GUI 实操）** | 待补 `03-nanite-bake.png`, `03-uninstall-reopen.png` | 需在 UE GUI 视口点生成→点烘焙→StaticMesh 编辑器核对 Nanite 开关→移走 `Plugins\Parti` 重开验证（注：`57bc3db` 已把 ISM 柱网/构件纳入原生烘焙，灯光仍不进烘焙） |
| 4 CompiledGeometry 消费 | **未通过：缺口** | `04-compiled-geometry.md` | `ue-plugin/Parti` 源码与真机构建均无 `examples/compiled/*.json` 导入入口（仅消费 Hybrid v2），未用 Hybrid 替代 |

## 失败/缺口清单（逐条，含原文报错）
- **第 4 项（缺口）**：UE 插件无 `CompiledGeometry v0` 导入入口，无法导入 `examples/compiled/{cafe,house,office,office2}.json` 对账。
- **第 3 项（未执行）**：需 Navi 在 GUI 编辑器实操烘焙与卸载重开，留存 `03-nanite-bake.png`、`03-uninstall-reopen.png`。
- **Python 本机基线 1 项失败**：`FAIL: test_manifest_hashes_and_counts_recount (test_golden.TestGoldenCorpus.test_manifest_hashes_and_counts_recount)` — `AssertionError: 'b091501dc9c3573f6d2e399c149fe2750ccc60e40597674ad713623a17d603c0' != 'a57e06cccdf5c3e8809f11b176336b06fa873af8743e4f93598142de81816d0c' : cafe`（本机早期 CRLF 检出所致，GitHub CI Linux/Windows 按 `.gitattributes` 均为 LF）。

## Warning 清单（构建与加载）
- **构建（`01-build.log`）**：0 条 Warning。
- **加载（`02-output-log.txt`）**：零 Parti 相关 Error/Warning；注：`UnrealEditor-Cmd.exe` 无头启动时引擎自带 `LogAutomationTest: Error: Condition failed` 出现 13 行（与 Parti 无关，非 Parti 模块输出）。

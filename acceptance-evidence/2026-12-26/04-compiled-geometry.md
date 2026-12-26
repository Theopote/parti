# 第 4 项：CompiledGeometry 四例消费对账（2026-12-26）

## 结论：**未通过：缺口（UE 侧无 CompiledGeometry 导入入口）**

### 核实依据
1. **源码与真机构建核查**：扫描 `ue-plugin/Parti/Source/` 全部头文件与源文件（含 `PartiCore` 与 `PartiEditor`），UE 插件中仅包含 Hybrid v2 消费路径（`FPartiHybridParser`，要求 `schema_version == "2"` 与 `shells`/`sweeps`/`instances` 字段），**不存在**读取或导入 `examples/compiled/*.json`（`CompiledGeometry v0`，`schema_version == "1"`）的面板按钮、菜单、命令或解析器入口。
2. **遵守验收纪律**：不以 Hybrid 场景生成替代本项，直接记录为 `未通过：缺口`。

### 本机金标准文件现状核对（`examples/compiled/`）
| 例 | 文件 | manifest 基准 face_count | manifest 基准三角面 | manifest 基准面积 m² | manifest 基准降级数 | 本机磁盘 sha256 前 12 位（注：Windows CRLF 检出） |
|---|---|---:|---:|---:|---:|---|
| cafe | `cafe.json` | 366 | 732 | 1115.354 | 2 | `b091501dc9c3` |
| house | `house.json` | 414 | 828 | 1116.592562 | 2 | `4adea153e144` |
| office | `office.json` | 360 | 720 | 1172.810434 | 3 | `8b16cd6a2b1a` |
| office2 | `office2.json` | 1098 | 2196 | 2010.712405 | 10 | `1f3f04b83331` |

> 注：磁盘 sha256 与 manifest（Linux LF 基准）差异源于 Windows 本地早期检出的 CRLF 换行（`.gitattributes` 新增后需 `git add --renormalize` 或重新检出才会统一为 LF）。

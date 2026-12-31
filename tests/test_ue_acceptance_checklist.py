"""Pin docs/ue-acceptance-checklist.md to repo facts (increment 42).

The checklist is what Navi runs on a real UE machine; its golden-corpus
numbers, plugin version and honesty boundaries must not drift from the
manifest / uplugin / source it describes. If a number changes, this test
fails and the checklist gets updated in the same commit -- never silently.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "ue-acceptance-checklist.md").read_text(encoding="utf-8")


class TestUeAcceptanceChecklist(unittest.TestCase):
    def test_four_sections_present(self):
        for heading in (
            "## 1. 构建日志",
            "## 2. UE 插件加载",
            "## 3. Nanite 烘焙与卸载验证",
            "## 4. CompiledGeometry 消费",
            "## 5. WP-6 live 拖拽",
            "## 6. WP-9 母材质",
            "## 7. WP-9 外部资产映射",
            "## 8. critique 提案呈现与逐条确认应用",
            "## 9. UI v3 三页工作流与面板状态枚举",
            "## 10. 会话保存/恢复",
        ):
            self.assertIn(heading, DOC)
        # Each item carries steps / pass criteria / evidence / failure record.
        self.assertEqual(DOC.count("**操作步骤**"), 10)  # +1: section 10 session save/restore (increment 220)
        self.assertEqual(DOC.count("**通过判据**"), 10)
        self.assertEqual(DOC.count("**证据留存**"), 10)
        self.assertEqual(DOC.count("**失败时记录**"), 10)

    def test_golden_numbers_match_manifest(self):
        manifest = json.loads(
            (ROOT / "examples" / "compiled" / "manifest.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            set(manifest["documents"]), {"cafe", "house", "office", "office2"}
        )
        for name, doc in manifest["documents"].items():
            self.assertIn(doc["file"], DOC, name)
            self.assertIn(str(doc["face_count"]), DOC, name)
            self.assertIn(str(doc["consumer"]["triangle_count"]), DOC, name)
            self.assertIn(str(doc["consumer"]["total_area_m2"]), DOC, name)
            self.assertIn(doc["sha256"][:12], DOC, name)

    def test_plugin_version_matches_uplugin(self):
        uplugin = json.loads(
            (ROOT / "ue-plugin" / "Parti" / "Parti.uplugin").read_text(
                encoding="utf-8"
            )
        )
        self.assertIn(uplugin["VersionName"], DOC)
        self.assertIn(uplugin["FriendlyName"], DOC)
        for module in uplugin["Modules"]:
            self.assertIn(module["Name"], DOC)

    def test_honesty_boundaries_stated(self):
        # Bake covers the preview shell + native ISM groups (2026-12-27
        # verdict item 1); CompiledGeometry has no UE import entry yet.
        # Both must stay explicit so acceptance cannot pass on a
        # substitute success. Button label updated in Navi's bilingual
        # panel rework (fbac392 sync): old assertion pinned the previous
        # English-only label, behaviour unchanged.
        self.assertIn("预览壳 + 原生 ISM 组", DOC)
        self.assertIn("尚无 UE 导入入口", DOC)
        self.assertIn("不要用相近功能的成功", DOC)
        panel = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Private/UI/SPartiArchitectPanel.cpp"
        ).read_text(encoding="utf-8")
        self.assertIn("Bake Native Nanite StaticMesh", panel)
        self.assertIn("烘焙为原生 Nanite 静态网格 (可卸插件)", panel)
        self.assertIn("Bake Native Nanite StaticMesh", DOC)


    def test_live_drag_section_pins_edmode_strings(self):
        # Increment 152: section 5 quotes EdMode status strings and the
        # 100 ms / 14 px constants; pin them to source so the checklist
        # cannot drift from what Navi will actually see on the machine.
        edmode = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Private/EditorModes"
            / "PartiSculptEdMode.cpp"
        ).read_text(encoding="utf-8")
        header = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Public/EditorModes"
            / "PartiSculptEdMode.h"
        ).read_text(encoding="utf-8")
        for needle in (
            "ghost box + live recompile",
            "live pipeline",
            "finished drained: applied",
            "final position NOT reached",
            "cancelled; restoring",
            "previous live drag",
            "divergence correction submitted",
        ):
            self.assertIn(needle, edmode, needle)
            self.assertIn(needle, DOC, needle)
        self.assertIn("LiveIntervalMs = 100.0", header)
        self.assertIn("100 ms", DOC)
        self.assertIn("PickRadiusPx = 14.0", header)
        self.assertIn("14 px", DOC)
        # Honesty: ghost must not substitute for live scene swap.
        self.assertIn("不要用 ghost 跟手替代 live", DOC)
        self.assertIn("05-live-drag.md", DOC)


    def test_master_material_section_pins_contract_and_cpp(self):
        # Increment 153: section 6's parameter table must match
        # MASTER_MATERIAL_PARAM_CONTRACT row for row, and the asset
        # paths it tells Navi to author must be the paths the
        # compiler actually loads (with named engine fallback).
        from parti.tectonic_kit import MASTER_MATERIAL_PARAM_CONTRACT
        for e in MASTER_MATERIAL_PARAM_CONTRACT:
            row = f"| `{e['ue_name']}` | {e['type']} | {e['required_for']} |"
            self.assertIn(row, DOC, e["ue_name"])
        compiler = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Private/Compiler/PartiHybridCompiler.cpp"
        ).read_text(encoding="utf-8")
        for path in (
            "/Parti/Materials/M_Parti_ArchPBR",
            "/Parti/Materials/M_Parti_ArchGlass",
        ):
            self.assertIn(path, compiler, path)
            self.assertIn(path, DOC, path)
        # Fallback is named in the receipt, never silent.
        self.assertIn("WP-9 parent materials:", compiler)
        self.assertIn("engine fallback", compiler)
        self.assertIn("WP-9 parent materials:", DOC)
        # Honesty: manifest-ready must not substitute for Lumen look.
        self.assertIn("不要用机检 ready 替代观感判定", DOC)
        self.assertIn("06-master-materials.md", DOC)
        self.assertIn("validate_master_material_pair", DOC)

    def test_external_asset_mapping_section_pins_contract(self):
        # Increment 155: section 7 quotes the increment-154 mapping
        # plan/validator; row count, required semantics, status names
        # and problem columns must not drift from tectonic_kit.
        from parti.tectonic_kit import (
            external_asset_mapping_plan,
            validate_external_asset_mapping,
        )
        plan = external_asset_mapping_plan()
        self.assertIn(f"{len(plan['rows'])} 行", DOC)
        self.assertIn(f"{len(plan['required_semantics'])} 个", DOC)
        for style_id in plan["style_ids"]:
            self.assertIn(f"`{style_id}`", DOC, style_id)
        for semantic in plan["required_semantics"]:
            self.assertIn(f"`{semantic}`", DOC, semantic)
        empty = validate_external_asset_mapping({})
        self.assertEqual(empty["status"], "incomplete_named")
        for key in (
            "unmapped_required_semantics",
            "unknown_semantics",
            "malformed_paths",
            "variant_conflicts",
            "shared_path_reuse",
            "extra_mapped_semantics_not_required",
        ):
            self.assertIn(key, empty, key)
            self.assertIn(f"`{key}`", DOC, key)
        for token in (
            "external_asset_mapping_plan()",
            "validate_external_asset_mapping(declared)",
            "unmapped_named",
            "mapping_ready_named",
            "07-external-asset-mapping.md",
            "不证资产存在、授权可用或 Lumen 下好看",
        ):
            self.assertIn(token, DOC, token)

    def test_external_asset_sculpt_retention_step_pins_increment_161(self):
        # Increment 162: section 7 step 6 is the real-machine check
        # for increment 161 (sculpt recompile carries the mapping);
        # the Actor entry points it names must exist in the header.
        header = (
            ROOT / "ue-plugin" / "Parti" / "Source" / "PartiCore"
            / "Public" / "Actors" / "PartiBuildingActor.h"
        ).read_text(encoding="utf-8")
        for token in (
            "sculpt 拖拽后映射保持",
            "SculptFormNode",
            "SculptFormNodeLive",
            "`external_asset_mapping`",
            "不得静默回退到 kit",
            "不许以拖拽前截图抵",
        ):
            self.assertIn(token, DOC, token)
        self.assertIn("void SculptFormNode();", header)
        self.assertIn("void SculptFormNodeLive(", header)

    def test_critique_apply_section_pins_panel_client_and_pipeline(self):
        # Increment 168: section 8 is the real-machine check for the
        # increment-165 critique/apply client. The button labels and
        # status strings it tells Navi to expect must be the strings
        # the panel/client actually emit, and the bar/plain recipe
        # must still yield the two proposals the steps walk through.
        panel = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Private/UI/SPartiArchitectPanel.cpp"
        ).read_text(encoding="utf-8")
        client = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Private/Network/PartiBackendClient.cpp"
        ).read_text(encoding="utf-8")
        for needle in (
            "Capture & 5-Dim Critique",
            "截屏并五维建筑审查",
            "Confirm & Apply Next Critique Proposal",
            "确认应用下一条审查提案",
            "No critique proposals pending: run Capture & Critique first; proposals never auto-apply.",
            "Confirm-applying critique proposal",
            "confirm-applied; scene updated.",
            "(still pending, click again to retry)",
            "already confirm-applied; run critique again for new proposals.",
        ):
            self.assertIn(needle, panel, needle)
            self.assertIn(needle, DOC, needle)
        for needle in (
            "Architectural Critique (%s):",
            "requires_confirmation=%s; not applied",
            "Proposals: none offered by this critique; nothing to confirm-apply.",
            "Degradation: %s",
        ):
            self.assertIn(needle, client, needle)
        for token in (
            "Architectural Critique (deterministic_audit):",
            "requires_confirmation=true; not applied",
            "Proposals: none offered by this critique; nothing to confirm-apply.",
            "08-critique-apply.md",
            # Honesty: deterministic audit is not a vision review, and
            # a zero-proposal run does not verify the confirm chain.
            "没有\n> 视觉模型看过图",
            "不要拿零提案冒充通过",
        ):
            self.assertIn(token, DOC, token)
        from parti.critique_pipeline import run_architectural_critique

        report = run_architectural_critique(
            session_id="checklist",
            scene_name="checklist",
            typology="bar",
            style_id="plain",
            captures=[],
            degradations=[],
        )
        self.assertEqual(report.source, "deterministic_audit")
        self.assertEqual(
            [(p.id, p.action) for p in report.proposals],
            [
                ("prop_courtyard_upgrade", "change_typology"),
                ("prop_apply_neo_chinese", "switch_style"),
            ],
        )
        for proposal in report.proposals:
            self.assertIn(proposal.id, DOC, proposal.id)
            self.assertTrue(proposal.requires_confirmation)

    def test_ui_v3_section_pins_panel_strings(self):
        # Increment 216: section 9 is the real-machine check for UI v3
        # three-page workflow plus increments 182/183/190 (token auth,
        # backend panel_options, async state enum + generation). The
        # labels/status strings it tells Navi to expect must be the
        # strings the panel/client actually emit.
        panel = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Private/UI/SPartiArchitectPanel.cpp"
        ).read_text(encoding="utf-8")
        client = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Private/Network/PartiBackendClient.cpp"
        ).read_text(encoding="utf-8")
        actor = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Private/Actors/PartiBuildingActor.cpp"
        ).read_text(encoding="utf-8")
        for needle in (
            "已启动本地 Parti 后端（127.0.0.1:18765，本次启动随机 token 鉴权已启用）",
            "常规设置与本地后端",
            "AI 按描述设计",
            "先比选 3 个方案",
            "生成 3 个比选方案",
            "尚未生成比选方案",
            "Awaited generation superseded by a later operation",
        ):
            self.assertIn(needle, panel, needle)
            self.assertIn(needle, DOC, needle)
        self.assertIn(
            "Panel options not provided by backend: panel_options "
            "(offline defaults kept, named)",
            client,
        )
        self.assertIn("Parti async response discarded: generation", actor)
        for token in (
            "09-ui-v3-panel-state.md",
            "panel_options",
            # Honesty: presentation pass does not close items 5-8, and
            # a stale response swapping the scene is a failure.
            "三页呈现通过不替代第 5–8 项",
            "旧响应回来后不得换场景",
            "不合成总分",
        ):
            self.assertIn(token, DOC, token)


if __name__ == "__main__":
    unittest.main()

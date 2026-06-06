from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path


STAGE_ID = "0954H_LEGACY_CARD_UPDATES_ART_RENDER_BLOCK_INACTIVE_APPLY"
STAGE_TYPE = "legacy_card_updates_art_render_block_inactive_apply_only"
PASS_STATUS = "LEGACY_CARD_UPDATES_ART_RENDER_BLOCK_INACTIVE_APPLY_PASS"
NEXT_STAGE = "0954I_LEGACY_CARD_UPDATES_ART_RENDER_BLOCK_INACTIVE_SMOKE"
PY_OK = "ALL_0954H_LEGACY_CARD_UPDATES_ART_RENDER_BLOCK_INACTIVE_APPLY_CHECKS_OK"
PACKAGE_MANIFEST = "docs/audit_packages/legacy_card_updates_to_art_render_block_inactive_apply_0954H_manifest.json"
ZIP_PATH = "docs/audit_packages/legacy_card_updates_to_art_render_block_inactive_apply_0954H.zip"

REQUIRED_FILES = [
    "compatibility/card_updates/legacy_card_updates_art_render_block_inactive_apply_0954H.json",
    "compatibility/card_updates/legacy_card_updates_art_render_block_inactive_apply_manifest_0954H.json",
    "subject_packs/art/render_plans/inactive_art_render_plan_0954H_qinglv_legacy_compat.json",
    "docs/audit/legacy_card_updates_to_art_render_block_inactive_apply_0954H_result.json",
    "docs/audit/legacy_card_updates_to_art_render_block_inactive_apply_0954H_report.md",
    "docs/audit/legacy_card_updates_to_art_render_block_inactive_apply_0954H_checklist.json",
    "scripts/validate_legacy_card_updates_to_art_render_block_inactive_apply_0954H.py",
    PACKAGE_MANIFEST,
]

SOURCE_FILES = [
    "compatibility/card_updates/legacy_card_updates_to_art_render_block_contract_0954G.json",
    "compatibility/card_updates/legacy_card_updates_sample_output_0954G.json",
    "frontend/workbench/fixtures/agent_output_existing_workbench_fixture_0952F_R1.js",
    "frontend/workbench/fixtures/provider_candidate_patch_0952G_R1.js",
    "subject_packs/art/topic_contexts/qinglv_china_color_topic_context_0954E.json",
    "platform_core/render_blocks/render_block_type_schema_0954C.json",
]

MUST_BE_TRUE = [
    "inactive_compatibility_apply_asset_created",
    "inactive_apply_manifest_created",
    "inactive_art_render_plan_created",
    "legacy_card_blocks_created",
    "candidate_patch_block_created",
    "review_gate_block_created",
    "status_summary_block_created",
    "actions_inert_descriptors_only",
    "legacy_0952f_mapping_applied",
    "legacy_0952g_mapping_applied",
    "art_subject_pack_context_used",
    "render_block_schema_used",
    "provider_called_in_source_fixture_recorded",
    "legacy_card_block_compatibility_only",
]

MUST_BE_FALSE = [
    "provider_called_in_0954H",
    "compatibility_runtime_imported",
    "component_grid_behavior_changed",
    "frontend_modified",
    "index_html_modified",
    "existing_frontend_runtime_modified",
    "backend_modified",
    "endpoint_created",
    "provider_called",
    "memory_read",
    "memory_write",
    "feishu_writeback",
    "formal_scoring",
    "formal_export",
    "server_deploy",
    "seal_performed",
    "seal_allowed",
    "legacy_0952f_files_moved",
    "legacy_0952g_files_moved",
]

SAFETY_FALSE = [
    "raw_html_allowed",
    "script_allowed",
    "inline_event_handler_allowed",
    "provider_call_allowed",
    "backend_call_allowed",
    "memory_write_allowed",
    "feishu_writeback_allowed",
    "formal_export_allowed",
    "seal_allowed",
]

RUNTIME_FILES_TO_SCAN = [
    "frontend/workbench/index.html",
    "frontend/workbench/workbench_dynamic_cards_v1.js",
    "frontend/workbench/workbench_agent_runtime_client_v1.js",
    "frontend/workbench/agent_output_to_existing_workbench_adapter_0952F_R1.js",
    "backend/xiaobei_ai/workbench_agent_runtime.py",
]

FORBIDDEN_RUNTIME_REFS = [
    "legacy_card_updates_art_render_block_inactive_apply_0954H",
    "inactive_art_render_plan_0954H_qinglv_legacy_compat",
    "validate_legacy_card_updates_to_art_render_block_inactive_apply_0954H",
]

FORBIDDEN_ZIP_PATTERNS = [
    re.compile(r"(^|/)\.env($|[./_-])", re.IGNORECASE),
    re.compile(r"token", re.IGNORECASE),
    re.compile(r"secret", re.IGNORECASE),
    re.compile(r"student[_-]?private", re.IGNORECASE),
    re.compile(r"真实学生数据"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=None)
    return parser.parse_args()


def get_root() -> Path:
    args = parse_args()
    if args.root:
        return Path(args.root).resolve()
    return Path(__file__).resolve().parents[1]


ROOT = get_root()


def read_json(relative_path: str) -> dict:
    with (ROOT / relative_path).open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise AssertionError(f"{relative_path} must contain a JSON object")
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_newlines(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def bytes_match_manifest(path: Path, expected_sha: str, expected_size: int) -> bool:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() == expected_sha and len(data) == expected_size:
        return True
    return hashlib.sha256(normalize_newlines(data)).hexdigest() == expected_sha


def assert_files_exist() -> None:
    for relative_path in [*REQUIRED_FILES, *SOURCE_FILES]:
        if not (ROOT / relative_path).is_file():
            raise AssertionError(f"missing file: {relative_path}")
    if not (ROOT / ZIP_PATH).is_file():
        raise AssertionError(f"missing zip: {ZIP_PATH}")


def assert_result() -> None:
    result = read_json("docs/audit/legacy_card_updates_to_art_render_block_inactive_apply_0954H_result.json")
    if result.get("stage_id") != STAGE_ID:
        raise AssertionError("stage_id mismatch")
    if result.get("stage_type") != STAGE_TYPE:
        raise AssertionError("stage_type mismatch")
    if result.get("previous_stage") != "0954G_LEGACY_CARD_UPDATES_TO_ART_RENDER_BLOCK_COMPATIBILITY_CONTRACT":
        raise AssertionError("previous_stage mismatch")
    if result.get("previous_status") != "LEGACY_CARD_UPDATES_ART_RENDER_BLOCK_COMPAT_CONTRACT_PASS":
        raise AssertionError("previous_status mismatch")
    for key in MUST_BE_TRUE:
        if result.get(key) is not True:
            raise AssertionError(f"{key} must be true")
    for key in MUST_BE_FALSE:
        if result.get(key) is not False:
            raise AssertionError(f"{key} must be false")
    for key, expected in {
        "legacy_card_block_count": 12,
        "candidate_patch_block_count": 1,
        "review_gate_block_count": 1,
        "status_summary_block_count": 1,
    }.items():
        if result.get(key) != expected:
            raise AssertionError(f"{key} mismatch")
    if result.get("final_status") != PASS_STATUS:
        raise AssertionError("final_status mismatch")
    if result.get("recommended_next_stage") != NEXT_STAGE:
        raise AssertionError("recommended_next_stage mismatch")


def assert_safety(safety: dict, label: str) -> None:
    for key in SAFETY_FALSE:
        if safety.get(key) is not False:
            raise AssertionError(f"{label} {key} must be false")


def assert_actions_inert(actions: list, label: str) -> None:
    for action in actions:
        if not isinstance(action, dict):
            raise AssertionError(f"{label} action must be object")
        if action.get("inert_descriptor") is not True:
            raise AssertionError(f"{label} action must be inert")
        if action.get("executes_runtime") is not False:
            raise AssertionError(f"{label} action must not execute runtime")
        if action.get("enabled") is not False:
            raise AssertionError(f"{label} action must be disabled")


def assert_apply_asset() -> None:
    asset = read_json("compatibility/card_updates/legacy_card_updates_art_render_block_inactive_apply_0954H.json")
    if asset.get("stage_id") != STAGE_ID or asset.get("stage_type") != STAGE_TYPE:
        raise AssertionError("apply asset stage mismatch")
    for key in [
        "compatibility_runtime_imported",
        "component_grid_behavior_changed",
        "provider_called",
        "endpoint_created",
        "memory_read",
        "memory_write",
        "feishu_writeback",
        "formal_scoring",
        "formal_export",
        "server_deploy",
        "seal_performed",
        "seal_allowed",
        "legacy_0952f_files_moved",
        "legacy_0952g_files_moved",
    ]:
        if asset.get(key) is not False:
            raise AssertionError(f"apply asset {key} must be false")
    blocks = asset.get("legacy_card_blocks")
    if not isinstance(blocks, list) or len(blocks) != 12:
        raise AssertionError("apply asset must contain 12 legacy_card_block entries")
    for block in blocks:
        if block.get("block_type") != "legacy_card_block":
            raise AssertionError("legacy cards must remain legacy_card_block")
        if block.get("legacy_card_block_compatibility_only") is not True:
            raise AssertionError("legacy_card_block must be compatibility-only")
        assert_actions_inert(block.get("actions", []), block.get("block_id", "legacy_block"))
        assert_safety(block.get("safety", {}), block.get("block_id", "legacy_block"))
    candidate = asset.get("candidate_patch_block", {})
    if candidate.get("block_type") != "candidate_patch_block":
        raise AssertionError("candidate_patch_block missing")
    if candidate.get("source", {}).get("provider_called_in_source_fixture") is not True:
        raise AssertionError("source fixture provider_called=true must be recorded")
    if candidate.get("source", {}).get("provider_called_in_0954H") is not False:
        raise AssertionError("0954H must not call provider")
    assert_actions_inert(candidate.get("actions", []), "candidate_patch_block")
    assert_safety(candidate.get("safety", {}), "candidate_patch_block")
    gate = asset.get("review_gate_block", {})
    if gate.get("block_type") != "review_gate_block":
        raise AssertionError("review_gate_block missing")
    if gate.get("content", {}).get("runtime_apply_allowed") is not False:
        raise AssertionError("review gate runtime_apply_allowed must be false")
    assert_actions_inert(gate.get("actions", []), "review_gate_block")
    status = asset.get("status_summary_block", {})
    if status.get("block_type") != "status_summary_block":
        raise AssertionError("status_summary_block missing")
    if status.get("content", {}).get("legacy_card_block_count") != 12:
        raise AssertionError("status summary count mismatch")


def assert_apply_manifest_and_plan() -> None:
    manifest = read_json("compatibility/card_updates/legacy_card_updates_art_render_block_inactive_apply_manifest_0954H.json")
    if manifest.get("stage_id") != STAGE_ID:
        raise AssertionError("apply manifest stage mismatch")
    if manifest.get("legacy_card_block_count") != 12:
        raise AssertionError("apply manifest legacy count mismatch")
    if manifest.get("actions_inert_descriptors_only") is not True:
        raise AssertionError("apply manifest actions must be inert")
    for key in ["compatibility_runtime_imported", "component_grid_behavior_changed", "provider_called", "legacy_0952f_files_moved", "legacy_0952g_files_moved"]:
        if manifest.get(key) is not False:
            raise AssertionError(f"apply manifest {key} must be false")
    for relative_path in manifest.get("files", []):
        if not (ROOT / relative_path).is_file():
            raise AssertionError(f"apply manifest listed file missing: {relative_path}")
    plan = read_json("subject_packs/art/render_plans/inactive_art_render_plan_0954H_qinglv_legacy_compat.json")
    if plan.get("stage_id") != STAGE_ID:
        raise AssertionError("render plan stage mismatch")
    if plan.get("topic_context") != "qinglv_china_color":
        raise AssertionError("render plan topic mismatch")
    for key in [
        "compatibility_runtime_imported",
        "runtime_connected",
        "component_grid_behavior_changed",
        "provider_called",
        "endpoint_created",
        "memory_read",
        "memory_write",
        "feishu_writeback",
        "formal_scoring",
        "formal_export",
        "seal_allowed",
    ]:
        if plan.get(key) is not False:
            raise AssertionError(f"render plan {key} must be false")
    counts = plan.get("render_block_counts", {})
    if counts.get("legacy_card_block") != 12 or counts.get("candidate_patch_block") != 1:
        raise AssertionError("render plan block counts mismatch")


def assert_schema_and_sources() -> None:
    schema = read_json("platform_core/render_blocks/render_block_type_schema_0954C.json")
    allowed = set(schema.get("properties", {}).get("block_type", {}).get("enum", []))
    for block_type in ["legacy_card_block", "candidate_patch_block", "review_gate_block", "status_summary_block"]:
        if block_type not in allowed:
            raise AssertionError(f"0954C schema missing {block_type}")
    fixture = (ROOT / "frontend/workbench/fixtures/agent_output_existing_workbench_fixture_0952F_R1.js").read_text(encoding="utf-8")
    patch = (ROOT / "frontend/workbench/fixtures/provider_candidate_patch_0952G_R1.js").read_text(encoding="utf-8")
    if "topic_understanding" not in fixture or "next_refinement" not in fixture:
        raise AssertionError("0952F fixture missing expected card ids")
    if "provider_called" not in patch or "provider-candidate-patch-0952G-R1-qinglv-color-rule" not in patch:
        raise AssertionError("0952G fixture missing expected provider candidate fields")


def run_static_checks() -> None:
    subprocess.run([sys.executable, "-m", "py_compile", str(ROOT / "scripts/validate_legacy_card_updates_to_art_render_block_inactive_apply_0954H.py")], check=True, cwd=ROOT)
    for relative_path in [
        "frontend/workbench/fixtures/agent_output_existing_workbench_fixture_0952F_R1.js",
        "frontend/workbench/fixtures/provider_candidate_patch_0952G_R1.js",
    ]:
        subprocess.run(["node", "--check", str(ROOT / relative_path)], check=True, cwd=ROOT)


def assert_runtime_not_imported() -> None:
    for relative_path in RUNTIME_FILES_TO_SCAN:
        path = ROOT / relative_path
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for ref in FORBIDDEN_RUNTIME_REFS:
            if ref in text:
                raise AssertionError(f"runtime file references 0954H inactive asset: {relative_path} -> {ref}")


def assert_report() -> None:
    report = (ROOT / "docs/audit/legacy_card_updates_to_art_render_block_inactive_apply_0954H_report.md").read_text(encoding="utf-8")
    for phrase in [
        "inactive assets only",
        "All actions are inert descriptors",
        "provider_called_in_source_fixture=true",
        "0954H itself records `provider_called=false`",
        PY_OK,
    ]:
        if phrase not in report:
            raise AssertionError(f"report missing phrase: {phrase}")


def assert_zip_path_safe(name: str) -> None:
    if "\\" in name:
        raise AssertionError(f"zip path must use forward slashes: {name}")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise AssertionError(f"zip path must be relative: {name}")
    parts = name.split("/")
    if ".." in parts or any(part == "" for part in parts):
        raise AssertionError(f"zip path must not contain empty or parent segments: {name}")
    for pattern in FORBIDDEN_ZIP_PATTERNS:
        if pattern.search(name):
            raise AssertionError(f"zip contains forbidden path pattern: {name}")


def assert_zip_manifest(expected_files: list[str]) -> None:
    manifest = read_json(PACKAGE_MANIFEST)
    if manifest.get("stage_id") != STAGE_ID:
        raise AssertionError("package manifest stage_id mismatch")
    if manifest.get("package_type") != "github_review_audit_package":
        raise AssertionError("package type mismatch")
    files = manifest.get("files")
    if not isinstance(files, list):
        raise AssertionError("package manifest files must be list")
    manifest_paths = {item.get("path") for item in files}
    expected_paths = set(expected_files)
    if manifest_paths != expected_paths:
        raise AssertionError(f"manifest paths mismatch: {sorted(manifest_paths ^ expected_paths)}")
    entries = {}
    for item in files:
        path = item.get("path")
        assert_zip_path_safe(path)
        entries[path] = item
        if path == PACKAGE_MANIFEST and item.get("sha256") == "SELF_REFERENTIAL_MANIFEST":
            continue
        full = ROOT / path
        if not bytes_match_manifest(full, item.get("sha256"), item.get("size_bytes")):
            raise AssertionError(f"manifest sha256 mismatch: {path}")
    with zipfile.ZipFile(ROOT / ZIP_PATH, "r") as archive:
        names = set(archive.namelist())
        for name in names:
            assert_zip_path_safe(name)
        if names != manifest_paths:
            raise AssertionError(f"zip/manifest path mismatch: {sorted(names ^ manifest_paths)}")
        for name in names:
            entry = entries[name]
            data = archive.read(name)
            if name == PACKAGE_MANIFEST and entry.get("sha256") == "SELF_REFERENTIAL_MANIFEST":
                continue
            if entry.get("sha256") != hashlib.sha256(data).hexdigest():
                raise AssertionError(f"zip sha256 mismatch: {name}")
            if entry.get("size_bytes") != len(data):
                raise AssertionError(f"zip size mismatch: {name}")
    if manifest.get("zip_self_entry_count") != len(expected_paths):
        raise AssertionError("zip_self_entry_count mismatch")


def main() -> int:
    try:
        assert_files_exist()
        assert_result()
        assert_apply_asset()
        assert_apply_manifest_and_plan()
        assert_schema_and_sources()
        run_static_checks()
        assert_runtime_not_imported()
        assert_report()
        assert_zip_manifest([*REQUIRED_FILES, *SOURCE_FILES])
    except Exception as exc:
        print(f"0954H_VALIDATION_FAILED: {exc}", file=sys.stderr)
        return 1
    print(PY_OK)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""The repository teaches "test first" — so the tools in tools/ are checked by pytest too."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ai import context as ai_context  # noqa: E402
from tools.ai import llm_step  # noqa: E402
from tools.support.retrieve import Retriever  # noqa: E402


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, check=False)


# ---- reglament, traceability and documentation -------------------------------------------


def test_reglament__edition_in_force_by_metadata():
    from tools.reglament import active_text

    name, text = active_text()
    assert name == "REG-QUEUE-2"  # not REG-QUEUE-3: that one is a draft
    assert "status: active" in text


def test_check_refs__repository_is_clean():
    proc = run(str(ROOT / "tools" / "check_refs.py"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "trace errors 0" in proc.stdout


@pytest.fixture
def trace_copy(tmp_path):
    for folder in ("docs", "openspec", "api"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    tools = tmp_path / "tools"
    tools.mkdir()
    for script in ("reglament.py", "check_refs.py"):
        shutil.copy(ROOT / "tools" / script, tools)
    return tmp_path


def test_check_refs__pending_delta_and_error_basis(trace_copy, monkeypatch):
    delta = trace_copy / "openspec/changes/probe/specs/windows/spec.md"
    delta.parent.mkdir(parents=True)
    delta.write_text("## ADDED Requirements\n\n### Requirement: Probe\nA rule SHALL apply (§2.99, D-98).\n")
    api = trace_copy / "api/openapi.yaml"
    api.write_text(api.read_text().replace("- WINDOW_CANCELLED:", "- WINDOW_CANCELLED: D-99,"))
    proc = run(str(trace_copy / "tools/check_refs.py"))
    assert proc.returncode == 1
    assert "§2.99" in proc.stdout and "D-98" in proc.stdout and "D-99" in proc.stdout
    server = _mcp_server()
    monkeypatch.setattr(server, "ROOT", trace_copy)
    msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_refs"}}
    result = server.handle(msg)["result"]
    assert result["isError"] and "D-99" in result["content"][0]["text"]


def test_check_refs__duplicate_owner_decision(trace_copy, monkeypatch):
    from tools import check_refs

    path = trace_copy / "docs/product/owner-decisions.md"
    path.write_text(path.read_text() + "\n- **D-21. Conflicting answer.** A different rule.\n")
    proc = run(str(trace_copy / "tools/check_refs.py"))
    assert proc.returncode == 1 and "duplicate owner decision D-21" in proc.stdout
    monkeypatch.setattr(check_refs, "DECISIONS", path)
    excerpt = ai_context.source_excerpt("D-21")
    assert "Ambiguous decision D-21" in excerpt and "Conflicting answer" not in excerpt


def test_check_refs__code_in_prose_is_not_a_scenario(trace_copy):
    path = trace_copy / "openspec/specs/windows/spec.md"
    text = path.read_text().replace("`409 WINDOW_CANCELLED`", "`409`")
    path.write_text("Index: `409 WINDOW_CANCELLED`\n" + text)
    proc = run(str(trace_copy / "tools/check_refs.py"))
    assert proc.returncode == 1 and "WINDOW_CANCELLED is not covered" in proc.stdout


def test_docs_check__repository_is_clean(tmp_path):
    out = tmp_path / "docs_check.md"
    proc = run(str(ROOT / "tools" / "ai" / "docs_check.py"), "--out", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "No discrepancies found" in out.read_text(encoding="utf-8")


# ---- search over the reglament --------------------------------------------------------------


def test_retrieve__finds_the_clause_about_the_threshold():
    result = Retriever().search("how many hours before the start of the booking", k=3)
    assert not result.refused
    assert result.hits[0].chunk.cid == "REG-QUEUE-2 §3.4"


def test_retrieve__refuses_without_a_source():
    result = Retriever().search("what is the weather on Mars", k=3)
    assert result.refused


# ---- model answer validator ---------------------------------------------------------------

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["ok", "changes_requested"]},
        "n": {"type": "integer"},
    },
    "required": ["verdict"],
    "additionalProperties": False,
}


def test_validate__valid_answer():
    assert llm_step.validate({"verdict": "ok", "n": 1}, SCHEMA) == []


def test_validate__unexpected_field_and_value_outside_enum():
    errors = llm_step.validate({"verdict": "maybe", "extra": 1}, SCHEMA)
    assert any("extra" in e for e in errors)
    assert any("is not from" in e for e in errors)


def test_validate__bool_is_not_a_number():
    errors = llm_step.validate({"verdict": "ok", "n": True}, SCHEMA)
    assert any("integer" in e for e in errors)


def test_validate__unknown_keyword_is_an_error():
    with pytest.raises(ValueError, match="pattern"):
        llm_step.validate("abc", {"type": "string", "pattern": "^a"})


def test_context__reg_points_include_conditions_until_next_clause_or_section():
    text = (
        "## §1. First section\n"
        "1.1. First clause.\nCondition and exception.\n\n"
        "1.2. Last clause.\nFinal condition and exception.\n\n"
        "## §2. Next section\n"
        "2.1. Next clause.\n"
    )
    points = ai_context.reg_points(text)
    assert points["1.1"] == "1.1. First clause.\nCondition and exception."
    assert points["1.2"] == "1.2. Last clause.\nFinal condition and exception."
    assert "## §2." not in points["1.2"]


def test_context__review_resolves_delta_and_keeps_examples_out_of_sources(tmp_path, monkeypatch):
    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@example.org", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    git("init", "-q")
    (tmp_path / "AGENTS.md").write_text("Rules")
    current = tmp_path / "openspec/specs/windows/spec.md"
    current.parent.mkdir(parents=True)
    current.write_text("### Requirement: Slot booking availability (§3.4)\n")
    git("add", ".")
    git("commit", "-qm", "base")
    for path, body in {
        "openspec/changes/close/specs/windows/spec.md": "Keep the window visible (§2.5, D-10).",
        "backend/tests/test_tools.py": "# Test missing §2.99 and D-98",
        "homework/report.md": "Negative control D-99",
    }.items():
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body + "\n")
    git("add", ".")
    git("commit", "-qm", "delta and examples")
    monkeypatch.setattr(ai_context, "ROOT", tmp_path)
    ctx = ai_context.review("HEAD^", "HEAD", None)
    assert "Spec windows (current in head)" in ctx and "Slot booking availability" in ctx
    assert "\n3.4. " in ctx and "\n2.5. " in ctx and "**D-10." in ctx
    assert "Test missing §2.99 and D-98" in ctx and "Negative control D-99" in ctx
    assert "Missing clause" not in ctx and "Missing decision" not in ctx


def test_render_review__findings_are_sequential_blocks_not_a_table():
    rendered = llm_step.render_review(
        {
            "verdict": "changes_requested",
            "summary": "Needs fixes.",
            "findings": [
                {
                    "severity": "P1",
                    "file": "x.py",
                    "line": 4,
                    "problem": "Broken rule",
                    "evidence": "quoted text",
                    "basis": "§1.1",
                }
            ],
        },
        {"task": "review", "model": "test"},
    )
    assert "| Severity |" not in rendered
    assert "#### Findings" in rendered
    assert "**1. P1 — `x.py`:4**" in rendered
    assert "Evidence: «quoted text»" in rendered


def test_drop_unsupported__quote_from_the_context_survives():
    ctx = "+       me = self._user(c, user_id)\n-        old\n"
    d = {
        "verdict": "changes_requested",
        "findings": [{"evidence": "me = self._user(c, user_id)"}],
        "summary": "",
    }
    out, dropped = llm_step.drop_unsupported(d, "review", ctx)
    assert dropped == 0
    assert len(out["findings"]) == 1
    assert out["verdict"] == "changes_requested"


def test_drop_unsupported__invented_quote_is_dropped_and_verdict_becomes_needs_human():
    d = {
        "verdict": "changes_requested",
        "findings": [{"evidence": "there is no such text in the context"}],
        "summary": "",
    }
    out, dropped = llm_step.drop_unsupported(d, "review", "context without that quote")
    assert dropped == 1
    assert out["findings"] == []
    assert out["verdict"] == "needs_human"


# ---- MCP server ------------------------------------------------------------------------


def _mcp_server():
    spec = importlib.util.spec_from_file_location("sdacha_mcp_server", ROOT / "tools" / "mcp" / "server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mcp__ping_and_resource_list():
    server = _mcp_server()
    assert server.handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})["result"] == {}
    listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "resources/list"})
    uris = {r["uri"] for r in listed["result"]["resources"]}
    assert {"contract://openapi", "reglament://REG-QUEUE-2", "skill://rule-change"} <= uris
    docs = {"product://prd": "docs/product/PRD.md", "design://state-map": "design/state-map.md"}
    for uri, path in docs.items():
        assert uri in uris
        assert server.read_resource(uri) == ((ROOT / path).read_text(encoding="utf-8"), "text/markdown")


def test_mcp__task_context_resolves_ranges_and_owner_decisions():
    server = _mcp_server()
    text = server.call_tool("task_context", {"issue_text": "§3.3–3.5, D-21"})
    assert all(f"\n3.{i}. " in text for i in (3, 4, 5))
    assert "\n3.2. " not in text and "D-21." in text and "D-20." not in text
    assert "TOO_LATE" in server.call_tool("task_context", {"issue_text": "D-21"})
    assert "Missing decision D-99" in server.call_tool("task_context", {"issue_text": "D-99"})
    mixed = server.call_tool("task_context", {"issue_text": "PRD §7, design/state-map.md §1, §2.5"})
    assert "\n2.5. " in mixed and "\n7.1. " not in mixed and "\n1.1. " not in mixed


def test_mcp__draft_reglament_and_foreign_protocol_version_are_rejected():
    server = _mcp_server()
    bad_uri = server.handle(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "reglament://REG-QUEUE-3"}}
    )
    assert bad_uri["error"]["code"] == -32602
    assert bad_uri["error"]["message"].startswith("unknown edition")
    assert "'" not in bad_uri["error"]["message"]  # KeyError text without quotes
    bad_version = server.handle({"jsonrpc": "1.0", "id": 4, "method": "ping"})
    assert bad_version["error"]["code"] == -32600


def test_mcp__server_survives_an_array_instead_of_an_object():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "mcp" / "server.py")],
        input="[]\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr
    answer = json.loads(proc.stdout.splitlines()[0])
    assert answer["error"]["code"] == -32600

#!/usr/bin/env python3
"""Deterministic PR checks — before any AI step, with no model.

1. api/openapi.yaml changed → the same PR must have openspec/changes/<id>/
   (or the archive openspec/changes/archive/…). The order «spec → contract → code», AGENTS.md.
2. The contract version (info.version) is bumped if the contract changed.
3. Generated code is not edited without a contract change.
4. An oasdiff report on breaking changes (a ready file is passed via --breaking).

Writes a Markdown report to --out and returns 1 if there are errors (warnings do not fail).
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATED = ("backend/app/generated/", "frontend/src/api/schema.d.ts")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout


def version_at(ref: str) -> str | None:
    text = git("show", f"{ref}:api/openapi.yaml")
    m = re.search(r"^info:\n(?:  .*\n)*?  version:\s*['\"]?([^'\"\n]+)", text, re.M)
    return m.group(1).strip() if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--breaking", help="oasdiff breaking output (text)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    files = git("diff", "--name-only", f"{a.base}...{a.head}").split()
    contract = "api/openapi.yaml" in files
    # Exclude task ticks, deletions, blank lines and standalone HTML comment lines.
    spec_change = bool(git(
        "diff", "--ignore-blank-lines", "--ignore-space-at-eol", "--no-renames", "--diff-filter=AM",
        "--ignore-matching-lines=^[[:space:]]*(<!--.*-->)?[[:space:]]*$",
        f"{a.base}...{a.head}", "--",
        ":(glob)openspec/changes/*/specs/*/spec.md",
        ":(glob)openspec/changes/archive/*/specs/*/spec.md",
    ))
    generated = [f for f in files if f.startswith(GENERATED)]
    errors, warnings, ok = [], [], []

    if contract and not spec_change:
        errors.append("`api/openapi.yaml` changed without an added or modified OpenSpec delta "
                      "(`openspec/changes/<id>/specs/<capability>/spec.md` or its archive). "
                      "The AGENTS.md order: a spec change first, then the contract.")
    elif contract:
        ok.append("The contract changed together with an OpenSpec change.")
    if contract:
        old, new = version_at(a.base), version_at(a.head)
        if old == new:
            errors.append(f"The contract changed while `info.version` is still `{new}`.")
        else:
            ok.append(f"Contract version: `{old}` → `{new}`.")
    if generated and not contract:
        errors.append("Generated code changed without a contract change: " + ", ".join(f"`{g}`" for g in generated)
                      + ". Generated files are never edited by hand (AGENTS.md).")

    breaking = ""
    if a.breaking and Path(a.breaking).exists():
        breaking = Path(a.breaking).read_text(encoding="utf-8").strip()
    if contract:
        if breaking and "error" in breaking.lower():
            warnings.append("oasdiff found breaking contract changes — the PR description needs "
                            "an «API changes» section and the clients need regenerating.")
        elif breaking or a.breaking:
            ok.append("oasdiff: no breaking changes.")

    lines = ["### Deterministic PR checks", "",
             f"Files changed: {len(files)}; contract: {'yes' if contract else 'no'}; "
             f"OpenSpec change: {'yes' if spec_change else 'no'}.", ""]
    lines += [f"- ❌ {e}" for e in errors] + [f"- ⚠️ {w}" for w in warnings] + [f"- ✅ {o}" for o in ok]
    if not (errors or warnings or ok):
        lines.append("- ✅ The contract and generated code are untouched.")
    if breaking and contract:
        lines += ["", "<details><summary>oasdiff breaking</summary>", "", "```", breaking[:6000], "```", "</details>"]
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

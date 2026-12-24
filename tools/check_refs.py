#!/usr/bin/env python3
"""Traceability check: reglament → specs → contract.

Checks:
1. every §N.M reference in the specs, the PRD and the contract points to an existing clause of
   the reglament edition in force;
2. every requirement, including pending deltas, cites a clause or existing owner decision (D-NN);
3. every ErrorCode cites a clause or decision or is marked technical in its description;
4. every error code mentioned in the current specs exists in the contract, and vice versa — every
   non-technical contract code appears in a current scenario's THEN step.

Run: python3 tools/check_refs.py  (standard library only)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.reglament import active_text, points  # noqa: E402

SPECS = sorted((ROOT / "openspec" / "specs").glob("*/spec.md"))
DELTAS = sorted((ROOT / "openspec" / "changes").glob("*/specs/*/spec.md"))
CONTRACT = ROOT / "api" / "openapi.yaml"
PRD = ROOT / "docs" / "product" / "PRD.md"
DECISIONS = ROOT / "docs" / "product" / "owner-decisions.md"
DECISION = re.compile(r"\bD-\d+\b")


def owner_decisions() -> dict[str, str | None]:
    """Keep continuation lines. A duplicate id cannot identify an approved rule."""
    text = DECISIONS.read_text(encoding="utf-8")
    pattern = r"^(?:[ \t]*- +\*\*(D-\d+)\.|\| *(D-\d+) *\|).*(?:\n[ \t]+.*)*"
    decisions = {}
    for m in re.finditer(pattern, text, re.M):
        key = m[1] or m[2]
        decisions[key] = None if key in decisions else m[0]
    return decisions


def cited(text: str, valid: set[str] | None = None) -> set[str]:
    # A local section in a named product or design document is not a reglament clause.
    text = re.sub(r"\b(?:PRD|DESIGN|state-map)(?:\.md)?`?\s+§\s?\d+(?:\.\d+)?", "", text, flags=re.I)
    out = set()
    for m in re.finditer(r"§\s?(\d+(?:\.\d+)?)(?:\s?[–-]\s?(\d+(?:\.\d+)?))?", text):
        a, b = m.group(1), m.group(2)
        out.add(a)
        if not b:
            continue
        out.add(b)
        # Do not expand unbounded ranges supplied in an issue or a PR.
        if valid is not None and (a not in valid or b not in valid):
            continue
        if "." in a and "." in b and a.split(".")[0] == b.split(".")[0]:
            for i in range(int(a.split(".")[1]), int(b.split(".")[1]) + 1):
                out.add(f"{a.split('.')[0]}.{i}")
    return out


def main() -> int:
    reg_id, reg_text = active_text()
    valid = points(reg_text)
    decisions = owner_decisions()
    errors = [f"docs/product/owner-decisions.md: duplicate owner decision {d}"
              for d, answer in decisions.items() if answer is None]

    contract = CONTRACT.read_text(encoding="utf-8")
    for path in [*SPECS, *DELTAS, PRD, CONTRACT]:
        text = path.read_text(encoding="utf-8")
        for ref in sorted(cited(text, valid) - valid):
            errors.append(f"{path.relative_to(ROOT)}: §{ref} is not in {reg_id}")
        for d in sorted(set(DECISION.findall(text)) - decisions.keys()):
            errors.append(f"{path.relative_to(ROOT)}: missing owner decision {d}")

    spec_codes: set[str] = set()
    covered: set[str] = set()
    for spec in [*SPECS, *DELTAS]:
        text = spec.read_text(encoding="utf-8")
        # A proposed code can precede the contract. Only current specs count as coverage.
        if spec in SPECS:
            spec_codes |= set(re.findall(r"`\d{3} ([A-Z_]+)`", text))
        for block in re.split(r"^### Requirement: ", text, flags=re.M)[1:]:
            title, body = block.split("\n", 1)
            head, *scenarios = re.split(r"^#### Scenario: ", body, flags=re.M)
            if spec in SPECS:
                outcomes = re.findall(r"^- \*\*THEN\*\* .+(?:\n[ \t]+.*)*", "\n".join(scenarios), re.M)
                covered.update(re.findall(r"`\d{3} ([A-Z_]+)`", "\n".join(outcomes)))
            if not re.search(r"§\s?\d+\.\d+", head) and not DECISION.search(head):
                errors.append(f"{spec.relative_to(ROOT)}: requirement «{title}» has no clause or decision")

    enum = re.search(r"ErrorCode:\n(?:.*\n)*?\s+enum:\n((?:\s+- [A-Z_]+\n)+)", contract)
    codes = re.findall(r"- ([A-Z_]+)", enum.group(1)) if enum else []
    mapping = dict(re.findall(r"-\s+([A-Z_]+):\s*(.+)", contract))
    technical = {c for c, v in mapping.items() if v.strip() == "technical"}
    for code in codes:
        if code not in mapping:
            errors.append(f"api/openapi.yaml: code {code} is not mapped to a reglament clause")
        elif code not in technical and not cited(mapping[code], valid) and not DECISION.search(mapping[code]):
            errors.append(f"api/openapi.yaml: code {code} has no clause or decision")
    for code in sorted(spec_codes - set(codes)):
        errors.append(f"openspec: code {code} is in a scenario but not in the contract")
    for code in sorted(set(codes) - technical - covered):
        errors.append(f"api/openapi.yaml: code {code} is not covered by any OpenSpec scenario")

    for e in errors:
        print("ERROR:", e)
    print(f"{reg_id}: clauses {len(valid)}; specs {len(SPECS)}; deltas {len(DELTAS)}; error codes {len(codes)}; "
          f"trace errors {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

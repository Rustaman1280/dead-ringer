"""The Archaeologist: legacy program -> structured spec (JSON) -> Kiro-format Markdown."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from deadringer.agents.prompts import load_prompt, render
from deadringer.anatomy.copybook import strip_source
from deadringer.corpse import Corpse
from deadringer.llm import LLMError, LLMProvider


class SpecError(ValueError):
    """The model's answer is not a valid spec."""


_PARAGRAPH = re.compile(r"^ {0,3}([A-Z0-9][A-Z0-9-]*)\s*\.\s*$")


def cobol_paragraphs(source_text: str) -> list[str]:
    """Paragraph names of the PROCEDURE DIVISION, in order (area A labels ending in '.')."""
    code = strip_source(source_text).upper()
    _, sep, procedure = code.partition("PROCEDURE DIVISION")
    if not sep:
        return []
    names = []
    for line in procedure.splitlines()[1:]:
        m = _PARAGRAPH.match(line.rstrip())
        if m and m.group(1) not in ("EXIT", "GOBACK"):
            names.append(m.group(1))
    return names


# Top-level functions, and classes at any depth (old code defines classes inside try:).
_PY_UNIT = re.compile(r"^(?:def\s+([A-Za-z_]\w*)|\s*class\s+([A-Za-z_]\w*))", re.MULTILINE)


def python_units(source_text: str) -> list[str]:
    """Top-level function and class names. A regex, not `ast`: Python 2 source does not parse
    as Python 3."""
    return [fn or cls for fn, cls in _PY_UNIT.findall(source_text)]


def program_units(corpse: Corpse) -> list[str]:
    """The names rules must cite: COBOL paragraphs, or Python functions and classes."""
    text = corpse.program_source.read_text(encoding="latin-1")
    return python_units(text) if corpse.language == "python2" else cobol_paragraphs(text)


@dataclass(frozen=True)
class Spec:
    data: dict

    @property
    def program(self) -> str:
        return self.data["program"]

    @property
    def rules(self) -> list[dict]:
        return self.data["rules"]

    def to_json(self) -> str:
        return json.dumps(self.data, indent=2)


def extract_json(text: str) -> dict:
    """Take the first complete JSON object from a model answer (fences and prose tolerated)."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start = candidate.find("{")
    if start < 0:
        raise SpecError("answer contains no JSON object")
    try:
        obj, _ = json.JSONDecoder().raw_decode(candidate[start:])
    except json.JSONDecodeError as exc:
        raise SpecError(f"invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise SpecError("top-level JSON value must be an object")
    return obj


def validate_spec(data: dict, paragraphs: list[str]) -> Spec:
    problems: list[str] = []
    for key, kind in (("program", str), ("summary", str), ("files", list), ("rules", list)):
        if not isinstance(data.get(key), kind):
            problems.append(f"'{key}' must be a {kind.__name__}")
    data.setdefault("paragraphs", [])
    data.setdefault("quirks", [])
    known = {p.upper() for p in paragraphs}  # COBOL names are uppercase; compare without case
    seen: set[str] = set()
    for i, rule in enumerate(data.get("rules") or []):
        rid = rule.get("id") if isinstance(rule, dict) else None
        if not rid:
            problems.append(f"rule #{i + 1} has no id")
            continue
        if rid in seen:
            problems.append(f"duplicate rule id {rid}")
        seen.add(rid)
        for key in ("title", "when", "shall"):
            if not isinstance(rule.get(key), str) or not rule[key].strip():
                problems.append(f"{rid}: '{key}' is missing")
        sources = rule.get("source") or []
        if not sources:
            problems.append(f"{rid}: cites no source paragraph")
        unknown = [s for s in sources if known and s.upper() not in known]
        if unknown:
            problems.append(f"{rid}: unknown paragraph(s) {', '.join(unknown)}")
        rule.setdefault("edge_cases", [])
    if not data.get("rules"):
        problems.append("no rules")
    if problems:
        raise SpecError("; ".join(problems))
    return Spec(data)


def _file_table(corpse: Corpse) -> str:
    out = []
    for role, decls in (("input", corpse.inputs), ("output", corpse.outputs)):
        for d in decls:
            org = "INDEXED (given as a dump in primary-key order)" if d.indexed else d.framing
            out.append(
                f"- {d.name} ({role}, {org}), record {d.schema.name}, {d.schema.length} bytes"
            )
    return "\n".join(out)


def build_prompt(corpse: Corpse) -> tuple[str, str]:
    prompt = load_prompt("archaeologist", corpse.language)
    source = corpse.program_source.read_text(encoding="latin-1")
    copybooks = "\n".join(
        f"`{p.name}`:\n```cobol\n{p.read_text(encoding='latin-1').rstrip()}\n```"
        for d in corpse.copy_dirs
        for p in sorted(Path(d).glob("*.cpy"))
    )
    task = render(
        prompt.task,
        program=corpse.program_source.stem,
        title=corpse.title,
        adaptation=corpse.context or "(none)",
        files=_file_table(corpse),
        paragraphs="\n".join(program_units(corpse)),
        source=source.rstrip(),
        copybooks=copybooks or "(none)",
    )
    return prompt.system, task


def excavate(corpse: Corpse, llm: LLMProvider, *, attempts: int = 2) -> Spec:
    """Ask the model for a spec; on an invalid answer, retry once with the problems listed."""
    system, task = build_prompt(corpse)
    paragraphs = program_units(corpse)
    prompt = task
    last: Exception | None = None
    for _ in range(attempts):
        answer = llm.complete(system, prompt)
        try:
            return validate_spec(extract_json(answer), paragraphs)
        except SpecError as exc:
            last = exc
            prompt = (
                f"{task}\n\nYour previous answer was rejected: {exc}\n"
                "Answer again with one corrected JSON object."
            )
    raise LLMError(f"Archaeologist could not produce a valid spec: {last}")


# --- rendering ----------------------------------------------------------------------------


def render_requirements(spec: Spec) -> str:
    d = spec.data
    lines = [
        f"# Requirements Document: {d['program']}",
        "",
        "## Introduction",
        "",
        d["summary"].strip(),
        "",
        "_Excavated by the Dead Ringer Archaeologist. Each rule cites its source paragraph._",
        "",
        "## Requirements",
        "",
    ]
    for rule in d["rules"]:
        src = ", ".join(f"`{s}`" for s in rule["source"])
        lines += [
            f"### {rule['id']}: {rule['title']}",
            "",
            f"Source: {src}",
            "",
            "#### Acceptance Criteria",
            "",
            f"1. WHEN {rule['when'].strip().rstrip('.')} THEN the program SHALL "
            f"{rule['shall'].strip().rstrip('.')}.",
        ]
        for n, edge in enumerate(rule.get("edge_cases", []), start=2):
            lines.append(f"{n}. Edge case: {edge.strip()}")
        lines.append("")
    if d.get("quirks"):
        lines += ["## Quirks to preserve", ""]
        for q in d["quirks"]:
            src = ", ".join(f"`{s}`" for s in q.get("source", []))
            lines.append(f"- **{q.get('title', '')}** {q.get('detail', '').strip()} {src}".rstrip())
        lines.append("")
    return "\n".join(lines)


def render_design(spec: Spec) -> str:
    d = spec.data
    lines = [f"# Design Document: {d['program']}", "", "## Files", ""]
    lines += [
        f"- `{f.get('name')}` ({f.get('role')}): {f.get('description', '')}" for f in d["files"]
    ]
    lines += ["", "## Paragraphs", ""]
    rules_by_par: dict[str, list[str]] = {}
    for r in d["rules"]:
        for s in r["source"]:
            rules_by_par.setdefault(s.upper(), []).append(r["id"])
    for p in d.get("paragraphs", []):
        name = p.get("name", "")
        refs = ", ".join(rules_by_par.get(name.upper(), []))
        lines.append(f"- `{name}`: {p.get('purpose', '')}" + (f" ({refs})" if refs else ""))
    lines.append("")
    return "\n".join(lines)

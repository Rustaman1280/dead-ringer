"""The Exorcist: spec -> Python 3 port, and repair from Witness counterexamples."""

from __future__ import annotations

import ast
import json
import re

from deadringer.agents.archaeologist import Spec, render_requirements
from deadringer.agents.prompts import cobol_semantics, load_prompt, render
from deadringer.corpse import Corpse, FileDecl
from deadringer.llm import LLMProvider
from deadringer.witness import Counterexample


class PortError(ValueError):
    """The model's answer does not contain a usable Python file."""


def extract_python(text: str) -> str:
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", text, re.DOTALL)
    code = max(blocks, key=len) if blocks else text
    code = code.strip() + "\n"
    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise PortError(f"port is not valid Python: {exc}") from exc
    return code


def _layout(decl: FileDecl, role: str) -> str:
    if decl.indexed:
        fmt = "sequential dump of an INDEXED file: one record per line, primary-key order"
    elif decl.framing == "fixed":
        fmt = "fixed-length records, no line separators"
    else:
        fmt = "one record per line"
    rows = ["| offset | length | PIC | field |", "|---:|---:|---|---|"]
    rows += [f"| {f.offset} | {f.length} | {f.pic()} | {f.name} |" for f in decl.schema.fields]
    return f"### {decl.name} ({role}; {fmt}; record {decl.schema.length} bytes)\n\n" + "\n".join(
        rows
    )


def contract_text(corpse: Corpse) -> str:
    parts = [_layout(d, "input") for d in corpse.inputs]
    parts += [_layout(d, "output") for d in corpse.outputs]
    parts.append(
        "Line-oriented files may have trailing spaces stripped; pad each line to the record "
        "length when reading. Signed DISPLAY numbers use a trailing overpunch: the last digit "
        "of a negative number is stored as 'p'..'y' for 0..9 (GnuCOBOL ASCII)."
    )
    return "\n\n".join(parts)


def build_prompt(corpse: Corpse, spec: Spec) -> tuple[str, str]:
    prompt = load_prompt("exorcist")
    system = render(prompt.system, semantics=cobol_semantics())
    env = ", ".join(sorted({*corpse.env, "RINGER_CLOCK"})) or "(none)"
    task = render(
        prompt.task,
        program=spec.program,
        spec=render_requirements(spec),
        contract=contract_text(corpse),
        env=env,
    )
    return system, task


def describe_counterexample(cx: Counterexample) -> str:
    inputs = json.dumps(cx.inputs, indent=1)
    diffs = []
    for m in cx.mismatches:
        if m.kind == "value":
            diffs.append(f"- {m.file}[{m.record}].{m.field}: original={m.old!r} port={m.new!r}")
        else:
            diffs.append(f"- {m.kind} {m.file or ''}: original={m.old!r} port={m.new!r}")
    return (
        f"Input records (per file):\n```json\n{inputs}\n```\n\n"
        f"Original program: {cx.old}. Port: {cx.new}.\n\nDifferences:\n" + "\n".join(diffs)
    )


def exorcise(corpse: Corpse, spec: Spec, llm: LLMProvider) -> str:
    system, task = build_prompt(corpse, spec)
    return extract_python(llm.complete(system, task, max_tokens=12000))


def repair(corpse: Corpse, spec: Spec, llm: LLMProvider, previous: str, cx: Counterexample) -> str:
    system, _ = build_prompt(corpse, spec)
    prompt = load_prompt("exorcist-repair")
    task = render(
        prompt.task,
        program=spec.program,
        counterexample=describe_counterexample(cx),
        previous=previous.rstrip(),
    )
    # The original task (spec + contract) is repeated so the repair is self-contained.
    _, original_task = build_prompt(corpse, spec)
    return extract_python(llm.complete(system, f"{original_task}\n\n{task}", max_tokens=12000))

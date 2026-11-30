"""Load the shared prompt files in /prompts (also used by the Kiro Crew agents)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]


def prompts_dir() -> Path:
    return Path(os.environ.get("RINGER_PROMPTS_DIR", _REPO / "prompts"))


def steering_dir() -> Path:
    return Path(os.environ.get("RINGER_STEERING_DIR", _REPO / ".kiro" / "steering"))


@dataclass(frozen=True)
class Prompt:
    system: str
    task: str


_SECTION = re.compile(r"^# .+\((system|task)\)\s*$", re.MULTILINE)


def load_prompt(name: str, language: str = "cobol") -> Prompt:
    """A prompt file has `# X (system)` and/or `# X (task)` sections.

    COBOL prompts live in prompts/; other languages in prompts/<language>/ (falling back to the
    shared file when a language has no variant).
    """
    path = prompts_dir() / language / f"{name}.md"
    if language == "cobol" or not path.exists():
        path = prompts_dir() / f"{name}.md"
    text = path.read_text()
    parts: dict[str, str] = {}
    matches = list(_SECTION.finditer(text))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        parts[m.group(1)] = text[m.end() : end].strip()
    return Prompt(system=parts.get("system", ""), task=parts.get("task", ""))


def render(template: str, **values: str) -> str:
    """Replace `{name}` for the given names only, so JSON braces in prompts are left alone."""
    pattern = re.compile(r"\{(" + "|".join(map(re.escape, values)) + r")\}") if values else None
    return pattern.sub(lambda m: values[m.group(1)], template) if pattern else template


SEMANTICS_STEERING = {"cobol": "cobol-semantics.md", "python2": "python2-semantics.md"}


def cobol_semantics() -> str:
    return semantics("cobol")


def semantics(language: str) -> str:
    """The language's semantics steering doc, without front matter: the same rules Kiro follows
    while developing are given to the Exorcist at runtime."""
    text = (steering_dir() / SEMANTICS_STEERING[language]).read_text()
    if text.startswith("---"):
        text = text.split("---", 2)[2]
    return text.strip()

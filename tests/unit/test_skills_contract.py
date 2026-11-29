"""The project's own skill, and every document that names a nox session, stay true.

A skill is read by an agent *before* it decides whether to load the file, so two
things have to hold mechanically:

* the frontmatter is what the loader expects — ``name`` equal to the directory,
  lowercase and hyphenated, and a ``description`` under 1024 characters that says
  *when* to use the skill ("Use when asked to ...");
* the commands the prose promises still exist. A command renamed in ``noxfile.py``
  and not in ``AGENTS.md`` sends the next reader confidently in the wrong direction,
  so every ``nox -s <name>`` in the documents below is checked against the sessions
  the noxfile actually defines (aliases included).

What no test can check is whether the *domain notes* are still true. That is why the
skill is updated in the same commit as the behaviour it describes.
"""

from __future__ import annotations

import pathlib
import re
from typing import Any

import pytest

pytestmark = pytest.mark.unit

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
NOXFILE = ROOT / "noxfile.py"

#: Documents that quote session names, and so must not name one that does not exist.
SESSION_DOCUMENTS = (
    "skills/README.md",
    "skills/lauren-di/SKILL.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "README.md",
    "llms.txt",
    ".github/workflows/tests.yml",
    ".github/workflows/lint.yml",
    ".github/workflows/docs.yml",
    ".github/workflows/release.yml",
    ".pre-commit-config.yaml",
)

_FRONTMATTER = re.compile(r"\A---\n(?P<body>.*?)\n---\n", re.DOTALL)
_SESSION_DEFINITION = re.compile(
    r"^@nox\.session\((?P<options>[^)]*)\)\s*\ndef\s+(?P<function>\w+)", re.MULTILINE
)
_SESSION_NAME = re.compile(r"""name\s*=\s*["'](?P<name>[^"']+)["']""")
_NOX_INVOCATION = re.compile(r"\bnox\s+-s\s+(?P<names>[a-z_]+(?:[ \t]+[a-z_]+)*)")


def _defined_sessions() -> set[str]:
    names: set[str] = set()
    for match in _SESSION_DEFINITION.finditer(NOXFILE.read_text(encoding="utf-8")):
        explicit = _SESSION_NAME.search(match.group("options"))
        names.add(explicit.group("name") if explicit else match.group("function"))
    return names


def _frontmatter(path: pathlib.Path) -> dict[str, str]:
    """``key: value`` pairs of the frontmatter; values may be double-quoted."""
    match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
    assert match is not None, f"{path.relative_to(ROOT)} has no `---` frontmatter block"
    fields: dict[str, str] = {}
    for line in match.group("body").splitlines():
        key, separator, value = line.partition(":")
        assert separator, f"{path.relative_to(ROOT)}: frontmatter line without a key: {line!r}"
        fields[key.strip()] = value.strip().strip('"')
    return fields


def _skill_files() -> list[pathlib.Path]:
    return sorted(SKILLS.glob("*/SKILL.md"))


def test_the_skills_directory_has_its_contract_and_at_least_one_skill() -> None:
    assert (SKILLS / "README.md").is_file(), "skills/README.md (the contract) is missing"
    assert _skill_files(), "skills/ holds no <name>/SKILL.md"
    assert (SKILLS / "lauren-di" / "SKILL.md").is_file(), "the project's own skill is missing"


@pytest.mark.parametrize("skill", _skill_files(), ids=lambda path: path.parent.name)
def test_a_skills_frontmatter_names_it_and_says_when_to_use_it(skill: pathlib.Path) -> None:
    fields = _frontmatter(skill)
    directory = skill.parent.name

    assert fields.get("name") == directory, (
        f"{skill.relative_to(ROOT)}: name {fields.get('name')!r} != directory {directory!r}"
    )
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", directory), (
        f"{directory!r} is not lowercase and hyphen-separated"
    )
    description = fields.get("description", "")
    assert description, f"{skill.relative_to(ROOT)} has no description"
    assert len(description) <= 1024, f"description is {len(description)} characters, cap is 1024"
    assert re.search(r"\bUse when\b", description), (
        'the description never says *when* to use the skill ("Use when asked to ..."): that '
        "sentence is the only thing an agent reads before deciding to load the file"
    )


def test_the_project_skill_has_real_domain_notes_not_placeholders() -> None:
    """The scaffolder leaves a "to fill in" section; shipping it unfilled is the defect."""
    text = (SKILLS / "lauren-di" / "SKILL.md").read_text(encoding="utf-8")
    assert "to fill in" not in text.lower(), "SKILL.md still carries the scaffold placeholder"
    for heading in ("### The public surface", "### Invariants a plausible change could break"):
        assert heading in text, f"SKILL.md lost its {heading!r} section"


def test_skills_carry_no_absolute_paths_or_hosts() -> None:
    """A skill is committed and shared (rule 5 of ``skills/README.md``)."""
    for path in [SKILLS / "README.md", *_skill_files()]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(?<![\w.])/(?:root|home|Users)/", text), (
            f"{path.relative_to(ROOT)} contains an absolute local path"
        )
        assert not re.search(r"https?://", text), f"{path.relative_to(ROOT)} links to a host"


def test_the_skill_names_the_gate_the_project_actually_has(noxfile: Any) -> None:
    text = (SKILLS / "lauren-di" / "SKILL.md").read_text(encoding="utf-8")
    assert "uv run nox" in text
    for session in noxfile.nox.options.sessions:
        assert f"`{session}`" in text, f"the skill's description of the gate omits {session!r}"


@pytest.mark.parametrize("document", SESSION_DOCUMENTS)
def test_every_session_a_document_names_exists(document: str) -> None:
    path = ROOT / document
    assert path.is_file(), f"{document} is missing"
    defined = _defined_sessions()
    unknown: list[str] = []
    for invocation in _NOX_INVOCATION.finditer(path.read_text(encoding="utf-8")):
        for name in invocation.group("names").split():
            if name not in defined:
                unknown.append(name)
    assert not unknown, (
        f"{document} names nox sessions that noxfile.py does not define: {sorted(set(unknown))}"
    )

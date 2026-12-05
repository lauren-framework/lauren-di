"""The nox sessions must *add* command-line arguments, never replace them.

Regression guard for a CI hole that passed review once already. ``coverage``
was written as ``args = session.posargs or [defaults]``, so the workflow's
``nox -s coverage -- --cov-report=xml`` dropped ``--cov`` and ``--cov-branch``
entirely: pytest ran with no coverage plugin active, no ``coverage.xml`` was
written, and the ``fail_under`` gate could not fire. The job went green while
measuring nothing.

The same shape hid three more bugs, all covered here:

* ``tests_unit``/``tests_integration`` (and their ``unit``/``integration``
  aliases) selected a test *path*, so ``nox -s tests_unit -- -q`` ran the whole
  suite, integration tests included;
* ``docs`` dropped ``--strict``, so a doc warning stopped being an error;
* ``release_test`` proved the wheel by importing from the repository root,
  where a ``./lauren_di`` checkout directory shadowed site-packages, so the check
  passed even for an empty wheel (the src layout removes that directory, and the
  proof still runs from a scratch directory).

These tests drive the real session functions with a recording stand-in for
``nox.Session``, which keeps them fast and keeps ``nox`` out of the import
graph of the library itself.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys
from typing import Any

import pytest

NOXFILE = pathlib.Path(__file__).resolve().parents[2] / "noxfile.py"

pytestmark = pytest.mark.unit


class FakeSession:
    """Just enough of ``nox.Session`` to record what a session would run."""

    #: Declared, deliberately not assigned: ``prds_evidence`` reads ``session.python``
    #: with a default, and the one test that cares assigns it.
    python: str

    def __init__(self, *posargs: str) -> None:
        self.posargs = list(posargs)
        self.commands: list[list[str]] = []
        self.chdirs: list[pathlib.Path] = []
        self.logs: list[str] = []
        self.installs: list[list[str]] = []
        #: What ``run(..., silent=True)`` returns, for the sessions that read output.
        self.output: str | None = None

    def install(self, *args: Any, **kwargs: Any) -> None:
        """Record the request: a session that forgets a dependency must be visible."""
        self.installs.append([str(arg) for arg in args])

    def run(self, *args: Any, **kwargs: Any) -> str | None:
        self.commands.append([str(arg) for arg in args])
        return self.output if kwargs.get("silent") else None

    def log(self, message: str = "") -> None:
        self.logs.append(message)

    def error(self, message: str) -> None:
        raise AssertionError(message)

    def chdir(self, path: Any) -> None:
        self.chdirs.append(pathlib.Path(path))


def only(session: FakeSession, program: str) -> list[str]:
    """The single command ``session`` recorded for ``program``."""
    commands = [command for command in session.commands if command[0] == program]
    assert len(commands) == 1, f"expected one {program} command, got {commands}"
    return commands[0]


@pytest.fixture()
def no_install(monkeypatch: pytest.MonkeyPatch, noxfile: Any) -> None:
    """Skip the editable install; it is not what these tests assert."""
    monkeypatch.setattr(noxfile, "_install_package", lambda *args, **kwargs: None)


def _fail_under() -> str:
    """The floor as ``pyproject.toml`` states it: the one number every gate shares."""
    config = (NOXFILE.parent / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r"^fail_under\s*=\s*(\d+(?:\.\d+)?)", config, re.MULTILINE)
    assert match is not None, "pyproject.toml has no [tool.coverage.report] fail_under"
    return match.group(1)


def base_coverage(*reports: str) -> list[str]:
    """The unconditional prefix of a measured run, up to where ``posargs`` start."""
    return [
        "pytest",
        "--cov=lauren_di",
        "--cov-branch",
        # The floor is enforced by pytest-cov as well as by `coverage report`, so a
        # bare `pytest --cov` and the session refuse the same number.
        f"--cov-fail-under={_fail_under()}",
        "--cov-report=term-missing",
        *reports,
        "-q",
        # Parity needs an external checkout, so it is excluded from the measurement:
        # the gate has to give the same answer in CI as on a developer's machine.
        "--ignore=tests/parity",
    ]


#: The two sessions that measure: ``coverage`` writes every report, ``tests`` the
#: XML one CI uploads. Both enforce the same floor, and neither can lose ``--cov``.
MEASURING_SESSIONS = {
    "coverage": ("--cov-report=xml", "--cov-report=html"),
    "tests": ("--cov-report=xml",),
}


@pytest.mark.parametrize("session_name", sorted(MEASURING_SESSIONS))
@pytest.mark.parametrize(
    "posargs",
    [
        (),
        ("--cov-report=xml",),
        ("--cov-fail-under=99",),
        ("-k", "scope"),
    ],
)
def test_measuring_sessions_always_measure(
    noxfile: Any, no_install: None, session_name: str, posargs: tuple[str, ...]
) -> None:
    session = FakeSession(*posargs)

    getattr(noxfile, session_name)(session)

    command = only(session, "pytest")
    expected = base_coverage(*MEASURING_SESSIONS[session_name])
    # The measuring flags are unconditional and come first ...
    assert command[: len(expected)] == expected
    # ... and user arguments are appended, so an explicit override still wins
    # over pytest-cov's copy of the floor (`coverage report` still enforces it).
    assert command[len(expected) :] == list(posargs)


def test_coverage_xml_is_requestable_without_losing_coverage(
    noxfile: Any, no_install: None
) -> None:
    session = FakeSession("--cov-report=xml")

    noxfile.coverage(session)

    command = only(session, "pytest")
    assert "--cov=lauren_di" in command
    assert "--cov-report=xml" in command


def test_coverage_writes_every_report_ci_and_a_developer_read(
    noxfile: Any, no_install: None
) -> None:
    """Terminal, XML and HTML, unconditionally: ``nox -s coverage`` is the report session."""
    session = FakeSession()

    noxfile.coverage(session)

    command = only(session, "pytest")
    for flag in ("--cov-report=term-missing", "--cov-report=xml", "--cov-report=html"):
        assert flag in command, f"`nox -s coverage` lost {flag}"


@pytest.mark.parametrize("session_name", sorted(MEASURING_SESSIONS))
def test_coverage_enforces_the_threshold_itself(
    noxfile: Any, no_install: None, session_name: str
) -> None:
    """The floor is checked by ``coverage report``, not trusted from pytest-cov.

    With pytest 9 and pytest-cov 7.1.0 the plugin prints
    "FAIL Required test coverage of 76% not reached" and still exits 0, so a
    session that relied on that exit status was green while under the bar.
    """
    session = FakeSession()

    getattr(noxfile, session_name)(session)

    command = only(session, "coverage")
    assert command[:3] == ["coverage", "report", "--format=total"]
    assert f"--fail-under={_fail_under()}" in command


def test_coverage_threshold_is_derived_from_pyproject(noxfile: Any) -> None:
    """The number and the precision come from ``pyproject.toml``, not a literal."""
    config = (NOXFILE.parent / "pyproject.toml").read_text(encoding="utf-8")
    fail_under = re.search(r"^fail_under\s*=\s*(\d+(?:\.\d+)?)", config, re.MULTILINE)
    precision = re.search(r"^precision\s*=\s*(\d+)", config, re.MULTILINE)
    assert fail_under is not None and precision is not None

    flags = noxfile._coverage_threshold_flags()

    assert f"--fail-under={fail_under.group(1)}" in flags
    # Precision is part of the gate: `coverage report --fail-under` compares the
    # *displayed* total, so at precision 0 a total of 75.55 reads as 76.
    assert f"--precision={precision.group(1)}" in flags


def test_coverage_threshold_refuses_to_default(
    noxfile: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A missing ``fail_under`` raises: defaulting to 0 would enforce nothing."""
    (tmp_path / "pyproject.toml").write_text("[tool.coverage.report]\nprecision = 2\n")
    monkeypatch.setattr(noxfile, "ROOT", tmp_path)

    with pytest.raises(RuntimeError, match="fail_under"):
        noxfile._coverage_threshold_flags()


@pytest.mark.parametrize(
    ("session_name", "subset"),
    [
        ("tests_unit", "unit"),
        ("tests_integration", "integration"),
        # The pre-standard spellings stay as aliases and must select the same tree.
        ("unit", "unit"),
        ("integration", "integration"),
    ],
)
def test_subset_sessions_keep_their_selector(
    noxfile: Any, no_install: None, session_name: str, subset: str
) -> None:
    session = FakeSession("-q")

    getattr(noxfile, session_name)(session)

    command = only(session, "pytest")
    expected_path = str(noxfile.TESTS_DIR / subset)
    assert expected_path in command, f"{session_name} lost its test path"
    assert command[-1] == "-q"
    assert not any(arg.startswith("--cov") for arg in command), (
        f"{session_name} is the no-coverage inner loop but measured coverage"
    )


def test_docs_is_always_strict(noxfile: Any, no_install: None) -> None:
    session = FakeSession("--verbose")

    noxfile.docs(session)

    command = only(session, "mkdocs")
    assert command[:3] == ["mkdocs", "build", "--strict"]
    assert command[-1] == "--verbose"


def test_docs_installs_the_docs_extra_not_a_second_requirements_file(
    noxfile: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One home for the MkDocs toolchain: the ``docs`` extra in ``pyproject.toml``."""
    requested: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        noxfile, "_install_package", lambda session, *extras: requested.append(extras)
    )

    noxfile.docs(FakeSession())

    assert requested == [("docs",)]
    assert not (NOXFILE.parent / "docs-requirements.txt").exists(), (
        "docs-requirements.txt is back beside the `docs` extra: two lists of the same "
        "tools will disagree"
    )


def test_release_test_proves_the_wheel_outside_the_checkout(
    noxfile: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "lauren_di-0.1.0-py3-none-any.whl").write_bytes(b"")
    monkeypatch.setattr(noxfile, "DIST_DIR", dist)
    monkeypatch.setattr(noxfile, "build_check", lambda session: None)
    session = FakeSession()

    noxfile.release_test(session)

    assert session.chdirs, "the wheel proof must leave the repository root"
    assert session.chdirs[0] != noxfile.ROOT, "importing from the root must not find the checkout"
    assert session.chdirs[-1] == noxfile.ROOT, "the session must restore its working directory"

    proof = only(session, "python")[-1]
    assert "site-packages" in proof, "the proof must reject the source tree"
    assert "py.typed" in proof, "the proof must assert package data survived the wheel"


# ---------------------------------------------------------------------------
# Interpreter declarations: noxfile, CI matrix and packaging metadata agree
# ---------------------------------------------------------------------------
WORKFLOWS_DIR = NOXFILE.parent / ".github" / "workflows"
PYPROJECT = NOXFILE.parent / "pyproject.toml"

_MATRIX = re.compile(r"^\s*python:\s*\[(?P<items>[^\]]*)\]\s*$", re.MULTILINE)
_PIN = re.compile(r'^\s*python-version:\s*"(?P<version>\d+\.\d+)"\s*$', re.MULTILINE)


def ci_matrix() -> list[str]:
    """The interpreter list of the tests workflow's matrix."""
    text = (WORKFLOWS_DIR / "tests.yml").read_text(encoding="utf-8")
    matches = _MATRIX.findall(text)
    assert len(matches) == 1, f"expected one `python: [...]` matrix in tests.yml, found {matches}"
    return [item.strip().strip("\"'") for item in matches[0].split(",") if item.strip()]


def ci_pins() -> dict[str, list[str]]:
    """Every literal ``python-version`` pin in ``.github/workflows``, per file."""
    pins: dict[str, list[str]] = {}
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        found = _PIN.findall(workflow.read_text(encoding="utf-8"))
        if found:
            pins[workflow.name] = found
    return pins


def declared_classifiers() -> set[str]:
    """The ``X.Y`` interpreters ``pyproject.toml`` claims as classifiers."""
    return set(
        re.findall(
            r'"Programming Language :: Python :: (\d+\.\d+)"',
            PYPROJECT.read_text(encoding="utf-8"),
        )
    )


def test_ci_matrix_is_exactly_the_supported_interpreters(noxfile: Any) -> None:
    """Baseline B-5: the matrix stopped at 3.13 while G5 promised 3.10-3.14."""
    assert ci_matrix() == noxfile.SUPPORTED_PYTHONS


def test_primary_python_is_the_newest_supported_interpreter(noxfile: Any) -> None:
    assert noxfile.SUPPORTED_PYTHONS[-1] == noxfile.PRIMARY_PYTHON


def test_every_single_version_ci_job_runs_the_primary_python(noxfile: Any) -> None:
    """``PRIMARY_PYTHON`` only means something if the non-matrix CI jobs agree."""
    pins = ci_pins()
    assert pins, "no literal `python-version` pin found in .github/workflows"
    for workflow, versions in pins.items():
        assert set(versions) == {noxfile.PRIMARY_PYTHON}, (
            f"{workflow} pins {sorted(set(versions))}, but noxfile.PRIMARY_PYTHON is "
            f"{noxfile.PRIMARY_PYTHON!r}"
        )


def test_pyproject_declares_a_classifier_for_every_supported_interpreter(noxfile: Any) -> None:
    """Baseline B-16: nothing tied the classifiers to the interpreters we run."""
    assert declared_classifiers() == set(noxfile.SUPPORTED_PYTHONS)


def test_the_python_floor_is_the_oldest_supported_interpreter(noxfile: Any) -> None:
    match = re.search(
        r'^requires-python\s*=\s*"(?P<spec>[^"]+)"',
        PYPROJECT.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert match is not None, "pyproject.toml declares no `requires-python`"
    assert match.group("spec") == f">={noxfile.SUPPORTED_PYTHONS[0]}"


# ---------------------------------------------------------------------------
# Session <-> CI parity: a gate CI does not run is not a gate
# ---------------------------------------------------------------------------
#: Sessions that are deliberately outside ``nox -s ci``, each with the reason.
#: The aggregator cannot run itself, ``clean`` verifies nothing, mutating sessions
#: (``format``) are not gates, and the subset and alias sessions repeat work the
#: ``tests`` and ``build_check`` gates already do. ``release_test`` belongs to
#: ``release.yml``, which publishes and therefore never runs on a pull request.
OUTSIDE_THE_AGGREGATOR = {
    "ci": "the aggregator cannot run itself",
    "clean": "local hygiene: it removes artefacts and asserts nothing",
    "release_test": "release.yml only: it builds and can upload, so it is not a PR gate",
    "format": "mutating: it rewrites the tree, so it fixes and never gates",
    "format_check": "hook-only: `lint` already runs the identical `ruff format --check`",
    "build": "`build_check` builds from a clean dist/ and then validates it",
    "tests_unit": "inner-loop subset: the `tests` gate runs the whole suite under the floor",
    "tests_integration": "inner-loop subset: the `tests` gate runs the whole suite under the floor",
    "unit": "alias of tests_unit (the pre-standard name)",
    "integration": "alias of tests_integration (the pre-standard name)",
}

_SESSION_DEFINITION = re.compile(
    r"^@nox\.session\((?P<options>[^)]*)\)\s*\ndef\s+(?P<function>\w+)", re.MULTILINE
)
_SESSION_NAME = re.compile(r"""name\s*=\s*["'](?P<name>[^"']+)["']""")
_RUN_STEP = re.compile(r"^\s*-?\s*run:\s*(?P<command>.*)$")
_NOX_SESSION = re.compile(r"\bnox\s+-s\s+(?P<names>[^\s`]+)")
_BYPASSES_A_SESSION = re.compile(r"^(pytest|mypy|ty|ruff|mkdocs|twine|coverage|prek)\b")
_JOB = re.compile(r"^  (?P<name>[A-Za-z0-9_-]+):\s*$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def defined_sessions() -> set[str]:
    """Every session ``noxfile.py`` defines, under the name ``nox -s`` uses."""
    names: set[str] = set()
    for match in _SESSION_DEFINITION.finditer(NOXFILE.read_text(encoding="utf-8")):
        explicit = _SESSION_NAME.search(match.group("options"))
        names.add(explicit.group("name") if explicit else match.group("function"))
    return names


def ci_plan_sessions(noxfile: Any) -> list[str]:
    """The sessions ``nox -s ci`` runs, in order, read from the real aggregator."""
    session = FakeSession()

    noxfile.ci(session)

    assert session.commands, "ci ran nothing at all"
    names: list[str] = []
    for command in session.commands:
        assert "-s" in command, f"ci ran something that is not a nox session: {command}"
        names.append(command[command.index("-s") + 1])
    return names


def workflow_session_invocations() -> dict[str, set[str]]:
    """The sessions each workflow's ``run:`` steps invoke, per workflow file."""
    invocations: dict[str, set[str]] = {}
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        found: set[str] = set()
        for line in workflow.read_text(encoding="utf-8").splitlines():
            step = _RUN_STEP.match(line)
            if step is None:
                continue
            for invocation in _NOX_SESSION.finditer(step.group("command")):
                for name in invocation.group("names").split():
                    if name.startswith("-"):
                        break  # `nox -s tests -- -q`: everything after `--` is pytest's
                    found.add(name.rstrip(","))
        invocations[workflow.name] = found
    return invocations


def ci_jobs() -> dict[str, str]:
    """``<workflow>:<job>`` → the job's body, for every workflow with a jobs block."""
    jobs: dict[str, str] = {}
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        current: str | None = None
        body: list[str] = []
        in_jobs = False
        for line in workflow.read_text(encoding="utf-8").splitlines():
            if line == "jobs:":
                in_jobs = True
                continue
            if not in_jobs:
                continue
            if line and not line.startswith(" "):
                break  # a new top-level key ends the jobs block
            job = _JOB.match(line)
            if job is not None:
                if current is not None:
                    jobs[f"{workflow.name}:{current}"] = "\n".join(body)
                current, body = job.group("name"), []
                continue
            if current is not None:
                body.append(line)
        if current is not None:
            jobs[f"{workflow.name}:{current}"] = "\n".join(body)
    return jobs


def test_every_session_the_aggregator_runs_is_defined(noxfile: Any) -> None:
    """``nox -s ci`` must not name a session that does not exist."""
    defined = defined_sessions()
    unknown = [name for name in ci_plan_sessions(noxfile) if name not in defined]
    assert not unknown, f"nox -s ci runs {unknown}, which noxfile.py does not define"


def test_every_session_the_aggregator_runs_has_a_ci_job(noxfile: Any) -> None:
    """A session absent from CI fails: nothing would ever run it."""
    plan = ci_plan_sessions(noxfile)
    invoked = set().union(*workflow_session_invocations().values())
    missing = [name for name in plan if name not in invoked]
    assert not missing, (
        f"nox -s ci runs {missing}, but no workflow in .github/workflows has a job "
        "for them: the gate is documented, not enforced"
    )


def test_every_workflow_session_is_a_defined_session() -> None:
    """A workflow that invokes a session noxfile.py does not define is a red job."""
    defined = defined_sessions()
    unknown = sorted(
        f"{workflow}:{name}"
        for workflow, names in workflow_session_invocations().items()
        for name in names
        if name not in defined
    )
    assert not unknown, f"these workflow steps run undefined sessions: {unknown}"


def test_no_defined_session_escapes_the_aggregator(noxfile: Any) -> None:
    """Adding a session forces a decision: wire it into ``ci`` or declare why not."""
    plan = set(ci_plan_sessions(noxfile))
    orphans = sorted(defined_sessions() - plan - set(OUTSIDE_THE_AGGREGATOR))
    assert not orphans, (
        f"{orphans} are defined but neither run by `nox -s ci` nor listed in "
        "OUTSIDE_THE_AGGREGATOR with a reason: a new gate must be wired, not left "
        "to be discovered"
    )


def test_workflow_only_sessions_are_the_declared_exceptions(noxfile: Any) -> None:
    """Every session CI runs outside the aggregator has a written reason."""
    plan = set(ci_plan_sessions(noxfile))
    invoked = set().union(*workflow_session_invocations().values())
    undeclared = sorted(invoked - plan - set(OUTSIDE_THE_AGGREGATOR))
    assert not undeclared, (
        f"CI runs {undeclared} but `nox -s ci` does not, and no reason is recorded "
        "in OUTSIDE_THE_AGGREGATOR: `nox -s ci` would stop being 'everything CI runs'"
    )


#: Jobs whose whole purpose is release *logic* rather than a check a developer could
#: run: asserting that the pushed tag equals ``project.version`` needs the workflow's
#: own ``GITHUB_REF``, which no local session has.
JOBS_WITHOUT_A_SESSION = {
    "release.yml:verify": "compares the pushed tag with project.version; it reads GITHUB_REF",
}


def test_every_ci_job_runs_a_session() -> None:
    """A CI job with no session fails: the job's work must go through nox."""
    for job, body in ci_jobs().items():
        if job in JOBS_WITHOUT_A_SESSION:
            continue
        commands = [
            match.group("command").strip()
            for line in body.splitlines()
            if (match := _RUN_STEP.match(line)) is not None
        ]
        if not commands:
            continue  # a job made only of `uses:` steps (deploy, publish) has nothing to route
        assert any(_NOX_SESSION.search(command) for command in commands), (
            f"{job} runs shell commands but never `nox -s`: {commands}"
        )


def test_no_ci_job_bypasses_its_session() -> None:
    """A job that calls the tool directly has no session to keep in step."""
    for job, body in ci_jobs().items():
        for line in body.splitlines():
            step = _RUN_STEP.match(line)
            if step is None:
                continue
            command = step.group("command").strip()
            if command in {"", "|", ">", "|-", ">-"}:
                continue  # a block scalar: the body is shell, checked by its session
            assert not _BYPASSES_A_SESSION.match(command), (
                f"{job} calls `{command}` directly instead of `nox -s <session>`: the "
                "workflow and the task runner would drift apart"
            )


def test_the_parity_job_pins_the_checkout_the_session_measures(noxfile: Any) -> None:
    """The CI clone must land where ``tests/parity`` looks, at a pinned commit."""
    body = ci_jobs()["tests.yml:parity"]
    assert "nox -s parity" in body, "the parity job does not run the parity session"
    sha = re.search(r"^\s*REFERENCE_SHA:\s*(?P<sha>\S+)\s*$", body, re.MULTILINE)
    assert sha is not None, "the parity job clones the reference without pinning a commit"
    assert _COMMIT.match(sha.group("sha")), (
        f"REFERENCE_SHA is {sha.group('sha')!r}, not a full 40-character commit id: a "
        "branch or tag moves, and MC-32 pins the build"
    )
    assert noxfile.REFERENCE_DIR.name in body, (
        f"the job clones into a path that is not {noxfile.REFERENCE_DIR.name!r}, which "
        "is where tests/parity/conftest.py looks for the checkout"
    )


def test_the_matrix_job_runs_one_interpreter_per_job() -> None:
    """A matrix job must narrow ``tests`` to the interpreter it installed.

    ``nox -s tests`` expands to every supported interpreter, so a job that runs
    it plainly measures whichever interpreters happen to be on the runner and
    reports the first one's result under the version in its name — the CI log
    showed a `tests - py3.10` job running the 3.14 session.
    """
    body = ci_jobs()["tests.yml:tests"]
    assert "--python ${{ matrix.python }}" in body, (
        "the matrix job runs `nox -s tests` without `--python`, so it expands to "
        "every supported interpreter instead of the one this job installed"
    )


# ---------------------------------------------------------------------------
# The PRD corpus gate: a check nobody runs is not a check
# ---------------------------------------------------------------------------
ROOT = NOXFILE.parent
PRD_DIR = ROOT / "prds"
PRD_CHECK = PRD_DIR / "check_consistency.py"
#: The throwaway probes behind the ``E-nnn`` citations, plus their transcripts.
#: Cited evidence, not scratch: excluded from ruff, never reformatted.
EVIDENCE_DIR = PRD_DIR / "evidence"
#: The recorded audit of those ids — what is cited, what each probe emits, and
#: the difference. ``prds/evidence/run_all.py`` writes it and fails on drift.
IDS_JSON = EVIDENCE_DIR / "output" / "ids.json"


def test_the_prds_session_runs_the_consistency_check(noxfile: Any) -> None:
    """``nox -s prds`` must actually execute ``prds/check_consistency.py``.

    Before goal #36 the eight checks in that script ran only when a human typed
    the command, which is how a silent off-by-one survived in
    ``prds/evidence/01-conformance-baseline.md``: nothing in CI could see it.
    """
    assert noxfile.PRDS_CHECK.is_file(), f"{noxfile.PRDS_CHECK} is missing"

    session = FakeSession()

    noxfile.prds(session)

    command = only(session, "python")
    assert command[1] == str(noxfile.PRDS_CHECK)


def test_the_prds_session_forwards_posargs(noxfile: Any) -> None:
    """Arguments are appended, never substituted (the shape this file guards)."""
    session = FakeSession("--verbose")

    noxfile.prds(session)

    assert only(session, "python")[2:] == ["--verbose"]


def test_the_prds_gate_is_wired_into_both_the_aggregator_and_ci(noxfile: Any) -> None:
    """Dropping the session from *either* side must fail here, not in review.

    The generic parity tests above already cover both directions; this one names
    the PRD corpus gate explicitly so the intent survives a refactor of those.
    """
    assert "prds" in ci_plan_sessions(noxfile), (
        "`nox -s ci` no longer runs the `prds` session: the corpus checker would "
        "be back to running only when someone remembers it"
    )
    invoked = set().union(*workflow_session_invocations().values())
    assert "prds" in invoked, (
        "no workflow in .github/workflows runs `nox -s prds`: the session would be "
        "green locally and never execute in CI"
    )
    jobs = sorted(name for name, body in ci_jobs().items() if "nox -s prds" in body)
    assert jobs, "no CI job body contains `nox -s prds`"


# ---------------------------------------------------------------------------
# The evidence gate: the E-nnn citation chain, re-audited instead of assumed
# ---------------------------------------------------------------------------


def test_the_prds_evidence_session_runs_the_check_gate(noxfile: Any) -> None:
    """``nox -s prds_evidence`` must run ``run_all.py`` in its *gate* mode.

    ``--check`` is what makes the run an audit: without it the script *records*,
    overwriting the transcripts it is supposed to compare. Before goal #48 no
    session, job or test ran this at all, so a reformatted probe or an edited
    transcript invalidated a citation silently.
    """
    assert noxfile.PRDS_EVIDENCE_RUN_ALL.is_file(), f"{noxfile.PRDS_EVIDENCE_RUN_ALL} is missing"

    session = FakeSession()

    noxfile.prds_evidence(session)

    command = only(session, "python")
    assert command[1] == str(noxfile.PRDS_EVIDENCE_RUN_ALL)
    assert command[2] == "--check", (
        "the evidence session no longer passes `--check`: it would re-record the "
        "transcripts instead of auditing them, so drift could never be reported"
    )


def test_the_prds_evidence_session_forwards_posargs_without_displacing_the_gate(
    noxfile: Any,
) -> None:
    """Arguments are appended after ``--check``, never substituted for it."""
    session = FakeSession("--quiet")

    noxfile.prds_evidence(session)

    command = only(session, "python")
    assert command[2] == "--check"
    assert command[3:] == ["--quiet"]


def test_the_prds_evidence_session_installs_the_reference_dependency(noxfile: Any) -> None:
    """A fresh venv has no ``anyio``, and every probe imports ``lauren``.

    Measured: with only ``PYTHONPATH`` pointing at the checkout, ``import lauren``
    fails at ``lauren/_forms/_upload.py`` with ``ModuleNotFoundError: No module
    named 'anyio'``, so a session that installed nothing would report all 23
    probes as failures rather than auditing them.
    """
    session = FakeSession()

    noxfile.prds_evidence(session)

    installed = [arg for request in session.installs for arg in request]
    for dependency in noxfile.REFERENCE_DEPENDENCIES:
        assert dependency in installed, (
            f"`nox -s prds_evidence` does not install {dependency!r}, which the "
            "reference framework needs before any probe can import it"
        )


def test_the_prds_evidence_gate_refuses_another_interpreter(noxfile: Any) -> None:
    """The session records and replays on one interpreter, and says which.

    ``--check`` is version-independent — the two probes that once quoted CPython
    (``E-306c``'s asyncio message, ``E-53``'s annotation spelling) now report
    stable discriminators, and the gate is measured green on 3.13 and 3.14 — but
    each transcript header names the interpreter that recorded it, so a re-record
    on a different one would relabel the corpus. The session therefore refuses,
    and points at the runner for a proof on another interpreter.
    """
    session = FakeSession()
    session.python = "3.13"

    with pytest.raises(AssertionError, match="as the interpreter they were"):
        noxfile.prds_evidence(session)


def test_the_prds_evidence_gate_is_wired_into_both_the_aggregator_and_ci(noxfile: Any) -> None:
    """Dropping the session from *either* side must fail here, not in review.

    The generic parity tests above cover both directions; this names the evidence
    gate explicitly so the intent survives a refactor of those.
    """
    assert "prds_evidence" in ci_plan_sessions(noxfile), (
        "`nox -s ci` no longer runs the `prds_evidence` session: the citation chain "
        "PRDs 02-08 rest on would be back to being audited only by hand"
    )
    invoked = set().union(*workflow_session_invocations().values())
    assert "prds_evidence" in invoked, (
        "no workflow in .github/workflows runs `nox -s prds_evidence`: the session "
        "would be green locally and never execute in CI"
    )
    jobs = sorted(name for name, body in ci_jobs().items() if "nox -s prds_evidence" in body)
    assert jobs, "no CI job body contains `nox -s prds_evidence`"


def test_the_prds_evidence_job_pins_the_checkout_the_runner_measures(noxfile: Any) -> None:
    """The probes measure a *checkout*, so the job must clone it where they look.

    ``prds/evidence/run_all.py`` resolves ``<repo>/../lauren-framework`` and
    refuses to run when ``lauren`` imports from anywhere else, so the job has to
    clone into that path and check out a pinned commit: a branch or tag moves, and
    every recorded transcript carries the sha256 of ``_di/__init__.py``.
    """
    body = ci_jobs()["lint.yml:prds-evidence"]
    assert "nox -s prds_evidence" in body, "the evidence job does not run the session"
    sha = re.search(r"^\s*REFERENCE_SHA:\s*(?P<sha>\S+)\s*$", body, re.MULTILINE)
    assert sha is not None, "the evidence job clones the reference without pinning a commit"
    assert _COMMIT.match(sha.group("sha")), (
        f"REFERENCE_SHA is {sha.group('sha')!r}, not a full 40-character commit id: the "
        "transcripts record a sha256 of that build, so the pin has to be exact"
    )
    assert noxfile.REFERENCE_DIR.name in body, (
        f"the job clones into a path that is not {noxfile.REFERENCE_DIR.name!r}, which is "
        "where prds/evidence/run_all.py looks for the checkout"
    )


def test_both_reference_jobs_pin_the_same_commit() -> None:
    """One reference build, two gates: parity and the evidence must agree.

    ``tests.yml:parity`` measures the checkout and ``lint.yml:prds-evidence``
    re-runs the probes against it. If the two pins drift apart, one gate measures a
    build the other never saw — and the transcripts, which record a sha256, would
    describe the older one. Bumping the pin is a deliberate act: it also means
    re-recording ``prds/evidence/output/``.
    """

    def pin(workflow: str) -> str:
        body = ci_jobs()[workflow]
        match = re.search(r"^\s*REFERENCE_SHA:\s*(?P<sha>\S+)\s*$", body, re.MULTILINE)
        assert match is not None, f"{workflow} pins no REFERENCE_SHA"
        return match.group("sha")

    assert pin("tests.yml:parity") == pin("lint.yml:prds-evidence"), (
        "tests.yml:parity and lint.yml:prds-evidence pin different reference commits: "
        "re-record prds/evidence/output/ when the pin moves, then bump both"
    )


def ruff_config() -> str:
    """The body of the ``[tool.ruff]`` table in ``pyproject.toml``.

    Scoped rather than read whole: ``[tool.ty.src]`` legitimately declares its
    own ``exclude``, and a bare ``^exclude`` search over the file would find it.
    """
    lines = PYPROJECT.read_text(encoding="utf-8").splitlines()
    assert "[tool.ruff]" in lines, "pyproject.toml has no [tool.ruff] table"
    start = lines.index("[tool.ruff]")
    end = next(
        (index for index in range(start + 1, len(lines)) if lines[index].startswith("[")),
        len(lines),
    )
    return "\n".join(lines[start + 1 : end])


def extend_exclude(config: str) -> list[str]:
    """The string entries of ``[tool.ruff] extend-exclude``, in order.

    Only quoted entries are returned, so the prose comments above them — which
    name ``prds/evidence`` too — cannot satisfy an assertion on their own.
    """
    match = re.search(r"^extend-exclude\s*=\s*\[(?P<body>.*?)^\]", config, re.MULTILINE | re.DOTALL)
    assert match is not None, "[tool.ruff] declares no `extend-exclude` list"
    return re.findall(r'"([^"]+)"', match.group("body"))


def _ruff(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the ruff that ``nox -s lint`` installs, against the repository.

    ``ruff`` arrives with the ``dev`` extra, so the checker this test trusts is
    the one the gate runs, not whatever happens to be on ``PATH``. The assertions
    are about *which files* ruff resolves and whether it rejects the probes —
    never a violation count — so a release that adds a rule cannot redden this
    test, and the exact pin in the ``dev`` extra of ``pyproject.toml`` stays the
    one place a version is stated.
    """
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def test_the_ruff_targets_cover_the_prd_checker_but_not_its_evidence(noxfile: Any) -> None:
    """``prds/check_consistency.py`` is linted; ``prds/evidence/`` is not.

    The probes under ``prds/evidence/`` are *cited* evidence — PRDs 02-08 quote
    the ``E-nnn`` ids they emit and ``run_all.py`` fails when a cited id is
    emitted by no probe — so reformatting one would invalidate the citation
    chain. They stay excluded; the checker itself is checked like any other code.

    This is the *declaration* half, and goal #37 is why it is not enough on its
    own: the target is the ``prds`` directory, so the exclusion is what makes
    "``ruff check prds`` is clean" a true statement. The two tests below ask ruff
    itself, which is the only way to see that the exclusion is neither too wide
    nor dead config.
    """
    targets = noxfile.RUFF_TARGETS
    assert "prds" in targets or "prds/check_consistency.py" in targets, (
        f"the ruff targets {targets} do not cover prds/check_consistency.py"
    )
    assert not any("evidence" in target for target in targets), (
        f"the ruff targets {targets} name prds/evidence, whose probes must stay "
        "byte-identical to what the PRDs cite"
    )

    config = ruff_config()
    excluded = extend_exclude(config)
    assert "prds/evidence" in excluded, (
        "pyproject.toml does not exclude prds/evidence from ruff, so `ruff check prds` "
        "would report the probes and the target could only be kept green by "
        "reformatting cited evidence"
    )
    widened = sorted(
        entry for entry in excluded if entry.startswith("prds") and entry != "prds/evidence"
    )
    assert not widened, (
        f"[tool.ruff] extend-exclude also drops {widened}: the exclusion must stay one "
        "directory wide, or `prds/check_consistency.py` stops being linted"
    )
    assert not re.search(r"^exclude\s*=", config, re.MULTILINE), (
        "[tool.ruff] uses a plain `exclude`, which *replaces* ruff's default list "
        "instead of adding to it, so `dist/`, `site/` and every virtualenv would "
        "start being linted. Use `extend-exclude`."
    )


def test_ruff_resolves_the_prd_checker_and_no_probe() -> None:
    """Behavioural half: ask ruff which files the ``prds`` target resolves to.

    ``--show-files`` prints the corpus ruff would check, so this fails if the
    exclusion widens to all of ``prds`` (the checker disappears from the list)
    and fails if the exclusion is dropped (the probes appear in it). Parsing
    ``pyproject.toml`` could only prove that a string was typed somewhere.

    Both readings are asked, because they differ: ``nox -s lint`` passes the
    target *explicitly*, and ruff does not apply excludes to an explicitly passed
    path unless ``--force-exclude`` is given — so widening the entry to ``prds``
    is invisible to the plain form and obvious to the forced one. Pinning both
    means neither the invocation nor the exclusion can change alone.
    """
    for flags in ((), ("--force-exclude",)):
        result = _ruff("check", "prds", "--show-files", *flags)
        assert result.returncode == 0, (
            f"`ruff check prds --show-files {' '.join(flags)}` failed:\n{result.stderr}"
        )

        checked = [
            pathlib.Path(line).resolve() for line in result.stdout.splitlines() if line.strip()
        ]
        assert PRD_CHECK in checked, (
            f"`ruff check prds --show-files {' '.join(flags)}` no longer resolves "
            f"{PRD_CHECK}: the target is missing, or `extend-exclude` widened to the whole "
            f"directory. Resolved: {checked}"
        )
        probes = sorted(path for path in checked if path.is_relative_to(EVIDENCE_DIR))
        assert not probes, (
            f"`ruff check prds --show-files {' '.join(flags)}` resolves {len(probes)} file(s) "
            f"inside prds/evidence, e.g. {probes[0]}: the probes are cited evidence and must "
            "not be reformatted to keep a target green"
        )


def test_the_evidence_exclusion_is_load_bearing() -> None:
    """The probes really are non-conforming, so the exclusion protects something.

    An explicitly passed path bypasses ``extend-exclude`` — ``--force-exclude`` is
    what opts *into* applying it — which is the only way to ask "what would the
    probes look like without the entry?". If this ever passes, the entry protects
    nothing: the probes were rewritten until they conformed, or they moved out
    from under the exclusion. Re-run ``prds/evidence/run_all.py --check`` and
    re-verify the ``E-nnn`` citations before deleting it, rather than deleting it
    because the directory happens to be clean now.
    """
    result = _ruff("check", "prds/evidence", "--output-format=concise")
    assert result.returncode != 0, (
        "`ruff check prds/evidence` is clean, so `extend-exclude` no longer protects "
        "anything: either the probes were reformatted (re-verify the E-nnn citations "
        "first) or they moved. Do not delete the entry without deciding which."
    )
    assert "prds/evidence/" in result.stdout, (
        "ruff rejected the probes but did not name a path under prds/evidence, so this "
        f"test is no longer measuring the directory it means to:\n{result.stdout[:2000]}"
    )


def test_the_excluded_directory_is_exactly_the_cited_evidence() -> None:
    """The exclusion is pinned to the probes the PRDs cite, not to ``prds``.

    ``prds/evidence/output/ids.json`` is the recorded audit: the ``E-nnn`` ids
    cited in ``prds/*.md``, the ids each probe emits, and the difference between
    the two. Reading it here turns the justification for the exclusion into a
    checked claim instead of a comment — a probe that moved out of
    ``prds/evidence/`` (and so started being linted) or a citation chain that
    drifted apart both fail before anyone deletes the entry because the directory
    "looks clean". ``tests/unit/test_gitignore_contract.py::EVIDENCE_BASE`` is the
    other half: it proves these same files stay committed rather than ignored.
    """
    recorded = json.loads(IDS_JSON.read_text(encoding="utf-8"))
    assert recorded["cited_not_emitted"] == [], (
        "the recorded audit says a cited `E-nnn` id is emitted by no probe: "
        f"{recorded['cited_not_emitted']} — the citations and the probes have drifted, "
        "which is exactly what reformatting them would hide"
    )
    emitted = {identifier for ids in recorded["probes"].values() for identifier in ids}
    assert set(recorded["cited"]) <= emitted, (
        f"ids.json cites ids no recorded probe emits: {sorted(set(recorded['cited']) - emitted)}"
    )
    missing = sorted(name for name in recorded["probes"] if not (EVIDENCE_DIR / name).is_file())
    assert not missing, (
        f"ids.json records probes that are not under prds/evidence: {missing} — a probe "
        "outside the excluded directory would be linted and fail"
    )


def test_lint_and_format_check_the_same_corpus(noxfile: Any) -> None:
    """One tuple, two sessions: they cannot drift into covering different trees."""
    targets = list(noxfile.RUFF_TARGETS)
    for name in ("lint", "format", "format_check"):
        session = FakeSession()
        getattr(noxfile, name)(session)

        ruff_commands = [cmd for cmd in session.commands if cmd[0] == "ruff"]
        assert ruff_commands, f"`{name}` ran no ruff command"
        for command in ruff_commands:
            assert command[-len(targets) :] == targets, (
                f"`{name}` ran `{' '.join(command)}`, which does not end with the shared targets"
            )
            assert "--force-exclude" in command, (
                f"`{name}` ran `{' '.join(command)}` without --force-exclude, so the evidence "
                "exclusion would not apply to the explicitly named targets"
            )


def test_lint_never_writes_and_format_always_does(noxfile: Any) -> None:
    """``lint`` and ``format_check`` are read-only; ``format`` is the only mutating pair."""
    for name in ("lint", "format_check"):
        session = FakeSession()
        getattr(noxfile, name)(session)
        for command in session.commands:
            assert "--fix" not in command, f"`{name}` must never fix: {command}"
            if command[:2] == ["ruff", "format"]:
                assert "--check" in command, f"`{name}` would rewrite files: {command}"

    session = FakeSession()
    noxfile.format(session)
    assert any(cmd[:2] == ["ruff", "format"] and "--check" not in cmd for cmd in session.commands)
    assert any("--fix" in cmd for cmd in session.commands)


# ---------------------------------------------------------------------------
# PRD 01 §5.6 — the second checker's half of the `resolve` rejection
# ---------------------------------------------------------------------------


def _table(text: str, header: str) -> str:
    """The body of one TOML table, up to the next table header."""
    lines = text.splitlines()
    assert header in lines, f"pyproject.toml has no {header} table"
    start = lines.index(header) + 1
    end = next(
        (index for index in range(start, len(lines)) if lines[index].lstrip().startswith("[")),
        len(lines),
    )
    return "\n".join(lines[start:end])


def _string_list(table: str, key: str) -> list[str]:
    """``key = [...]`` from a table body, or ``[]`` when the key is absent.

    ``tomllib`` is stdlib only from 3.11 and this module must run on 3.10, so the
    value is read with ``ast.literal_eval`` — the lists here hold strings only.
    """
    match = re.search(rf"^{key}\s*=\s*(\[[^\]]*\])", table, re.MULTILINE)
    if match is None:
        return []
    value = ast.literal_eval(match.group(1))
    assert isinstance(value, list), f"{key} is not a list: {value!r}"
    return [str(item) for item in value]


def test_the_typing_session_proves_ty_rejects_the_documented_misuse(
    noxfile: Any, no_install: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§5.6's second-checker half must be a *step*, not a recorded outcome.

    The rejection used to live only in
    ``prds/evidence/29-resolve-overload-asymmetry.md``, and prose in evidence
    cannot go red when the overload pair changes. Dropping the step would put it
    back there silently, so the order is asserted too: the green corpus first,
    then the file that must fail.
    """
    ran: list[str] = []
    monkeypatch.setattr(noxfile, "_run_ty_negative", lambda session: ran.append("negative"))
    session = FakeSession()

    noxfile.typing(session)

    programs = [command[0] for command in session.commands]
    assert programs == ["mypy", "ty"], (
        "`nox -s typing` must run mypy --strict and then ty over the green corpus; "
        f"it ran {programs}"
    )
    assert ran == ["negative"], (
        f"`nox -s typing` must finish by proving ty rejects the misuse fixture; it ran {ran}"
    )
    ty_command = only(session, "ty")
    assert str(noxfile.TESTS_DIR / "typing") in ty_command, "the §5.4 fixtures are not checked"


def test_typecheck_runs_ty_and_mypy_over_what_the_config_names(
    noxfile: Any, no_install: None
) -> None:
    """The default gate's checker pair: ty with the caller's arguments, mypy bare.

    mypy takes no arguments here because ``[tool.mypy] files`` is its whole
    configuration: a second copy of the path list on a command line is one that
    can disagree with the first.
    """
    session = FakeSession("--output-format=concise")

    noxfile.typecheck(session)

    assert only(session, "ty") == ["ty", "check", "--output-format=concise"]
    assert only(session, "mypy") == ["mypy"]


def test_the_negative_fixture_still_holds_the_line_the_prd_forbids(noxfile: Any) -> None:
    """The fixture cannot be defanged into passing: it must carry the misuse."""
    assert noxfile.TY_NEGATIVE.is_file(), f"{noxfile.TY_NEGATIVE} is missing"

    source = noxfile.TY_NEGATIVE.read_text(encoding="utf-8")

    assert "number: int = await container.resolve(Config)" in source, (
        "the negative fixture no longer contains the assignment §5.6 says both "
        f"checkers reject, so the gate would pass without proving anything:\n{source}"
    )


def test_the_negative_fixture_is_not_part_of_the_green_run(noxfile: Any) -> None:
    """The green run must not contain the line it is supposed to reject.

    Every root a checker is given is read from ``pyproject.toml`` rather than
    assumed. mypy's ``files`` must not cover the fixture at all. ty's ``include``
    may cover its parent (``tests``), but then ``[tool.ty.src] exclude`` has to
    name the fixture's directory: ty, unlike the pyright this replaced, still
    analyses an explicitly named file that sits under an excluded directory
    (measured: ``ty check tests/typing_negative`` reports the error), so
    "excluded from the sweep, analysed on request" is a shape that works.
    """
    config = PYPROJECT.read_text(encoding="utf-8")
    target = noxfile.TY_NEGATIVE.resolve()

    def covers(root: str) -> bool:
        return target.is_relative_to((NOXFILE.parent / root).resolve())

    mypy_roots = _string_list(_table(config, "[tool.mypy]"), "files")
    assert mypy_roots, "mypy declares no `files` root"
    assert not [root for root in mypy_roots if covers(root)], (
        f"mypy's roots {mypy_roots} cover {noxfile.TY_NEGATIVE}: the green mypy run would "
        "fail on the very line it is meant to reject"
    )

    ty_table = _table(config, "[tool.ty.src]")
    include = _string_list(ty_table, "include")
    exclude = _string_list(ty_table, "exclude")
    assert include, "ty declares no `include` root"
    covered = [root for root in include if covers(root)]
    shielded = [entry for entry in exclude if covers(entry)]
    assert not covered or shielded, (
        f"ty's include {covered} covers {noxfile.TY_NEGATIVE} and no `exclude` entry "
        "shields it, so the green `ty check` would fail on the line it must reject"
    )


def test_the_negative_step_only_passes_on_the_rejection_it_expects(noxfile: Any) -> None:
    """Both ways the step could go green without proving anything."""
    accepted = FakeSession()
    accepted.output = "All checks passed!"
    with pytest.raises(AssertionError, match="accepted"):
        noxfile._run_ty_negative(accepted)

    # Non-zero for the wrong reason: a syntax error is not the rejection.
    wrong_reason = FakeSession()
    wrong_reason.output = "error[invalid-syntax]: Expected an expression"
    with pytest.raises(AssertionError, match="invalid-assignment"):
        noxfile._run_ty_negative(wrong_reason)


def test_the_negative_step_accepts_the_rejection_it_expects(noxfile: Any) -> None:
    """And the shape it *is* meant to pass on, so the step is not a permanent red."""
    session = FakeSession()
    session.output = (
        "error[invalid-assignment]: Object of type `Config` is not assignable to `int`\n"
        "Found 1 diagnostic"
    )

    noxfile._run_ty_negative(session)

    assert any("invalid-assignment" in line for line in session.logs), (
        f"the rejection was not logged, so a failing run could not be diagnosed: {session.logs}"
    )
    command = only(session, "ty")
    assert command[:2] == ["ty", "check"]
    assert command[-1] == str(noxfile.TY_NEGATIVE)


# ---------------------------------------------------------------------------
# The default gate and the session vocabulary
# ---------------------------------------------------------------------------
STANDARD_SESSIONS = {
    "lint",
    "format",
    "format_check",
    "typecheck",
    "tests",
    "tests_unit",
    "tests_integration",
    "coverage",
    "build",
    "build_check",
    "prek",
    "clean",
}


def test_the_twelve_standard_sessions_exist() -> None:
    """The vocabulary a hook, a workflow or a README can rely on, spelled exactly."""
    missing = STANDARD_SESSIONS - defined_sessions()
    assert not missing, f"noxfile.py does not define the standard sessions {sorted(missing)}"


def test_the_old_session_names_stay_as_aliases() -> None:
    assert {"unit", "integration"} <= defined_sessions()


def test_the_default_gate_is_lint_typecheck_tests_build_check_prek(noxfile: Any) -> None:
    """``uv run nox`` proves the project shippable: coverage floor and packaging included."""
    assert list(noxfile.nox.options.sessions) == [
        "lint",
        "typecheck",
        "tests",
        "build_check",
        "prek",
    ]


def test_sessions_use_the_uv_backend(noxfile: Any) -> None:
    assert noxfile.nox.options.default_venv_backend == "uv"


#: Executables that live *outside* the session's virtualenv by design: the runner
#: itself (``uv``/``nox``) and the non-Python toolchains a session drives. Every
#: entry is named so that adding one is a decision, not an accident.
EXTERNAL_EXECUTABLES = ("uv", "nox", "bun", "node")


def test_no_session_sidesteps_its_own_environment(noxfile: Any) -> None:
    """``external=True`` is for the runner and non-Python toolchains, never a Python tool.

    A Python tool run with ``external=True`` resolves against the project ``.venv``
    instead of the session's interpreter and silently defeats the multi-version run.
    The allowlist is exact: a command expression must be one of
    ``EXTERNAL_EXECUTABLES`` (matched on the line that carries ``external=True`` or
    the few lines before it), so a new external tool is a visible edit here too.
    """
    source = NOXFILE.read_text(encoding="utf-8")
    for match in re.finditer(r"external=True", source):
        context = source[max(0, match.start() - 400) : match.start()]
        allowed = [f'"{name}"' for name in EXTERNAL_EXECUTABLES] + ["nox_bin"]
        assert any(token in context for token in allowed), (
            f"external=True is used on something outside {EXTERNAL_EXECUTABLES}: " + context[-200:]
        )


def test_the_pins_live_in_pyproject_and_not_in_the_noxfile(noxfile: Any) -> None:
    """Tool versions are stated once, as exact pins in the ``dev`` extra."""
    source = NOXFILE.read_text(encoding="utf-8")
    assert not re.search(r"(RUFF|MYPY|PYRIGHT|TY)_VERSION", source), (
        "a tool version is restated in noxfile.py: it has to come from pyproject.toml's dev extra"
    )
    config = PYPROJECT.read_text(encoding="utf-8")
    block = re.search(r"^dev = \[(?P<body>.*?)^\]", config, re.MULTILINE | re.DOTALL)
    assert block is not None, "pyproject.toml declares no `dev` extra"
    dev = re.findall(r'^\s*"([^"]+)"', block.group("body"), re.MULTILINE)
    for tool in ("ruff", "mypy", "ty", "prek"):
        assert any(re.fullmatch(rf"{tool}==[\w.]+", entry) for entry in dev), (
            f"{tool} is not pinned exactly in the dev extra: with no committed lockfile an "
            "unpinned checker can redden a green branch without a code change"
        )


def test_no_lockfile_is_tracked_and_none_is_frozen() -> None:
    """The documented deviation: ``uv.lock`` is ignored, so nothing may demand it."""
    ignored = (NOXFILE.parent / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "uv.lock" in ignored, "uv.lock is not in .gitignore"
    for path in [NOXFILE, *sorted(WORKFLOWS_DIR.glob("*.yml"))]:
        text = path.read_text(encoding="utf-8")
        assert "--frozen" not in text, f"{path.name} passes --frozen but no lockfile is committed"


# ---------------------------------------------------------------------------
# Workflow hardening: permissions, pins, timeouts, concurrency, the release tag
# ---------------------------------------------------------------------------
_USES = re.compile(r"^\s*-?\s*uses:\s*(?P<ref>\S+)(?P<rest>.*)$")


def _workflow_text(name: str) -> str:
    return (WORKFLOWS_DIR / name).read_text(encoding="utf-8")


def test_every_third_party_action_is_pinned_to_a_full_commit_sha() -> None:
    """A mutable tag can be moved under a release; a commit SHA cannot.

    The version stays readable in a trailing comment (``# v7.0.1``), which is what
    lets a dependency bot propose the next pin.
    """
    unpinned: list[str] = []
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        for line in workflow.read_text(encoding="utf-8").splitlines():
            match = _USES.match(line)
            if match is None or match.group("ref").startswith("./"):
                continue
            ref = match.group("ref")
            commented = re.search(r"#\s*v\d", match.group("rest")) is not None
            if not re.search(r"@[0-9a-f]{40}$", ref) or not commented:
                unpinned.append(f"{workflow.name}: {line.strip()}")
    assert not unpinned, "actions not pinned to a full SHA with a version comment:\n" + "\n".join(
        unpinned
    )


def test_every_workflow_grants_read_only_permissions_by_default() -> None:
    """Top-level ``permissions`` exists, and nothing is ``write-all``."""
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        text = workflow.read_text(encoding="utf-8")
        assert re.search(r"^permissions:\s*$", text, re.MULTILINE), (
            f"{workflow.name} has no top-level `permissions:`, so it inherits the "
            "repository default token"
        )
        assert "write-all" not in text, f"{workflow.name} grants write-all"
        assert "pull_request_target" not in text, (
            f"{workflow.name} uses pull_request_target, which runs fork code with secrets"
        )


def test_id_token_and_contents_write_are_granted_only_where_they_are_used() -> None:
    """``id-token: write`` mints the publishing credential; ``contents: write`` edits releases."""
    for job, body in ci_jobs().items():
        if "id-token: write" in body:
            assert re.search(r"gh-action-pypi-publish|deploy-pages", body), (
                f"{job} grants id-token: write but publishes nothing with it"
            )
        if "contents: write" in body:
            assert "action-gh-release" in body, (
                f"{job} grants contents: write but creates no GitHub Release"
            )
            assert "id-token: write" not in body, (
                f"{job} holds both id-token: write and contents: write; a Release step "
                "must not share a job with the publishing credential"
            )


def test_every_job_has_a_timeout_and_every_workflow_a_concurrency_group() -> None:
    for job, body in ci_jobs().items():
        reusable = re.search(r"^    uses:\s*\./", body, re.MULTILINE) is not None
        assert reusable or "timeout-minutes:" in body, f"{job} has no timeout-minutes"
    for workflow in sorted(WORKFLOWS_DIR.glob("*.yml")):
        assert re.search(
            r"^concurrency:\s*$", workflow.read_text(encoding="utf-8"), re.MULTILINE
        ), f"{workflow.name} declares no concurrency group"


def test_the_release_checks_the_tag_and_reuses_the_ci_gates() -> None:
    """A tag cannot publish a mislabelled wheel or skip a gate branch CI enforced."""
    release = _workflow_text("release.yml")
    verify = ci_jobs()["release.yml:verify"]
    assert "GITHUB_REF_NAME" in verify and "project" in verify and "sys.exit(1)" in verify, (
        "release.yml no longer fails when the tag differs from project.version"
    )
    for reusable in ("tests.yml", "lint.yml"):
        assert f"uses: ./.github/workflows/{reusable}" in release, (
            f"release.yml does not re-run {reusable} on the tag"
        )
        assert "workflow_call" in _workflow_text(reusable), (
            f"{reusable} is not reusable (`on: workflow_call` is missing)"
        )
    assert re.search(r"needs:\s*\[tests, lint\]", release), (
        "the build job no longer waits for the re-run tests and lint workflows"
    )
    assert "upload-artifact" in release and "if-no-files-found: error" in release, (
        "release.yml does not upload the built artefacts, or tolerates an empty upload"
    )

"""Nox automation for ``lauren-di``.

This file is the canonical task runner: every check that runs in CI runs here,
with the same arguments, so a green ``nox`` locally implies a green pipeline.

Discoverability
---------------
::

    nox -l                          # every session, with its docstring
    nox                             # the default gate: lint, typecheck, tests, build_check, prek
    nox -s ci                       # everything CI runs
    nox -s tests                    # 3.10 - 3.15 matrix, with the coverage floor
    nox -s tests -- -k scope -v     # extra arguments go to pytest after `--`

Session vocabulary
------------------
The twelve standard names are ``lint``, ``format``, ``format_check``,
``typecheck``, ``tests``, ``tests_unit``, ``tests_integration``, ``coverage``,
``build``, ``build_check``, ``prek`` and ``clean``. ``unit`` and ``integration``
are the pre-standard spellings of ``tests_unit`` and ``tests_integration`` and
stay as aliases. The remaining sessions are this repository's own gates
(``typing``, ``examples``, ``parity``, ``docs``, ``docs_contract``,
``llms_check``, ``prds``, ``prds_evidence``, ``release_test`` and the ``ci``
aggregator); ``AGENTS.md`` lists each with the reason it exists.

Design principles
-----------------
1. **CI parity.** The sessions below are exactly the commands in
   ``.github/workflows/*.yml``. If a workflow needs a new check, it becomes a
   session here first.
2. **Isolated.** Every session gets its own virtualenv, created by ``uv``, so a
   stale install in one cannot mask a missing dependency in another.
3. **Tools come from ``pyproject.toml``.** ruff, mypy, ty and prek are pinned
   exactly in the ``dev`` extra: this repository commits no ``uv.lock`` (a
   recorded deviation), so the exact pin is what keeps a local run and CI on the
   same tool versions. Sessions install ``-e .[dev]``; they never restate a
   version.
4. **No hidden state.** ``build`` and ``build_check`` wipe ``dist/`` first;
   ``clean`` removes everything this file creates.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import nox

# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent
#: The package lives under ``src/`` (see ``[tool.hatch.build.targets.wheel]``), so
#: the checkout root is *not* importable: `python -c "import lauren_di"` here only
#: works through the session's editable install, which is the property
#: ``release_test``'s wheel proof relies on.
SRC_DIR = ROOT / "src"
PACKAGE_DIR = SRC_DIR / "lauren_di"
TESTS_DIR = ROOT / "tests"
SCRIPTS_DIR = ROOT / "scripts"
#: The framework examples: one app per host named in PRDs 10-14, plus the
#: framework-free reference adapter they share. ``apps.json`` is the manifest the
#: suite checks and this file reads, so a new app is one entry, not two edits.
EXAMPLES_APPS_DIR = ROOT / "examples" / "apps"
EXAMPLES_MANIFEST = EXAMPLES_APPS_DIR / "apps.json"
#: Every app's pins *and* the closure they resolve to, recorded once so the venv
#: that runs the examples cannot float underneath the tests it green-lights.
EXAMPLES_CONSTRAINTS = EXAMPLES_APPS_DIR / "constraints.txt"
EXAMPLES_PINS = EXAMPLES_APPS_DIR / "_pins.py"
DOCS_DIR = ROOT / "docs"
SITE_DIR = ROOT / "site"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
#: The PRD corpus and the consistency checker that cross-checks it. Nothing ran
#: the checker before goal #36 — no session, no job, no test — which is how a
#: silent off-by-one survived in ``prds/evidence/01-conformance-baseline.md``.
#: ``nox -s prds`` is now the gate, and it is part of ``nox -s ci``.
PRDS_DIR = ROOT / "prds"
PRDS_CHECK = PRDS_DIR / "check_consistency.py"
#: The evidence runner behind PRDs 02-08's ``E-nnn`` citations. ``--check``
#: re-executes all 23 probes under ``prds/evidence/prd*/``, diffs each transcript
#: against the recorded one under ``prds/evidence/output/``, and fails when a cited
#: id is emitted by no probe. Nothing ran it before goal #48 — no session, no job,
#: no test — so a probe or a PRD edit could invalidate the citation chain and every
#: gate stayed green; that is also what kept goal #37's "never reformat cited
#: evidence" rule a matter of trust rather than a red build.
PRDS_EVIDENCE_DIR = PRDS_DIR / "evidence"
PRDS_EVIDENCE_RUN_ALL = PRDS_EVIDENCE_DIR / "run_all.py"

#: The interpreters the library supports (``requires-python = ">=3.10"``).
#: ``.github/workflows/tests.yml`` must list exactly these in its matrix and
#: ``pyproject.toml`` must carry a ``Programming Language :: Python :: X.Y``
#: classifier for each; ``tests/unit/test_noxfile_contract.py`` enforces both,
#: so the three declarations cannot drift apart again (baseline B-5/B-16).
SUPPORTED_PYTHONS = ["3.10", "3.11", "3.12", "3.13", "3.14", "3.15"]

#: Default interpreter for single-version sessions: the newest supported one.
#: Every ``python-version`` pin outside the matrix in ``.github/workflows/``
#: must equal this, which the contract test also enforces.
PRIMARY_PYTHON = "3.15"

#: The reference checkout the parity matrix measures (PRD 08 §5.9, MC-32).
#: ``tests/parity/conftest.py`` resolves the same path and refuses a ``lauren``
#: imported from anywhere else, so a parity run here and in CI compares the
#: library against the same code.
REFERENCE_DIR = ROOT.parent / "lauren-framework"

#: ``lauren``'s single runtime dependency. Without it ``import lauren`` raises
#: ImportError, which the suite reports as SKIP — a parity run where the
#: reference half never executed measures nothing (MC-29).
REFERENCE_DEPENDENCIES = ("anyio>=4.0",)

#: The one file ty must *reject* (PRD 01 §5.6), and the rule it must report on it.
#: The file sits outside every root `[tool.ty.src] include` and `[tool.mypy] files`
#: name, because a run that must stay green cannot contain a line a checker is
#: supposed to reject. ty replaced pyright as the second checker; the fixture and
#: the claim it carries are unchanged, and both checkers still report the line.
#: `tests/unit/test_noxfile_contract.py` derives the "outside every root" property
#: from `pyproject.toml` rather than trusting the path.
TY_NEGATIVE = TESTS_DIR / "typing_negative" / "resolve_misuse.py"

#: The rule the negative run must see. "It exited non-zero" is not enough: a
#: syntax error or an unresolved import exits non-zero too.
TY_NEGATIVE_RULE = "invalid-assignment"

#: What ``lint`` and ``format`` check. One tuple, so the sessions cannot disagree
#: about the corpus they cover.
#:
#: ``prds`` is listed as a *directory* so a new Python file in the PRD corpus is
#: checked without editing this file, and ``[tool.ruff] extend-exclude`` in
#: ``pyproject.toml`` drops ``prds/evidence/`` — the probe scripts behind the
#: ``E-nnn`` citations are cited evidence and must not be reformatted. The
#: exclusion is one directory wide, not ``prds`` wide: the checker itself is
#: linted and formatted like any other code (``tests/unit/test_noxfile_contract``
#: asserts both halves).
#: ``website/scripts`` is listed for the same reason as ``prds``: it holds the
#: site's Python tooling (``release_docs.py``), and ``prek run --all-files``
#: formats every ``*.py`` in the tree it can read. Leaving it out of this tuple
#: meant ``nox -s lint`` reported a formatted tree while the commit hook
#: reformatted the same file, so the two gates disagreed and the first full
#: ``nox`` run after a commit failed for a file nobody had edited.
RUFF_TARGETS = ("src", "tests", "scripts", "examples", "prds", "website/scripts", "noxfile.py")

nox.options.default_venv_backend = "uv"
nox.options.reuse_venv = "yes"
#: The default gate: ``uv run nox`` must be the command that proves the project is
#: shippable, so it includes the coverage-enforcing suite, the packaging check and
#: the hooks. ``nox -s ci`` runs everything CI runs on top of this.
nox.options.sessions = ["lint", "typecheck", "tests", "build_check", "prek"]
nox.options.stop_on_first_error = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _install_package(session: nox.Session, *extras: str) -> None:
    """Install the project editable, with ``extras``, into the session's venv.

    ``session.install`` goes through ``uv pip`` on the uv backend. Nothing here
    re-resolves against a lockfile, because the repository commits none: the tool
    versions are pinned exactly in the extras themselves.
    """
    suffix = f"[{','.join(extras)}]" if extras else ""
    session.install("-e", f".{suffix}")


def _pytest(session: nox.Session, *required: str) -> None:
    """Install the package and run pytest with ``posargs`` *appended*.

    ``required`` (the test path or marker that defines what this session means)
    is always passed. Extra arguments from the command line widen the run but
    can never silently discard it: with the older ``posargs or defaults``
    spelling, ``nox -s tests_unit -- -q`` dropped the selector and ran the whole
    suite, including integration tests, while still reporting success.
    """
    _install_package(session, "dev")
    session.run("pytest", *required, *session.posargs)


def _coverage_setting(key: str) -> str:
    """One numeric ``[tool.coverage.report]`` value, read from ``pyproject.toml``.

    Regex rather than ``tomllib`` because the oldest supported interpreter (3.10)
    has no ``tomllib``; raise rather than default when a key is missing, because a
    silent default of 0 would mean "enforce nothing" -- the failure mode this gate
    exists to prevent.
    """
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(rf"^{key}\s*=\s*(\d+(?:\.\d+)?)", text, re.MULTILINE)
    if match is None:
        raise RuntimeError(f"pyproject.toml has no [tool.coverage.report] {key}")
    return match.group(1)


def _coverage_threshold_flags() -> list[str]:
    """``--precision``/``--fail-under`` for ``coverage report``, from ``pyproject.toml``.

    ``precision`` is passed explicitly as well as configured:
    ``coverage report --fail-under`` compares the *displayed* total, so a missing
    precision would round 84.96 to 85 and quietly widen the gate.
    """
    return [
        f"--precision={_coverage_setting('precision')}",
        f"--fail-under={_coverage_setting('fail_under')}",
    ]


def _measured_suite(session: nox.Session, *reports: str) -> None:
    """Run the whole suite under branch coverage and enforce the floor, twice.

    The floor is enforced by pytest-cov (``--cov-fail-under``, so a bare ``pytest
    --cov`` and the session refuse the same number) *and* by ``coverage report``:
    with pytest 9 and pytest-cov 7.1.0 the plugin prints "FAIL Required test
    coverage of 76% not reached" and still exits 0, so a session that trusted its
    exit status was green while under the bar. ``coverage report --fail-under`` is
    the checker's own contract and exits 2.

    ``--cov``/``--cov-branch`` are unconditional and precede ``posargs``. Treating
    them as a replaceable default meant `nox -s coverage -- --cov-report=xml` --
    the exact command CI used to run -- measured nothing: no coverage table, no
    coverage.xml and no gate, so the job reported success while enforcing nothing.
    """
    _install_package(session, "dev")
    session.run(
        "pytest",
        f"--cov={PACKAGE_DIR.name}",
        "--cov-branch",
        f"--cov-fail-under={_coverage_setting('fail_under')}",
        "--cov-report=term-missing",
        *reports,
        "-q",
        # The parity matrix needs an external reference checkout, so it cannot be
        # part of a gate that must give the same answer in every environment: CI
        # (no checkout) measured 75.55 % where a developer with the checkout
        # measured 77.20 % on the same commit. It still runs in `parity`; only the
        # *measurement* excludes it.
        "--ignore=tests/parity",
        *session.posargs,
    )
    session.run(
        "coverage",
        "report",
        "--format=total",
        *_coverage_threshold_flags(),
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
@nox.session(python=SUPPORTED_PYTHONS)
def tests(session: nox.Session) -> None:
    """Run the whole suite on every supported interpreter (3.10 - 3.15), under the floor.

    Branch coverage is measured and the ``[tool.coverage.report] fail_under`` floor
    is enforced on every interpreter, so the default gate refuses a coverage drop
    that only shows on one version. ``tests/parity`` has its own session.
    """
    _measured_suite(session, "--cov-report=xml")


@nox.session(python=SUPPORTED_PYTHONS)
def tests_unit(session: nox.Session) -> None:
    """Run the unit tests only, without coverage (the inner loop)."""
    _pytest(session, str(TESTS_DIR / "unit"), "-q")


@nox.session(python=SUPPORTED_PYTHONS)
def tests_integration(session: nox.Session) -> None:
    """Run the integration tests only, without coverage (the inner loop)."""
    _pytest(session, str(TESTS_DIR / "integration"), "-q")


@nox.session(python=PRIMARY_PYTHON, name="unit")
def unit(session: nox.Session) -> None:
    """Alias of ``tests_unit`` on the primary interpreter (the pre-standard name)."""
    tests_unit(session)


@nox.session(python=PRIMARY_PYTHON, name="integration")
def integration(session: nox.Session) -> None:
    """Alias of ``tests_integration`` on the primary interpreter (the pre-standard name)."""
    tests_integration(session)


@nox.session(python=PRIMARY_PYTHON)
def coverage(session: nox.Session) -> None:
    """Run the suite under branch coverage; write the reports; fail under the floor.

    The terminal, XML (``coverage.xml``) and HTML (``htmlcov/``) reports are
    written on every run, so CI uploads the same file a developer opens. The
    threshold lives in ``[tool.coverage.report] fail_under`` in ``pyproject.toml``
    -- one source of truth for this session, ``tests`` and CI. The vendored
    ``src/lauren_di/_typing/`` resolver is omitted there because it is not part of
    the documented surface.
    """
    _measured_suite(session, "--cov-report=xml", "--cov-report=html")


@nox.session(python=PRIMARY_PYTHON)
def examples(session: nox.Session) -> None:
    """Install every host example's pinned requirements and run the apps.

    The apps under ``examples/apps/`` are the executable half of PRDs 09-14: one
    app per host framework, each demonstrating the same adapter contract. They
    cannot run in the ordinary suite -- the suite must stay installable with no
    third-party host -- so this session is their gate.

    The requirements come from each app's own ``requirements.txt``, read through
    ``apps.json`` rather than globbed: an app that is listed but has no pinned
    requirements is a bug, and globbing would hide it. Every app's tests are
    skip-guarded on its host's *distribution* (D-62), so a host that fails to
    install here is reported as a skip with a reason instead of a green run that
    measured nothing -- the failure mode this session exists to prevent is a
    framework sample that never executed.

    The install is constrained by ``examples/apps/constraints.txt``, the recorded
    closure of every app's requirements, and then *verified* against it before
    the suite runs. Pinning the hosts alone was not enough: the T14-08 failure
    proved that an unpinned transitive -- Click, which Typer does not constrain --
    silently decided whether an injected parameter raised at build time or became
    a positional argument, so a green run meant something different from what the
    test recorded. With the constraint file, the resolution is the one the
    evidence was recorded on, or this session fails and says which pin disagrees.
    """
    _install_package(session, "dev")
    if not EXAMPLES_CONSTRAINTS.is_file():
        session.error(
            f"{EXAMPLES_CONSTRAINTS.relative_to(ROOT)} is missing: the apps' resolved "
            "dependency closure is what makes their measured behaviour reproducible"
        )
    apps = json.loads(EXAMPLES_MANIFEST.read_text(encoding="utf-8"))["apps"]
    requests: list[str] = []
    for app in apps:
        requirement = EXAMPLES_APPS_DIR / app["name"] / "requirements.txt"
        if not requirement.is_file():
            session.error(f"{requirement} is missing: {app['name']} has no pinned host")
            return  # unreachable: session.error raises
        requests.extend(["-r", str(requirement)])
    session.install("-c", str(EXAMPLES_CONSTRAINTS), *requests)
    session.run("python", str(EXAMPLES_PINS), "--verify")
    # `-W default` overrides the suite-wide `filterwarnings = ["error"]` for this run
    # only: the warnings these apps raise are the *host frameworks'* (starlette's
    # `httpx` deprecation, pyramid's `pkg_resources`, sanic's syntax warning on 3.14),
    # which the pinned closure fixes and this repository cannot act on. The project's
    # own code is still held to errors by `tests` and `coverage`.
    session.run("pytest", "-W", "default", str(EXAMPLES_APPS_DIR), "-q", *session.posargs)


# ---------------------------------------------------------------------------
# Static checks
# ---------------------------------------------------------------------------
@nox.session(python=PRIMARY_PYTHON)
def lint(session: nox.Session) -> None:
    """Check lint rules and formatting over code, tests, scripts, examples and the PRD checker.

    Never writes: ``nox -s format`` is the session that fixes. ``--force-exclude``
    makes ``extend-exclude`` apply to explicitly named targets as well, which is
    what keeps the cited PRD evidence out of the run.
    """
    _install_package(session, "dev")
    session.run("ruff", "check", "--force-exclude", *RUFF_TARGETS, *session.posargs)
    session.run("ruff", "format", "--check", "--force-exclude", *RUFF_TARGETS)


@nox.session(python=PRIMARY_PYTHON)
def format(session: nox.Session) -> None:
    """Rewrite the tree into the canonical formatting and apply ruff's safe fixes."""
    _install_package(session, "dev")
    session.run("ruff", "format", "--force-exclude", *RUFF_TARGETS)
    session.run("ruff", "check", "--fix", "--force-exclude", *RUFF_TARGETS, *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
def format_check(session: nox.Session) -> None:
    """Fail, without writing, when the tree is not canonically formatted."""
    _install_package(session, "dev")
    session.run("ruff", "format", "--check", "--force-exclude", *RUFF_TARGETS, *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
def typecheck(session: nox.Session) -> None:
    """Type-check with ty (package, scripts, tests) and with mypy --strict (package).

    ``session.posargs`` go to ``ty check``; mypy reads its whole configuration
    from ``[tool.mypy]`` in ``pyproject.toml`` so the two cannot disagree about
    what they check.
    """
    _install_package(session, "dev")
    session.run("ty", "check", *session.posargs)
    session.run("mypy")


def _run_ty_negative(session: nox.Session) -> None:
    """Prove ty still rejects §5.6's misuse, by requiring it to fail the right way.

    The green run must report zero errors, so the line §5.6 says the checkers
    reject cannot live in it. This runs the same ty, over one file no include set
    names, and turns success into failure -- and also turns a failure for the
    *wrong* reason (a syntax error, an unresolved import) into one, by requiring
    the rule the PRD names to appear in the output.

    What it is sensitive to: widening the *typed* ``resolve`` overload's return to
    ``Any``, deleting it, or ordering it after the fallback makes ty accept the
    line. That is the regression this step exists for.
    """
    output = session.run(
        "ty",
        "check",
        "--color",
        "never",
        str(TY_NEGATIVE),
        silent=True,
        success_codes=[0, 1],
    )
    text = output.strip() if isinstance(output, str) else ""
    session.log(text)
    if TY_NEGATIVE_RULE in text:
        return
    if "All checks passed" in text:
        session.error(
            f"ty accepted {TY_NEGATIVE.name}, so §5.6's claim is false: "
            "`number: int = await container.resolve(Config)` must be reported. Check the "
            "typed overload (`token: type[T] -> T`): deleted, ordered after the fallback, "
            "or with its return widened to `Any`, it no longer reports the conflict."
        )
    session.error(
        f"ty failed on {TY_NEGATIVE.name} without reporting {TY_NEGATIVE_RULE}, so it did "
        f"not reject the misuse -- it could not read the file. Output:\n{text or '<none>'}"
    )


@nox.session(python=PRIMARY_PYTHON)
def typing(session: nox.Session) -> None:
    """Check the package and the §5.4 fixtures with mypy --strict *and* ty.

    PRD 01 §5.6: "the typing test suite runs `mypy --strict` and a second checker
    over the §5.4 examples and the public stubs". ``typecheck`` is the fast pair in
    the default gate; this is the gated one CI also runs over the consumer-side
    fixtures in ``tests/typing/``.

    Two directions, not one. The green run must report zero errors, and
    :func:`_run_ty_negative` must report exactly the one error §5.6 says the
    checkers raise: a gate that only proves the corpus is clean cannot tell a
    working overload pair from one whose rejection silently stopped happening.
    """
    _install_package(session, "dev")
    session.run(
        "mypy",
        "--strict",
        *session.posargs,
        str(PACKAGE_DIR),
        str(TESTS_DIR / "typing"),
    )
    session.run("ty", "check", str(PACKAGE_DIR), str(TESTS_DIR / "typing"))
    _run_ty_negative(session)


# ---------------------------------------------------------------------------
# Parity
# ---------------------------------------------------------------------------
def _git(*args: str) -> str | None:
    """Run ``git`` in the reference checkout; ``None`` when git cannot answer."""
    try:
        return subprocess.run(
            ["git", "-C", str(REFERENCE_DIR), *args],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _reference_build() -> str:
    """What the matrix is about to measure: the checkout's commit and its DI digest.

    MC-32 pins the *checkout*, not the package name, so the commit and the
    sha256 of ``lauren/_di/__init__.py`` are logged with every run: two parity
    runs that disagree can then be told apart by what they measured. The
    checkout is a working tree, so uncommitted edits are counted too — a dirty
    tree is a different build from the commit it claims.
    """
    di_init = REFERENCE_DIR / "lauren" / "_di" / "__init__.py"
    digest = hashlib.sha256(di_init.read_bytes()).hexdigest()
    head = _git("rev-parse", "HEAD") or "<no git metadata>"
    status = _git("status", "--porcelain", "--untracked-files=no")
    dirty = len([line for line in (status or "").splitlines() if line.strip()])
    suffix = f" + {dirty} uncommitted path(s)" if dirty else ""
    return f"HEAD {head}{suffix}, lauren/_di/__init__.py sha256 {digest}"


@nox.session(python=PRIMARY_PYTHON, reuse_venv=True)
def parity(session: nox.Session) -> None:
    """Run PRD 08 §5.9's matrix against the pinned ``lauren`` checkout.

    ``tests/parity/`` also runs inside ``nox -s tests``, where an absent
    checkout reports SKIP (the reference half of every invariant is skipped,
    never passed). Here it is a gate, so an absent checkout is an **error**: a
    green parity run in which the reference half never executed is exactly the
    outcome MC-29 forbids. Pass ``--allow-missing-reference`` to accept the
    skip deliberately — useful for a contributor without a sibling clone, never
    for CI.
    """
    allow_missing = "--allow-missing-reference" in session.posargs
    posargs = [arg for arg in session.posargs if arg != "--allow-missing-reference"]
    if REFERENCE_DIR.is_dir():
        session.log(f"parity reference: {REFERENCE_DIR} ({_reference_build()})")
    elif allow_missing:
        session.log(
            f"parity reference: {REFERENCE_DIR} is absent, so the reference half "
            "will report SKIP (--allow-missing-reference)"
        )
    else:
        session.error(
            f"the reference checkout is missing at {REFERENCE_DIR}. Clone "
            "https://github.com/lauren-framework/lauren-framework.git there, or pass "
            "--allow-missing-reference to run the library half only."
        )
    session.install(*REFERENCE_DEPENDENCIES)
    _pytest(session, str(TESTS_DIR / "parity"), "-q", *posargs)


# ---------------------------------------------------------------------------
# Documentation
# ---------------------------------------------------------------------------
@nox.session(python=PRIMARY_PYTHON)
def docs(session: nox.Session) -> None:
    """Build the MkDocs site into ``site/`` in strict mode, then read it back.

    Strict mode turns any warning — a broken link, a page missing from the nav,
    an unresolvable reference — into an error, which is what CI runs. It says
    nothing about whether a page *rendered*: a fence whose info string carries a
    marker word is not a fence to ``pymdownx.superfences``, so the block becomes
    paragraph text and swallows the rest of the page while strict mode stays
    green (measured: ``testing.md`` 9 ``##`` headings, 6 rendered). So the build
    is followed by ``scripts/check_rendered_docs.py``, which compares each page's
    headings with the ``<h2 id=`` elements MkDocs wrote and looks for a fence
    marker left in the HTML.

    The MkDocs toolchain comes from the ``docs`` extra in ``pyproject.toml``: one
    home for the requirement list, not a second requirements file beside it.
    """
    _install_package(session, "docs")
    session.run("mkdocs", "build", "--strict", *session.posargs)
    session.run("python", str(SCRIPTS_DIR / "check_rendered_docs.py"))


@nox.session(python=PRIMARY_PYTHON, reuse_venv=True, name="docs_contract")
def docs_contract(session: nox.Session) -> None:
    """Docs-as-tests: nav integrity, links, code blocks, API coverage, freshness.

    Checks that every nav entry exists, that no page is orphaned, that every
    relative link in ``README.md`` / ``CONTRIBUTING.md`` / ``AGENTS.md`` /
    ``CLAUDE.md`` / ``CHANGELOG.md`` / ``llms*.txt`` / ``docs/**/*.md`` resolves
    (after stripping the ``#fragment``), that every fenced python block in the
    compiled corpus compiles, that blocks marked ``run`` execute, that every name
    in ``lauren_di.__all__`` has a section in ``docs/reference.md``, and that the
    page is still what ``scripts/build_reference.py`` would write.
    """
    _install_package(session)
    session.run("python", str(SCRIPTS_DIR / "check_docs_contract.py"), *session.posargs)


@nox.session(python=PRIMARY_PYTHON, reuse_venv=True, name="llms_check")
def llms_check(session: nox.Session) -> None:
    """Verify the llms corpus: ``llms-full.txt`` and the ``llms.txt`` index.

    Fails when a name in ``lauren_di.__all__`` has no ``## <Name>`` section with
    a python example in ``llms-full.txt``, when the index stops naming a public
    symbol, or when a relative link in the index does not resolve. Regenerate
    the corpus with ``python scripts/build_llms_full.py``; the index is
    hand-written and fixed by hand.

    The index's links are read by ``scripts/check_docs_contract.py``'s resolver —
    one grammar for the one property, not a second regex here — so this session
    and ``docs_contract`` cannot disagree about what counts as a link or where it
    resolves from.
    """
    _install_package(session)
    session.run("python", str(SCRIPTS_DIR / "check_llms_full.py"), *session.posargs)


@nox.session(python=PRIMARY_PYTHON, reuse_venv=True, name="prds")
def prds(session: nox.Session) -> None:
    """Cross-check the PRD corpus with ``prds/check_consistency.py``.

    Twelve checks, none of which had a runner before goal #36: README↔disk index
    parity, the ten-section template, every relative link, every cited evidence
    artifact (the ``citations`` gate added by goal #14, which fails a
    ``probe_NN_*.py`` that ``prds/evidence/run_all.py`` does not execute, or an
    ``out_N.txt`` that no transcript directory holds), every ``PRD 0N §x``
    cross-reference, the decision register, symbol/default/scope agreement
    across PRDs 01-08, the no-web-framework rule, the ``GOALS.md`` registry
    reader, the ``owners`` traceability check that keeps
    ``prds/evidence/01-conformance-baseline.md`` pointing at the goal that
    actually closed each divergence, and — added by goal #50 — the ``blocks``
    gate that compiles every python fence in the PRDs and fails an unmarked one.

    The script is standard-library only and reads the repository, so it needs no
    install and no arguments; ``session.posargs`` is still forwarded, appended
    after the script path, so an extra argument can never displace the check
    itself. It exits 1 on any failure, which fails this session — that is the
    whole point: a check a human has to remember to type is not a gate.
    """
    session.run("python", str(PRDS_CHECK), *session.posargs)


@nox.session(python=PRIMARY_PYTHON, reuse_venv=True, name="prds_evidence")
def prds_evidence(session: nox.Session) -> None:
    """Re-run the PRD evidence probes and audit their ``E-nnn`` citations.

    ``prds/evidence/run_all.py --check`` executes every probe under
    ``prds/evidence/prd*/`` (23 of them, emitting 260 ids) against the pinned
    reference checkout, compares each transcript with the recorded one under
    ``prds/evidence/output/``, and fails when an ``E-nnn`` id cited in
    ``prds/*.md`` is emitted by no probe (PRD 06 §6.6). It is what keeps the
    citation chain the PRDs rest on true, and it is what makes goal #37's "never
    reformat cited evidence" rule fail loudly instead of silently: a reformatted
    probe, or a hand-edited transcript, exits non-zero naming the file.

    Cost: about 15 s (measured 14 s on ``f2d9a34``), and ``--check`` writes
    nothing — ``git status --porcelain`` is empty afterwards — so it is cheap
    enough to run on every push. Nothing ran it before goal #48, which is the
    same "a check nobody runs is not a check" defect ``prds`` (goal #36) closed
    for the corpus checker one level up.

    The session is pinned to ``PRIMARY_PYTHON``. That pin is a *recording*
    convention, not a correctness requirement: the two probes that once quoted
    CPython's own text have been rewritten to report version-stable
    discriminators (``E-306c`` now prints the value ``has_provider`` returns
    instead of asyncio's complaint about being handed a ``bool``; ``E-53``
    decomposes the ``Annotated`` alias instead of relying on the release's
    spelling of a function argument), so ``--check`` passes on 3.13 and 3.14
    alike — measured on both — and each header records the interpreter it was
    recorded on. The pin keeps a re-record on the interpreter every other gate
    runs, and ``--check`` never treats the recorded interpreter as drift.

    The reference checkout must be **clean**. A dirty tree is a different build
    from the pinned commit — this repository's sibling checkout carries
    uncommitted edits that add one name to ``lauren.__all__`` (295 where the pin
    has 294), and the ``_di/__init__.py`` sha256 recorded in every header is
    identical in both — so the runner refuses to measure it and says how to
    proceed: clean it, or point ``PRDS_EVIDENCE_REFERENCE`` at a clean copy of the
    pin (``git clone <reference> /tmp/ref-clean && git -C /tmp/ref-clean checkout
    <sha>``). CI never sets the variable: it clones the pin into the default
    ``<repo>/../lauren-framework``, which is clean by construction.

    No project install: the runner is standard-library only. The reference
    framework's single runtime dependency is installed because every probe
    imports ``lauren`` through the runner's ``PYTHONPATH`` pin, and ``import
    lauren`` needs it — a fresh session venv would otherwise report every probe
    as an ImportError.

    ``--check`` is unconditional and comes first, so ``session.posargs`` can
    widen the run but can never turn it into the recording mode that overwrites
    the very transcripts it is supposed to compare.
    """
    if not PRDS_EVIDENCE_RUN_ALL.is_file():
        session.error(f"{PRDS_EVIDENCE_RUN_ALL} is missing")
    requested = getattr(session, "python", PRIMARY_PYTHON)
    if requested != PRIMARY_PYTHON:
        session.error(
            f"the transcripts name Python {PRIMARY_PYTHON} as the interpreter they were "
            f"captured on, so this session records and replays on {PRIMARY_PYTHON} only; "
            f"a run on {requested} would relabel the corpus with an interpreter the rest "
            f"of the gate set does not use. `--check` is itself version-independent (the "
            f"two probes that used to quote CPython now report stable discriminators, "
            f"measured on 3.13 and 3.14, and the header records which interpreter "
            "recorded each transcript), so run `python prds/evidence/run_all.py --check` "
            "on another interpreter if that is what you want to prove."
        )
    session.install(*REFERENCE_DEPENDENCIES)
    session.run("python", str(PRDS_EVIDENCE_RUN_ALL), "--check", *session.posargs)


# ---------------------------------------------------------------------------
# The documentation website (website/)
# ---------------------------------------------------------------------------
WEBSITE_DIR = ROOT / "website"


@nox.session(python=False, name="website")
def website(session: nox.Session) -> None:
    """Type-check, build and gate the Next.js documentation site in ``website/``.

    The site reads the markdown in ``docs/`` at build time, so this session
    stages ``docs/`` — and the repository ``CHANGELOG.md``, which the site serves
    as its changelog page — into ``website/repo-docs/`` first: the same step the
    Netlify and Docker builds run.

    Four gates, in the order a failure is cheapest to fix:

    1. ``tsc --noEmit`` (``bun run typecheck``),
    2. ``next build`` (``bun run build``),
    3. ``check-mobile`` — Playwright: no horizontal overflow at 320/375/414 px,
       the nav reachable, a version tag and the copy control on every doc page,
    4. ``check-seo`` — OG/Twitter tags, canonical, footer links, the contact
       form, a noindex 404, and that the logo, favicon and OG image resolve.

    Steps 3 and 4 fetch a running server, so the session starts the built
    standalone server on ``PORT`` (default 3000) and stops it afterwards. It
    needs Node, ``bun`` and a Playwright Chromium (``npx playwright install
    chromium``); none are Python dependencies, which is why this session does
    not create a virtualenv. Pass ``--skip-browser`` to run only the type-check
    and the build when no browser is installed.

    This is a thirteenth-and-later session: ``.github/workflows/website.yml``
    runs it, so the commands exist here once rather than in the workflow.
    """
    if not (WEBSITE_DIR / "package.json").is_file():
        session.skip("website/ is not present")

    repo_docs = WEBSITE_DIR / "repo-docs"
    shutil.rmtree(repo_docs, ignore_errors=True)
    repo_docs.mkdir(parents=True)
    for entry in DOCS_DIR.iterdir():
        destination = repo_docs / entry.name
        if entry.is_dir():
            shutil.copytree(entry, destination)
        else:
            shutil.copy2(entry, destination)
    changelog = ROOT / "CHANGELOG.md"
    if changelog.is_file():
        shutil.copy2(changelog, repo_docs / changelog.name)

    # ``bun`` is named literally rather than through a variable so that the
    # command expression beside the ``external`` flag stays readable by
    # ``tests/unit/test_noxfile_contract.py``; nox resolves it on PATH.
    with session.chdir(WEBSITE_DIR):
        session.run("bun", "install", external=True)
        session.run("bun", "run", "typecheck", external=True)
        session.run("bun", "run", "build", external=True)

    if "--skip-browser" in session.posargs:
        session.log("website: skipping check:mobile and check:seo (--skip-browser)")
        return

    server = WEBSITE_DIR / ".next" / "standalone" / "server.js"
    if not server.is_file():
        session.error("the build produced no .next/standalone/server.js")
    port = os.environ.get("PORT", "3000")
    base_url = f"http://localhost:{port}"
    session.log(f"website: starting the built server on {base_url} for the HTTP gates")
    process = subprocess.Popen(
        ["node", "server.js"],
        cwd=server.parent,
        env={**os.environ, "PORT": port, "NODE_ENV": "production"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    try:
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"{base_url}/api/docs", timeout=2) as response:
                    if response.status == 200:
                        break
            except OSError:
                # ``URLError`` and ``HTTPError`` are both ``OSError`` subclasses;
                # anything here just means the server is not up yet.
                time.sleep(0.5)
        else:
            session.error(f"the server did not answer on {base_url} within 60s")
        with session.chdir(WEBSITE_DIR):
            session.run("bun", "run", "check:mobile", base_url, external=True)
            session.run("bun", "run", "check:seo", base_url, external=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()


# ---------------------------------------------------------------------------
# Build and release
# ---------------------------------------------------------------------------
def _clean_build_artifacts() -> None:
    for path in (DIST_DIR, BUILD_DIR):
        if path.exists():
            shutil.rmtree(path)
    for egg in ROOT.glob("*.egg-info"):
        shutil.rmtree(egg)


@nox.session(python=PRIMARY_PYTHON)
def build(session: nox.Session) -> None:
    """Build the sdist and wheel into a clean ``dist/`` with ``uv build``."""
    _clean_build_artifacts()
    session.run("uv", "build", "--out-dir", str(DIST_DIR), external=True)
    if DIST_DIR.exists():
        session.log("Built artifacts:")
        for artifact in sorted(DIST_DIR.iterdir()):
            session.log(f"  {artifact.name}  ({artifact.stat().st_size} bytes)")


@nox.session(python=PRIMARY_PYTHON, name="build_check")
def build_check(session: nox.Session) -> None:
    """Build from a clean ``dist/``, then validate the metadata and the contents.

    ``twine check --strict`` validates metadata only; ``scripts/check_dist.py``
    opens both archives and fails on a wheel that ships anything but the package
    (or lacks ``py.typed``) and on an sdist that carries anything the
    ``[tool.hatch.build.targets.sdist]`` list does not declare.
    """
    _install_package(session, "release")
    build(session)
    # `uv build` also writes dist/.gitignore, which twine would reject as an
    # unknown distribution format: hand it the archives only.
    archives = sorted(
        str(path) for path in DIST_DIR.glob("*") if path.name.endswith((".whl", ".tar.gz"))
    )
    session.run("twine", "check", "--strict", *archives)
    session.run("python", str(SCRIPTS_DIR / "check_dist.py"))


@nox.session(python=False)
def prek(session: nox.Session) -> None:
    """Run every git hook over the whole tree (the same command CI issues).

    The hooks call the project's tools through ``uv run`` rather than a mirrored
    hook repository, so they use the versions pinned in ``pyproject.toml``. prek
    needs a git repository and reads the index, so a source archive without
    ``.git`` cannot run this session.
    """
    session.run(
        "uv",
        "run",
        "--extra",
        "dev",
        "prek",
        "run",
        "--all-files",
        *session.posargs,
        external=True,
    )


@nox.session(python=PRIMARY_PYTHON, name="release_test")
def release_test(session: nox.Session) -> None:
    """Build, validate, prove the wheel installs, then optionally upload.

    The first steps are safe and need no credentials:

    1. build the sdist + wheel and validate both (``build_check``),
    2. install the built wheel into this session and import it (catches a
       package-data or entry-point mistake that ``twine check`` cannot see).

    Uploading to TestPyPI is opt-in, because it needs credentials::

        TWINE_USERNAME=__token__ TWINE_PASSWORD=pypi-... nox -s release_test -- --upload
    """
    build_check(session)

    wheels = sorted(DIST_DIR.glob("*.whl"))
    if not wheels:
        session.error("no wheel found in dist/")
    session.install("--force-reinstall", "--no-deps", str(wheels[0]))

    # Import the *installed wheel*, not the source checkout. The src layout
    # already makes that hard to get wrong — the repository root holds no
    # `lauren_di/` directory, so a bare `python -c "import lauren_di"` from here
    # fails rather than silently resolving to the working tree — but the proof is
    # still run from a scratch directory outside the tree, and its assertions make
    # a missing package or package-data file an error rather than a printout.
    proof = (
        "import pathlib, lauren_di;"
        "pkg = pathlib.Path(lauren_di.__file__).resolve();"
        "assert 'site-packages' in pkg.parts, f'imported {pkg}, not the installed wheel';"
        "assert (pkg.parent / 'py.typed').is_file(), 'py.typed missing from the wheel';"
        "assert (pkg.parent / '__init__.py').is_file(), '__init__.py missing from the wheel';"
        "print('installed', lauren_di.__version__, 'from', pkg.parent)"
    )
    with tempfile.TemporaryDirectory() as scratch:
        session.chdir(scratch)
        try:
            session.run("python", "-c", proof)
        finally:
            session.chdir(ROOT)

    if "--upload" in session.posargs:
        session.install("twine>=5.0")
        session.run(
            "twine",
            "upload",
            "--repository",
            "testpypi",
            *[str(path) for path in sorted(DIST_DIR.glob("*")) if path.suffix in {".whl", ".gz"}],
        )
        return

    session.log("")
    session.log("Dry run complete: artifacts build, validate and install.")
    session.log("To publish to TestPyPI, re-run with `-- --upload` and TWINE_* credentials set.")
    session.log("A v*.*.* tag runs .github/workflows/release.yml, which builds and validates the")
    session.log("same artefacts; publishing itself is configured by the project owner.")


# ---------------------------------------------------------------------------
# Repository hygiene
# ---------------------------------------------------------------------------
@nox.session(python=False)
def clean(session: nox.Session) -> None:
    """Remove build artefacts, caches and the built site."""
    # The virtualenvs under .nox/ are left alone: deleting the interpreter that is
    # running this session breaks the remaining sessions of the same run.
    targets = [
        BUILD_DIR,
        DIST_DIR,
        SITE_DIR,
        ROOT / ".pytest_cache",
        ROOT / ".mypy_cache",
        ROOT / ".ruff_cache",
        ROOT / ".coverage",
        ROOT / "coverage.xml",
        ROOT / "htmlcov",
        ROOT / ".cache",
    ]
    for path in targets:
        if path.exists():
            session.log(f"Removing {path.relative_to(ROOT)}")
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    for egg in ROOT.glob("*.egg-info"):
        session.log(f"Removing {egg.relative_to(ROOT)}")
        shutil.rmtree(egg)
    removed = 0
    for pycache in ROOT.rglob("__pycache__"):
        if any(part in {".venv", "venv", ".nox", "site"} for part in pycache.parts):
            continue
        shutil.rmtree(pycache)
        removed += 1
    if removed:
        session.log(f"Removed {removed} __pycache__ directories")


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------
@nox.session(python=False, name="ci")
def ci(session: nox.Session) -> None:
    """Run everything CI runs, in the same order.

    Equivalent to the union of ``.github/workflows/{tests,lint,docs}.yml``,
    which is the contract ``tests/unit/test_noxfile_contract.py`` enforces in
    both directions: every session listed here has a workflow job, and every
    session a workflow runs is listed here. ``release.yml`` is the one
    exception — it adds ``release_test``, which is not a pull-request gate.
    """
    nox_bin = shutil.which("nox") or "nox"
    plan: list[tuple[str, list[str]]] = [
        ("lint", []),
        ("typecheck", []),
        ("typing", []),
        ("tests", []),
        ("examples", []),
        ("coverage", []),
        ("parity", []),
        ("llms_check", []),
        ("docs_contract", []),
        ("prds", []),
        ("prds_evidence", []),
        ("docs", []),
        ("website", []),
        ("build_check", []),
        ("prek", []),
    ]
    for name, extra in plan:
        session.log(f"--- nox -s {name} ---")
        session.run(nox_bin, "-s", name, *(["--", *extra] if extra else []), external=True)
    session.log("")
    session.log("ci: all sessions passed")

# Contributing to Labelward

Labelward is the QA lead's workbench for a team that labels data for AI.
This page is the whole development setup: a local Python environment
installed from the pinned lock files. There is no container setup to
maintain, and none is needed.

## Set up

Python 3.10 or newer (CI tests 3.10, 3.11, 3.12, and 3.13). From a
fresh clone:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.lock -r requirements.lock
.venv/bin/python -m labelward
```

Then open <http://127.0.0.1:8763/>. Stop it with Ctrl-C. To start from
an empty database, point `LABELWARD_DB` at a new file, for example
`LABELWARD_DB=data/labelward-fresh.sqlite3 .venv/bin/python -m labelward`.

On Windows:

```bat
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.lock -r requirements.lock
.venv\Scripts\python -m labelward
```

The runtime libraries are structlog and prometheus-client, pinned in
`pyproject.toml`, `requirements.lock`, and `uv.lock`. Development
tools are pinned in `requirements-dev.lock`. If you change a
dependency, update all of those together and say why in the commit.

## Run the checks

The same gates CI runs, from the repository root with the environment
above active (`.venv/bin/` in front of each command, or
`.venv\Scripts\` on Windows):

```sh
python -m unittest discover -s tests -t .
ruff check labelward tests fixtures/scale/make_scale.py
ruff format --check labelward tests fixtures/scale/make_scale.py
mypy --strict labelward
mypy --strict --follow-imports=skip tests
pylint --disable=all --enable=duplicate-code labelward
python -m pip check
pip-audit -r requirements-dev.lock -r requirements.lock
```

While working, run the test files you touched first, for example
`python -m unittest tests.test_contributing4491`, then the full suite
before you call the change done. Coverage runs in CI with the floor in
`pyproject.toml`; do not lower it to make a change pass.

## Rules a change has to keep

These are product rules, not style preferences. A change that breaks
one is a defect even if every test is green.

- **Nothing is invented.** A currency, a limit, an encoding, a target
  share, or a pass/fail band that the user did not enter and no cited
  source sets must not appear as a default. When a value cannot be
  computed (an empty batch, a zero denominator), it is shown as
  undefined with the reason, never as an invented zero.
- **Every rule has its source.** A formula or threshold shown on a
  screen, a print page, or a CSV names its source next to it and in
  `docs/sources.md`. A value with no source is chosen by the user.
- **Numbers are exact.** Money and hours are `Decimal`, never float,
  and the printed lines on a statement, print page, or CSV add up to
  the printed total to the last digit.
- **Imports refuse by name.** Every bad row is reported once with its
  line or record number; an empty required field is an error, never
  filled in; the same file twice is refused by name and never doubles
  the account; a file where everything is wrong reports zero entered.
  Arabic CSV from Excel is Windows-1256: it is read in the encoding
  the user chose, strictly, or refused whole — no character is dropped
  or replaced.
- **The screen can undo the screen.** Anything entered from a screen
  can be corrected or withdrawn from a screen, with the history kept
  visible. No fix may require editing the database by hand.
- **Forms stay safe.** Every POST form carries its token, a POST from
  a foreign Origin or Host is refused, and GET forms never carry the
  token in the URL.

## Writing a change

- Start from the worked example: write the expected numbers by hand
  first (the inputs, the arithmetic, the result on screen, print, and
  CSV), then make the program match them. Put that example in the
  test, so the next reader can check the arithmetic without the code.
- A new test fails before the fix and passes after it. Never weaken,
  skip, or delete an assertion to make a suite green; if an
  expectation changes, the worked example beside it shows why.
- One commit per meaningful step: a feature, a fix, or one complete
  move. The commit title says what changed.
- Update `README.md` and `docs/sources.md` in the same commit when a
  screen, a column, or a rule changes, and check that every relative
  link still resolves.
- In the pull request, name the worked example, the test files you
  ran with their result, and any gate you did not run.

## Reporting a problem

Say what you entered, what the screen showed, and what you expected,
with the numbers. For an import problem, include the file format, the
encoding you chose, and the exact refusal message with its line
number. Do not include a real database file or real labeler names.

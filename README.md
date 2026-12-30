# Labelward

Labelward is the QA lead's workbench for a team that labels data for AI:
import a batch, assign it with a double-labeled subset, see who disagrees
with whom, adjudicate with a written reason, see what each labeler gets
wrong, send weak work back, and deliver the final batch with a quality
report. Everything done from the screen can be undone or corrected from
the screen; the history of what changed stays visible.


## Run it

Python 3.10 or newer. The only runtime libraries are structlog
(structured JSON logs) and prometheus-client (metrics), pinned in
`pyproject.toml`, `requirements.lock`, and `uv.lock`:

```sh
python3 -m pip install .
python3 -m labelward
```

On Windows:

```bat
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.lock
.venv\Scripts\python -m labelward
```

The operator log is one JSON line per request on stderr (method, route
template, status, duration; never query strings, form contents, or
record names). `GET /health` answers `ok`; `GET /metrics` answers
Prometheus text format with `labelward_http_requests_total` and
`labelward_http_request_duration_seconds`.

`python3 -m labelward --help` prints the usage and the configuration
variables and exits without starting anything; an unknown argument is
refused by name and nothing is started.

Then open <http://127.0.0.1:8763/>. Stop it with Ctrl-C in that terminal.
Configuration is by environment variable, and the home page shows the
address and database file in use. The home page also links a
**Printable dashboard sheet** — every batch (archived ones named with
their reason) and the recent import reports on one clean page with no
controls, ready to print or save as PDF and sign by hand — and the
same batch rows download as CSV:

| Variable | Meaning | Default |
|---|---|---|
| `LABELWARD_PORT` | Port of the local web screen | `8763` |
| `LABELWARD_HOST` | Address to bind | `127.0.0.1` |
| `LABELWARD_DB` | SQLite database file | `data/labelward.sqlite3` |

For a **fresh, empty database**, start with a new database path, e.g.
`LABELWARD_DB=data/labelward-fresh.sqlite3 python3 -m labelward`.
Back up from the **Backup** screen while the program runs; do not copy
the live file by hand. The startup variables are read as typed: a
`LABELWARD_PORT` that is not a plain whole number from 1 to 65535, a
blank or control-character `LABELWARD_HOST`, and an empty or
control-character `LABELWARD_DB` each refuse startup naming the
variable, with nothing created — an empty database path never opens a
silent temporary database.


## One workday, with numbers

A small day, with every number computed by hand first. The full
step-by-step day is the user-day topic in the index below.

1. **Import.** The lead imports a batch of 10 tasks with the label set
   `positive`, `negative`, `neutral` declared at import. The import
   report says 10 read, 10 imported, 0 rejected; importing the same
   file again is refused by name and nothing is counted twice.
2. **Assign.** Two labelers are named, and the lead chooses 4 of the
   10 tasks to be double-labeled. The other 6 go to one labeler each,
   so 4 + 4 + 6 = 14 assignments stand.
3. **Agreement.** On the 4 double-labeled tasks the two labelers agree
   on 3, so raw agreement is 3 / 4 = 0.7500. Cohen's kappa and
   Krippendorff's alpha stand beside it with their counts; with no
   double-labeled task they are undefined, never 0.
4. **Adjudicate, accept the singles, and deliver.** The 1 disagreement
   is adjudicated with a written reason, so 3 agreed and 1 adjudicated
   make 4 finals. The lead then accepts the 6 single labels as final
   on the batch page, and only then 10 finals stand (4 + 6 = 10).
   Delivering records the final file with its SHA-256; imported =
   delivered + excluded + unlabeled must add up (here 10 = 10 + 0 + 0).
5. **Wages.** The lead declares the period, currency, and rounding
   places — none is preselected. One labeler worked 7.5 hours at the
   agreed rate 20 per hour: 7.5 x 20 = 150.00. The other worked
   5 hours at 20: 5 x 20 = 100.00. The statement total is the sum of
   the rounded lines: 150.00 + 100.00 = 250.00.

## Month close

At month end the lead opens the Month page for the declared period:
every batch in the period, totals that are the plain sum of those
rows, send-backs still open, and the issued month, quarter, or year
frozen as issued. The accountant statement carries one row per active
wage entry and the total its lines add to. The month, issued, and
wages topics in the index below carry the full rules.

## Backup

Back up from the Backup screen while the program runs; do not copy
the live database file by hand. A backup is a consistent copy with a
manifest beside it, and Verify re-reads the copy read-only and checks
the manifest hash and size before a restore is offered. The backup
topic in the index below carries the full rules.

## Where everything else is

- [docs/import.md](docs/import.md)
- [docs/assign.md](docs/assign.md)
- [docs/agreement.md](docs/agreement.md)
- [docs/adjudication.md](docs/adjudication.md)
- [docs/balance-fairness.md](docs/balance-fairness.md)
- [docs/batch-sheets.md](docs/batch-sheets.md)
- [docs/review-queues.md](docs/review-queues.md)
- [docs/batch-compare.md](docs/batch-compare.md)
- [docs/agreement-measures.md](docs/agreement-measures.md)
- [docs/throughput.md](docs/throughput.md)
- [docs/workload.md](docs/workload.md)
- [docs/gold.md](docs/gold.md)
- [docs/errors.md](docs/errors.md)
- [docs/rework.md](docs/rework.md)
- [docs/sample.md](docs/sample.md)
- [docs/forecast.md](docs/forecast.md)
- [docs/split.md](docs/split.md)
- [docs/deliver.md](docs/deliver.md)
- [docs/month.md](docs/month.md)
- [docs/instructions.md](docs/instructions.md)
- [docs/corrections.md](docs/corrections.md)
- [docs/issued.md](docs/issued.md)
- [docs/projects-archive.md](docs/projects-archive.md)
- [docs/wages.md](docs/wages.md)
- [docs/quiz.md](docs/quiz.md)
- [docs/handover.md](docs/handover.md)
- [docs/questions.md](docs/questions.md)
- [docs/payout.md](docs/payout.md)
- [docs/undo.md](docs/undo.md)
- [docs/formats.md](docs/formats.md)
- [docs/backup.md](docs/backup.md)
- [docs/safety.md](docs/safety.md)
- [docs/tests.md](docs/tests.md)
- [docs/sources.md](docs/sources.md)
- [docs/user-day.md](docs/user-day.md)

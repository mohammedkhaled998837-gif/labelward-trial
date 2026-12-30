# Security policy

Labelward is a local workbench. It binds to `127.0.0.1` by default,
stores its data in a local SQLite file. Its only runtime libraries
are structlog and prometheus-client, pinned in `pyproject.toml` and
the lock files. It is not designed to be exposed to a network:
do not bind it to a public interface or put it behind a public proxy.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through the
repository host's private vulnerability reporting, rather than in a
public issue. Include the version or commit, the steps that reproduce
the problem, and what data or action it exposes. A report that shows
a form accepted from another site, a delivered batch changed without
a correction record, or imported content escaping into a spreadsheet
formula is especially useful, because those are the boundaries the
program is built to hold.

## Supported versions

The latest tagged release is supported. Fixes land on the main branch
and in a new tagged release; older tags are not patched.

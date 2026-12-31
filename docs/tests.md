## Tests

This page explains how to run the test suite and what it covers.

```sh
python3 -m unittest discover -s tests -t . -v
```

The suite walks the whole day over HTTP against independently
computed expected numbers, reproduces both published worked examples,
imports the clean, dirty,
edge, and import-bug fixtures with every expected error, and covers
the undo/correct path of every screen action.

Sources: the verified references are collected in
[sources.md](sources.md).

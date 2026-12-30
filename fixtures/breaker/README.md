# Adversarial import fixtures

Malformed files for the import screen. Each must be refused or
reported by name, with nothing silently imported or dropped.

- `truncated.json` — Label Studio JSON cut off mid-record.
- `wrong-types.json` — `data` not an object, `completed_by: true`,
  `choices` as a string instead of a list.
- `duplicate-ids.csv` — task id 1 twice (rows 2 and 3).
- `huge-field.csv` — one 2,000,000-character text field.
- `nested.json` — a 3,000-deep nested object inside `data`.
- `zip-as-json.json` — a real ZIP archive uploaded as Label Studio JSON.
- `gzip-bomb.json` — gzip of 20 MB of zeros (19 KB on disk) uploaded as JSON.
- `nul-byte.csv` — a NUL byte inside a text field.
- `bad-coco.json` — duplicate category id, duplicate image id,
  width `"wide"`, height `-5`, bbox `["x",0,-10,999999999]`,
  duplicate annotation id, annotation for missing image/category.

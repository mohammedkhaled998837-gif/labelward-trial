# Real published files

Published example files, with provenance and licenses below.
Derived copies differ from the originals in exactly the one named
change each.

- `label-studio-task-format-example.json` — verbatim example task from
  https://labelstud.io/guide/task_format.html (single object, string
  annotation id, `result_count: 0` with one result, percent boxes).
- `label-studio-example-derived-error.json` — derived copy, one named
  change: result `value.x` 50.8 → 150.8 (percent over 100).
- `coco-instances-val2017-excerpt.json` — verbatim records excerpted
  from the official COCO 2017 annotations archive
  (http://images.cocodataset.org/annotations/annotations_trainval2017.zip,
  member `annotations/instances_val2017.json`): first 5 images, their
  69 annotations, all 80 categories and 8 licenses. Annotations
  © COCO Consortium, CC BY 4.0; no image files included.
- `coco-excerpt-derived-error.json` — derived copy, one named change:
  first annotation `category_id` → 999999 (no such category).

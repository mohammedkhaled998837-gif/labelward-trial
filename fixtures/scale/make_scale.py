#!/usr/bin/env python3
"""Deterministic 50,000-label scale fixture generator.

Recipe (no randomness): 25,000 tasks, each double-labeled by labeler 11
(Sara) and labeler 12 (Omar) = 50,000 annotations. True label cycles
positive/negative/neutral by task index i (0-based). Sara answers the
next label in the cycle when i % 10 == 9, else the true label. Omar
answers the next label when i % 5 == 4, else the true label. When both
are wrong (i % 10 == 9) they agree on the wrong label.

Expected values:
  tasks 25000, annotations 50000, agree 22500, raw agreement 9/10,
  Cohen's kappa 354166667/416666667 ~= 0.8500000001,
  Krippendorff nominal alpha 14167/16667 ~= 0.8500030,
  Sara matches the true label 22500/25000, Omar 20000/25000.

Usage: TMPDIR=~/workspace/tmp python3 make_scale.py [--out PATH]
Default output: ~/workspace/tmp/labelward-scale-50000.json
The generated file is never committed; this recipe is the fixture.
"""

import argparse
import json
import pathlib

LABELS = ["positive", "negative", "neutral"]
TASKS = 25000


def answer(i, wrong):
    idx = i % 3
    return LABELS[(idx + 1) % 3] if wrong else LABELS[idx]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--out",
        default=str(pathlib.Path.home() / "workspace/tmp/labelward-scale-50000.json"),
    )
    args = ap.parse_args()
    tasks = []
    ann_id = 0
    for i in range(TASKS):
        anns = []
        for labeler, wrong in ((11, i % 10 == 9), (12, i % 5 == 4)):
            ann_id += 1
            anns.append(
                {
                    "id": ann_id,
                    "result": [
                        {
                            "id": f"r{ann_id}",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": [answer(i, wrong)]},
                        }
                    ],
                    "was_cancelled": False,
                    "ground_truth": False,
                    "created_at": "2026-12-01T09:00:00.000000Z",
                    "updated_at": "2026-12-01T09:00:00.000000Z",
                    "lead_time": 1.0,
                    "result_count": 1,
                    "task": i + 1,
                    "completed_by": labeler,
                }
            )
        tasks.append(
            {
                "id": i + 1,
                "created_at": "2026-12-01T08:00:00.000000Z",
                "updated_at": "2026-12-01T09:00:00.000000Z",
                "project": 1,
                "data": {"text": f"رسالة دعم رقم {i + 1} / support message {i + 1}"},
                "annotations": anns,
                "predictions": [],
            }
        )
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(tasks, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out} tasks={TASKS} annotations={ann_id} bytes={out.stat().st_size}")


if __name__ == "__main__":
    main()

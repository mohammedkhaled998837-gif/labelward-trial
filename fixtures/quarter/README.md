# Quarter fixtures

One database, screen only, in this order. Label set for every
classification batch: positive / negative / neutral. Sara = LS
user 11, Omar = 12; name the ids at import. Answers not in a file
are entered on screen exactly as the table below states.

| File | Batch | Created | Import | Answers |
|---|---|---|---|---|
| q-a-label-studio.json | Q-A, 10 tasks | Jan 5 | LS JSON, both labelers' original answers inside | task 9 adjudicate positive; task 10 send Omar back, rework to negative |
| q-b.csv | Q-B, 8 tasks | Jan 31 | CSV unlabeled, overlap 4 (1,3,5,7) | double pos/pos, neg/neg, neu/neu, neu/neg→adj neu; singles Sara pos(2) neg(6), Omar pos(4) neu(8); deliver Feb 2 |
| q-c-coco.json | Q-C, 4 images | Feb 3 | COCO, Sara's boxes inside (person/car/bicycle) | Layla double-labels: same sets imgs 1–3, person only img 4; adjudicate img4 final person+car |
| q-d.csv | Q-D, 6 tasks | Feb 9 | CSV unlabeled, overlap 6 | assign Sara+Omar v1; Omar leaves Feb 10, reassign his 6 to Layla Feb 11 under v2; answers pos/pos ×2, neg/neg ×2, neu/neu, pos/neu→adj positive |
| q-e.csv | Q-E, 5 tasks | Mar 5 | CSV unlabeled, overlap 5, v2 | pos/pos ×2, neg/neg, neu/pos→adj neutral, neg/neu→adj negative |
| q-f.csv | Q-F, 5 tasks | Mar 30 | CSV unlabeled, overlap 2 (1,3), v2 | t1 pos/pos; t3 neg/pos, delivery blocked Mar 31, send Layla back, rework negative; singles Sara neu(2), Layla pos(4); t5 exclude "duplicate message"; deliver Apr 1 |

Quarter totals: imported 38 = delivered 37 + excluded 1 +
unlabeled 0. Training: Layla Mar 20, 0/3 → 2/3, bar 60%.
The Mar 25 correction of Q-A task 9 is positive → negative.

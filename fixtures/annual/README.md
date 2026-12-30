# Annual fixture — fiscal year starting April

Owner of the scenario: the QA lead. The fiscal-year start month
(April here) is the lead's named setting in this fixture; the
program must ask for it and preselect nothing. Every number below
is derived from `months.csv`; the tests must match exactly.
Label set: `positive`, `negative`, `neutral`.
A batch belongs to a month by its creation date (the lead's rule,
printed on every report). Month 1 has 29 imported =
28 delivered + 1 excluded.

## Files

- `months.csv` — 12 issued months, April 2027 – March 2028.
- `quarters-expected.csv` — each quarter is exactly the sum of
  its 3 issued months. No other arithmetic is allowed.
- `annual-expected.csv` — the year is exactly the sum of its
  4 issued quarters, shown as issued ("then"), as corrected
  ("now"), and the delta.
- `projects.csv` — the same year split by client/project.
- `correction-delta.csv` — one correction after Q1 was issued.
- `margins.csv` — per-month answer margins (sum = 2 × compared;
March 8/4/0: 4 agreed positive + 2 agreed negative pairs, so no
neutral final);
  Q1 margins 50/38/4 recompute alpha 1433/2252 from data rows.
- `pairs.csv` — Sara–Omar per quarter and annual (compared 60,
  agreed 47, margins 34/26 and 36/24; kappa 81/146).
- `labelers.csv` — matched then/now with denominators (submitted answers on tasks with a final, double- or single-labeled, so a quarter sum can exceed 2x compared by at most the single finals) per
  quarter and annual (Q1 Sara 34/40 → 35/40, Omar 26/32 → 25/32).

## Expected sums

Quarter 1 (Apr+May+Jun): imported 29+20+10 = **59** =
delivered 57 + excluded 2 + unlabeled 0. Finals by provenance
37 agreed + 8 adjudicated + 12 single = 57; by label
32 positive + 24 negative + 1 neutral = 57.
Compared 22+16+8 = 46, agreed original 17+13+7 = 37,
agreed current 18+14+7 = 39.

Quarter 2: imported 45 = delivered 45. September contains one
detection batch: 5 of the 15 delivered are box-set finals, so
classification finals are 40 (25+7+8), labels 22+15+3 = 40.
Detection is counted and named; it is never pooled into
kappa/alpha and its finals never enter the label counts.

Quarter 3: imported 36 = delivered 35 + excluded 1.
October sends one task back and it is still open when Q3 is
issued (sent 1, reworked 0 in Q3); it is reworked in January,
so Q4 shows sent 1, reworked 2. The annual send-back line
(4 sent, 4 reworked, 0 open) must still reconcile, and the Q3
issued report must keep showing the open one — issuing freezes
it; January's rework is a Q4 event, not a Q3 rewrite.

Quarter 4: imported 24 = delivered 24.

Year as issued ("then"): imported **164** = delivered **161**
+ excluded **3** + unlabeled **0**. Classification finals
101 agreed + 23 adjudicated + 32 single = **156** =
87 positive + 60 negative + 9 neutral; delivered 161 =
156 classification finals + 5 detection box-set finals.
Deliveries 24 versions then, 25 now (the corrected delivery
adds a version). Send-backs 4 sent / 4 reworked / 0 open at
year end (`sendback_open` per month/quarter). Compared 125, agreed original 101,
agreed current 109. Raw agreement original 101/125 = 0.8080,
current 109/125 = 0.8720 — pooled from counts, never the
average of quarterly rates.

## Agreement is recomputed, never averaged

Quarterly kappa/alpha are not averaged into annual ones. Pooled
alpha is recomputed from the underlying answers of same-label-set
classification batches; kappa is recomputed per labeler pair.
Worked check for Q1 original alpha: compared 46, agreed 37,
disagreed 9, answer margins positive 50 / negative 38 /
neutral 4 (n = 92). D_o = 9/46.
D_e = 1 − (50·49 + 38·37 + 4·3)/(92·91) = 1126/2093.
Alpha = 1 − D_o/D_e = **1433/2252 ≈ 0.6363**.
Worked pair check, Sara–Omar for the year: compared 60,
agreed 47, Sara margins 34/26, Omar margins 36/24
(positive/negative in the paired subset).
p_o = 47/60, p_e = (34·36 + 26·24)/3600 = 77/150,
kappa = **81/146 ≈ 0.5548**. A program that averages the four
quarterly kappas and prints a different number fails this
fixture even if every count above is right.

## The correction (then / now / delta)

In October, after Q1 was issued, one Month-1 adjudicated final
is corrected negative → positive on a new fact with a written
reason (the correction flow). Answers do not change, so agreement
does not move. Q1 labels then 32/24/1, now 33/23/1.
Annual labels then 87/60/9, now 88/59/9. Provenance and
compared/agreed are unchanged; Sara's matched count rises by 1
(Q1 34/40 → 35/40, annual 95/112 → 96/112) and Omar's falls
by 1 (Q1 26/32 → 25/32, annual 61/74 → 60/74), denominators
unchanged. "Then" is the sum of the issued child versions
named on the annual (Q1 v1 + Q2 v1 + Q3 v1 + Q4 v1) even
though the annual is issued after the October correction. The issued Q1
report and the issued annual "then" column stay byte-identical;
the correction appears only as named caused delta lines
(`correction-delta.csv`), never as a silent restatement.

## Projects

Project A 100 = 98 + 2, Project B 50 = 49 + 1 (including the
5 detection delivered, so B classification finals are 44),
Unassigned 14 = 14 + 0. Project rows sum to the annual row
exactly; unassigned is counted openly, never dropped or
spread across projects.

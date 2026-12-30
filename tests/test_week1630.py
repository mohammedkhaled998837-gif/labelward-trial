"""One batch's whole week, hand-calculated first, over HTTP.

Expected values, worked out before looking at any program output:
14 tasks. W01-W10 double-labeled, W11/W12 single, W13/W14 unlabeled.
Original agreement 6/10; margins Lina 5/4/1, Yara 4/5/1 (pos/neg/neu),
pe = 41/100, kappa = 19/59.
Change Yara W09 positive->negative and withdraw Yara W10: compared 9,
agreement 4/9; margins Lina 5/3/1, Yara 3/5/1, pe = 31/81, kappa = 0.1.
Partial delivery: 9 delivered + 5 explicitly excluded = 14.
Finished: 13 delivered + 1 excluded = 14; positive 6, negative 7;
agreed 5, adjudicated 5, single-labeled 3.
Gold G1/G2 mid-week: Lina 2/2, Yara 1/2; agreement and delivery
counts stay on the 14 real tasks.
Capacity forecast after assignment: Lina and Yara each have 1
pending task (W13/W14); leader rates Lina 1/day, Yara 0.5/day,
start 2026-12-21 -> Lina finishes 2026-12-21, Yara 2026-12-22,
batch finish 2026-12-22.
Correcting delivered W13 positive->neutral: positive 5, negative 7,
neutral 1, total still 13, earlier delivery files frozen.
Review sample at week's end: population 13 finals, size 4, seed 3,
95% confidence; 1 error in 4 reviewed = 0.2500, Wilson interval
[0.0456, 0.6994].
Triage after the change/cancel: blocking disagreements W05-W09 = 5;
Duplicate check: every week text is "week message Wnn", so each
pair shares 2 of 4 distinct words = 0.5; at threshold 0.5 there
are C(14,2) = 91 pairs over 14 tasks, gold never enters.
by label pair W08 (negative/neutral), W05/W06/W09
(negative/positive, by id), W07 (neutral/positive).
Throughput after assignment: every week annotation carries
lead_time 60 except Lina W01 600 and Yara W02 10. Lina and Yara
each answered 11 current tasks (10 double + 1 single), timed 11;
Lina total 1200, median 60, 33 tasks/hour; Yara total 610,
median 60, 64.9180 tasks/hour.
Lead-time outliers at factor 3: timed 22 (10, 60x20, 600),
median 60; slow Lina W01 600 (ratio 10.0000), fast Yara W02 10
(ratio 0.1667).
Confusion at partial delivery (9 finals W01-W07,W11,W12):
Lina compared 8 correct 7, matrix pos[4,0,0] neg[1,3,0]
neutral[0,0,0], precision pos 0.8 neg 1 neutral undefined,
recall pos 1 neg 0.75 neutral undefined. Yara compared 8
correct 6, matrix pos[2,0,1] neg[1,4,0] neutral[0,0,0],
precision pos 2/3 neg 1 neutral 0, recall pos 2/3 neg 0.8
neutral undefined.
"""

import unittest

from tests.week1630_part1 import WeekPart1
from tests.week1630_part2 import WeekPart2
from tests.week1630_part3 import WeekPart3
from tests.week1630_part4 import WeekPart4
from tests.week1630_part5 import WeekPart5
from tests.week1630_part6 import WeekPart6
from tests.week1630_part7 import WeekPart7
from tests.week1630_part8 import WeekPart8


class WeekTest(
    WeekPart1,
    WeekPart2,
    WeekPart3,
    WeekPart4,
    WeekPart5,
    WeekPart6,
    WeekPart7,
    WeekPart8,
):
    def test_the_whole_week(self) -> None:
        self.week_part_1()
        self.week_part_2()
        self.week_part_3()
        self.week_part_4()
        self.week_part_5()
        self.week_part_6()
        self.week_part_7()
        self.week_part_8()


if __name__ == "__main__":
    unittest.main()

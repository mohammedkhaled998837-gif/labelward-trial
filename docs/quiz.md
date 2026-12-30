### 13a. Guideline quiz, before work starts

This page explains the guideline quiz you write yourself before work starts.

Open **Guideline quiz** and write the check yourself: the quiz
title, the pass mark percent, each question, and its expected
answer. No source can choose your questions or your mark, so
nothing is preselected — a blank mark, a mark over 100, a blank
prompt or expected answer, a second standing quiz with the same
title, or the same question twice in one quiz is refused by name
and nothing is saved. Record each labeler's attempt from the quiz
page: every standing question needs an answer, and a blank answer
is refused naming its question. An answer counts correct when it
equals the expected answer after trimming and ignoring letter
case; the score is correct / total as a percent, and at the mark
passes. The pass mark is recorded on the attempt itself, so a
later quiz never re-judges an old attempt. Retakes are allowed;
the quiz page shows each labeler's standing attempts, best
percent, and latest result, beside the median best — the middle
best percent across attempted labelers, or the mean of the two
middle values for an even count (NIST/SEMATECH e-Handbook
1.3.5.1), undefined when nobody has a standing attempt, on the
quiz list, the printable sheets, and the quizzes CSV column
`median_best_percent`. **Attempts CSV** exports one row
per attempt, and the **Printable guideline quiz sheet** prints the
same record for paper or PDF without the expected answers, with
withdrawn questions and attempts named outside the counts and the
latest pass share undefined when nobody has a standing attempt.
Beside it the quiz page, the printed sheet, and **Attempts
CSV** (column `median_attempt_percent` on every row) show the median
attempt percent: the middle percent of the standing attempts, or
the mean of the two middle percents for an even count (median
after the NIST/SEMATECH e-Handbook of Statistical Methods
1.3.5.1); withdrawn attempts stay outside it, and with no
standing attempt it is undefined, never 0. The
quiz list itself prints as a clean sheet (**Printable guideline
quizzes** on that page) and downloads as CSV with the same quizzes,
pass marks, and latest-passed counts, a withdrawn quiz named with
its reason and answers never shown. Withdraw or restore a quiz, a question, or an
attempt with a reason, all from the screen, and every creation,
attempt, withdrawal, and restore stays on the **Printable quiz
decisions** register (with the same rows as CSV) even after a
restore clears the withdrawn fields. Beside the register
counts, the printable register and every CSV
row (`median_quiz_decisions_per_actor`) show the median quiz
decisions per actor: the middle recorded quiz
created/attempt/withdrawn/restored decision count per actor
named in the register, each such actor weighted
equally (NIST/SEMATECH e-Handbook 1.3.5.1). A decision with no
recorded actor stays outside the median, an actor with no
recorded decision is not invented as a zero, with no named
actor at all it is undefined, never 0, and no typical
decision count is imposed; a withdrawn quiz
refuses new questions and attempts until restored, and restoring
a question is refused while a standing question already asks the
same thing, so no question is counted twice.

Sources: the verified references are collected in
[sources.md](sources.md).

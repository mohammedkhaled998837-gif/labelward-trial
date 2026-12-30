### 10. Correcting an old final, in the open

This page explains how a delivered final is corrected in the open, with every version kept.

Owner: the QA lead. There is no external source for when a final
may change, so the program invents no rule about it — it requires
the lead's **new fact** and written reason, by name, and keeps every
version honest. On a delivered task's page, **Correct delivered
final** asks for the corrected label (or box set), the new fact,
why the old final is being corrected, and who corrects it.
**Preview correction** names the affected batch and month and the
exact diff the correction causes — final, provenance, per-label
counts, agreement (raw, kappa, alpha, including delta 0 when the
answers did not move), per-labeler profiles, and month totals —
before anything is saved. Cancelling, a blank fact or reason, or
"correcting" to the same final changes nothing. Confirming creates
the corrected delivery files and quality report as a **new delivery
version** beside the frozen old one; the old files stay
byte-identical, the new report names the old decision and reason,
the new fact and reason, the diff, and the old files' SHA-256.
The same discipline covers an adjudicated final, an accepted
single label, and overriding an agreed final. Only a final frozen
in the current delivery version can be corrected: a task that was
never delivered (blank, excluded as unfinished, or finished after
that version was frozen) is refused by name — finish it through
adjudication or accept-single and deliver a new version first, so
the correction path never invents a final. Re-adjudicating or
undoing a delivered final through the ordinary forms is refused
and points here, so no final changes in secret. The month report
shows **then -> now (delta)** for corrected batches and totals; it
never silently restates an old report. **Withdraw correction**
(with a written reason, on the task page) restores the previous
decision exactly and makes the prior delivery version current
again; the withdrawn version and its files stay on record, marked
withdrawn, and the history shows both steps. The new fact, the
correction and withdrawal reasons, and the names of who corrects or
withdraws are read as typed: a control character is refused by name,
naming the field and its U+XXXX code, and nothing changes, while tab,
line breaks in the long texts, and Arabic pass whole.
The batch screen's **Final corrections** section also prints as a
clean sheet with a CSV beside it, same rows as the screen, withdrawn
corrections named with who withdrew them and why. The same
corrections across every batch print as one register with a CSV
beside it, newest first, each row naming its batch as recorded now.
Beside the register counts, the printable register and every CSV
row (`median_final_corrections_per_batch`) show the median final
corrections per batch: the middle recorded final-correction count
per batch named in the register, each such batch weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1); a batch with no recorded final
correction is not invented as a zero, with no correction at all it
is undefined, never 0, and no typical correction count is imposed.
The same register and every CSV row
(`median_all_final_corrections_per_actor`) also show the median
final corrections per actor across batches: the middle recorded
final-correction count per named actor across batches, each such
actor weighted equally (NIST/SEMATECH e-Handbook 1.3.5.1); a
correction with no recorded actor stays outside, an actor with no
recorded correction is not invented as a zero, with no named actor
at all it is undefined, never 0, and no typical correction count
is imposed.

Sources: the verified references are collected in
[sources.md](sources.md).

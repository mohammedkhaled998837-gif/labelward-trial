"""Training session methods split from store_training.py; behavior unchanged."""

from collections.abc import Sequence
from typing import TypedDict

from .store_batches_types import BatchRow
from .store_common import (
    StoreError,
    check_name_length,
    check_no_control_chars,
    entry_date,
    now_iso,
    recorded_date,
    typed_percent,
)
from .store_contract import StoreContract
from .store_training_types import (
    TrainingSessionRow,
    exercise_row,
    label_set,
    session_row,
)


class _ExerciseSeed(TypedDict):
    """One exercise gathered from an adjudicated disagreement, before
    it is stored on the new session."""

    item_id: int
    batch_id: int
    external_id: str
    before_label: str
    expected_label: str


class StoreTrainingSessionsMixin(StoreContract):
    # ------------------------------------------ training (item 4c)
    # Exercises come from adjudicated disagreements the labeler took
    # part in, re-labeled blind. Before = their original match on
    # exactly those tasks; after = the blind re-label match on the
    # same tasks, so denominators are comparable. The bar is named
    # and set by the lead; nothing is preselected. Training answers
    # live in their own tables and never enter production finals,
    # agreement, or profiles.

    def _refuse_left_training(self, labeler_id: int, action: str) -> None:
        """New training work for a labeler recorded as left is
        refused by name, whether the session is being created,
        answered, or attended after they left."""
        labeler = self.get_labeler(labeler_id)
        if labeler and labeler.get("status") == "left":
            raise StoreError(
                f"{labeler['name']} left the team "
                f"({labeler.get('left_date') or labeler['left_at']}: "
                f"{labeler['left_reason']}) and {action}; nothing was "
                "saved. Reactivate them on the Labelers screen if "
                "that record is wrong"
            )

    def create_training_session(
        self,
        labeler_id: int,
        name: str | None,
        bar_name: str | None,
        bar_percent: float | str | None,
        created_by: str | None,
        batch_id: int | None = None,
        confirm_zero_bar: bool = False,
        recorded_date_value: str | None = None,
        **kw: str | None,
    ) -> TrainingSessionRow:
        if "recorded_date" in kw:
            recorded_date_value = kw.pop("recorded_date")
        if kw:
            raise TypeError(f"unexpected {sorted(kw)}")
        check_no_control_chars(name or "", "training session name")
        check_no_control_chars(bar_name or "", "training bar name")
        check_no_control_chars(created_by or "", "who set up the training")
        session_date = recorded_date(recorded_date_value, "training recorded date")
        session_name = (name or "").strip()
        bar_label = (bar_name or "").strip()
        creator = (created_by or "").strip()
        if not session_name:
            raise StoreError("name the training session")
        check_name_length(session_name, "training session name")
        check_name_length(bar_label, "training bar name")
        check_name_length(creator, "who set up the training")
        if not bar_label or bar_percent is None or str(bar_percent) == "":
            raise StoreError(
                "name the bar and set its percent; the program does "
                "not choose a quality bar for you"
            )
        bar = typed_percent(bar_percent, "bar percent")
        if not 0 <= bar <= 100:
            raise StoreError("bar percent must be between 0 and 100")
        if bar == 0 and not confirm_zero_bar:
            raise StoreError(
                "a bar of 0% cannot be missed; confirm explicitly "
                "that a 0% bar is intended, or set a real bar"
            )
        if not creator:
            raise StoreError("record who set up the training")
        labeler = self.get_labeler(labeler_id)
        if not labeler:
            raise StoreError("labeler not found")
        self._refuse_left_training(labeler_id, "takes no new training session")
        batches: Sequence[BatchRow | None] = (
            [self.get_batch(batch_id)] if batch_id is not None else self.list_batches()
        )
        exercises: list[_ExerciseSeed] = []
        for batch in batches:
            if not batch or batch["task_type"] == "detection":
                continue
            quality = self.quality(batch["id"])
            for state in quality["states"]:
                if not state["adjudication"]:
                    continue
                final = state["final"]
                if not final or final["label"] is None:
                    continue
                mine = [
                    s
                    for s in state["all_submissions"]
                    if s["labeler_id"] == labeler_id and s["original_label"] is not None
                ]
                if not mine:
                    continue
                before_label = mine[0]["original_label"]
                if before_label is None:
                    continue
                exercises.append(
                    {
                        "item_id": state["item"]["id"],
                        "batch_id": batch["id"],
                        "external_id": state["item"]["external_id"],
                        "before_label": before_label,
                        "expected_label": final["label"],
                    }
                )
        if not exercises:
            raise StoreError(
                f"{labeler['name']} has no adjudicated disagreements "
                "to train on in the chosen scope; no session was created"
            )
        with self.db:
            cur = self.db.execute(
                "INSERT INTO training_sessions (labeler_id, labeler_name, "
                "name, bar_name, bar_percent, status, created_by, "
                "created_at, recorded_date) "
                "VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?)",
                (
                    labeler_id,
                    labeler["name"],
                    session_name,
                    bar_label,
                    bar,
                    creator,
                    now_iso(),
                    session_date or entry_date(),
                ),
            )
            session_id = int(cur.lastrowid or 0)
            for exercise in exercises:
                self.db.execute(
                    "INSERT INTO training_exercises (session_id, item_id, "
                    "batch_id, external_id, before_label, expected_label) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        exercise["item_id"],
                        exercise["batch_id"],
                        exercise["external_id"],
                        exercise["before_label"],
                        exercise["expected_label"],
                    ),
                )
            self._event(
                None,
                None,
                "training-created",
                creator,
                f"{session_name} for {labeler['name']}: "
                f"{len(exercises)} exercises, bar "
                f"{bar_label} {bar:.2f}%",
            )
        return self._require_training_session(session_id)

    def get_training_session(self, session_id: int) -> TrainingSessionRow | None:
        row = self.db.execute(
            "SELECT * FROM training_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if not row:
            return None
        exercises = [
            exercise_row(erow)
            for erow in self.db.execute(
                "SELECT e.*, i.text, i.image, b.name AS batch_name, "
                "b.label_set_json FROM training_exercises e "
                "JOIN items i ON i.id = e.item_id "
                "JOIN batches b ON b.id = e.batch_id "
                "WHERE e.session_id = ? ORDER BY e.id",
                (session_id,),
            )
        ]
        return session_row(row, exercises)

    def _require_training_session(self, session_id: int) -> TrainingSessionRow:
        session = self.get_training_session(session_id)
        if session is None:
            raise StoreError("training session not found")
        return session

    def list_training_sessions(self) -> list[TrainingSessionRow]:
        return [
            session
            for r in self.db.execute(
                "SELECT id FROM training_sessions ORDER BY id DESC"
            )
            if (session := self.get_training_session(int(r["id"]))) is not None
        ]

    def answer_training_exercise(
        self, exercise_id: int, label: str | None, actor: str | None
    ) -> TrainingSessionRow:
        chosen = (label or "").strip()
        if not chosen:
            raise StoreError("choose a label before submitting")
        row = self.db.execute(
            "SELECT e.*, s.status AS session_status, "
            "s.labeler_id AS session_labeler_id, "
            "s.labeler_name AS session_labeler, b.label_set_json "
            "FROM training_exercises e "
            "JOIN training_sessions s ON s.id = e.session_id "
            "JOIN batches b ON b.id = e.batch_id WHERE e.id = ?",
            (exercise_id,),
        ).fetchone()
        if not row:
            raise StoreError("training exercise not found")
        if row["session_status"] != "open":
            raise StoreError(
                f"this training session is {row['session_status']}; "
                "reopen it before answering"
            )
        if chosen not in label_set(str(row["label_set_json"])):
            raise StoreError(f"{chosen!r} is not in the label set")
        if (actor or "").strip() != row["session_labeler"]:
            raise StoreError(
                f"this is {row['session_labeler']}'s training; "
                f"{(actor or '').strip() or 'an unnamed actor'} cannot "
                "answer it. Nothing was saved"
            )
        self._refuse_left_training(
            int(row["session_labeler_id"]), "answers no training exercise"
        )
        with self.db:
            self.db.execute(
                "UPDATE training_exercises SET answer_label = ?, "
                "answered_at = ? WHERE id = ?",
                (chosen, now_iso(), exercise_id),
            )
            if row["answer_label"] is not None:
                self._event(
                    None,
                    int(row["item_id"]),
                    "training-answer-corrected",
                    actor,
                    f"exercise {exercise_id}: {row['answer_label']} -> {chosen}",
                )
        return self._require_training_session(int(row["session_id"]))

    def _training_session_open(self, session_id: int) -> TrainingSessionRow:
        session = self.get_training_session(session_id)
        if not session:
            raise StoreError("training session not found")
        if session["status"] != "open":
            raise StoreError(
                f"this training session is {session['status']} and "
                "its measurement is frozen; reopen it with a written "
                "reason before changing answers, exercises, "
                "attendance, or the bar. Nothing changed"
            )
        return session

    def withdraw_training_answer(
        self, exercise_id: int, actor: str | None
    ) -> TrainingSessionRow:
        row = self.db.execute(
            "SELECT * FROM training_exercises WHERE id = ?", (exercise_id,)
        ).fetchone()
        if not row:
            raise StoreError("training exercise not found")
        self._training_session_open(int(row["session_id"]))
        if row["answer_label"] is None:
            raise StoreError("that exercise has no answer to withdraw")
        with self.db:
            self.db.execute(
                "UPDATE training_exercises SET answer_label = NULL, "
                "answered_at = NULL WHERE id = ?",
                (exercise_id,),
            )
            self._event(
                None,
                int(row["item_id"]),
                "training-answer-withdrawn",
                actor,
                f"exercise {exercise_id}",
            )
        return self._require_training_session(int(row["session_id"]))

    def remove_training_exercise(
        self, exercise_id: int, actor: str | None, reason: str | None
    ) -> TrainingSessionRow:
        check_no_control_chars(
            reason or "", "exercise removal reason", allow_newlines=True
        )
        check_no_control_chars(actor or "", "who removes this exercise")
        written_reason = (reason or "").strip()
        if not written_reason:
            raise StoreError("write why the exercise is removed")
        row = self.db.execute(
            "SELECT * FROM training_exercises WHERE id = ?", (exercise_id,)
        ).fetchone()
        if not row:
            raise StoreError("training exercise not found")
        self._training_session_open(int(row["session_id"]))
        if row["answer_label"] is not None:
            raise StoreError(
                "an answered exercise stays in the measurement; "
                "withdraw the answer first if it was recorded wrong"
            )
        with self.db:
            self.db.execute(
                "DELETE FROM training_exercises WHERE id = ?", (exercise_id,)
            )
            self._event(
                None,
                int(row["item_id"]),
                "training-exercise-removed",
                actor,
                written_reason,
            )
        return self._require_training_session(int(row["session_id"]))

    def mark_training_attendance(
        self, session_id: int, recorded_by: str | None
    ) -> TrainingSessionRow:
        check_no_control_chars(recorded_by or "", "who marked attendance")
        recorder = (recorded_by or "").strip()
        if not recorder:
            raise StoreError("record who marked attendance")
        session = self._training_session_open(session_id)
        self._refuse_left_training(session["labeler_id"], "attends no training session")
        with self.db:
            self.db.execute(
                "UPDATE training_sessions SET attended_at = ?, "
                "attended_recorded_by = ? WHERE id = ?",
                (now_iso(), recorder, session_id),
            )
            self._event(
                None,
                None,
                "training-attendance",
                recorder,
                f"{session['labeler_name']} attended {session['name']}",
            )
        return self._require_training_session(session_id)

    def complete_training_session(
        self, session_id: int, actor: str | None
    ) -> TrainingSessionRow:
        check_no_control_chars(actor or "", "who completes this session")
        session = self.get_training_session(session_id)
        if not session:
            raise StoreError("training session not found")
        if session["status"] != "open":
            raise StoreError(f"session is {session['status']}")
        if not session["attended_at"]:
            raise StoreError(
                "attendance is not recorded; mark attendance by name before completing"
            )
        if not session["total"]:
            raise StoreError(
                "this session has 0 exercises left; a 0/0 session "
                "measured nothing and cannot be completed"
            )
        if session["after_answered"] < session["total"]:
            raise StoreError(
                f"{session['after_answered']}/{session['total']} "
                "exercises answered; the bar is judged on the whole set"
            )
        with self.db:
            self.db.execute(
                "UPDATE training_sessions SET status = 'completed', "
                "completed_at = ?, completed_by = ? WHERE id = ?",
                (now_iso(), actor, session_id),
            )
            self._event(
                None,
                None,
                "training-completed",
                actor,
                f"{session['name']}: before "
                f"{session['before_matched']}/"
                f"{session['before_compared']}, after "
                f"{session['after_matched']}/"
                f"{session['after_answered']}, bar "
                f"{session['bar_name']} {session['bar_percent']:.2f}% "
                f"{'met' if session['bar_met'] else 'not met'}",
            )
        return self._require_training_session(session_id)

    def cancel_training_session(
        self, session_id: int, actor: str | None, reason: str | None
    ) -> TrainingSessionRow:
        check_no_control_chars(
            reason or "", "training cancel reason", allow_newlines=True
        )
        check_no_control_chars(actor or "", "who cancels this session")
        written_reason = (reason or "").strip()
        if not written_reason:
            raise StoreError("write why the session is cancelled")
        session = self._training_session_open(session_id)
        with self.db:
            self.db.execute(
                "UPDATE training_sessions SET status = 'cancelled', "
                "cancelled_at = ?, cancelled_by = ?, cancel_reason = ? "
                "WHERE id = ?",
                (now_iso(), actor, written_reason, session_id),
            )
            self._event(
                None,
                None,
                "training-cancelled",
                actor,
                f"{session['name']}: {written_reason}",
            )
        return self._require_training_session(session_id)

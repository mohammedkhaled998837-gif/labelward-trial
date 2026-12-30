"""Batch import methods split from store_batches.py; behavior
unchanged."""

import json
import re
from collections import defaultdict
from collections.abc import Mapping

from .import_common import ImportedAnnotation, ImportResult
from .store_batches_import_insert import StoreBatchesImportInsertMixin
from .store_batches_types import (
    _imported_annotations,
    _str_dict,
)
from .store_common import (
    MAX_NAME_CHARS,
    StoreError,
    canonical_name,
    check_name_length,
    check_no_control_chars,
    entry_date,
    identity_key,
    now_iso,
    recorded_date,
)
from .store_contract import StoreContract


class StoreBatchesImportMixin(StoreBatchesImportInsertMixin, StoreContract):
    # --------------------------------------------------------------- import

    def create_batch_from_import(
        self,
        name: str,
        task_type: str,
        label_set: list[str] | None,
        source_format: str,
        parse_result: ImportResult,
        box_coord: str | None = None,
        content_hash: str | None = None,
        encoding: str | None = None,
        label_from_name: str | None = None,
        recorded_date_value: str | None = None,
        project_answer: str | None = None,
        project_actor: str | None = None,
        **kw: str | None,
    ) -> tuple[int | None, int]:
        if "recorded_date" in kw:
            recorded_date_value = kw.pop("recorded_date")
        if kw:
            raise TypeError(f"unexpected {sorted(kw)}")
        batch_date = recorded_date(recorded_date_value, "batch recorded date")
        check_no_control_chars(name, "batch name")
        name = canonical_name(name)
        if not name:
            raise StoreError("batch name is required; name the batch")
        check_name_length(name, "batch name")
        if task_type not in ("classification", "detection"):
            raise StoreError("task type must be classification or detection")
        labels = label_set or parse_result.get("labels_from_file") or []
        # Label identity is canonical (NFC, format characters removed,
        # case-insensitive), like instruction-set labels and
        # add/rename label: look-alike spellings are one label and
        # are refused naming the existing spelling, never stored as
        # two labels splitting agreement and finals. The 300 limit
        # is the add/rename label limit.
        labels = [canonical_name(label) for label in labels if canonical_name(label)]
        if not labels:
            raise StoreError(
                "label set is required; the program does not invent labels"
            )
        seen_labels: dict[str, str] = {}
        for label in labels:
            if len(label) > MAX_NAME_CHARS:
                raise StoreError(
                    f"label name is {len(label)} characters; the limit "
                    f"is {MAX_NAME_CHARS}; shorten it; 0 imported, "
                    "nothing was imported"
                )
            if identity_key(label) in seen_labels:
                raise StoreError(
                    f"label {label!r} is already in the label set as "
                    f"{seen_labels[identity_key(label)]!r} (label "
                    "identity ignores letter case, format characters, and whitespace "
                    "characters); keep each label once; 0 imported, "
                    "nothing was imported"
                )
            seen_labels[identity_key(label)] = label
        items = parse_result["items"]
        if items:
            # Task identity within the file is canonical the same
            # way, and answers carry the stored label spelling, even
            # for a parse result built outside the importers.
            seen_items: dict[str, str] = {}
            for item in items:
                item["external_id"] = canonical_name(item["external_id"])
                external_id = str(item["external_id"])
                if identity_key(external_id) in seen_items:
                    raise StoreError(
                        f"task id {external_id!r} is the same "
                        f"task as "
                        f"{seen_items[identity_key(external_id)]!r} "
                        "(identity ignores letter case, format "
                        "characters, and whitespace); 0 imported, "
                        "nothing was imported"
                    )
                seen_items[identity_key(external_id)] = external_id
                raw_annotations = item.get("annotations")
                if isinstance(raw_annotations, list):
                    for ann in raw_annotations:
                        if isinstance(ann, dict):
                            ann_label = ann.get("label")
                            if isinstance(ann_label, str) and ann_label:
                                ann["label"] = seen_labels.get(
                                    identity_key(ann_label), ann_label
                                )
        if items and content_hash:
            # The same file applied twice must not double the batch: the
            # file's content hash is its identity, unique in the database.
            existing = self.db.execute(
                "SELECT id, name FROM batches WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
            if existing:
                raise StoreError(
                    f"this exact file was already imported as batch "
                    f"#{existing['id']} ({existing['name']!r}); importing it "
                    "again would double the batch, so nothing was imported "
                    "and the counts are unchanged. If that batch was "
                    "imported with wrong settings, delete the batch "
                    "(reverse the import) first, then import again"
                )
        if items:
            # Batch identity is canonical and case-insensitive, like
            # projects and labelers: look-alike spellings (case,
            # format characters, whitespace, NFD) are the same batch,
            # never a second one.
            existing_name = next(
                (
                    row
                    for row in self.db.execute("SELECT id, name FROM batches")
                    if identity_key(row["name"]) == identity_key(name)
                ),
                None,
            )
            if existing_name:
                raise StoreError(
                    f"a batch named {existing_name['name']!r} already "
                    f"exists (#{existing_name['id']}); give this batch "
                    "its own name; 0 imported"
                )
        # Project answer: the screen always asks and passes it
        # (none|existing:<id>|new:<name>); an empty answer is
        # refused, never guessed. Direct internal callers that omit
        # it leave the batch Unassigned, counted as such.
        project_id: int | None = None
        new_project_name: str | None = None
        if project_answer is not None:
            raw_answer = str(project_answer)
            answer = raw_answer.strip(" \t")
            if answer.startswith("new:"):
                check_no_control_chars(raw_answer, "project name")
            else:
                # Read the answer as typed: strip() would silently
                # drop whitespace control characters around it.
                try:
                    check_no_control_chars(raw_answer, "project answer")
                except StoreError as error:
                    raise StoreError(
                        f"{error}; 0 imported, nothing was imported"
                    ) from None
            if answer == "none":
                project_id = None
            elif answer.startswith("existing:"):
                # Plain digits only: raw int() also reads 1_0 as
                # project 10 and +1 as project 1, silently.
                if not re.fullmatch(r"\d+", answer.split(":", 1)[1]):
                    raise StoreError(
                        f"project answer {answer!r} is not a project; "
                        "0 imported, nothing was imported"
                    )
                try:
                    project_id = int(answer.split(":", 1)[1])
                except ValueError:
                    raise StoreError(
                        f"project answer {answer!r} is not a project; "
                        "0 imported, nothing was imported"
                    ) from None
                project = self.get_project(project_id)
                if (
                    project is None
                    or project["merged_into_id"]
                    or project["withdrawn_at"]
                ):
                    raise StoreError(
                        "that project is not an active project; "
                        "0 imported, nothing was imported"
                    )
            elif answer.startswith("new:"):
                new_project_name = canonical_name(answer[4:])
                if not new_project_name:
                    raise StoreError(
                        "name the new project; 0 imported, nothing was imported"
                    )
                check_name_length(new_project_name, "project name")
                # Who creates the project at import is read as
                # typed, like the project screen doors: a control
                # character would otherwise be stored invisibly.
                check_no_control_chars(
                    project_actor or "", "who creates the new project"
                )
                if not (project_actor or "").strip():
                    raise StoreError(
                        "name who creates the new project; "
                        "0 imported, nothing was imported"
                    )
                clash = next(
                    (
                        row
                        for row in self.db.execute("SELECT id, name FROM projects")
                        if identity_key(row["name"]) == identity_key(new_project_name)
                    ),
                    None,
                )
                if clash:
                    raise StoreError(
                        f"a project named {clash['name']!r} already "
                        f"exists (#{clash['id']}); choose it instead "
                        "of creating it again. 0 imported"
                    )
            else:
                raise StoreError(
                    "choose the batch's project — an existing project, "
                    "a new project by name, or explicitly No project "
                    "(counted as Unassigned); nothing is preselected "
                    "and 0 was imported"
                )
        batch_id: int | None = None
        with self.db:
            if items and new_project_name:
                cur = self.db.execute(
                    "INSERT INTO projects (name, created_by, "
                    "created_at) VALUES (?, ?, ?)",
                    (new_project_name, (project_actor or "").strip(), now_iso()),
                )
                project_id = cur.lastrowid
                self._project_history(
                    project_id,
                    None,
                    "create",
                    None,
                    new_project_name,
                    None,
                    project_actor,
                )
            if items:
                cur = self.db.execute(
                    "INSERT INTO batches (name, task_type, label_set_json, "
                    "source_format, box_coord, content_hash, label_from_name, "
                    "created_at, recorded_date, project_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        name,
                        task_type,
                        json.dumps(labels, ensure_ascii=False),
                        source_format,
                        box_coord,
                        content_hash,
                        label_from_name,
                        now_iso(),
                        batch_date or entry_date(),
                        project_id,
                    ),
                )
                batch_id = cur.lastrowid
                if batch_id is None:
                    raise StoreError(
                        "the new batch could not be recorded; nothing was imported"
                    )
                for position, item in enumerate(items, start=1):
                    cur = self.db.execute(
                        "INSERT INTO items (batch_id, external_id, text, image, "
                        "width, height, metadata_json, source_json, position) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            batch_id,
                            item["external_id"],
                            item["text"],
                            item["image"],
                            item["width"],
                            item["height"],
                            json.dumps(
                                _str_dict(item["metadata"], "task metadata"),
                                ensure_ascii=False,
                            ),
                            json.dumps(
                                _str_dict(item["source"], "task source record"),
                                ensure_ascii=False,
                            ),
                            position,
                        ),
                    )
                    item_id = cur.lastrowid
                    if item_id is None:
                        raise StoreError(
                            "an imported task could not be recorded; "
                            "nothing was imported"
                        )
                    raw_predictions = item.get("predictions")
                    if isinstance(raw_predictions, list):
                        for prediction in raw_predictions:
                            if not isinstance(prediction, Mapping):
                                continue
                            self.db.execute(
                                "INSERT INTO predictions (batch_id, item_id, "
                                "model_version, predicted_label, confidence) "
                                "VALUES (?, ?, ?, ?, ?)",
                                (
                                    batch_id,
                                    item_id,
                                    str(prediction.get("model_version") or ""),
                                    str(prediction.get("predicted_label") or ""),
                                    prediction.get("confidence"),
                                ),
                            )
                    by_annotator: dict[str, list[ImportedAnnotation]] = defaultdict(
                        list
                    )
                    for ann in _imported_annotations(item):
                        by_annotator[ann["annotator"]].append(ann)
                    for annotator, anns in by_annotator.items():
                        labeler_id = self._labeler_id_in_transaction(annotator)
                        active = [a for a in anns if not a["cancelled"]]
                        cancelled = [a for a in anns if a["cancelled"]]
                        for _ in cancelled:
                            self.db.execute(
                                "INSERT INTO cancelled_annotations "
                                "(item_id, labeler_id, created_at) VALUES (?, ?, ?)",
                                (item_id, labeler_id, now_iso()),
                            )
                        if active:
                            assignment_id = self._insert_assignment(
                                batch_id,
                                item_id,
                                labeler_id,
                                "imported",
                                "submitted",
                            )
                            if assignment_id is None:
                                raise StoreError(
                                    "an imported answer could not be recorded; "
                                    "nothing was imported"
                                )
                            self._insert_submission(
                                assignment_id,
                                item_id,
                                labeler_id,
                                self._submission_annotations(active),
                                task_type,
                            )
                        elif cancelled:
                            self._insert_assignment(
                                batch_id,
                                item_id,
                                labeler_id,
                                "imported",
                                "cancelled",
                            )
            cur = self.db.execute(
                "INSERT INTO import_reports (batch_id, batch_name, source_format, "
                "records_read, records_imported, records_rejected, "
                "annotations_read, annotations_imported, annotations_rejected, "
                "annotations_cancelled, errors_json, warnings_json, "
                "content_hash, delimiter, encoding, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    batch_id,
                    name,
                    source_format,
                    parse_result["records_read"],
                    len(items),
                    parse_result["records_rejected"],
                    parse_result["annotations_read"],
                    parse_result["annotations_imported"],
                    parse_result["annotations_rejected"],
                    parse_result["annotations_cancelled"],
                    json.dumps(parse_result["errors"], ensure_ascii=False),
                    json.dumps(parse_result["warnings"], ensure_ascii=False),
                    content_hash,
                    parse_result.get("delimiter"),
                    encoding,
                    now_iso(),
                ),
            )
            report_id = cur.lastrowid
            if report_id is None:
                raise StoreError(
                    "the import report could not be recorded; nothing was imported"
                )
        return batch_id, report_id

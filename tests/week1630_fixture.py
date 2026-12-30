"""Shared fixture and base for the whole-week test (test_week1630).

Split out of test_week1630.py so no file passes 500 lines; the week
itself still runs as the single WeekTest.test_the_whole_week.
"""

import json
import unittest
from collections.abc import Callable, Mapping
from typing import TypedDict

from labelward.store import Store
from labelward.store_batches_assign import LabelerQueueRow
from labelward.store_batches_labelers import LabelerRow
from labelward.store_batches_types import ItemRow
from labelward.store_delivery_types import DeliveryRow
from tests.http_helper import FieldValue, HttpDay


class ChoiceValue(TypedDict):
    choices: list[str]


class ResultEntry(TypedDict):
    id: str
    from_name: str
    to_name: str
    type: str
    value: ChoiceValue


class AnnotationRecord(TypedDict):
    id: int
    result: list[ResultEntry]
    was_cancelled: bool
    completed_by: int
    lead_time: float


class TaskData(TypedDict):
    text: str
    received_date: str


class PredictionRecord(TypedDict, total=False):
    model_version: str
    score: float
    result: list[ResultEntry]


class TaskRecord(TypedDict):
    id: str
    data: TaskData
    annotations: list[AnnotationRecord]
    predictions: list[PredictionRecord]


DOUBLE = {
    "W01": ("positive", "positive"),
    "W02": ("positive", "positive"),
    "W03": ("negative", "negative"),
    "W04": ("negative", "negative"),
    "W05": ("positive", "negative"),
    "W06": ("negative", "positive"),
    "W07": ("positive", "neutral"),
    "W08": ("neutral", "negative"),
    "W09": ("positive", "positive"),
    "W10": ("negative", "negative"),
}
SINGLE = {"W11": (11, "positive"), "W12": (12, "negative")}


def annotation(task_no: int, labeler: int, label: str) -> AnnotationRecord:
    return {
        "id": task_no * 100 + labeler,
        "result": [
            {
                "id": f"r{task_no}-{labeler}",
                "from_name": "sentiment",
                "to_name": "text",
                "type": "choices",
                "value": {"choices": [label]},
            }
        ],
        "was_cancelled": False,
        "completed_by": labeler,
        # Recorded seconds: 60 everywhere except Lina (11) on W01
        # at 600 and Yara (12) on W02 at 10, the week's outliers.
        "lead_time": 600.0
        if (task_no, labeler) == (1, 11)
        else 10.0
        if (task_no, labeler) == (2, 12)
        else 60.0,
    }


def week_file() -> bytes:
    tasks: list[TaskRecord] = []
    for no in range(1, 15):
        ext = f"W{no:02d}"
        annotations: list[AnnotationRecord] = []
        if ext in DOUBLE:
            annotations = [
                annotation(no, 11, DOUBLE[ext][0]),
                annotation(no, 12, DOUBLE[ext][1]),
            ]
        elif ext in SINGLE:
            annotations = [annotation(no, *SINGLE[ext])]
        week_predictions: dict[str, list[PredictionRecord]] = {
            "W01": [
                {
                    "model_version": "week-model",
                    "score": 0.42,
                    "result": [
                        {
                            "id": "p1",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["positive"]},
                        }
                    ],
                }
            ],
            "W02": [
                {
                    "model_version": "week-model",
                    "score": 0.55,
                    "result": [
                        {
                            "id": "p2",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["negative"]},
                        }
                    ],
                }
            ],
            "W03": [
                {
                    "model_version": "week-model",
                    "score": 0.90,
                    "result": [
                        {
                            "id": "p3",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["positive"]},
                        }
                    ],
                }
            ],
        }
        tasks.append(
            {
                "id": ext,
                "data": {"text": f"week message {ext}", "received_date": "2026-12-20"},
                "annotations": annotations,
                "predictions": week_predictions.get(ext, []),
            }
        )
    return json.dumps(tasks).encode()


class WeekBase(unittest.TestCase):
    """State shared by the week parts, in run order."""

    day: HttpDay
    store: Store
    batch_id: int
    items: dict[str, ItemRow]
    labelers: dict[str, LabelerRow]
    assignment: Callable[[str, str], LabelerQueueRow]
    statement_id: int

    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str | None = None
    ) -> str | None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)
        return location

    def import_file(
        self, raw: bytes, filename: str = "week.json"
    ) -> tuple[int, str, str | None]:
        result: tuple[int, str, str | None] = self.day.post_multipart(
            "/import",
            {
                "batch_name": "week-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "received_date",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            filename,
            raw,
        )
        return result

    def deliver(self, batch_id: int, exclude: bool = False) -> DeliveryRow:
        fields: dict[str, str] = {"format": "csv", "created_by": "QA lead"}
        if exclude:
            fields["exclude_unfinished"] = "1"
        self.post(f"/batch/{batch_id}/deliver", fields, f"/batch/{batch_id}/deliver")
        return self.store.list_deliveries(batch_id)[-1]

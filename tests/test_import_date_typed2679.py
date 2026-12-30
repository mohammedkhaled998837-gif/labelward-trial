import json
import unittest

from labelward.importers import parse_coco, parse_csv, parse_label_studio, read_date

LABELS = ["positive", "negative"]


def ls_record(task_id: int, received: str) -> dict[str, object]:
    return {
        "id": task_id,
        "data": {"text": f"task {task_id}", "received_date": received},
        "annotations": [],
    }


class ImportDateTypedTest(unittest.TestCase):
    def test_control_around_date_refused_named_code(self) -> None:
        for value, code in (
            ("\x0b2027-04-15", "U+000B"),
            ("2027-04-15\x85", "U+0085"),
            ("2027-\x014-15", "U+0001"),
            ("\x0c15/04/2027", "U+000C"),
        ):
            with self.assertRaises(ValueError) as caught:
                read_date(value)
            self.assertIn(code, str(caught.exception))

    def test_space_tab_padding_and_arabic_digits_read(self) -> None:
        self.assertEqual(read_date(" 2027-04-15\t"), ("2027-04-15", "YYYY-MM-DD"))
        self.assertEqual(read_date("٢٠٢٧-٠٤-١٥")[0], "2027-04-15")

    def test_impossible_written_time_refused(self) -> None:
        # The date part is real in each of these; the written time
        # is not a time of day, so the value must be refused by
        # name instead of storing its date as if it read cleanly.
        for value in (
            "2027-04-15 99:99:99",
            "2027-04-15T24:00",
            "2027-04-15 12:60",
            "2027-04-15 12:30:60",
        ):
            with self.assertRaises(ValueError) as caught:
                read_date(value)
            self.assertIn(value, str(caught.exception))
        self.assertEqual(read_date("2027-04-15 23:59:59")[0], "2027-04-15")
        self.assertEqual(read_date("2027-04-15T00:00")[0], "2027-04-15")

    def test_label_studio_and_coco_records_rejected(self) -> None:
        content = json.dumps(
            [ls_record(1, "\x0b2027-04-15"), ls_record(2, "2027-04-15")]
        )
        result = parse_label_studio(content, LABELS, date_field="received_date")
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertTrue(any("U+000B" in e for e in result["errors"]))
        self.assertEqual(
            result["items"][0]["metadata"]["received_date_iso"], "2027-04-15"
        )

        coco = json.dumps(
            {
                "images": [
                    {
                        "id": 1,
                        "file_name": "a.jpg",
                        "date_captured": "2027-04-15\x85",
                    },
                    {"id": 2, "file_name": "b.jpg", "date_captured": "2027-04-15"},
                ],
                "categories": [{"id": 1, "name": "cat"}],
                "annotations": [],
            }
        )
        result = parse_coco(coco, ["cat"])
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertTrue(any("U+0085" in e for e in result["errors"]))

    def test_csv_date_cell_read_as_written(self) -> None:
        content = (
            "id,text,received_date\nA1,hello,\x0c2027-04-15\nA2,world, 2027-04-15 \n"
        )
        result = parse_csv(content, LABELS, columns={"date": "received_date"})
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(result["records_rejected"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertTrue(any("U+000C" in e for e in result["errors"]))
        self.assertEqual(
            result["items"][0]["metadata"]["received_date_iso"], "2027-04-15"
        )


if __name__ == "__main__":
    unittest.main()

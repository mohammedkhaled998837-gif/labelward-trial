"""Typed box coordinates read as typed (user day, detection boxes).

Worked example: one box line ``cat,10,5,20,20`` is the box
[10, 5, 20, 20]. A coordinate spelling that is not a plain number
(``1_0`` read as 10, ``1e2`` read as 100, ``+5``, control
characters around the digits stripped away) must refuse by name,
naming the typed coordinate (U+XXXX for a control character), and
parse no box, never land a box the labeler did not write.
Arabic-Indic digits, a plain decimal fraction, and space/tab
padding are the same number typed plainly and parse.
"""

import unittest

from labelward.pages.backup import BackupPagesMixin
from labelward.store_common import StoreError


class BoxCoordinatesTypedTest(unittest.TestCase):
    def test_poisoned_spellings_refused_named(self) -> None:
        for typed, named in [
            ("cat,1_0,5,20,20", "1_0"),
            ("cat,10,1e1,20,20", "1e1"),
            ("cat,+10,5,20,20", "+10"),
            ("cat,10,5,2_0,20", "2_0"),
            ("cat,10,5,20,20%", "20%"),
            ("cat,\x0b10,5,20,20", "U+000B"),
            ("cat,10,5,20,20\x85", "U+0085"),
            ("cat,10,\x015,20,20", "U+0001"),
        ]:
            with self.subTest(typed=typed):
                with self.assertRaises(StoreError) as caught:
                    BackupPagesMixin.parse_boxes(typed)
                self.assertIn(named, str(caught.exception))

    def test_plain_spellings_parse_same_box(self) -> None:
        boxes = BackupPagesMixin.parse_boxes("cat,10,5,20,20")
        self.assertEqual(boxes[0]["bbox"], [10.0, 5.0, 20.0, 20.0])
        boxes = BackupPagesMixin.parse_boxes("cat,١٠,٥,٢٠,٢٠")
        self.assertEqual(boxes[0]["bbox"], [10.0, 5.0, 20.0, 20.0])
        boxes = BackupPagesMixin.parse_boxes("cat, 10.5\t,5,20,20")
        self.assertEqual(boxes[0]["bbox"], [10.5, 5.0, 20.0, 20.0])
        boxes = BackupPagesMixin.parse_boxes("cat,10,5,20,20\ndog,1,2,3,4")
        self.assertEqual(len(boxes), 2)
        self.assertEqual(boxes[1]["bbox"], [1.0, 2.0, 3.0, 4.0])


if __name__ == "__main__":
    unittest.main()

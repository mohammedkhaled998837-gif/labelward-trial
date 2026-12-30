"""The import screen: reading the uploaded file into a batch."""

import hashlib
import re
import unicodedata

from ..importers import decode_content, parse_import
from ..store_common import StoreError
from .guide_types import FormFields, FormFiles, GuidePageContract


class GuideImportPagesMixin(GuidePageContract):
    def do_import(self, fields: FormFields, files: FormFiles) -> str:
        def field(name: str, default: str = "") -> str:
            # Read as typed: strip() would silently drop VT/FF/NEL
            # around the batch name, project answer, new-project
            # name, recorded date, or project actor and import under
            # the clean value nobody typed cleanly, and a
            # control-only date/actor would read as blank and fall
            # back to today / no actor. Refuse naming the field and
            # the code; space/tab padding reads as the clean value,
            # and blank or absent keeps today's behaviour.
            values = fields.get(name)
            if not values:
                return default
            raw = values[0] if isinstance(values[0], str) else ""
            for char in raw:
                if char != "\t" and unicodedata.category(char) == "Cc":
                    raise StoreError(
                        f"typed import field ({name}) contains control "
                        f"character U+{ord(char):04X}; fix it as typed; "
                        "0 imported, nothing was imported"
                    )
            return raw.strip(" \t")

        project_answer = field("project_answer")
        if not project_answer:
            raise StoreError(
                "choose the batch's project — an existing project, "
                "a new project by name, or explicitly No project "
                "(counted as Unassigned); nothing is preselected "
                "and 0 was imported"
            )
        if project_answer == "new":
            project_answer = "new:" + field("project_new_name")

        def choice(
            name: str,
            label: str,
            choices: tuple[str, ...],
            default: str | None = None,
        ) -> str:
            # Read the choice as typed: strip() would silently drop
            # VT/FF/NEL around it and import under a choice nobody
            # typed cleanly, and an unknown date_order/box_coord
            # would silently default or be stored as typed.
            values = fields.get(name)
            if not values:
                return default or ""
            raw = values[0] if isinstance(values[0], str) else ""
            for char in raw:
                if char != "\t" and unicodedata.category(char) == "Cc":
                    raise StoreError(
                        f"{label} ({name}) contains control character "
                        f"U+{ord(char):04X}; choose one of "
                        f"{', '.join(choices)}; 0 imported, "
                        "nothing was imported"
                    )
            typed = raw.strip(" \t")
            if typed in choices:
                return typed
            if not typed and default == "":
                return default
            raise StoreError(
                f"{label} ({name}) was typed as {typed!r}, which is "
                f"not one of {', '.join(choices)}; 0 imported, "
                "nothing was imported"
            )

        fmt = choice("format", "file format", ("label_studio", "coco", "csv"))
        task_type = choice("task_type", "task type", ("classification", "detection"))
        encoding = choice("encoding", "file encoding", ("utf-8", "windows-1256"), "")
        if not encoding:
            raise StoreError(
                "choose the file encoding: UTF-8 or Windows-1256 "
                "(Excel on Windows saves Arabic CSV as Windows-1256)"
            )
        filename, raw = files.get("batch_file", ("", b""))
        pasted = (fields.get("content") or [""])[0]
        if filename and raw:
            content = decode_content(raw, encoding)
            content_hash = hashlib.sha256(raw).hexdigest()
        elif pasted.strip():
            content = pasted
            content_hash = hashlib.sha256(pasted.encode("utf-8")).hexdigest()
        else:
            raise StoreError(
                "choose a batch file or paste its content; "
                "0 imported, nothing was imported"
            )

        def typed_lines(name: str, label: str) -> str:
            # Read as typed: strip() would silently drop VT/FF/NEL
            # around a label or name and import the clean spelling,
            # and an internal control character would be stored
            # invisibly in the label set or the labeler name.
            values = fields.get(name) or [""]
            raw = values[0] if isinstance(values[0], str) else ""
            for char in raw:
                if char not in "\t\n\r" and unicodedata.category(char) == "Cc":
                    raise StoreError(
                        f"{label} ({name}) contains control character "
                        f"U+{ord(char):04X}; 0 imported, "
                        "nothing was imported"
                    )
            return raw

        label_set = [
            part.strip(" \t")
            for part in re.split(r"[\n,]", typed_lines("label_set", "label set"))
            if part.strip(" \t")
        ]
        annotator_map: dict[str, str] = {}
        for line in typed_lines("annotator_map", "labeler names").splitlines():
            if not line.strip(" \t"):
                continue
            key, equals, name = line.partition("=")
            key, name = key.strip(" \t"), name.strip(" \t")
            if not equals or not key or not name:
                raise StoreError(
                    f"labeler names (annotator_map) line {line.strip()!r} "
                    "is not id=name; write one id=name per line; "
                    "0 imported, nothing was imported"
                )
            if key in annotator_map:
                raise StoreError(
                    f"labeler names (annotator_map) repeats id {key!r}; "
                    "the second name would silently replace the first; "
                    "0 imported, nothing was imported"
                )
            annotator_map[key] = name
        delimiter = choice("delimiter", "delimiter", ("auto", ",", ";", "tab"), "auto")
        if delimiter == "tab":
            delimiter = "\t"

        def typed_name(name: str, default: str = "") -> str:
            # Read the typed field/column name as written: field()
            # strips with Python whitespace (VT/FF/NEL included), so
            # a control character around the clean name would import
            # under a name nobody typed cleanly, an internal one
            # would travel invisibly, and a control-only name would
            # read as blank and fall back to the displayed default
            # or "no check". Refuse naming the field and the code;
            # space/tab padding reads as the clean name, and blank
            # or absent keeps the displayed default / optional.
            values = fields.get(name)
            if not values:
                return default
            raw = values[0] if isinstance(values[0], str) else ""
            for char in raw:
                if char != "\t" and unicodedata.category(char) == "Cc":
                    raise StoreError(
                        f"typed field name ({name}) contains control "
                        f"character U+{ord(char):04X}; fix the name "
                        "as typed; 0 imported, nothing was imported"
                    )
            return raw.strip(" \t")

        columns = {
            "id": typed_name("col_id", "id"),
            "text": typed_name("col_text", "text"),
            "image": typed_name("col_image", "image"),
            "label": typed_name("col_label", "label"),
            "annotator": typed_name("col_annotator", "annotator"),
            "date": typed_name("col_date"),
        }
        text_field = typed_name("text_field", "text") or "text"
        image_field = typed_name("image_field", "image") or "image"
        existing_annotator = typed_name("existing_annotator") or None
        label_from_name = typed_name("label_from_name") or None
        date_field = typed_name("date_field") or None
        result = parse_import(
            fmt,
            content,
            label_set=label_set or None,
            task_type=task_type,
            text_field=text_field,
            image_field=image_field,
            columns=columns,
            existing_annotator=existing_annotator,
            annotator_map=annotator_map,
            label_from_name=label_from_name,
            date_field=date_field,
            date_order=choice(
                "date_order",
                "date order",
                ("unambiguous", "day_first", "month_first"),
                "unambiguous",
            ),
            delimiter=delimiter,
        )
        typed_box_coord = choice(
            "box_coord", "box coordinates", ("pixels", "percent"), ""
        )
        if task_type == "detection" and not typed_box_coord:
            # COCO boxes are pixels and Label Studio boxes are percent by
            # format; anything else must be chosen by the lead.
            box_coord = {"coco": "pixels", "label_studio": "percent"}.get(fmt)
            if not box_coord:
                raise StoreError(
                    "choose the box coordinates for this detection batch: "
                    "pixels or percent of image size"
                )
        else:
            box_coord = typed_box_coord or None
        batch_id, report_id = self.store.create_batch_from_import(
            field("batch_name"),
            task_type,
            label_set or None,
            fmt,
            result,
            box_coord=box_coord,
            content_hash=content_hash,
            encoding=encoding,
            label_from_name=label_from_name,
            recorded_date=field("recorded_date") or None,
            project_answer=project_answer,
            project_actor=field("project_actor") or None,
        )
        return f"/import-report/{report_id}"

"""Import screen methods split from pages/batches.py; behavior unchanged."""

import io
from typing import TYPE_CHECKING, Protocol

from ..csv_writer import csv_writer
from ..import_common import imported_share_text
from ..store_batches_types import ImportReportBase
from ..store_common import _csv_cell
from ..store_projects_types import ProjectRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head

# The choices the Import form offers, named once so the form, the
# printable guide and its CSV can never disagree. The lead chooses
# by name; nothing here is preselected or invented.
IMPORT_GUIDE_CHOICES: list[tuple[str, str, str]] = [
    ("format", "label_studio", "Label Studio JSON export"),
    ("format", "coco", "COCO JSON (image boxes)"),
    ("format", "csv", "CSV task list"),
    ("task_type", "classification", "Classification (one label per task)"),
    ("task_type", "detection", "Object detection (boxes on images)"),
    ("encoding", "utf-8", "UTF-8 (most programs, and Excel's 'CSV UTF-8' option)"),
    (
        "encoding",
        "windows-1256",
        "Excel on Windows, plain 'CSV' with Arabic text",
    ),
    ("csv_column", "id", "Id column (confirm the name; not guessed)"),
    ("csv_column", "text", "Text column (confirm the name; not guessed)"),
    ("csv_column", "image", "Image column (confirm the name; not guessed)"),
    ("csv_column", "label", "Existing-label column (confirm the name)"),
    ("csv_column", "annotator", "Labeler column (confirm the name)"),
    ("csv_column", "date", "Date column (confirm the name)"),
    ("delimiter", "auto", "Detect from the header and show it"),
    ("delimiter", "comma", "Comma"),
    ("delimiter", "semicolon", "Semicolon"),
    ("delimiter", "tab", "Tab"),
    (
        "date_order",
        "unambiguous",
        "Only when unambiguous (one side above 12); otherwise an error",
    ),
    ("date_order", "day_first", "Day first (DD/MM/YYYY)"),
    ("date_order", "month_first", "Month first (MM/DD/YYYY)"),
    ("box_coord", "pixels", "Pixels (COCO)"),
    ("box_coord", "percent", "Percent of image size (Label Studio)"),
    ("label_studio_field", "text", "Text field in data (shown value)"),
    ("label_studio_field", "image", "Image field in data (shown value)"),
]


ImportReport = ImportReportBase


class ImportStore(Protocol):
    """The store surface the import screens use."""

    def get_import_report(self, report_id: int) -> ImportReport | None: ...

    def list_projects(self) -> list[ProjectRow]: ...


class BatchesImportPagesMixin(PagesShellContract):
    # Set by App.__init__ in web.py; declared here so the mixin's own
    # contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> ImportStore: ...

    def import_page(
        self, message: str | None = None, error: str | None = None
    ) -> bytes:
        inner = (
            """
        <p><label>Batch name (its own name; a name already used is refused)
        <input name="batch_name" required></label></p>
        <fieldset><legend>Project for this batch (choose; nothing
        is preselected)</legend>
        PROJECT_CHOICES
        </fieldset>
        <p><label>Batch recorded date (YYYY-MM-DD; blank = today, the
        entry date; month reports count the batch in this date's month)
        <input name="recorded_date" type="date"></label></p>
        <p><label>File format
        <select name="format">
          <option value="label_studio">Label Studio JSON export</option>
          <option value="coco">COCO JSON (image boxes)</option>
          <option value="csv">CSV task list</option>
        </select></label></p>
        <p><label>Task type
        <select name="task_type">
          <option value="classification">Classification (one label per task)</option>
          <option value="detection">Object detection (boxes on images)</option>
        </select></label></p>
        <p><label>Label set, one per line (for COCO, leave empty to use the
        categories in the file; a label outside the set is an import error)
        <textarea name="label_set" rows="4"></textarea></label></p>
        <fieldset><legend>File encoding (choose; Excel on Windows saves
        Arabic CSV as Windows-1256)</legend>
          <label><input type="radio" name="encoding" value="utf-8">"""
            """ UTF-8 (most programs, and Excel's 'CSV UTF-8' option)</label>
          <label><input type="radio" name="encoding" value="windows-1256">
          Windows-1256 (Excel on Windows, plain 'CSV' with Arabic text)</label>
        </fieldset>
        <p><label>Batch file <input type="file" name="batch_file"></label></p>
        <p><label>…or paste the file content here instead
        <textarea name="content" rows="6"></textarea></label></p>
        <fieldset><legend>Label Studio fields</legend>
          <p><label>Text field in data <input name="text_field" value="text"></label>
          <label>Image field in data <input name="image_field" value="image">"""
            """</label></p>
          <p><label>from_name that holds the label (e.g. sentiment; leave
          empty to accept choices/rectanglelabels/labels results)
          <input name="label_from_name"></label></p>
          <p><label>Date field in data to check (e.g. received_date; leave
          empty for no date check) <input name="date_field"></label></p>
        </fieldset>
        <fieldset><legend>Who made the labels already in the file?</legend>
          <p>Label Studio completed_by is a user ID number, not a name.
          Name each ID, one per line as <code>11=Name</code>:</p>
          <textarea name="annotator_map" rows="3"></textarea>
          <p><label>For COCO/CSV labels with no annotator in the file, the
          name of who made them <input name="existing_annotator"></label></p>
        </fieldset>
        <fieldset><legend>CSV columns (confirm the names; they are not guessed)</legend>
          <p><label>Id column <input name="col_id" value="id"></label>
          <label>Text column <input name="col_text" value="text"></label>
          <label>Image column <input name="col_image" value="image"></label></p>
          <p><label>Existing-label column <input name="col_label" value="label"></label>
          <label>Labeler column <input name="col_annotator" value="annotator"></label>
          <label>Date column <input name="col_date"></label></p>
          <p><label>Delimiter
          <select name="delimiter">
            <option value="auto">Detect from the header and show it</option>
            <option value=",">Comma</option>
            <option value=";">Semicolon</option>
            <option value="tab">Tab</option>
          </select></label></p>
        </fieldset>
        <p><label>Date order for slash dates
        <select name="date_order">
          <option value="unambiguous">Only when unambiguous (one side above 12);"""
            """ otherwise an error</option>
          <option value="day_first">Day first (DD/MM/YYYY)</option>
          <option value="month_first">Month first (MM/DD/YYYY)</option>
        </select></label></p>
        <p><label>Box coordinates for detection work in this program
        <select name="box_coord">
          <option value="">Choose for detection batches</option>
          <option value="pixels">Pixels (COCO)</option>
          <option value="percent">Percent of image size (Label Studio)</option>
        </select></label></p>
        """
        )
        inner = inner.replace("PROJECT_CHOICES", self._project_choices_html())
        body = (
            '<p><a href="/import/print">Printable import guide</a> · '
            '<a href="/import.csv">Import guide CSV</a>: the choices '
            "below on one clean sheet to hand to whoever prepares "
            "the file.</p>"
            '<form method="post" action="/import" '
            'enctype="multipart/form-data">'
            + self.csrf_field()
            + inner
            + '<p><button type="submit">Import batch</button></p></form>'
        )
        return self.page("Import a batch", body, message, error)

    def _import_guide_rows(self) -> list[tuple[str, str, str]]:
        """The guide rows both renderings share: the live projects
        the Import screen offers (active only; withdrawn or merged
        named outside the offered count, exactly as the radio
        choices skip them) and the form's own named choices."""
        rows: list[tuple[str, str, str]] = []
        for project in self.store.list_projects():
            if project["merged_into_id"]:
                detail = f"merged into {project['merged_into_name'] or ''}"
            elif project["withdrawn_at"]:
                detail = f"withdrawn: {project['withdraw_reason'] or ''}"
            else:
                detail = "offered"
            rows.append(("project", project["name"], detail))
        rows.extend(IMPORT_GUIDE_CHOICES)
        return rows

    def import_guide_csv(self) -> bytes:
        """The import guide as CSV: one row per project and per
        named choice, formula cells escaped."""
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(["section", "choice", "detail"])
        for section, choice, detail in self._import_guide_rows():
            writer.writerow([_csv_cell(section), _csv_cell(choice), _csv_cell(detail)])
        return out.getvalue().encode()

    def import_guide_print_page(self) -> bytes:
        """The import guide as a clean printed sheet: the same
        projects and named choices the Import screen offers, no
        form or navigation, nothing preselected."""
        projects = self.store.list_projects()
        offered = [
            p for p in projects if not p["merged_into_id"] and not p["withdrawn_at"]
        ]
        withdrawn = [p for p in projects if p["withdrawn_at"]]
        merged = [p for p in projects if p["merged_into_id"]]
        rows = self._import_guide_rows()
        project_rows = (
            "".join(
                f"<tr><td>{esc(choice)}</td><td>{esc(detail)}</td></tr>"
                for section, choice, detail in rows
                if section == "project"
            )
            or '<tr><td colspan="2">No projects yet — the Import '
            "screen offers No project or a new project.</td></tr>"
        )
        choice_rows = "".join(
            f"<tr><td>{esc(section)}</td><td>{esc(choice)}</td>"
            f"<td>{esc(detail)}</td></tr>"
            for section, choice, detail in rows
            if section != "project"
        )
        body = (
            print_head("Printable import guide", "56rem")
            + f"""<p class="no-print"><a href="/import">Back to import</a>
<a href="/import.csv">Import guide CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable import guide</h1>
<p>The choices the Import screen offers, to hand to whoever prepares
the file. The lead decides each one by name; nothing is preselected
and the program invents none of them. A withdrawn or merged project
is named below and is not offered.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Projects offered {len(offered)}</td>
<td>Withdrawn {len(withdrawn)}</td></tr>
<tr><td>Merged {len(merged)}</td>
<td>Formats 3</td></tr>
<tr><td>Task types 2</td><td>Encodings 2</td></tr>
</table>
<h2>Projects</h2>
<table><tr><th>Project</th><th>State</th></tr>{project_rows}</table>
<h2>Named choices</h2>
<table><tr><th>Section</th><th>Choice</th><th>Detail</th></tr>
{choice_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def import_report_page(
        self,
        report_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        report = self.store.get_import_report(report_id)
        if not report:
            return None
        imported = report["records_imported"]
        if imported == 0:
            headline = (
                '<p class="error"><strong>Nothing was imported. '
                f"{report['records_read']} records read, 0 imported, "
                f"{report['records_rejected']} rejected.</strong> "
                "Every error is listed below with its line/record number. "
                "Fix the file and import it again. "
                "</p>"
            )
        elif report["errors"]:
            headline = (
                f'<p class="warn"><strong>{report["records_read"]} records '
                f"read, {imported} imported, "
                f"{report['records_rejected']} rejected.</strong> "
                f"The {imported} imported records are in batch "
                f"{esc(report['batch_name'])} now. Every rejected record "
                "is listed below with its line/record number and the "
                "reason.</p>"
            )
        else:
            headline = (
                f'<p class="ok"><strong>Imported into batch '
                f"{esc(report['batch_name'])}: {report['records_read']} "
                f"records read, {imported} imported, 0 rejected.</strong> "
                f"{report['annotations_imported']} labels and "
                f"{report['annotations_cancelled']} cancelled annotations "
                "came with the file; cancelled annotations are recorded as "
                "cancelled and counted nowhere as labels.</p>"
            )
        delimiter = report.get("delimiter")
        delimiter_text = (
            {",": "comma", ";": "semicolon", "\t": "tab"}.get(delimiter, delimiter)
            if delimiter
            else "not applicable"
        )
        share_text = imported_share_text(imported, report["records_read"])
        if share_text != "undefined":
            share_text += "%"
        errors = "".join(f"<li>{esc(e)}</li>" for e in report["errors"])
        warnings = "".join(f"<li>{esc(w)}</li>" for w in report["warnings"])
        batch_link = (
            f'<p><a href="/batch/{report["batch_id"]}">Open the batch</a></p>'
            if report["batch_id"]
            else ""
        )
        if report["batch_id"]:
            footer = (
                "Importing this exact file again is refused: the\n"
                "        content hash above is its identity, so a repeat "
                "cannot double the\n"
                "        batch. To reverse an import, delete the batch "
                "from its page (that\n"
                "        asks you to type the batch name)."
            )
        else:
            footer = (
                "No batch was created from this file, so there is "
                "nothing to undo. Fix the errors above and import the "
                "corrected file."
            )
        body = f"""
        {headline}
        <table>
        <tr><th>Batch name</th><td>{esc(report["batch_name"])}</td></tr>
        <tr><th>Format</th><td>{esc(report["source_format"])}</td></tr>
        <tr><th>Encoding chosen</th><td>{esc(report.get("encoding") or "")}</td></tr>
        <tr><th>Delimiter read as</th><td>{esc(delimiter_text)}</td></tr>
        <tr><th>Records read / imported / rejected</th>
        <td>{report["records_read"]} / {imported} / {
            report["records_rejected"]
        }</td></tr>
        <tr><th>Imported share</th><td>Imported share {share_text}
        of records read (imported over read; no records read
        is undefined, never 0, and no target share is set)</td></tr>
        <tr><th>Annotations read / imported / rejected / cancelled</th>
        <td>{report["annotations_read"]} / {report["annotations_imported"]} / {
            report["annotations_rejected"]
        } / {report["annotations_cancelled"]}</td></tr>
        <tr><th>File identity (SHA-256)</th>
        <td><code>{esc(report.get("content_hash") or "")}</code></td></tr>
        <tr><th>When</th><td>{esc(report["created_at"])}</td></tr>
        </table>
        {batch_link}
        <p><a href="/import-report/{report_id}/print">Printable import
        report</a> · <a href="/import-report/{report_id}.csv">Download
        this import report (CSV)</a></p>
        <h2>Errors ({len(report["errors"])})</h2>
        <ul>{errors or "<li>None.</li>"}</ul>
        <h2>Warnings and notes ({len(report["warnings"])})</h2>
        <ul>{warnings or "<li>None.</li>"}</ul>
        <p class="muted">{footer}</p>
        """
        return self.page(f"Import report #{report_id}", body, message, error)

    def import_report_print_page(self, report_id: int) -> bytes | None:
        """The import report as a clean printed sheet: same report
        as the screen and CSV, no form or navigation. An import
        that brought in nothing is named as such, never success."""
        report = self.store.get_import_report(report_id)
        if not report:
            return None
        imported = report["records_imported"]
        if imported == 0:
            headline = (
                "<p><strong>Nothing was imported.</strong> "
                f"{report['records_read']} records read, 0 imported, "
                f"{report['records_rejected']} rejected. Every error "
                "is listed below with its line/record number.</p>"
            )
        else:
            headline = (
                f"<p><strong>{report['records_read']} records read, "
                f"{imported} imported, {report['records_rejected']} "
                "rejected.</strong></p>"
            )
        delimiter = report.get("delimiter")
        delimiter_text = (
            {",": "comma", ";": "semicolon", "\t": "tab"}.get(delimiter, delimiter)
            if delimiter
            else "not applicable"
        )
        share_text = imported_share_text(imported, report["records_read"])
        if share_text != "undefined":
            share_text += "%"
        errors = "".join(f"<li>{esc(e)}</li>" for e in report["errors"])
        warnings = "".join(f"<li>{esc(w)}</li>" for w in report["warnings"])
        body = (
            print_head(
                f"Import report #{report_id} — {esc(report['batch_name'])}", "56rem"
            )
            + f"""<p class="no-print"><a href="/import-report/{report_id}">
Back to import report</a>
<a href="/import-report/{report_id}.csv">
Download this import report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable import report #{report_id} — {esc(report["batch_name"])}</h1>
{headline}
<table>
<tr><th>Batch name</th><td>{esc(report["batch_name"])}</td></tr>
<tr><th>Format</th><td>{esc(report["source_format"])}</td></tr>
<tr><th>Encoding chosen</th><td>{esc(report.get("encoding") or "")}</td></tr>
<tr><th>Delimiter read as</th><td>{esc(delimiter_text)}</td></tr>
<tr><th>Records read / imported / rejected</th>
<td>{report["records_read"]} / {imported} / {report["records_rejected"]}</td></tr>
<tr><th>Imported share</th><td>Imported share {share_text}
of records read (imported over read; no records read
is undefined, never 0, and no target share is set)</td></tr>
<tr><th>Annotations read / imported / rejected / cancelled</th>
<td>{report["annotations_read"]} / {report["annotations_imported"]} / {
                report["annotations_rejected"]
            } / {report["annotations_cancelled"]}</td></tr>
<tr><th>File identity (SHA-256)</th>
<td><code>{esc(report.get("content_hash") or "")}</code></td></tr>
<tr><th>When</th><td>{esc(report["created_at"])}</td></tr>
</table>
<h2>Errors ({len(report["errors"])})</h2>
<ul>{errors or "<li>None.</li>"}</ul>
<h2>Warnings and notes ({len(report["warnings"])})</h2>
<ul>{warnings or "<li>None.</li>"}</ul>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

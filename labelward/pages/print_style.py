"""Shared print-page scaffolding for the printable screens.

Every printable sheet opens with the same head and stylesheet and
closes with the same signature row; the helpers here are that one
copy. A sheet passes its title (already escaped by the caller,
exactly as the sheets built it inline before), its chosen measure,
and the variant flags for the sheets whose stylesheet differs.
"""

# Extra rule for the printable task page.
TASK_TEXT_RULE = ".task-text{font-size:1.15rem;background:#f6f6f6;padding:1rem}"

PRINT_CLOSE = "</body></html>"

PRINT_SIGN_FOOTER = (
    '<div class="sign"><div>Prepared by / date</div>\n'
    "<div>Reviewed by / date</div></div>\n"
    "</body></html>"
)


def print_style(
    max_width: str,
    extra: str = "",
    *,
    sign: bool = True,
    cell_vertical_top: bool = False,
) -> str:
    """The print stylesheet, at the page's chosen measure.

    ``extra`` is one more rule line, rendered after the table rules
    and before the signature rules, exactly as the pages that carry
    it wrote it inline. ``sign`` drops the signature-row styles on
    sheets that have no signature row; ``cell_vertical_top`` is the
    variant whose table cells align to the top.
    """
    cell_rule = (
        "td,th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left;\n"
        "vertical-align:top}\n"
        if cell_vertical_top
        else "td,th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    )
    sign_rules = (
        ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n"
        ".sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n"
        if sign
        else ""
    )
    return (
        "<style>\n"
        f"body{{font-family:system-ui,sans-serif;margin:2rem auto;"
        f"max-width:{max_width};\n"
        "padding:0 1rem;line-height:1.45;color:#1a1a1a}\n"
        "table{border-collapse:collapse;margin:.6rem 0;width:100%}\n"
        + cell_rule
        + (extra + "\n" if extra else "")
        + sign_rules
        + "@media print{\n"
        ".no-print{display:none}\n"
        "body{margin:0;max-width:none}\n"
        "}\n"
        "</style>"
    )


def print_head(
    title: str,
    max_width: str = "56rem",
    extra: str = "",
    *,
    sign: bool = True,
    cell_vertical_top: bool = False,
) -> str:
    """The head/style block opening every printable sheet."""
    return (
        '<!DOCTYPE html><html lang="en"><head>\n'
        '<meta charset="utf-8">\n'
        f"<title>{title}</title>\n"
        + print_style(
            max_width,
            extra,
            sign=sign,
            cell_vertical_top=cell_vertical_top,
        )
        + "</head><body>\n"
    )


def print_sign_footer(first: str, second: str) -> str:
    """The signature row closing a sheet, with its two signers."""
    return (
        f'<div class="sign"><div>{first}</div>\n'
        f"<div>{second}</div></div>\n"
        "</body></html>"
    )

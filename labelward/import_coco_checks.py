"""Field-by-field checks for COCO annotation records."""

from .import_common import (
    _is_number,
    entry_faults,
    metadata_fault,
)


def _segmentation_fault(value: object) -> str | None:
    """Name why a present segmentation is not as COCO writes it.

    Polygon form is a list of polygons, each a flat list of finite
    numbers in x/y pairs with at least 3 points; RLE form is a dict
    with exactly ``counts`` (a compressed string, or whole numbers
    that are not negative) and ``size`` [height, width] positive
    whole numbers. Absent and empty list carry nothing.
    """
    if value is None or value == []:
        return None
    if isinstance(value, list):
        for index, polygon in enumerate(value, start=1):
            if not isinstance(polygon, list):
                return (
                    f"segmentation polygon {index} {polygon!r} is not "
                    "a list of coordinates"
                )
            if len(polygon) < 6 or len(polygon) % 2:
                return (
                    f"segmentation polygon {index} has "
                    f"{len(polygon)} coordinates, not x/y pairs for "
                    "at least 3 points"
                )
            for coordinate in polygon:
                if (
                    isinstance(coordinate, bool)
                    or not isinstance(coordinate, (int, float))
                    or not _is_number(coordinate)
                ):
                    return (
                        f"segmentation polygon {index} coordinate "
                        f"{coordinate!r} is not a finite number"
                    )
        return None
    if isinstance(value, dict):
        if set(value) != {"counts", "size"}:
            return (
                "segmentation RLE keys "
                f"{sorted(str(key) for key in value)!r} are not "
                "exactly counts and size"
            )
        size = value["size"]
        if (
            not isinstance(size, list)
            or len(size) != 2
            or any(
                isinstance(part, bool) or not isinstance(part, int) or part <= 0
                for part in size
            )
        ):
            return (
                f"segmentation size {size!r} is not [height, width] "
                "positive whole numbers"
            )
        counts = value["counts"]
        if isinstance(counts, str):
            return None if counts else "segmentation counts '' is empty"
        if not isinstance(counts, list):
            return (
                f"segmentation counts {counts!r} is not a compressed "
                "string or a list of whole numbers"
            )
        for count in counts:
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                return (
                    f"segmentation counts {count!r} is not a whole "
                    "number that is not negative"
                )
        return None
    return f"segmentation {value!r} is not a polygon list or RLE object"


def _keypoints_fault(ann: dict[str, object]) -> tuple[str | None, bool]:
    """Name why present keypoints are not as COCO writes them.

    A person-keypoints annotation carries ``keypoints`` as flat
    [x, y, v] triples (v = 0 not labeled, 1 labeled not visible,
    2 labeled visible) and ``num_keypoints`` as the count labeled
    (v > 0). Both used to be dropped in silence: the box imported,
    the keypoints never reached the lead, and a COCO delivery
    writes no keypoints. The second value says whether clean
    non-empty keypoints are being set aside.
    """
    keypoints = ann.get("keypoints")
    labeled = 0
    if keypoints is not None:
        if not isinstance(keypoints, list):
            return (
                f"keypoints {keypoints!r} is not a list of [x, y, v] triples",
                False,
            )
        if len(keypoints) % 3:
            return (
                f"keypoints has {len(keypoints)} values, not [x, y, v] triples",
                False,
            )
        for start in range(0, len(keypoints), 3):
            x, y, v = keypoints[start : start + 3]
            for coordinate in (x, y):
                if (
                    isinstance(coordinate, bool)
                    or not isinstance(coordinate, (int, float))
                    or not _is_number(coordinate)
                ):
                    return (
                        f"keypoints coordinate {coordinate!r} is not a finite number",
                        False,
                    )
            if isinstance(v, bool) or not isinstance(v, int) or v not in (0, 1, 2):
                return (
                    f"keypoints v={v!r} is not the whole number 0, 1, or 2",
                    False,
                )
            if v > 0:
                labeled += 1
    num = ann.get("num_keypoints")
    if num is not None:
        if isinstance(num, bool) or not isinstance(num, int) or num < 0:
            return (
                f"num_keypoints {num!r} is not a whole number that is not negative",
                False,
            )
        if num != labeled:
            return (
                f"num_keypoints {num} does not match the "
                f"{labeled} labeled keypoint(s) in the file",
                False,
            )
    return None, bool(keypoints)


def _info_licenses_fault(data: dict[str, object]) -> tuple[str | None, list[str]]:
    """Read the top-level info/licenses sections as written.

    COCO's basic structure carries ``info`` and ``licenses``
    beside images/annotations/categories. Both used to be
    dropped in silence: a clean dataset description and license
    list never reached the lead (a delivery writes its own info
    and empty licenses), and a malformed section was not even
    read. A present non-null info that is not an object, a
    present non-null licenses that is not a list of objects, or
    a control character in either refuses the whole file; a
    clean non-empty section is named as set aside, because the
    batch stores images, annotations, and categories only.
    """
    aside: list[str] = []
    info = data.get("info")
    if info is not None:
        if not isinstance(info, dict):
            return f"info {info!r} is not an object", aside
        fault = metadata_fault("info", info, noun="")
        if fault is not None:
            return fault, aside
        if info:
            aside.append("the info section")
    licenses = data.get("licenses")
    if licenses is not None:
        if not isinstance(licenses, list):
            return f"licenses {licenses!r} is not a list", aside
        entry_bad = entry_faults(licenses)
        if entry_bad:
            first = entry_bad[0]
            return (
                f"licenses[{first['index']}] {first['entry']!r} is not an object",
                aside,
            )
        fault = metadata_fault("licenses", licenses, noun="")
        if fault is not None:
            return fault, aside
        if licenses:
            noun = "license" if len(licenses) == 1 else "licenses"
            aside.append(f"{len(licenses)} {noun}")
    return None, aside

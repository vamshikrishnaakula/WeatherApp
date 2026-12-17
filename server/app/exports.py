import csv
import json
import re
from io import BytesIO, StringIO
from typing import Any
from xml.etree.ElementTree import Element, SubElement, tostring

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .errors import ValidationError

FORMATS = {
    "json": "application/json",
    "csv": "text/csv",
    "xml": "application/xml",
    "md": "text/markdown",
    "pdf": "application/pdf",
}

_CSV_COLUMNS = (
    "record_id",
    "location",
    "country",
    "latitude",
    "longitude",
    "date",
    "temp_max_c",
    "temp_min_c",
    "precip_mm",
    "notes",
)


def _rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "record_id": record["id"],
            "location": record["location_name"],
            "country": record.get("country") or "",
            "latitude": record["latitude"],
            "longitude": record["longitude"],
            "date": day["date"],
            "temp_max_c": day["temp_max"],
            "temp_min_c": day["temp_min"],
            "precip_mm": day["precip"],
            "notes": record.get("notes") or "",
        }
        for record in records
        for day in record["daily"]
    ]


def _csv(records: list[dict[str, Any]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=_CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for row in _rows(records):
        safe_row = {}
        for key, value in row.items():
            text = "" if value is None else str(value)
            # Spreadsheet apps can execute cells that begin with formula characters.
            if re.match(r"^[=+\-@\t\r]", text) and not re.fullmatch(
                r"-?\d+(?:\.\d+)?", text
            ):
                text = "'" + text
            safe_row[key] = text
        writer.writerow(safe_row)
    return output.getvalue().encode("utf-8")


def _xml(records: list[dict[str, Any]]) -> bytes:
    root = Element("weather_records", count=str(len(records)))
    for record in records:
        item = SubElement(root, "record", id=str(record["id"]))
        for name in (
            "location_name",
            "country",
            "latitude",
            "longitude",
            "start_date",
            "end_date",
            "notes",
        ):
            SubElement(item, "location" if name == "location_name" else name).text = (
                "" if record.get(name) is None else str(record[name])
            )
        days = SubElement(item, "days")
        for day in record["daily"]:
            SubElement(
                days,
                "day",
                {
                    "date": str(day["date"]),
                    "temp_max_c": str(day["temp_max"]),
                    "temp_min_c": str(day["temp_min"]),
                    "precip_mm": str(day["precip"]),
                },
            )
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(
        root,
        encoding="utf-8",
    )


def _markdown_text(value: Any) -> str:
    return str(value).replace("|", r"\|").replace("\n", " ")


def _markdown(records: list[dict[str, Any]]) -> bytes:
    if not records:
        return b"# Weather Records\n\n_No records._\n"

    sections = []
    for record in records:
        location = _markdown_text(record["location_name"])
        country = f", {_markdown_text(record['country'])}" if record.get("country") else ""
        notes = _markdown_text(record.get("notes") or "")
        section = [
            f"## #{record['id']} {location}{country}",
            "",
            f"**Range:** {record['start_date']} to {record['end_date']}  ",
            f"**Coordinates:** {record['latitude']}, {record['longitude']}",
        ]
        if notes:
            section.append(f"  \n**Notes:** {notes}")
        section.extend(
            [
                "",
                "| Date | Max °C | Min °C | Precip mm |",
                "|---|---|---|---|",
            ]
        )
        section.extend(
            f"| {day['date']} | {day['temp_max']} | {day['temp_min']} | {day['precip']} |"
            for day in record["daily"]
        )
        sections.append("\n".join(section))
    return ("# Weather Records\n\n" + "\n\n".join(sections)).encode("utf-8")


def _pdf(records: list[dict[str, Any]]) -> bytes:
    output = BytesIO()
    document = canvas.Canvas(output, pagesize=letter)
    _, page_height = letter
    left = 50
    y = page_height - 50

    def write_line(text: str, *, size: int = 10, bold: bool = False) -> None:
        nonlocal y
        if y < 50:
            document.showPage()
            y = page_height - 50
        document.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        # ReportLab's built-in font can't print every Unicode character.
        supported_text = text.encode("cp1252", errors="replace").decode("cp1252")
        document.drawString(left, y, supported_text[:110])
        y -= size + 6

    write_line("Weather Records", size=20, bold=True)
    if not records:
        write_line("No records.")
    for record in records:
        write_line(
            f"#{record['id']}  {record['location_name']}"
            + (f", {record['country']}" if record.get("country") else ""),
            size=14,
            bold=True,
        )
        write_line(
            f"{record['start_date']} to {record['end_date']} | "
            f"{record['latitude']}, {record['longitude']}"
        )
        if record.get("notes"):
            write_line(f"Notes: {record['notes']}")
        for day in record["daily"]:
            write_line(
                f"{day['date']}  max {day['temp_max']} C  min {day['temp_min']} C  "
                f"precip {day['precip']} mm"
            )
        y -= 8
    document.save()
    return output.getvalue()


def export_records(records: list[dict[str, Any]], format: str) -> bytes:
    if format == "json":
        return json.dumps(records, indent=2, ensure_ascii=False).encode("utf-8")
    if format == "csv":
        return _csv(records)
    if format == "xml":
        return _xml(records)
    if format == "md":
        return _markdown(records)
    if format == "pdf":
        return _pdf(records)
    raise ValidationError(
        f"format must be one of: {', '.join(FORMATS)}",
        "format",
    )

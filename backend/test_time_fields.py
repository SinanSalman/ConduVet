from datetime import time
from io import BytesIO
from unittest import TestCase

from openpyxl import Workbook

from services.excel_service import parse_excel
from services.schema_parser import validate_cell


class TimeFields(TestCase):
    def test_clock_ranges_and_precision(self):
        for fmt, valid, invalid in [
            ("HH:MM", ["00:00", "23:59"], ["8:00", "24:00", "11:60", "12:00:00"]),
            ("HH:MM:SS", ["00:00:00", "23:59:59"], ["08:05", "24:00:00", "13:30:60"]),
        ]:
            field = dict(field_name="Start", data_type=f"Time ({fmt})", accept_null=False)
            for value in valid:
                self.assertIsNone(validate_cell(value, field, {}))
            for value in invalid:
                self.assertIn(fmt, validate_cell(value, field, {}))
            self.assertTrue(validate_cell(None, field, {}))

    def test_excel_precision(self):
        book = Workbook()
        data = book.active
        data.title = "Data"
        data.append(["Start", "End", "Owner", "Record Status", "Last Updated"])
        data.append([time(8, 5), time(23, 59, 59), "ALL", "Old", None])
        schema = book.create_sheet("Schema")
        schema.append(["Field Name", "Description", "Data Type", "Sample Data",
                       "Depends on", "Accept Null Values", "Protected"])
        schema.append(["Start", "", "Time (HH:MM)", time(0, 0), "", "No", "No"])
        schema.append(["End", "", "Time (HH:MM:SS)", time(0, 0), "", "No", "No"])
        stream = BytesIO()
        book.save(stream)
        rows, fields, _ = parse_excel(stream.getvalue())
        self.assertEqual(rows[0]["Start"], "08:05")
        self.assertEqual(rows[0]["End"], "23:59:59")
        self.assertEqual(fields[0]["sample_data"], "00:00")
        self.assertEqual(fields[1]["sample_data"], "00:00:00")

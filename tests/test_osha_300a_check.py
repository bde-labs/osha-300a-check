"""Tests for osha_300a_check. Every file is made up and built in memory."""
import csv
import io
import json
import unittest
from typing import Dict, List, Optional

from osha_300a_check.cli import FOOTER, USAGE, main
from osha_300a_check.model import MAX_SHOWN
from osha_300a_check.reader import InputError

FIRST = [
    "id", "establishment_name", "establishment_id", "ein", "company_name",
    "street_address", "city", "state", "zip_code", "naics_code", "naics_year",
    "industry_description", "establishment_type", "size",
    "annual_average_employees", "total_hours_worked", "no_injuries_illnesses",
    "total_deaths", "total_dafw_cases", "total_djtr_cases", "total_other_cases",
    "total_dafw_days", "total_djtr_days", "total_injuries",
    "total_skin_disorders", "total_respiratory_conditions", "total_poisonings",
    "total_hearing_loss", "total_other_illnesses",
]
CREATED_FIRST = FIRST + ["created_timestamp", "change_reason", "year_filing_for"]
REASON_FIRST = FIRST + ["change_reason", "created_timestamp", "year_filing_for"]
F = "t.csv"


def site(number: int, **changes: str) -> Dict[str, str]:
    row = {
        "id": str(1000 + number), "establishment_name": "EXAMPLE SITE %d" % number,
        "establishment_id": str(500 + number), "ein": "90000000%d" % number,
        "company_name": "EXAMPLE COMPANY", "street_address": "%d EXAMPLE ROAD" % number,
        "city": "SAMPLETOWN", "state": "TX", "zip_code": "7500%d" % number,
        "naics_code": "236220", "naics_year": "2022",
        "industry_description": "Example industry", "establishment_type": "1",
        "size": "21", "annual_average_employees": "40", "total_hours_worked": "80000",
        "no_injuries_illnesses": "1", "total_deaths": "0", "total_dafw_cases": "1",
        "total_djtr_cases": "1", "total_other_cases": "1", "total_dafw_days": "10",
        "total_djtr_days": "5", "total_injuries": "3", "total_skin_disorders": "0",
        "total_respiratory_conditions": "0", "total_poisonings": "0",
        "total_hearing_loss": "0", "total_other_illnesses": "0",
        "created_timestamp": "1/2/2025 10:30", "change_reason": "",
        "year_filing_for": "2024",
    }
    row.update(changes)
    return row


def clean_sites() -> List[Dict[str, str]]:
    return [
        site(1),
        site(2, size="1", annual_average_employees="10", total_hours_worked="20000",
             no_injuries_illnesses="2", total_dafw_cases="0", total_djtr_cases="0",
             total_other_cases="0", total_dafw_days="0", total_djtr_days="0",
             total_injuries="0"),
        site(3, size="3", annual_average_employees="300", total_hours_worked="600000",
             total_dafw_cases="2", total_dafw_days="400", total_injuries="2",
             total_other_cases="0", total_hearing_loss="1"),
        site(4, naics_code="452311", size="22", annual_average_employees="150",
             total_hours_worked="300000", establishment_type=""),
        site(5, naics_code="238160", naics_year="", total_djtr_cases="0",
             total_djtr_days="7", total_injuries="2"),
        site(6, zip_code="75006-1234", state="NH", total_deaths="1", total_injuries="4"),
    ]


def build(rows: List[Dict[str, str]], header: Optional[List[str]] = None,
          line_end: str = "\r\n", bom: bool = False) -> bytes:
    columns = CREATED_FIRST if header is None else header
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=line_end)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(column, "") for column in columns])
    data = out.getvalue().encode("utf-8")
    return b"\xef\xbb\xbf" + data if bom else data


def run(argv: List[str], data: bytes):
    out = io.StringIO()
    err = io.StringIO()

    def opener(path: str):
        if path != F:
            raise InputError(path, "cannot read the file")
        return io.BytesIO(data)

    code = main(argv, out, err, opener=opener)
    return code, out.getvalue(), err.getvalue()


def findings(text: str) -> List[str]:
    return [line for line in text.splitlines() if line.startswith(F + ":")]


def rows_found(text: str) -> List[str]:
    return [line for line in findings(text) if not line.startswith(F + ":- ")]


CLEAN_INFO_CREATED = [
    "t.csv:- layout info: column order created-first; filing year 2024; 6 rows",
    "t.csv:- days-cap info: 1 of 5 rows with a days-away case have more than 180 days "
    "away per case; 29 CFR 1904.7(b)(3)(vii) lets an employer stop counting at 180 days "
    "but does not forbid more",
]


class ReaderTests(unittest.TestCase):
    def test_clean_both_orders_only_info(self) -> None:
        code, out, err = run([F], build(clean_sites()))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "\n".join(CLEAN_INFO_CREATED + [
            "summary layout info: 1 found, 1 shown",
            "summary days-cap info: 1 found, 1 shown",
            "result errors=0 warnings=0 infos=2",
            FOOTER,
        ]) + "\n")
        code, out, err = run([F], build(clean_sites(), REASON_FIRST))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(findings(out)[0],
                         "t.csv:- layout info: column order reason-first; filing year 2024; 6 rows")
        self.assertEqual(findings(out)[1:], CLEAN_INFO_CREATED[1:])

    def test_bom_and_lf_accepted(self) -> None:
        code, out, err = run([F], build(clean_sites(), line_end="\n", bom=True))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(findings(out), CLEAN_INFO_CREATED)
        code, out, err = run([F], build([], REASON_FIRST))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(findings(out), [
            "t.csv:- layout info: column order reason-first; filing year unknown; 0 rows",
            "t.csv:- days-cap info: 0 of 0 rows with a days-away case have more than 180 days "
            "away per case; 29 CFR 1904.7(b)(3)(vii) lets an employer stop counting at 180 days "
            "but does not forbid more",
        ])

    def test_input_errors(self) -> None:
        clean = build(clean_sites())
        cases = [
            (b"", "the file is empty"),
            (clean.replace(b"SAMPLETOWN", b"SAMPLE\xffTOWN", 1), "the file is not UTF-8 text"),
            (clean.replace(b"SAMPLETOWN", b"SAMPLE\x00TOWN", 1), "the file contains a NUL character"),
            (clean.replace(b"EXAMPLE COMPANY", b'"EXAMPLE" COMPANY', 1),
             "the CSV text is malformed in row 2"),
            (b'"id\r\n', "the CSV text is malformed in row 1"),
        ]
        for data, message in cases:
            code, out, err = run([F], data)
            self.assertEqual((code, out, err), (2, "", "t.csv: input error: %s\n" % message), message)
        code, out, err = run(["other.csv"], clean)
        self.assertEqual((code, out, err), (2, "", "other.csv: input error: cannot read the file\n"))


class LayoutTests(unittest.TestCase):
    def test_missing_column_exit_2(self) -> None:
        header = [c for c in CREATED_FIRST if c != "total_poisonings"]
        code, out, err = run([F], build(clean_sites(), header))
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(findings(out), ["t.csv:1 layout error: column total_poisonings is missing"])
        self.assertIn("result errors=1 warnings=0 infos=0\n", out)
        code, out, err = run(["--json", F], build(clean_sites(), header))
        self.assertEqual((code, json.loads(out)["errors"]), (2, 1))

    def test_header_problems(self) -> None:
        header = CREATED_FIRST + ["total_deaths", "Extra Column"]
        code, out, err = run([F], build(clean_sites(), header))
        self.assertEqual(code, 2)
        self.assertEqual(findings(out), [
            "t.csv:1 layout error: column total_deaths appears more than once",
            "t.csv:1 layout error: column 34 is not a 300A summary column name",
        ])
        self.assertNotIn("Extra", out)
        header = list(CREATED_FIRST)
        header[0], header[1] = header[1], header[0]
        code, out, err = run([F], build(clean_sites(), header))
        self.assertEqual(code, 2)
        self.assertEqual(findings(out), [
            "t.csv:1 layout error: the 32 columns are in an order this tool does not know",
        ])

    def test_row_layout_problems(self) -> None:
        rows = clean_sites() + [
            site(7, total_hours_worked="8.7E+04", size="4", establishment_type="0"),
            site(8, annual_average_employees="", no_injuries_illnesses="3", state="tx",
                 created_timestamp="2025-01-02", naics_year="20x2"),
            site(9, id="A9", year_filing_for="2023", zip_code="1E5"),
        ]
        data = build(rows) + b"1010,EXAMPLE SITE 10\r\n"
        code, out, err = run([F], data)
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(rows_found(out), [
            "t.csv:8 layout error: id 1007: size is not one of 1, 2, 21, 22, 3",
            "t.csv:8 layout error: id 1007: establishment_type is not blank or one of 1, 2, 3",
            "t.csv:8 layout error: id 1007: total_hours_worked is not a whole number of at most 15 digits",
            "t.csv:9 layout error: id 1008: naics_year is not blank or a whole number of at most 15 digits",
            "t.csv:9 layout error: id 1008: no_injuries_illnesses is not one of 1, 2",
            "t.csv:9 layout error: id 1008: annual_average_employees is not a whole number of at most 15 digits",
            "t.csv:9 layout error: id 1008: state is not two capital letters",
            "t.csv:9 layout error: id 1008: created_timestamp is not M/D/YYYY with an optional H:MM or H:MM:SS time",
            "t.csv:10 layout error: id is not a whole number of at most 15 digits",
            "t.csv:10 layout error: year_filing_for 2023 differs from 2024 on row 2",
        ])
        self.assertIn("summary layout error: 11 found, 10 shown\n", out)
        data = (build(rows[:6] + rows[8:]) + b"1010,EXAMPLE SITE 10\r\n"
                + b"1011" + b"," * 32 + b"\r\n")
        code, out, err = run([F], data)
        self.assertEqual(rows_found(out), [
            "t.csv:8 layout error: id is not a whole number of at most 15 digits",
            "t.csv:8 layout error: year_filing_for 2023 differs from 2024 on row 2",
            "t.csv:9 layout error: the row has 2 fields; the header has 32",
            "t.csv:10 layout error: the row has 33 fields; the header has 32",
        ])
        self.assertEqual(findings(out)[-2],
                         "t.csv:- layout info: column order created-first; filing year 2024; 9 rows")

    def test_date_only_warning(self) -> None:
        rows = clean_sites()
        rows[0]["created_timestamp"] = "1/2/2025"
        rows[1]["created_timestamp"] = "12/31/2024 9:05:59"
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out)[1],
                         "t.csv:- timestamp-date-only warning: created_timestamp holds a date with "
                         "no time on 1 of 6 rows; OSHA's data dictionary calls it the date and time "
                         "of submission")


class TextFieldTests(unittest.TestCase):
    def test_zip_sci(self) -> None:
        rows = clean_sites()
        rows[0]["zip_code"] = "328E6"
        rows[1]["zip_code"] = "3.28e+06"
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:2 zip-sci error: id 1001: zip_code is in scientific notation; the real ZIP code is lost",
            "t.csv:3 zip-sci error: id 1002: zip_code is in scientific notation; the real ZIP code is lost",
        ])

    def test_zip_short(self) -> None:
        rows = clean_sites()
        rows[5]["zip_code"] = "2134"
        rows[0]["zip_code"] = "750"
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(rows_found(out), [
            "t.csv:2 zip-short warning: id 1001: zip_code has fewer than 5 digits; a leading zero was probably lost",
            "t.csv:7 zip-short warning: id 1006: zip_code has fewer than 5 digits; a leading zero was "
            "probably lost (likely: ZIP codes in NH start with 0)",
        ])

    def test_zip_format(self) -> None:
        rows = clean_sites()
        rows[0]["zip_code"] = ""
        rows[1]["zip_code"] = "7500A"
        rows[2]["zip_code"] = "750011234"
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        message = "zip_code is not 5 digits, ZIP+4, scientific notation or 1 to 4 digits"
        self.assertEqual(rows_found(out), [
            "t.csv:2 zip-format warning: id 1001: " + message,
            "t.csv:3 zip-format warning: id 1002: " + message,
        ])

    def test_ein_short_chars_blank(self) -> None:
        rows = clean_sites()
        rows[0]["ein"] = "12345678"
        rows[1]["ein"] = "N/A"
        rows[2]["ein"] = "1234567890"
        rows[3]["ein"] = ""
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:2 ein-short warning: id 1001: ein has fewer than 9 digits; a leading zero may be lost",
            "t.csv:3 ein-chars error: id 1002: ein is not blank and not 1 to 9 digits",
            "t.csv:4 ein-chars error: id 1003: ein is not blank and not 1 to 9 digits",
        ])
        self.assertIn("t.csv:- ein-blank info: 1 rows have a blank ein\n", out)


class IdentityTests(unittest.TestCase):
    def test_total_cases(self) -> None:
        rows = clean_sites()
        rows[0]["total_injuries"] = "4"
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:2 total-cases error: id 1001: deaths, days-away, job-transfer and other cases "
            "add to 3, but the six injury and illness columns add to 4",
        ])

    def test_negative(self) -> None:
        rows = clean_sites()
        rows[0]["total_djtr_days"] = "-1"
        rows[0]["total_injuries"] = "4"
        rows[1].update(annual_average_employees="-1", total_hours_worked="-5")
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:2 negative error: id 1001: negative value in total_djtr_days",
            "t.csv:2 total-cases error: id 1001: deaths, days-away, job-transfer and other cases "
            "add to 3, but the six injury and illness columns add to 4",
            "t.csv:3 negative error: id 1002: negative value in annual_average_employees, "
            "total_hours_worked",
        ])

    def test_dup_establishment(self) -> None:
        rows = clean_sites() + [site(7, establishment_id="503")]
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:8 dup-establishment error: id 1007: establishment_id 503 for filing year 2024 "
            "is already on row 4",
        ])

    def test_no_injuries_flag(self) -> None:
        rows = clean_sites()
        rows[0].update(no_injuries_illnesses="2")
        rows[1].update(no_injuries_illnesses="1")
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(rows_found(out), [
            "t.csv:2 no-injuries-flag error: id 1001: no_injuries_illnesses is 2 (no injuries or "
            "illnesses) but the case counts add to 3",
            "t.csv:3 no-injuries-flag error: id 1002: no_injuries_illnesses is 1 (had injuries or "
            "illnesses) but every case count is 0",
        ])


class PlausibleTests(unittest.TestCase):
    def test_size_band(self) -> None:
        rows = clean_sites()
        rows[1]["annual_average_employees"] = "25"
        rows[0].update(annual_average_employees="100", total_hours_worked="200000")
        rows[3].update(annual_average_employees="250", total_hours_worked="500000")
        rows[4].update(size="2", annual_average_employees="250", total_hours_worked="500000")
        rows[2].update(annual_average_employees="5000", total_hours_worked="9000000")
        rows[5].update(annual_average_employees="99", total_hours_worked="198000")
        rows += [
            site(7, size="1", annual_average_employees="19", total_hours_worked="38000"),
            site(8, size="2", annual_average_employees="249", total_hours_worked="498000"),
            site(9, size="22", annual_average_employees="249", total_hours_worked="498000"),
        ]
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(rows_found(out), [
            "t.csv:2 size-band warning: id 1001: annual_average_employees 100 is above 99, the most "
            "for size code 21 (20 to 99 people at any time)",
            "t.csv:3 size-band warning: id 1002: annual_average_employees 25 is above 19, the most "
            "for size code 1 (fewer than 20 people at any time)",
            "t.csv:5 size-band warning: id 1004: annual_average_employees 250 is above 249, the most "
            "for size code 22 (100 to 249 people at any time)",
            "t.csv:6 size-band warning: id 1005: annual_average_employees 250 is above 249, the most "
            "for size code 2 (20 to 249 people at any time)",
        ])
        self.assertIn("t.csv:- size-legacy info: 2 rows use the legacy size code 2", out)

    def test_hours(self) -> None:
        rows = clean_sites()
        rows[0].update(size="1", annual_average_employees="1", total_hours_worked="9000")
        rows[1].update(annual_average_employees="1", total_hours_worked="8760")
        rows[2].update(annual_average_employees="0")
        rows[3].update(total_hours_worked="0")
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(rows_found(out), [
            "t.csv:2 hours warning: id 1001: total_hours_worked 9000 is more than 8760 hours for "
            "each of 1 average employees",
            "t.csv:4 hours warning: id 1003: annual_average_employees is 0 but total_hours_worked is above 0",
            "t.csv:5 hours warning: id 1004: total_hours_worked is 0 but annual_average_employees is above 0",
        ])

    def test_days(self) -> None:
        rows = clean_sites()
        rows[1].update(total_dafw_days="12")
        rows[0].update(total_dafw_days="0")
        rows[3].update(total_dafw_cases="0", total_dafw_days="0", total_djtr_cases="0",
                       total_other_cases="3")
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(rows_found(out), [
            "t.csv:2 days warning: id 1001: total_dafw_cases is above 0 but total_dafw_days is 0",
            "t.csv:3 days warning: id 1002: total_dafw_days is above 0 but total_dafw_cases is 0",
            "t.csv:5 days warning: id 1004: total_djtr_days is above 0 but total_djtr_cases and "
            "total_dafw_cases are 0",
        ])
        self.assertNotIn("t.csv:6 ", out)  # job-transfer days on a days-away case are allowed

    def test_days_cap_and_size_legacy_info(self) -> None:
        rows = clean_sites()
        rows[0].update(total_dafw_days="181")
        rows[4].update(total_dafw_days="180")
        rows[1].update(size="2", annual_average_employees="30")
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 0)
        self.assertEqual(rows_found(out), [])
        self.assertEqual(findings(out)[1:], [
            "t.csv:- days-cap info: 2 of 5 rows with a days-away case have more than 180 days "
            "away per case; 29 CFR 1904.7(b)(3)(vii) lets an employer stop counting at 180 days "
            "but does not forbid more",
            "t.csv:- size-legacy info: 1 rows use the legacy size code 2 (20 to 249 people), which "
            "the data dictionary says was split into 21 and 22 from 2023",
        ])


class CliTests(unittest.TestCase):
    def test_usage_errors(self) -> None:
        cases = [
            ([], "a CSV file is required"),
            (["--json", "--json", F], "--json given twice"),
            (["--naics-prefix", "23", "--naics-prefix", "23", F], "--naics-prefix given twice"),
            ([F, "--naics-prefix"], "--naics-prefix needs a value"),
            (["--all", F], 'unexpected argument "--all"'),
            ([F, "b.csv"], 'unexpected argument "b.csv"'),
            (["--naics-prefix", "2", F], '--naics-prefix "2" is not 2 to 6 digits'),
            (["--naics-prefix", "2361234", F], '--naics-prefix "2361234" is not 2 to 6 digits'),
        ]
        for argv, message in cases:
            code, out, err = run(argv, build(clean_sites()))
            self.assertEqual((code, out, err), (2, "", "error: %s\n%s\n" % (message, USAGE)), argv)

    def test_shown_cap(self) -> None:
        rows = [site(n, establishment_id=str(600 + n), ein="900000001", zip_code="1E5") for n in range(1, 13)]
        code, out, err = run([F], build(rows))
        self.assertEqual(code, 1)
        self.assertEqual(len(rows_found(out)), MAX_SHOWN)
        self.assertEqual(rows_found(out)[-1],
                         "t.csv:11 zip-sci error: id 1010: zip_code is in scientific notation; "
                         "the real ZIP code is lost")
        self.assertIn("summary zip-sci error: 12 found, 10 shown\n", out)
        self.assertIn("t.csv:- layout info: column order created-first; filing year 2024; 12 rows\n", out)
        self.assertIn("result errors=12 warnings=0 infos=2\n", out)

    def test_naics_prefix(self) -> None:
        rows = clean_sites()
        rows[4]["ein"] = "1234"
        rows[3]["ein"] = "1234"
        rows[0]["total_injuries"] = "2"
        rows.append(site(7, size="9"))
        data = build(rows) + b"1008,EXAMPLE SITE 8\r\n"
        code, out, err = run(["--naics-prefix", "23", F], data)
        self.assertEqual(code, 1)
        self.assertEqual(findings(out)[-1],
                         "t.csv:- naics-prefix info: 6 of 8 rows have a naics_code that starts "
                         "with 23; they hold 2 errors and 1 warnings")

    def test_json_output(self) -> None:
        rows = clean_sites()
        rows[0]["zip_code"] = "328E6"
        code, out, err = run(["--json", F], build(rows))
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith('{\n  "file": "t.csv",\n  "naics_prefix": null,\n'))
        self.assertTrue(out.endswith("}\n"))
        data = json.loads(out)
        self.assertEqual(list(data), ["file", "naics_prefix", "findings", "summary", "errors",
                                      "warnings", "infos", "not_checked"])
        self.assertEqual(data["findings"][0], {
            "place": "t.csv:2", "check": "zip-sci", "severity": "error",
            "message": "id 1001: zip_code is in scientific notation; the real ZIP code is lost",
        })
        self.assertEqual(data["summary"][0],
                         {"check": "zip-sci", "severity": "error", "count": 1, "shown": 1})
        self.assertEqual((data["file"], data["naics_prefix"], data["errors"], data["warnings"],
                          data["infos"], data["not_checked"]), (F, None, 1, 0, 2, FOOTER))

    def test_no_value_printed(self) -> None:
        rows = clean_sites()
        rows[0].update(ein="12345678", zip_code="328E6", total_injuries="9")
        rows[1].update(ein="N/A", zip_code="2134")
        code, out, err = run([F], build(rows))
        for secret in ("12345678", "328E6", "2134", "N/A", "EXAMPLE SITE", "EXAMPLE COMPANY",
                       "EXAMPLE ROAD", "SAMPLETOWN"):
            self.assertNotIn(secret, out)


if __name__ == "__main__":
    unittest.main()

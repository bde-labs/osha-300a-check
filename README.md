# osha-300a-check

Catch damaged OSHA 300A injury-summary CSV files (lost ZIP codes, case totals that cannot add up, duplicate establishments) before you analyze them.

[![Checks](https://github.com/bde-labs/osha-300a-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/osha-300a-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

An offline checker for a saved copy of OSHA's public Injury Tracking
Application (ITA) "300A summary" CSV: the yearly file of workplace injury and
illness totals that employers submit, one row per establishment. It tests
whether the file is intact and whether its numbers can be true, and prints
each problem with the row number, the row's `id` and a plain reason.

Engineering demo. It checks whether a file is intact and internally possible,
not whether an employer is safe. OSHA publishes these data as submitted, and
OSHA warns that ranking establishments by them is inappropriate. Findings are
about the file, not the employer. OSHA's published data are the authority.
This is not legal or compliance advice.

The tool only reads the file you give it. It never opens a network
connection, never writes a file and never corrects a file. No finding prints
an EIN, a ZIP code, a name or an address.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/osha-300a-check osha-300a-check ita_300a_summary.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/osha-300a-check
osha-300a-check --json --naics-prefix 23 ita_300a_summary.csv

# Or clone the repository and run the module on bundled samples
git clone https://github.com/bde-labs/osha-300a-check.git && cd osha-300a-check
python3 -B -m osha_300a_check samples/clean.csv
python3 -B -m osha_300a_check --naics-prefix 23 samples/broken.csv
bash check
```

Example output for `python3 -B -m osha_300a_check samples/broken.csv` (exit status 1; `samples/clean.csv` reports `result errors=0 warnings=0 infos=2` and exits 0):

```text
samples/broken.csv:2 zip-sci error: id 1001: zip_code is in scientific notation; the real ZIP code is lost
samples/broken.csv:3 total-cases error: id 1002: deaths, days-away, job-transfer and other cases add to 3, but the six injury and illness columns add to 5
samples/broken.csv:4 size-band warning: id 1003: annual_average_employees 60 is above 19, the most for size code 1 (fewer than 20 people at any time)
samples/broken.csv:8 dup-establishment error: id 1004: establishment_id 504 for filing year 2024 is already on row 5
...
result errors=3 warnings=1 infos=2
```

## Run

Python 3.9 or later, standard library only.

```
python3 -B -m osha_300a_check [--json] [--naics-prefix DIGITS] FILE.csv
```

- `FILE.csv`: the 300A summary CSV to check. It is read one row at a time.
- `--naics-prefix DIGITS` (2 to 6 digits, for example `23` for construction):
  also count the rows whose `naics_code` starts with those digits, and the
  errors and warnings on those rows.
- `--json`: print one JSON object instead of text.

Each finding is one line: `<file>:<row> <check> <severity>: <message>`. The row
is the CSV record number, with the header as row 1; `-` means the whole file.
At most 10 findings are shown for each check and severity. A `summary` line for
each check and severity gives how many were found and shown. A `result` line
and a `not checked:` line end the output.

Exit codes: 0 with no error, 1 with an error, 2 for a usage error, a file that
cannot be read as UTF-8 CSV, or a header that is not one of the two known
layouts.

## Checks

- `layout` (error): the 32 columns in one of the two known orders, which differ
  only in the last three columns: `created-first` (`created_timestamp`,
  `change_reason`, `year_filing_for`, the 2023 file) or `reason-first`
  (`change_reason`, `created_timestamp`, `year_filing_for`, the 2024 file). A
  missing, repeated or unknown column, or an unknown order, stops the file
  (exit 2). In a row: a different number of fields; `id`, `establishment_id`,
  `naics_code` or `year_filing_for` not a whole number; `naics_year` not blank
  or a whole number; `size` not 1, 2, 21, 22 or 3; `establishment_type` not
  blank, 1, 2 or 3; `no_injuries_illnesses` not 1 or 2; a count, days, employee
  or hours value not a whole number (blank, a decimal or scientific notation);
  `state` not two capital letters; `created_timestamp` not `M/D/YYYY` with an
  optional time; a `year_filing_for` different from the first row's. A row with
  a `layout` error gets no other check. `info` names the column order, the
  filing year and the row count. `timestamp-date-only` (warning, once per file):
  `created_timestamp` holds a date with no time, although OSHA's data dictionary
  calls it the date and time of submission.
- Text fields: `zip-sci` (error) for a ZIP code in scientific notation, such as
  a ZIP+4 saved by a spreadsheet; the real ZIP code is lost. `zip-short`
  (warning) for a ZIP code of 1 to 4 digits: a leading zero was probably lost
  (likely in CT, MA, ME, NH, NJ, PR, RI, VT and VI, where ZIP codes start with
  0). `zip-format` (warning) for any other ZIP code that is not 5 digits or
  ZIP+4. `ein-short` (warning) for an EIN of 1 to 8 digits; `ein-chars` (error)
  for any other EIN that is not blank and not 9 digits; `ein-blank` (info) counts
  the blank EINs.
- Identity (error): `total-cases` when deaths plus days-away, job-transfer and
  other cases differ from the sum of the six injury and illness columns (OSHA's
  ITA requires them to be equal); `negative` for a negative count, days,
  employee or hours value; `dup-establishment` for a repeated
  `establishment_id` and filing year; `no-injuries-flag` when
  `no_injuries_illnesses` is 1 (had injuries or illnesses) and every case count
  is 0, or 2 (none) and a case count is above 0.
- Plausible (warning; OSHA says it does not validate these counts):
  `size-band` when `annual_average_employees` is above the largest headcount of
  the `size` code (1: 19; 2: 249; 21: 99; 22: 249), because the code is based
  on the most people employed at any time in the year; `hours` when hours are
  above 8,760 (the hours in a year) for each average employee, or exactly one of
  employees and hours is 0; `days` when days away are above 0 with no days-away
  case, days-away cases are above 0 with no days away, or job-transfer days are
  above 0 with no job-transfer and no days-away case (a case with both kinds of
  days is counted as a days-away case).
- `days-cap` (info): how many rows with a days-away case have more than 180
  days away per case. 29 CFR 1904.7(b)(3)(vii) lets an employer stop counting
  at 180 days but does not forbid more, so this is never a finding.
- `size-legacy` (info): how many rows still use the legacy `size` code 2,
  which the data dictionary says was split into 21 and 22 from 2023.
- `naics-prefix` (info, with `--naics-prefix`): rows, errors and warnings in
  that NAICS prefix.

## Not checked

Whether any employer is safe or unsafe, whether any case is recordable, NAICS
codes, and names, addresses and other free text. Incidence rates and rankings
are out of scope.

## Source

OSHA ITA public data, "Establishment-Specific Injury and Illness Data", with
OSHA's summary data dictionary and ITA data user guide. No OSHA file is
included here; the tests and `samples/` use made-up establishments.

## Tests

```
bash check
```

The tests build tiny made-up files in memory, create no files and need no
network.

## Contributing

Bug reports and new made-up layout edge cases are welcome. Open an issue at https://github.com/bde-labs/osha-300a-check/issues or start a conversation at https://github.com/bde-labs/osha-300a-check/discussions. Run `bash check` before you send a pull request.

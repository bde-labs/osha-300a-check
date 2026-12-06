import re
from typing import BinaryIO, Dict, Optional, Tuple
from . import rules as r
from .model import Report
from .reader import read_rows


def check_file(file: str, stream: BinaryIO, naics_prefix: Optional[str] = None) -> Report:
    report = Report()
    header, rows = read_rows(file, stream)
    order = next((name for name, columns in r.ORDERS.items() if header == columns), None)
    if order is None:
        seen = set()
        for column in header:
            if column in r.ALL_COLUMNS:
                if column in seen:
                    report.add(file, file + ':1', 'layout', 'error', 'column %s appears more than once' % column)
                seen.add(column)
        for column in r.ALL_COLUMNS:
            if column not in seen:
                report.add(file, file + ':1', 'layout', 'error', 'column %s is missing' % column)
        for index, column in enumerate(header, 1):
            if column not in r.ALL_COLUMNS:
                report.add(file, file + ':1', 'layout', 'error', 'column %s is not a 300A summary column name' % index)
        if not report.has_error:
            report.add(file, file + ':1', 'layout', 'error', 'the 32 columns are in an order this tool does not know')
        report.header_error = True
        return report
    year = None
    year_row = 0
    total = date_only = blank = away = over = legacy = matched = match_errors = match_warnings = 0
    seen_keys: Dict[Tuple[str, str], int] = {}
    for number, fields in rows:
        total += 1
        place = '%s:%s' % (file, number)
        if len(fields) != len(header):
            report.add(file, place, 'layout', 'error', 'the row has %s fields; the header has %s' % (len(fields), len(header)))
            continue
        row = dict(zip(header, fields))
        match = naics_prefix is not None and row['naics_code'].startswith(naics_prefix)
        if match:
            matched += 1
        before_errors, before_warnings = report.counts['error'], report.counts['warning']
        valid_id = bool(re.fullmatch(r.ID, row['id']))
        prefix = 'id %s: ' % row['id'] if valid_id else ''
        def add(check: str, severity: str, message: str) -> None:
            report.add(file, place, check, severity, prefix + message)
        def layout(message: str) -> None:
            add('layout', 'error', message)
        for column in r.ID_COLUMNS:
            if not re.fullmatch(r.ID, row[column]):
                layout('%s is not a whole number of at most 15 digits' % column)
        if row['naics_year'] and not re.fullmatch(r.ID, row['naics_year']):
            layout('naics_year is not blank or a whole number of at most 15 digits')
        for column, codes in r.CODE_COLUMNS.items():
            if row[column] not in codes:
                layout('%s is not one of %s' % (column, ', '.join(codes)))
        if row['establishment_type'] and row['establishment_type'] not in r.OPTIONAL_CODE_COLUMNS['establishment_type']:
            layout('establishment_type is not blank or one of 1, 2, 3')
        for column in r.MEASURE_COLUMNS:
            if not re.fullmatch(r.WHOLE, row[column]):
                layout('%s is not a whole number of at most 15 digits' % column)
        if not re.fullmatch(r.STATE, row['state']):
            layout('state is not two capital letters')
        if not (re.fullmatch(r.DATE_ONLY, row['created_timestamp']) or re.fullmatch(r.DATE_TIME, row['created_timestamp'])):
            layout('created_timestamp is not M/D/YYYY with an optional H:MM or H:MM:SS time')
        if re.fullmatch(r.ID, row['year_filing_for']):
            if year is None:
                year, year_row = row['year_filing_for'], number
            elif year != row['year_filing_for']:
                layout('year_filing_for %s differs from %s on row %s' % (row['year_filing_for'], year, year_row))
        if report.counts['error'] == before_errors:
            zip_code, ein = row['zip_code'], row['ein']
            if re.fullmatch(r.ZIP_OK, zip_code):
                pass
            elif re.fullmatch(r.ZIP_SCI, zip_code):
                add('zip-sci', 'error', 'zip_code is in scientific notation; the real ZIP code is lost')
            elif re.fullmatch(r.ZIP_SHORT, zip_code):
                message = 'zip_code has fewer than 5 digits; a leading zero was probably lost'
                if row['state'] in r.LEADING_ZERO_STATES:
                    message += ' (likely: ZIP codes in %s start with 0)' % row['state']
                add('zip-short', 'warning', message)
            else:
                add('zip-format', 'warning', 'zip_code is not 5 digits, ZIP+4, scientific notation or 1 to 4 digits')
            if not ein:
                blank += 1
            elif re.fullmatch(r.EIN_OK, ein):
                pass
            elif re.fullmatch(r.EIN_SHORT, ein):
                add('ein-short', 'warning', 'ein has fewer than 9 digits; a leading zero may be lost')
            else:
                add('ein-chars', 'error', 'ein is not blank and not 1 to 9 digits')
            if re.fullmatch(r.DATE_ONLY, row['created_timestamp']):
                date_only += 1
            values = {column: int(row[column]) for column in r.MEASURE_COLUMNS}
            negative = [column for column in r.MEASURE_COLUMNS if values[column] < 0]
            if negative:
                add('negative', 'error', 'negative value in ' + ', '.join(negative))
            cases = sum(values[column] for column in r.CASE_COLUMNS)
            kinds = sum(values[column] for column in r.KIND_COLUMNS)
            if cases != kinds:
                add('total-cases', 'error', 'deaths, days-away, job-transfer and other cases add to %s, but the six injury and illness columns add to %s' % (cases, kinds))
            key = (row['establishment_id'], row['year_filing_for'])
            if key in seen_keys:
                add('dup-establishment', 'error', 'establishment_id %s for filing year %s is already on row %s' % (key[0], key[1], seen_keys[key]))
            else:
                seen_keys[key] = number
            if row['no_injuries_illnesses'] == '1' and cases == 0:
                add('no-injuries-flag', 'error', 'no_injuries_illnesses is 1 (had injuries or illnesses) but every case count is 0')
            elif row['no_injuries_illnesses'] == '2' and cases > 0:
                add('no-injuries-flag', 'error', 'no_injuries_illnesses is 2 (no injuries or illnesses) but the case counts add to %s' % cases)
            employees, hours = values['annual_average_employees'], values['total_hours_worked']
            size = row['size']
            if size in r.SIZE_MAX and employees > r.SIZE_MAX[size][0]:
                maximum, band = r.SIZE_MAX[size]
                add('size-band', 'warning', 'annual_average_employees %s is above %s, the most for size code %s (%s at any time)' % (employees, maximum, size, band))
            if employees > 0 and hours > r.HOURS_PER_YEAR * employees:
                add('hours', 'warning', 'total_hours_worked %s is more than 8760 hours for each of %s average employees' % (hours, employees))
            elif employees == 0 and hours > 0:
                add('hours', 'warning', 'annual_average_employees is 0 but total_hours_worked is above 0')
            elif hours == 0 and employees > 0:
                add('hours', 'warning', 'total_hours_worked is 0 but annual_average_employees is above 0')
            ac, ad = values['total_dafw_cases'], values['total_dafw_days']
            jc, jd = values['total_djtr_cases'], values['total_djtr_days']
            if ad > 0 and ac == 0:
                add('days', 'warning', 'total_dafw_days is above 0 but total_dafw_cases is 0')
            elif ac > 0 and ad == 0:
                add('days', 'warning', 'total_dafw_cases is above 0 but total_dafw_days is 0')
            if jd > 0 and jc == 0 and ac == 0:
                add('days', 'warning', 'total_djtr_days is above 0 but total_djtr_cases and total_dafw_cases are 0')
            if ac > 0:
                away += 1
                if ad > r.DAYS_CAP * ac:
                    over += 1
            if size == '2':
                legacy += 1
        if match:
            match_errors += report.counts['error'] - before_errors
            match_warnings += report.counts['warning'] - before_warnings
    place = file + ':-'
    report.add(file, place, 'layout', 'info', 'column order %s; filing year %s; %s rows' % (order, year if year is not None else 'unknown', total))
    if date_only:
        report.add(file, place, 'timestamp-date-only', 'warning', "created_timestamp holds a date with no time on %s of %s rows; OSHA's data dictionary calls it the date and time of submission" % (date_only, total))
    if blank:
        report.add(file, place, 'ein-blank', 'info', '%s rows have a blank ein' % blank)
    report.add(file, place, 'days-cap', 'info', '%s of %s rows with a days-away case have more than 180 days away per case; 29 CFR 1904.7(b)(3)(vii) lets an employer stop counting at 180 days but does not forbid more' % (over, away))
    if legacy:
        report.add(file, place, 'size-legacy', 'info', '%s rows use the legacy size code 2 (20 to 249 people), which the data dictionary says was split into 21 and 22 from 2023' % legacy)
    if naics_prefix is not None:
        report.add(file, place, 'naics-prefix', 'info', '%s of %s rows have a naics_code that starts with %s; they hold %s errors and %s warnings' % (matched, total, naics_prefix, match_errors, match_warnings))
    return report

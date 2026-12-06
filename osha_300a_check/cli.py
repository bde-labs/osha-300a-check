import json
import re
import sys
from typing import Any, BinaryIO, Callable, Dict, List, Optional, TextIO
from .checks import check_file
from .model import Report
from .reader import InputError
from .rules import NAICS_PREFIX, show

USAGE = 'usage: python3 -B -m osha_300a_check [--json] [--naics-prefix DIGITS] FILE.csv'
FOOTER = 'not checked: whether any employer is safe or unsafe; whether any case is recordable; NAICS codes; names, addresses and other free text. OSHA publishes these data as submitted and warns that ranking establishments by them is inappropriate. Findings are about the file, not the employer. This is not legal or compliance advice.'

def open_file(path: str) -> BinaryIO:
    try:
        return open(path, 'rb')
    except OSError:
        raise InputError(path, 'cannot read the file')

def render(report: Report) -> str:
    lines = ['%s %s %s: %s' % (f.place, f.check_id, f.severity, f.message) for f in report.findings]
    lines.extend('summary %s %s: %s found, %s shown' % (key[0], key[1], count, report.shown[key]) for key, count in report.totals.items())
    lines.append('result errors=%s warnings=%s infos=%s' % (report.counts['error'], report.counts['warning'], report.counts['info']))
    lines.append(FOOTER)
    return '\n'.join(lines) + '\n'

def to_json(path: str, naics_prefix: Optional[str], report: Report) -> Dict[str, Any]:
    return {'file': path, 'naics_prefix': naics_prefix,
            'findings': [{'place': f.place, 'check': f.check_id, 'severity': f.severity, 'message': f.message} for f in report.findings],
            'summary': [{'check': key[0], 'severity': key[1], 'count': count, 'shown': report.shown[key]} for key, count in report.totals.items()],
            'errors': report.counts['error'], 'warnings': report.counts['warning'], 'infos': report.counts['info'], 'not_checked': FOOTER}

def main(argv: List[str], stdout: TextIO, stderr: TextIO, opener: Callable[[str], BinaryIO] = open_file) -> int:
    path = None
    prefix = None
    json_output = False
    error = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--json':
            if json_output:
                error = '--json given twice'
                break
            json_output = True
        elif arg == '--naics-prefix':
            if prefix is not None:
                error = '--naics-prefix given twice'
                break
            if i + 1 == len(argv):
                error = '--naics-prefix needs a value'
                break
            i += 1
            prefix = argv[i]
        elif arg.startswith('-') or path is not None:
            error = 'unexpected argument ' + show(arg)
            break
        else:
            path = arg
        i += 1
    if error is None and path is None:
        error = 'a CSV file is required'
    if error is None and prefix is not None and not re.fullmatch(NAICS_PREFIX, prefix):
        error = '--naics-prefix %s is not 2 to 6 digits' % show(prefix)
    if error is not None:
        stderr.write('error: %s\n%s\n' % (error, USAGE))
        return 2
    try:
        with opener(path) as stream:
            report = check_file(path, stream, prefix)
    except InputError as exc:
        stderr.write('%s: input error: %s\n' % (exc.file, exc.message))
        return 2
    except (OSError, ValueError):
        stderr.write('%s: input error: cannot read the file\n' % path)
        return 2
    stdout.write(json.dumps(to_json(path, prefix, report), indent=2) + '\n' if json_output else render(report))
    return 2 if report.header_error else 1 if report.has_error else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:], sys.stdout, sys.stderr)

from dataclasses import dataclass
from typing import Dict, List, Tuple

MAX_SHOWN = 10

@dataclass(frozen=True)
class Finding:
    file: str
    place: str
    check_id: str
    severity: str
    message: str

class Report:
    def __init__(self) -> None:
        self.findings: List[Finding] = []
        self.totals: Dict[Tuple[str, str], int] = {}
        self.shown: Dict[Tuple[str, str], int] = {}
        self.counts: Dict[str, int] = {'error': 0, 'warning': 0, 'info': 0}
        self.header_error = False

    def add(self, file: str, place: str, check_id: str, severity: str, message: str) -> None:
        key = (check_id, severity)
        self.counts[severity] += 1
        self.totals[key] = self.totals.get(key, 0) + 1
        if self.shown.get(key, 0) < MAX_SHOWN:
            self.findings.append(Finding(file, place, check_id, severity, message))
            self.shown[key] = self.shown.get(key, 0) + 1

    @property
    def has_error(self) -> bool:
        return self.counts['error'] > 0

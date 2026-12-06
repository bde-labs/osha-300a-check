import csv
import io
from typing import BinaryIO, Iterator, List, Tuple

class InputError(Exception):
    def __init__(self, file: str, message: str) -> None:
        super().__init__(message)
        self.file = file
        self.message = message

def read_rows(file: str, stream: BinaryIO) -> Tuple[List[str], Iterator[Tuple[int, List[str]]]]:
    try:
        text = io.TextIOWrapper(stream, encoding='utf-8-sig', errors='strict', newline='')
    except (OSError, ValueError):
        raise InputError(file, 'cannot read the file')
    def lines() -> Iterator[str]:
        while True:
            try:
                line = text.readline()
            except UnicodeDecodeError:
                raise InputError(file, 'the file is not UTF-8 text')
            except (OSError, ValueError):
                raise InputError(file, 'cannot read the file')
            if not line:
                return
            if '\x00' in line:
                raise InputError(file, 'the file contains a NUL character')
            yield line
    reader = csv.reader(lines(), strict=True)
    def next_row(number: int) -> List[str]:
        try:
            return next(reader)
        except csv.Error:
            raise InputError(file, 'the CSV text is malformed in row %s' % number)
    try:
        header = next_row(1)
    except StopIteration:
        raise InputError(file, 'the file is empty')
    def rows() -> Iterator[Tuple[int, List[str]]]:
        number = 2
        while True:
            try:
                row = next_row(number)
            except StopIteration:
                return
            yield number, row
            number += 1
    return header, rows()

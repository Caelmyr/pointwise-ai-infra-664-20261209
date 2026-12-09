"""Session-owned calibration archive."""
from dataclasses import dataclass
import re

from clockbar.certification import describe_trace, project_trace
from clockbar.certification.contracts import Certificate

MAX_RECORDS = 512
NAMES = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\Z')


class BookError(ValueError):
    """An archive operation did not identify an available record."""


def record_id(value):
    if not isinstance(value,str) or not NAMES.fullmatch(value):
        raise BookError('record id needs one to 64 ASCII letters, digits, underscores or hyphens')
    return value


@dataclass(frozen=True, slots=True)
class Entry:
    name: str
    certificate: Certificate

    def read(self):
        return {'id':self.name,**self.certificate.report()}

    def project(self,tick):
        return {'id':self.name,**self.certificate.project(tick).to_wire()}

    def project_trace(self,ticks):
        return {'id':self.name,**project_trace(self.certificate,ticks).to_wire()}

    def summarize_trace(self,ticks):
        return {'id':self.name,**describe_trace(self.certificate,ticks)}


class ClockBook:
    def __init__(self, capacity=MAX_RECORDS):
        self._records = {}
        self.capacity = capacity

    def available(self, name):
        if name in self._records:
            raise BookError('already calibrated')
        if len(self._records) >= self.capacity:
            raise BookError('calibration book is full')

    def save(self, name, certificate):
        self.available(name)
        self._records[name] = Entry(name, certificate)

    def find(self, name):
        try:
            return self._records[name]
        except KeyError:
            raise BookError('calibration not found') from None

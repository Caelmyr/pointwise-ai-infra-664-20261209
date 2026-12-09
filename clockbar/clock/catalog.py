"""Reusable calibration source rows from an instrument with several timebase ranges."""
from dataclasses import dataclass

from .contracts import Anchor, CalibrationRequest, ClockError, CodeRange, MAX_ANCHORS

MAX_CATALOGS = 16
MAX_STORED_ANCHORS = 2*MAX_ANCHORS


@dataclass(frozen=True,slots=True)
class AnchorCatalog:
    anchors: tuple[Anchor,...]
    maximum_tick: int

    @classmethod
    def decode(cls, raw):
        catalog = CalibrationRequest.decode({'codes':[1,1],'anchors':raw})
        peak = max((anchor.tick for anchor in catalog.anchors),default=0)
        return cls(catalog.anchors,peak)

    def settings(self, raw_codes, raw_probe):
        codes = CodeRange.decode(raw_codes)
        if self.maximum_tick > codes.maximum_tick:
            raise ClockError('catalog has a tick beyond this code range')
        if raw_probe is not None and (type(raw_probe) is not int or
                                      not 1 <= raw_probe <= codes.maximum_tick):
            raise ClockError('probe tick lies outside this code range')
        return CalibrationRequest(codes,self.anchors,raw_probe)


class CatalogShelf:
    def __init__(self,limit=MAX_CATALOGS,pool=MAX_STORED_ANCHORS):
        self._named = {}
        self._total = 0
        self.limit = limit
        self.pool = pool

    def install(self,name,catalog):
        if name in self._named:
            raise ClockError('anchor catalog already exists')
        if len(self._named) == self.limit:
            raise ClockError('anchor catalog count limit exceeded')
        new_total = self._total + len(catalog.anchors)
        if new_total > self.pool:
            raise ClockError('stored anchor capacity exceeded')
        self._named[name] = catalog
        self._total = new_total

    def find(self,name):
        try:
            return self._named[name]
        except KeyError:
            raise ClockError('anchor catalog not found') from None

    def remove(self,name):
        catalog = self.find(name)
        del self._named[name]
        self._total -= len(catalog.anchors)

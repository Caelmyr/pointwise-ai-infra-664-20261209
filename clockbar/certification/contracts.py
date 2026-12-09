"""Time projections and the recorded limits of the fitted calibration."""
from dataclasses import dataclass

from clockbar.clock.contracts import MAX_TIME


@dataclass(frozen=True, slots=True)
class Span:
    first: int
    last: int

    @classmethod
    def covering(cls, anchors):
        if not anchors:
            return None
        ticks = [anchor.tick for anchor in anchors]
        return cls(min(ticks),max(ticks))

    def contains(self, tick):
        return self.first <= tick <= self.last

    def to_wire(self):
        return [self.first,self.last]


@dataclass(frozen=True, slots=True)
class TimeProposal:
    tick: int
    time: int | None

    def to_wire(self):
        return {'tick':self.tick,'time':self.time}


@dataclass(frozen=True, slots=True)
class Certificate:
    code: int
    estimated_count: int
    certified: Span | None
    offered: Span | None

    @classmethod
    def from_fit(cls, fit):
        return cls(fit.code,len(fit.observed),Span.covering(fit.observed),Span.covering(fit.source))

    def report(self):
        return {'code':self.code,'anchors':self.estimated_count,
                'certified':self.certified.to_wire() if self.certified else None}

    def project(self, tick):
        if self.certified is None or not self.certified.contains(tick) or tick > MAX_TIME // self.code:
            return TimeProposal(tick,None)
        return TimeProposal(tick,tick * self.code)

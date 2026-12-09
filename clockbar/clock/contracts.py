"""Input types and physical limits of the calibration source."""
from dataclasses import dataclass

MAX_TIME = (1 << 63) - 1
MAX_ANCHORS = 65536
MAX_CODE = 65536


class ClockError(ValueError):
    """A proposed measurement cannot enter the instrument's clock domain."""


def integer(raw, start, end, label):
    if type(raw) is not int or not start <= raw <= end:
        raise ClockError(f'{label} must be an integer between {start} and {end}')
    return raw


def sequence(raw, limit, label):
    if not isinstance(raw,list) or len(raw) > limit:
        raise ClockError(f'{label} requires a list of up to {limit} entries')
    return raw


@dataclass(frozen=True, slots=True)
class CodeRange:
    first: int
    last: int

    @classmethod
    def decode(cls, raw):
        values = sequence(raw,2,'codes')
        if len(values) != 2:
            raise ClockError('codes require both endpoints')
        first = integer(values[0],1,MAX_CODE,'first code')
        return cls(first, integer(values[1],first,MAX_CODE,'last code'))

    @property
    def maximum_tick(self):
        return MAX_TIME // self.last


@dataclass(frozen=True, slots=True)
class Anchor:
    tick: int
    lower: int
    upper: int

    @classmethod
    def decode(cls, raw, codes):
        values = sequence(raw,3,'anchor')
        if len(values)!=3:
            raise ClockError('anchor requires tick and inclusive time limits')
        tick = integer(values[0],1,codes.maximum_tick,'anchor tick')
        lower = integer(values[1],0,MAX_TIME,'anchor lower time')
        upper = integer(values[2],lower,MAX_TIME,'anchor upper time')
        return cls(tick,lower,upper)


@dataclass(frozen=True, slots=True)
class CalibrationRequest:
    codes: CodeRange
    anchors: tuple[Anchor, ...]
    probe: int | None

    @classmethod
    def decode(cls, raw):
        codes = CodeRange.decode(raw.get('codes'))
        by_tick = {}
        for raw_anchor in sequence(raw.get('anchors'),MAX_ANCHORS,'anchors'):
            anchor = Anchor.decode(raw_anchor,codes)
            if anchor.tick in by_tick:
                raise ClockError('duplicate anchor tick')
            by_tick[anchor.tick] = anchor
        probe = raw.get('probe')
        if probe is not None:
            integer(probe,1,codes.maximum_tick,'probe tick')
        return cls(codes,tuple(by_tick.values()),probe)

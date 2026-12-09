"""Project one actual instrument sampling run using a saved certificate."""
from dataclasses import dataclass

from clockbar.clock.contracts import MAX_TIME, integer, sequence

MAX_PROJECTS = 16384


@dataclass(frozen=True,slots=True)
class TraceTicks:
    ordered: tuple[int,...]

    @classmethod
    def decode(cls,raw):
        values = sequence(raw,MAX_PROJECTS,'trace ticks')
        return cls(tuple(integer(value,1,MAX_TIME,'trace tick') for value in values))


@dataclass(frozen=True,slots=True)
class TraceProjection:
    ticks: TraceTicks
    times: tuple[int | None,...]

    def to_wire(self):
        trace = []
        first = None
        last = None
        count = 0
        for index,(tick,time) in enumerate(zip(self.ticks.ordered,self.times,strict=True)):
            trace.append([tick,time])
            if time is not None:
                if first is None:
                    first = index
                last = index
                count += 1
        return {'trace':trace,'projected':count,
                'first_available':first,'last_available':last}


    def segments(self):
        """Return contiguous covered runs in the order of the requested observations."""
        start = None
        for index, time in enumerate(self.times):
            if time is None and start is not None:
                yield TraceSegment(start,index,self.times[start],self.times[index-1])
                start = None
            elif time is not None and start is None:
                start = index
        if start is not None:
            yield TraceSegment(start,len(self.times),self.times[start],self.times[-1])


@dataclass(frozen=True, slots=True)
class TraceSegment:
    first: int
    stop: int
    first_time: int
    last_time: int

    def to_wire(self):
        return {'first_index':self.first,'stop_index':self.stop,
                'first_time':self.first_time,'last_time':self.last_time}


def describe_trace(certificate,ticks):
    trace = project_trace(certificate,ticks)
    return {'length':len(ticks.ordered),
            'segments':[segment.to_wire() for segment in trace.segments()]}


def project_trace(certificate,ticks):
    results = tuple(certificate.project(tick).time for tick in ticks.ordered)
    return TraceProjection(ticks,results)

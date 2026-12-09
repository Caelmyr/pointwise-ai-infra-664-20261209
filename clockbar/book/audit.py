"""Check a saved command transcript against the calibration certificates it contains."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from .checkpoint import Checkpoint, parse_span

from clockbar.clock.contracts import MAX_ANCHORS, MAX_CODE, MAX_TIME, integer


@dataclass(frozen=True, slots=True)
class Published:
    code: int
    count: int
    certified: object

    @classmethod
    def from_report(cls,raw):
        code = integer(raw.get('code'),1,MAX_CODE,'code')
        count = integer(raw.get('anchors'),0,MAX_ANCHORS,'anchors')
        span = parse_span(raw.get('certified'),'certified',MAX_TIME//code)
        if (span is None) != (count == 0):
            raise ValueError('support count disagrees with the certified span')
        if span and (count > span.last-span.first+1 or (count == 1 and span.first != span.last)):
            raise ValueError('support count disagrees with the certified span')
        return cls(code,count,span)

    def time(self,tick):
        return tick * self.code if self.certified is not None and self.certified.contains(tick) else None


def read_trace(raw, line):
    if not isinstance(raw,list):
        raise ValueError('invalid projection trace')
    result = []
    for pair in raw:
        if not isinstance(pair,list) or len(pair) != 2:
            raise ValueError('trace entry needs tick and time')
        value = integer(pair[0],1,MAX_TIME,'trace tick')
        moment = None if pair[1] is None else integer(pair[1],0,MAX_TIME,'trace time')
        result.append((line,value,moment))
    return result


class Transcript:
    def __init__(self):
        self.released = {}
        self.projections = []
        self.errors = []

    def record(self,line,reply):
        if not isinstance(reply,dict):
            raise ValueError('expected a JSON reply object')
        if 'id' not in reply:
            return
        name = reply['id']
        if not isinstance(name,str):
            raise ValueError('expected a calibration id')
        if 'certified' in reply or 'checkpoint' in reply:
            if 'checkpoint' in reply:
                cert = Checkpoint.decode(reply['checkpoint']).certificate
                info = Published(cert.code,cert.estimated_count,cert.certified)
            else:
                info = Published.from_report(reply)
            old = self.released.setdefault(name,info)
            if old != info:
                raise ValueError('calibration readback has changed')
        elif 'trace' in reply:
            self.projections.extend((name,*row) for row in read_trace(reply['trace'],line))
        elif 'tick' in reply:
            data = read_trace([[reply['tick'],reply.get('time')]],line)
            self.projections.append((name,*data[0]))

    def report(self):
        issues = list(self.errors)
        for name,line,tick,time in self.projections:
            known = self.released.get(name)
            if known is None:
                issues.append({'line':line,'id':name,'issue':'no calibration readback for this projection'})
            elif known.time(tick) != time:
                issues.append({'line':line,'id':name,'issue':'projection disagrees with certified interval'})
        return {'certificates':len(self.released),'projections':len(self.projections),'issues':issues}


def audit(source):
    log = Transcript()
    for line, raw in enumerate(source,1):
        if not raw.strip():
            continue
        try:
            log.record(line,json.loads(raw))
        except (ValueError,RecursionError) as failure:
            log.errors.append({'line':line,'issue':str(failure)})
    return log.report()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transcript',type=Path)
    args = parser.parse_args(argv)
    with args.transcript.open(encoding='utf-8') as source:
        result = audit(source)
    print(json.dumps(result,separators=(',',':')))
    return bool(result['issues'])


if __name__=='__main__':
    raise SystemExit(main())

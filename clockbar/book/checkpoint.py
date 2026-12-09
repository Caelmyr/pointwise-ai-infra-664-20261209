"""Portable representation of a published calibration for later sessions."""
from dataclasses import dataclass

from clockbar.certification.contracts import Certificate, Span
from clockbar.clock.contracts import MAX_ANCHORS, MAX_CODE, MAX_TIME, integer, sequence

SCHEMA = 1


def parse_span(value, label, maximum):
    if value is None:
        return None
    pair = sequence(value,2,label)
    if len(pair) != 2:
        raise ValueError(f'{label} must provide both limits')
    first = integer(pair[0],1,maximum,label)
    return Span(first,integer(pair[1],first,maximum,label))


def wire_span(value):
    return value.to_wire() if value else None


@dataclass(frozen=True, slots=True)
class Checkpoint:
    certificate: Certificate

    @classmethod
    def decode(cls, raw):
        if not isinstance(raw,dict) or type(raw.get('schema')) is not int or raw['schema'] != SCHEMA:
            raise ValueError('unsupported calibration checkpoint schema')
        code = integer(raw.get('code'),1,MAX_CODE,'checkpoint code')
        count = integer(raw.get('anchors'),0,MAX_ANCHORS,'checkpoint anchors')
        bound = MAX_TIME // code
        offered = parse_span(raw.get('offered'),'offered span',bound)
        certified = parse_span(raw.get('certified'),'certified span',bound)
        if bool(count) != (certified is not None):
            raise ValueError('checkpoint support count disagrees with certified span')
        if certified:
            if (offered is None or not offered.contains(certified.first) or
                    not offered.contains(certified.last)):
                raise ValueError('checkpoint certified span lies outside the input')
            if certified.last - certified.first + 1 < count:
                raise ValueError('checkpoint span is too short for its distinct anchors')
            if count == 1 and certified.first != certified.last:
                raise ValueError('one certified anchor requires a single tick')
        return cls(Certificate(code,count,certified,offered))

    def to_wire(self):
        certificate = self.certificate
        return {'schema':SCHEMA,'code':certificate.code,'anchors':certificate.estimated_count,
                'offered':wire_span(certificate.offered),'certified':wire_span(certificate.certified)}

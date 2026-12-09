"""Compute the shared code and retain the evidence for that actual fit."""
import ctypes as ct
from dataclasses import dataclass
from pathlib import Path

from .contracts import Anchor, CalibrationRequest


class NativeAnchor(ct.Structure):
    _fields_ = [('tick',ct.c_uint64),('lower',ct.c_uint64),('upper',ct.c_uint64)]


@dataclass(frozen=True, slots=True)
class Fit:
    code: int
    observed: tuple[Anchor, ...]
    source: tuple[Anchor, ...]


def accepts(anchor, code):
    return anchor.lower <= anchor.tick * code <= anchor.upper


class ClockFit:
    def __init__(self, library=None):
        destination = Path(library) if library else Path(__file__).with_name('kernel.so')
        native = ct.CDLL(str(destination.resolve()))
        self.choose = native.clock_choose
        self.choose.argtypes = (ct.POINTER(NativeAnchor),ct.c_size_t,ct.c_uint32,ct.c_uint32,
                                ct.c_uint64,ct.POINTER(ct.c_uint32))
        self.choose.restype = ct.c_int

    def fit(self, request: CalibrationRequest):
        raw = (NativeAnchor * len(request.anchors))()
        for index,anchor in enumerate(request.anchors):
            raw[index] = NativeAnchor(anchor.tick,anchor.lower,anchor.upper)
        winner = ct.c_uint32()
        count = self.choose(raw,len(raw),request.codes.first,request.codes.last,
                            request.probe or 0,ct.byref(winner))
        if count < 0:
            raise MemoryError('calibration kernel allocation failed')
        code = winner.value
        accepted = tuple(a for a in request.anchors if accepts(a,code))
        if count != len(accepted):
            raise RuntimeError('native fit and accepted anchors differ')
        return Fit(code,accepted,request.anchors)

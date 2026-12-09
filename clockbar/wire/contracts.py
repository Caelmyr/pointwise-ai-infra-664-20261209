"""Line protocol for a complete clock calibration session."""
from dataclasses import dataclass
import json

from clockbar.book import Checkpoint, record_id
from clockbar.certification import TraceTicks
from clockbar.clock import AnchorCatalog
from clockbar.clock.contracts import CalibrationRequest, MAX_TIME, integer

MAX_INPUT = 8*1024*1024
DRAIN_CHUNK = 65536


class WireError(ValueError):
    """The request does not match the public line protocol."""


@dataclass(frozen=True, slots=True)
class Calibrate:
    name: str
    settings: CalibrationRequest


@dataclass(frozen=True, slots=True)
class Read:
    name: str


@dataclass(frozen=True, slots=True)
class Project:
    name: str
    tick: int


@dataclass(frozen=True, slots=True)
class UseCatalog:
    name: str
    catalog: str
    codes: object
    probe: object


@dataclass(frozen=True, slots=True)
class LoadCatalog:
    name: str
    catalog: AnchorCatalog


@dataclass(frozen=True, slots=True)
class RemoveCatalog:
    name: str


@dataclass(frozen=True, slots=True)
class ProjectTrace:
    name: str
    ticks: TraceTicks
    summary: bool = False


@dataclass(frozen=True, slots=True)
class Export:
    name: str


@dataclass(frozen=True, slots=True)
class Restore:
    name: str
    checkpoint: Checkpoint


def reject_constants(value):
    raise WireError(f'invalid JSON number {value}')


def one_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise WireError(f'duplicate field {key}')
        result[key]=value
    return result


def parse(line):
    try:
        raw = json.loads(line.decode('utf-8'),object_pairs_hook=one_object,parse_constant=reject_constants)
    except WireError:
        raise
    except (ValueError,RecursionError) as failure:
        raise WireError('expected one UTF-8 JSON object') from failure
    if not isinstance(raw,dict):
        raise WireError('expected one UTF-8 JSON object')
    name = record_id(raw.get('id'))
    match raw.get('op'):
        case 'calibrate':
            if 'catalog' in raw:
                if 'anchors' in raw:
                    raise WireError('calibration needs exactly one anchor source')
                return UseCatalog(name,record_id(raw['catalog']),raw.get('codes'),raw.get('probe'))
            return Calibrate(name,CalibrationRequest.decode(raw))
        case 'load_catalog':
            return LoadCatalog(name,AnchorCatalog.decode(raw.get('anchors')))
        case 'remove_catalog':
            return RemoveCatalog(name)
        case 'project_trace' | 'trace_summary':
            return ProjectTrace(name,TraceTicks.decode(raw.get('ticks')),raw['op']=='trace_summary')
        case 'export':
            return Export(name)
        case 'restore':
            try:
                checkpoint = Checkpoint.decode(raw.get('checkpoint'))
            except ValueError as failure:
                raise WireError(str(failure)) from failure
            return Restore(name,checkpoint)
        case 'read':
            return Read(name)
        case 'project':
            return Project(name,integer(raw.get('tick'),1,MAX_TIME,'project tick'))
    raise WireError('unknown operation')


def incoming(stream):
    while frame := stream.readline(MAX_INPUT + 1):
        if len(frame) <= MAX_INPUT:
            if frame.strip():
                yield frame
            continue
        while frame and not frame.endswith(b'\n'):
            frame = stream.readline(DRAIN_CHUNK)
        yield None

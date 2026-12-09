"""Generate repeatable laboratory calibrations through the ordinary protocol."""
import argparse
import json
from pathlib import Path
from random import Random

from clockbar.clock.contracts import MAX_ANCHORS, MAX_CODE, MAX_TIME


def get_anchors(number,codes,rng):
    first_edge = max(2, codes//3)
    second_edge = max(first_edge,codes*3//4)
    for index in range(number):
        tick = (index+1) * 4093 + rng.randrange(4093)
        first = rng.randrange(1,first_edge+1)
        last = rng.randrange(second_edge,codes+1)
        lower = first * tick - rng.randrange(tick)
        upper = last * tick + rng.randrange(tick)
        yield [tick,lower,upper]


def sessions(count, codes, rounds, seed, catalog):
    rng = Random(seed)
    rows = list(get_anchors(count,codes,rng))
    if catalog:
        yield {'op':'load_catalog','id':'trace-clock','anchors':rows}
    for i in range(rounds):
        if i and not catalog:
            rows = list(get_anchors(count,codes,rng))
        name = f'cal-{i:03}'
        probe = rows[count//2][0] if count else 1
        source = {'catalog':'trace-clock'} if catalog else {'anchors':rows}
        range_request = {'op':'calibrate','id':name,'codes':[1,codes],'probe':probe,**source}
        yield range_request
        yield {'op':'read','id':name}
        yield {'op':'project','id':name,'tick':probe}
    if catalog:
        yield {'op':'remove_catalog','id':'trace-clock'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--anchors',type=int,default=MAX_ANCHORS)
    parser.add_argument('--codes',type=int,default=8192)
    parser.add_argument('--rounds',type=int,default=1)
    parser.add_argument('--seed',type=int,default=603565)
    parser.add_argument('--catalog',action='store_true')
    details = parser.parse_args(argv)
    if not 0 <= details.anchors <= MAX_ANCHORS:
        parser.error(f'anchors must be within 0..{MAX_ANCHORS}')
    if not 2 <= details.codes <= MAX_CODE:
        parser.error(f'codes must be within 2..{MAX_CODE}')
    if not 1 <= details.rounds <= 512:
        parser.error('rounds must be between 1 and 512')
    if (details.anchors+1)*4093*details.codes > MAX_TIME:
        parser.error('generated anchor times would exceed the supported clock domain')
    with details.path.open('w',encoding='utf-8',newline='\n') as file:
        for row in sessions(details.anchors,details.codes,details.rounds,details.seed,details.catalog):
            file.write(json.dumps(row,separators=(',',':'))+'\n')


if __name__=='__main__':
    main()

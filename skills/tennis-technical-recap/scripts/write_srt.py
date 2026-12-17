#!/usr/bin/env python3
"""Write an SRT from actual cue timestamps; refuses overlapping and out-of-range cues."""
import argparse,json
from pathlib import Path
from tennis_recap import clock,new_output

def stamp(t):
    n=round(t*1000); h,n=divmod(n,3600000);m,n=divmod(n,60000);s,n=divmod(n,1000)
    return f'{h:02d}:{m:02d}:{s:02d},{n:03d}'

def build(rows,d):
    result=[]; last=0
    for i,s in enumerate(rows,1):
        a,b=clock(s['in']),clock(s['out']);t=s['text'].strip()
        ai,bi=round(a*1000),round(b*1000)
        if not t or len(t.splitlines())>2 or '-->' in t or ai<last or bi<=ai or bi>round(d*1000):
            raise ValueError(f'invalid/overlapping subtitle #{i}')
        result.append(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n")
        last=bi
    if not result:raise ValueError('no actual cues')
    return '\n'.join(result)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out')
    p.add_argument('--seconds',type=clock,default=60)
    a=p.parse_args()
    try:
        text=build(json.loads(a.source.read_text(encoding='utf-8')),a.seconds)
        new_output(a.out).write_text(text,encoding='utf-8')
    except (ValueError,KeyError,TypeError,OSError) as e:p.exit(2,f'Error: {e}\n')

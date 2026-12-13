"""Replay two pinned adventure 1.7 prompt transcripts in a disposable process."""
import argparse
import contextlib
import csv
import doctest
import gc
import hashlib
import io
from pathlib import Path
import random
import sys
import time

import adventure

# Compile only the exact upstream test fixtures shipped in the pinned wheel.
ROUTES = {
    'long': (1, 'f6cd54db3feb562595f2ab7b6547ef96f0b372c348e468e4aa6e63f9fa4b286f', 698, 278),
    'perfect': (2, '763db8f7cbb86627f160fdc5ebae65ff26a853cc179368783a7210b1cc1340f5', 266, 350),
}
CHECKPOINT = {'import io', 'savefile = io.BytesIO()', 'save(savefile)',
              'savefile.seek(0)', 'adventure.resume(savefile)'}
CPU = time.process_time_ns

def route(name):
    seed, digest, _, _ = ROUTES[name]
    data = (Path(adventure.__file__).parent/'tests'/f'walkthrough{seed}.txt').read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected walkthrough. Install the pinned adventure 1.7 wheel.')
    examples = doctest.DocTestParser().get_examples(data.decode())
    return [(x.source, compile(x.source, '<cave>', 'single'), x.want) for x in examples]

def finish(name):
    g = adventure._game
    _, _, turns, score = ROUTES[name]
    if not (g.is_finished and g.turns == turns and g.compute_score() == (score,350)):
        raise AssertionError((name,g.turns,g.compute_score()))

def prompt(game):
    room = getattr(getattr(game,'loc',None),'n',0)
    return f'[turn {game.turns:03d} | room {room:03d}] >>> '

def validate(name, steps, show=False):
    """Check each expected response, separately from the timed runs."""
    ns = {}
    checker = doctest.OutputChecker()
    answers = []
    for i,(source,code,want) in enumerate(steps):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(code,ns)
        response = out.getvalue()
        if not checker.check_output(want,response,0):
            raise AssertionError((name,i,source,want,response))
        if show:
            print('>>> '+source+response,end='')
        answers.append(response)
    finish(name)
    return answers

def blocks(steps):
    """Separate checkpoint and diagnostic steps from interactive commands."""
    result = []
    for source,code,_ in steps[2:]:
        line = source.strip()
        kind = ('checkpoint' if line in CHECKPOINT else
                'diagnostic' if line=='adventure._game.clock1' else 'play')
        if not result or result[-1][0]!=kind:
            result.append((kind,[]))
        result[-1][1].append((source,code))
    return result

def run(name, steps, groups, mode, probe=False):
    ns = {}
    sink = io.BytesIO()
    out = io.TextIOWrapper(sink,encoding='utf-8',newline='',write_through=True)
    elapsed = dict.fromkeys(['play','checkpoint','diagnostic'],0)
    live = mode=='compile'
    status = mode=='status'
    with contextlib.redirect_stdout(out):
        for _,code,_ in steps[:2]:
            exec(code,ns)
        if probe:
            sys._str_life(True)
        for kind,group in groups:
            start = CPU()
            for source,code in group:
                out.write(prompt(adventure._game) if status else '>>> ')
                if live:
                    code = compile(source,'<cave>','single')
                exec(code,ns)
            elapsed[kind] += CPU()-start
        if probe:
            _,_,lost,_ = sys._str_life(False)
            if lost:
                raise RuntimeError('incomplete Unicode trace')
    finish(name)
    return elapsed,sink.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--route',choices=[*ROUTES,'both'],default='both')
    p.add_argument('--show',action='store_true',help='Display the validated game transcript')
    p.add_argument('--rounds',type=int,default=9)
    p.add_argument('--seed',type=int,default=1,help='shuffle order, not the game seed')
    args=p.parse_args()
    names=list(ROUTES) if args.route=='both' else [args.route]
    rng=random.Random(args.seed)
    jobs=[]
    for name in names:
        steps=route(name)
        responses=validate(name,steps,args.show)
        if args.show:
            continue
        groups=blocks(steps)
        expected=(''.join(responses[:2])+''.join('>>> '+s for s in responses[2:])).encode()
        for mode in ('cached','status','compile'):
            times,reference=run(name,steps,groups,mode)
            if mode!='status' and reference!=expected:
                raise AssertionError('prompt transcript mismatch')
            jobs.append((name,steps,groups,mode,reference))
    if args.show:return
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['route','mode','round','play_ns','checkpoint_ns','diagnostic_ns','output_bytes','sha256'])
    for i in range(args.rounds):
        rng.shuffle(jobs)
        for name,steps,groups,mode,reference in jobs:
            gc.collect()
            times,data=run(name,steps,groups,mode)
            if data!=reference:
                raise AssertionError('transcript changed')
            w.writerow([name,mode,i,*times.values(),len(data),hashlib.sha256(data).hexdigest()])
        sys.stdout.flush()

if __name__=='__main__':
    main()

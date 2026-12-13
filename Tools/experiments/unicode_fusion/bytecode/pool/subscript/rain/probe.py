"""Profile only the frozen 64-frame interval, excluding 32 warm-up frames."""
import csv
from collections import Counter
import cProfile
import hashlib
from pathlib import Path
import random
import signal
import sys

from terminaltexteffects.effects.effect_matrix import Matrix


def prepare():
    random.seed(42)
    effect = Matrix('WEAVE')
    config = effect.terminal_config
    config.canvas_width, config.canvas_height = 80, 24
    config.ignore_terminal_dimensions = True
    config.frame_rate = 0
    effect.effect_config.rain_time = 0
    frames = iter(effect)
    for _ in range(32):
        next(frames)
    return frames


def render(frames):
    return [next(frames).encode() for _ in range(64)]


def check(data):
    h = hashlib.sha256()
    for x in data:
        h.update(len(x).to_bytes(8, 'big'))
        h.update(x)
    if h.hexdigest() != '2adda4ea2e6faa4854bd2c2bc6131e94e00bfbc55b6d2617541fa8843d8de2a8':
        raise ValueError('changed transcript')


def name(code):
    if isinstance(code, str):
        return code
    return Path(code.co_filename).name + '/' + code.co_qualname


def main(mode, rounds):
    counts = Counter()
    def sample(signum, frame):
        counts[frame.f_code] += 1
    check(render(prepare()))
    out = csv.writer(sys.stdout, lineterminator='\n')
    if mode == 'calls':
        prof = cProfile.Profile()
        for _ in range(rounds):
            frames = prepare()
            prof.enable()
            data = render(frames)
            prof.disable()
            check(data)
        out.writerow(['function', 'calls_per_replay', 'self_pct', 'inclusive_pct'])
        stats = prof.getstats()
        total = sum(x.inlinetime for x in stats)
        for x in sorted(stats, key=lambda x: -x.inlinetime):
            out.writerow([name(x.code), x.callcount / rounds,
                          round(x.inlinetime*100/total, 3), round(x.totaltime*100/total, 3)])
    elif mode == 'sample':
        signal.signal(signal.SIGPROF, sample)
        for _ in range(rounds):
            frames = prepare()
            signal.setitimer(signal.ITIMER_PROF, 0.001, 0.001)
            try:
                data = render(frames)
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            check(data)
        out.writerow(['function', 'samples', 'pct'])
        for code, n in counts.most_common():
            out.writerow([name(code), n, round(n*100/sum(counts.values()), 2)])
    else:
        raise ValueError(mode)


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]))

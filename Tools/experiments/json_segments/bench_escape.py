"""Compare encoder extensions with alternating execution order."""
import argparse
import gc
import importlib.util
import json
import random
import statistics
import time


def payload(case, count=2048):
    if case == 'small':
        return ['line\n' + str(i) for i in range(16384)]
    if case == 'mixed':
        return ['a'*4096+'\n'] + [str(i).zfill(256) for i in range(32768)]
    if case == 'repeated':
        return ['a' * 4095 + '\n'] * count
    if case == "ascii":
        return payload("sparse", count)
    if case == "wide":
        return payload('sparse', count) + ['🐈']
    if case == "latin":
        return [str(i).zfill(8) + ("é"*63 + "\\n")*64 for i in range(count)]
    if case == "clean":
        return [str(i).zfill(4096) for i in range(count)]
    block = {'sparse': 'a'*4095+'\n', 'medium': ('a'*63+'\n')*64,
             'dense': 'a\n'*2048, 'unicode': ('猫🐈'+'a'*62)*64,
             'control': ('x'*63+'\x00')*64}[case]
    return [str(i).zfill(8) + block[8:] for i in range(count)]


def load(path):
    spec = importlib.util.spec_from_file_location('_json', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def encode(mod, data, ascii_only):
    quote = mod.encode_basestring_ascii if ascii_only else mod.encode_basestring
    return mod.make_encoder({}, None, quote, None, ': ', ', ', False, False, True)(data, 0)[0]


CASES = ['repeated', 'sparse', 'medium', 'dense', 'unicode', 'control',
         'wide', 'ascii', 'latin', 'clean', 'mixed', 'small']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('modules', nargs='+')
    parser.add_argument('--repeat', type=int, default=9)
    parser.add_argument('--cases', nargs='+', default=CASES)
    args = parser.parse_args()
    mods = {path: load(path) for path in args.modules}
    rng = random.Random(190)
    gc.disable()
    for case in args.cases:
        data = payload(case)
        ascii_only = case in ("unicode", "ascii")
        expected = json.dumps(data, ensure_ascii=ascii_only)
        length = len(expected)
        for mod in mods.values():
            assert encode(mod, data, ascii_only) == expected
        del expected
        samples = {path: [] for path in mods}
        order = list(mods)
        for _ in range(args.repeat):
            rng.shuffle(order)
            for path in order:
                start = time.perf_counter_ns()
                encode(mods[path], data, ascii_only)
                samples[path].append((time.perf_counter_ns() - start) / 1e6)
        print(json.dumps(dict(case=case, length=length, samples_ms=samples,
                              median_ms={k: statistics.median(v)
                                         for k, v in samples.items()})), flush=True)

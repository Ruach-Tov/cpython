"""Repeat the paired protocol with unchanged application source."""
import sys
import measure as m
import frontend


def cases():
    path = m.root/'examples.py'
    data = path.read_bytes()
    if sys.argv[-1] == 'shared':
        ns = frontend.load(data, str(path))
    else:
        ns = {}
        exec(compile(data, str(path), 'exec'), ns)
    names = dict(csv='csv_total', json='json_total', xml_attributes='attribute_total',
                 xml_children='child_total')
    for n, width in [(2048, 2), (256, 40)]:
        for source, text in m.inputs(n, width):
            fn = ns[names[source]]
            yield f'{source}_{n}x{width}', lambda fn=fn, text=text: fn(text)


if __name__ == '__main__':
    m.__file__ = __file__
    m.cases = cases
    if len(sys.argv) == 1:
        m.report()
    elif sys.argv[1] == 'worker':
        m.bench.cases = cases
        path = m.paths[sys.argv[2]]
        m.bench.root = path.parent
        m.bench.worker(path.name)
    else:
        m.run(int(sys.argv[1]))

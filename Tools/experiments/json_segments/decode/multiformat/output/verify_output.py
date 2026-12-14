import csv
import io
import json
import sys
import _json
from transduce import project

features = project(('id','text','id'), ('category','text','category'),
                   ('net','int','units*price-discount'), ('units','int','units'),
                   ('label','int','target'), ('net_copy','int','units*price-discount'),
                   where='active and not hold')


def check():
    jobs = {(s,d): features.bind(s,d) for s in ('csv','json') for d in ('csv','json')}
    total = 0
    for line in sys.stdin:
        s,d,doc,expected = json.loads(line)
        f = jobs[s,d]
        assert f.native(doc) == expected == f.reference(doc), (s,d,doc,f.native(doc),expected)
        total += 1
    assert total == 1600
    print(total, 'independent native comparisons passed')
    assert len(features.plan.roots) == 3
    for dst in ('json', 'csv'):
        for header in (True, False):
            for columns in [(('a,"\n', 'text', 'x'),), (('n','int','x'),),
                            (('a','text','x'), ('n','int','x+x'), ('b','text','x'))]:
                p = project(*columns)
                for src in ('csv','json'):
                    f = p.bind(src, dst, header=header)
                    for value in ['1', '-2', '3_000', '７', str(10**80)]:
                        doc = ('x\r\n'+value if src=='csv' else json.dumps([{'x':value}]))
                        assert f(doc) == f.reference(doc)
    for dst in ('csv', 'json'):
        p = project(('a','text','x'))
        f = p.bind('csv', dst, header=False)
        for source in ['x\r\n""\r\n','x,x\nold,new','x\na"b','x\n"a""b"','x\n"\r\n"',
                       'x\r1\r\r2', 'x\n"unterminated', 'x,y\n,1', 'x\n\x00']:
            assert f(source) == f.reference(source), source
        f = p.bind('json',dst,header=False)
        for doc in ['[{"x":0,"x":"ok"}]', '[{"x":"ok","x":null}]',
                    '[{"x":"\\u007f"}]', '[{"x":""}]', '[{"x":"a,b"}]',
                    json.dumps([{'x':s*9000} for s in ['"', '😊', 'a','\n','\ud800']])]:
            assert f(doc) == f.reference(doc)
        f = project(('x','text','x'), ('n','int','a*b'), where='ok').bind('json',dst)
        for doc in ['[{"ok":0,"a":2,"b":4,"x":"y","ok":1}]',
                    '[{"ok":1,"x":"abc","a":1,"b":2,"ok":0}]',
                    '[{"ok":1,"x":"abc","a":1,"b":2},{"ok":0}]']:
            assert f.native(doc) == f.reference(doc)
        for doc in ['[{"ok":0,"x":"\\q"}]', '[{"ok":1}]', '[{"ok":0}]oops']:
            try:
                f(doc)
            except (KeyError, json.JSONDecodeError):
                pass
            else:
                raise AssertionError(doc)
    f = project(('x','int','a+b'),aliases={'a':'first value'}).bind('csv','csv')
    assert f.native('first value,b\n3,4') == 'x\r\n7\r\n'
    old = csv.field_size_limit(3)
    try:
        try:
            f('first value,b\n3,4')
        except csv.Error:
            pass
        else:
            raise AssertionError('field limit')
    finally:
        csv.field_size_limit(old)
    for code in (b'', b'\x01', b'\x02\xff', b'\x03\xff', b'\x01\xff', b'\xff\x00'):
        try:
            _json._csv_output(p.plan.program, '', (), 100, (('', '', ''), (), code))
        except ValueError:
            continue
        raise AssertionError(code)
    print('quoting, fallbacks, headers, duplicates and invalid instructions passed')


if __name__ == '__main__':
    check()

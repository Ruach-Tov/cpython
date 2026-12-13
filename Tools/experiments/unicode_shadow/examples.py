"""Paired supplemental inputs, one warm-up then one measured call."""
import sys,os,gc,json,pprint,html
from pathlib import Path
out=Path('controls')
out.mkdir(exist_ok=True)
records=[{'id':i,'name':f'Heath & Quill {i}','title':'weather ☀','readings':[i/8,0.125]} for i in range(1000)]
words=['a concise string with a few ordinary words '+str(i)+'!' for i in range(1000)]
def measure(name,fn):
    fn()
    gc.collect()
    os.environ['STR_REPORT']=str(out/(name+'.trace'))
    probe=sys._str_life
    probe(True)
    fn()
    n,b,lost,rows=probe(False)
    assert not lost and sum(r[5] for r in rows)==n
def html_table():
    rows=[f"<tr><td>{r['id']}</td><td>{html.escape(r['name'])}</td></tr>" for r in records]
    return ('<table>'+''.join(rows)+'</table>').encode()
def pin():
    x='a'*int(1048576)
    hash(x)
    y=x[:10]
    del x
    return y.encode()
measure('slice_pin',pin)
measure('pprint_distinct',lambda:pprint.pformat(records).encode())
measure('html_table',html_table)
measure('fstrings',lambda:'\n'.join(f"{r['id']:06d} {r['name']} {r['title']}" for r in records).encode())
measure('json_bytes',lambda:[json.dumps(r).encode() for r in records])
measure('ndjson',lambda:'\n'.join(json.dumps(r) for r in records).encode())
measure('slice_join',lambda:'|'.join(w[2:-1] for w in words).encode())
measure('hash_join',lambda:'|'.join({w[2:-1]:i for i,w in enumerate(words)}).encode())


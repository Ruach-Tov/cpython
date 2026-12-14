import json,os,runpy
from pathlib import Path
original=runpy.run_path(str(Path(os.environ['FIELD'])/'cases.py'))['make']
def make(name):
    values={'integer':123456,'float':0.625,'boolean':True,'null':None,'big':10**100,
            'empty':{},'simple':{'a':1,'b':2,'c':'abc'}}
    if name in values:
        x=values[name]
        return lambda:json.dumps(x)
    if name=='mistune':
        import mistune
        render=mistune.create_markdown()
        doc='# Release notes\n\n'+('## Improvements\n\n- See [details](https://example.org/)\n- **Cost**: `a < b`\n\n'*8)
        return lambda:render(doc)
    if name=='prettytable':
        from prettytable import PrettyTable
        table=PrettyTable(['ID','Account','Active','Amount'])
        for i in range(24):
            table.add_row([100+i,'東京' if i%2 else 'Zürich',i%3!=0,i/8])
        return table.get_string
    if name=='jsonpickle':
        import jsonpickle
        rows=[dict(id=i, city='Zürich', count=i*10, score=i/8, flags=[True,None]) for i in range(32)]
        return lambda:jsonpickle.encode(rows,unpicklable=False)
    return original(name)

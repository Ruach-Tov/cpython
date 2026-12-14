"""One complete in-memory operation per call. No benchmarked package edits."""
def make(name):
    records=[dict(id=1000+i, name='Zürich', active=i%3!=0, tags=['a','b'], score=i/8)
             for i in range(32)]
    if name=='python_json_logger':
        import logging
        from pythonjsonlogger.json import JsonFormatter
        fmt=JsonFormatter('%(levelname)s %(name)s %(message)s')
        r=logging.LogRecord('service',20,'service.py',7,'order %s',(123,),None)
        r.order=records[3]
        return lambda:fmt.format(r)
    if name=='anytree':
        from anytree import Node
        from anytree.exporter import JsonExporter
        root=Node('accounts')
        for row in records:
            Node(parent=root,**row)
        return lambda:JsonExporter().export(root)
    if name=='starlette':
        from starlette.responses import JSONResponse
        return lambda:JSONResponse({'items':records,'next':None}).body
    if name=='click':
        import click
        cmd=click.Command('report',help='Generate a report.',params=[
            click.Option(['--column-%d'%i],help='Use this column in the final report.',default=i)
            for i in range(12)])
        return lambda:cmd.get_help(click.Context(cmd,info_name='report',terminal_width=80))
    if name=='markdown':
        from markdown import markdown
        doc='# Changelog\n\n'+('## Changes\n\n* **Fixed** [link](https://example.org)\n* Added `x < y`\n\n'*6)
        return lambda:markdown(doc)
    if name=='sqlparse':
        import sqlparse
        sql='select id, sum(amount) as sales from orders where status in (1,2) group by id order by sales desc;'
        return lambda:sqlparse.format(sql,reindent=True,keyword_case='upper')
    if name=='pycodestyle':
        import pycodestyle
        lines=['def f(x,y):\n','    return x+y  \n']
        def style():
            checker=pycodestyle.Checker(filename='example.py',lines=lines,reporter=pycodestyle.BaseReport)
            checker.check_all()
            return checker.report.get_statistics()
        return style
    if name=='tomli_w':
        import tomli_w
        return lambda:tomli_w.dumps({'accounts':records})
    if name=='packaging':
        from packaging.requirements import Requirement
        req='acme[cli,http]>=1.2.3,<4.0; python_version >= "3.11"'
        return lambda:str(Requirement(req))
    if name=='geojson':
        import geojson
        fc=geojson.FeatureCollection([geojson.Feature(geometry=geojson.Point((i/10,40.0)),properties=r)
                                      for i,r in enumerate(records)])
        return lambda:geojson.dumps(fc)
    if name=='jc':
        import jc
        df='Filesystem       1K-blocks     Used Available Use% Mounted on\n'+''.join(
            '/dev/sda%-2d           1000      300       700  30%% /vol/%d\n'%(i,i) for i in range(1,13))
        return lambda:jc.parse('df',df,quiet=True)
    if name=='pyflakes':
        from pyflakes.api import check
        from pyflakes.reporter import Reporter
        from io import StringIO
        def lint():
            buf=StringIO()
            check('import sys\ndef render(x):\n    return y + x\n','report.py',Reporter(buf,buf))
            return buf.getvalue()
        return lint
    if name=='svgwrite':
        import svgwrite
        def chart():
            doc=svgwrite.Drawing(size=(640,480),debug=False)
            for i in range(30):
                doc.add(doc.rect((i*20,400-i*8),(15,i*8),fill='#123456'))
            return doc.tostring()
        return chart
    if name=='jsonpatch':
        import jsonpatch
        dst=[dict(r,active=True) for r in records]
        return lambda:jsonpatch.make_patch(records,dst).to_string()
    if name=='humanize':
        import humanize
        return lambda:[humanize.naturalsize(12345*i) for i in range(1,32)]
    if name=='xmltodict':
        import xmltodict
        return lambda:xmltodict.unparse({'feed':{'entry':records}})
    if name=='jwt':
        import jwt
        return lambda:jwt.encode(records[5],b'test-only-key-for-local-benchmarks',algorithm='HS256')
    raise KeyError(name)

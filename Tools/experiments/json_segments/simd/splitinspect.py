"""Summarize generated code and GCC optimization reports after a clean build."""
from pathlib import Path
import csv,re,subprocess as sp,sys
def output(*cmd):
    return sp.check_output(cmd,text=True)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow('build file_bytes visit_expansions nested_plan_offset nested_plan_bytes leaf_bytes emit_bytes write_sites char_sites'.split())
for name,unit in [('realize','matchedrealize'),('firstvec','matchedfirstvec'),('split','splitcore'),
                  ('reverse','splitcore'),('budget','budget'),('forcewrite','forcewrite')]:
    lib=name+'.so'
    if unit.startswith('matched'):
        assert Path(lib).read_bytes()==Path(unit+'.so').read_bytes()
    inline=Path(unit+'.inline').read_text()
    # GCC appends to an existing log on recompilation.
    visits=inline.count('Inlined np_visit/')
    symbols={line.split()[-1]:line.split()[:2] for line in output('nm','-S',lib).splitlines()
             if len(line.split())==4}
    code=''.join(output('objdump','-d','--disassemble='+f,lib) for f in ('np_emit_leaf','np_emit'))
    w.writerow([name,Path(lib).stat().st_size,visits,hex(int(symbols['nested_plan'][0],16)),
                *[int(symbols[f][1],16) for f in ('nested_plan','np_emit_leaf','np_emit')],
                *[len(re.findall(r'call\s+\w+ <'+f+'>',code)) for f in ('PyUnicode_WRITE','np_char')]])

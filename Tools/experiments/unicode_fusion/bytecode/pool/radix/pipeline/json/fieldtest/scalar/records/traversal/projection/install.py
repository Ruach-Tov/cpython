from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
mark = 'static PyMethodDef speedups_methods[] = {'
assert s.count(mark) == 1
(p.parent / 'weave.h').write_bytes((Path(sys.argv[2]) / 'weave.h').read_bytes())
p.write_text(s.replace(mark, Path('project.h').read_text() + '\n' + mark +
    '\n    {"_weave_project", _PyCFunction_CAST(project_json), METH_FASTCALL, NULL},'))

"""Count attempted writev calls using a separate diagnostic build."""
import os, subprocess, sys, tempfile, shutil
from pathlib import Path
from streambench import cases
from check import load

with tempfile.TemporaryDirectory() as tmp:
    for name in ['bytesplan.c','streambuild.py','emit8.o','regpack.o',
                 'utf8leaf.h','vecrun.h','emitrun.h',*Path().glob('numeric*.h')]:
        shutil.copy(name,tmp)
    header = Path('streamvec.h').read_text()
    site = 'n=writev('
    assert header.count(site)==1
    Path(tmp,'streamvec.h').write_text(header.replace(site,'(void)write(2,".",1); '+site))
    subprocess.run([sys.executable,'streambuild.py'],cwd=tmp,check=True)
    m = load(os.path.relpath(tmp)+'/streamvec')
    fd = os.open(os.devnull,os.O_WRONLY)
    print('case,kib,calls')
    for key,n,x in cases():
        if n==1048576:
            for k in (4,64,256,1024):
                with tempfile.TemporaryFile() as log:
                    old = os.dup(2)
                    try:
                        os.dup2(log.fileno(),2)
                        assert m.try_stream(fd,x,k*1024)
                    finally:
                        os.dup2(old,2)
                        os.close(old)
                    log.seek(0)
                    marks = log.read()
                    assert marks and set(marks)=={46}
                    print(key,k,len(marks),sep=',')
    os.close(fd)

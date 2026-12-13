"""Opt-in import hook scoped to explicitly selected source directories."""
from importlib.machinery import PathFinder, SourceFileLoader
from importlib.util import cache_from_source, source_hash
from importlib import _bootstrap_external as ext
import os
import sys
from link import TAG, install

stats = {'compiled':0, 'cached':0}


class Loader(SourceFileLoader):
    def get_code(self,fullname):
        path = self.get_filename(fullname)
        data = self.get_data(path)
        digest = source_hash(data)
        cache = cache_from_source(path,optimization='weave1bo'+str(sys.flags.optimize))
        self.cache = cache
        try:
            blob = self.get_data(cache)
            details = dict(name=fullname,path=cache)
            if ext._classify_pyc(blob,fullname,details)!=3:
                raise ImportError
            ext._validate_hash_pyc(blob,digest,fullname,details)
            code = ext._compile_bytecode(memoryview(blob)[16:],fullname,cache,path)
        except (OSError, ImportError, EOFError, ValueError, TypeError):
            from analyze import lower
            code = lower(data,path,TAG)
            stats['compiled'] += 1
            if not sys.dont_write_bytecode:
                self.set_data(cache,ext._code_to_hash_pyc(code,digest,checked=True))
        else:
            stats['cached'] += 1
        return code

    def exec_module(self,module):
        code = self.get_code(module.__name__)
        module.__spec__.cached = self.cache
        install(code,vars(module))
        exec(code,vars(module))


class Finder:
    def __init__(self,*roots):
        self.roots = tuple(os.path.realpath(p)+os.sep for p in roots)

    def find_spec(self,fullname,path=None,target=None):
        spec = PathFinder.find_spec(fullname,path,target)
        if (spec and type(spec.loader) is SourceFileLoader and
                os.path.realpath(spec.origin).startswith(self.roots)):
            spec.loader = Loader(fullname,spec.origin)
        return spec


def enable(*roots):
    finder = Finder(*roots)
    sys.meta_path.insert(sys.meta_path.index(PathFinder),finder)
    return finder

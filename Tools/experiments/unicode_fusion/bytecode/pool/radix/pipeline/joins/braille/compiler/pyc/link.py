"""Runtime binding only. No reparsing or Python code generation here."""
import sys
import types
from _charplan import emit

TAG = 'weave.character.1'


def record(code):
    if code.co_consts:
        tail = code.co_consts[-1]
        if (type(tail) is tuple and len(tail)==2 and tail[0]==TAG and
                type(tail[1]) is tuple and tail[1]):
            return tail[1]
    return ()


class Miss(Exception):
    pass


def require(valid):
    if not valid:
        raise Miss


class Bind:
    def __init__(self):
        self.checks = []

    def simple(self, cls):
        require(type(cls) is type)
        attrs = vars(cls)
        def valid():
            return (cls.__bases__==(object,) and '__getattr__' not in attrs and
                    '__getattribute__' not in attrs)
        require(valid())
        self.checks.append(valid)
        return attrs

    def function(self, fn, role):
        require(type(fn) is types.FunctionType and not fn.__closure__)
        code, defaults = fn.__code__, fn.__defaults__
        desc = record(code)
        require(desc and desc[0]==role and not code.co_flags & (0x20|0x80|0x200))
        self.checks.append(lambda: fn.__code__ is code and fn.__defaults__ is defaults)
        return desc

    def global_value(self, fn, key, value):
        code = fn.__code__
        require(key not in code.co_varnames and key not in code.co_cellvars)
        scope, standard = fn.__globals__,fn.__builtins__
        def valid():
            return scope.get(key,standard.get(key)) is value
        require(valid())
        self.checks.append(valid)

    def field(self, attrs, key):
        if key in attrs:
            prop = attrs[key]
            require(type(prop) is property)
            _,slot = self.function(prop.fget,'get')
            self.checks.append(lambda: attrs.get(key) is prop)
        else:
            slot = key
        require(slot not in attrs)
        self.checks.append(lambda: slot not in attrs)
        return slot

    def link(self, site, receiver):
        owner = type(receiver)
        attrs = self.simple(owner)
        fn = attrs.get(site.code.co_name)
        _,grid,reverse,key = self.function(fn,'render')
        require(fn.__code__ is site.code and grid not in attrs)
        self.checks.append(lambda: attrs.get(site.code.co_name) is fn and grid not in attrs)
        self.global_value(fn,'map',map)
        self.global_value(fn,'str',str)
        if reverse:
            self.global_value(fn,'reversed',reversed)
        rows = getattr(receiver,grid,None)
        require(type(rows) is list and rows)
        row = rows[-1 if reverse else 0]
        require(type(row) is list and row)
        cell = type(row[0])
        fields = self.simple(cell)
        convert = fields.get('__str__')
        _,offset,base,marker,helper,named,kw = self.function(convert,'glyph')
        self.checks.append(lambda: fields.get('__str__') is convert)
        self.global_value(convert,'chr',chr)
        slots = [self.field(fields,offset)]
        if marker:
            slots.append(self.field(fields,marker))
        options = None
        if helper:
            target = convert.__globals__.get(helper)
            self.global_value(convert,helper,target)
            _,params,guards = self.function(target,'identity')
            passed = {k for k,_ in named}
            require(len(passed)==len(named) and passed==set(guards))
            allowed = tuple(k for k in params[1:] if k not in passed)
            ndefaults = len(target.__defaults__ or ())
            require(all(params.index(k)>=len(params)-ndefaults for k in allowed))
            slots.extend(self.field(fields,v) for _,v in named)
            if kw:
                slots.append(self.field(fields,kw))
                options = allowed
        require(len(slots)<=16)
        return owner,grid,(cell,tuple(slots),base,reverse,options),tuple(self.checks)


class Site:
    """One bounded monomorphic entry per recognized consumer."""
    def __init__(self,code):
        self.code = code
        self.bound = None
        self.wait = 1
        self.links = self.hits = self.misses = 0

    def __call__(self,receiver,sep):
        if sys.getprofile() is not None or sys.gettrace() is not None or type(sep) is not str:
            return None
        if self.bound is None:
            if self.wait:
                self.wait -= 1
                return None
            try:
                self.bound = Bind().link(self,receiver)
            except Miss:
                self.wait = 7
                return None
            self.links += 1
        owner,grid,plan,checks = self.bound
        if type(receiver) is owner:
            for valid in checks:
                if not valid():
                    break
            else:
                result = emit(plan,getattr(receiver,grid,None),sep)
                if result is not None:
                    if self.hits < 127:  # saturate within cached small integers
                        self.hits += 1
                    return result
        self.misses += 1
        self.bound = None
        return None


def install(code, namespace):
    # The module index references the same code objects used by MAKE_FUNCTION.
    for c in record(code):
        if type(c) is str and c in ('strip','lstrip','rstrip'):
            import _boundary
            namespace['_weave_length_'+c] = getattr(_boundary,c)
        elif type(c) is types.CodeType:
            desc = record(c)
            if desc and desc[0]=='render':
                namespace[desc[-1]] = Site(c)

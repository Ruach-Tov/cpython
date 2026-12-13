rules = ("&<>\"'", '"\\'+''.join(map(chr, range(32))), '\x1b', ',\r\n"',
         '\t', '%', '=', ':')
modes = ('repeat', 'alphabet', 'scan', 'copy', 'auto')


def reference(sep, fields, sets):
    s = sep.join(map(str,fields))
    return sum(1 << i for i,r in enumerate(sets) if not set(r).isdisjoint(s)),s



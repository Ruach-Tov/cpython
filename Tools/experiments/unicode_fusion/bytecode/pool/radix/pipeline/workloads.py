"""Fixed inputs for comparing the arithmetic milestone and direct rendering."""
N = 4096


def cases():
    colors = ['AA%02x' % (i % 256) for i in range(N)]
    packets = ['AA%06x' % (100000+i) for i in range(N)]
    fields = ['%05d%05d' % (10000+i, 20000+i) for i in range(N)]
    signs = ['%05d%05d' % (-1000-i, -300-i) for i in range(N)]
    stamps = ['%02d:%02d:%02d' % (i%24, i%60, i*7%60) for i in range(N)]

    def example():
        return [f"{int(s[2:4], 16) * 2 + 1:04d}" for s in colors]

    def large():
        return [f"{int(s[2:8], 16) * 2 + 1:08d}" for s in packets]

    def negative():
        return [f"{int(s[:5])*3 + int(s[5:]):08d}" for s in signs]

    def timecode():
        return [f"T+{int(s[:2])*3600 + int(s[3:5])*60 + int(s[6:8]):05d}s" for s in stamps]

    def two_fields():
        return [f"{int(s[:5])*3:06d}|{int(s[5:])+10:06X}" for s in fields]

    def wide():
        return [f"[{int(s[:5])*10_000_000_000_000_000:025d}]" for s in fields]

    def direct():
        return [f"ID={int(s[2:8], 16):06d}" for s in packets]

    def integer():
        return [int(s[2:8], 16)*2+1 for s in packets]

    def plain():
        return [f"{int(s[2:8], 16)*2+1}" for s in packets]

    def unsupported():
        return [f"{int(s[2:8], 16)*2+1:,d}" for s in packets]

    for fn in (example, large, negative, timecode, two_fields, wide, direct,
               integer, plain, unsupported):
        yield fn.__name__, fn

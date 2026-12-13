import official_dumps as b
import json
from binding import switch
before = [json.dumps(getattr(b, n)[0]) for n in b.CASES]
switch(True)
assert before == [json.dumps(getattr(b, n)[0]) for n in b.CASES]
b.main()

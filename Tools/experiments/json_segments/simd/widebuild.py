"""Unchanged synchronous writer with a larger allowed capacity."""
from pathlib import Path
Path('widevec.h').write_text(Path('streamvec.h').read_text().replace('1048576','5242880'))
exec(Path('streambuild.py').read_text().replace('streamvec','widevec'))

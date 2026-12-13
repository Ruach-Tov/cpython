export PROBE_LIBS="$PWD/deps:$PWD/packages:$(python3 -c 'import site;print(site.getsitepackages()[0])')"
python3 sweep.py "$@"

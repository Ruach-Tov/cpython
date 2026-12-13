set -eu
cc -O2 -shared -fPIC $(python3-config --includes) reader.c -o direct$(python3-config --extension-suffix)
cc -O2 -shared -fPIC $(python3-config --includes) -DPy_LIMITED_API=0x030A0000 reader.c -o stable.abi3.so
cc -O3 -shared -fPIC $(python3-config --includes) spans.c -o _spans$(python3-config --extension-suffix)
cc -O3 -Wall -shared -fPIC $(python3-config --includes) assembly.c -o _assembly$(python3-config --extension-suffix)

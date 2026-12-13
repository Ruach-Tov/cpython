set -eu
tree=$(dirname "$W")
cc -O2 -fPIC -shared -Wall -Werror -I"$tree" -I"$tree/Include" properties.c -o _properties.so

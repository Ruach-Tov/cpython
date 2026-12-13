set -eu
tree=$(dirname "$W")
cc -O2 -Wall -Werror -fPIC -shared -I"$tree" -I"$tree/Include" joins.c -o _weave_joins.so

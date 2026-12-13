set -eu
tree=$(dirname "$W")
cc -O2 -fPIC -Wall -Werror -shared -I"$tree" -I"$tree/Include" -I"$tree/Include/internal" plan.c -o _charplan.so

set -eu
tree=$(dirname "$W")
cp ../fused/_json.c scanner.c
patch -s scanner.c <keys.patch
id=0
for mode in predict few trie hash hybrid adaptive; do
    id=$((id+1))
    mkdir -p "$mode"
    cc -O2 -fPIC -Wall -Werror -shared -I"$tree" -I"$tree/Include" \
        -I"$tree/Include/internal" -I"$tree/Modules" -DKEY_MODE=$id \
        ${EXTRA_FLAGS:-} scanner.c -o "$mode/_json.so"
done

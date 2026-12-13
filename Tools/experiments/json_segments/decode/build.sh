set -eu
tree=$(dirname "$W")
for variant in base fused; do
    mkdir -p "$variant"
    cp "$tree/Modules/_json.c" "$variant/_json.c"
    if test "$variant" = fused; then
        patch -s "$variant/_json.c" <integer.patch
    fi
    cc -O2 -fPIC -Wall -Werror -shared -I"$tree" -I"$tree/Include" \
        -I"$tree/Include/internal" -I"$tree/Modules" \
        "$variant/_json.c" -o "$variant/_json.so"
done
cc -O2 -fPIC -Wall -Werror -shared -I"$tree" -I"$tree/Include" \
    ../../unicode_fusion/ensemble_alloc.c -o _requests.so

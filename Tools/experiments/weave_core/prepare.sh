# Reconstruct generated sources privately from the historical patch series.
cp "$tree/Modules/_json.c" "$dest/scanner.c"
cp "$m/../keys/keys.h" "$dest"
for step in integer keys/keys project/project reduce/reduce; do
    patch -s "$dest/scanner.c" <"$m/../$step.patch"
done
patch -s -d "$dest" -p1 <"$m/../infer/decision.patch"
patch -s "$dest/scanner.c" <"$m/json.patch"
cp "$m/unified/"{machine.h,unified.c,unified.py,csv_rows.h} "$dest"
patch -s -d "$dest" -p1 <"$m/unified/scanner.patch"
for step in conditional decision continuations; do
    patch -s -d "$dest" -p1 <"$m/$step/$step.patch"
done
cp "$dest/csv_rows.h" "$dest/csv_output.h"
patch -s -d "$dest" -p1 <"$m/output/output.patch"
cp "$dest/csv_output.h" "$dest/csv_matrix.h"
cp "$tree/Modules/_elementtree.c" "$dest/parser.c"
for step in depth attributes text names events; do
    sed -n '/^--- a\/parser.c/,/^--- a\/[^p]/{ /^--- a\/[^p]/!p; }' "$m/$step/$step.patch" |
        patch -s "$dest/parser.c"
done

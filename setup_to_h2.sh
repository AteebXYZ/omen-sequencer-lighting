#!/bin/bash
set -euo pipefail

input="$1"
output="$2"

if [[ -z "${output:-}" ]]; then
    echo "usage: $0 <input> <output.h>"
    exit 2
fi

rm -f "$output"
echo "const uint8_t mode[][64] = {" >> "$output"

tmp=$(mktemp)

while IFS= read -r line; do
    # Start new packet on "0000"
    if [[ "$line" =~ ^0000 ]]; then
        > "$tmp"
    fi

    echo "$line" >> "$tmp"

    # End packet on "0070"
    if [[ "$line" =~ ^0070 ]]; then
        # Convert hex dump to raw bytes
        xxd -r -p "$tmp" | xxd -u -c 16 | awk '{for(i=2;i<=NF;i++) printf "0x%s, ", $i; print ""}' >> "$output"
        echo "}," >> "$output"
    fi
done < "$input"

echo "};" >> "$output"
rm -f "$tmp"

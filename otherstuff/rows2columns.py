import json
import sys


def convert_keys_to_columns(input_file, output_file):
    with open(input_file, "r") as f:
        data = json.load(f)

    keys = data.get("keys", {})
    if not keys:
        print("No 'keys' field found in input JSON")
        return

    # columns[col] = list of (row, key_index)
    columns = {}

    for key_str, pos in keys.items():
        key_idx = int(key_str)
        col = pos["col"]
        row = pos["row"]

        if col not in columns:
            columns[col] = []

        columns[col].append((row, key_idx))

    max_col = max(columns.keys())

    out_columns = []
    for col in range(max_col + 1):
        if col not in columns:
            out_columns.append([])
            continue

        sorted_keys = sorted(columns[col], key=lambda x: x[0])  # sort by row
        out_columns.append([key_idx for row, key_idx in sorted_keys])

    out_data = {"columns": out_columns}

    with open(output_file, "w") as f:
        json.dump(out_data, f, indent=4)

    print(f"Saved converted output to {output_file}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python keys_to_columns.py <input.json> <output.json>")
        sys.exit(1)

    convert_keys_to_columns(sys.argv[1], sys.argv[2])

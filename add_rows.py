import hid
import json
import sys
import os

VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def send_matrix_test(device, active_index):
    """Lights up exactly one index in Red."""
    device.write([0x00] + HEADER0)

    packets = {0x05: [], 0x06: [], 0x07: []}
    for ch in [0x05, 0x06, 0x07]:
        for i in range(3):
            length = 0x3C if i < 2 else 0x18
            packets[ch].append([ch, i, length, 0x00] + [0x00] * 60)

    p_idx = active_index // 60
    b_idx = (active_index % 60) + 4
    packets[0x05][p_idx][b_idx] = 0xFF

    for ch in [0x05, 0x06, 0x07]:
        for p in packets[ch]:
            device.write([0x00] + p)


def add_rows(input_json):

    if not os.path.isfile(input_json):
        print(f"File {input_json} not found!")
        return

    with open(input_json, "r") as f:
        data = json.load(f)
    columns = data.get("columns", [])

    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        print("RGB Interface not found.")
        return
    dev = hid.device()
    dev.open_path(target["path"])

    coords = {}  # key_index -> {"col": x, "row": y}
    occupied_positions = {}  # (col,row) -> key_index

    print("\n--- Add Row Numbers to Keyboard Map ---")
    print("Instructions:")
    print(" - Enter the row number for the lit key")
    print(" - 's' to skip, 'b' to go back/undo last")
    print(" - Rows start from 0 (top row = 0)")

    history = []

    for col_idx, col in enumerate(columns):
        for key_idx in col:
            while True:
                send_matrix_test(dev, key_idx)
                inp = (
                    input(f"Key index {key_idx} (Column {col_idx}): Row #? ")
                    .strip()
                    .lower()
                )

                if inp == "s":
                    print(f"Skipped key {key_idx}")
                    break
                elif inp == "b":
                    if not history:
                        print("Nothing to undo")
                        continue
                    last_key = history.pop()
                    pos = (coords[last_key]["col"], coords[last_key]["row"])
                    occupied_positions.pop(pos, None)
                    coords.pop(last_key, None)
                    print(f"Undo last: Key {last_key}")
                    continue
                elif inp.isdigit():
                    row_num = int(inp)
                    pos = (col_idx, row_num)
                    if pos in occupied_positions:
                        print(
                            f"WARNING: Position col {col_idx} row {row_num} already occupied by key {occupied_positions[pos]}"
                        )
                        overwrite = input("Overwrite? (y/n): ").strip().lower()
                        if overwrite != "y":
                            continue
                        else:
                            prev_key = occupied_positions[pos]
                            coords.pop(prev_key, None)
                            history = [h for h in history if h != prev_key]

                    coords[key_idx] = {"col": col_idx, "row": row_num}
                    occupied_positions[pos] = key_idx
                    history.append(key_idx)
                    break
                else:
                    print("Invalid input. Enter row number, 's', or 'b'.")

    out_file = "keyboard_coords.json"
    with open(out_file, "w") as f:
        json.dump({"keys": coords}, f, indent=4)
    print(f"\nKeyboard coordinates saved to {out_file}")

    dev.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python add_rows.py <keyboard_map_refined.json>")
        sys.exit(1)
    add_rows(sys.argv[1])

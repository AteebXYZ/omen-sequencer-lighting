import hid
import json
import sys
import os

VID = 0x03F0
PID = 0x1F41


HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def build_matrix(red_indices=None, green_indices=None):
    """
    Build the full matrix update (header + RGB packets) in Python.
    Returns a list of packets to send.

    - green_indices = keys to light green
    - red_indices   = keys to light red (overrides green)
    """

    if red_indices is None:
        red_indices = []
    if green_indices is None:
        green_indices = []

    packets = []

    packets.append(HEADER0)

    buffers = {
        ch: [[ch, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60 for i in range(3)]
        for ch in (0x05, 0x06, 0x07)
    }

    for idx in green_indices:
        p = idx // 60
        b = (idx % 60) + 4
        if p in (0, 1, 2):
            buffers[0x06][p][b] = 0xFF

    for idx in red_indices:
        p = idx // 60
        b = (idx % 60) + 4
        if p in (0, 1, 2):
            buffers[0x05][p][b] = 0xFF
            buffers[0x06][p][b] = 0x00
            buffers[0x07][p][b] = 0x00

    for ch in (0x05, 0x06, 0x07):
        packets.extend(buffers[ch])

    return packets


def send_packets(device, packets):
    """Send the matrix packets to the keyboard (single logical update)."""
    for pkt in packets:
        device.write(pkt)


def add_rows(input_json):
    if not os.path.isfile(input_json):
        print(f"File {input_json} not found!")
        return

    with open(input_json, "r") as f:
        data = json.load(f)

    columns = data.get("columns", [])

    ordered_keys = []
    for col in columns:
        for k in col:
            ordered_keys.append(k)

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

    print("\n--- Add Column/Row to Keyboard Map ---")
    print("Instructions:")
    print(" - Enter: <col> <row> (space-separated) to assign key")
    print(" - 's' to skip current key")
    print(" - 'b' to undo last assignment and re-prompt that key")
    print(" - Rows and columns start from 0")
    print(" - Green lights = ALL previously assigned keys")
    print(" - Red light = current key")
    print()

    history = []
    seq_idx = 0

    while seq_idx < len(ordered_keys):
        key_idx = ordered_keys[seq_idx]

        old_keys = list(coords.keys())
        packets = build_matrix(red_indices=[key_idx], green_indices=old_keys)
        send_packets(dev, packets)

        user_input = (
            input(
                f"Key #{seq_idx} (device index {key_idx}): <col> <row> (s skip, b undo) "
            )
            .strip()
            .lower()
        )

        if user_input == "s":
            print(f"Skipped key {key_idx}")
            seq_idx += 1
            continue

        if user_input == "b":
            if not history:
                print("Nothing to undo")
                continue

            last_key = history.pop()

            pos = (coords[last_key]["col"], coords[last_key]["row"])
            occupied_positions.pop(pos, None)
            coords.pop(last_key, None)

            print(f"Undo last: Key {last_key}")

            seq_idx = ordered_keys.index(last_key)
            continue

        parts = user_input.split()
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            print("Invalid input. Enter '<col> <row>', 's', or 'b'.")
            continue

        col_num = int(parts[0])
        row_num = int(parts[1])
        pos = (col_num, row_num)

        if pos in occupied_positions:
            existing_key = occupied_positions[pos]
            print(
                f"WARNING: Position col {col_num} row {row_num} already occupied by key {existing_key}"
            )
            overwrite = input("Overwrite? (y/n): ").strip().lower()

            if overwrite != "y":
                print("Not overwriting.")
                continue

            coords.pop(existing_key, None)
            history = [h for h in history if h != existing_key]

        coords[key_idx] = {"col": col_num, "row": row_num}
        occupied_positions[pos] = key_idx
        history.append(key_idx)

        seq_idx += 1

    out_file = "keyboard_coords.json"
    with open(out_file, "w") as f:
        json.dump({"keys": coords}, f, indent=4)

    print(f"\nKeyboard coordinates saved to {out_file}")

    packets = build_matrix()
    send_packets(dev, packets)

    dev.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python add_rows.py <keyboard_map_refined.json>")
        sys.exit(1)

    add_rows(sys.argv[1])

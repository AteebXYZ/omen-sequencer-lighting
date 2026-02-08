import hid
import json
import time
import sys
import os

VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def send_keys(device, key_indices):
    """Lights up the keys in white (255,255,255)"""
    device.write([0x00] + HEADER0)
    packets = {0x05: [], 0x06: [], 0x07: []}

    for ch in [0x05, 0x06, 0x07]:
        for i in range(3):
            length = 0x3C if i < 2 else 0x18
            packets[ch].append([ch, i, length, 0x00] + [0x00] * 60)

    for idx in key_indices:
        p_idx = idx // 60
        b_idx = (idx % 60) + 4
        packets[0x05][p_idx][b_idx] = 0xFF  # R
        packets[0x06][p_idx][b_idx] = 0xFF  # G
        packets[0x07][p_idx][b_idx] = 0xFF  # B

    for ch in [0x05, 0x06, 0x07]:
        for p in packets[ch]:
            device.write([0x00] + p)


def show_columns(coord_file):
    if not os.path.isfile(coord_file):
        print(f"File {coord_file} not found!")
        return

    with open(coord_file, "r") as f:
        data = json.load(f)
    keys = data.get("keys", {})

    if not keys:
        print("No keys found in JSON!")
        return

    columns = {}
    for idx, pos in keys.items():
        col = pos["col"]
        row = pos["row"]
        columns.setdefault(col, []).append((row, int(idx)))

    for col in columns:
        columns[col].sort(key=lambda x: x[0])

    sorted_cols = [columns[c] for c in sorted(columns.keys())]

    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        print("RGB Interface not found.")
        return

    dev = hid.device()
    dev.open_path(target["path"])

    lit_keys = []
    try:
        for col_keys in sorted_cols:
            for row, idx in col_keys:
                lit_keys.append(idx)
                send_keys(dev, lit_keys)
                time.sleep(0.1)  # pause so you can see each key
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        dev.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python show_columns.py <keyboard_coords.json>")
        sys.exit(1)
    show_columns(sys.argv[1])

import hid
import json
import os

VID = 0x03F0
PID = 0x1F41

# Updated Header from your request
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def send_matrix_test(device, active_index):
    """Lights up exactly one index in the matrix in Red."""
    device.write([0x00] + HEADER0)

    # Prepare RGB packets
    packets = {0x05: [], 0x06: [], 0x07: []}
    for ch in [0x05, 0x06, 0x07]:
        for i in range(3):
            length = 0x3C if i < 2 else 0x18
            packets[ch].append([ch, i, length, 0x00] + [0x00] * 60)

    # Light up the specific index in Red
    p_idx = active_index // 60
    b_idx = (active_index % 60) + 4
    packets[0x05][p_idx][b_idx] = 0xFF

    for ch in [0x05, 0x06, 0x07]:
        for p in packets[ch]:
            device.write([0x00] + p)


def calibrate():
    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        print("RGB Interface not found.")
        return

    dev = hid.device()
    dev.open_path(target["path"])

    # We use a dictionary to store columns so we can add to them out of order
    # Key: Column Index (0, 1, 2...), Value: List of Matrix Indices
    columns_dict = {}
    dead_indices = []

    print("--- Advanced Keyboard Mapper ---")
    print("Commands:")
    print("  [Number] : Assign current key to that Column (e.g., '0' for far left)")
    print("  'n'      : Mark as Dead/Gap")
    print("  'back'   : Repeat the previous index")
    print("  'q'      : Quit and Save")

    i = 0
    while i < 142:
        send_matrix_test(dev, i)

        val = input(f"Index {i} is lit. Column # or 'n': ").lower()

        if val == "q":
            break
        elif val == "back":
            i = max(0, i - 1)
            continue
        elif val == "n":
            dead_indices.append(i)
        elif val.isdigit():
            col_num = int(val)
            if col_num not in columns_dict:
                columns_dict[col_num] = []
            columns_dict[col_num].append(i)
            print(f"Index {i} added to Column {col_num}")
        else:
            print("Invalid input. Use a number, 'n', or 'q'.")
            continue

        i += 1

    # Convert dictionary to a sorted list of lists for the final map
    sorted_cols = [columns_dict[k] for k in sorted(columns_dict.keys())]

    config = {"columns": sorted_cols, "dead_zones": dead_indices}

    with open("keyboard_map.json", "w") as f:
        json.dump(config, f, indent=4)

    print("\nMapping Saved! You can now animate column by column.")
    dev.close()


if __name__ == "__main__":
    calibrate()

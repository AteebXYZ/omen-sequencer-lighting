import hid
import json

VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def send_multi_key_test(device, indices_to_light):
    """Lights up a list of indices in Red."""
    device.write([0x00] + HEADER0)
    packets = {0x05: [], 0x06: [], 0x07: []}
    for ch in [0x05, 0x06, 0x07]:
        for i in range(3):
            length = 0x3C if i < 2 else 0x18
            packets[ch].append([ch, i, length, 0x00] + [0x00] * 60)

    for idx in indices_to_light:
        if idx is None:
            continue
        p_idx = idx // 60
        b_idx = (idx % 60) + 4
        packets[0x05][p_idx][b_idx] = 0xFF

    for ch in [0x05, 0x06, 0x07]:
        for p in packets[ch]:
            device.write([0x00] + p)


def refine_map():
    try:
        with open("keyboard_map.json", "r") as f:
            data = json.load(f)
            columns = data["columns"]
    except FileNotFoundError:
        print("Error: keyboard_map.json not found!")
        return

    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        return
    dev = hid.device()
    dev.open_path(target["path"])

    refined_columns = []

    for col_idx, current_col in enumerate(columns):
        while True:
            print(f"\n--- Testing Column {col_idx} ---")
            send_multi_key_test(dev, current_col)

            choice = input("Is this column perfect? (y/n): ").lower()
            if choice == "y":
                refined_columns.append(current_col)
                break

            print("\nWhat is wrong with this column?")
            print(" [a] Add a missing key")
            print(" [d] Delete an extra key")
            print(" [s] Substitute/Replace a bad key")
            mode = input("Select action (a/d/s): ").lower()

            new_col = list(current_col)

            if mode == "a":
                print("Scanning matrix for a missing key...")
                for scan_idx in range(142):
                    send_multi_key_test(dev, new_col + [scan_idx])
                    resp = input(
                        f"Does adding index {scan_idx} look correct? (y/n/skip): "
                    ).lower()
                    if resp == "y":
                        new_col.append(scan_idx)
                        break
                    elif resp == "skip":
                        continue

            elif mode == "d":
                for k in list(new_col):
                    send_multi_key_test(dev, [k])
                    is_this_it = input(f"Delete index {k}? (y/n): ").lower()
                    if is_this_it == "y":
                        new_col.remove(k)
                        print(f"Index {k} removed.")
                        break

            elif mode == "s":
                for k in list(new_col):
                    send_multi_key_test(dev, [k])
                    is_bad = input(f"Is index {k} the bad key? (y/n): ").lower()
                    if is_bad == "y":
                        new_col.remove(k)
                        print(f"Scanning for replacement for {k}...")
                        for scan_idx in range(142):
                            send_multi_key_test(dev, new_col + [scan_idx])
                            resp = input(
                                f"Does index {scan_idx} fit? (y/n/skip): "
                            ).lower()
                            if resp == "y":
                                new_col.append(scan_idx)
                                break
                        break

            current_col = sorted(list(set(new_col)))
            # The loop continues so you can see the results of your change

    # Save to refined file
    with open("keyboard_map_refined.json", "w") as f:
        json.dump({"columns": refined_columns}, f, indent=4)

    print("\nRefined map saved to keyboard_map_refined.json!")
    dev.close()


if __name__ == "__main__":
    refine_map()

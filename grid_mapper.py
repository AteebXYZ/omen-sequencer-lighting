import hid
import json
import sys

VID = 0x03F0
PID = 0x1F41

HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58

TOTAL_KEYS = 142


def open_rgb_interface():
    target = next(
        (d for d in hid.enumerate(VID, PID) if d.get("interface_number") == 2), None
    )
    if not target:
        raise RuntimeError("RGB Interface not found (interface_number == 2)")

    dev = hid.device()
    dev.open_path(target["path"])
    return dev


def send_matrix_test(device, active_index):
    """Lights up exactly one index in the matrix in Red."""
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


def ensure_grid_size(grid, row, col):
    """Expand grid to fit [row][col]."""
    while len(grid) <= row:
        grid.append([])

    for r in range(len(grid)):
        while len(grid[r]) <= col:
            grid[r].append(None)


def print_grid(grid):
    print("\n--- Current Grid Layout ---")
    for r, row in enumerate(grid):
        line = []
        for c, v in enumerate(row):
            if v is None:
                line.append(" . ")
            else:
                line.append(f"{v:03d}")
        print(f"Row {r:02d}: " + " ".join(line))
    print("---------------------------\n")


def main():
    if len(sys.argv) != 2:
        print("Usage: python grid_mapper.py <output.json>")
        print("Example: python grid_mapper.py keyboard_grid.json")
        return

    output_file = sys.argv[1]

    dev = open_rgb_interface()

    grid = []
    placed = {}  # index -> (row, col)
    skipped = []

    print("=== 2D Grid Keyboard Mapper ===")
    print("This will create a real keyboard layout grid.")
    print()
    print("Commands:")
    print("  row col   -> place lit index into that grid position")
    print("  skip      -> mark this index as unused/dead")
    print("  back      -> go back one index")
    print("  show      -> print current grid")
    print("  q         -> quit + save")
    print()
    print("Example input: 3 10")
    print()

    i = 0
    while i < TOTAL_KEYS:
        send_matrix_test(dev, i)

        print(f"Index {i} is lit.")
        cmd = input("Enter row col / skip / back / show / q: ").strip().lower()

        if cmd == "q":
            break

        if cmd == "show":
            print_grid(grid)
            continue

        if cmd == "back":
            i = max(0, i - 1)

            # remove previous placement if it existed
            if i in placed:
                row, col = placed[i]
                if row < len(grid) and col < len(grid[row]):
                    grid[row][col] = None
                del placed[i]

            if i in skipped:
                skipped.remove(i)

            continue

        if cmd == "skip":
            skipped.append(i)
            i += 1
            continue

        parts = cmd.split()
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            print("Invalid input. Use: row col OR skip/back/show/q")
            continue

        row = int(parts[0])
        col = int(parts[1])

        if i in placed:
            print("This index is already placed somehow, skipping.")
            i += 1
            continue

        ensure_grid_size(grid, row, col)

        if grid[row][col] is not None:
            print(f"WARNING: That grid cell already contains index {grid[row][col]}")
            overwrite = input("Overwrite? (y/n): ").strip().lower()
            if overwrite != "y":
                continue

        grid[row][col] = i
        placed[i] = (row, col)

        i += 1

    dev.close()

    for r in range(len(grid)):
        while grid[r] and grid[r][-1] is None:
            grid[r].pop()

    # clean trailing empty rows
    while grid and len(grid[-1]) == 0:
        grid.pop()

    out = {"grid": grid, "skipped": skipped, "total_indices": TOTAL_KEYS}

    with open(output_file, "w") as f:
        json.dump(out, f, indent=4)

    print(f"\nSaved grid map to: {output_file}")
    print(f"Placed keys: {len(placed)}")
    print(f"Skipped keys: {len(skipped)}")


if __name__ == "__main__":
    main()

import hid
import json
import time
import colorsys

VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def run_rainbow_wave(speed=0.1, spread=0.1):
    try:
        with open("keyboard_map_refined.json", "r") as f:
            data = json.load(f)
            columns = data["columns"]
    except FileNotFoundError:
        print("Refined map not found!")
        return

    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        return
    dev = hid.device()
    dev.open_path(target["path"])

    num_cols = len(columns)
    offset = 0.0  # This shifts the rainbow over time

    print("Rainbow Wave active! Press Ctrl+C to stop.")

    try:
        while True:
            # 1. Initialize frame
            dev.write([0x00] + HEADER0)

            # 2. Build empty RGB buffers
            rgb_buffers = {
                0x05: [
                    [0x05, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60
                    for i in range(3)
                ],
                0x06: [
                    [0x06, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60
                    for i in range(3)
                ],
                0x07: [
                    [0x07, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60
                    for i in range(3)
                ],
            }

            # 3. Calculate color for each column
            for col_idx, key_indices in enumerate(columns):
                # Calculate Hue (0.0 to 1.0) based on position and time offset
                # Spread determines how many colors are on screen at once
                hue = (offset + (col_idx * spread)) % 1.0

                # Convert Hue to RGB (Saturation and Value are at 100%)
                r_f, g_f, b_f = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                r, g, b = int(r_f * 255), int(g_f * 255), int(b_f * 255)

                for matrix_idx in key_indices:
                    p_idx = matrix_idx // 60
                    b_idx = (matrix_idx % 60) + 4
                    rgb_buffers[0x05][p_idx][b_idx] = r
                    rgb_buffers[0x06][p_idx][b_idx] = g
                    rgb_buffers[0x07][p_idx][b_idx] = b

            # 4. Send the frame
            for ch in [0x05, 0x06, 0x07]:
                for packet in rgb_buffers[ch]:
                    dev.write([0x00] + packet)

            # 5. Update offset for movement and small delay for smoothness
            offset += speed
            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\nWave stopped.")
    finally:
        dev.close()


if __name__ == "__main__":
    # speed: how fast the rainbow moves (0.01 to 0.1)
    # spread: how stretched the rainbow is (0.05 = wide, 0.2 = compressed)
    run_rainbow_wave(speed=-0.02, spread=0.08)

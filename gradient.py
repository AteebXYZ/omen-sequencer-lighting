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

            dev.write([0x00] + HEADER0)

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

            for col_idx, key_indices in enumerate(columns):

                hue = (offset + (col_idx * spread)) % 1.0

                r_f, g_f, b_f = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                r, g, b = int(r_f * 255), int(g_f * 255), int(b_f * 255)

                for matrix_idx in key_indices:
                    p_idx = matrix_idx // 60
                    b_idx = (matrix_idx % 60) + 4
                    rgb_buffers[0x05][p_idx][b_idx] = r
                    rgb_buffers[0x06][p_idx][b_idx] = g
                    rgb_buffers[0x07][p_idx][b_idx] = b

            for ch in [0x05, 0x06, 0x07]:
                for packet in rgb_buffers[ch]:
                    dev.write([0x00] + packet)

            offset += speed
            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\nWave stopped.")
    finally:
        dev.close()


if __name__ == "__main__":
    run_rainbow_wave(speed=-0.02, spread=0.08)

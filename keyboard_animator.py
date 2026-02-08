import hid
import json
import time
import colorsys
import argparse
import sys

# Constants
VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


class OmenController:
    def __init__(self, interface_num, map_file="keyboard_map_refined.json"):
        self.interface_num = interface_num
        self.device = self._open_interface()
        self.columns = self._load_map(map_file)

    def _open_interface(self):
        target = next(
            (
                d
                for d in hid.enumerate(VID, PID)
                if d["interface_number"] == self.interface_num
            ),
            None,
        )
        if not target:
            print(f"Error: Interface {self.interface_num} not found.")
            sys.exit(1)
        dev = hid.device()
        dev.open_path(target["path"])
        return dev

    def _load_map(self, map_file):
        try:
            with open(map_file, "r") as f:
                return json.load(f)["columns"]
        except Exception as e:
            print(f"Error loading map: {e}")
            sys.exit(1)

    def _send_frame(self, rgb_data):
        """Expects rgb_data as {0x05: [r_packets], 0x06: [g_packets], 0x07: [b_packets]}"""
        self.device.write([0x00] + HEADER0)
        for ch in [0x05, 0x06, 0x07]:
            for packet in rgb_data[ch]:
                self.device.write([0x00] + packet)

    def _create_empty_buffers(self):
        return {
            ch: [
                [ch, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60 for i in range(3)
            ]
            for ch in [0x05, 0x06, 0x07]
        }

    # --- ANIMATION MODES ---

    def mode_static(self, color):
        """Sets the entire keyboard to one solid RGB color."""
        buffers = self._create_empty_buffers()
        r, g, b = color
        for col in self.columns:
            for idx in col:
                p_idx, b_idx = idx // 60, (idx % 60) + 4
                buffers[0x05][p_idx][b_idx] = r
                buffers[0x06][p_idx][b_idx] = g
                buffers[0x07][p_idx][b_idx] = b
        self._send_frame(buffers)

    def mode_rainbow(self, speed=0.02, spread=0.08):
        """Continuous Rainbow Wave."""
        offset = 0.0
        while True:
            buffers = self._create_empty_buffers()
            for col_idx, key_indices in enumerate(self.columns):
                hue = (offset + (col_idx * spread)) % 1.0
                r_f, g_f, b_f = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                for idx in key_indices:
                    p_idx, b_idx = idx // 60, (idx % 60) + 4
                    buffers[0x05][p_idx][b_idx] = int(r_f * 255)
                    buffers[0x06][p_idx][b_idx] = int(g_f * 255)
                    buffers[0x07][p_idx][b_idx] = int(b_f * 255)
            self._send_frame(buffers)
            offset += speed
            time.sleep(0.01)

    def mode_scan(self, color, speed=0.05):
        """A single color scanning line moving left to right."""
        r, g, b = color
        while True:
            for col in self.columns:
                buffers = self._create_empty_buffers()
                for idx in col:
                    p_idx, b_idx = idx // 60, (idx % 60) + 4
                    buffers[0x05][p_idx][b_idx] = r
                    buffers[0x06][p_idx][b_idx] = g
                    buffers[0x07][p_idx][b_idx] = b
                self._send_frame(buffers)
                time.sleep(speed)


def parse_color(c_str):
    if c_str.lower() == "rainbow":
        return "rainbow"
    try:
        return tuple(map(int, c_str.strip("()").split(",")))
    except:
        raise argparse.ArgumentTypeError("Color must be 'rainbow' or 'R,G,B'")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HP Omen RGB Modular Controller")
    parser.add_argument(
        "--interface", type=int, required=True, help="Interface number (usually 4)"
    )
    parser.add_argument(
        "--mode", type=str, choices=["static", "scan", "rainbow"], required=True
    )
    parser.add_argument(
        "--color", type=parse_color, required=True, help="R,G,B or 'rainbow'"
    )

    args = parser.parse_args()
    omen = OmenController(args.interface)

    try:
        if args.mode == "static":
            omen.mode_static(args.color)
        elif args.mode == "rainbow":
            omen.mode_rainbow()
        elif args.mode == "scan":
            # If wave is selected but rainbow is passed as color, default to a red wave
            color = (255, 0, 0) if args.color == "rainbow" else args.color
            omen.mode_scan(color)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        omen.device.close()

import hid
import json
import time
import colorsys
import argparse
import sys
import random
import importlib.util

# Constants
VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def lerp(a, b, t):
    return a + (b - a) * t


def gradient_sample(colors, t):
    """
    colors: list of (r,g,b)
    t: float (0.0 - 1.0), wraps automatically
    """
    if len(colors) == 1:
        return colors[0]

    t = t % 1.0
    segment_count = len(colors)
    segment = t * segment_count

    i = int(segment)
    local_t = segment - i

    c1 = colors[i % segment_count]
    c2 = colors[(i + 1) % segment_count]

    r = int(lerp(c1[0], c2[0], local_t))
    g = int(lerp(c1[1], c2[1], local_t))
    b = int(lerp(c1[2], c2[2], local_t))

    return (r, g, b)


def parse_color(c_str):
    try:
        parts = c_str.split(",")
        if len(parts) != 3:
            raise ValueError
        r, g, b = map(int, parts)
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))
        return (r, g, b)
    except:
        raise argparse.ArgumentTypeError(
            "Color must be formatted as R,G,B (example: 255,0,0)"
        )


def parse_colors(color_list):
    colors = []

    for c in color_list:
        colors.append(parse_color(c))
    return colors


class OmenController:
    def __init__(
        self, interface_num, map_file="keyboard_map_refined.json", coords_file=None
    ):
        self.interface_num = interface_num
        self.device = self._open_interface()
        self.columns = self._load_map(map_file)
        self.coords_columns = None

        if coords_file:
            self.coords_columns = self._load_coords(coords_file)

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
            print(f"Error: Interface {self.interface_num} not found")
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

    def _load_coords(self, coords_file):
        try:
            with open(coords_file, "r") as f:
                data = json.load(f)
        except Exception as e:
            print(f"Error loading coords: {e}")
            return None

        keys = data.get("keys", {})
        columns = {}

        for idx_str, pos in keys.items():
            col = pos["col"]
            row = pos["row"]
            matrix_idx = int(idx_str)

            if col not in columns:
                columns[col] = []
            columns[col].append((row, matrix_idx))

        sorted_columns = []
        for col_idx in sorted(columns.keys()):
            column_data = sorted(columns[col_idx], key=lambda x: x[0])
            sorted_columns.append([idx for row, idx in column_data])

        print(f"Loaded {len(sorted_columns)} 2D coordinate columns.")
        return sorted_columns

    def _create_empty_buffers(self):
        return {
            ch: [
                [ch, i, (0x3C if i < 2 else 0x18), 0x00] + [0x00] * 60 for i in range(3)
            ]
            for ch in [0x05, 0x06, 0x07]
        }

    def _send_frame(self, rgb_data):
        self.device.write([0x00] + HEADER0)
        for ch in [0x05, 0x06, 0x07]:
            for packet in rgb_data[ch]:
                self.device.write([0x00] + packet)

    def _pick_color(self, colors=None, single=None):
        if colors and len(colors) > 0:
            return random.choice(colors)
        if single:
            return single
        return (255, 255, 255)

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

    def mode_rainbow(self, speed=0.02, spread=0.08):
        """Continuous rainbow wave."""
        offset = 0.0

        while True:
            buffers = self._create_empty_buffers()

            for col_idx, key_indices in enumerate(self.columns):
                hue = (offset + (col_idx * spread)) % 1.0
                r_f, g_f, b_f = colorsys.hsv_to_rgb(hue, 1.0, 1.0)

                r = int(r_f * 255)
                g = int(g_f * 255)
                b = int(b_f * 255)

                for idx in key_indices:
                    p_idx, b_idx = idx // 60, (idx % 60) + 4
                    buffers[0x05][p_idx][b_idx] = r
                    buffers[0x06][p_idx][b_idx] = g
                    buffers[0x07][p_idx][b_idx] = b

            self._send_frame(buffers)
            offset += speed
            time.sleep(0.01)

    def mode_gradient(self, colors, speed=0.02, spread=0.08):
        """
        Smooth gradient wave across columns.
        colors: [(r,g,b), ...] at least 2
        """
        offset = 0.0

        while True:
            buffers = self._create_empty_buffers()

            for col_idx, key_indices in enumerate(self.columns):
                t = offset + (col_idx * spread)
                r, g, b = gradient_sample(colors, t)

                for idx in key_indices:
                    p_idx, b_idx = idx // 60, (idx % 60) + 4
                    buffers[0x05][p_idx][b_idx] = r
                    buffers[0x06][p_idx][b_idx] = g
                    buffers[0x07][p_idx][b_idx] = b

            self._send_frame(buffers)
            offset += speed
            time.sleep(0.01)

    def mode_raindrop(
        self,
        colors=None,
        color=None,
        trail_len=6,
        max_drops=3,
        spawn_chance=0.35,
        fps=30,
    ):
        """Raindrop animation using coords if available"""
        drops = []
        frame_delay = 1.0 / fps

        columns_to_use = self.coords_columns if self.coords_columns else self.columns

        while True:
            buffers = self._create_empty_buffers()

            if len(drops) < max_drops and random.random() < spawn_chance:
                col_idx = random.randint(0, len(columns_to_use) - 1)
                drop_color = self._pick_color(colors=colors, single=color)
                drops.append({"col": col_idx, "pos": 0, "color": drop_color})

            new_drops = []
            for drop in drops:
                col = columns_to_use[drop["col"]]
                r, g, b = drop["color"]

                for t in range(trail_len):
                    key_pos = drop["pos"] - t
                    if 0 <= key_pos < len(col):
                        fade = 1.0 - (t / trail_len)
                        rr = int(r * fade)
                        gg = int(g * fade)
                        bb = int(b * fade)

                        idx = col[key_pos]
                        p_idx, b_idx = idx // 60, (idx % 60) + 4

                        buffers[0x05][p_idx][b_idx] = rr
                        buffers[0x06][p_idx][b_idx] = gg
                        buffers[0x07][p_idx][b_idx] = bb

                drop["pos"] += 1
                if drop["pos"] - trail_len < len(col):
                    new_drops.append(drop)

            drops = new_drops
            self._send_frame(buffers)
            time.sleep(frame_delay)

    def mode_playback(self, file_path, delay=0.01):
        try:
            spec = importlib.util.spec_from_file_location("packet_module", file_path)
            packet_module = importlib.util.module_from_spec(spec)
            sys.modules["packet_module"] = packet_module
            spec.loader.exec_module(packet_module)
            packet_bytes = packet_module.packet_bytes
        except Exception as e:
            print(f"Error importing packets: {e}")
            return

        try:
            for packet in packet_bytes:
                byte_values = [
                    int(val, 16) if isinstance(val, str) else val for val in packet
                ]
                self.device.write(bytes([0x00] + byte_values))
                time.sleep(delay)
        except Exception as e:
            print(f"Failed to send packet: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HP Omen RGB Modular Controller")

    parser.add_argument(
        "--interface", type=int, required=True, help="Interface number (usually 2)"
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["static", "scan", "rainbow", "gradient", "raindrop", "playback"],
        required=True,
    )

    parser.add_argument(
        "--color",
        type=parse_color,
        help="Single RGB color for static/scan modes (example: 255,0,0)",
    )

    parser.add_argument(
        "--colors",
        nargs="+",
        help="Gradient colors for gradient mode (example: 255,0,0 0,255,0 0,0,255)",
    )

    parser.add_argument(
        "--speed", type=float, default=0.02, help="Animation speed (default: 0.02)"
    )

    parser.add_argument(
        "--spread",
        type=float,
        default=0.1,
        help="Color spread between columns (default: 0.08)",
    )

    parser.add_argument("--trail", type=int, default=6, help="Raindrop trail length")

    parser.add_argument(
        "--drops", type=int, default=3, help="Max simultaneous raindrops"
    )
    parser.add_argument(
        "--spawn",
        type=float,
        default=0.35,
        help="Chance of spawning a new drop each frame (0-1)",
    )
    parser.add_argument(
        "--fps", type=int, default=10, help="Frames per second for raindrop mode"
    )

    parser.add_argument(
        "--coords",
        type=str,
        help="Optional JSON with full 2D coordinates for raindrop mode",
    )

    parser.add_argument(
        "--file",
        type=str,
        help="Path to a JSON file containing raw HID packets for playback mode",
    )

    args = parser.parse_args()

    omen = OmenController(args.interface, coords_file=args.coords)

    try:
        if args.mode == "static":
            if not args.color:
                print("Error: --color is required for static mode")
                sys.exit(1)
            omen.mode_static(args.color)

        elif args.mode == "scan":
            if not args.color:
                print("Error: --color is required for scan mode")
                sys.exit(1)
            omen.mode_scan(args.color, speed=args.speed)

        elif args.mode == "rainbow":
            omen.mode_rainbow(speed=args.speed, spread=args.spread)

        elif args.mode == "gradient":
            if not args.colors or len(args.colors) < 2:
                print("Error: gradient mode requires at least 2 colors using --colors")
                sys.exit(1)

            colors = parse_colors(args.colors)
            omen.mode_gradient(colors, speed=args.speed, spread=args.spread)

        elif args.mode == "raindrop":
            colors = parse_colors(args.colors) if args.colors else None
            omen.mode_raindrop(
                colors=colors,
                color=args.color,
                trail_len=args.trail,
                max_drops=args.drops,
                spawn_chance=args.spawn,
                fps=args.fps,
            )

        elif args.mode == "playback":
            if not args.file:
                print("Error: --file is required for playback mode")
                sys.exit(1)
            omen.mode_playback(args.file)

    except KeyboardInterrupt:
        print("\nShutting down...")

    finally:
        omen.device.close()

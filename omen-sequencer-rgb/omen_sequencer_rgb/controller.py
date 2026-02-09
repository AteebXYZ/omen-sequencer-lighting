import math
import hid
import json
import time
import colorsys
import argparse
import sys
import random
import importlib.resources as res

# Constants
VID = 0x03F0
PID = 0x1F41
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def load_builtin_map(filename):

    with res.files("omen_sequencer_rgb").joinpath(filename).open("r") as f:
        return json.load(f)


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
    def __init__(self, interface_num, coords_file="keyboard_coords.json"):
        self.interface_num = interface_num
        self.device = self._open_interface()
        self._load_coords(coords_file)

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

    def _load_coords(self, coords_file):
        try:
            with res.files("omen_sequencer_rgb").joinpath(coords_file).open("r") as f:
                data = json.load(f)
        except Exception as e:
            print(f"Error loading coords: {e}")
            sys.exit(1)

        keys = data.get("keys", {})
        columns = {}
        all_keys = []

        for idx_str, pos in keys.items():
            all_keys.append({"idx": int(idx_str), "x": pos["col"], "y": pos["row"]})
            col = pos["col"]
            row = pos["row"]
            matrix_idx = int(idx_str)
            columns.setdefault(col, []).append((row, matrix_idx))

        self.all_keys = all_keys
        print(f"Loaded {len(all_keys)} 2D coordinate keys.")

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

    def _get_projection(self, x, y, angle_deg):
        angle_rad = math.radians(angle_deg)

        return x * math.cos(angle_rad) + y * math.sin(angle_rad)

    def mode_static(self, color):
        buffers = self._create_empty_buffers()
        r, g, b = color
        for key in self.all_keys:
            idx = key["idx"]
            p_idx, b_idx = idx // 60, (idx % 60) + 4
            buffers[0x05][p_idx][b_idx] = r
            buffers[0x06][p_idx][b_idx] = g
            buffers[0x07][p_idx][b_idx] = b
        self._send_frame(buffers)

    # def mode_scan(self, color, speed=0.05, angle=0, width=2.0):
    #     r, g, b = color

    #     rad = math.radians(angle)
    #     cos_a = math.cos(rad)
    #     sin_a = math.sin(rad)

    #     key_projections = []
    #     for key in self.all_keys:
    #         p = key["x"] * cos_a + key["y"] * sin_a
    #         key_projections.append((key["idx"], p))

    #     projs = [k[1] for k in key_projections]
    #     min_p, max_p = min(projs), max(projs)

    #     current_pos = min_p - width

    #     while True:
    #         buffers = self._create_empty_buffers()

    #         any_keys_lit = False
    #         for idx, p in key_projections:
    #             if current_pos <= p <= (current_pos + width):
    #                 any_keys_lit = True
    #                 p_idx, b_idx = idx // 60, (idx % 60) + 4
    #                 buffers[0x05][p_idx][b_idx] = r
    #                 buffers[0x06][p_idx][b_idx] = g
    #                 buffers[0x07][p_idx][b_idx] = b

    #         self._send_frame(buffers)

    #         current_pos += 0.3

    #         if current_pos > max_p:
    #             current_pos = min_p - width

    #         time.sleep(speed)

    def mode_rainbow(self, speed=0.02, spread=0.1, angle=0):
        offset = 0.0
        while True:
            buffers = self._create_empty_buffers()
            for key in self.all_keys:
                proj = self._get_projection(key["x"], key["y"], angle)

                hue = (offset + proj * spread) % 1.0

                r_f, g_f, b_f = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                r, g, b = int(r_f * 255), int(g_f * 255), int(b_f * 255)

                idx = key["idx"]
                p_idx, b_idx = idx // 60, (idx % 60) + 4
                buffers[0x05][p_idx][b_idx] = r
                buffers[0x06][p_idx][b_idx] = g
                buffers[0x07][p_idx][b_idx] = b

            self._send_frame(buffers)
            offset -= speed
            time.sleep(0.01)

    def mode_wave(self, colors, speed=0.02, spread=0.1, angle=0, smoothness=1.0):
        import math

        offset = 0.0

        rad = math.radians(angle)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        key_projs = []
        for key in self.all_keys:
            p = key["x"] * cos_a + key["y"] * sin_a
            key_projs.append((key["idx"], p))

        n = len(colors)

        while True:
            buffers = self._create_empty_buffers()
            for idx, p in key_projs:
                t = (offset + p * spread) % 1.0

                if smoothness <= 0:
                    t = math.floor(t * n) / n
                elif smoothness < 1.0:
                    sharpness = max(0.01, smoothness)
                    t = (math.floor(t * n) + pow((t * n) % 1.0, 1 / sharpness)) / n

                r, g, b = gradient_sample(colors, t % 1.0)

                p_idx, b_idx = idx // 60, (idx % 60) + 4
                buffers[0x05][p_idx][b_idx] = r
                buffers[0x06][p_idx][b_idx] = g
                buffers[0x07][p_idx][b_idx] = b

            self._send_frame(buffers)
            offset -= speed
            time.sleep(0.01)

    def mode_raindrop(
        self,
        colors=None,
        color=None,
        trail_len=3.0,
        max_drops=10,
        spawn_chance=0.2,
        fps=30,
        angle=0,
        speed=0.6,
    ):
        import math

        speed = speed * 10

        drops = []
        frame_delay = 1.0 / fps

        rad = math.radians(angle)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        key_data = []
        all_rejections = []

        for key in self.all_keys:

            proj = key["x"] * cos_a + key["y"] * sin_a

            rej = -key["x"] * sin_a + key["y"] * cos_a

            key_data.append({"idx": key["idx"], "p": proj, "r": rej})
            all_rejections.append(rej)

        min_p = min(k["p"] for k in key_data)
        max_p = max(k["p"] for k in key_data)
        min_r = min(all_rejections)
        max_r = max(all_rejections)

        while True:
            buffers = self._create_empty_buffers()

            if len(drops) < max_drops and random.random() < spawn_chance:
                drop_color = self._pick_color(colors=colors, single=color)
                drops.append(
                    {
                        "pos": min_p - trail_len,
                        "lane": random.uniform(min_r, max_r),
                        "color": drop_color,
                    }
                )

            new_drops = []
            for drop in drops:
                r, g, b = drop["color"]
                active_drop = False

                for key in key_data:

                    lane_diff = abs(key["r"] - drop["lane"])
                    if lane_diff < 0.8:
                        dist = drop["pos"] - key["p"]

                        if 0 <= dist <= trail_len:
                            active_drop = True

                            fade = (1.0 - (dist / trail_len)) * (1.0 - lane_diff)

                            idx = key["idx"]
                            p_idx, b_idx = idx // 60, (idx % 60) + 4

                            for i, val in enumerate([r, g, b]):
                                ch = 0x05 + i
                                current = buffers[ch][p_idx][b_idx]
                                buffers[ch][p_idx][b_idx] = min(
                                    255, current + int(val * fade)
                                )

                drop["pos"] += speed

                if drop["pos"] - trail_len < max_p:
                    new_drops.append(drop)

            drops = new_drops
            self._send_frame(buffers)
            time.sleep(frame_delay)

    def mode_playback(self, file_path):
        try:
            with open(file_path, "r") as f:
                data = json.load(f)
        except Exception as e:
            print(f"Error loading playback file: {e}")
            return

        frames = data.get("frames", [])
        if not frames:
            print("No 'frames' field found in playback JSON")
            return

        print(f"Playing back {len(frames)} frames from {file_path}...")
        for frame in frames:
            self._send_frame(frame)
            time.sleep(0.05)


def main():
    parser = argparse.ArgumentParser(description="HP Omen RGB Modular Controller")

    parser.add_argument(
        "--interface", type=int, required=True, help="Interface number (usually 2)"
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["static", "rainbow", "wave", "raindrop", "playback"],
        required=True,
    )

    parser.add_argument(
        "--color",
        type=parse_color,
        help="Single RGB color for static mode (example: 255,0,0)",
    )

    parser.add_argument(
        "--colors",
        nargs="+",
        help="Gradient colors for gradient mode (example: 255,0,0 0,255,0 0,0,255)",
    )

    parser.add_argument(
        "--angle",
        type=float,
        default=0.0,
        help="Direction of animation in degrees (0-360) 0 = Right, 90 = Down, 180 = Left, 270 = Up (negative values are allowed)",
    )

    parser.add_argument(
        "--speed", type=float, default=0.06, help="Animation speed (default: 0.06)"
    )

    parser.add_argument(
        "--spread",
        type=float,
        default=0.1,
        help="Color spread between columns (default: 0.1)",
    )

    parser.add_argument(
        "--smoothness",
        type=float,
        default=1.0,
        help="Wave smoothness: 1.0 is smooth, 0 is sharp/scan-like (default: 1.0)",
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

    omen = OmenController(args.interface)

    try:
        if args.mode == "static":
            if not args.color:
                print("Error: --color is required for static mode")
                sys.exit(1)
            omen.mode_static(args.color)

        elif args.mode == "rainbow":
            omen.mode_rainbow(speed=args.speed, spread=args.spread, angle=args.angle)

        elif args.mode == "wave":
            if not args.colors or len(args.colors) < 2:
                print("Error: wave mode requires at least 2 colors using --colors")
                sys.exit(1)

            colors = parse_colors(args.colors)
            omen.mode_wave(
                colors,
                speed=args.speed,
                spread=args.spread,
                angle=args.angle,
                smoothness=args.smoothness,
            )

        elif args.mode == "raindrop":
            colors = parse_colors(args.colors) if args.colors else None
            omen.mode_raindrop(
                colors=colors,
                color=args.color,
                trail_len=args.trail,
                max_drops=args.drops,
                spawn_chance=args.spawn,
                fps=args.fps,
                speed=args.speed,
                angle=args.angle,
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


if __name__ == "__main__":
    main()

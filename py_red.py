import hid
import time

# Vendor and Product ID from your code
VID = 0x03F0
PID = 0x1F41

# The Key Map from the Rust code (142 entries)
KEYS = [
    "esc",
    "\\",
    "tab",
    "capslock",
    "lshift",
    "lcontrol",
    "f12",
    "«",
    "f9",
    "9",
    "o",
    "l",
    ",",
    "<",
    "????",
    "leftarrow",
    "f1",
    "1",
    "q",
    "a",
    "????",
    "windows",
    "prtscrn",
    "????",
    "f10",
    "0",
    "p",
    "ç",
    ".",
    "????",
    "enter",
    "downarrow",
    "f2",
    "2",
    "w",
    "s",
    "z",
    "lalt",
    "sclock",
    "del",
    "f11",
    "'",
    "+",
    "º",
    "-",
    "????",
    "????",
    "rightarrow",
    "f3",
    "3",
    "e",
    "d",
    "x",
    "????",
    "pause",
    "delete",
    "????",
    "numpad7",
    "p1",
    "????",
    "numlock",
    "numpad6",
    "????",
    "????",
    "f4",
    "4",
    "r",
    "f",
    "c",
    "????",
    "insert",
    "end",
    "????",
    "numpad8",
    "p2",
    "????",
    "numpad/",
    "numpad1",
    "????",
    "????",
    "f5",
    "5",
    "t",
    "g",
    "v",
    "????",
    "home",
    "pgdown",
    "stop",
    "numpad9",
    "p3",
    "????",
    "numpad*",
    "numpad2",
    "????",
    "????",
    "f6",
    "6",
    "y",
    "h",
    "b",
    "????",
    "pgup",
    "rshift",
    "playlast",
    "????",
    "p4",
    "????",
    "numpad-",
    "numpad3",
    "????",
    "????",
    "f7",
    "7",
    "u",
    "j",
    "n",
    "altgr",
    "´",
    "rctrl",
    "play",
    "numpad4",
    "p5",
    "????",
    "numpad+",
    "numpad0",
    "????",
    "????",
    "f8",
    "8",
    "i",
    "k",
    "m",
    "fn",
    "~",
    "uparrow",
    "playnext",
    "numpad5",
    "????",
    "????",
    "numpadenter",
    "numpad.",
]


def get_horizontal_pos(key_name):
    """Returns 0.0 (Left) to 1.0 (Right) based on key name."""
    if key_name.startswith("p"):
        return 0.0
    if key_name in ["esc", "tab", "capslock", "lshift", "lcontrol"]:
        return 0.1
    if key_name in ["leftarrow", "insert", "delete"]:
        return 0.7
    if "numpad" in key_name or key_name == "numpadenter":
        return 1.0
    # Basic linear estimation based on index if not specifically caught
    return 0.5


def send_packets():
    try:
        # Open the device
        device = hid.device()
        device.open(VID, PID)
        print(
            f"Connected to {device.get_product_string()} by {device.get_manufacturer_string()}"
        )

        # 1. Send Magic Packet (Enable Software Control)
        # 0x00 is the Report ID (often required by hidapi as first byte)
        magic = [0x00, 0x09, 0x00, 0x01, 0x00, 0xFF] + ([0x00] * 59)
        device.write(magic)

        # 2. Build RGB Data
        # We need 3 packets for each color (Red=0x05, Green=0x06, Blue=0x07)
        channels = {0x05: [], 0x06: [], 0x07: []}

        for ch in [0x05, 0x06, 0x07]:
            for i in range(3):
                # Header: Channel, Index, Length, 0x00
                length = 0x3C if i < 2 else 0x18
                channels[ch].append([0x00, ch, i, length, 0x00] + ([0x00] * 60))

        # 3. Calculate Gradient for Red Channel
        for i, key_name in enumerate(KEYS):
            if key_name == "????":
                continue

            p_idx = i // 60
            byte_pos = (i % 60) + 5  # +5 because of [ReportID, Ch, Idx, Len, 00]

            pos = get_horizontal_pos(key_name)
            intensity = int(pos * 255)  # Right (1.0) is 255, Left (0.0) is 0

            channels[0x05][p_idx][byte_pos] = intensity

        # 4. Write to Keyboard
        for ch in [0x05, 0x06, 0x07]:
            for packet in channels[ch]:
                device.write(packet)

        print("Gradient applied successfully!")
        device.close()

    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    send_packets()

import hid
import json
import time

VID = 0x03F0
PID = 0x1F41

# The initialization header you provided
HEADER0 = [0x04, 0x00, 0x02, 0x00, 0xFC, 0xEA] + [0x00] * 58


def create_color_packets(channel_id, active_indices, intensity):
    """Creates a set of 3 packets for a specific color channel."""
    packets = []
    for i in range(3):
        length = 0x3C if i < 2 else 0x18
        # Header: Channel, Index, Length, 0x00
        p = [channel_id, i, length, 0x00] + [0x00] * 60

        # Fill indices that belong to this packet
        for idx in active_indices:
            p_idx = idx // 60
            if p_idx == i:
                b_idx = (idx % 60) + 4
                p[b_idx] = intensity
        packets.append(p)
    return packets


def run_scanner(r, g, b, speed=0.05):
    try:
        with open("keyboard_map_refined.json", "r") as f:
            data = json.load(f)
            columns = data["columns"]
    except FileNotFoundError:
        print("Map file not found!")
        return

    target = next(
        (d for d in hid.enumerate(VID, PID) if d["interface_number"] == 2), None
    )
    if not target:
        return

    dev = hid.device()
    dev.open_path(target["path"])
    print(f"Scanner started with RGB({r}, {g}, {b}). Press Ctrl+C to stop.")

    try:
        while True:
            # Loop through columns Left to Right
            for col in columns:
                # 1. Send Init
                dev.write([0x00] + HEADER0)

                # 2. Build and send packets for each channel
                # We send Red, then Green, then Blue packets
                for ch_id, val in [(0x05, r), (0x06, g), (0x07, b)]:
                    packets = create_color_packets(ch_id, col, val)
                    for p in packets:
                        dev.write([0x00] + p)

                time.sleep(speed)

    except KeyboardInterrupt:
        print("\nScanner stopped.")
    finally:
        dev.close()


if __name__ == "__main__":
    # CUSTOMIZE YOUR COLOR HERE (R, G, B)
    # Red: (255, 0, 0), Cyan: (0, 255, 255), White: (255, 255, 255)
    run_scanner(255, 0, 255, speed=0.4)

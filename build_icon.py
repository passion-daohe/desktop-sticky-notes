"""Generate a crisp multi-size Windows app.ico using Python stdlib only (no GUI/Qt needed)."""
import struct
import zlib
from pathlib import Path


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def _encode_png(width: int, height: int, rgba_rows: list) -> bytes:
    raw = bytearray()
    for row in rgba_rows:
        raw.append(0)  # filter type 0
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )


def _sample_pixel(nx: float, ny: float):
    """Evaluate sticky note icon color at normalized coords in [0, 64]."""
    # Outer rounded rect [6..58, 6..58], radius 11
    x0, y0, x1, y1, r = 6.0, 6.0, 58.0, 58.0, 11.0
    dx = max(x0 + r - nx, 0.0, nx - (x1 - r))
    dy = max(y0 + r - ny, 0.0, ny - (y1 - r))
    dist = (dx * dx + dy * dy) ** 0.5
    if dist > r:
        return (0, 0, 0, 0)

    # Border ring (2px)
    if dist > r - 2.0 or nx < x0 + 2.0 or ny < y0 + 2.0 or nx > x1 - 2.0 or ny > y1 - 2.0:
        # Check folded corner cut-out on bottom-right
        if nx >= 42.0 and ny >= 42.0 and (nx - 42.0) + (ny - 42.0) > 16.0:
            return (0, 0, 0, 0)
        return (217, 119, 6, 255)  # #D97706

    # Folded bottom-right corner
    if nx >= 42.0 and ny >= 42.0:
        if (nx - 42.0) + (ny - 42.0) > 16.0:
            return (0, 0, 0, 0)
        return (253, 230, 138, 255)  # #FDE68A

    # Three crisp white note lines with rounded caps
    lines = [
        (17.0, 46.0, 22.0),
        (17.0, 42.0, 33.0),
        (17.0, 34.0, 44.0),
    ]
    half_w = 2.0
    for lx0, lx1, ly in lines:
        cx = min(max(nx, lx0), lx1)
        ld = ((nx - cx) ** 2 + (ny - ly) ** 2) ** 0.5
        if ld <= half_w:
            return (255, 255, 255, 255)

    return (245, 158, 11, 255)  # #F59E0B


def render_icon_png(size: int) -> bytes:
    ss = 2 if size <= 64 else 1
    rows = []
    inv = 64.0 / size
    sub_step = 1.0 / ss
    sub_offset = 0.5 * sub_step
    denom = ss * ss

    for py in range(size):
        row = bytearray(size * 4)
        for px in range(size):
            r_sum = g_sum = b_sum = a_sum = 0
            for sy in range(ss):
                ny = (py + sub_offset + sy * sub_step) * inv
                for sx in range(ss):
                    nx = (px + sub_offset + sx * sub_step) * inv
                    r, g, b, a = _sample_pixel(nx, ny)
                    r_sum += r * a
                    g_sum += g * a
                    b_sum += b * a
                    a_sum += a
            idx = px * 4
            if a_sum > 0:
                row[idx] = r_sum // a_sum
                row[idx + 1] = g_sum // a_sum
                row[idx + 2] = b_sum // a_sum
                row[idx + 3] = a_sum // denom
        rows.append(row)
    return _encode_png(size, size, rows)


def write_ico(out_path: Path) -> None:
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [(sz, render_icon_png(sz)) for sz in sizes]

    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    offset = 6 + 16 * len(images)
    body = bytearray()

    for sz, png in images:
        dim = 0 if sz >= 256 else sz
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        body += png
        offset += len(png)

    out_path.write_bytes(header + bytes(entries) + bytes(body))


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "app.ico"
    write_ico(target)
    print(f"Generated {target} ({target.stat().st_size} bytes)")

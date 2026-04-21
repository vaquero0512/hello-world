"""
KLV (Key-Length-Value) parser for MISB ST 0601 UAS Datalink Local Set.

Follows the same methodology as the QGIS FMV plugin:
  - Locate MISB ST 0601 Universal Label (UL) in byte stream
  - Decode BER-OID length
  - Parse tag-length-value pairs
  - Apply IMAPB (MISB ST 1201) linear mappings to recover physical values

Reference: MISB ST 0601.x UAS Datalink Local Set
"""

# MISB ST 0601 UAS Datalink Local Set — 16-byte Universal Label
MISB_UL = bytes([
    0x06, 0x0E, 0x2B, 0x34, 0x02, 0x0B, 0x01, 0x01,
    0x0E, 0x01, 0x03, 0x01, 0x01, 0x00, 0x00, 0x00,
])


# ---------------------------------------------------------------------------
# BER and IMAPB primitives
# ---------------------------------------------------------------------------

def _decode_ber_length(data: bytes, offset: int) -> tuple[int, int]:
    """Decode BER-OID length field. Returns (length, bytes_consumed)."""
    first = data[offset]
    if first < 0x80:
        return first, 1
    num_bytes = first & 0x7F
    length = 0
    for i in range(num_bytes):
        length = (length << 8) | data[offset + 1 + i]
    return length, 1 + num_bytes


def _imapb_u(raw: bytes, lo: float, hi: float) -> float:
    """IMAPB reverse mapping for unsigned integers."""
    b = len(raw) * 8
    v = int.from_bytes(raw, "big", signed=False)
    return lo + (hi - lo) * v / ((1 << b) - 1)


def _imapb_s(raw: bytes, lo: float, hi: float) -> float:
    """IMAPB reverse mapping for signed two's-complement integers."""
    b = len(raw) * 8
    v = int.from_bytes(raw, "big", signed=True)
    return lo + (hi - lo) * (v + (1 << (b - 1))) / ((1 << b) - 1)


def _str(raw: bytes) -> str:
    return raw.decode("latin-1").strip()


# ---------------------------------------------------------------------------
# MISB ST 0601 tag table
# (tag_id -> (name, parser_callable))
# ---------------------------------------------------------------------------
#
# IMAPB ranges are taken directly from MISB ST 0601.
# Tags not listed are kept as hex strings.

_TAG_TABLE: dict[int, tuple[str, callable]] = {
    1:  ("checksum",                  lambda d: int.from_bytes(d, "big")),
    2:  ("timestamp",                 lambda d: int.from_bytes(d, "big") / 1e6),     # µs → s
    3:  ("mission_id",                _str),
    4:  ("platform_tail",             _str),
    5:  ("platform_heading",          lambda d: _imapb_u(d,    0,   360)),            # deg
    6:  ("platform_pitch",            lambda d: _imapb_s(d,  -20,    20)),            # deg
    7:  ("platform_roll",             lambda d: _imapb_s(d,  -50,    50)),            # deg
    8:  ("platform_true_airspeed",    lambda d: _imapb_u(d,    0,   255)),            # m/s
    9:  ("platform_indicated_airspeed", lambda d: _imapb_u(d,  0,   255)),            # m/s
    10: ("platform_designation",      _str),
    11: ("image_source_sensor",       _str),
    12: ("image_coord_system",        _str),
    13: ("sensor_lat",                lambda d: _imapb_s(d,  -90,    90)),            # deg
    14: ("sensor_lon",                lambda d: _imapb_s(d, -180,   180)),            # deg
    15: ("sensor_alt",                lambda d: _imapb_u(d, -900, 19000)),            # m MSL
    16: ("sensor_hfov",               lambda d: _imapb_u(d,    0,   180)),            # deg (full angle)
    17: ("sensor_vfov",               lambda d: _imapb_u(d,    0,   180)),            # deg (full angle)
    18: ("sensor_rel_azimuth",        lambda d: _imapb_u(d,    0,   360)),            # deg
    19: ("sensor_rel_elevation",      lambda d: _imapb_s(d, -180,   180)),            # deg
    20: ("sensor_rel_roll",           lambda d: _imapb_u(d,    0,   360)),            # deg
    21: ("slant_range",               lambda d: _imapb_u(d,    0, 5_000_000)),        # m
    22: ("target_width",              lambda d: _imapb_u(d,    0,  10_000)),          # m
    23: ("frame_center_lat",          lambda d: _imapb_s(d,  -90,    90)),            # deg
    24: ("frame_center_lon",          lambda d: _imapb_s(d, -180,   180)),            # deg
    25: ("frame_center_elev",         lambda d: _imapb_u(d, -900, 19000)),            # m MSL
    # Offset corner tags (delta from frame center, range ±0.075°)
    26: ("offset_corner_lat1",        lambda d: _imapb_s(d, -0.075,  0.075)),
    27: ("offset_corner_lon1",        lambda d: _imapb_s(d, -0.075,  0.075)),
    28: ("offset_corner_lat2",        lambda d: _imapb_s(d, -0.075,  0.075)),
    29: ("offset_corner_lon2",        lambda d: _imapb_s(d, -0.075,  0.075)),
    30: ("offset_corner_lat3",        lambda d: _imapb_s(d, -0.075,  0.075)),
    31: ("offset_corner_lon3",        lambda d: _imapb_s(d, -0.075,  0.075)),
    32: ("offset_corner_lat4",        lambda d: _imapb_s(d, -0.075,  0.075)),
    33: ("offset_corner_lon4",        lambda d: _imapb_s(d, -0.075,  0.075)),
    40: ("target_lat",                lambda d: _imapb_s(d,  -90,    90)),
    41: ("target_lon",                lambda d: _imapb_s(d, -180,   180)),
    42: ("target_elev",               lambda d: _imapb_u(d, -900, 19000)),
    56: ("platform_ground_speed",     lambda d: _imapb_u(d,    0,   255)),            # m/s
    57: ("ground_range",              lambda d: _imapb_u(d,    0, 5_000_000)),        # m
    65: ("uas_ls_version",            lambda d: int.from_bytes(d, "big")),
    # Full-precision corner coordinates (range ±90/±180°)
    82: ("corner_lat1",               lambda d: _imapb_s(d,  -90,    90)),
    83: ("corner_lon1",               lambda d: _imapb_s(d, -180,   180)),
    84: ("corner_lat2",               lambda d: _imapb_s(d,  -90,    90)),
    85: ("corner_lon2",               lambda d: _imapb_s(d, -180,   180)),
    86: ("corner_lat3",               lambda d: _imapb_s(d,  -90,    90)),
    87: ("corner_lon3",               lambda d: _imapb_s(d, -180,   180)),
    88: ("corner_lat4",               lambda d: _imapb_s(d,  -90,    90)),
    89: ("corner_lon4",               lambda d: _imapb_s(d, -180,   180)),
}


# ---------------------------------------------------------------------------
# Local-set and packet parsers
# ---------------------------------------------------------------------------

def parse_local_set(data: bytes) -> dict:
    """Parse the value bytes of a MISB ST 0601 Local Set into a dict."""
    meta = {}
    offset = 0
    while offset < len(data):
        tag = data[offset]
        offset += 1
        if offset >= len(data):
            break
        length, consumed = _decode_ber_length(data, offset)
        offset += consumed
        if offset + length > len(data):
            break

        raw = data[offset: offset + length]
        offset += length

        entry = _TAG_TABLE.get(tag)
        if entry:
            name, parser = entry
            try:
                meta[name] = parser(raw)
            except Exception:
                meta[name] = raw.hex()
        else:
            meta[f"tag_{tag}"] = raw.hex()

    return meta


def find_klv_packets(data: bytes) -> list[dict]:
    """
    Scan a raw byte stream and return a list of parsed MISB ST 0601 packets.

    Works on the raw KLV data extracted from a video file with ffmpeg.
    Each returned dict maps field name → decoded value.
    """
    packets = []
    search = 0

    while True:
        idx = data.find(MISB_UL, search)
        if idx == -1:
            break

        pos = idx + len(MISB_UL)
        if pos >= len(data):
            break

        try:
            length, consumed = _decode_ber_length(data, pos)
            pos += consumed
            if pos + length > len(data):
                search = idx + 1
                continue

            meta = parse_local_set(data[pos: pos + length])
            if meta:
                packets.append(meta)
            search = pos + length

        except Exception:
            search = idx + 1

    return packets

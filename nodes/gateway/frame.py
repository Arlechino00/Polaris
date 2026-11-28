"""NODES-1 frame format: what a sensor node sends and how the gateway opens it.

Wire layout (big-endian), sized to fit one LoRa EU868 payload (<= 51 B):

    header (8 B, authenticated as AAD)
        ver      u8   = 1
        node_id  u16
        key_id   u8   which provisioned key sealed this frame
        seq      u32  per-node counter, persisted in NVS on the node
    ciphertext       = ChaCha20-Poly1305(plaintext)
    tag (16 B)

The 12-byte nonce is derived from the header and never sent:
    node_id(2) | key_id(1) | dir(1)=0 | 0x00000000 | seq(4)
so the same (key, nonce) pair can only repeat if a node reuses a seq,
which the node prevents by reserving counters ahead in NVS.

Plaintext = msg_type (u8) followed by TLV fields: tag (u8) + a value
whose size is fixed by the tag. No coordinates ever go in a frame.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

VERSION = 1
HEADER = struct.Struct(">BHBI")
TAG_LEN = 16
MAX_FRAME = 51  # LoRaWAN EU868 SF10-12 payload limit; keep frames LoRa-ready
DIR_UPLINK = 0

MSG_TYPES = {
    0x01: "heartbeat",
    0x02: "shelter_status",
    0x03: "shelter_env",
    0x04: "road_blocked",
    0x05: "debris",
    0x06: "passage_confirmed",
    0x07: "medpoint_status",
    0x08: "route_verdict",
    0x09: "gnss_interference",
}
MSG_IDS = {name: code for code, name in MSG_TYPES.items()}

ENUMS = {
    "door": ["open", "locked"],
    "power": ["ok", "lost"],
    "presence": ["none", "moving", "still", "moving_still"],
    "verdict": ["clear", "blocked", "unsure"],
}

# tag -> (field name, struct format, kind). kind: int | bool | enum | x10
FIELDS = {
    0x01: ("co_ppm", ">H", "int"),
    0x02: ("co2_ppm", ">H", "int"),
    0x03: ("gas", ">B", "bool"),
    0x04: ("gas_rel", ">B", "int"),
    0x05: ("gas_alarm", ">B", "bool"),
    0x06: ("pm25", ">H", "int"),
    0x07: ("temp_c", ">h", "x10"),
    0x08: ("rh", ">B", "int"),
    0x09: ("water", ">B", "bool"),
    0x0A: ("door", ">B", "enum"),
    0x0B: ("power", ">B", "enum"),
    0x0C: ("presence", ">B", "enum"),
    0x0D: ("smoke", ">B", "bool"),
    0x10: ("space_left", ">H", "int"),
    0x11: ("capacity", ">H", "int"),
    0x20: ("edge_ref", ">H", "int"),
    0x21: ("verdict", ">B", "enum"),
    0x22: ("conf", ">B", "int"),
    0x30: ("cn0_drop_db", ">B", "int"),
    0x31: ("agc_drop", ">B", "int"),
    0x40: ("uptime_s", ">I", "int"),
    0x41: ("batt_pct", ">B", "int"),
    0x42: ("reset_reason", ">B", "int"),  # esp_reset_reason_t
    0x43: ("sensor_ok", ">B", "int"),     # bitmask, see nodes/firmware/shelter_node/config.h
    0x44: ("batt_mv", ">H", "int"),
}
FIELD_TAGS = {name: tag for tag, (name, _, _) in FIELDS.items()}


class FrameError(ValueError):
    """A frame that must be rejected. `reason` goes to the rejects log."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


@dataclass(frozen=True)
class Header:
    ver: int
    node_id: int
    key_id: int
    seq: int

    def pack(self) -> bytes:
        return HEADER.pack(self.ver, self.node_id, self.key_id, self.seq)


def nonce_for(h: Header) -> bytes:
    return struct.pack(">HBBII", h.node_id, h.key_id, DIR_UPLINK, 0, h.seq)


def parse_header(frame: bytes) -> Header:
    if len(frame) < HEADER.size + 1 + TAG_LEN:
        raise FrameError("too_short", f"{len(frame)} B")
    if len(frame) > MAX_FRAME:
        raise FrameError("too_long", f"{len(frame)} B")
    h = Header(*HEADER.unpack_from(frame))
    if h.ver != VERSION:
        raise FrameError("bad_version", str(h.ver))
    return h


def encode_payload(msg_type: str, fields: dict) -> bytes:
    if msg_type not in MSG_IDS:
        raise ValueError(f"unknown msg_type {msg_type!r}")
    out = bytearray([MSG_IDS[msg_type]])
    for name, value in fields.items():
        tag = FIELD_TAGS[name]
        _, fmt, kind = FIELDS[tag]
        if kind == "bool":
            raw = 1 if value else 0
        elif kind == "enum":
            raw = ENUMS[name].index(value)
        elif kind == "x10":
            raw = round(value * 10)
        else:
            raw = int(value)
        out.append(tag)
        out += struct.pack(fmt, raw)
    return bytes(out)


def decode_payload(plain: bytes) -> tuple[str, dict]:
    if not plain:
        raise FrameError("empty_payload")
    msg_type = MSG_TYPES.get(plain[0])
    if msg_type is None:
        raise FrameError("unknown_type", f"0x{plain[0]:02x}")
    fields: dict = {}
    i = 1
    while i < len(plain):
        tag = plain[i]
        if tag not in FIELDS:
            raise FrameError("unknown_field", f"0x{tag:02x}")
        name, fmt, kind = FIELDS[tag]
        size = struct.calcsize(fmt)
        if i + 1 + size > len(plain):
            raise FrameError("truncated_field", name)
        (raw,) = struct.unpack_from(fmt, plain, i + 1)
        if kind == "bool":
            value = bool(raw)
        elif kind == "enum":
            if raw >= len(ENUMS[name]):
                raise FrameError("bad_enum", f"{name}={raw}")
            value = ENUMS[name][raw]
        elif kind == "x10":
            value = raw / 10
        else:
            value = raw
        if name in fields:
            raise FrameError("duplicate_field", name)
        fields[name] = value
        i += 1 + size
    return msg_type, fields


def seal(key: bytes, node_id: int, key_id: int, seq: int, msg_type: str, fields: dict) -> bytes:
    """What a node does. Used by the simulator and tests; firmware mirrors it."""
    h = Header(VERSION, node_id, key_id, seq)
    aad = h.pack()
    frame = aad + ChaCha20Poly1305(key).encrypt(nonce_for(h), encode_payload(msg_type, fields), aad)
    if len(frame) > MAX_FRAME:
        raise ValueError(f"frame {len(frame)} B exceeds {MAX_FRAME} B LoRa budget")
    return frame


def open_frame(key: bytes, frame: bytes) -> tuple[Header, str, dict]:
    """Authenticate and decode. Raises FrameError on any failure."""
    h = parse_header(frame)
    aad = frame[: HEADER.size]
    try:
        plain = ChaCha20Poly1305(key).decrypt(nonce_for(h), frame[HEADER.size :], aad)
    except InvalidTag:
        raise FrameError("bad_tag") from None
    msg_type, fields = decode_payload(plain)
    return h, msg_type, fields

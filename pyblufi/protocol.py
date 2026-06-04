"""BluFi protocol packet builder and parser."""

import struct
from typing import Optional, Callable, Dict, Any, List
from .constants import (
    BLUFI_TYPE,
    BLUFI_CTRL_SUBTYPE,
    BLUFI_DATA_SUBTYPE,
    WIFI_OP_MODE,
    BLUFI_BUILD_TYPE,
    BLUFI_GET_TYPE,
    BLUFI_GET_SUBTYPE,
    BLUFI_TYPE_IS_CTRL,
    BLUFI_TYPE_IS_DATA,
    BLUFI_ERROR_DESCRIPTIONS,
)


class BlufiFrame:
    """Represents a parsed BluFi frame."""

    def __init__(
        self,
        type_subtype: int,
        sequence: int,
        length: int,
        payload: bytes,
    ):
        self.type_subtype = type_subtype
        self.sequence = sequence
        self.length = length
        self.payload = payload

    @property
    def frame_type(self) -> int:
        return BLUFI_GET_TYPE(self.type_subtype)

    @property
    def subtype(self) -> int:
        return BLUFI_GET_SUBTYPE(self.type_subtype)

    @property
    def is_ctrl(self) -> bool:
        return BLUFI_TYPE_IS_CTRL(self.type_subtype)

    @property
    def is_data(self) -> bool:
        return BLUFI_TYPE_IS_DATA(self.type_subtype)

    def __repr__(self) -> str:
        type_name = "CTRL" if self.is_ctrl else "DATA"
        return (
            f"BlufiFrame(type={type_name}, subtype=0x{self.subtype:02X}, "
            f"seq={self.sequence}, len={self.length})"
        )


class BlufiProtocol:
    """BluFi protocol packet builder and parser.

    Frame format: [TypeSubtype][0x00][Sequence][Length][Data...]
    - TypeSubtype: Combined byte (type in lower 2 bits, subtype in upper 6 bits)
    - 0x00: Reserved control byte
    - Sequence: Auto-incrementing (wraps at 256)
    - Length: Payload length (1 byte, max 255)
    - Data: Variable-length payload
    """

    def __init__(self) -> None:
        self._sequence = 0
        self._callbacks: Dict[str, Callable] = {}
        self._buffer: List[int] = []
        self.debug_mode = False

    def _get_next_sequence(self) -> int:
        seq = self._sequence
        self._sequence = (self._sequence + 1) % 256
        return seq

    def reset(self) -> None:
        """Reset protocol state (sequence, buffer)."""
        self._sequence = 0
        self._buffer = []

    def set_callback(self, event: str, callback: Callable) -> None:
        """Set a callback for protocol events."""
        self._callbacks[event] = callback

    def _emit(self, event: str, *args, **kwargs) -> None:
        """Emit a protocol event to registered callbacks."""
        if event in self._callbacks:
            try:
                self._callbacks[event](*args, **kwargs)
            except Exception as e:
                if self.debug_mode:
                    print(f"Callback error for {event}: {e}")

    def build_packet(
        self,
        frame_type: int,
        subtype: int,
        data: Optional[bytes] = None,
    ) -> bytes:
        """Build a BluFi packet.

        Args:
            frame_type: BLUFI_TYPE.CTRL or BLUFI_TYPE.DATA
            subtype: SubType value
            data: Optional payload bytes

        Returns:
            Complete packet as bytes
        """
        seq = self._get_next_sequence()
        payload = data or b""
        length = len(payload)

        if length > 255:
            raise ValueError(f"Payload too large: {length} (max 255)")

        type_subtype = BLUFI_BUILD_TYPE(frame_type, subtype)

        # [TypeSubtype][0x00][Sequence][Length][Data...]
        packet = struct.pack(">BBBB", type_subtype, 0x00, seq, length)
        if payload:
            packet += payload

        if self.debug_mode:
            print(f"[BLUFI BUILD] {frame_type=}, subtype=0x{subtype:02X}, seq={seq}, len={length}")
            print(f"  HEX: {packet.hex()}")

        return packet

    def parse_packet(self, data: bytes) -> Optional[BlufiFrame]:
        """Parse a received BluFi packet.

        Args:
            data: Raw packet bytes

        Returns:
            BlufiFrame or None if invalid
        """
        if len(data) < 4:
            return None

        type_subtype = data[0]
        # control = data[1]  # Reserved, always 0x00
        sequence = data[2]
        length = data[3]
        payload = data[4 : 4 + length]

        return BlufiFrame(
            type_subtype=type_subtype,
            sequence=sequence,
            length=length,
            payload=payload,
        )

    # ===== Convenience methods for building packets =====

    def get_version(self) -> bytes:
        """Build GET_VERSION control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_VERSION)

    def get_wifi_status(self) -> bytes:
        """Build GET_WIFI_STATUS control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_WIFI_STATUS)

    def get_wifi_list(self) -> bytes:
        """Build GET_WIFI_LIST control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_WIFI_LIST)

    def set_wifi_op_mode(self, mode: int) -> bytes:
        """Build SET_WIFI_OPMODE control packet.

        Args:
            mode: WIFI_OP_MODE value
        """
        return self.build_packet(
            BLUFI_TYPE.CTRL,
            BLUFI_CTRL_SUBTYPE.SET_WIFI_OPMODE,
            bytes([mode]),
        )

    def set_sta_mode(self) -> bytes:
        """Set WiFi to STA mode."""
        return self.set_wifi_op_mode(WIFI_OP_MODE.STA)

    def connect_ap(self) -> bytes:
        """Build CONN_TO_AP control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.CONN_TO_AP)

    def disconnect_ap(self) -> bytes:
        """Build DISCONN_FROM_AP control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.DISCONN_FROM_AP)

    def disconnect_ble(self) -> bytes:
        """Build DISCONNECT_BLE control packet."""
        return self.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.DISCONNECT_BLE)

    def set_ssid(self, ssid: str) -> bytes:
        """Build STA_SSID data packet."""
        return self.build_packet(
            BLUFI_TYPE.DATA,
            BLUFI_DATA_SUBTYPE.STA_SSID,
            ssid.encode("utf-8"),
        )

    def set_password(self, password: str) -> bytes:
        """Build STA_PASSWD data packet."""
        return self.build_packet(
            BLUFI_TYPE.DATA,
            BLUFI_DATA_SUBTYPE.STA_PASSWD,
            password.encode("utf-8"),
        )

    def send_custom_data(self, data: bytes) -> bytes:
        """Build CUSTOM_DATA data packet."""
        return self.build_packet(
            BLUFI_TYPE.DATA,
            BLUFI_DATA_SUBTYPE.CUSTOM_DATA,
            data,
        )

    def send_negotiation(self) -> bytes:
        """Build NEG negotiation data packet.

        Negotiation data: [frame_ctrl=0x00][version=0x01][sec_mode=0x07][check_type=0x01]
        """
        negotiate_data = bytes([0x00, 0x01, 0x07, 0x01])
        return self.build_packet(
            BLUFI_TYPE.DATA,
            BLUFI_DATA_SUBTYPE.NEG,
            negotiate_data,
        )

    @staticmethod
    def get_error_description(error_code: int) -> str:
        """Get human-readable error description."""
        return BLUFI_ERROR_DESCRIPTIONS.get(error_code, f"Unknown error (0x{error_code:02X})")

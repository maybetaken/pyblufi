"""Tests for pyblufi protocol module."""

import pytest
from pyblufi.protocol import BlufiProtocol, BlufiFrame
from pyblufi.constants import (
    BLUFI_TYPE,
    BLUFI_CTRL_SUBTYPE,
    BLUFI_DATA_SUBTYPE,
    WIFI_OP_MODE,
)


class TestBlufiProtocol:
    """Test BlufiProtocol packet building and parsing."""

    def test_build_packet_structure(self):
        """Test that build_packet creates correct frame structure."""
        protocol = BlufiProtocol()
        packet = protocol.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_WIFI_STATUS)

        # Should be at least 4 bytes: [type_subtype][0x00][seq][len]
        assert len(packet) >= 4
        assert packet[1] == 0x00  # Frame control is always 0x00
        assert packet[3] == 0x00  # Length is 0 for empty payload

    def test_build_packet_with_payload(self):
        """Test building a packet with payload data."""
        protocol = BlufiProtocol()
        data = b"test_ssid"
        packet = protocol.build_packet(
            BLUFI_TYPE.DATA, BLUFI_DATA_SUBTYPE.STA_SSID, data
        )

        assert len(packet) == 4 + len(data)
        assert packet[3] == len(data)  # Length field

    def test_build_ssid_packet(self):
        """Test building an SSID data packet."""
        protocol = BlufiProtocol()
        ssid = "Xiaomi_Jiang"
        packet = protocol.build_packet(
            BLUFI_TYPE.DATA, BLUFI_DATA_SUBTYPE.STA_SSID, ssid.encode("utf-8")
        )

        # Parse back and verify
        frame = protocol.parse_packet(packet)
        assert frame is not None
        assert frame.is_data
        assert frame.subtype == BLUFI_DATA_SUBTYPE.STA_SSID
        assert frame.payload.decode("utf-8") == ssid

    def test_build_password_packet(self):
        """Test building a password data packet."""
        protocol = BlufiProtocol()
        password = "14761720822"
        packet = protocol.build_packet(
            BLUFI_TYPE.DATA, BLUFI_DATA_SUBTYPE.STA_PASSWD, password.encode("utf-8")
        )

        frame = protocol.parse_packet(packet)
        assert frame is not None
        assert frame.payload.decode("utf-8") == password

    def test_build_wifi_opmode_packet(self):
        """Test building WiFi opmode control packet."""
        protocol = BlufiProtocol()
        packet = protocol.set_sta_mode()

        frame = protocol.parse_packet(packet)
        assert frame is not None
        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.SET_WIFI_OPMODE
        assert frame.payload == bytes([WIFI_OP_MODE.STA])

    def test_parse_packet_from_raw_bytes(self):
        """Test parsing a raw packet."""
        protocol = BlufiProtocol()
        # Raw: [type_subtype=0x09][frame_ctrl=0x00][seq=0x01][len=0x00]
        raw = bytes([0x09, 0x00, 0x01, 0x00])
        frame = protocol.parse_packet(raw)

        assert frame is not None
        assert frame.type_subtype == 0x09
        assert frame.sequence == 0x01
        assert frame.length == 0x00
        assert frame.payload == b""

    def test_sequence_increment(self):
        """Test that sequence numbers auto-increment."""
        protocol = BlufiProtocol()
        packet1 = protocol.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_VERSION)
        packet2 = protocol.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_VERSION)

        assert packet1[2] != packet2[2]  # Sequence should differ

    def test_sequence_wraps_at_256(self):
        """Test that sequence wraps at 256."""
        protocol = BlufiProtocol()
        protocol._sequence = 255

        packet1 = protocol.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_VERSION)
        assert packet1[2] == 255

        packet2 = protocol.build_packet(BLUFI_TYPE.CTRL, BLUFI_CTRL_SUBTYPE.GET_VERSION)
        assert packet2[2] == 0  # Wrapped

    def test_packet_too_large(self):
        """Test that oversized payload raises error."""
        protocol = BlufiProtocol()
        large_data = b"x" * 300

        with pytest.raises(ValueError, match="Payload too large"):
            protocol.build_packet(
                BLUFI_TYPE.DATA, BLUFI_DATA_SUBTYPE.STA_SSID, large_data
            )


class TestBlufiFrame:
    """Test BlufiFrame properties."""

    def test_frame_type_ctrl(self):
        """Test control frame type detection."""
        # (0x02 << 2) | 0x00 = 0x08 - CTRL frame, subtype 0x02
        frame = BlufiFrame(
            type_subtype=0x08,
            sequence=0,
            length=0,
            payload=b"",
        )
        assert frame.is_ctrl
        assert not frame.is_data

    def test_frame_type_data(self):
        """Test data frame type detection."""
        frame = BlufiFrame(
            type_subtype=0x09,  # Need DATA type
            sequence=0,
            length=0,
            payload=b"",
        )
        # Manually set to data type: (subtype << 2) | 0x01
        frame.type_subtype = (0x02 << 2) | 0x01  # DATA | STA_SSID
        assert frame.is_data
        assert not frame.is_ctrl

    def test_subtype_extraction(self):
        """Test subtype extraction from type_subtype byte."""
        # (subtype << 2) | type = (0x02 << 2) | 0x01 = 0x09
        frame = BlufiFrame(
            type_subtype=0x09,
            sequence=0,
            length=0,
            payload=b"",
        )
        assert frame.subtype == 0x02


class TestProtocolConvenienceMethods:
    """Test BlufiProtocol convenience methods."""

    def test_connect_ap(self):
        """Test CONN_TO_AP packet."""
        protocol = BlufiProtocol()
        packet = protocol.connect_ap()
        frame = protocol.parse_packet(packet)

        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.CONN_TO_AP

    def test_disconnect_ap(self):
        """Test DISCONN_FROM_AP packet."""
        protocol = BlufiProtocol()
        packet = protocol.disconnect_ap()
        frame = protocol.parse_packet(packet)

        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.DISCONN_FROM_AP

    def test_get_wifi_list(self):
        """Test GET_WIFI_LIST packet."""
        protocol = BlufiProtocol()
        packet = protocol.get_wifi_list()
        frame = protocol.parse_packet(packet)

        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.GET_WIFI_LIST

    def test_get_wifi_status(self):
        """Test GET_WIFI_STATUS packet."""
        protocol = BlufiProtocol()
        packet = protocol.get_wifi_status()
        frame = protocol.parse_packet(packet)

        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.GET_WIFI_STATUS

    def test_get_version(self):
        """Test GET_VERSION packet."""
        protocol = BlufiProtocol()
        packet = protocol.get_version()
        frame = protocol.parse_packet(packet)

        assert frame.is_ctrl
        assert frame.subtype == BLUFI_CTRL_SUBTYPE.GET_VERSION

#!/usr/bin/env python3
"""Tests for pyblufi WiFi list and report parsing."""

import pytest
from pyblufi import BlufiClient, WifiNetwork


class TestWifiListParsing:
    """Test WiFi list payload parsing."""

    def test_parse_wifi_list_with_prefix(self):
        """Test parsing WiFi list with 2-byte total length prefix."""
        client = BlufiClient()

        # Build payload: [total_len_hi][total_len_lo][entry_len][rssi][ssid...]
        # Entry: CMCC-801, RSSI -70 (0xBA)
        ssid = "CMCC-801"
        entry_len = 1 + len(ssid)  # rssi + ssid
        payload = bytes([0xF6, 0x00, entry_len, 0xBA]) + ssid.encode("utf-8")

        client._parse_wifi_list(payload)

        assert len(client._wifi_list) == 1
        assert client._wifi_list[0].ssid == "CMCC-801"
        assert client._wifi_list[0].rssi == -70

    def test_parse_wifi_list_multiple_entries(self):
        """Test parsing multiple WiFi entries."""
        client = BlufiClient()

        # Two entries
        ssid1 = "Net1"
        ssid2 = "Net2"
        entry1 = bytes([1 + len(ssid1), 0xD4]) + ssid1.encode("utf-8")  # RSSI = -44
        entry2 = bytes([1 + len(ssid2), 0xBA]) + ssid2.encode("utf-8")  # RSSI = -70
        payload = bytes([0xF6, 0x00]) + entry1 + entry2

        client._parse_wifi_list(payload)

        assert len(client._wifi_list) == 2
        assert client._wifi_list[0].ssid == "Net1"
        assert client._wifi_list[0].rssi == -44
        assert client._wifi_list[1].ssid == "Net2"
        assert client._wifi_list[1].rssi == -70

    def test_parse_wifi_list_empty(self):
        """Test parsing empty WiFi list."""
        client = BlufiClient()
        client._parse_wifi_list(b"")
        assert client._wifi_list == []

    def test_parse_wifi_list_only_prefix(self):
        """Test parsing payload with only prefix bytes."""
        client = BlufiClient()
        client._parse_wifi_list(bytes([0xF6, 0x00]))
        assert client._wifi_list == []

    def test_parse_wifi_list_short_payload(self):
        """Test parsing very short payload."""
        client = BlufiClient()
        client._parse_wifi_list(bytes([0x01]))
        assert client._wifi_list == []


class TestWifiReportParsing:
    """Test WiFi status report payload parsing."""

    def test_parse_wifi_report_connecting(self):
        """Test parsing connecting status."""
        client = BlufiClient()

        # op_mode=1 (STA), sta_conn_status=2 (connecting), softap=0
        payload = bytes([0x01, 0x02, 0x00])
        client._parse_wifi_report(payload)

        assert client._wifi_status is not None
        assert client._wifi_status.op_mode == 1
        assert client._wifi_status.sta_conn_status == 2
        assert client._wifi_status.sta_ssid == ""

    def test_parse_wifi_report_with_ssid(self):
        """Test parsing report with SSID TLV."""
        client = BlufiClient()

        # Base: op_mode=1, status=0 (success), softap=0
        # TLV: type=0x02 (SSID), len=0x0C, data="Xiaomi_Jiang"
        ssid = "Xiaomi_Jiang"
        tlv = bytes([0x02, len(ssid)]) + ssid.encode("utf-8")
        payload = bytes([0x01, 0x00, 0x00]) + tlv

        client._parse_wifi_report(payload)

        assert client._wifi_status is not None
        assert client._wifi_status.sta_ssid == ssid

    def test_parse_wifi_report_with_bssid(self):
        """Test parsing report with BSSID TLV."""
        client = BlufiClient()

        # TLV: type=0x01 (BSSID), len=6
        bssid_bytes = bytes([0xA4, 0x39, 0xB3, 0xB6, 0xDA, 0xC3])
        tlv = bytes([0x01, 0x06]) + bssid_bytes
        payload = bytes([0x01, 0x00, 0x00]) + tlv

        client._parse_wifi_report(payload)

        assert client._wifi_status is not None
        assert client._wifi_status.sta_bssid == "A4:39:B3:B6:DA:C3"

    def test_parse_wifi_report_multiple_tlvs(self):
        """Test parsing report with multiple TLVs."""
        client = BlufiClient()

        # TLV1: BSSID
        bssid_bytes = bytes([0xA4, 0x39, 0xB3, 0xB6, 0xDA, 0xC3])
        tlv_bssid = bytes([0x01, 0x06]) + bssid_bytes

        # TLV2: SSID
        ssid = "Xiaomi_Jiang"
        tlv_ssid = bytes([0x02, len(ssid)]) + ssid.encode("utf-8")

        payload = bytes([0x01, 0x00, 0x00]) + tlv_bssid + tlv_ssid

        client._parse_wifi_report(payload)

        assert client._wifi_status is not None
        assert client._wifi_status.sta_bssid == "A4:39:B3:B6:DA:C3"
        assert client._wifi_status.sta_ssid == ssid

    def test_parse_wifi_report_short_payload(self):
        """Test parsing report with too-short payload."""
        client = BlufiClient()
        client._parse_wifi_report(bytes([0x01, 0x00]))
        assert client._wifi_status is None

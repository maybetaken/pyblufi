#!/usr/bin/env python3
"""Tests for pyblufi client module."""

import pytest
from pyblufi import BlufiClient, WifiStatus, WifiNetwork
from pyblufi.constants import WIFI_STATUS


class TestWifiStatus:
    """Test WifiStatus dataclass."""

    def test_wifi_status_creation(self):
        """Test creating a WifiStatus object."""
        status = WifiStatus(
            op_mode=1,
            sta_conn_status=0,
            softap_conn_num=0,
            sta_bssid="A4:39:B3:B6:DA:C3",
            sta_ssid="Xiaomi_Jiang",
            sta_ip="",
        )
        assert status.op_mode == 1
        assert status.sta_conn_status == 0
        assert status.sta_ssid == "Xiaomi_Jiang"

    def test_wifi_status_empty_ip(self):
        """Test WifiStatus with empty IP."""
        status = WifiStatus(
            op_mode=1,
            sta_conn_status=0,
            softap_conn_num=0,
            sta_bssid="",
            sta_ssid="",
            sta_ip="",
        )
        assert status.sta_ip == ""
        assert status.sta_ssid == ""


class TestWifiNetwork:
    """Test WifiNetwork dataclass."""

    def test_wifi_network_creation(self):
        """Test creating a WifiNetwork object."""
        network = WifiNetwork(ssid="Xiaomi_Jiang", rssi=-44)
        assert network.ssid == "Xiaomi_Jiang"
        assert network.rssi == -44

    def test_wifi_network_negative_rssi(self):
        """Test WifiNetwork with strong signal."""
        network = WifiNetwork(ssid="CMCC-801", rssi=-70)
        assert network.rssi < 0


class TestBlufiClient:
    """Test BlufiClient basic functionality."""

    def test_client_creation(self):
        """Test creating a BlufiClient."""
        client = BlufiClient(debug=False)
        assert client is not None
        assert not client.debug

    def test_client_creation_debug(self):
        """Test creating a BlufiClient with debug mode."""
        client = BlufiClient(debug=True)
        assert client.debug is True

    def test_initial_state(self):
        """Test initial client state."""
        client = BlufiClient()
        assert not client._connected
        assert client._write_char is None
        assert client._notify_char is None
        assert client._wifi_list == []
        assert client._wifi_status is None

    def test_version_initial_state(self):
        """Test version is None initially."""
        client = BlufiClient()
        assert client._version is None


class TestWifiStatusConstants:
    """Test WiFi status constants."""

    def test_status_values(self):
        """Test WiFi status enum values."""
        assert WIFI_STATUS.STA_CONN_SUCCESS == 0x00
        assert WIFI_STATUS.STA_CONN_FAIL == 0x01
        assert WIFI_STATUS.STA_CONN_CONNECTING == 0x02
        assert WIFI_STATUS.STA_CONN_NO_IP == 0x03

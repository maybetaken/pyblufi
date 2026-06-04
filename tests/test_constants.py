#!/usr/bin/env python3
"""Tests for pyblufi constants and utility functions."""

from pyblufi.constants import (
    BLUFI_TYPE,
    BLUFI_CTRL_SUBTYPE,
    BLUFI_DATA_SUBTYPE,
    BLUFI_BUILD_TYPE,
    BLUFI_GET_TYPE,
    BLUFI_GET_SUBTYPE,
    WIFI_OP_MODE,
    WIFI_AUTH_MODE,
    WIFI_STATUS,
)


class TestTypeBuilding:
    """Test BLUFI type building functions."""

    def test_build_type_ctrl(self):
        """Test building control type."""
        # (0x00 << 2) | 0x00 = 0x00
        assert BLUFI_BUILD_TYPE(0x00, 0x00) == 0x00

    def test_build_type_data(self):
        """Test building data type."""
        # (0x02 << 2) | 0x01 = 0x09
        assert BLUFI_BUILD_TYPE(0x01, 0x02) == 0x09

    def test_get_type(self):
        """Test extracting type from combined byte."""
        assert BLUFI_GET_TYPE(0x09) == 0x01
        assert BLUFI_GET_TYPE(0x00) == 0x00

    def test_get_subtype(self):
        """Test extracting subtype from combined byte."""
        assert BLUFI_GET_SUBTYPE(0x09) == 0x02
        assert BLUFI_GET_SUBTYPE(0x00) == 0x00


class TestConstants:
    """Test constant values."""

    def test_ctrl_subtypes(self):
        """Test control subtype values."""
        assert BLUFI_CTRL_SUBTYPE.ACK == 0x00
        assert BLUFI_CTRL_SUBTYPE.GET_WIFI_STATUS == 0x05
        assert BLUFI_CTRL_SUBTYPE.GET_WIFI_LIST == 0x09

    def test_data_subtypes(self):
        """Test data subtype values."""
        assert BLUFI_DATA_SUBTYPE.NEG == 0x00
        assert BLUFI_DATA_SUBTYPE.STA_SSID == 0x02
        assert BLUFI_DATA_SUBTYPE.WIFI_REP == 0x0F
        assert BLUFI_DATA_SUBTYPE.CUSTOM_DATA == 0x13

    def test_wifi_op_modes(self):
        """Test WiFi operation mode values."""
        assert WIFI_OP_MODE.NULL == 0x00
        assert WIFI_OP_MODE.STA == 0x01
        assert WIFI_OP_MODE.SOFTAP == 0x02
        assert WIFI_OP_MODE.SOFTAP_STA == 0x03

    def test_wifi_status(self):
        """Test WiFi status values."""
        assert WIFI_STATUS.STA_CONN_SUCCESS == 0x00
        assert WIFI_STATUS.STA_CONN_FAIL == 0x01
        assert WIFI_STATUS.STA_CONN_CONNECTING == 0x02
        assert WIFI_STATUS.STA_CONN_NO_IP == 0x03

    def test_wifi_auth_modes(self):
        """Test WiFi authentication mode values."""
        assert WIFI_AUTH_MODE.OPEN == 0x00
        assert WIFI_AUTH_MODE.WPA2_PSK == 0x03
        assert WIFI_AUTH_MODE.WPA3_PSK == 0x06

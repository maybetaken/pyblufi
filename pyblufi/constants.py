"""BluFi protocol constants based on ESP-IDF implementation."""

from enum import IntEnum

# ===== Frame Type =====
BLUFI_TYPE_MASK = 0x03
BLUFI_SUBTYPE_MASK = 0xFC
BLUFI_SUBTYPE_SHIFT = 2


def BLUFI_BUILD_TYPE(type_val: int, subtype: int) -> int:
    """Build the type+subtype byte: (subtype << 2) | type"""
    return (subtype << BLUFI_SUBTYPE_SHIFT) | (type_val & BLUFI_TYPE_MASK)


def BLUFI_GET_TYPE(type_subtype: int) -> int:
    """Extract type from combined byte."""
    return type_subtype & BLUFI_TYPE_MASK


def BLUFI_GET_SUBTYPE(type_subtype: int) -> int:
    """Extract subtype from combined byte."""
    return (type_subtype & BLUFI_SUBTYPE_MASK) >> BLUFI_SUBTYPE_SHIFT


def BLUFI_TYPE_IS_CTRL(type_subtype: int) -> bool:
    return BLUFI_GET_TYPE(type_subtype) == BLUFI_TYPE.CTRL


def BLUFI_TYPE_IS_DATA(type_subtype: int) -> bool:
    return BLUFI_GET_TYPE(type_subtype) == BLUFI_TYPE.DATA


class BLUFI_TYPE(IntEnum):
    """Frame types."""
    CTRL = 0x0
    DATA = 0x1


class BLUFI_CTRL_SUBTYPE(IntEnum):
    """Control frame subtypes."""
    ACK = 0x00
    SET_SEC_MODE = 0x01
    SET_WIFI_OPMODE = 0x02
    CONN_TO_AP = 0x03
    DISCONN_FROM_AP = 0x04
    GET_WIFI_STATUS = 0x05
    DEAUTHENTICATE_STA = 0x06
    GET_VERSION = 0x07
    DISCONNECT_BLE = 0x08
    GET_WIFI_LIST = 0x09


class BLUFI_DATA_SUBTYPE(IntEnum):
    """Data frame subtypes."""
    NEG = 0x00
    STA_BSSID = 0x01
    STA_SSID = 0x02
    STA_PASSWD = 0x03
    SOFTAP_SSID = 0x04
    SOFTAP_PASSWD = 0x05
    SOFTAP_MAX_CONN_NUM = 0x06
    SOFTAP_AUTH_MODE = 0x07
    SOFTAP_CHANNEL = 0x08
    USERNAME = 0x09
    CA = 0x0a
    CLIENT_CERT = 0x0b
    SERVER_CERT = 0x0c
    CLIENT_PRIV_KEY = 0x0d
    SERVER_PRIV_KEY = 0x0e
    WIFI_REP = 0x0f
    REPLY_VERSION = 0x10
    WIFI_LIST = 0x11
    ERROR_INFO = 0x12
    CUSTOM_DATA = 0x13
    STA_MAX_CONN_RETRY = 0x14
    STA_CONN_END_REASON = 0x15
    STA_CONN_RSSI = 0x16


class WIFI_OP_MODE(IntEnum):
    """WiFi operation modes."""
    NULL = 0x00
    STA = 0x01
    SOFTAP = 0x02
    SOFTAP_STA = 0x03


class WIFI_AUTH_MODE(IntEnum):
    """WiFi authentication modes."""
    OPEN = 0x00
    WEP = 0x01
    WPA_PSK = 0x02
    WPA2_PSK = 0x03
    WPA_WPA2_PSK = 0x04
    WPA2_ENTERPRISE = 0x05
    WPA3_PSK = 0x06
    WPA2_WPA3_PSK = 0x07


class WIFI_STATUS(IntEnum):
    """WiFi connection status."""
    STA_CONN_SUCCESS = 0x00
    STA_CONN_FAIL = 0x01
    STA_CONN_CONNECTING = 0x02
    STA_CONN_NO_IP = 0x03


class SECURITY_MODE(IntEnum):
    """Security modes."""
    NO_SECURITY = 0x00
    CHECKSUM = 0x01
    DATA_ENCRYPTION = 0x02


# ===== BluFi Service and Characteristic UUIDs =====
# Standard ESP-IDF BluFi UUIDs
BLUFI_SERVICE_UUID = "0000FFFF-0000-1000-8000-00805F9B34FB"
BLUFI_WRITE_UUID = "0000FF01-0000-1000-8000-00805F9B34FB"
BLUFI_NOTIFY_UUID = "0000FF02-0000-1000-8000-00805F9B34FB"

# Alternative UUIDs used by some implementations
BLUFI_SERVICE_UUID_ALT = "55535343-FE7D-4AE5-8FA9-9FAFD205E455"
BLUFI_WRITE_UUID_ALT = "49535343-8841-43F4-A8D4-ECBE34729BB3"
BLUFI_NOTIFY_UUID_ALT = "49535343-1E4D-4BD9-BA61-23C647249616"


class WIFI_REASON(IntEnum):
    """WiFi disconnect reasons."""
    WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT = 15
    WIFI_REASON_NO_AP_FOUND = 201
    WIFI_REASON_HANDSHAKE_TIMEOUT = 204
    WIFI_REASON_CONNECTION_FAIL = 205


# Error descriptions
BLUFI_ERROR_DESCRIPTIONS = {
    0x00: "Success",
    0x01: "Negotiation failed",
    0x02: "Checksum failed",
    0x03: "Decryption failed",
    0x04: "Invalid packet format",
    0x05: "Unsupported security mode",
    0x06: "Sequence number error",
    0x07: "Data length error",
    0x08: "Operation failed",
    0x09: "Out of memory",
    0x0A: "Invalid parameter",
    0x0B: "WiFi connection failed",
    0x0C: "WiFi disconnect failed",
    0x0D: "Get WiFi list failed",
    0x0E: "Get WiFi status failed",
    0x0F: "Unknown error",
}

"""BluFi BLE client using bleak."""

import asyncio
import time
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass

try:
    from bleak import BleakClient, BleakScanner
    from bleak.backends.device import BLEDevice
except ImportError:
    BleakClient = None  # type: ignore
    BleakScanner = None  # type: ignore
    BLEDevice = None  # type: ignore

from .protocol import BlufiProtocol, BlufiFrame
from .constants import (
    BLUFI_TYPE,
    BLUFI_CTRL_SUBTYPE,
    BLUFI_DATA_SUBTYPE,
    WIFI_OP_MODE,
    WIFI_STATUS,
    BLUFI_SERVICE_UUID,
    BLUFI_WRITE_UUID,
    BLUFI_NOTIFY_UUID,
    BLUFI_SERVICE_UUID_ALT,
    BLUFI_WRITE_UUID_ALT,
    BLUFI_NOTIFY_UUID_ALT,
)


@dataclass
class WifiStatus:
    """WiFi connection status."""
    op_mode: int
    sta_conn_status: int
    softap_conn_num: int
    sta_bssid: str
    sta_ssid: str
    sta_ip: str


@dataclass
class WifiNetwork:
    """Discovered WiFi network."""
    ssid: str
    rssi: int


class BlufiClient:
    """BluFi BLE client for ESP32 WiFi provisioning.

    Usage:
        client = BlufiClient()
        await client.connect("AA:BB:CC:DD:EE:FF")
        await client.set_sta_mode()
        await client.set_ssid("MyWiFi")
        await client.set_password("secret")
        await client.connect_to_ap()
        status = await client.wait_for_wifi_status()
        await client.disconnect()
    """

    def __init__(self, debug: bool = False):
        self.debug = debug
        self._protocol = BlufiProtocol()
        self._protocol.debug_mode = debug

        self._client: Optional[BleakClient] = None
        self._connected = False
        self._write_char: Optional[str] = None
        self._notify_char: Optional[str] = None

        # Encryption state (for devices that require it)
        self._encryption_active = False
        self._encryption_key: Optional[bytes] = None
        self._security_mode = 0

        # Response tracking
        self._pending_responses: Dict[str, asyncio.Future] = {}
        self._wifi_status: Optional[WifiStatus] = None
        self._wifi_list: List[WifiNetwork] = []
        self._version: Optional[str] = None

        # Callbacks
        self.on_wifi_status: Optional[Callable[[WifiStatus], None]] = None
        self.on_wifi_list: Optional[Callable[[List[WifiNetwork]], None]] = None
        self.on_version: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_log: Optional[Callable[[str], None]] = None

    def _log(self, message: str) -> None:
        if self.debug:
            print(f"[BLUFI] {message}")
        if self.on_log:
            self.on_log(message)

    def _handle_error(self, message: str) -> None:
        self._log(f"ERROR: {message}")
        if self.on_error:
            self.on_error(message)

    # ===== BLE Connection =====

    async def scan(self, timeout: float = 5.0) -> List[BLEDevice]:
        """Scan for BLE devices.

        Returns:
            List of discovered BLE devices.
        """
        if BleakScanner is None:
            raise RuntimeError("bleak is not installed. Run: pip install bleak")

        self._log(f"Scanning for BLE devices (timeout={timeout}s)...")
        devices = await BleakScanner.discover(timeout=timeout)
        return devices

    async def scan_for_device(
        self,
        name_filter: str = "BLUFI",
        timeout: float = 10.0,
    ) -> Optional[BLEDevice]:
        """Scan for a specific BluFi device by name.

        Args:
            name_filter: Device name substring to match
            timeout: Scan timeout in seconds

        Returns:
            BLEDevice or None if not found
        """
        self._log(f"Scanning for device matching '{name_filter}'...")
        devices = await self.scan(timeout=timeout)

        for device in devices:
            if device.name and name_filter.upper() in device.name.upper():
                self._log(f"Found device: {device.name} ({device.address})")
                return device

        self._log(f"No device matching '{name_filter}' found")
        return None

    async def connect(self, address: str, timeout: float = 10.0) -> bool:
        """Connect to a BluFi device.

        Args:
            address: BLE device address (MAC)
            timeout: Connection timeout in seconds

        Returns:
            True if connected successfully
        """
        if BleakClient is None:
            raise RuntimeError("bleak is not installed. Run: pip install bleak")

        self._log(f"Connecting to {address}...")

        self._client = BleakClient(address, timeout=timeout)
        try:
            await self._client.connect()
            self._connected = True
            self._log("Connected successfully")

            # Discover characteristics
            await self._discover_characteristics()

            # Start notifications
            await self._start_notifications()

            return True
        except Exception as e:
            self._handle_error(f"Connection failed: {e}")
            return False

    async def _discover_characteristics(self) -> None:
        """Discover BluFi service and characteristics."""
        if not self._client:
            return

        for service in self._client.services:
            service_uuid = service.uuid.upper()
            self._log(f"  Service: {service_uuid}")
            for char in service.characteristics:
                self._log(f"    Char: {char.uuid.upper()} props={char.properties}")
            if service_uuid in (
                BLUFI_SERVICE_UUID.upper(),
                BLUFI_SERVICE_UUID_ALT.upper(),
            ):
                self._log(f"Found BluFi service: {service.uuid}")
                for char in service.characteristics:
                    char_uuid = char.uuid.upper()
                    if char_uuid in (
                        BLUFI_WRITE_UUID.upper(),
                        BLUFI_WRITE_UUID_ALT.upper(),
                    ):
                        self._write_char = char.uuid
                        self._log(f"Found write characteristic: {char.uuid} props={char.properties}")
                    if char_uuid in (
                        BLUFI_NOTIFY_UUID.upper(),
                        BLUFI_NOTIFY_UUID_ALT.upper(),
                    ):
                        self._notify_char = char.uuid
                        self._log(f"Found notify characteristic: {char.uuid} props={char.properties}")
                break

        if not self._write_char:
            raise RuntimeError("BluFi write characteristic not found")
        if not self._notify_char:
            raise RuntimeError("BluFi notify characteristic not found")

    async def _start_notifications(self) -> None:
        """Start listening for notifications."""
        if not self._client or not self._notify_char:
            return

        def notification_handler(sender: Any, data: bytearray) -> None:
            self._on_notification(data)

        await self._client.start_notify(self._notify_char, notification_handler)
        self._log("Notifications started")

    async def disconnect(self) -> None:
        """Disconnect from the device."""
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._connected = False
        self._write_char = None
        self._notify_char = None
        self._protocol.reset()
        self._log("Disconnected")

    def _on_notification(self, data: bytearray) -> None:
        """Handle incoming BLE notification."""
        # Decrypt payload if encryption is active
        decrypted = self._decrypt(bytes(data))
        # Always log raw data for debugging
        print(f"[BLUFI RAW] Notification: {decrypted.hex()}")
        try:
            frame = self._protocol.parse_packet(decrypted)
            if frame is None:
                self._log("Failed to parse notification")
                return
            self._log(f"Parsed: {frame}")
            self._dispatch_frame(frame)
        except Exception as e:
            self._handle_error(f"Notification handling error: {e}")

    def _dispatch_frame(self, frame: BlufiFrame) -> None:
        """Dispatch parsed frame to appropriate handler."""
        if frame.is_ctrl:
            self._handle_ctrl_frame(frame)
        elif frame.is_data:
            self._handle_data_frame(frame)

    def _handle_ctrl_frame(self, frame: BlufiFrame) -> None:
        """Handle control frame response."""
        if frame.subtype == BLUFI_CTRL_SUBTYPE.ACK:
            self._log("Received ACK")
            self._resolve_pending("ack", True)
        elif frame.subtype == BLUFI_CTRL_SUBTYPE.GET_WIFI_STATUS:
            self._log("WiFi status request acknowledged")
        elif frame.subtype == BLUFI_CTRL_SUBTYPE.GET_WIFI_LIST:
            self._log("WiFi list request acknowledged")
        elif frame.subtype == BLUFI_CTRL_SUBTYPE.GET_VERSION:
            self._log("Version request acknowledged")
        else:
            self._log(f"Unhandled control frame: subtype=0x{frame.subtype:02X}")

    def _handle_data_frame(self, frame: BlufiFrame) -> None:
        """Handle data frame."""
        if frame.subtype == BLUFI_DATA_SUBTYPE.NEG:
            self._log("Negotiation response received")
            self._handle_negotiation_response(frame.payload)
            self._resolve_pending("negotiation", True)
        elif frame.subtype == BLUFI_DATA_SUBTYPE.WIFI_LIST:
            self._parse_wifi_list(frame.payload)
            self._resolve_pending("wifi_list", self._wifi_list)
        elif frame.subtype == BLUFI_DATA_SUBTYPE.WIFI_REP:
            self._parse_wifi_report(frame.payload)
            self._resolve_pending("wifi_status", self._wifi_status)
        elif frame.subtype == BLUFI_DATA_SUBTYPE.REPLY_VERSION:
            self._parse_version(frame.payload)
            self._resolve_pending("version", self._version)
        elif frame.subtype == BLUFI_DATA_SUBTYPE.ERROR_INFO:
            if frame.payload:
                error_code = frame.payload[0]
                desc = self._protocol.get_error_description(error_code)
                self._handle_error(f"Device error: {desc}")
        else:
            self._log(f"Unhandled data frame: subtype=0x{frame.subtype:02X}")

    # ===== Encryption support =====

    def _handle_negotiation_response(self, payload: bytes) -> None:
        """Handle NEG response to detect if encryption is required.

        ESP-IDF BluFi negotiation payload:
        - byte 0: frame control
        - byte 1: version
        - byte 2: security mode (bitmask)
          - bit 0: checksum
          - bit 1: data encryption
          - bit 2: reserved
        """
        if len(payload) < 3:
            self._log("Negotiation response too short, assuming no encryption")
            return

        self._security_mode = payload[2]
        self._log(f"Security mode: 0x{self._security_mode:02X}")

        if self._security_mode & 0x02:
            self._log("Device requires encryption (not yet implemented)")
            self._encryption_active = True
        else:
            self._log("Device does not require encryption")
            self._encryption_active = False

    def _encrypt(self, data: bytes) -> bytes:
        """Encrypt outgoing payload if encryption is active.

        Currently a placeholder. Full AES-128-CBC support would require
        key derivation via ECDH.
        """
        if not self._encryption_active:
            return data
        self._log("Encryption active but not implemented — sending plaintext")
        return data

    def _decrypt(self, data: bytes) -> bytes:
        """Decrypt incoming payload if encryption is active.

        Currently a placeholder. Full AES-128-CBC support would require
        key derivation via ECDH.
        """
        if not self._encryption_active:
            return data
        self._log("Encryption active but not implemented — returning as-is")
        return data

    def _resolve_pending(self, key: str, value: Any) -> None:
        """Resolve a pending future response."""
        future = self._pending_responses.pop(key, None)
        if future and not future.done():
            future.set_result(value)

    # ===== Send methods =====

    async def _send(self, packet: bytes) -> None:
        """Send a BluFi packet via BLE."""
        if not self._client or not self._write_char:
            raise RuntimeError("Not connected")

        # Encrypt payload if encryption is active
        encrypted_packet = self._encrypt(packet)
        print(f"[BLUFI TX] {encrypted_packet.hex()}")

        # Try write with response first (more reliable on macOS)
        try:
            await self._client.write_gatt_char(self._write_char, encrypted_packet, response=True)
        except Exception as e:
            print(f"[BLUFI TX] Write with response failed: {e}, trying without response...")
            await self._client.write_gatt_char(self._write_char, encrypted_packet, response=False)

    async def _send_and_wait(
        self,
        packet: bytes,
        response_key: str,
        timeout: float = 10.0,
    ) -> Any:
        """Send a packet and wait for a specific response."""
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending_responses[response_key] = future

        await self._send(packet)

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending_responses.pop(response_key, None)
            raise TimeoutError(f"No response for '{response_key}' within {timeout}s")

    # ===== Public API =====

    async def get_version(self) -> str:
        """Request device version."""
        packet = self._protocol.get_version()
        result = await self._send_and_wait(packet, "version", timeout=5.0)
        return result if result else ""

    async def get_wifi_status(self) -> Optional[WifiStatus]:
        """Request current WiFi status."""
        packet = self._protocol.get_wifi_status()
        result = await self._send_and_wait(packet, "wifi_status", timeout=5.0)
        return result if isinstance(result, WifiStatus) else None

    async def get_wifi_list(self) -> List[WifiNetwork]:
        """Request nearby WiFi list."""
        packet = self._protocol.get_wifi_list()
        result = await self._send_and_wait(packet, "wifi_list", timeout=15.0)
        if isinstance(result, list):
            return result
        return []

    async def set_wifi_op_mode(self, mode: int) -> None:
        """Set WiFi operation mode.

        Args:
            mode: WIFI_OP_MODE value
        """
        packet = self._protocol.set_wifi_op_mode(mode)
        await self._send(packet)

    async def set_sta_mode(self) -> None:
        """Set WiFi to STA mode."""
        await self.set_wifi_op_mode(WIFI_OP_MODE.STA)

    async def set_ssid(self, ssid: str) -> None:
        """Set WiFi SSID."""
        packet = self._protocol.set_ssid(ssid)
        await self._send(packet)

    async def set_password(self, password: str) -> None:
        """Set WiFi password."""
        packet = self._protocol.set_password(password)
        await self._send(packet)

    async def connect_to_ap(self) -> None:
        """Trigger connect to AP."""
        packet = self._protocol.connect_ap()
        await self._send(packet)

    async def disconnect_from_ap(self) -> None:
        """Trigger disconnect from AP."""
        packet = self._protocol.disconnect_ap()
        await self._send(packet)

    async def send_custom_data(self, data: bytes) -> None:
        """Send custom data."""
        packet = self._protocol.send_custom_data(data)
        await self._send(packet)

    async def negotiate(self) -> bool:
        """Send negotiation request.

        Returns:
            True if negotiation succeeded
        """
        packet = self._protocol.send_negotiation()
        try:
            result = await self._send_and_wait(packet, "negotiation", timeout=5.0)
            return bool(result)
        except TimeoutError:
            return False

    async def disconnect_ble(self) -> None:
        """Send disconnect BLE command."""
        packet = self._protocol.disconnect_ble()
        await self._send(packet)

    async def wait_for_wifi_status(
        self,
        timeout: float = 30.0,
    ) -> Optional[WifiStatus]:
        """Wait for WiFi connection status.

        Polls the device until connected or timeout.

        Args:
            timeout: Maximum wait time in seconds

        Returns:
            WifiStatus or None if timeout
        """
        start = time.time()
        while time.time() - start < timeout:
            status = await self.get_wifi_status()
            if status and status.sta_conn_status == WIFI_STATUS.STA_CONN_SUCCESS:
                return status
            await asyncio.sleep(1.0)
        return None

    # ===== Parsing =====

    def _parse_wifi_report(self, payload: bytes) -> None:
        """Parse WiFi status report payload."""
        if len(payload) < 3:
            return

        op_mode = payload[0]
        sta_conn_status = payload[1]
        softap_conn_num = payload[2]

        sta_bssid = ""
        sta_ssid = ""
        sta_ip = ""

        # ESP-IDF sends additional TLV data after the first 3 bytes.
        # Parse it if present, but keep defaults if not.
        offset = 3
        while offset + 2 < len(payload):
            tlv_type = payload[offset]
            tlv_len = payload[offset + 1]
            offset += 2
            if offset + tlv_len > len(payload):
                break
            tlv_data = payload[offset : offset + tlv_len]
            offset += tlv_len

            if tlv_type == 0x01:  # STA_BSSID
                sta_bssid = ":".join(f"{b:02X}" for b in tlv_data)
            elif tlv_type == 0x02:  # STA_SSID
                sta_ssid = tlv_data.decode("utf-8", errors="replace")
            elif tlv_type == 0x03:  # IP address
                if len(tlv_data) == 4:
                    sta_ip = ".".join(str(b) for b in tlv_data)

        self._wifi_status = WifiStatus(
            op_mode=op_mode,
            sta_conn_status=sta_conn_status,
            softap_conn_num=softap_conn_num,
            sta_bssid=sta_bssid,
            sta_ssid=sta_ssid,
            sta_ip=sta_ip,
        )

        if self.on_wifi_status:
            self.on_wifi_status(self._wifi_status)

    def _parse_wifi_list(self, payload: bytes) -> None:
        """Parse WiFi scan list payload."""
        networks: List[WifiNetwork] = []
        offset = 0

        # ESP-IDF BluFi sends a 2-byte total length prefix before WiFi entries.
        # Skip it if the payload is long enough.
        if len(payload) >= 2:
            offset = 2

        while offset < len(payload):
            # Each entry: [length][rssi][ssid_bytes...]
            entry_len = payload[offset]
            offset += 1

            if entry_len == 0:
                break

            if offset + entry_len > len(payload) + 1:
                break
            
            if offset >= len(payload):
                break

            rssi = payload[offset] - 256 if payload[offset] > 127 else payload[offset]
            offset += 1

            ssid_len = entry_len - 1
            if ssid_len < 0 or offset + ssid_len > len(payload):
                break
            ssid = payload[offset : offset + ssid_len].decode("utf-8", errors="replace")
            offset += ssid_len

            networks.append(WifiNetwork(ssid=ssid, rssi=rssi))

        self._wifi_list = networks

        if self.on_wifi_list:
            self.on_wifi_list(networks)

    def _parse_version(self, payload: bytes) -> None:
        """Parse version response payload."""
        if len(payload) >= 2:
            self._version = f"{payload[0]}.{payload[1]}"

        if self.on_version and self._version:
            self.on_version(self._version)

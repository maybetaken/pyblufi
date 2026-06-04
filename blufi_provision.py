#!/usr/bin/env python3
"""
Interactive BluFi WiFi Provisioning Script

Scans for BluFi devices, connects, lists nearby WiFi networks,
lets user pick one with password, sends credentials, and shows
connection status notifications.

Usage:
    python3 blufi_provision.py
"""

import asyncio
import sys
from typing import List, Optional

from bleak import BLEDevice

from pyblufi import BlufiClient
from pyblufi.constants import WIFI_STATUS, WIFI_OP_MODE


class BlufiProvisioner:
    """Interactive BluFi provisioner with user prompts."""

    def __init__(self, debug: bool = False):
        self.client = BlufiClient(debug=debug)
        self.debug = debug
        self._status = ""

    def _log(self, message: str) -> None:
        """Print a log message."""
        print(f"[BLUFI] {message}")

    def _input(self, prompt: str) -> str:
        """Get user input."""
        return input(f"{prompt}: ")

    # ---- Scan Step ----
    async def scan_devices(self, name_filter: str = "BLUFI", timeout: float = 10.0) -> Optional[BLEDevice]:
        """Scan for BluFi devices and let user pick one."""
        self._log("Scanning for BluFi devices...")
        devices = await self.client.scan(timeout=timeout)

        # Show ALL devices for debugging
        if devices:
            print(f"\n[DEBUG] All discovered BLE devices ({len(devices)} total):")
            for d in devices:
                name = d.name or "(no name)"
                print(f"  - {name} ({d.address})")
            print()

        # Filter by name
        blufi_devices = [d for d in devices if d.name and name_filter.upper() in d.name.upper()]

        if not blufi_devices:
            self._log(f"No devices matching '{name_filter}' found.")
            return None

        print(f"\nFound {len(blufi_devices)} device(s):")
        print("-" * 60)
        for i, dev in enumerate(blufi_devices, 1):
            rssi = getattr(dev, 'rssi', None)
            rssi_str = f"  RSSI: {rssi} dBm" if rssi is not None else ""
            print(f"  {i}. {dev.name} ({dev.address}){rssi_str}")
        print("-" * 60)

        while True:
            choice = self._input("Select device number (or 'q' to quit)").strip()
            if choice.lower() == "q":
                return None
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(blufi_devices):
                    return blufi_devices[idx]
                print("Invalid selection. Try again.")
            except ValueError:
                print("Please enter a number.")

    # ---- Connect Step ----
    async def connect(self, address: str, timeout: float = 10.0) -> bool:
        """Connect to the selected device."""
        self._log(f"Connecting to {address}...")
        success = await self.client.connect(address, timeout=timeout)
        if success:
            self._log("Connected successfully!")
        else:
            self._log("Failed to connect.")
        return success

    # ---- WiFi Scan Step ----
    async def scan_wifi(self, timeout: float = 15.0) -> Optional[List[dict]]:
        """Scan for nearby WiFi networks via the device."""
        self._log("Scanning for nearby WiFi networks...")
        try:
            networks = await self.client.get_wifi_list()
        except TimeoutError:
            self._log("WiFi scan timed out (device may not support GET_WIFI_LIST)")
            return None

        if not networks:
            self._log("No WiFi networks found.")
            return None

        print(f"\nFound {len(networks)} WiFi network(s):")
        print("-" * 60)
        for i, net in enumerate(networks, 1):
            rssi = net.rssi
            if rssi > -50:
                signal = "Excellent"
            elif rssi > -60:
                signal = "Good"
            elif rssi > -70:
                signal = "Fair"
            else:
                signal = "Weak"
            print(f"  {i}. {net.ssid:<32} {rssi:>4} dBm  ({signal})")
        print("-" * 60)

        return [{"ssid": n.ssid, "rssi": n.rssi} for n in networks]

    def pick_wifi(self, networks: List[dict]) -> str:
        """Let user pick a WiFi network."""
        while True:
            choice = self._input("Select WiFi number (or 'q' to quit)").strip()
            if choice.lower() == "q":
                return ""
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(networks):
                    return networks[idx]["ssid"]
                print("Invalid selection. Try again.")
            except ValueError:
                print("Please enter a number.")

    def get_password(self) -> str:
        """Get WiFi password from user."""
        return self._input("Enter WiFi password (leave blank for open networks)").strip()

    # ---- Provision Step ----
    async def provision(self, ssid: str, password: str) -> bool:
        """Send WiFi credentials to the device."""
        self._log("Sending WiFi credentials...")
        self._log(f"  SSID: {ssid}")
        self._log(f"  Password: {'*' * len(password) if password else '(none)'}")

        # Set callbacks to receive notifications
        self.client.on_wifi_status = self._on_wifi_status
        self.client.on_error = self._on_error

        # Step 0: Negotiate security (encryption is optional)
        self._log("Negotiating security with device...")
        await self.client.negotiate()
        await asyncio.sleep(0.3)

        # Send provisioning sequence
        await self.client.set_sta_mode()
        await asyncio.sleep(0.5)

        await self.client.set_ssid(ssid)
        await asyncio.sleep(0.5)

        await self.client.set_password(password)
        await asyncio.sleep(0.5)

        self._log("Triggering connection to AP...")
        await self.client.connect_to_ap()

        return True

    async def wait_for_connection(self, timeout: float = 30.0) -> bool:
        """Wait for WiFi connection and show status updates."""
        self._log(f"Waiting for WiFi connection (timeout: {timeout}s)...")
        start = asyncio.get_event_loop().time()

        while (asyncio.get_event_loop().time() - start) < timeout:
            status = await self.client.get_wifi_status()
            if status:
                self._print_status(status)
                if status.sta_conn_status == WIFI_STATUS.STA_CONN_SUCCESS:
                    self._log("WiFi connected successfully!")
                    return True
                elif status.sta_conn_status == WIFI_STATUS.STA_CONN_FAIL:
                    self._log("WiFi connection failed.")
                    return False
            await asyncio.sleep(1.0)

        self._log("Timeout waiting for WiFi connection.")
        return False

    def _print_status(self, status) -> None:
        """Print WiFi status in a readable format."""
        status_map = {
            WIFI_STATUS.STA_CONN_SUCCESS: "Connected (with IP)",
            WIFI_STATUS.STA_CONN_FAIL: "Connection failed",
            WIFI_STATUS.STA_CONN_CONNECTING: "Connecting...",
            WIFI_STATUS.STA_CONN_NO_IP: "Connected (no IP)",
        }
        conn = status_map.get(status.sta_conn_status, f"Unknown({status.sta_conn_status})")
        ip = status.sta_ip or "N/A"
        ssid = status.sta_ssid or "N/A"
        print(f"  Status: {conn}  |  SSID: {ssid}  |  IP: {ip}")

    def _on_wifi_status(self, status) -> None:
        """Callback when WiFi status is received."""
        self._print_status(status)

    def _on_error(self, message: str) -> None:
        """Callback when error is received."""
        print(f"[ERROR] {message}")

    # ---- Disconnect ----
    async def disconnect(self) -> None:
        """Disconnect from the device."""
        await self.client.disconnect()
        self._log("Disconnected.")


async def main():
    """Main interactive flow."""
    print("=" * 60)
    print("  PyBluFi - Interactive WiFi Provisioning")
    print("=" * 60)
    print()

    provisioner = BlufiProvisioner(debug=False)

    try:
        # Step 1: Scan and select device
        device = await provisioner.scan_devices(name_filter="BLUFI_DEVICE", timeout=10.0)
        if not device:
            print("No device selected. Exiting.")
            return

        print(f"\nSelected: {device.name} ({device.address})")
        print()

        # Step 2: Connect
        if not await provisioner.connect(device.address, timeout=10.0):
            print("Failed to connect. Exiting.")
            return

        # Step 3: Scan WiFi (with fallback to manual entry)
        networks = await provisioner.scan_wifi(timeout=15.0)
        if networks:
            # Step 4: Pick WiFi from scan results
            ssid = provisioner.pick_wifi(networks)
            if not ssid:
                print("No WiFi selected. Exiting.")
                return
            print(f"\nSelected WiFi: {ssid}")
        else:
            print("\nWiFi scan failed or unsupported by device.")
            ssid = provisioner._input("Enter WiFi SSID manually").strip()
            if not ssid:
                print("No SSID entered. Exiting.")
                return
            print(f"\nUsing SSID: {ssid}")

        # Step 5: Get password
        password = provisioner.get_password()

        # Step 6: Provision
        await provisioner.provision(ssid, password)

        # Step 7: Wait for connection status
        connected = await provisioner.wait_for_connection(timeout=30.0)
        if connected:
            print("\nProvisioning complete!")
        else:
            print("\nProvisioning failed or timed out.")

    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
    finally:
        await provisioner.disconnect()


if __name__ == "__main__":
    asyncio.run(main())

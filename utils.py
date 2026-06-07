import socket
import uuid
import netifaces
import json
from typing import Optional
import logging




def get_host_network_info(preferred_interface=None):
    result = {
        "device-name": socket.gethostname(),
        "mac-address": None,
        "network": {
            "ip-address": None,
            "subnet-mask": None,
            "gateway": None,
            "dns": None
        }
    }

    # 1. Hostname
    # already set above

    # 2. Try to get MAC address (most reliable methods)
    try:
        # Method A: uuid (usually works, gives primary interface MAC)
        mac = uuid.getnode()  # returns integer
        result["mac-address"] = ':'.join(['{:02x}'.format((mac >> i) & 0xff) for i in range(0, 48, 8)][::-1]).upper()
    except:
        pass

    # 3. Network information - try preferred interface or first valid one
    interfaces = netifaces.interfaces()

    # Filter out useless interfaces
    for iface in interfaces:
        if iface.startswith(('lo', 'veth', 'docker', 'br-', 'tun', 'tap')):
            continue

        addrs = netifaces.ifaddresses(iface)
        if netifaces.AF_INET not in addrs:
            continue

        ip_info = addrs[netifaces.AF_INET][0]
        ip = ip_info['addr']
        mask = ip_info.get('netmask')
        broadcast = ip_info.get('broadcast')

        # Skip loopback / link-local
        if ip.startswith('127.') or ip.startswith('169.254'):
            continue

        # We found a real interface!
        result["network"]["ip-address"] = ip
        result["network"]["subnet-mask"] = mask

        # Try to get gateway & dns
        try:
            gateways = netifaces.gateways()
            default_gw = gateways.get('default', {})

            if netifaces.AF_INET in default_gw:
                gw_info = default_gw[netifaces.AF_INET]
                if len(gw_info) >= 2:
                    result["network"]["gateway"] = gw_info[0]
                    # gw_info[1] is the interface name used for default route
        except:
            pass

        # DNS (first one usually)
        try:
            dns_list = netifaces.ifaddresses(iface).get(netifaces.AF_INET, [{}])[0].get('dns', [])
            if dns_list:
                result["network"]["dns"] = dns_list[0]
            elif 'dns' in result["network"] is None:
                # Fallback: try system resolver
                import dns.resolver
                result["network"]["dns"] = dns.resolver.Resolver().nameservers[0]
        except:
            pass

        # Stop at first valid (or preferred) interface
        if preferred_interface is None or iface == preferred_interface:
            break

    # Final fallback MAC using getmac library (very good cross-platform)
    if result["mac-address"] is None:
        try:
            from getmac import get_mac_address
            result["mac-address"] = get_mac_address().upper()
        except ImportError:
            pass

    return result


# # Usage
# if __name__ == "__main__":
#     info = get_host_network_info()
#     print(json.dumps(info, indent=2))
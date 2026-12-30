"""
SysForge - Motor de Rede, Detecção de Modem e Auditoria de Segurança (SD-02)
Construído exclusivamente com biblioteca padrão do Python, psutil e APIs nativas do Windows.
"""
import concurrent.futures
import datetime
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import urllib.error
import urllib.request
import webbrowser
import winreg
import xml.etree.ElementTree as ET

import psutil

CREATE_NO_WINDOW = 0x08000000

# Prefixos OUI verificados comuns em roteadores/modems no Brasil
OUI_VENDORS = {
    "2C:3F:87": "Askey (Vivo Fibra)",
    "F4:55:9C": "Askey",
    "00:1A:2B": "Ayecom",
    "00:1D:0F": "TP-Link",
    "14:CC:20": "TP-Link",
    "50:C7:BF": "TP-Link",
    "60:32:B1": "TP-Link",
    "A0:F3:C1": "TP-Link",
    "B0:BE:76": "TP-Link",
    "C0:25:E9": "TP-Link",
    "D8:07:B6": "TP-Link",
    "E4:F4:C6": "TP-Link",
    "EC:08:6B": "TP-Link",
    "00:1E:58": "D-Link",
    "1C:7E:E5": "D-Link",
    "28:10:7B": "D-Link",
    "C8:BE:19": "D-Link",
    "00:E0:FC": "Huawei",
    "04:F9:38": "Huawei",
    "20:F3:A3": "Huawei",
    "28:6E:D4": "Huawei",
    "48:46:FB": "Huawei",
    "70:72:3C": "Huawei",
    "88:53:D4": "Huawei",
    "AC:E2:15": "Huawei",
    "00:19:C6": "ZTE",
    "14:60:80": "ZTE",
    "34:4D:EA": "ZTE",
    "54:22:F8": "ZTE",
    "70:9F:2D": "ZTE",
    "9C:6F:52": "ZTE",
    "B0:75:D5": "ZTE",
    "00:25:9C": "Cisco-Linksys",
    "00:18:F8": "Cisco-Linksys",
    "04:95:E6": "Tenda",
    "C8:3A:35": "Tenda",
    "CC:2D:21": "Tenda",
    "24:A4:3C": "Ubiquiti",
    "44:D9:E7": "Ubiquiti",
    "78:8A:20": "Ubiquiti",
    "FC:EC:DA": "Ubiquiti",
    "4C:5E:0C": "MikroTik",
    "64:D1:54": "MikroTik",
    "CC:2D:E0": "MikroTik",
    "D4:CA:6D": "MikroTik",
    "00:0E:8E": "Intelbras",
    "38:A8:6B": "Intelbras",
    "78:96:84": "Intelbras",
    "00:1F:C6": "ASUS",
    "04:D4:C4": "ASUS",
    "1C:87:2C": "ASUS",
    "2C:FD:A1": "ASUS",
    "00:24:D4": "Sagemcom",
    "18:62:2C": "Sagemcom",
    "34:27:92": "Sagemcom",
    "7C:03:D8": "Sagemcom",
    "00:15:A2": "Arris",
    "00:1D:CE": "Arris",
    "18:B8:1F": "Arris",
    "20:3D:66": "Arris",
    "30:46:9A": "Netgear",
    "A0:04:60": "Netgear",
    "C0:3F:0E": "Netgear",
    "10:BF:48": "ASUS",
    "00:1A:79": "MitraStar",
    "20:AA:25": "MitraStar",
    "D4:B7:61": "Sagemcom",
    "E0:B9:E5": "Technicolor",
    "F4:6B:EF": "Technicolor",
    "B8:27:EB": "Raspberry Pi",
    "DC:A6:32": "Raspberry Pi",
    "E4:5F:01": "Raspberry Pi",
    "3C:22:FB": "Apple",
    "A4:83:E7": "Apple",
    "F0:18:98": "Apple",
}

KNOWN_SAFE_DNS = {
    "1.1.1.1": "Cloudflare",
    "1.0.0.1": "Cloudflare",
    "8.8.8.8": "Google",
    "8.8.4.4": "Google",
    "9.9.9.9": "Quad9",
    "149.112.112.112": "Quad9",
    "208.67.222.222": "OpenDNS",
    "208.67.220.220": "OpenDNS",
}

DNS_PRESETS = {
    "DHCP (Padrão do Roteador)": [],
    "Cloudflare (1.1.1.1 / 1.0.0.1)": ["1.1.1.1", "1.0.0.1"],
    "Google (8.8.8.8 / 8.8.4.4)": ["8.8.8.8", "8.8.4.4"],
    "Quad9 (9.9.9.9 / 149.112.112.112)": ["9.9.9.9", "149.112.112.112"],
}

SENSITIVE_PORTS = {
    21: "FTP (não criptografado)",
    22: "SSH",
    23: "Telnet (inseguro!)",
    80: "HTTP Admin",
    135: "RPC Windows",
    139: "NetBIOS",
    443: "HTTPS Admin",
    445: "SMB / Compartilhamento",
    1900: "UPnP / SSDP",
    2179: "Hyper-V VMMS",
    3306: "MySQL",
    3389: "Área de Trabalho Remota (RDP)",
    5040: "Windows CDP / Delivery",
    5357: "WSDAPI Windows",
    5900: "VNC",
    7547: "TR-069 (Gerência ISP)",
    7680: "Delivery Optimization",
    8080: "HTTP Alternativo",
    8443: "HTTPS Alternativo",
    27036: "Steam Remote Play",
    33060: "MySQL X Protocol",
}

ROUTER_CHECK_PORTS = [80, 443, 22, 23, 53, 8080, 8443, 7547]

DEFAULT_HOSTS_CONTENT = (
    "# Copyright (c) 1993-2009 Microsoft Corp.\n"
    "# Arquivo hosts restaurado pelo SysForge.\n"
    "#\n"
    "# 127.0.0.1       localhost\n"
    "# ::1             localhost\n"
)


def _run_cmd(args, timeout=15):
    """Executa comando nativo sem abrir janela e retorna (returncode, stdout, stderr)."""
    try:
        res = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        return res.returncode, res.stdout or "", res.stderr or ""
    except subprocess.TimeoutExpired:
        return -1, "", "Tempo limite excedido."
    except Exception as exc:
        return -1, "", str(exc)


def _run_ps(script, timeout=20):
    """Executa script PowerShell sem perfil e sem janela."""
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + script,
    ]
    return _run_cmd(cmd, timeout=timeout)


def _run_ps_json(script, timeout=20):
    """Executa script PowerShell esperando saída JSON; retorna None em falha."""
    rc, out, _ = _run_ps(script, timeout=timeout)
    if rc != 0 or not out.strip():
        return None
    try:
        return json.loads(out.strip())
    except json.JSONDecodeError:
        return None


def _normalize_mac(mac):
    """Normaliza MAC para formato AA:BB:CC:DD:EE:FF."""
    if not mac:
        return ""
    cleaned = re.sub(r"[^0-9A-Fa-f]", "", mac).upper()
    if len(cleaned) != 12:
        return mac.upper()
    return ":".join(cleaned[i:i + 2] for i in range(0, 12, 2))


def lookup_vendor(mac):
    """Identifica fabricante pelo prefixo OUI (tabela local verificada)."""
    norm = _normalize_mac(mac)
    if len(norm) >= 8:
        prefix = norm[:8]
        if prefix in OUI_VENDORS:
            return OUI_VENDORS[prefix]
    return "Desconhecido"


def _probe_router_http(gateway_ip):
    """Consulta HTTP/HTTPS local do gateway para identificar marca, título e cabeçalho Server."""
    info = {
        "responding": False,
        "url": f"http://{gateway_ip}",
        "status": None,
        "title": "",
        "server": "",
        "brand_hint": "",
    }
    if not gateway_ip:
        return info

    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE

    for scheme in ("http", "https"):
        url = f"{scheme}://{gateway_ip}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SysForge-NetDiag/1.0"})
            ctx = ssl_ctx if scheme == "https" else None
            with urllib.request.urlopen(req, timeout=2.5, context=ctx) as resp:
                body = resp.read(16384).decode("utf-8", errors="ignore")
                info["responding"] = True
                info["url"] = resp.geturl() or url
                info["status"] = resp.status
                info["server"] = resp.headers.get("Server", "")
                match = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
                if match:
                    info["title"] = re.sub(r"\s+", " ", match.group(1)).strip()[:80]
                info["brand_hint"] = _detect_router_brand(info["title"], info["server"], body[:4096])
                return info
        except urllib.error.HTTPError as exc:
            info["responding"] = True
            info["url"] = url
            info["status"] = exc.code
            info["server"] = exc.headers.get("Server", "") if exc.headers else ""
            info["brand_hint"] = _detect_router_brand("", info["server"], "")
            return info
        except Exception:
            continue

    return info


def _detect_router_brand(title, server, snippet):
    """Identifica marca/operadora provável a partir da resposta HTTP local."""
    haystack = f"{title} {server} {snippet}".lower()
    patterns = [
        ("vivo", "Vivo Fibra (HGU)"),
        ("askey", "Askey"),
        ("mitrastar", "MitraStar"),
        ("rtf8225", "Askey RTF8225VW"),
        ("rtf8115", "Askey RTF8115VW"),
        ("gpt-2741", "MitraStar GPT-2741"),
        ("tp-link", "TP-Link"),
        ("intelbras", "Intelbras"),
        ("huawei", "Huawei"),
        ("zte", "ZTE"),
        ("sagemcom", "Sagemcom"),
        ("technicolor", "Technicolor"),
        ("arris", "Arris"),
        ("d-link", "D-Link"),
        ("mercusys", "Mercusys"),
        ("tenda", "Tenda"),
        ("mikrotik", "MikroTik"),
        ("ubiquiti", "Ubiquiti"),
        ("unifi", "Ubiquiti UniFi"),
        ("asus", "ASUS"),
        ("netgear", "Netgear"),
        ("fiberhome", "FiberHome"),
    ]
    found = []
    for key, label in patterns:
        if key in haystack and label not in found:
            found.append(label)
    return " · ".join(found[:2])


def _probe_ssdp_router(gateway_ip):
    """Tenta descobrir fabricante/modelo exato do roteador via UPnP SSDP na LAN."""
    result = {"manufacturer": "", "model": "", "friendly_name": "", "server": ""}
    if not gateway_ip:
        return result

    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 1\r\n"
        "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n"
        "\r\n"
    ).encode("utf-8")

    sock = None
    locations = []
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.settimeout(1.8)
        sock.sendto(msg, ("239.255.255.250", 1900))
        while True:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                break
            text = data.decode("utf-8", errors="ignore")
            if addr[0] == gateway_ip or not locations:
                loc_match = re.search(r"^location:\s*(\S+)", text, re.IGNORECASE | re.MULTILINE)
                srv_match = re.search(r"^server:\s*(.+)", text, re.IGNORECASE | re.MULTILINE)
                if srv_match and not result["server"]:
                    result["server"] = srv_match.group(1).strip()[:80]
                if loc_match:
                    loc = loc_match.group(1).strip()
                    if gateway_ip in loc:
                        locations.insert(0, loc)
                    else:
                        locations.append(loc)
                if addr[0] == gateway_ip and locations:
                    break
    except Exception:
        pass
    finally:
        if sock:
            try:
                sock.close()
            except Exception:
                pass

    for loc in locations[:2]:
        try:
            req = urllib.request.Request(loc, headers={"User-Agent": "SysForge-NetDiag/1.0"})
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                xml_data = resp.read(32768)
            root = ET.fromstring(xml_data)
            for elem in root.iter():
                tag = elem.tag.split("}")[-1].lower()
                val = (elem.text or "").strip()
                if not val:
                    continue
                if tag == "manufacturer" and not result["manufacturer"]:
                    result["manufacturer"] = val[:60]
                elif tag == "modelname" and not result["model"]:
                    result["model"] = val[:60]
                elif tag == "friendlyname" and not result["friendly_name"]:
                    result["friendly_name"] = val[:80]
            if result["manufacturer"] or result["model"]:
                break
        except Exception:
            continue

    return result


def _ping_host(ip, timeout_ms=1000):
    """Retorna (alcancavel, latencia_ms_ou_None)."""
    rc, out, _ = _run_cmd(["ping", "-n", "1", "-w", str(timeout_ms), ip], timeout=4)
    if rc != 0:
        return False, None
    match = re.search(r"(?:tempo|time)[=<]\s*(\d+)\s*ms", out, re.IGNORECASE)
    latency = int(match.group(1)) if match else None
    return True, latency


def _get_public_ip():
    """Consulta IP público externo com timeout curto (silencioso se offline)."""
    for url in ("https://api.ipify.org", "https://icanhazip.com"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SysForge-NetDiag/1.0"})
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                val = resp.read(64).decode("utf-8", errors="ignore").strip()
                ipaddress.IPv4Address(val)
                return val
        except Exception:
            continue
    return "Indisponível"


def _get_wifi_info():
    """Verifica adaptador Wi-Fi, serviço wlansvc e conexão sem fio atual."""
    info = {
        "has_adapter": False,
        "service_status": "Desconhecido",
        "service_start": "Desconhecido",
        "ssid": "",
        "signal": "",
        "radio": "",
        "note": "",
    }
    svc = _run_ps_json(
        "Get-Service -Name wlansvc -ErrorAction SilentlyContinue | "
        "Select-Object @{n='Status';e={$_.Status.ToString()}}, @{n='StartType';e={$_.StartType.ToString()}} | "
        "ConvertTo-Json -Compress"
    )
    if isinstance(svc, dict):
        info["service_status"] = svc.get("Status", "Desconhecido")
        info["service_start"] = svc.get("StartType", "Desconhecido")

    adapters = _run_ps_json(
        "$a = @(Get-NetAdapter -ErrorAction SilentlyContinue | "
        "Where-Object { $_.PhysicalMediaType -match '802\\.11|Wireless' -or $_.Name -match 'Wi-?Fi|Wireless' -or $_.InterfaceDescription -match 'Wi-?Fi|Wireless|WLAN|802\\.11' } | "
        "Select-Object Name, InterfaceDescription, @{n='Status';e={$_.Status.ToString()}}); "
        "ConvertTo-Json -InputObject $a -Compress"
    )
    if isinstance(adapters, list) and len(adapters) > 0:
        info["has_adapter"] = True
        rc, out, _ = _run_cmd(["netsh", "wlan", "show", "interfaces"], timeout=6)
        if rc == 0:
            for line in out.splitlines():
                if re.match(r"^\s*SSID\s*:", line) and "BSSID" not in line:
                    info["ssid"] = line.split(":", 1)[1].strip()
                elif re.match(r"^\s*(Sinal|Signal)\s*:", line):
                    info["signal"] = line.split(":", 1)[1].strip()
                elif re.match(r"^\s*(Tipo de r.dio|Radio type)\s*:", line):
                    info["radio"] = line.split(":", 1)[1].strip()
        info["note"] = (
            f"Conectado em '{info['ssid']}' ({info['signal']})"
            if info["ssid"]
            else "Adaptador Wi-Fi presente, mas desconectado."
        )
    else:
        if info["service_status"].lower() == "stopped":
            info["note"] = "PC sem adaptador Wi-Fi (wlansvc parado — comportamento normal)."
        else:
            info["note"] = "Nenhum adaptador Wi-Fi físico detectado."
    return info


def get_bluetooth_devices():
    """Lista dispositivos Bluetooth ativos via PnP (PowerShell JSON)."""
    raw = _run_ps_json(
        "$bt = @(Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | "
        "Where-Object { $_.Status -eq 'OK' } | "
        "Select-Object FriendlyName, @{n='Status';e={$_.Status.ToString()}}); "
        "ConvertTo-Json -InputObject $bt -Compress"
    )
    if not isinstance(raw, list):
        return []
    devices = []
    seen = set()
    for item in raw:
        name = (item.get("FriendlyName") or "").strip()
        if name and name not in seen:
            seen.add(name)
            devices.append({"name": name, "status": item.get("Status", "OK")})
    return devices


def _get_gateway_mac(gateway_ip):
    """Obtém MAC do gateway via Get-NetNeighbor com fallback para arp -a."""
    if not gateway_ip:
        return ""
    neigh = _run_ps_json(
        f"Get-NetNeighbor -IPAddress '{gateway_ip}' -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
        "Select-Object -First 1 LinkLayerAddress | ConvertTo-Json -Compress"
    )
    if isinstance(neigh, dict) and neigh.get("LinkLayerAddress"):
        return _normalize_mac(neigh["LinkLayerAddress"])

    rc, out, _ = _run_cmd(["arp", "-a", gateway_ip], timeout=6)
    if rc == 0:
        match = re.search(r"([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}", out)
        if match:
            return _normalize_mac(match.group(0))
    return ""


def _evaluate_dns(dns_list, gateway_ip):
    """Avalia se os servidores DNS configurados são confiáveis/normais."""
    if not dns_list:
        return "Sem DNS", "ALERTA"
    labels = []
    suspicious = False
    for ip in dns_list:
        if ip == gateway_ip:
            labels.append("Roteador")
        elif ip in KNOWN_SAFE_DNS:
            labels.append(KNOWN_SAFE_DNS[ip])
        else:
            try:
                is_priv = ipaddress.IPv4Address(ip).is_private
            except Exception:
                is_priv = False
            if is_priv:
                labels.append("LAN/Local")
            else:
                labels.append("ISP/Externo")
                suspicious = True
    summary = ", ".join(dict.fromkeys(labels))
    return (f"Verificar ({summary})", "ALERTA") if suspicious else (f"OK ({summary})", "OK")


def detect_network_and_router():
    """Executa diagnóstico completo da rede ativa, gateway/modem, Wi-Fi e internet."""
    result = {
        "timestamp": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "adapter_name": "N/D",
        "adapter_desc": "N/D",
        "connection_type": "Desconhecido",
        "link_speed": "N/D",
        "local_ip": "",
        "prefix_len": 24,
        "gateway_ip": "",
        "gateway_mac": "",
        "gateway_vendor": "Desconhecido",
        "router_name": "Não identificado",
        "router_http": {},
        "router_ssdp": {},
        "admin_urls": [],
        "dns_servers": [],
        "dns_label": "N/D",
        "dns_level": "ALERTA",
        "public_ip": "Indisponível",
        "cgnat_note": "",
        "internet_ok": False,
        "ping_8888_ms": None,
        "ping_1111_ms": None,
        "dns_resolve_ok": False,
        "wifi": {},
    }

    route = _run_ps_json(
        "$r = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
        "Sort-Object RouteMetric, InterfaceMetric | Select-Object -First 1; "
        "if ($r) { "
        "$ad = Get-NetAdapter -InterfaceIndex $r.InterfaceIndex -ErrorAction SilentlyContinue; "
        "$ip = Get-NetIPAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$dns = @(Get-DnsClientServerAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty ServerAddresses); "
        "[PSCustomObject]@{ "
        "Gateway=$r.NextHop; Alias=$r.InterfaceAlias; "
        "Desc=$(if($ad){$ad.InterfaceDescription}else{''}); "
        "Speed=$(if($ad){$ad.LinkSpeed}else{''}); "
        "Media=$(if($ad){[string]$ad.PhysicalMediaType}else{''}); "
        "LocalIP=$(if($ip){$ip.IPAddress}else{''}); "
        "Prefix=$(if($ip){$ip.PrefixLength}else{24}); "
        "DNS=$dns } | ConvertTo-Json -Compress }"
    )

    if isinstance(route, dict):
        result["gateway_ip"] = route.get("Gateway") or ""
        result["adapter_name"] = route.get("Alias") or "N/D"
        result["adapter_desc"] = route.get("Desc") or "N/D"
        result["link_speed"] = route.get("Speed") or "N/D"
        result["local_ip"] = route.get("LocalIP") or ""
        result["prefix_len"] = int(route.get("Prefix") or 24)
        dns_raw = route.get("DNS") or []
        if isinstance(dns_raw, str):
            dns_raw = [dns_raw]
        result["dns_servers"] = [d for d in dns_raw if d]

        media = (route.get("Media") or "").lower()
        alias_l = result["adapter_name"].lower()
        if "802.11" in media or "wireless" in media or "wi-fi" in alias_l:
            result["connection_type"] = "Wi-Fi"
        elif "802.3" in media or "ethernet" in alias_l:
            result["connection_type"] = "Cabo (Ethernet)"
        else:
            result["connection_type"] = route.get("Media") or "Rede"

    gw = result["gateway_ip"]
    if gw:
        # Atualiza entrada ARP do gateway
        _ping_host(gw, timeout_ms=500)
        result["gateway_mac"] = _get_gateway_mac(gw)
        result["gateway_vendor"] = lookup_vendor(result["gateway_mac"])
        result["router_http"] = _probe_router_http(gw)
        result["router_ssdp"] = _probe_ssdp_router(gw)

        name_parts = []
        ssdp = result["router_ssdp"]
        http_info = result["router_http"]
        if ssdp.get("manufacturer") or ssdp.get("model"):
            name_parts.append(f"{ssdp.get('manufacturer', '')} {ssdp.get('model', '')}".strip())
        elif http_info.get("brand_hint"):
            name_parts.append(http_info["brand_hint"])
        elif result["gateway_vendor"] != "Desconhecido":
            name_parts.append(result["gateway_vendor"])

        if http_info.get("title") and http_info["title"].lower() not in " ".join(name_parts).lower():
            name_parts.append(http_info["title"])

        result["router_name"] = " — ".join(name_parts) if name_parts else f"Roteador ({gw})"

        primary_url = http_info.get("url") or f"http://{gw}"
        result["admin_urls"] = [primary_url]
        combined_hint = f"{result['router_name']} {result['gateway_vendor']}".lower()
        if any(tag in combined_hint for tag in ("vivo", "askey", "mitrastar")) or gw == "192.168.15.1":
            result["admin_urls"].append(f"http://{gw}/padrao")

    result["dns_label"], result["dns_level"] = _evaluate_dns(result["dns_servers"], gw)

    ok_8888, ms_8888 = _ping_host("8.8.8.8", timeout_ms=1500)
    ok_1111, ms_1111 = _ping_host("1.1.1.1", timeout_ms=1500)
    result["ping_8888_ms"] = ms_8888
    result["ping_1111_ms"] = ms_1111
    result["internet_ok"] = ok_8888 or ok_1111

    try:
        socket.getaddrinfo("www.google.com", 443)
        result["dns_resolve_ok"] = True
    except Exception:
        result["dns_resolve_ok"] = False

    if result["internet_ok"]:
        result["public_ip"] = _get_public_ip()
        try:
            pub = ipaddress.IPv4Address(result["public_ip"])
            cgnat_net = ipaddress.ip_network("100.64.0.0/10")
            if pub in cgnat_net:
                result["cgnat_note"] = "CGNAT detectado (IP compartilhado pela operadora)"
            elif pub.is_private:
                result["cgnat_note"] = "IP privado / duplo NAT"
            else:
                result["cgnat_note"] = "IP público direto"
        except Exception:
            result["cgnat_note"] = ""

    result["wifi"] = _get_wifi_info()
    return result


def check_router_ports(gateway_ip):
    """Testa portas de administração/risco apenas no gateway local."""
    results = []
    if not gateway_ip:
        return results

    def _check(port):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.8)
        try:
            open_flag = sock.connect_ex((gateway_ip, port)) == 0
        except Exception:
            open_flag = False
        finally:
            sock.close()
        return {
            "port": port,
            "service": SENSITIVE_PORTS.get(port, "Desconhecido"),
            "open": open_flag,
            "risk": "ALTO" if (open_flag and port in (23, 7547)) else ("ATENÇÃO" if (open_flag and port == 22) else "OK"),
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(ROUTER_CHECK_PORTS)) as pool:
        results = list(pool.map(_check, ROUTER_CHECK_PORTS))
    return results


def scan_lan_devices(local_ip, prefix_len, gateway_ip=""):
    """Varre a sub-rede local ativa (máximo /24) e identifica dispositivos via ARP/hostname/OUI."""
    if not local_ip:
        return []
    try:
        safe_prefix = max(int(prefix_len or 24), 24)
        net = ipaddress.ip_network(f"{local_ip}/{safe_prefix}", strict=False)
        hosts = [str(ip) for ip in net.hosts()]
    except Exception:
        return []

    def _touch(ip):
        _run_cmd(["ping", "-n", "1", "-w", "300", ip], timeout=3)

    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as pool:
        list(pool.map(_touch, hosts))

    neigh_raw = _run_ps_json(
        "$n = @(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
        "Where-Object { $_.State -in @('Reachable','Stale','Delay','Probe','Permanent') -and $_.LinkLayerAddress -and $_.LinkLayerAddress -ne '00-00-00-00-00-00' -and $_.LinkLayerAddress -ne 'FF-FF-FF-FF-FF-FF' } | "
        "Select-Object IPAddress, LinkLayerAddress, @{n='State';e={$_.State.ToString()}}); "
        "ConvertTo-Json -InputObject $n -Compress"
    )

    entries = {}
    if isinstance(neigh_raw, list):
        for item in neigh_raw:
            ip = item.get("IPAddress", "")
            try:
                if ipaddress.IPv4Address(ip) not in net:
                    continue
            except Exception:
                continue
            entries[ip] = {
                "ip": ip,
                "mac": _normalize_mac(item.get("LinkLayerAddress", "")),
                "state": item.get("State", ""),
            }
    else:
        rc, out, _ = _run_cmd(["arp", "-a"], timeout=8)
        if rc == 0:
            for line in out.splitlines():
                m = re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{17})", line)
                if not m:
                    continue
                ip, mac = m.group(1), _normalize_mac(m.group(2))
                if mac in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00"):
                    continue
                try:
                    if ipaddress.IPv4Address(ip) not in net:
                        continue
                except Exception:
                    continue
                entries[ip] = {"ip": ip, "mac": mac, "state": "Ativo"}

    if local_ip not in entries:
        entries[local_ip] = {"ip": local_ip, "mac": "LOCAL", "state": "Este PC"}

    def _enrich(entry):
        ip = entry["ip"]
        mac = entry["mac"]
        hostname = ""
        if ip == local_ip:
            hostname = socket.gethostname()
        else:
            try:
                hostname = socket.gethostbyaddr(ip)[0]
            except Exception:
                hostname = "—"

        role = "LAN"
        if ip == gateway_ip:
            role = "GATEWAY / MODEM"
        elif ip == local_ip:
            role = "ESTE PC"

        return {
            "ip": ip,
            "mac": mac,
            "vendor": "Interface Local" if mac == "LOCAL" else lookup_vendor(mac),
            "hostname": hostname,
            "role": role,
            "state": entry["state"],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        devices = list(pool.map(_enrich, entries.values()))

    devices.sort(key=lambda d: ipaddress.IPv4Address(d["ip"]))
    return devices


def _read_hosts_file():
    """Lê o arquivo hosts e separa entradas ativas (não comentadas)."""
    hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
    entries = []
    error = ""
    try:
        with open(hosts_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                entries.append(stripped)
    except Exception as exc:
        error = str(exc)
    return {"path": hosts_path, "entries": entries, "error": error}


def _read_proxy_settings():
    """Lê configurações de proxy do usuário atual no registro do Windows."""
    info = {"enabled": False, "server": "", "auto_config_url": ""}
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            try:
                info["enabled"] = bool(winreg.QueryValueEx(key, "ProxyEnable")[0])
            except FileNotFoundError:
                pass
            try:
                info["server"] = str(winreg.QueryValueEx(key, "ProxyServer")[0])
            except FileNotFoundError:
                pass
            try:
                info["auto_config_url"] = str(winreg.QueryValueEx(key, "AutoConfigURL")[0])
            except FileNotFoundError:
                pass
    except Exception:
        pass
    return info


def _read_uac_status():
    """Verifica se o UAC (EnableLUA) está ativo."""
    try:
        key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            return bool(winreg.QueryValueEx(key, "EnableLUA")[0])
    except Exception:
        return None


def _get_listening_ports():
    """Lista portas TCP em escuta expostas em interfaces externas/todas (0.0.0.0 / ::)."""
    rows = []
    seen = set()
    try:
        for conn in psutil.net_connections(kind="tcp"):
            if conn.status != psutil.CONN_LISTEN or not conn.laddr:
                continue
            ip = conn.laddr.ip
            port = conn.laddr.port
            if ip in ("127.0.0.1", "::1"):
                continue
            key = (ip, port, conn.pid)
            if key in seen:
                continue
            seen.add(key)
            pname = "Sistema"
            if conn.pid:
                try:
                    pname = psutil.Process(conn.pid).name()
                except Exception:
                    pname = f"PID {conn.pid}"
            risk = "ALERTA" if port in (21, 22, 23, 445, 3389, 5900) else "OK"
            if port == 23:
                risk = "CRÍTICO"
            rows.append({
                "ip": ip,
                "port": port,
                "pid": conn.pid or 0,
                "process": pname,
                "label": SENSITIVE_PORTS.get(port, ""),
                "risk": risk,
            })
    except Exception:
        pass
    rows.sort(key=lambda r: (0 if r["risk"] == "CRÍTICO" else (1 if r["risk"] == "ALERTA" else 2), r["port"]))
    return rows[:25]


def _get_startup_entries():
    """Enumera itens de inicialização nas chaves Run/RunOnce e sinaliza caminhos incomuns."""
    entries = []
    locations = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU\\Run"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU\\RunOnce"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKLM\\Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM\\RunOnce"),
    ]
    for hive, path, label in locations:
        try:
            with winreg.OpenKey(hive, path) as key:
                idx = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, idx)
                        idx += 1
                        val_str = str(value)
                        low = val_str.lower()
                        flagged = any(tok in low for tok in ("\\temp\\", "\\appdata\\local\\temp", "powershell", "wscript", "mshta", "cmd.exe /c"))
                        entries.append({
                            "name": name,
                            "command": val_str,
                            "source": label,
                            "flagged": flagged,
                        })
                    except OSError:
                        break
        except Exception:
            continue
    return entries


def audit_windows_security():
    """Executa auditoria completa de segurança local do Windows (somente leitura)."""
    score = 100
    findings = []

    defender = _run_ps_json(
        "Get-MpComputerStatus -ErrorAction SilentlyContinue | "
        "Select-Object AntivirusEnabled, RealTimeProtectionEnabled, BehaviorMonitorEnabled, "
        "@{n='SigUpdated';e={if($_.AntivirusSignatureLastUpdated){$_.AntivirusSignatureLastUpdated.ToString('dd/MM/yyyy HH:mm')}else{'N/D'}}}, "
        "QuickScanAge | ConvertTo-Json -Compress"
    )
    def_ok = False
    if isinstance(defender, dict):
        rt = bool(defender.get("RealTimeProtectionEnabled"))
        av = bool(defender.get("AntivirusEnabled"))
        def_ok = rt and av
        if not def_ok:
            score -= 30
            findings.append(("CRÍTICO", "Windows Defender", "Proteção em tempo real ou antivírus DESATIVADO!"))
        else:
            findings.append((
                "OK",
                "Windows Defender",
                f"Ativo (Tempo real ON · Assinaturas: {defender.get('SigUpdated', 'N/D')} · Último scan rápido: {defender.get('QuickScanAge', 'N/D')} dia(s))",
            ))
    else:
        defender = {}
        score -= 10
        findings.append(("ALERTA", "Windows Defender", "Não foi possível consultar o status do Windows Defender."))

    threats = _run_ps_json(
        "$t = @(Get-MpThreat -ErrorAction SilentlyContinue | "
        "Select-Object ThreatName, IsActive, DidThreatExecute); "
        "ConvertTo-Json -InputObject $t -Compress"
    )
    if not isinstance(threats, list):
        threats = []
    active_threats = [t for t in threats if t.get("IsActive")]
    if active_threats:
        score -= 40
        findings.append(("CRÍTICO", "Ameaças Ativas", f"{len(active_threats)} ameaça(s) ATIVA(S) detectada(s) pelo Defender!"))
    elif threats:
        findings.append(("OK", "Ameaças Ativas", f"0 ameaças ativas ({len(threats)} registro(s) histórico(s) bloqueado(s)/inativo(s))."))
    else:
        findings.append(("OK", "Ameaças Ativas", "Nenhuma ameaça ativa ou histórica registrada."))

    detections = _run_ps_json(
        "$d = @(Get-MpThreatDetection -ErrorAction SilentlyContinue | Sort-Object InitialDetectionTime -Descending | Select-Object -First 8 | "
        "Select-Object @{n='Time';e={if($_.InitialDetectionTime){$_.InitialDetectionTime.ToString('dd/MM/yyyy HH:mm')}else{'N/D'}}}, "
        "ActionSuccess, @{n='Resources';e={($_.Resources -join ', ')}}); "
        "ConvertTo-Json -InputObject $d -Compress"
    )
    if not isinstance(detections, list):
        detections = []

    firewall = _run_ps_json(
        "$fw = @(Get-NetFirewallProfile -ErrorAction SilentlyContinue | "
        "Select-Object Name, @{n='Enabled';e={[bool]$_.Enabled}}); "
        "ConvertTo-Json -InputObject $fw -Compress"
    )
    if not isinstance(firewall, list):
        firewall = []
    fw_off = [f.get("Name") for f in firewall if not f.get("Enabled")]
    if fw_off:
        score -= 15
        findings.append(("ALERTA", "Firewall do Windows", f"Perfis desativados: {', '.join(fw_off)}."))
    elif firewall:
        findings.append(("OK", "Firewall do Windows", "Todos os perfis (Domínio, Privado e Público) estão ativos."))

    uac = _read_uac_status()
    if uac is False:
        score -= 10
        findings.append(("ALERTA", "Controle de Conta (UAC)", "UAC está DESATIVADO — recomenda-se reativar."))
    elif uac is True:
        findings.append(("OK", "Controle de Conta (UAC)", "Ativo (protegendo contra elevações silenciosas)."))

    proxy = _read_proxy_settings()
    if proxy["enabled"] or proxy["auto_config_url"]:
        score -= 15
        target = proxy["server"] or proxy["auto_config_url"]
        findings.append(("ALERTA", "Proxy do Windows", f"Proxy ativo detectado: {target} — verifique se foi você."))
    else:
        findings.append(("OK", "Proxy do Windows", "Desativado (nenhum desvio de tráfego HTTP)."))

    hosts = _read_hosts_file()
    if hosts["entries"]:
        score -= 10
        findings.append(("ALERTA", "Arquivo hosts", f"{len(hosts['entries'])} entrada(s) personalizada(s) ativa(s) — confira abaixo."))
    elif hosts["error"]:
        findings.append(("ALERTA", "Arquivo hosts", f"Não foi possível ler o arquivo hosts: {hosts['error']}"))
    else:
        findings.append(("OK", "Arquivo hosts", "Limpo (nenhum redirecionamento manual ativo)."))

    listening = _get_listening_ports()
    critical_ports = [p for p in listening if p["risk"] == "CRÍTICO"]
    if critical_ports:
        score -= 15
        findings.append(("CRÍTICO", "Portas em Escuta", f"Porta crítica exposta: {', '.join(str(p['port']) for p in critical_ports)}."))
    else:
        alert_ports = [p for p in listening if p["risk"] == "ALERTA"]
        if alert_ports:
            findings.append(("ALERTA", "Portas em Escuta", f"{len(alert_ports)} porta(s) sensível(is) escutando na LAN (revise na lista abaixo)."))
        else:
            findings.append(("OK", "Portas em Escuta", f"{len(listening)} porta(s) ativa(s), nenhuma crítica exposta."))

    startup = _get_startup_entries()
    flagged_startup = [s for s in startup if s["flagged"]]
    if flagged_startup:
        score -= 10
        findings.append(("ALERTA", "Inicialização do Windows", f"{len(flagged_startup)} item(ns) com caminho incomum (Temp/script) — revise abaixo."))
    else:
        findings.append(("OK", "Inicialização do Windows", f"{len(startup)} item(ns) no registro Run/RunOnce, nenhum em caminho suspeito."))

    score = max(0, min(100, score))
    verdict = "SEGURO" if score >= 85 else ("ATENÇÃO" if score >= 60 else "CRÍTICO")

    return {
        "timestamp": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "score": score,
        "verdict": verdict,
        "findings": findings,
        "defender": defender,
        "threats": threats,
        "detections": detections,
        "firewall": firewall,
        "uac": uac,
        "proxy": proxy,
        "hosts": hosts,
        "listening_ports": listening,
        "startup": startup,
    }


def flush_dns_and_arp():
    """Limpa o cache DNS e a tabela ARP local (seguro, não derruba a rede)."""
    rc1, _, err1 = _run_cmd(["ipconfig", "/flushdns"], timeout=10)
    rc2, _, err2 = _run_cmd(["netsh", "interface", "ip", "delete", "arpcache"], timeout=10)
    parts = []
    if rc1 == 0:
        parts.append("Cache DNS limpo")
    else:
        parts.append(f"Falha DNS: {err1.strip()}")
    if rc2 == 0:
        parts.append("Cache ARP renovado")
    else:
        parts.append(f"ARP: {err2.strip() or 'requer administrador'}")
    return (rc1 == 0 and rc2 == 0), " | ".join(parts)


def renew_dhcp_ip():
    """Executa release/renew do IP DHCP no adaptador ativo."""
    rc1, _, _ = _run_cmd(["ipconfig", "/release"], timeout=15)
    rc2, out2, err2 = _run_cmd(["ipconfig", "/renew"], timeout=25)
    if rc2 == 0:
        return True, "IP renovado via DHCP com sucesso."
    detail = (err2 or out2 or f"release={rc1}, renew={rc2}").strip()[:140]
    return False, f"Falha ao renovar IP: {detail}"


def apply_dns_preset(adapter_name, preset_label):
    """Aplica DNS seguro ou restaura DHCP automático no adaptador especificado."""
    if not adapter_name or adapter_name == "N/D":
        return False, "Nenhum adaptador ativo identificado."
    if preset_label not in DNS_PRESETS:
        return False, "Preset de DNS inválido."
    servers = DNS_PRESETS[preset_label]
    safe_alias = adapter_name.replace("'", "''")
    if not servers:
        script = f"Set-DnsClientServerAddress -InterfaceAlias '{safe_alias}' -ResetServerAddresses"
    else:
        joined = ",".join(f"'{ip}'" for ip in servers)
        script = f"Set-DnsClientServerAddress -InterfaceAlias '{safe_alias}' -ServerAddresses @({joined})"
    rc, _, err = _run_ps(script, timeout=15)
    if rc == 0:
        _run_cmd(["ipconfig", "/flushdns"], timeout=8)
        applied = "DHCP Automático" if not servers else " / ".join(servers)
        return True, f"DNS de '{adapter_name}' alterado para {applied}."
    return False, f"Falha ao aplicar DNS (execute como Admin): {err.strip()[:140]}"


def reset_windows_proxy():
    """Desativa proxy e remove AutoConfigURL (PAC) do usuário atual."""
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
            for name in ("AutoConfigURL", "ProxyServer"):
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        return True, "Proxy e script AutoConfigURL resetados com sucesso."
    except Exception as exc:
        return False, f"Falha ao resetar proxy: {exc}"


def restore_default_hosts():
    """Faz backup do arquivo hosts atual (hosts.sysforge.bak) e restaura padrão limpo."""
    hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
    backup_path = hosts_path + ".sysforge.bak"
    try:
        if os.path.exists(hosts_path):
            shutil.copy2(hosts_path, backup_path)
        with open(hosts_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(DEFAULT_HOSTS_CONTENT)
        _run_cmd(["ipconfig", "/flushdns"], timeout=8)
        return True, f"Arquivo hosts restaurado (backup salvo em {backup_path})."
    except Exception as exc:
        return False, f"Falha ao restaurar hosts (requer Admin): {exc}"


def run_security_cleanup():
    """Executa limpeza de segurança: flush DNS, reset ARP e limpeza segura de temporários."""
    ok_net, msg_net = flush_dns_and_arp()
    removed = 0
    freed_bytes = 0
    temp_dirs = [os.environ.get("TEMP", ""), os.environ.get("TMP", ""), r"C:\Windows\Temp"]
    seen_dirs = set()
    for d in temp_dirs:
        if not d or not os.path.isdir(d):
            continue
        norm = os.path.normcase(os.path.abspath(d))
        if norm in seen_dirs:
            continue
        seen_dirs.add(norm)
        for root, dirs, files in os.walk(d, topdown=False):
            for fname in files:
                fpath = os.path.join(root, fname)
                try:
                    sz = os.path.getsize(fpath)
                    os.remove(fpath)
                    removed += 1
                    freed_bytes += sz
                except Exception:
                    continue
            for dname in dirs:
                try:
                    os.rmdir(os.path.join(root, dname))
                except Exception:
                    continue
    mb = freed_bytes / (1024 * 1024)
    return ok_net, f"{msg_net} | Temp limpo: {mb:.2f} MB ({removed} arquivos removidos)."


def update_defender_and_quick_scan():
    """Atualiza definições do Windows Defender e executa Verificação Rápida."""
    rc1, _, err1 = _run_ps("Update-MpSignature", timeout=90)
    rc2, _, err2 = _run_ps("Start-MpScan -ScanType QuickScan", timeout=300)
    if rc2 == 0:
        sig_msg = "Assinaturas atualizadas" if rc1 == 0 else "Assinaturas mantidas"
        return True, f"{sig_msg} e Verificação Rápida concluída com sucesso."
    detail = (err2 or err1 or "Falha desconhecida").strip()[:160]
    return False, f"Falha na verificação do Defender: {detail}"


def open_router_url(url):
    """Abre apenas URLs HTTP/HTTPS válidas no navegador padrão."""
    if not url or not url.lower().startswith(("http://", "https://")):
        return False
    webbrowser.open(url)
    return True


def open_windows_security():
    """Abre a central de Segurança do Windows."""
    try:
        os.startfile("windowsdefender:")
        return True
    except Exception:
        return False


def open_hosts_in_notepad():
    """Abre o arquivo hosts no Bloco de Notas."""
    try:
        subprocess.Popen(["notepad.exe", r"C:\Windows\System32\drivers\etc\hosts"])
        return True
    except Exception:
        return False


def build_text_report(net_data, sec_data, lan_devices, router_ports, bt_devices=None):
    """Gera relatório completo em texto puro para exportação local."""
    lines = [
        "============================================================",
        " SYSFORGE - RELATÓRIO DE REDE, MODEM E SEGURANÇA (SD-02)",
        f" Gerado em: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        "============================================================",
        "",
        "[1] REDE & MODEM ATIVO",
    ]
    if net_data:
        lines.extend([
            f"  Adaptador      : {net_data.get('adapter_name')} ({net_data.get('connection_type')})",
            f"  Descrição      : {net_data.get('adapter_desc')}",
            f"  Velocidade     : {net_data.get('link_speed')}",
            f"  IP Local       : {net_data.get('local_ip')}/{net_data.get('prefix_len')}",
            f"  Gateway/Modem  : {net_data.get('gateway_ip')}",
            f"  MAC do Modem   : {net_data.get('gateway_mac') or 'N/D'} ({net_data.get('gateway_vendor')})",
            f"  Identificação  : {net_data.get('router_name')}",
            f"  Painel Admin   : {', '.join(net_data.get('admin_urls', [])) or 'N/D'}",
            f"  DNS Ativo      : {', '.join(net_data.get('dns_servers', [])) or 'N/D'} [{net_data.get('dns_label')}]",
            f"  IP Público     : {net_data.get('public_ip')} ({net_data.get('cgnat_note') or 'N/D'})",
            f"  Ping 8.8.8.8   : {net_data.get('ping_8888_ms')} ms | Ping 1.1.1.1: {net_data.get('ping_1111_ms')} ms",
            f"  Resolução DNS  : {'OK' if net_data.get('dns_resolve_ok') else 'FALHA'}",
            f"  Wi-Fi do PC    : {net_data.get('wifi', {}).get('note', 'N/D')}",
        ])
    else:
        lines.append("  (Diagnóstico de rede ainda não executado.)")

    if router_ports:
        lines.extend(["", "[2] PORTAS VERIFICADAS NO GATEWAY LOCAL"])
        for p in router_ports:
            st = "ABERTA" if p["open"] else "Fechada"
            lines.append(f"  Porta {p['port']:<5} ({p['service']}) -> {st} [{p['risk']}]")

    if lan_devices:
        lines.extend(["", f"[3] DISPOSITIVOS NA REDE LOCAL ({len(lan_devices)})"])
        for d in lan_devices:
            lines.append(f"  {d['ip']:<15} | {d['mac']:<17} | {d['role']:<15} | {d['hostname']} | {d['vendor']}")

    if bt_devices:
        lines.extend(["", f"[3.1] DISPOSITIVOS BLUETOOTH ({len(bt_devices)})"])
        for b in bt_devices:
            lines.append(f"  - {b['name']} [{b['status']}]")

    if sec_data:
        lines.extend([
            "",
            f"[4] AUDITORIA DE SEGURANÇA DO WINDOWS — SCORE {sec_data['score']}/100 ({sec_data['verdict']})",
        ])
        for level, area, detail in sec_data.get("findings", []):
            lines.append(f"  [{level:<7}] {area}: {detail}")
        hosts_entries = sec_data.get("hosts", {}).get("entries", [])
        if hosts_entries:
            lines.extend(["", f"  Entradas Ativas no Arquivo hosts ({len(hosts_entries)}):"])
            for entry in hosts_entries:
                lines.append(f"    - {entry}")
        if sec_data.get("threats"):
            lines.extend(["", "  Histórico de Ameaças (Defender):"])
            for t in sec_data["threats"]:
                lines.append(
                    f"    - {t.get('ThreatName')} | Ativa={t.get('IsActive')} | Executou={t.get('DidThreatExecute')}"
                )
        if sec_data.get("listening_ports"):
            lines.extend(["", "  Portas TCP em Escuta (expostas):"])
            for p in sec_data["listening_ports"]:
                lines.append(f"    - {p['ip']}:{p['port']} ({p['process']}) [{p['risk']}] {p['label']}")

    lines.append("")
    lines.append("Fim do relatório — Singularity Dot // SysForge")
    return "\n".join(lines)


def build_json_report(net_data, sec_data, lan_devices, router_ports, bt_devices=None):
    """Serializa o relatório completo em JSON estruturado."""
    payload = {
        "generated_at": datetime.datetime.now().isoformat(),
        "network": net_data or {},
        "router_ports": router_ports or [],
        "lan_devices": lan_devices or [],
        "bluetooth_devices": bt_devices or [],
        "security_audit": sec_data or {},
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)

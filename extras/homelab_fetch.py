#!/usr/bin/env python3
"""Fetch homelab stats for the right-hand Conky gauges.

Everything goes through the Homepage dashboard, so no Proxmox credentials live on this
laptop: Homepage proxies the Proxmox API with its own stored token, and its service list
tells us which URLs to check. Output: key=value lines in $XDG_RUNTIME_DIR/conky-homelab.txt
(written atomically), read by gauges.lua. Run by Conky every ~15 s via ${texeci}.
"""
import ipaddress, json, os, ssl, subprocess, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

HOMEPAGE = os.environ.get("HOMELAB_HOMEPAGE", "http://homepage.lan:3000")  # set to your Homepage URL
PVE_GROUP, PVE_SERVICE = "Infrastructure", "Proxmox"
OUT = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "conky-homelab.txt")
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE


def get_json(path, timeout=6):
    with urllib.request.urlopen(HOMEPAGE + path, timeout=timeout) as r:
        return json.load(r)


def check(svc):
    name, href = svc
    t0 = time.monotonic()
    try:
        req = urllib.request.Request(href, method="GET", headers={"User-Agent": "conky-homelab"})
        urllib.request.urlopen(req, timeout=3, context=CTX).close()
        up = 1
    except urllib.error.HTTPError:
        up = 1                                   # it answered (401/403 etc.) → it's up
    except Exception:
        up = 0
    return name, up, int((time.monotonic() - t0) * 1000)


def clean(s):
    return str(s).replace("|", "/").replace("\n", " ")


def ago(iso):
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        s = (datetime.now(timezone.utc) - t).total_seconds()
    except Exception:
        return ""
    if s < 3600:
        return f"{int(s // 60)}m ago"
    if s < 86400:
        return f"{int(s // 3600)}h ago"
    return f"{int(s // 86400)}d ago"


def local_addresses():
    """IPv4 addresses on this machine's real interfaces (not Tailscale or loopback)."""
    try:
        out = json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True, timeout=5).stdout)
    except Exception:
        return []
    return [a["local"] for i in out if i.get("ifname") not in ("lo", "tailscale0") and "UP" in i.get("flags", [])
            for a in i.get("addr_info", []) if a.get("local")]


def home_or_away(st):
    """home: this machine sits on a LAN that a tailnet peer (your subnet router) advertises.
    Override with HOMELAB_HOME_NET=192.168.1.0/24 (comma-separated) if you don't advertise routes."""
    nets = [n for n in os.environ.get("HOMELAB_HOME_NET", "").split(",") if n.strip()]
    if not nets:
        for p in st.get("Peer", {}).values():
            nets += [r for r in (p.get("PrimaryRoutes") or []) if ":" not in r and not r.startswith("0.0.0.0")]
    if not nets:
        return "?"
    try:
        nets = [ipaddress.ip_network(n.strip(), strict=False) for n in nets]
        mine = [ipaddress.ip_address(a) for a in local_addresses()]
    except ValueError:
        return "?"
    return "home" if any(a in n for a in mine for n in nets) else "away"


def tailscale_lines():
    """tsmode=home|away|down, then tsdev=name|ip|online|self|ago|exit lines (self first)."""
    try:
        st = json.loads(subprocess.run(["tailscale", "status", "--json"], capture_output=True,
                                       text=True, timeout=5).stdout)
    except Exception:
        return ["tsmode=down"]
    if st.get("BackendState") != "Running":
        return ["tsmode=down"]
    mode = home_or_away(st)
    out = [f"tsmode={mode}"]
    peers = [(st["Self"], True)] + [(p, False) for p in st.get("Peer", {}).values()]
    peers.sort(key=lambda x: (not x[1], not x[0].get("Online"), x[0].get("DNSName", "")))
    for p, me in peers:
        name = (p.get("DNSName") or p.get("HostName", "?")).split(".")[0]
        ip = (p.get("TailscaleIPs") or ["?"])[0]
        on = 1 if (me or p.get("Online")) else 0
        out.append("tsdev=" + "|".join(clean(x) for x in (
            name, ip, on, 1 if me else 0, "" if on else ago(p.get("LastSeen", "")),
            1 if p.get("ExitNode") else 0)))
    return out


def main():
    lines = [f"ts={int(time.time())}"] + tailscale_lines()
    try:
        q = f"/api/services/proxy?group={PVE_GROUP}&service={PVE_SERVICE}&index=0&endpoint=cluster/resources"
        res = get_json(q.replace(" ", "%20"))["data"]
        lines.append("ok=1")
        for r in res:
            t = r.get("type")
            if t == "node":
                lines.append("node=" + "|".join(clean(r.get(k, 0)) for k in
                             ("node", "status", "cpu", "maxcpu", "mem", "maxmem", "disk", "maxdisk", "uptime")))
            elif t in ("qemu", "lxc"):
                lines.append("guest=" + "|".join(clean(r.get(k, 0)) for k in
                             ("type", "vmid", "name", "status", "cpu", "maxcpu", "mem", "maxmem")))
            elif t == "storage" and r.get("maxdisk"):
                lines.append("storage=" + "|".join(clean(r.get(k, 0)) for k in ("storage", "disk", "maxdisk")))
    except Exception as e:
        lines.append("ok=0")
        lines.append("err=" + clean(type(e).__name__))
    try:
        # one entry per host: tiles that share a server (e.g. several Home Assistant
        # dashboards) collapse into a single dot named after their Homepage group
        hosts = {}
        for g in get_json("/api/services"):
            for s in g.get("services", []):
                href = s.get("href", "")
                if href.startswith("http"):
                    hosts.setdefault(urllib.parse.urlsplit(href).netloc, (g["name"], []))[1].append((s["name"], href))
        uniq = [(tiles[0][0] if len(tiles) == 1 else group, tiles[0][1]) for group, tiles in hosts.values()]
        with ThreadPoolExecutor(8) as ex:
            for name, up, ms in ex.map(check, uniq):
                lines.append(f"svc={clean(name)}|{up}|{ms}")
    except Exception:
        pass
    tmp = OUT + ".tmp"
    with open(tmp, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()

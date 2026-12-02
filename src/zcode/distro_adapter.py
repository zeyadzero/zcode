"""Distro adapter: detect the host distro and map sysadmin tasks to its
native tools. Ubuntu is the primary target (apt/ufw/netplan/AppArmor);
Fedora/RHEL mapping (dnf/firewalld/SELinux) is included for the .rpm side.
Pure stdlib, no new dependencies."""
import os
import shutil

FAMILIES = {
    "debian": {"ubuntu", "debian", "linuxmint", "pop", "kali", "raspbian", "zorin"},
    "rhel": {"rhel", "fedora", "centos", "rocky", "almalinux", "ol"},
    "suse": {"opensuse-leap", "opensuse-tumbleweed", "sles", "sled"},
    "arch": {"arch", "manjaro", "endeavouros"},
}

# task -> {family: command as argv}. Read-only inspection commands only;
# anything that changes the system is typed by the user in the custom box.
TASKS = {
    "pkg_list": {
        "debian": ["dpkg-query", "-W", "-f=${Package} ${Version}\n"],
        "rhel": ["rpm", "-qa"],
        "suse": ["rpm", "-qa"],
        "arch": ["pacman", "-Q"],
    },
    "pkg_search": {  # appended with the search term
        "debian": ["apt-cache", "search"],
        "rhel": ["dnf", "search"],
        "suse": ["zypper", "search"],
        "arch": ["pacman", "-Ss"],
    },
    "pkg_files_owner": {  # appended with the file path
        "debian": ["dpkg", "-S"],
        "rhel": ["rpm", "-qf"],
        "suse": ["rpm", "-qf"],
        "arch": ["pacman", "-Qo"],
    },
    "fw_status": {
        "debian": ["ufw", "status", "verbose"],
        "rhel": ["firewall-cmd", "--list-all"],
        "suse": ["firewall-cmd", "--list-all"],
        "arch": ["nft", "list", "ruleset"],
    },
    "secmod_status": {
        "debian": ["aa-status"],
        "rhel": ["getenforce"],
        "suse": ["aa-status"],
        "arch": ["aa-status"],
    },
    "net_addrs": {
        "debian": ["ip", "-brief", "addr"],
        "rhel": ["ip", "-brief", "addr"],
        "suse": ["ip", "-brief", "addr"],
        "arch": ["ip", "-brief", "addr"],
    },
    "net_config": {
        "debian": ["netplan", "get"],
        "rhel": ["nmcli", "connection", "show"],
        "suse": ["nmcli", "connection", "show"],
        "arch": ["networkctl", "status"],
    },
}

TOOL_LABEL = {
    "pkg": {"debian": "apt/dpkg", "rhel": "dnf/rpm", "suse": "zypper/rpm", "arch": "pacman"},
    "firewall": {"debian": "ufw (+nftables)", "rhel": "firewalld", "suse": "firewalld",
                 "arch": "nftables"},
    "secmod": {"debian": "AppArmor", "rhel": "SELinux", "suse": "AppArmor", "arch": "AppArmor"},
    "netcfg": {"debian": "netplan/NetworkManager", "rhel": "NetworkManager",
               "suse": "NetworkManager/wicked", "arch": "systemd-networkd"},
}


def detect():
    info = {"id": "unknown", "id_like": "", "name": "Linux", "version": ""}
    try:
        with open("/etc/os-release") as fh:
            for line in fh:
                if "=" not in line:
                    continue
                k, v = line.strip().split("=", 1)
                v = v.strip().strip('"')
                if k == "ID":
                    info["id"] = v
                elif k == "ID_LIKE":
                    info["id_like"] = v
                elif k == "PRETTY_NAME":
                    info["name"] = v
                elif k == "VERSION_ID":
                    info["version"] = v
    except OSError:
        pass
    ids = {info["id"]} | set(info["id_like"].split())
    family = "unknown"
    for fam, members in FAMILIES.items():
        if ids & members:
            family = fam
            break
    systemd = os.path.isdir("/run/systemd/system")
    return {
        "id": info["id"], "id_like": info["id_like"], "name": info["name"],
        "version": info["version"], "family": family, "systemd": systemd,
        "pkg": TOOL_LABEL["pkg"].get(family, "?"),
        "firewall": TOOL_LABEL["firewall"].get(family, "?"),
        "secmod": TOOL_LABEL["secmod"].get(family, "?"),
        "netcfg": TOOL_LABEL["netcfg"].get(family, "?"),
    }


def task_cmd(task, family, extra=()):
    """argv for a task on a family, or None when the tool is not installed."""
    cmd = TASKS.get(task, {}).get(family) or TASKS.get(task, {}).get("debian")
    if not cmd:
        return None
    if shutil.which(cmd[0]) is None:
        return None
    return list(cmd) + list(extra)

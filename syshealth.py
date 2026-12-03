#!/usr/bin/env python3
"""
syshealth - Zero-dependency Linux system, dual-boot, and kernel readiness auditor.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

GREEN = "\033[92m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"


def supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def check_os_base() -> dict:
    os_release = Path("/etc/os-release").read_text()
    is_2604 = "resolute" in os_release.lower() or "26.04" in os_release
    pretty = next(
        (line.split("=", 1)[1].strip('"') for line in os_release.splitlines() if line.startswith("PRETTY_NAME=")),
        "Unknown",
    )
    return {"name": "OS Base", "ok": is_2604, "detail": pretty}


def check_kernel() -> dict:
    rel = platform.release()
    major = int(rel.split(".")[0])
    return {"name": "Kernel Version", "ok": major >= 7, "detail": rel}


def check_secure_boot() -> dict:
    try:
        out = subprocess.check_output(["mokutil", "--sb-state"], text=True, stderr=subprocess.STDOUT).strip()
        return {"name": "Secure Boot", "ok": "enabled" in out.lower(), "detail": out}
    except Exception as e:
        return {"name": "Secure Boot", "ok": False, "detail": str(e)}


def check_tpm() -> dict:
    tpm_present = Path("/dev/tpm0").exists() or Path("/dev/tpmrm0").exists()
    return {
        "name": "TPM 2.0 Device",
        "ok": tpm_present,
        "detail": "/dev/tpmrm0 active" if tpm_present else "No TPM device node found",
    }


def check_cmdline() -> dict:
    cmdline = Path("/proc/cmdline").read_text().strip()
    required = ["lockdown=integrity", "bpf"]
    missing = [flag for flag in required if flag not in cmdline]
    return {
        "name": "EAC Kernel Flags",
        "ok": len(missing) == 0,
        "detail": "All present" if not missing else f"Missing: {', '.join(missing)}",
    }


def check_grub_dropins() -> dict:
    stealth = Path("/etc/default/grub.d/99_stealth.cfg")
    eac = Path("/etc/default/grub.d/eac.cfg")
    grub_cfg = Path("/boot/grub/grub.cfg")

    files_ok = stealth.exists() and stealth.stat().st_size > 0 and eac.exists() and eac.stat().st_size > 0
    if not files_ok:
        return {"name": "GRUB Drop-ins", "ok": False, "detail": "99_stealth.cfg or eac.cfg missing/empty"}

    if grub_cfg.exists():
        newest_dropin = max(stealth.stat().st_mtime, eac.stat().st_mtime)
        if grub_cfg.stat().st_mtime < newest_dropin:
            return {
                "name": "GRUB Drop-ins",
                "ok": False,
                "detail": "Drop-ins modified after last update-grub (run sudo update-grub)",
            }

    return {"name": "GRUB Drop-ins", "ok": True, "detail": "99_stealth.cfg & eac.cfg synced"}


def check_gpu_iommu() -> dict:
    iommu_groups = list(Path("/sys/kernel/iommu_groups").glob("*")) if Path("/sys/kernel/iommu_groups").exists() else []
    amd_gpu = False
    for vendor_path in Path("/sys/class/drm").glob("card[0-9]/device/vendor"):
        try:
            if vendor_path.read_text().strip().lower() == "0x1002":
                amd_gpu = True
                break
        except OSError:
            pass

    ok = amd_gpu and len(iommu_groups) > 0
    return {
        "name": "AMD GPU & IOMMU",
        "ok": ok,
        "detail": f"AMD GPU active, {len(iommu_groups)} IOMMU groups"
        if ok
        else f"AMD={amd_gpu}, IOMMU groups={len(iommu_groups)}",
    }


def check_memory() -> dict:
    mem_total_kb = 0
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemTotal:"):
            mem_total_kb = int(line.split()[1])
            break
    ram_gb = mem_total_kb / (1024**2)
    return {
        "name": "System Memory",
        "ok": ram_gb >= 15.0,
        "detail": f"{ram_gb:.1f} GB RAM detected",
    }


def check_disk() -> dict:
    _, _, free = shutil.disk_usage("/")
    free_gb = free / (1024**3)
    return {
        "name": "Root Free Space",
        "ok": free_gb >= 15.0,
        "detail": f"{free_gb:.1f} GB free",
    }


def main():
    parser = argparse.ArgumentParser(
        prog="syshealth",
        description="Audit Linux dual-boot, GRUB sync, GPU/IOMMU, and EAC kernel readiness.",
    )
    parser.add_argument("--json", action="store_true", help="Output results as structured JSON")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any check fails")
    parser.add_argument("-f", "--only-fail", action="store_true", help="Only display failed checks")
    args = parser.parse_args()

    results = [
        check_os_base(),
        check_kernel(),
        check_secure_boot(),
        check_tpm(),
        check_cmdline(),
        check_grub_dropins(),
        check_gpu_iommu(),
        check_memory(),
        check_disk(),
    ]

    displayed = [r for r in results if not r["ok"]] if args.only_fail else results
    use_color = supports_color()

    if args.json:
        print(json.dumps(displayed, indent=2))
    else:
        header = f"{CYAN}=== System & EAC Readiness Audit ==={RESET}" if use_color else "=== System & EAC Readiness Audit ==="
        print(header)
        if not displayed:
            msg = f"{GREEN}All checks passed!{RESET}" if use_color else "All checks passed!"
            print(msg)
        for item in displayed:
            if use_color:
                tag = f"{GREEN}[PASS]{RESET}" if item["ok"] else f"{RED}[FAIL]{RESET}"
            else:
                tag = "[PASS]" if item["ok"] else "[FAIL]"
            print(f"{tag} {item['name']:<20} -> {item['detail']}")

    if args.strict and not all(item["ok"] for item in results):
        sys.exit(1)


if __name__ == "__main__":
    main()

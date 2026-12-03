#!/usr/bin/env python3
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

__version__ = "1.0.0"

EAC_REQUIRED_FLAGS = [
    "lockdown=integrity",
    "bpf",
]

DEFAULT_GRUB_DROPINS = ["99_stealth.cfg", "eac.cfg"]


def supports_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR") is not None:
        return False
    return sys.stdout.isatty()


def paint(text: str, code: str, enabled: bool) -> str:
    if not enabled or not code:
        return text
    return f"\033[{code}m{text}\033[0m"


def read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def run_cmd(args: list[str]) -> tuple[int, str]:
    if not shutil.which(args[0]):
        return 127, ""
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=5)
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode, out
    except OSError:
        return 1, ""


def check_os_base() -> dict:
    info = {}
    os_release = read_text("/etc/os-release")
    for line in os_release.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip().strip('"')

    pretty = info.get("PRETTY_NAME") or platform.platform()
    lower = pretty.lower()
    ok = any(name in lower for name in ("linux mint", "ubuntu"))
    return {
        "name": "OS Base",
        "passed": ok,
        "detail": pretty,
        "fix": None if ok else "Run on a supported Linux Mint or Ubuntu base.",
    }


def check_kernel_version() -> dict:
    release = platform.release()
    parts = []
    for token in release.split("-")[0].split("."):
        if token.isdigit():
            parts.append(int(token))
        else:
            break
    major = parts[0] if parts else 0
    ok = major >= 7
    return {
        "name": "Kernel Version",
        "passed": ok,
        "detail": release,
        "fix": None if ok else "Upgrade to Linux kernel 7.0 or newer.",
    }


def check_secure_boot() -> dict:
    rc, out = run_cmd(["mokutil", "--sb-state"])
    if rc == 0 and "enabled" in out.lower():
        return {
            "name": "Secure Boot",
            "passed": True,
            "detail": "SecureBoot enabled",
            "fix": None,
        }

    efi_vars = list(Path("/sys/firmware/efi/efivars").glob("SecureBoot-*"))
    for var in efi_vars:
        try:
            data = var.read_bytes()
            if data and data[-1] == 1:
                return {
                    "name": "Secure Boot",
                    "passed": True,
                    "detail": "SecureBoot enabled",
                    "fix": None,
                }
        except OSError:
            pass

    return {
        "name": "Secure Boot",
        "passed": False,
        "detail": out or "SecureBoot disabled or unavailable",
        "fix": "Enable Secure Boot in your UEFI/BIOS firmware settings.",
    }


def check_tpm2() -> dict:
    tpmrm0 = Path("/dev/tpmrm0")
    if tpmrm0.exists():
        return {
            "name": "TPM 2.0 Device",
            "passed": True,
            "detail": "/dev/tpmrm0 active",
            "fix": None,
        }
    return {
        "name": "TPM 2.0 Device",
        "passed": False,
        "detail": "/dev/tpmrm0 not found",
        "fix": "Enable fTPM / discrete TPM 2.0 in UEFI/BIOS and verify kernel TPM support.",
    }


def check_eac_flags() -> dict:
    cmdline = read_text("/proc/cmdline")
    tokens = set(cmdline.split())
    active_lsms = {x.strip() for x in read_text("/sys/kernel/security/lsm").split(",") if x.strip()}
    for tok in tokens:
        if tok.startswith("lsm="):
            active_lsms.update(x.strip() for x in tok.split("=", 1)[1].split(",") if x.strip())

    missing = []
    for flag in EAC_REQUIRED_FLAGS:
        if flag == "bpf":
            if "bpf" not in tokens and "bpf" not in active_lsms:
                missing.append(flag)
        elif flag not in tokens:
            missing.append(flag)

    if not missing:
        return {
            "name": "EAC Kernel Flags",
            "passed": True,
            "detail": "All present",
            "fix": None,
        }
    return {
        "name": "EAC Kernel Flags",
        "passed": False,
        "detail": f"Missing: {', '.join(missing)}",
        "fix": f"Ensure {', '.join(missing)} is in GRUB/LSM args, run 'sudo update-grub', and reboot.",
    }


def check_grub_dropins(dropin_names: list[str]) -> dict:
    grub_dir = Path("/etc/default/grub.d")
    grub_cfg = Path("/boot/grub/grub.cfg")

    if not dropin_names:
        return {
            "name": "GRUB Drop-ins",
            "passed": True,
            "detail": "No drop-ins configured",
            "fix": None,
        }

    found_paths: list[Path] = []
    missing_names: list[str] = []
    for name in dropin_names:
        p = grub_dir / name
        if p.exists():
            found_paths.append(p)
        else:
            missing_names.append(name)

    if not found_paths:
        return {
            "name": "GRUB Drop-ins",
            "passed": False,
            "detail": f"Not found in /etc/default/grub.d: {', '.join(missing_names)}",
            "fix": "Create the expected GRUB drop-in files or pass --grub-files with your drop-in names.",
        }

    if not grub_cfg.exists():
        return {
            "name": "GRUB Drop-ins",
            "passed": False,
            "detail": "/boot/grub/grub.cfg missing",
            "fix": "Run 'sudo update-grub' to generate /boot/grub/grub.cfg.",
        }

    cfg_mtime = grub_cfg.stat().st_mtime
    stale = [p.name for p in found_paths if p.stat().st_mtime > cfg_mtime]

    if stale:
        return {
            "name": "GRUB Drop-ins",
            "passed": False,
            "detail": f"Out of sync: {', '.join(stale)}",
            "fix": "Run 'sudo update-grub' (and reboot if needed) to apply recent GRUB changes.",
        }

    names_str = " & ".join(p.name for p in found_paths)
    extra = f" (missing: {', '.join(missing_names)})" if missing_names else ""
    return {
        "name": "GRUB Drop-ins",
        "passed": True,
        "detail": f"{names_str} synced{extra}",
        "fix": None,
    }


def check_amd_gpu_iommu() -> dict:
    has_amd_gpu = False
    for vendor_file in Path("/sys/bus/pci/devices").glob("*/vendor"):
        vendor = read_text(str(vendor_file)).lower()
        if vendor == "0x1002":
            has_amd_gpu = True
            break

    iommu_groups = len(list(Path("/sys/kernel/iommu_groups").iterdir())) if Path("/sys/kernel/iommu_groups").exists() else 0

    if has_amd_gpu and iommu_groups > 0:
        return {
            "name": "AMD GPU & IOMMU",
            "passed": True,
            "detail": f"AMD GPU active, {iommu_groups} IOMMU groups",
            "fix": None,
        }

    hints = []
    if not has_amd_gpu:
        hints.append("verify AMD GPU (0x1002) detection")
    if iommu_groups == 0:
        hints.append("enable IOMMU (amd_iommu=on / iommu=pt) in BIOS/GRUB")
    return {
        "name": "AMD GPU & IOMMU",
        "passed": False,
        "detail": f"AMD GPU: {'yes' if has_amd_gpu else 'no'}, IOMMU groups: {iommu_groups}",
        "fix": " and ".join(hints).capitalize() + ".",
    }


def check_memory() -> dict:
    meminfo = read_text("/proc/meminfo")
    total_kb = 0
    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                total_kb = int(parts[1])
            break

    gib = total_kb / (1024 * 1024)
    ok = gib >= 8.0
    return {
        "name": "System Memory",
        "passed": ok,
        "detail": f"{gib:.1f} GB RAM detected",
        "fix": None if ok else "At least 8 GB of system RAM is recommended.",
    }


def check_disk_space() -> dict:
    usage = shutil.disk_usage("/")
    free_gb = usage.free / (1024 ** 3)
    ok = free_gb >= 20.0
    return {
        "name": "Root Free Space",
        "passed": ok,
        "detail": f"{free_gb:.1f} GB free",
        "fix": None if ok else "Free up at least 20 GB on '/' for updates and logs.",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="syshealth",
        description="Audit Linux system, boot, hardware, and readiness health.",
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any check fails")
    parser.add_argument("--only-fail", action="store_true", help="Only display failed checks")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color output")
    parser.add_argument(
        "--grub-files",
        default=os.environ.get("SYSHEALTH_GRUB_FILES", ",".join(DEFAULT_GRUB_DROPINS)),
        help="Comma-separated GRUB drop-in filenames in /etc/default/grub.d",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dropins = [x.strip() for x in args.grub_files.split(",") if x.strip()]
    color = supports_color(args.no_color)

    results = [
        check_os_base(),
        check_kernel_version(),
        check_secure_boot(),
        check_tpm2(),
        check_eac_flags(),
        check_grub_dropins(dropins),
        check_amd_gpu_iommu(),
        check_memory(),
        check_disk_space(),
    ]

    any_failed = any(not r["passed"] for r in results)
    displayed = [r for r in results if not args.only_fail or not r["passed"]]

    if args.json:
        print(json.dumps({"version": __version__, "passed": not any_failed, "checks": displayed}, indent=2))
    else:
        print(paint("=== System & EAC Readiness Audit ===", "1;34", color))
        for item in displayed:
            name = f"{item['name']:<20}"
            if item["passed"]:
                tag = paint("[PASS]", "32", color)
                detail = item["detail"]
            else:
                tag = paint("[FAIL]", "31", color)
                detail = paint(item["detail"], "33", color)
            print(f"{tag} {name} -> {detail}")
            if not item["passed"] and item.get("fix"):
                print(paint(f"       Fix: {item['fix']}", "36", color))

    if args.strict and any_failed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

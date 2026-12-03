# syshealth

A fast, lightweight Python CLI tool that checks if your Linux Mint / Ubuntu setup is healthy and ready to go—without needing to install any extra Python packages.

## Why I built this
Whenever a kernel update drops or you tweak GRUB configs, it's easy to forget a flag, miss running `update-grub`, or have Secure Boot / TPM / IOMMU act up. Along with those boot and security checks, it also runs a few simple system diagnostics (like RAM and root disk space) so you can spot obvious bottlenecks in one command instead of running separate checks every time.

## Example Output

![syshealth output](https://github.com/octav124/syshealth/releases/download/v1.0/syshealth.png)

## What it checks
- **OS & Kernel:** Makes sure you're on a supported Mint/Ubuntu base and running Kernel 7.0+.
- **Secure Boot & TPM 2.0:** Verifies Secure Boot is enabled and `/dev/tpmrm0` is active.
- **Boot Flags & GRUB Sync:** Checks `/proc/cmdline` for required flags and warns you if GRUB drop-in files are out of sync with `/boot/grub/grub.cfg` (configurable via `--grub-files` or `SYSHEALTH_GRUB_FILES`).
- **Simple Diagnostics & Hardware:** Checks your AMD GPU (`0x1002`), IOMMU groups, system RAM, and free disk space on `/`.

## Quick Install

~~~bash
git clone https://github.com/octav124/syshealth.git
cd syshealth
./install.sh
~~~

To uninstall later:

~~~bash
./install.sh --uninstall
~~~

## Usage

~~~bash
# Run a full check
syshealth

# Check version
syshealth --version

# Only show things that failed (with fix hints)
syshealth --only-fail

# Specify custom GRUB drop-in filenames
syshealth --grub-files my_custom.cfg,another.cfg

# Output as JSON (handy for scripts)
syshealth --json

# Return exit code 1 if anything fails
syshealth --strict
~~~

## License
MIT License — see [LICENSE](LICENSE).

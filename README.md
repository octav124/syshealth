# syshealth

A fast, lightweight Python CLI tool that checks if your Linux Mint / Ubuntu setup is healthy and ready to go—without needing to install any extra Python packages.

## Why I built this
Whenever a kernel update drops or you tweak GRUB configs, it's easy to forget a flag, miss running `update-grub`, or have Secure Boot / TPM / IOMMU act up. Instead of running a bunch of separate terminal commands every time, `syshealth` checks everything in one shot.

## Example Output

![syshealth output](syshealth.png)

## What it checks
- **OS & Kernel:** Makes sure you're on the right base and running Kernel 7.0+.
- **Secure Boot & TPM 2.0:** Verifies Secure Boot is enabled and `/dev/tpmrm0` is active.
- **Boot Flags & GRUB Sync:** Checks `/proc/cmdline` for required flags and warns you if you edited your GRUB drop-in files without running `sudo update-grub`.
- **Hardware & Storage:** Confirms your AMD GPU (`0x1002`), IOMMU groups, RAM, and free disk space look good.

## Quick Install

~~~bash
git clone https://github.com/octav124/syshealth.git
cd syshealth
./install.sh
~~~

## Usage

~~~bash
# Run a full check
syshealth

# Only show things that failed
syshealth --only-fail

# Output as JSON (handy for scripts)
syshealth --json

# Return exit code 1 if anything fails
syshealth --strict
~~~

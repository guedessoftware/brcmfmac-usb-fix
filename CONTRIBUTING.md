# Contributing

This project welcomes review and reproduction of two hardware-observed Linux
USB/brcmfmac problems. It is experimental. Please distinguish observed hardware
results, source inspection, unit tests and hypotheses in reports and patches.

Start with [README.en.md](README.en.md) or the [Portuguese README](README.md).
The current open review items are listed in the English README and
[docs/UPSTREAM.md](docs/UPSTREAM.md), including the v2 hardware validation and concurrency review. The thread-start
cleanup is corrected in v2, with regression coverage of the actual callback.

## Reports

Include the kernel release, adapter VID/PID and revision, USB speed, whether
the failure follows adapter power loss or a warm reboot, and the relevant
driver log messages. For this exact test kernel, `scripts/check-live.py` records
descriptor parsing and interface state without changing the connection.
Private `evidence/local-*` captures are ignored by Git; review any attachment
before posting and remove credentials, SSIDs, network addresses and unrelated
device information. Preserve original captures privately when filtering logs.

Oversized EP0 reads are optional diagnostic operations, not a prerequisite for
using the offline tests. Do not unbind a working adapter merely to report it.
Describe any manual module load/reload before declaring automatic boot success.

## Changes

Keep USB core and brcmfmac changes in separate patches. Preserve original
copyright notices and per-file licenses. Do not widen device matching or invent
missing descriptors without hardware evidence. Do not include firmware,
private signing keys, build trees or compiled modules in a pull request.

Run `make test` after relevant source changes. New tests should target failure
modes and device scoping rather than restating implementation details. State
which kernel/configuration was compiled and what hardware was actually tested.
Tests of a changed candidate must identify that candidate; the existing boot
evidence establishes only the version recorded in its report.

The installer and GRUB scripts are opt-in tools for the original test host.
Changes to them need failure/rollback review as well as shell syntax checks.
Use an isolated module/kernel and retain a working fallback for hardware tests.

## Kernel submission

GitHub review is welcome, and kernel integration follows the subsystem mailing
list process. Check current MAINTAINERS, prepare plain-text patches, and follow
the [kernel submission guide](https://docs.kernel.org/process/submitting-patches.html).
Human submitters must review and take responsibility for their contributions
and provide their own DCO sign-off. No contributor identity or validation tag
should be added without that person's participation.

#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — mwccps1/r5-ps1
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

rebrew_run /opt/mwccps1-r5/mwccwrap.exe -dll /opt/mwccps1-r5/cc_mips.dll "$@"

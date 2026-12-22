#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — mwccdc/r1-fc4-dreamcast
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

rebrew_run /opt/mwccdc-r1-fc4/mwccwrap.exe -dll /opt/mwccdc-r1-fc4/mwcc_sh.dll "$@"

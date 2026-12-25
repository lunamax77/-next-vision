#!/bin/sh
# CoreServer 30 9-11 * * * (JST)
cd "$(dirname "$0")" || exit 1
exec /bin/sh ./hourly.sh --group-half

#!/bin/bash
# Synthbox Link: runs the sampler, then whichever app it hands over to, back and forth.
# Each app leaves /roms/synthbox/link/handoff.json {"to": "vhs" | "synthbox", ...} when it
# wants the other one to open next. No handoff file = back to the menu.
#   link_chain.sh <sampler.py> [sampler args...]
PY="$1"; shift
LINK="${SBX_LINK:-/roms/synthbox/link}"
VHS="${SBX_VHS:-/roms/synthbox-vhs/vhs.py}"
next_app() { [ -f "$LINK/handoff.json" ] && python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("to",""))' "$LINK/handoff.json" 2>/dev/null; }
python3 "$PY" "$@"
echo "sampler exit $?"
for _ in $(seq 1 100); do
    case "$(next_app)" in
        vhs)
            [ -f "$VHS" ] || { rm -f "$LINK/handoff.json"; break; }
            echo "link: synthbox -> vhs"
            python3 "$VHS"
            echo "vhs exit $?" ;;
        synthbox)
            echo "link: vhs -> synthbox"
            python3 "$PY" ;;
        *) break ;;
    esac
done

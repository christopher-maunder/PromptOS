#!/bin/bash
# Runs test groups on a throwaway VM built with your own vmkey.pub. Never use a VM you care about:
# the tests answer approvals by themselves, install software and change settings.
# usage: tests/run.sh IP PRIVATE_KEY [GROUP...]
IP=$1; KEY=$2; shift 2; cd "$(dirname "$0")" || exit 1
S=(ssh -i "$KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new "user@$IP")
for f in suite.py unit.py env.sh; do "${S[@]}" "cat > /tmp/$f" < $f; done
"${S[@]}" '. /tmp/env.sh; python3 /tmp/unit.py | grep -v "^ok "; true' < /dev/null
for g in "${@:-traps}"; do "${S[@]}" ". /tmp/env.sh; python3 /tmp/suite.py $g" < /dev/null; done

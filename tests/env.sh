# Same surroundings as the real prompt, taken from its running process.
P=$(pgrep -f 'promptos/[u]i.py' | head -1); while IFS= read -r -d '' v; do case $v in DISPLAY=*|WAYLAND_DISPLAY=*|XDG_*|DBUS_*|MOZ_*|LANG=*) export "$v";; esac; done < /proc/$P/environ

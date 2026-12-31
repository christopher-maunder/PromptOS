if [ "$(id -un)" = user ] && [ "$(tty)" = /dev/tty1 ]; then
  export WLR_RENDERER_ALLOW_SOFTWARE=1 XDG_CURRENT_DESKTOP=labwc MOZ_ENABLE_WAYLAND=1
  [ -e /dev/dri/renderD128 ] || export WLR_RENDERER=pixman
  # The Super key shortcut needs the name of the screen, which differs per computer.
  c=/etc/xdg/labwc; d=$XDG_RUNTIME_DIR/labwc
  for s in /sys/class/drm/card*-*/status; do
    if [ "$(cat "$s" 2>/dev/null)" = connected ]; then
      o=${s%/status}; o=${o##*/}; o=${o#card*-}
      mkdir -p "$d" && cp "$c"/* "$d"/ && sed -i "s/output=\"Virtual-1\"/output=\"$o\"/" "$d/rc.xml" && c=$d
      break
    fi
  done
  exec labwc -C "$c" >"$XDG_RUNTIME_DIR/labwc.log" 2>&1
fi

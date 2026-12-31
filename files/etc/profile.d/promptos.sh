if [ "$(id -un)" = user ] && [ "$(tty)" = /dev/tty1 ]; then
  export WLR_RENDERER_ALLOW_SOFTWARE=1 XDG_CURRENT_DESKTOP=labwc MOZ_ENABLE_WAYLAND=1
  [ -e /dev/dri/renderD128 ] || export WLR_RENDERER=pixman
  exec labwc -C /etc/xdg/labwc >"$XDG_RUNTIME_DIR/labwc.log" 2>&1
fi

# Builds a newer labwc (window previews in Alt+Tab) for Debian 13, with its wlroots built in.
FROM debian:trixie AS labwc
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates build-essential meson ninja-build pkg-config cmake \
 libwayland-dev wayland-protocols libxkbcommon-dev libdrm-dev libgbm-dev libegl-dev libgles-dev libinput-dev libseat-dev libudev-dev hwdata \
 libpixman-1-dev liblcms2-dev libliftoff-dev libdisplay-info-dev libxcb1-dev libxcb-composite0-dev libxcb-dri3-dev libxcb-present-dev \
 libxcb-render-util0-dev libxcb-res0-dev libxcb-ewmh-dev libxcb-icccm4-dev libxcb-xinput-dev libxcb-errors-dev libxcb-shm0-dev libxcb-xfixes0-dev \
 xwayland libcairo2-dev libpango1.0-dev libglib2.0-dev libxml2-dev libpng-dev librsvg2-dev libsfdo-dev scdoc gettext
RUN git clone -q --depth 1 -b 0.9.8 https://github.com/labwc/labwc.git /src && git clone -q --depth 1 -b 0.19.3 https://gitlab.freedesktop.org/wlroots/wlroots.git /src/subprojects/wlroots \
 && test "$(git -C /src rev-parse HEAD)" = 42bee04163149e4209517d645435156ca8aff6de \
 && test "$(git -C /src/subprojects/wlroots rev-parse HEAD)" = 88a869855742281c98c22cab9641b317b8d065ef
RUN cd /src && meson setup b --prefix=/usr/local --buildtype=release -Dxwayland=enabled --force-fallback-for=wlroots -Dwlroots:default_library=static \
 -Dwlroots:examples=false -Dwlroots:xwayland=enabled && ninja -C b && DESTDIR=/out meson install -C b --skip-subprojects && strip /out/usr/local/bin/labwc \
 && mkdir -p /keep/usr/local/bin /keep/usr/local/share && cp /out/usr/local/bin/* /keep/usr/local/bin/ && cp -r /out/usr/local/share/man /keep/usr/local/share/

FROM debian:trixie
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends systemd systemd-sysv udev dbus dbus-user-session libpam-systemd \
 linux-image-amd64 initramfs-tools btrfs-progs zstd sudo openssh-server network-manager iproute2 iputils-ping curl ca-certificates \
 less nano procps file xz-utils unzip kbd labwc foot xwayland fonts-dejavu fonts-noto-color-emoji libgl1-mesa-dri \
 python3-textual python3-httpx bubblewrap libgomp1 libssl3t64 firefox-esr pcmanfm mousepad adwaita-icon-theme librsvg2-common libnss-myhostname \
 flatpak libglib2.0-bin gsettings-desktop-schemas dconf-gsettings-backend wlrctl waybar wl-clipboard extrepo pipx python3-yaml pipewire pipewire-pulse pipewire-alsa wireplumber pulseaudio-utils xdg-desktop-portal xdg-desktop-portal-gtk fonts-inter hyperv-daemons
RUN sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources && sed -i 's/^# *- \(contrib\|non-free\)$/- \1/' /etc/extrepo/config.yaml
ADD https://github.com/ggml-org/llama.cpp/releases/download/b13842/llama-b13842-bin-ubuntu-x64.tar.gz /tmp/l.tgz
RUN echo "77d2cc20229571c4cbd219449eff19c3e3cd19bb414bff5e78327c066fbe22f4  /tmp/l.tgz" | sha256sum -c && mkdir -p /opt/llama && tar xzf /tmp/l.tgz -C /opt/llama --strip-components=1 && rm /tmp/l.tgz && /opt/llama/llama-server --version
# The current GNOME look for GTK 3 apps, light and dark
ADD https://github.com/lassekongo83/adw-gtk3/releases/download/v6.5/adw-gtk3v6.5.tar.xz /tmp/t.txz
RUN echo "a81780fadfc432be0fc3d89c4ebb41aa28e4f032d42c36f9789c57dd10cfa41c  /tmp/t.txz" | sha256sum -c && mkdir -p /usr/share/themes && tar xJf /tmp/t.txz -C /usr/share/themes --no-same-owner && rm /tmp/t.txz && test -d /usr/share/themes/adw-gtk3-dark
COPY --from=labwc /keep/ /
COPY files/ /
RUN glib-compile-schemas /usr/share/glib-2.0/schemas
# Optional: put your own public key in vmkey.pub to allow remote login (used by the tests). Without it, SSH stays off.
COPY vmkey.pu[b] /tmp/key/
RUN useradd -m -s /bin/bash -G video,input,audio user && passwd -l user \
 && if [ -s /tmp/key/vmkey.pub ]; then install -d -m700 -o user -g user /home/user/.ssh && install -m600 -o user -g user /tmp/key/vmkey.pub /home/user/.ssh/authorized_keys && systemctl enable ssh-keys ssh; else systemctl disable ssh ssh.socket; fi \
 && rm -rf /tmp/key \
 && useradd -r -s /usr/sbin/nologin llama \
 && chmod 755 /usr/local/sbin/ai-admin /usr/local/bin/* /usr/local/lib/promptos/bin/* && chmod 440 /etc/sudoers.d/promptos \
 && printf 'hv_vmbus\nhv_storvsc\nhv_netvsc\nhyperv_drm\nhyperv_keyboard\nhid_hyperv\nbtrfs\n' >> /etc/initramfs-tools/modules \
 && echo RESUME=none > /etc/initramfs-tools/conf.d/resume \
 && find /etc/systemd/system /etc/xdg/labwc /etc/xdg/waybar /etc/xdg/foot -type f -exec chmod 644 {} + \
 && mkdir -p /models /.snapshots /boot/efi && systemctl enable llama NetworkManager && systemctl set-default multi-user.target \
 && rm -f /etc/ssh/ssh_host_* && update-initramfs -u -k all && apt-get clean

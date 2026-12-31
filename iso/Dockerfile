# Adds what a real computer needs to the PromptOS system: drivers, Wi-Fi and starting from a USB stick.
FROM promptos
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends live-boot live-boot-initramfs-tools wpasupplicant wireless-regdb polkitd brightnessctl wlr-randr \
 firmware-iwlwifi firmware-realtek firmware-atheros firmware-mediatek firmware-brcm80211 firmware-misc-nonfree firmware-sof-signed \
 firmware-amd-graphics firmware-intel-graphics firmware-nvidia-graphics amd64-microcode intel-microcode mesa-vulkan-drivers mesa-va-drivers pciutils usbutils
COPY files/ /
# No remote login in an ISO, whatever the base was built with.
RUN rm -rf /home/user/.ssh && systemctl disable ssh ssh.socket ssh-keys 2>/dev/null; systemctl mask ssh.service ssh.socket \
 && usermod -aG netdev,plugdev user && chmod 755 /usr/local/bin/* && ln -sf /run/live/medium/live/default.gguf /models/default.gguf \
 && find /etc/polkit-1/rules.d /etc/systemd/system -type f -exec chmod 644 {} + && update-initramfs -u -k all && apt-get clean

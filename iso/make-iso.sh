set -eu
# Runs inside a throwaway container. Turns /out/rootfs.tar and the model into an ISO that starts on UEFI (with Secure Boot) and older BIOS computers.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends squashfs-tools xorriso mtools dosfstools grub-common grub-pc-bin grub-efi-amd64-bin grub-efi-amd64-signed shim-signed >/dev/null 2>&1
mkdir -p /work/r /work/iso/live /work/iso/boot/grub /work/iso/EFI/BOOT /work/iso/.disk
cd /work
tar xf /out/rootfs.tar -C r --anchored --exclude='dev/*' --exclude='etc/resolv.conf' --exclude='.dockerenv' --exclude='etc/hostname' --exclude='etc/hosts' --exclude='usr/sbin/policy-rc.d' --exclude='etc/apt/apt.conf.d/docker-*' --exclude='etc/dpkg/dpkg.cfg.d/docker-*'
echo promptos > r/etc/hostname
printf '127.0.0.1 localhost\n127.0.1.1 promptos\n::1 localhost\n' > r/etc/hosts
: > r/etc/machine-id; : > r/etc/fstab
test ! -e r/home/user/.ssh
cp "$(ls r/boot/vmlinuz-* | tail -1)" iso/live/vmlinuz
cp "$(ls r/boot/initrd.img-* | tail -1)" iso/live/initrd.img
cp "$MODEL" iso/live/default.gguf
mksquashfs r iso/live/filesystem.squashfs -comp zstd -Xcompression-level 15 -noappend -quiet -no-progress -e boot
echo "PromptOS live" > iso/.disk/info; echo promptos-live > iso/.disk/promptos
cat > iso/boot/grub/grub.cfg <<G
search --no-floppy --set=root --file /.disk/promptos
set timeout=5
set default=0
menuentry "PromptOS (nothing on this computer's drives is changed)" {
  linux /live/vmlinuz boot=live quiet loglevel=3
  initrd /live/initrd.img
}
menuentry "PromptOS, loaded into memory (slower start, then the stick can come out; needs 16 GB)" {
  linux /live/vmlinuz boot=live toram quiet loglevel=3
  initrd /live/initrd.img
}
menuentry "PromptOS, simple graphics (if the screen stays black)" {
  linux /live/vmlinuz boot=live nomodeset loglevel=5
  initrd /live/initrd.img
}
G
cp /usr/lib/shim/shimx64.efi.signed iso/EFI/BOOT/BOOTX64.EFI
cp /usr/lib/shim/mmx64.efi.signed iso/EFI/BOOT/mmx64.efi
cp /usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed iso/EFI/BOOT/grubx64.efi
printf 'search --no-floppy --set=root --file /.disk/promptos\nset prefix=($root)/boot/grub\nconfigfile /boot/grub/grub.cfg\n' > esp.cfg
truncate -s 16M iso/boot/grub/efi.img
mkfs.vfat -n PROMPTOSEFI iso/boot/grub/efi.img >/dev/null
mmd -i iso/boot/grub/efi.img ::EFI ::EFI/BOOT ::EFI/debian ::boot ::boot/grub
mcopy -i iso/boot/grub/efi.img iso/EFI/BOOT/* ::EFI/BOOT/
mcopy -i iso/boot/grub/efi.img esp.cfg ::EFI/debian/grub.cfg
mcopy -i iso/boot/grub/efi.img esp.cfg ::boot/grub/grub.cfg
mkdir -p iso/EFI/debian; cp esp.cfg iso/EFI/debian/grub.cfg
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o iso/boot/grub/bios.img biosdisk iso9660 part_gpt part_msdos normal search search_fs_file configfile linux all_video
cp -r /usr/lib/grub/i386-pc iso/boot/grub/
xorriso -as mkisofs -quiet -iso-level 3 -r -J -joliet-long -V PROMPTOS -o /out/PromptOS.iso \
 -b boot/grub/bios.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img \
 -append_partition 2 0xef iso/boot/grub/efi.img -appended_part_as_gpt -eltorito-alt-boot -e --interval:appended_partition_2:all:: -no-emul-boot iso
xorriso -indev /out/PromptOS.iso -report_el_torito plain 2>/dev/null | head -12
ls -la --block-size=M /out iso/live

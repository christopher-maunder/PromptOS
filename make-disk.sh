set -eu
# Runs inside a throwaway container. Turns /out/rootfs.tar into a startup disk. Deletes nothing.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends btrfs-progs dosfstools mtools e2fsprogs fdisk grub-efi-amd64-bin grub-common qemu-utils >/dev/null 2>&1
mkdir -p /work/top/@ /work/top/@home /work/top/@snapshots
cd /work
R=/work/top/@
tar xf /out/rootfs.tar -C "$R" --anchored --exclude='dev/*' --exclude='etc/resolv.conf' --exclude='.dockerenv' --exclude='etc/hostname' --exclude='etc/hosts' --exclude='usr/sbin/policy-rc.d' --exclude='etc/apt/apt.conf.d/docker-*' --exclude='etc/dpkg/dpkg.cfg.d/docker-*'
mv "$R/home/user" top/@home/
echo promptos > "$R/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 promptos\n::1 localhost\n' > "$R/etc/hosts"
: > "$R/etc/machine-id"
cat > "$R/etc/fstab" <<F
LABEL=promptos / btrfs subvol=@,compress=zstd:1,noatime 0 0
LABEL=promptos /home btrfs subvol=@home,compress=zstd:1,noatime 0 0
LABEL=promptos /.snapshots btrfs subvol=@snapshots,noatime 0 0
LABEL=models /models ext4 ro,nofail,x-systemd.device-timeout=10s 0 0
F
truncate -s 59G root.img
mkfs.btrfs -q -L promptos --rootdir top --subvol rw:@ --subvol rw:@home --subvol rw:@snapshots root.img
V=$(basename "$(ls "$R"/boot/vmlinuz-* | tail -1)")
I=$(basename "$(ls "$R"/boot/initrd.img-* | tail -1)")
cat > g.cfg <<G
search --no-floppy --label promptos --set=root
linux /@/boot/$V root=LABEL=promptos rootflags=subvol=@ rw quiet loglevel=3
initrd /@/boot/$I
boot
G
grub-mkstandalone -O x86_64-efi -o B.EFI --modules="part_gpt btrfs fat search search_label linux normal zstd" "boot/grub/grub.cfg=g.cfg"
truncate -s 512M esp.img
mkfs.vfat -F32 esp.img >/dev/null
mmd -i esp.img ::EFI ::EFI/BOOT
mcopy -i esp.img B.EFI ::EFI/BOOT/BOOTX64.EFI
truncate -s 60G disk.raw
printf 'label: gpt\nstart=2048,size=512M,type=U\nstart=1050624,type=L\n' | sfdisk -q disk.raw
dd if=esp.img of=disk.raw bs=1M seek=1 conv=notrunc,sparse status=none
# The last MiB stays free for the partition table's backup copy.
dd if=root.img of=disk.raw bs=4M oflag=seek_bytes seek=$((1050624 * 512)) conv=notrunc,sparse status=none
qemu-img convert -O vhdx -o subformat=dynamic disk.raw /out/PromptOS.vhdx
if [ ! -f /out/models.vhdx ]; then
  mkdir m
  cp /models/Qwen3.5-4B-Q4_K_M.gguf m/default.gguf
  truncate -s 12G m.raw
  mkfs.ext4 -q -L models -d m m.raw
  qemu-img convert -O vhdx -o subformat=dynamic m.raw /out/models.vhdx
fi
sfdisk -l disk.raw | tail -3
ls -la /out

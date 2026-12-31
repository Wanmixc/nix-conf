if [[ $# != 1 || ! -f "$1" ]]; then
  echo "Usage: test-os path/to/image.iso" >&2
  exit 1
fi
mkdir -p "$HOME/.cache"
disk=$(mktemp "$HOME/.cache/test-os.XXXXXXXX")
trap 'rm -f "$disk"' EXIT
qemu-img create -q -f qcow2 "$disk" 32G
echo "Temporary VM. Closing QEMU discards the virtual disk."
qemu-system-x86_64 -accel kvm -cpu host -smp 4 -m 4G \
  -display gtk -vga std -nic user,model=e1000 \
  -drive "file=$disk,format=qcow2" -boot once=d -cdrom "$1"

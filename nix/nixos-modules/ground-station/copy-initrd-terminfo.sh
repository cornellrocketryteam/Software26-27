set -euo pipefail
source_root=$1
destination=$2
for terminal in l/linux v/vt100 v/vt102 v/vt220; do
  source_file="$source_root/$terminal"
  if [ ! -f "$source_file" ] && [ "$terminal" = l/linux ]; then
    source_file="$source_root/l~nix~case~hack~1/linux"
  fi
  test -s "$source_file"
  mkdir -p "$destination/${terminal%/*}"
  cp -L "$source_file" "$destination/$terminal"
done

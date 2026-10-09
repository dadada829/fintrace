set -eu
umask 077
test "$(id -u)" = 0
test ! -e "$2"
test ! -e /root/fintrace-p3-holdout/annotation-workspace-v1
docker image inspect --format '{{.Id}}' sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d | grep -Fx sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d >/dev/null
printf '%s  %s\n' "$1" "$3" | sha256sum -c - >/dev/null
install -d -m 755 "$2"
tar -xzf "$3" -C "$2"
cd "$2"
sha256sum -c package-files.sha256 >/dev/null
chmod -R a+rX "$2"
chmod 555 owner-workspace
printf '{"status":"public_tools_installed","private_content_returned":false}\n'

#!/bin/bash
# Builds the common base image qkd-base:1.0 from a local Python 3.13 installation.
# (Used because the build host had no access to Docker Hub; on hosts with registry access a
#  "FROM python:3.13-slim" + "pip install -r requirements.txt" Dockerfile is equivalent.)
set -e
R=$(pwd)/rootfs; rm -rf "$R"; mkdir -p "$R"/usr/local/bin "$R"/usr/local/lib "$R"/tmp "$R"/etc "$R"/bin "$R"/root
cp -a /usr/local/bin/python3.13 "$R"/usr/local/bin/; ln -s python3.13 "$R"/usr/local/bin/python3
(cd /usr/local/lib && tar --exclude='python3.13/site-packages' --exclude='__pycache__' -cf - python3.13) | tar -C "$R"/usr/local/lib -xf -
python3 -m pip install --target "$R"/usr/local/lib/python3.13/site-packages -r requirements.txt
( ldd /usr/local/bin/python3.13; find "$R"/usr/local -name "*so*" -type f | xargs -n 50 ldd 2>/dev/null ) \
  | grep -oE '/[^ ]*so[^ ]*' | grep -v "^$R" | sort -u | while read l; do [ -e "$l" ] || continue; mkdir -p "$R$(dirname $l)"; cp -L "$l" "$R$l"; done
cp /usr/bin/bash "$R"/bin/sh; echo "root:x:0:0::/root:/bin/sh" > "$R"/etc/passwd
(cd "$R" && tar -c .) | docker import -c 'ENV PATH=/usr/local/bin:/bin LANG=C.UTF-8' - qkd-base:1.0

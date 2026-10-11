#!/usr/bin/env bash
# One-time generation of the age key pair used to encrypt database backups.
#
#   BACKUP_KEY_WRAP_PASSPHRASE  a long passphrase chosen by the owner (>= 24 characters); wraps the private key
#   OUT_DIR                     output directory (default ./key-out)
#
# The private key is generated in RAM-backed storage, encrypted (GnuPG symmetric, AES-256, strong S2K) with the
# passphrase, proven to round-trip, and then deleted. Only two files are written to OUT_DIR:
#   sevoai-backup-private-key.gpg   the passphrase-ENCRYPTED private key (the owner downloads and keeps this)
#   PUBLIC_KEY.txt                  the age PUBLIC key (not secret; goes into the BACKUP_AGE_PUBLIC_KEY variable)
# Nothing secret is printed. The plaintext private key never touches the workspace and is never uploaded.
set -euo pipefail
umask 077
set +x

: "${BACKUP_KEY_WRAP_PASSPHRASE:?BACKUP_KEY_WRAP_PASSPHRASE is required (a temporary environment secret)}"
out="${OUT_DIR:-key-out}"
pass="$BACKUP_KEY_WRAP_PASSPHRASE"

# A weak passphrase would make the downloadable file the weakest link, so it is refused before anything is generated.
[ "${#pass}" -ge 24 ] || { echo "::error::The wrapping passphrase must be at least 24 characters." >&2; exit 1; }
distinct="$(printf '%s' "$pass" | fold -w1 | sort -u | wc -l | tr -d ' ')"
[ "$distinct" -ge 10 ] || { echo "::error::The wrapping passphrase is too repetitive." >&2; exit 1; }

work="$(mktemp -d -p "${SHM_DIR:-/dev/shm}" sevoai-keysetup.XXXXXX)"
chmod 700 "$work"
cleanup() {
  find "$work" -type f -exec shred -u {} + 2>/dev/null || true
  rm -rf "$work"
}
trap cleanup EXIT
mkdir -p "$out"

key="$work/identity.txt"
age-keygen -o "$key" 2>/dev/null
grep -q '^AGE-SECRET-KEY-' "$key" || { echo "::error::Key generation failed." >&2; exit 1; }
pub="$(age-keygen -y "$key")"
printf '%s' "$pub" | grep -Eq '^age1[0-9a-z]{58}$' || { echo "::error::The derived public key is malformed." >&2; exit 1; }

gpg_wrap() { # $1 in, $2 out ; the passphrase goes through a file descriptor, never the command line
  printf '%s' "$pass" | gpg --batch --yes --quiet --pinentry-mode loopback --passphrase-fd 0 --symmetric \
    --cipher-algo AES256 --s2k-mode 3 --s2k-digest-algo SHA512 --s2k-count 65011712 --no-symkey-cache -o "$2" "$1"
}
gpg_unwrap() { # $1 in, $2 out
  printf '%s' "$pass" | gpg --batch --yes --quiet --pinentry-mode loopback --passphrase-fd 0 --decrypt \
    --no-symkey-cache -o "$2" "$1"
}
export GNUPGHOME="$work/gnupg"
mkdir -m 700 "$GNUPGHOME"

wrapped="$out/sevoai-backup-private-key.gpg"
gpg_wrap "$key" "$wrapped"
[ -s "$wrapped" ] || { echo "::error::The wrapped key is empty." >&2; exit 1; }
if grep -aq 'AGE-SECRET-KEY' "$wrapped"; then echo "::error::The wrapped key contains the plaintext key." >&2; exit 1; fi

# --- prove it works before anyone relies on it ----------------------------------------------------------------------
gpg_unwrap "$wrapped" "$work/unwrapped.txt"
cmp -s "$key" "$work/unwrapped.txt" || { echo "::error::The wrapped key does not decrypt to the original." >&2; exit 1; }
[ "$(age-keygen -y "$work/unwrapped.txt")" = "$pub" ] || { echo "::error::The unwrapped key does not match the public key." >&2; exit 1; }
printf 'sevoai backup key self-test' > "$work/probe.txt"
age -r "$pub" -o "$work/probe.age" "$work/probe.txt"
age -d -i "$work/unwrapped.txt" -o "$work/probe.out" "$work/probe.age"
cmp -s "$work/probe.txt" "$work/probe.out" || { echo "::error::Encrypt/decrypt self-test failed." >&2; exit 1; }
# A wrong passphrase must fail.
if printf '%s' "${pass}x" | gpg --batch --yes --quiet --pinentry-mode loopback --passphrase-fd 0 --decrypt \
  --no-symkey-cache -o "$work/never.txt" "$wrapped" 2>/dev/null; then
  echo "::error::The wrapped key opened with a wrong passphrase." >&2
  exit 1
fi

printf '%s\n' "$pub" > "$out/PUBLIC_KEY.txt"
fingerprint="$(printf '%s' "$pub" | sha256sum | cut -d' ' -f1)"
{
  echo "age public key (copy into the repository variable BACKUP_AGE_PUBLIC_KEY):"
  echo "$pub"
  echo "public key sha256 fingerprint: $fingerprint"
  echo "wrapped private key: $(basename "$wrapped") ($(wc -c < "$wrapped" | tr -d ' ') bytes), AES-256, self-test passed"
} >&2

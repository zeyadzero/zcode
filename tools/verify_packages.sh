#!/bin/bash
# Say whether a package carries a signature, and whether it verifies.
# exit 0 = signed and verified · 1 = no signature · 2 = checker missing · 3 = signed, could not verify
set -u
rc=0
for f in "$@"; do
  case "$f" in
    *.deb)
      command -v debsigs >/dev/null 2>&1 || { echo "debsigs is not installed (apt install debsigs)" >&2; exit 2; }
      _sig=$(debsigs --list "$f" 2>/dev/null)
      # a bash match, not a pipe: grep -q exits early, the writer takes SIGPIPE, and with
      # pipefail the pipeline reads as failed even when the pattern was found (owner, 21 Dec 12:06)
      if [[ "${_sig,,}" != *"signed by"* ]]; then
        echo "UNSIGNED $f"; rc=1; continue
      fi
      out=$(debsigs --verify "$f" 2>&1); v=$?
      if [ $v -eq 0 ]; then
        echo "SIGNED   $f"
      elif [[ "${out,,}" == *"not yet implemented"* ]]; then
        # Debian 12's debsigs cannot verify its own signatures. Saying UNSIGNED here would be a
        # wrong answer about a signed package, so it says what it knows and what it cannot.
        echo "SIGNED-NOT-VERIFIED $f  (debsigs --verify is not implemented here)"; rc=3
      else
        echo "BAD-SIGNATURE $f  $out"; rc=1
      fi ;;
    *.rpm)
      command -v rpm >/dev/null 2>&1 || { echo "rpm is not installed" >&2; exit 2; }
      out=$(rpm --checksig "$f" 2>&1)
      if [[ "${out,,}" == *"signatures ok"* || "${out,,}" == *"signature ok"* ]]; then echo "SIGNED   $f"
      elif [[ "${out,,}" == *"nokey"* ]]; then echo "SIGNED-NOT-VERIFIED $f  (key not in keyring)"; rc=3
      else echo "UNSIGNED $f"; rc=1; fi ;;
    *) echo "not a .deb or .rpm: $f" >&2; rc=1 ;;
  esac
done
exit $rc

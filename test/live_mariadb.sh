#!/bin/sh
# Run a test against a real MariaDB server.
#
# The sandbox kills a detached process the moment the bash call returns, so the server, the
# test and the shutdown all have to happen inside one call. This script does exactly that:
# it starts MariaDB 10.11.6 from the tarball in /tmp on a private socket, waits for it,
# runs the test it was given, then stops the server and exits with the test's own status.
#
#   sh test/live_mariadb.sh test/test_rows_14_sessions_live.py
#
# The test gets MYSQL_SOCKET=/tmp/zc-live-mdb.sock and MYSQL_DB=ztest in its environment.
set -u
M=${MARIADB_HOME:-/tmp/mariadb-10.11.6-linux-systemd-x86_64}
SOCK=/tmp/zc-live-mdb.sock
DATA=${MARIADB_DATA:-/tmp/zc-live-mdbdata}
TESTFILE=${1:?usage: live_mariadb.sh <test.py>}
[ -x "$M/bin/mariadbd" ] || { echo "no mariadbd at $M — the tarball is gone"; exit 2; }

if [ ! -d "$DATA/mysql" ]; then
  rm -rf "$DATA"; mkdir -p "$DATA"
  "$M/scripts/mariadb-install-db" --no-defaults --basedir="$M" --datadir="$DATA" \
      --auth-root-authentication-method=normal >/tmp/zc-live-mdb-init.log 2>&1 || {
    echo "install-db failed:"; tail -5 /tmp/zc-live-mdb-init.log; exit 2; }
fi

rm -f "$SOCK"
"$M/bin/mariadbd" --no-defaults --basedir="$M" --datadir="$DATA" --socket="$SOCK" \
    --port=3307 --bind-address=127.0.0.1 --pid-file=/tmp/zc-live-mdb.pid \
    >/tmp/zc-live-mdb.log 2>&1 &
SRV=$!
i=0
while [ ! -S "$SOCK" ] && [ $i -lt 30 ]; do sleep 1; i=$((i+1)); done
if [ ! -S "$SOCK" ]; then
  echo "server did not come up:"; tail -8 /tmp/zc-live-mdb.log; kill $SRV 2>/dev/null; exit 2
fi
mysql --socket="$SOCK" -u root -e "create database if not exists ztest;" 2>/dev/null

MYSQL_SOCKET="$SOCK" MYSQL_DB=ztest python3 "$TESTFILE"
RC=$?
mysqladmin --socket="$SOCK" -u root shutdown 2>/dev/null || kill $SRV 2>/dev/null
wait $SRV 2>/dev/null
exit $RC

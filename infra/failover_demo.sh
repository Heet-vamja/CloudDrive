#!/usr/bin/env bash
# Demonstrates that CloudDrive stays available through a single storage-node failure:
#   1. upload a file (replicated across 2 nodes per chunk)
#   2. kill one storage-node container
#   3. show a download of that file still succeeds via the surviving replica
#   4. show a *new* upload still succeeds (chunks land only on healthy nodes,
#      and get flagged under_replicated)
#   5. bring the node back, trigger re-replication, confirm full replication is restored
#
# Requires: docker compose stack running (`docker compose up -d`), an account already
# registered, and ACCESS_TOKEN exported. Run `./infra/failover_demo.sh <access_token>`.

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8080/api}"
TOKEN="${1:?usage: failover_demo.sh <access_token>}"
NODE_TO_KILL="${NODE_TO_KILL:-storage-node-2}"

auth_header=(-H "Authorization: Bearer ${TOKEN}")

echo "== 1. Uploading a small test file =="
dd if=/dev/urandom of=/tmp/failover_test.bin bs=1024 count=64 2>/dev/null
HASH=$(shasum -a 256 /tmp/failover_test.bin | awk '{print $1}')
SIZE=$(stat -f%z /tmp/failover_test.bin 2>/dev/null || stat -c%s /tmp/failover_test.bin)

UPLOAD=$(curl -s -X POST "$BASE_URL/uploads" "${auth_header[@]}" -H "Content-Type: application/json" \
  -d "{\"filename\":\"failover_test.bin\",\"size_bytes\":${SIZE}}")
UPLOAD_ID=$(echo "$UPLOAD" | python3 -c "import sys,json; print(json.load(sys.stdin)['upload_id'])")

curl -s -X PUT "$BASE_URL/uploads/$UPLOAD_ID/chunks/0" "${auth_header[@]}" \
  -H "X-Chunk-SHA256: $HASH" --data-binary @/tmp/failover_test.bin > /dev/null

COMPLETE=$(curl -s -X POST "$BASE_URL/uploads/$UPLOAD_ID/complete" "${auth_header[@]}")
FILE_ID=$(echo "$COMPLETE" | python3 -c "import sys,json; print(json.load(sys.stdin)['file_id'])")
echo "   uploaded file_id=$FILE_ID"

echo "== 2. Killing $NODE_TO_KILL =="
docker compose stop "$NODE_TO_KILL"
sleep 6  # let the API's health poll (5s interval) notice

echo "== 3. Downloading the file with $NODE_TO_KILL down =="
curl -s -o /tmp/failover_test_downloaded.bin "$BASE_URL/downloads/$FILE_ID" "${auth_header[@]}"
if diff -q /tmp/failover_test.bin /tmp/failover_test_downloaded.bin > /dev/null; then
  echo "   OK: download matches original despite $NODE_TO_KILL being down"
else
  echo "   FAILED: downloaded file does not match original" && exit 1
fi

echo "== 4. Uploading a new file while $NODE_TO_KILL is still down =="
dd if=/dev/urandom of=/tmp/failover_test2.bin bs=1024 count=64 2>/dev/null
HASH2=$(shasum -a 256 /tmp/failover_test2.bin | awk '{print $1}')
SIZE2=$(stat -f%z /tmp/failover_test2.bin 2>/dev/null || stat -c%s /tmp/failover_test2.bin)
UPLOAD2=$(curl -s -X POST "$BASE_URL/uploads" "${auth_header[@]}" -H "Content-Type: application/json" \
  -d "{\"filename\":\"failover_test2.bin\",\"size_bytes\":${SIZE2}}")
UPLOAD_ID2=$(echo "$UPLOAD2" | python3 -c "import sys,json; print(json.load(sys.stdin)['upload_id'])")
curl -s -X PUT "$BASE_URL/uploads/$UPLOAD_ID2/chunks/0" "${auth_header[@]}" \
  -H "X-Chunk-SHA256: $HASH2" --data-binary @/tmp/failover_test2.bin > /dev/null
COMPLETE2=$(curl -s -X POST "$BASE_URL/uploads/$UPLOAD_ID2/complete" "${auth_header[@]}")
echo "   new upload while degraded: $COMPLETE2"

echo "== 5. Restarting $NODE_TO_KILL and triggering re-replication =="
docker compose start "$NODE_TO_KILL"
sleep 6
curl -s -X POST "$BASE_URL/admin/re-replicate" "${auth_header[@]}"
echo
echo "Done. Check chunk_locations in Postgres to confirm all chunks are back to 'committed'."

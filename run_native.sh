#!/bin/bash
# Native (no Docker) execution of the same services; usage: run_native.sh <outdir>
cd "$(dirname "$0")"; D=$(realpath -m "$1"); rm -rf "$D"; mkdir -p "$D"; cp shared/topology.json "$D/"
ln -sfn "$(pwd)/viz" /app; ln -sfn "$(pwd)/shared" /shared
T0=$(date +%s.%N)
(cd viz && DATA_DIR=$D SHARED_DIR=/shared python3 app.py > $D/viz.log 2>&1 &)
(cd l3 && DATA_DIR=$D NEXT_URL=http://localhost:8002/relay python3 app.py > $D/l3.log 2>&1 &)
(cd kms && DATA_DIR=$D NEXT_URL=http://localhost:8888/render python3 app.py > $D/kms.log 2>&1 &)
(cd l2 && DATA_DIR=$D NEXT_URL=http://localhost:8001/route VIZ_URL=http://localhost:8005/run python3 app.py > $D/l2.log 2>&1 &)
(cd l1s && DATA_DIR=$D SHARED_DIR=/shared AUTORUN=1 python3 app.py > $D/l1s.log 2>&1 &)
(cd l1e && DATA_DIR=$D AUTORUN=1 python3 app.py > $D/l1e.log 2>&1 &)
(cd l1 && DATA_DIR=$D NEXT_URL=http://localhost:8002/process AUTORUN=1 python3 app.py > $D/l1.log 2>&1 &)
while [ ! -f $D/DONE ]; do ps -C python3 -o rss= | awk '{s+=$1} END {print s/1024}' >> $D/native_rss_mb.txt; sleep 2; done
T2=$(date +%s.%N); pkill -9 -f "^python3 app.py"; pkill -9 -f "import app; app.run_all"
echo "{\"startup_s\": null, \"end_to_end_s\": $(echo "$T2-$T0"|bc)}" > $D/timing.json

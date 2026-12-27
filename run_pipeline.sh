#!/bin/bash
# usage: run_pipeline.sh <outdir> [compose-override]
cd "$(dirname "$0")"
OUT=$1; shift; OV=""; [ -n "$1" ] && OV="-f $1"
docker compose down -v >/dev/null 2>&1
T0=$(date +%s.%N)
docker compose -f docker-compose.yml $OV up -d >/dev/null 2>&1
T1=$(date +%s.%N)
V=$(docker volume inspect qkd-multilayer_qkd-data -f '{{.Mountpoint}}')
: > /tmp/stats_$$.txt
while [ ! -f $V/DONE ]; do docker stats --no-stream --format '{{.Name}} {{.MemUsage}} {{.CPUPerc}}' >> /tmp/stats_$$.txt; sleep 2; done
T2=$(date +%s.%N)
rm -rf $OUT; cp -r $V $OUT; cp /tmp/stats_$$.txt $OUT/docker_stats.txt
echo "{\"startup_s\": $(echo "$T1-$T0"|bc), \"end_to_end_s\": $(echo "$T2-$T0"|bc)}" > $OUT/timing.json
docker compose down >/dev/null 2>&1

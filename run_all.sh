#!/bin/bash
cd "$(dirname "$0")"
./run_pipeline.sh runs/A_full
./run_pipeline.sh runs/B_lowres docker-compose.lowres.yml
./run_native.sh runs/C_native
touch runs/ALLDONE

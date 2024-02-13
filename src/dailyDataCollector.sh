#!/bin/bash
day_ago=$(date '+%Y%m%d' -d '1 day ago')
python /home/cmk/share/waterlevel/deploy/src/main.py "$day_ago"
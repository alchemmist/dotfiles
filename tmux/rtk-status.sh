#!/bin/sh
export PATH="/opt/homebrew/bin:$PATH" LC_ALL=C
rtk gain --format json 2>/dev/null | awk -F ': ' '
/"total_saved":/ {n=$2+0; found=1}
/"avg_savings_pct":/ {pct=$2+0}
END {
 if (!found) exit
 for (i=0;n>=1000 && i<3;i++) n/=1000
 saved=i?sprintf("%.1f%s",n,substr("kMB",i,1)):sprintf("%d",n)
 printf "#[fg=#585858] │ #[fg=#6c6c6c]rtk #[fg=#8fce72]↓%.0f%% #[fg=#8a8a8a]%s#[default]",pct,saved
}'

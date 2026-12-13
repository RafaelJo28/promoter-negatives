# Full runner experiments on the stand-in data. Unattended, about 3 hours. Safe to stop and start again: finished steps are skipped.
# Run from the repo root in your OWN terminal (not Cline). Keep the laptop plugged in, awake, and otherwise idle.
#   .\distsys\run_full.ps1
$py = ".\.venv-distsys\Scripts\python.exe"
$out = "runs\full"; $arrays = "runs\standin"; $log = "runs\full_log.txt"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$common = @("--out",$out,"--arrays",$arrays,"--which","null","--recipes","C","--jobs","24","--lease","10")
function Step($name, $marker, $stepArgs) {
    if (Test-Path "$out\$marker\metrics.json") { "skip $name (already done)"; return }
    $t = Get-Date
    "=== start $name at $t"
    & $py -m distsys.experiments @stepArgs
    ("=== {0} took {1:n0} s" -f $name, ((Get-Date) - $t).TotalSeconds)
}
& {
    Step "reference" "reference" (@("reference") + $common)
    foreach ($n in 1,2,4,8) { Step "scaling $n" "scale_n$n" (@("scaling") + $common + @("--workers","$n")) }
    foreach ($s in 1,2,3) {
        Step "faults ckpt seed $s"   "faults_n4_s$s"        (@("faults") + $common + @("--workers","4","--kill-every","60","--max-attempts","20","--seed","$s"))
        Step "faults nockpt seed $s" "faults_nockpt_n4_s$s" (@("faults") + $common + @("--workers","4","--kill-every","60","--max-attempts","20","--seed","$s","--no-checkpoint"))
        Step "pool seed $s"          "pool_n4_faults_s$s"   (@("pool") + $common + @("--workers","4","--kill-every","60","--seed","$s"))
    }
    & $py -m distsys.experiments summarize --out $out
    "=== ALL DONE at $(Get-Date). Paste runs\full\summary.md"
} 2>&1 | Tee-Object -FilePath $log -Append

$procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*fb_group_curator_bot.py*" }
if ($procs) {
    Write-Output "=== Curator Bot Processes Found ==="
    $procs | Select-Object ProcessId, CommandLine | Format-Table -AutoSize
} else {
    Write-Output "No curator bot process found."
}
Write-Output "=== Tail of curator_bot.log ==="
Get-Content -Path "C:/Users/Admin/Desktop/Nova\server\curator_bot.log" -Tail 20 -Encoding UTF8

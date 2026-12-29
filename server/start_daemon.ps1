$procs = Get-CimInstance Win32_Process | Where-Object { $_.Name -like "python*" -and $_.CommandLine -like "*fb_group_curator_bot.py*" }
foreach ($p in $procs) {
    Write-Output "Killing old curator bot PID: $($p.ProcessId)"
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 1
$cmd = 'cmd.exe /c "C:/Users/Admin/Desktop/Nova\server\run_curator_bot.bat"'
$proc = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = 'C:/Users/Admin/Desktop/Nova' }
Write-Output "Started curator bot process PID: $($proc.ProcessId), ReturnValue: $($proc.ReturnValue)"

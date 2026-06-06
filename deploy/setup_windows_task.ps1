$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
$scriptPath = Join-Path $projectRoot "run_bot.ps1"
$taskName = "TwinsShopBot"

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$scriptPath`""
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -StartWhenAvailable

try {
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Description "Run Twins Shop Telegram bot at user logon" -User $env:USERNAME
    Write-Host "Запланированная задача '$taskName' создана. Она будет запускаться при входе в систему."
} catch {
    Write-Error "Не удалось создать задачу: $_"
    exit 1
}

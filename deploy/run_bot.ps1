$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $projectRoot

$venvPath = Join-Path $projectRoot ".venv"
if (-Not (Test-Path $venvPath)) {
    python -m venv $venvPath
}

$activate = Join-Path $venvPath "Scripts\Activate.ps1"
if (-Not (Test-Path $activate)) {
    Write-Error "Виртуальное окружение не найдено: $activate"
    exit 1
}

. $activate

pip install --upgrade pip
pip install -r requirements.txt

while ($true) {
    try {
        python bot.py
    } catch {
        Write-Host "Бот остановился. Перезапуск через 5 секунд..."
        Start-Sleep -Seconds 5
    }
}

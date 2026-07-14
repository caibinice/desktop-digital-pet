@echo off
setlocal EnableExtensions

pwsh -NoLogo -NoProfile -NonInteractive -Command "$pidFile = Join-Path $env:LOCALAPPDATA 'DigitalPet\digital_pet.pid'; $stopped = $false; if (Test-Path -LiteralPath $pidFile) { $raw = Get-Content -LiteralPath $pidFile -Raw; [int]$petPid = 0; if ([int]::TryParse($raw.Trim(), [ref]$petPid)) { $process = Get-Process -Id $petPid -ErrorAction SilentlyContinue; if ($process) { Stop-Process -Id $petPid -Force; $stopped = $true } }; Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue }; $named = Get-Process -Name 'DigitalPet' -ErrorAction SilentlyContinue; if ($named) { $named | Stop-Process -Force; $stopped = $true }; if ($stopped) { Write-Host 'DigitalPet process stopped.' } else { Write-Host 'No running DigitalPet process found.' }"
exit /b %ERRORLEVEL%

# Starts the Suno Saathi AI backend and checks that it is healthy.
# Usage: START_BACKEND.bat   (add -Foreground to run in this window)
param([switch]$Foreground)
. "$PSScriptRoot\common.ps1"

if (-not (Test-Path $VenvPython)) { Bad "Backend is not set up. Run SETUP.bat first."; exit 1 }
if (-not (Test-Path (Join-Path $Backend ".env"))) { Bad "backend\.env is missing. Run SETUP.bat first."; exit 1 }

if (Test-Backend) { Ok "Backend is already running at http://127.0.0.1:8000"; exit 0 }

# Allow phones on the same Wi-Fi to connect (only possible when run as Administrator).
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($isAdmin -and -not (Get-NetFirewallRule -DisplayName "Suno Saathi backend" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName "Suno Saathi backend" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private | Out-Null
    Ok "Firewall rule added for port 8000 (private networks only)"
}

Push-Location $Backend
& $VenvPython init_db.py | Out-Null
$uvArgs = @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000")
if ($Foreground) {
    Say "Starting backend in this window (Ctrl+C to stop)..."
    & $VenvPython $uvArgs
    Pop-Location
    exit $LASTEXITCODE
}
Start-Process -FilePath $VenvPython -ArgumentList $uvArgs -WorkingDirectory $Backend -WindowStyle Normal
Pop-Location

Step "Waiting for the backend to become healthy"
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 750
    if (Test-Backend) { $ok = $true; break }
}
if (-not $ok) {
    Bad "Backend did not start. Look at the backend window for the error, or see docs\TROUBLESHOOTING.md."
    Say "Log file: backend\data\logs\backend.log"
    exit 1
}
Ok "Backend running: http://127.0.0.1:8000  (API docs: http://127.0.0.1:8000/docs)"
try {
    $st = Invoke-RestMethod "http://127.0.0.1:8000/api/system/status" -TimeoutSec 5
    if ($st.llm.is_test_mode) { Warn "AI is in TEST MODE (no key). Add a free Groq key in backend\.env for real conversations." } else { Ok "AI model: $($st.llm.message)" }
    Say ("     Speech-to-text: " + $st.stt.name + " | Assistant voice: " + $st.tts.name + " | Voice cloning: " + $st.clone.name)
} catch {}
$ips = Get-LanIPs
Say ""
Say "Phone connection options:"
Say "  USB cable:  server address http://localhost:8000  (start_android.ps1 sets up 'adb reverse')"
foreach ($ip in $ips) { Say "  Same Wi-Fi: server address http://$($ip):8000" }
if (-not $isAdmin) { Say "  (For Wi-Fi access, allow Python through Windows Firewall when asked, or run once as Administrator.)" }
Say "Keep the backend window open while using the app."

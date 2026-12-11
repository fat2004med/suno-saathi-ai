# Builds a debug version of the app and runs it on a USB-connected Android phone.
# Starts the backend if needed, connects the phone to it with "adb reverse",
# starts Metro (the JavaScript server) and installs the app.
# Usage: START_ANDROID.bat
. "$PSScriptRoot\common.ps1"

$envs = Use-AndroidEnv
if (-not $envs.Sdk) { Bad "Android SDK not found. Install Android Studio and finish its setup wizard, then run SETUP.bat."; exit 1 }
if (-not $envs.Java) { Bad "Java not found. Install Android Studio (includes a JDK) or set JAVA_HOME."; exit 1 }
if (-not (Test-Path (Join-Path $App "node_modules"))) { Bad "App packages missing. Run SETUP.bat first."; exit 1 }

Step "Backend"
if (-not (Test-Backend)) {
    & "$PSScriptRoot\start_backend.ps1"
    if ($LASTEXITCODE -ne 0) { exit 1 }
} else { Ok "Backend already running" }

Step "Phone"
& adb start-server | Out-Null
$devs = & adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\tdevice$" }
if (-not $devs) {
    Bad "No authorized phone found."
    Say "  1. Phone: Settings > About phone > tap 'Build number' 7 times (enables Developer options)"
    Say "  2. Settings > Developer options > turn on 'USB debugging'"
    Say "  3. Connect the USB cable, unlock the phone and tap 'Allow' on the USB debugging prompt"
    Say "  4. Run START_ANDROID.bat again"
    exit 1
}
Ok ("Phone: " + (($devs | Select-Object -First 1) -split "\t")[0])
& adb reverse tcp:8000 tcp:8000 | Out-Null   # phone's localhost:8000 -> laptop backend
& adb reverse tcp:8081 tcp:8081 | Out-Null   # Metro bundler
Ok "Phone can reach the backend at http://localhost:8000 over USB"

Step "Metro (JavaScript server)"
$metroUp = $false
try { $metroUp = ((Invoke-WebRequest "http://127.0.0.1:8081/status" -UseBasicParsing -TimeoutSec 2).Content -match "running") } catch {}
if (-not $metroUp) {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/k", "cd /d `"$App`" && npx react-native start" -WindowStyle Normal
    Ok "Metro started in a new window"
} else { Ok "Metro already running" }

Step "Building and installing the app (first build can take 10-20 minutes on an 8 GB laptop)"
Push-Location $App
& npx react-native run-android --active-arch-only
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { Bad "Build failed. See docs\TROUBLESHOOTING.md (common fixes: accept SDK licences, free disk space, close other apps)."; exit 1 }
Ok "App installed and opened on the phone. Keep the backend and Metro windows open."

# Checks everything Suno Saathi AI needs on Windows 10 and explains what is missing.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\check_environment.ps1
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Continue"
$problems = 0

Step "Backend requirements"
$py = Get-PythonCmd
if ($py) { Ok ("Python: " + (& $py[0] $py[1..9] --version 2>&1)) }
else { Bad "Python 3.11, 3.12 or 3.13 (64-bit) not found. Install from https://www.python.org/downloads/windows/ and tick 'Add python.exe to PATH'."; $problems++ }
if (Test-Path $VenvPython) { Ok "Backend virtual environment exists" } else { Warn "Backend not set up yet (run setup_windows.ps1)" }
if (Test-Path (Join-Path $Backend ".env")) { Ok "backend\.env exists" } else { Warn "backend\.env missing (setup_windows.ps1 creates it)" }

Step "App requirements"
if (Test-Cmd "node") {
    $nv = (& node --version).TrimStart("v")
    if ([version]$nv -ge [version]"22.11.0") { Ok "Node.js $nv" } else { Bad "Node.js $nv is too old. Install Node.js 22 LTS or newer from https://nodejs.org"; $problems++ }
} else { Bad "Node.js not found. Install Node.js 22 LTS from https://nodejs.org"; $problems++ }
if (Test-Cmd "npm") { Ok ("npm " + (& npm --version)) } else { Bad "npm not found (comes with Node.js)"; $problems++ }

$envs = Use-AndroidEnv
if ($envs.Java) {
    $jv = (& java -version 2>&1 | Select-Object -First 1)
    Ok "Java: $jv ($($envs.Java))"
} else { Bad "Java (JDK 17 or newer) not found. Easiest: install Android Studio (it includes a JDK), or set JAVA_HOME."; $problems++ }
if ($envs.Sdk) {
    Ok "Android SDK: $($envs.Sdk)"
    if (Test-Cmd "adb") { Ok ("adb: " + ((& adb version | Select-Object -First 1))) } else { Warn "adb not on PATH" }
    $platforms = Get-ChildItem (Join-Path $envs.Sdk "platforms") -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name
    if ($platforms) { Ok ("SDK platforms: " + ($platforms -join ", ")) } else { Warn "No SDK platforms installed. Gradle downloads the needed ones automatically on first build (needs internet and accepted licences)." }
} else { Bad "Android SDK not found. Install Android Studio, open it once and finish the SDK setup wizard."; $problems++ }

Step "Phone"
if (Test-Cmd "adb") {
    $devs = & adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\tdevice$" }
    if ($devs) { Ok ("Connected device(s): " + (($devs | ForEach-Object { ($_ -split "\t")[0] }) -join ", ")) }
    else {
        $unauth = & adb devices | Where-Object { $_ -match "unauthorized" }
        if ($unauth) { Warn "Phone connected but not authorized: unlock it and accept the 'Allow USB debugging' prompt." }
        else { Warn "No phone connected. Enable Developer options + USB debugging on the phone and connect a USB cable (needed only for start_android.ps1)." }
    }
}

Step "This computer"
$disk = Get-PSDrive -Name ($Root.Substring(0, 1)) -ErrorAction SilentlyContinue
if ($disk) {
    $free = [math]::Round($disk.Free / 1GB, 1)
    if ($free -ge 8) { Ok "Free disk space: $free GB" } else { Warn "Only $free GB free. The Android build needs about 6-8 GB (Gradle cache + build)." }
}
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
Ok "RAM: $ram GB (close Chrome and other heavy apps while building the APK)"
$ips = Get-LanIPs
if ($ips) { Ok ("Laptop Wi-Fi/LAN address(es): " + ($ips -join ", ")) }
if (Test-Backend) { Ok "Backend is running at http://127.0.0.1:8000" } else { Say "  Backend is not running (start it with start_backend.ps1)" }

Write-Host ""
if ($problems -eq 0) { Ok "All required tools found." } else { Bad "$problems required item(s) missing - see messages above."; exit 1 }

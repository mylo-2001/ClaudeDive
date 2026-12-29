# ClaudeDive: install, update or remove. No administrator rights. Shows everything it will download and asks once.
param(
  [switch]$Uninstall, [switch]$Yes, [switch]$Speech, [switch]$NoSpeech, [switch]$Autostart, [switch]$NoStart,
  [switch]$Check,     # only shows what is there and what is missing
  [switch]$Offline,   # downloads nothing: uses the Python packages that this computer has
  [string]$ShortcutsTo,
  [string]$Language     # el, en, fr, de, es, it, pt or another code; without it the person is asked
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$Langs = @(@('el', 'Ελληνικά'), @('en', 'English'), @('fr', 'Français'), @('de', 'Deutsch'), @('es', 'Español'), @('it', 'Italiano'), @('pt', 'Português'))
$Here = [Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName
$Told = [bool]$Language
if (-not $Language) { $Language = $Here }
Set-Location -LiteralPath $PSScriptRoot  # Python also looks for modules in the current folder
$KeepFile = Join-Path $env:USERPROFILE '.claude\skills-data\copilot.json'
if (-not $Told -and ($Check -or $Uninstall) -and (Test-Path -LiteralPath $KeepFile)) { try { $k = (Get-Content -LiteralPath $KeepFile -Raw -Encoding UTF8 | ConvertFrom-Json).lang; if ($k) { $Language = $k } } catch {} }
if (-not $Told -and -not $Yes -and -not $Check -and -not $Uninstall) {
  $now = $Language
  if (Test-Path -LiteralPath $KeepFile) { try { $k = (Get-Content -LiteralPath $KeepFile -Raw -Encoding UTF8 | ConvertFrom-Json).lang; if ($k) { $now = $k } } catch {} }
  Write-Host ''
  Write-Host '  Language / Γλώσσα / Langue / Sprache / Idioma / Lingua'
  for ($i = 0; $i -lt $Langs.Count; $i++) { Write-Host "    $($i + 1)  $($Langs[$i][1])" }
  Write-Host '    8  Other: type its code (nl, tr, pl, ru ...)'
  $a = (Read-Host "  1-8, Enter = $now").Trim().ToLower()
  if ($a -match '^[1-7]$') { $now = $Langs[[int]$a - 1][0] } elseif ($a -eq '8') { $now = (Read-Host '  Code').Trim().ToLower() } elseif ($a -match '^[a-z]{2,3}$') { $now = $a }
  $Language = $now; $Told = $true
}
$Greek = $Language -eq 'el'
function T($el, $en) { if ($Greek) { $el } else { $en } }
function Say($t) { Write-Host "  $t" }
function Good($t) { Write-Host "  OK  $t" -ForegroundColor Green }
function Fail($t) { Write-Host ''; Write-Host "  $t" -ForegroundColor Red; exit 1 }
function Confirm-Yes($q, $default) {
  if ($Yes) { return $default }
  $hint = if ($default) { T '[Ν/ο]' '[Y/n]' } else { T '[ν/Ο]' '[y/N]' }
  $a = (Read-Host "  $q $hint").Trim().ToLower()
  if (-not $a) { return $default }
  if ($Greek) { return $a -match '^(ν|n|y)' -and $a -ne 'no' }
  return $a -match '^y'
}
function Run([string]$exe, [string[]]$with) {
  # a program that only writes warnings must not stop the installation
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try { $o = & $exe @with 2>&1 | ForEach-Object { "$_" }; return @{ code = $LASTEXITCODE; text = ($o -join "`n") } }
  catch { return @{ code = 1; text = "$_" } } finally { $ErrorActionPreference = $old }
}
function Update-Paths {
  $env:Path = (@($env:Path, [Environment]::GetEnvironmentVariable('Path', 'User'), [Environment]::GetEnvironmentVariable('Path', 'Machine'),
      "$env:LOCALAPPDATA\Microsoft\WinGet\Links", "$env:USERPROFILE\.local\bin") -join ';')
}

$Base = Join-Path $env:USERPROFILE '.claude'
$App = Join-Path $Base 'skills\screen-copilot'
$Data = Join-Path $Base 'skills-data'
$Venv = Join-Path $Data 'claudedive-python'
$Whisper = Join-Path $Data 'whisper'
$Voice = Join-Path $App 'scripts\voice.py'
$Desk = if ($ShortcutsTo) { $ShortcutsTo } else { [Environment]::GetFolderPath('Desktop') }
$Menu = if ($ShortcutsTo) { Join-Path $ShortcutsTo 'menu' } else { [Environment]::GetFolderPath('Programs') }
$Start = if ($ShortcutsTo) { Join-Path $ShortcutsTo 'startup' } else { [Environment]::GetFolderPath('Startup') }
$Links = @($Desk, $Menu, $Start) | ForEach-Object { Join-Path $_ 'ClaudeDive.lnk' }

$Packages = 'numpy==2.4.3', 'pillow==12.3.0', 'opencv-python-headless==5.0.0.93', 'pywin32==312'
$Models = @(
  @{ name = 'small.bin'; mb = 181; url = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin'; sha = 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb' },
  @{ name = 'turbo.bin'; mb = 547; url = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin'; sha = '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2' },
  @{ name = 'vad.bin'; mb = 1; url = 'https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin'; sha = '29940d98d42b91fbd05ce489f3ecf7c72f0a42f027e4875919a28fb4c04ea2cf' }
)

function Get-Running {
  Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($Voice) }
}
function Wait-Closed {
  while (@(Get-Running).Count) {
    if ($Yes) { Fail (T 'Το ClaudeDive είναι ανοιχτό. Κλείσε το και ξαναπροσπάθησε.' 'ClaudeDive is running. Close it and try again.') }
    Read-Host ("  " + (T 'Το ClaudeDive είναι ανοιχτό. Κλείσε το με δεξί κλικ και πάτα Enter' 'ClaudeDive is running. Close it with a right click, then press Enter')) | Out-Null
  }
}
function Test-Link($p) { (Test-Path -LiteralPath $p) -and [bool]((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) }

Write-Host ''
Write-Host '  ClaudeDive' -ForegroundColor DarkYellow
Write-Host ''

# ---------- remove ----------
if ($Uninstall) {
  if (-not (Test-Path -LiteralPath $Voice)) { Fail (T 'Δεν είναι εγκατεστημένο.' 'It is not installed.') }
  if (Test-Link $App) { Fail (T 'Ο φάκελος είναι σύνδεσμος. Δεν τον αγγίζω.' 'The folder is a link. It is left alone.') }
  Say (T "Θα σβηστούν: $App" "Will be removed: $App")
  Say (T "και η δική του Python: $Venv" "and its own Python: $Venv")
  Say (T 'Μένουν: Python, FFmpeg και Claude Code, γιατί μπορεί να τα χρειάζονται άλλα προγράμματα.' 'Kept: Python, FFmpeg and Claude Code, because other programs may need them.')
  if (-not (Confirm-Yes (T 'Να το αφαιρέσω;' 'Remove it?') ([bool]$Yes))) { exit 0 }
  Wait-Closed
  $Links | Where-Object { Test-Path -LiteralPath $_ } | ForEach-Object { Remove-Item -LiteralPath $_ -Force }
  if ((Test-Path -LiteralPath $Venv) -and -not (Test-Link $Venv)) { Remove-Item -LiteralPath $Venv -Recurse -Force }
  Remove-Item -LiteralPath $App -Recurse -Force
  $own = @('copilot.json', 'copilot-windows.json', 'whisper') | ForEach-Object { Join-Path $Data $_ } | Where-Object { Test-Path -LiteralPath $_ }
  if ($own -and (Confirm-Yes (T 'Να σβήσω και όσα θυμάται, τις άδειες και τα αρχεία ομιλίας; Δεν γυρίζουν πίσω' 'Also delete what it remembers, the permissions and the speech files? This cannot be undone') $false)) {
    $own | ForEach-Object { Remove-Item -LiteralPath $_ -Recurse -Force }
  }
  Good (T 'Αφαιρέθηκε.' 'Removed.')
  exit 0
}

# ---------- what is here ----------
if ([Environment]::OSVersion.Version.Build -lt 19041) { Fail (T 'Χρειάζεται Windows 10 (2004) ή νεότερα.' 'Windows 10 (2004) or newer is needed.') }
$Arm = $env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64'
if ($Arm -and [Environment]::OSVersion.Version.Build -lt 22000) { Fail (T 'Με επεξεργαστή ARM χρειάζεται Windows 11.' 'With an ARM processor Windows 11 is needed.') }
if (-not [Environment]::Is64BitOperatingSystem) { Fail (T 'Χρειάζεται Windows 64-bit.' '64-bit Windows is needed.') }
$From = Join-Path $PSScriptRoot 'app'
if (-not $Check -and -not (Test-Path -LiteralPath (Join-Path $From 'scripts\voice.py'))) { Fail (T 'Λείπει ο φάκελος app. Κάνε πρώτα «Εξαγωγή όλων» στο zip.' 'The folder app is missing. Extract the whole zip first.') }
Update-Paths

function Find-Python {
  $try = @()
  if (Get-Command py.exe -ErrorAction SilentlyContinue) { foreach ($v in '3.13', '3.14', '3.12') { $try += , @('py.exe', "-$v") } }
  foreach ($v in '313', '314', '312') {
    $try += , @("$env:LOCALAPPDATA\Programs\Python\Python$v\python.exe")
    $try += , @("$env:ProgramFiles\Python$v\python.exe")
  }
  # the python.exe in WindowsApps may only open the Store
  Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*\WindowsApps\*' } | ForEach-Object { $try += , @($_.Source) }
  $need = if ($Offline) { 'import numpy,PIL,cv2,win32clipboard;' } else { '' }
  foreach ($c in $try) {
    if ($c[0] -like '*\*' -and -not (Test-Path -LiteralPath $c[0])) { continue }
    $with = @($c | Select-Object -Skip 1) + @('-I', '-c', ($need + 'import sys,sysconfig,venv;print(sys.executable if sys.version_info[:2] in ((3,12),(3,13),(3,14)) and sysconfig.get_platform()==''win-amd64'' else 0)'))
    $r = Run $c[0] $with
    $last = ($r.text -split "`n")[-1].Trim()
    if ($r.code -eq 0 -and $last -like '*.exe' -and (Test-Path -LiteralPath $last)) { return $last }
  }
}
function Test-Ffmpeg {
  if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) { return $false }
  return (Run 'ffmpeg.exe' @('-hide_banner', '-filters')).text -match '\bwhisper\b'
}
function Show-Computer {
  # what this computer has, and which parts of ClaudeDive can work here
  $py = if (Test-Path -LiteralPath (Join-Path $Venv 'Scripts\python.exe')) { Join-Path $Venv 'Scripts\python.exe' } else { $Python }
  $sys = @((Join-Path $App 'scripts\system.py'), (Join-Path $From 'scripts\system.py')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
  if (-not $py -or -not $sys) { return }
  Write-Host ''; Say (T 'Ο υπολογιστής σου:' 'Your computer:')
  $r = Run $py @('-X', 'utf8', $sys)
  if ($r.code -eq 0) { $r.text -split "`n" | ForEach-Object { Say $_.TrimEnd() } }
}
$Python = Find-Python
$Ffmpeg = Test-Ffmpeg
$Claude = [bool](Get-Command claude -ErrorAction SilentlyContinue)
$Winget = [bool](Get-Command winget.exe -ErrorAction SilentlyContinue)
$NoModel = @($Models | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Whisper $_.name)) })

if ($Check) {
  Say "Python: $(if ($Python) { $Python } else { '-' })"
  Say "FFmpeg + whisper: $Ffmpeg"
  Say "Claude Code: $Claude"
  Say "winget: $Winget"
  Say "$(T 'Λείπουν αρχεία ομιλίας' 'Speech files missing'): $(if ($NoModel) { ($NoModel | ForEach-Object { $_.name }) -join ', ' } else { '-' })"
  Say "$(T 'Εγκατεστημένο' 'Installed'): $(Test-Path -LiteralPath $Voice)"
  Show-Computer
  exit 0
}

# ---------- the plan and one yes ----------
$WithSpeech = if ($NoSpeech -or ($Offline -and -not $Speech)) { $false } elseif ($Speech) { $true } else {
  Confirm-Yes (T 'Θέλεις να του μιλάς κιόλας; Χωρίς αυτό δουλεύει με γράψιμο' 'Do you want to talk to it too? Without this it works by typing') $true
}
$programs = @()
if (-not $Python) { $programs += 'Python 3.13 (python.org, winget)' }
if (-not $Claude) { $programs += 'Claude Code (Anthropic, winget)' }
if ($WithSpeech -and -not $Ffmpeg) { $programs += 'FFmpeg (gyan.dev, winget)' }
$plan = @($programs)
if (-not $Offline) { $plan += (T 'Βιβλιοθήκες Python (pypi.org): ' 'Python packages (pypi.org): ') + ($Packages -join ', ') }
if ($WithSpeech -and $NoModel) { $plan += (T 'Αρχεία ομιλίας (huggingface.co): ' 'Speech files (huggingface.co): ') + "$(($NoModel | ForEach-Object { $_.mb } | Measure-Object -Sum).Sum) MB" }
if ($Offline -and $plan) { Fail ((T 'Χωρίς internet, λείπουν: ' 'Offline, but missing: ') + ($plan -join ', ')) }
if ($programs -and -not $Winget) { Fail (T 'Λείπει το winget. Εγκατάστησε το «App Installer» από το Microsoft Store και ξανάνοιξε αυτό.' 'winget is missing. Install "App Installer" from the Microsoft Store and open this again.') }
if ($plan) { Write-Host ''; Say (T 'Θα κατεβούν:' 'To be downloaded:'); $plan | ForEach-Object { Say "  - $_" } }
Say (T "Θα μπει στο: $App" "Goes to: $App")
Write-Host ''
if (-not (Confirm-Yes (T 'Συνεχίζω;' 'Go on?') $true)) { exit 0 }
Wait-Closed

# ---------- programs ----------
function Get-Winget($id, [string[]]$more) {
  Say (T "Εγκατάσταση: $id" "Installing: $id")
  # winget shows the terms and asks the person; nothing is accepted for them here
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & winget.exe install --id $id -e --source winget @more | Out-Host
  $ErrorActionPreference = $old
  Update-Paths
}
if (-not $Python) {
  Get-Winget 'Python.Python.3.13' @('--scope', 'user', '--architecture', 'x64')  # also on ARM: OpenCV has no ARM package, and Windows 11 runs this one
  $Python = Find-Python
  if (-not $Python) { Fail (T 'Η Python δεν εγκαταστάθηκε.' 'Python was not installed.') }
}
Good "Python: $Python"
if (-not $Claude) {
  Get-Winget 'Anthropic.ClaudeCode' @()
  if (-not (Get-Command claude -ErrorAction SilentlyContinue)) { Fail (T 'Το Claude Code δεν εγκαταστάθηκε.' 'Claude Code was not installed.') }
}
Good 'Claude Code'
if ($WithSpeech -and -not $Ffmpeg) {
  Get-Winget 'Gyan.FFmpeg' @()
  if (-not (Test-Ffmpeg)) { $WithSpeech = $false; Say (T 'Το FFmpeg δεν εγκαταστάθηκε. Συνεχίζω χωρίς ομιλία.' 'FFmpeg was not installed. Going on without speech.') }
}

# ---------- its own Python, apart from everything else ----------
New-Item -ItemType Directory -Force -Path $Data | Out-Null
$VPy = Join-Path $Venv 'Scripts\python.exe'
if ((Test-Path -LiteralPath $VPy) -and (Run $VPy @('-I', '-c', 'import sys')).code -ne 0) { Remove-Item -LiteralPath $Venv -Recurse -Force }  # its Python was removed
if (-not (Test-Path -LiteralPath $VPy)) {
  $with = @('-I', '-m', 'venv')
  if ($Offline) { $with += '--system-site-packages' }
  $r = Run $Python ($with + $Venv)
  if ($r.code -ne 0) { Fail $r.text }
}
if (-not $Offline) {
  Say (T 'Κατεβαίνουν οι βιβλιοθήκες...' 'Downloading the packages...')
  $r = Run $VPy (@('-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary', ':all:', '--quiet') + $Packages)
  if ($r.code -ne 0) { Fail $r.text }
}
$r = Run $VPy @('-I', '-c', 'import numpy,PIL,cv2,win32clipboard,pythoncom,win32com.client')
if ($r.code -ne 0) { Fail $r.text }
Good (T 'Βιβλιοθήκες' 'Packages')

# ---------- speech ----------
if ($WithSpeech) {
  New-Item -ItemType Directory -Force -Path $Whisper | Out-Null
  foreach ($m in $NoModel) {
    Say "$($m.name), $($m.mb) MB..."
    $part = Join-Path $Whisper "$($m.name).part"
    try { (New-Object Net.WebClient).DownloadFile($m.url, $part) } catch { Fail ((T 'Δεν κατέβηκε: ' 'Not downloaded: ') + "$($m.name), $($_.Exception.Message)") }
    if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $m.sha) {
      Remove-Item -LiteralPath $part -Force
      Fail (T "Το $($m.name) δεν είναι το σωστό αρχείο. Το έσβησα." "$($m.name) is not the right file. It was deleted.")
    }
    Move-Item -LiteralPath $part -Destination (Join-Path $Whisper $m.name) -Force
  }
  Good (T 'Ομιλία' 'Speech')
}

# ---------- ClaudeDive ----------
if (Test-Link $App) { Fail (T 'Ο φάκελος του προγράμματος είναι σύνδεσμος. Δεν τον αλλάζω.' 'The program folder is a link. It is not changed.') }
$Before = $null
if (Test-Path -LiteralPath $App) {
  $Before = Join-Path $Data ('claudedive-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
  Move-Item -LiteralPath $App -Destination $Before
}
try {
  New-Item -ItemType Directory -Force -Path (Split-Path $App) | Out-Null
  Copy-Item -LiteralPath $From -Destination $App -Recurse
  Get-ChildItem -LiteralPath $App -Recurse -File | Unblock-File
  $r = Run $VPy @('-X', 'utf8', '-B', '-c', 'import sys, pathlib; sys.path.insert(0, sys.argv[1]); import parts; parts.trim(pathlib.Path(sys.argv[1]).parent, "windows")'.Replace('"', "'"), (Join-Path $App 'scripts'))
  if ($r.code -ne 0) { throw $r.text }
  $r = Run $VPy @('-X', 'utf8', (Join-Path $App 'scripts\selfcheck.py'))
  if ($r.code -ne 0 -or $r.text -notmatch ' 0 problems') { throw $r.text }
} catch {
  $why = "$_"
  if (Test-Path -LiteralPath $App) { Remove-Item -LiteralPath $App -Recurse -Force }
  if ($Before) { Move-Item -LiteralPath $Before -Destination $App }
  Fail ((T 'Κάτι δεν πήγε καλά. Ό,τι υπήρχε πριν γύρισε στη θέση του. ' 'Something went wrong. What was there before was put back. ') + $why)
}
Good 'ClaudeDive'
if ($Before) { Say (T "Η προηγούμενη έκδοση έμεινε στο: $Before" "The version before was kept in: $Before") }

$shell = New-Object -ComObject WScript.Shell
$auto = if ($Autostart -or (Test-Path -LiteralPath $Links[2])) { $true } else { Confirm-Yes (T 'Να ανοίγει μόνο του όταν ανοίγει ο υπολογιστής;' 'Open by itself when the computer starts?') $false }
$make = if ($auto) { $Links } else { $Links[0, 1] }
foreach ($l in $make) {
  New-Item -ItemType Directory -Force -Path (Split-Path $l) | Out-Null
  $k = $shell.CreateShortcut($l)
  $k.TargetPath = Join-Path $Venv 'Scripts\pythonw.exe'
  $k.Arguments = "`"$Voice`" live --button"
  $k.WorkingDirectory = $App
  $k.IconLocation = (Join-Path $App 'claudedive.ico') + ',0'
  $k.Save()
}
if ($Told) { [void](Run $VPy @('-X', 'utf8', (Join-Path $App 'scripts\lang.py'), 'choose', $Language)) }
Show-Computer
Write-Host ''
Good (T 'Εικονίδιο στην επιφάνεια εργασίας και στο μενού Έναρξη' 'Icon on the desktop and in the Start menu')

Write-Host ''
Say (T '1. Αν δεν έχεις συνδεθεί ποτέ στο Claude Code: άνοιξε το Τερματικό, γράψε claude και συνδέσου με τον λογαριασμό σου.' '1. If you never signed in to Claude Code: open Terminal, type claude and sign in with your own account.')
Say (T '2. Άνοιξε το ClaudeDive από το εικονίδιο. Την πρώτη φορά διαλέγεις εσύ τι του επιτρέπεις.' '2. Open ClaudeDive from its icon. The first time you choose what it may do.')
if (-not $NoStart -and (Confirm-Yes (T 'Να το ανοίξω τώρα;' 'Open it now?') $false)) { Start-Process -FilePath $Links[0] }

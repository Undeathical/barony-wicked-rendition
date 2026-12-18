# CI test of install.ps1 on the runner (Windows PowerShell 5.1), with a FAKE Steam: no game files needed.
# Usage: powershell -File ci-test-installer.ps1 -Pkg <unpacked package folder>
param([Parameter(Mandatory = $true)][string]$Pkg)
$ErrorActionPreference = 'Stop'
$Pkg = (Resolve-Path $Pkg).Path
$install = Join-Path $Pkg 'install.ps1'
$failures = New-Object System.Collections.Generic.List[string]

function Check([bool]$Cond, [string]$What) {
    if ($Cond) { Write-Host "  ok   $What" } else { Write-Host "  FAIL $What"; $failures.Add($What) }
}

# runs install.ps1 in a fresh Windows PowerShell; returns exit code and output
function Run-Installer([string[]]$ArgList) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'      # native stderr must not turn into exceptions (Windows PowerShell 5.1)
    $out = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $install @ArgList 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $saved
    return [pscustomobject]@{ Code = $code; Text = ($out -join "`n") }
}

function Snapshot([string]$Dir) {   # name|length of every file below Dir, junctions followed (they are the fake Steam only)
    (Get-ChildItem -LiteralPath $Dir -Recurse -Force -File | ForEach-Object { $_.FullName.Substring($Dir.Length) + '|' + $_.Length } | Sort-Object) -join "`n"
}

$root = Join-Path $env:RUNNER_TEMP 'fake steam'          # a space in the path on purpose
if (Test-Path $root) { Remove-Item -Recurse -Force $root }
$steam = Join-Path $root 'Steam'
$lib2 = Join-Path $root 'Games Library'
$barony = Join-Path $lib2 'steamapps\common\Barony'
$workshop = Join-Path $lib2 'steamapps\workshop\content\371970'
New-Item -ItemType Directory -Force -Path (Join-Path $steam 'steamapps') | Out-Null
foreach ($d in @('maps', 'lang', 'music', 'images\sprites', 'models')) { New-Item -ItemType Directory -Force -Path (Join-Path $barony $d) | Out-Null }
New-Item -ItemType Directory -Force -Path (Join-Path $workshop '1828792406\maps') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $workshop '2665193278') | Out-Null
'x' | Set-Content (Join-Path $barony 'barony.exe')
'x' | Set-Content (Join-Path $barony 'editor.exe')
'sdl' | Set-Content (Join-Path $barony 'SDL2.dll')
'steamapi' | Set-Content (Join-Path $barony 'steam_api64.dll')
'fmodfake' | Set-Content (Join-Path $barony 'fmod.dll')
'371970' | Set-Content (Join-Path $barony 'steam_appid.txt')
'icon' | Set-Content (Join-Path $barony 'readme.txt')
'map' | Set-Content (Join-Path $barony 'maps\start.lmp')
'ogg' | Set-Content (Join-Path $barony 'music\a.ogg')
Set-ItemProperty -LiteralPath (Join-Path $barony 'readme.txt') -Name IsReadOnly -Value $true     # Steam files may be read-only
# Steam's real file format: escaped backslashes
$escaped = $lib2.Replace('\', '\\')
@"
"libraryfolders"
{
	"0"
	{
		"path"		"$($steam.Replace('\', '\\'))"
		"label"		""
	}
	"1"
	{
		"path"		"$escaped"
		"apps"
		{
			"371970"		"123"
		}
	}
}
"@ | Set-Content -Encoding UTF8 (Join-Path $steam 'steamapps\libraryfolders.vdf')

# a converter stand-in: checks the environment install.ps1 must provide and makes a wr-data folder
$fake = Join-Path $root 'fake-convert.cmd'
@(
    '@echo off',
    'echo fake converter: out=%2 BARONY_DIR=%BARONY_DIR% WORKSHOP=%BARONY_WORKSHOP_DIR% USER=%BARONY_WR_USER_DIR% PKG=%WR_PKG_DIR%',
    'if not exist "%BARONY_DIR%\barony.exe" exit /b 3',
    'if not exist "%BARONY_WORKSHOP_DIR%\1828792406\maps" exit /b 4',
    'if not exist "%WR_PKG_DIR%\tools\convert.py" exit /b 5',
    'if not exist "%WR_PKG_DIR%\patches\json_deltas.json" exit /b 6',
    'if "%BARONY_WR_USER_DIR%"=="" exit /b 7',
    'mkdir "%~2\maps"',
    'echo ok> "%~2\maps\converted.lmp"',
    'exit /b 0'
) | Set-Content -Encoding ASCII $fake

$inst = Join-Path $root 'out dir\BaronyWR'
$sc = Join-Path $root 'start menu'
$user = Join-Path $root 'saves\barony-wr'
$common = @('-SteamDir', $steam, '-InstallDir', $inst, '-ShortcutDir', $sc, '-UserDir', $user, '-ConverterPath', $fake)
$before = Snapshot $barony

Write-Host '== 1. -WhatIf finds everything and changes nothing'
$r = Run-Installer ($common + '-WhatIf')
Write-Host $r.Text
Check ($r.Code -eq 0) 'WhatIf exit code 0'
Check ($r.Text -match [regex]::Escape($barony)) 'WhatIf found Barony in the second library (vdf parsed)'
Check ($r.Text -match 'Morshu') 'WhatIf listed the optional Morshu mod'
Check (-not (Test-Path $inst)) 'WhatIf created nothing'

Write-Host '== 2. install'
$r = Run-Installer $common
Write-Host $r.Text
Check ($r.Code -eq 0) 'install exit code 0'
Check (Test-Path (Join-Path $inst 'barony.exe')) 'barony.exe installed'
Check (Test-Path (Join-Path $inst 'play.bat')) 'play.bat written'
foreach ($d in @('maps', 'lang', 'music', 'images', 'models')) {
    $p = Join-Path $inst $d
    $isLink = (Test-Path $p) -and (([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) -ne 0)
    Check $isLink "$d is a junction"
}
Check (Test-Path (Join-Path $inst 'maps\start.lmp')) 'data visible through the junction'
Check (Test-Path (Join-Path $inst 'steam_api64.dll')) 'steam_api64.dll copied from Barony'
Check (Test-Path (Join-Path $inst 'fmod.dll')) 'fmod.dll copied from Barony (optional in real installs)'
Check ((Get-FileHash (Join-Path $inst 'SDL2.dll')).Hash -ne (Get-FileHash (Join-Path $barony 'SDL2.dll')).Hash) 'our SDL2.dll was used, not Barony''s'
Check (-not (Test-Path (Join-Path $inst 'editor.exe'))) 'editor.exe not copied'
Check (Test-Path (Join-Path $inst 'steam_appid.txt')) 'steam_appid.txt present'
Check (Test-Path (Join-Path $inst 'wr-data\maps\converted.lmp')) 'wr-data built by the converter'
Check (-not (Test-Path (Join-Path $inst '.build'))) 'staging folder removed'
Check (Test-Path (Join-Path $sc 'Barony - Wicked Rendition.lnk')) 'shortcut created'
if (Test-Path (Join-Path $sc 'Barony - Wicked Rendition.lnk')) {
    $l = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $sc 'Barony - Wicked Rendition.lnk'))
    Check ($l.WorkingDirectory -eq $inst) 'shortcut working directory is the install folder'
    Check ($l.TargetPath -eq (Join-Path $inst 'barony.exe')) 'shortcut target is the installed barony.exe'
}
Check ((Snapshot $barony) -eq $before) 'Barony folder unchanged after install'

Write-Host '== 3. install again over the existing install'
$r = Run-Installer $common
Check ($r.Code -eq 0) 're-install exit code 0'
Check (Test-Path (Join-Path $inst 'wr-data\maps\converted.lmp')) 'wr-data rebuilt'
Check ((Snapshot $barony) -eq $before) 'Barony folder unchanged after re-install'

Write-Host '== 4. refusals'
$r = Run-Installer (@('-SteamDir', $steam, '-InstallDir', $barony, '-ShortcutDir', $sc, '-UserDir', $user, '-ConverterPath', $fake))
Check ($r.Code -ne 0 -and $r.Text -match 'Refusing') 'refuses an install folder inside Steam'
New-Item -ItemType Directory -Force -Path (Join-Path $root 'foreign') | Out-Null
'precious' | Set-Content (Join-Path $root 'foreign\file.txt')
$r = Run-Installer (@('-SteamDir', $steam, '-InstallDir', (Join-Path $root 'foreign'), '-ShortcutDir', $sc, '-UserDir', $user, '-ConverterPath', $fake))
Check ($r.Code -ne 0 -and $r.Text -match 'not empty') 'refuses a non-empty foreign folder'
Check (Test-Path (Join-Path $root 'foreign\file.txt')) 'foreign folder untouched'
$r = Run-Installer @('-SteamDir', $root, '-InstallDir', (Join-Path $root 'x'), '-ShortcutDir', $sc, '-WhatIf')
Check ($r.Code -ne 0) 'fails when Barony is missing'
Write-Host $r.Text
$r = Run-Installer @('-Uninstall', '-Yes', '-SteamDir', $steam, '-InstallDir', (Join-Path $root 'foreign'), '-ShortcutDir', $sc, '-UserDir', $user)
Check ($r.Code -ne 0 -and (Test-Path (Join-Path $root 'foreign\file.txt'))) 'uninstall refuses a folder without the marker'

Write-Host '== 5. uninstall must not touch Barony (junction targets)'
$r = Run-Installer (@('-Uninstall', '-Yes', '-SteamDir', $steam, '-InstallDir', $inst, '-ShortcutDir', $sc, '-UserDir', $user))
Write-Host $r.Text
Check ($r.Code -eq 0) 'uninstall exit code 0'
Check (-not (Test-Path $inst)) 'install folder removed'
Check (-not (Test-Path (Join-Path $sc 'Barony - Wicked Rendition.lnk'))) 'shortcut removed'
Check ((Snapshot $barony) -eq $before) 'Barony folder byte-for-byte unchanged after uninstall (junction targets intact)'
Check (Test-Path (Join-Path $barony 'maps\start.lmp')) 'Barony maps still there'

Write-Host '== 6. -CopyData'
$r = Run-Installer ($common + '-CopyData')
Check ($r.Code -eq 0) 'copy install exit code 0'
$p = Join-Path $inst 'maps'
Check ((Test-Path (Join-Path $p 'start.lmp')) -and (([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) -eq 0)) 'maps is a real copy'
$r = Run-Installer (@('-Uninstall', '-Yes', '-SteamDir', $steam, '-InstallDir', $inst, '-ShortcutDir', $sc, '-UserDir', $user))
Check ($r.Code -eq 0 -and -not (Test-Path $inst)) 'uninstall of the copy install'
Check ((Snapshot $barony) -eq $before) 'Barony folder unchanged at the end'

if ($failures.Count -gt 0) {
    Write-Host "`n$($failures.Count) check(s) failed:"
    $failures | ForEach-Object { Write-Host "  - $_" }
    exit 1
}
Write-Host "`nAll installer checks passed."

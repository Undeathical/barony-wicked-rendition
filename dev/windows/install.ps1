<#
.SYNOPSIS
    Barony: Wicked Rendition - installer for Windows (mirrors install.sh).

.DESCRIPTION
    Builds the game folder from YOUR copy of Barony and YOUR Workshop download of Wicked Rendition; nothing of
    Barony's or WR's is included in this package. Re-run it any time (after a game or mod update, or after
    subscribing to another supported mod) to rebuild.

    - Barony's data folders are JUNCTIONS (no admin rights, no Developer Mode, no gigabytes copied); small
      top-level files are copied. Nothing is ever written into the Steam folders.
    - wr-data (the converted Wicked Rendition data) is built into the install folder by wr-convert.exe.
    - Saves and settings live in %APPDATA%\barony-wr (WR_USER_DIR overrides), never in the install folder.

.PARAMETER InstallDir
    Where to install. Default: %LOCALAPPDATA%\BaronyWR
.PARAMETER Uninstall
    Remove the install folder and the Start Menu shortcut (asks first; -Yes skips the question). Barony, the Steam
    folders and your saves are not touched (add -RemoveSaves to delete the saves too).
.PARAMETER SteamDir
    Steam folder, if it is not found automatically (also read from the STEAM_DIR environment variable).
.PARAMETER BaronyDir
    Barony's folder (default: found in the Steam libraries; also BARONY_DIR).
.PARAMETER WorkshopDir
    The folder that holds the Workshop items (steamapps\workshop\content\371970; also BARONY_WORKSHOP_DIR).
.PARAMETER UserDir
    Saves/settings folder (default: $env:WR_USER_DIR, else %APPDATA%\barony-wr).
.PARAMETER CopyData
    Copy Barony's data folders instead of linking them (needs several GB; use only if junctions don't work).
.PARAMETER NoShortcut
    Do not create the Start Menu shortcut.
.PARAMETER ShortcutDir
    Where the shortcut goes (default: your Start Menu\Programs folder).
.PARAMETER ConverterPath
    Use this converter instead of wr-convert.exe next to this script (or python + tools\convert.py).
.PARAMETER SkipConvert
    Testing only: do everything except building wr-data.
.PARAMETER WhatIf
    Find everything and print what would be done, change nothing.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$InstallDir = '',
    [switch]$Uninstall,
    [switch]$Yes,
    [switch]$RemoveSaves,
    [string]$SteamDir = '',
    [string]$BaronyDir = '',
    [string]$WorkshopDir = '',
    [string]$UserDir = '',
    [switch]$CopyData,
    [switch]$NoShortcut,
    [string]$ShortcutDir = '',
    [string]$ConverterPath = '',
    [switch]$SkipConvert
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
trap {
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}

$WR_ID = '1828792406'
$BARONY_APP = '371970'
$MARKER = '.baronywr-install'
$SHORTCUT_NAME = 'Barony - Wicked Rendition.lnk'   # ':' is not allowed in file names; the label says "Barony: Wicked Rendition"
$Dry = [bool]$WhatIfPreference

# ---------------------------------------------------------------------------------------------------- helpers
function Say([string]$Text) { Write-Host $Text }
function Die([string]$Text) { throw $Text }

function Get-FullPath([string]$Path) {
    $cwd = (Get-Location).ProviderPath
    $p = [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($cwd, $Path))
    $root = [System.IO.Path]::GetPathRoot($p)
    if ($p.Length -gt $root.Length) { $p = $p.TrimEnd('\', '/') }
    return $p
}

function Test-SamePath([string]$A, [string]$B) {
    return [string]::Equals((Get-FullPath $A), (Get-FullPath $B), [System.StringComparison]::OrdinalIgnoreCase)
}

# True if $Child is $Parent or lies below it (compared as paths; links are not resolved)
function Test-UnderPath([string]$Child, [string]$Parent) {
    $c = (Get-FullPath $Child).TrimEnd('\') + '\'
    $p = (Get-FullPath $Parent).TrimEnd('\') + '\'
    return $c.StartsWith($p, [System.StringComparison]::OrdinalIgnoreCase)
}

function Test-IsReparse([string]$Path) {
    try {
        $a = [System.IO.File]::GetAttributes($Path)
    } catch {
        return $false
    }
    return (($a -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)
}

function Test-IsDir([string]$Path) { return [System.IO.Directory]::Exists($Path) }

# Remove a junction / symlink WITHOUT touching what it points to (non-recursive delete removes only the link).
function Remove-Link([string]$Path) {
    $attr = [System.IO.File]::GetAttributes($Path)
    if (($attr -band [System.IO.FileAttributes]::Directory) -ne 0) {
        try {
            [System.IO.Directory]::Delete($Path)          # not recursive: deletes the reparse point only
        } catch {
            $saved = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            & cmd.exe /c rmdir "$Path" 2>&1 | Out-Null     # rmdir without /s: removes only the junction
            $ErrorActionPreference = $saved
        }
        if (Test-IsReparse $Path) { Die "Could not remove the link $Path (nothing behind it was touched)." }
    } else {
        [System.IO.File]::Delete($Path)
    }
}

function Clear-ReadOnly([string]$Path) {
    $a = [System.IO.File]::GetAttributes($Path)
    if (($a -band [System.IO.FileAttributes]::ReadOnly) -ne 0) {
        [System.IO.File]::SetAttributes($Path, ($a -bxor [System.IO.FileAttributes]::ReadOnly))
    }
}

# Delete a tree like rm -rf, but a junction/symlink is only unlinked, never followed.
function Remove-TreeSafe([string]$Path) {
    if (-not ([System.IO.File]::Exists($Path) -or [System.IO.Directory]::Exists($Path))) {
        if (-not (Test-IsReparse $Path)) { return }       # nothing there
    }
    if (Test-IsReparse $Path) { Remove-Link $Path; return }
    if (Test-IsDir $Path) {
        foreach ($child in [System.IO.Directory]::GetFileSystemEntries($Path)) {
            Remove-TreeSafe $child
        }
        Clear-ReadOnly $Path
        [System.IO.Directory]::Delete($Path)
    } else {
        Clear-ReadOnly $Path                              # files copied from Steam can be read-only
        [System.IO.File]::Delete($Path)
    }
}

function New-DirLink([string]$Link, [string]$Target) {
    try {
        New-Item -ItemType Junction -Path $Link -Value $Target -ErrorAction Stop | Out-Null
    } catch {
        $saved = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & cmd.exe /c mklink /J "$Link" "$Target" 2>&1 | Out-Null
        $ErrorActionPreference = $saved
    }
    return ((Test-IsReparse $Link) -and (Test-IsDir $Link))
}

# ---------------------------------------------------------------------------------------------------- Steam
function Get-RegValue([string]$Key, [string]$Name) {
    try {
        $item = Get-ItemProperty -Path $Key -ErrorAction Stop
        $prop = $item.PSObject.Properties[$Name]
        if ($null -ne $prop -and $prop.Value) { return [string]$prop.Value }
    } catch { }
    return ''
}

function Find-SteamDir {
    $cands = New-Object System.Collections.Generic.List[string]
    if ($SteamDir) { $cands.Add($SteamDir) }
    if ($env:STEAM_DIR) { $cands.Add($env:STEAM_DIR) }
    $cands.Add((Get-RegValue 'HKCU:\Software\Valve\Steam' 'SteamPath'))
    $cands.Add((Get-RegValue 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam' 'InstallPath'))
    $cands.Add((Get-RegValue 'HKLM:\SOFTWARE\Valve\Steam' 'InstallPath'))
    $pf86 = ${env:ProgramFiles(x86)}
    if ($pf86) { $cands.Add((Join-Path $pf86 'Steam')) }
    if ($env:ProgramFiles) { $cands.Add((Join-Path $env:ProgramFiles 'Steam')) }
    foreach ($c in $cands) {
        if (-not $c) { continue }
        $full = Get-FullPath ($c -replace '/', '\')    # the registry stores forward slashes
        if (Test-IsDir (Join-Path $full 'steamapps')) { return $full }
    }
    return ''
}

# All library folders: Steam's own, plus every "path" in steamapps\libraryfolders.vdf (old format: "1" "D:\\Games")
function Get-SteamLibraries([string]$Steam) {
    $libs = New-Object System.Collections.Generic.List[string]
    $libs.Add($Steam)
    $vdf = Join-Path (Join-Path $Steam 'steamapps') 'libraryfolders.vdf'
    if (Test-Path -LiteralPath $vdf) {
        foreach ($line in (Get-Content -LiteralPath $vdf -Encoding UTF8)) {
            $p = $null
            if ($line -match '^\s*"path"\s+"(.*)"\s*$') { $p = $Matches[1] }
            elseif ($line -match '^\s*"\d+"\s+"([A-Za-z]:[\\/].*)"\s*$') { $p = $Matches[1] }
            if (-not $p) { continue }
            $p = ($p -replace '\\\\', '\') -replace '/', '\'
            $full = Get-FullPath $p
            $known = $false
            foreach ($l in $libs) { if (Test-SamePath $l $full) { $known = $true } }
            if (-not $known -and (Test-IsDir $full)) { $libs.Add($full) }
        }
    }
    return ,$libs
}

function Find-InLibs($Libs, [string]$Rel) {
    foreach ($lib in $Libs) {
        $p = Join-Path $lib $Rel
        if (Test-Path -LiteralPath $p) { return $p }
    }
    return ''
}

# ---------------------------------------------------------------------------------------------------- settings
$PkgDir = $PSScriptRoot
if (-not $PkgDir) { $PkgDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $InstallDir) { $InstallDir = Join-Path $env:LOCALAPPDATA 'BaronyWR' }
$InstallDir = Get-FullPath $InstallDir
if (-not $UserDir) {
    if ($env:WR_USER_DIR) { $UserDir = $env:WR_USER_DIR } else { $UserDir = Join-Path $env:APPDATA 'barony-wr' }
}
$UserDir = Get-FullPath $UserDir
if (-not $ShortcutDir) { $ShortcutDir = [Environment]::GetFolderPath('Programs') }
$ShortcutPath = Join-Path $ShortcutDir $SHORTCUT_NAME

function Assert-SafeInstallDir($Protected) {
    $root = [System.IO.Path]::GetPathRoot($InstallDir)
    if ($InstallDir.TrimEnd('\') -eq $root.TrimEnd('\')) { Die "Refusing to use a drive root as the install folder: $InstallDir" }
    foreach ($p in $Protected) {
        if (-not $p) { continue }
        if (Test-UnderPath $p $InstallDir) {
            Die "Refusing to use $InstallDir as the install folder: it is, or contains, $p"
        }
    }
    foreach ($p in @($BaronyDirResolved, $SteamResolved)) {
        if ($p -and (Test-UnderPath $InstallDir $p)) {
            Die "Refusing to install inside a Steam folder ($p). Pick another -InstallDir."
        }
    }
    if (Test-UnderPath $UserDir $InstallDir) {
        Die "The saves folder ($UserDir) is inside the install folder; pick a different -UserDir or -InstallDir."
    }
}

function Get-ProtectedPaths($Libs) {
    $list = New-Object System.Collections.Generic.List[string]
    foreach ($p in @($env:USERPROFILE, $env:LOCALAPPDATA, $env:APPDATA, $env:windir, $env:ProgramFiles,
                     ${env:ProgramFiles(x86)}, $env:ProgramData, $env:TEMP, $UserDir, $PkgDir,
                     $BaronyDirResolved, $WorkshopResolved, $SteamResolved)) {
        if ($p) { $list.Add($p) }
    }
    if ($Libs) { foreach ($l in $Libs) { $list.Add($l) } }
    return ,$list
}

$SteamResolved = ''
$BaronyDirResolved = ''
$WorkshopResolved = ''
$Libs = @()

function Resolve-SteamStuff([bool]$Required) {
    $script:SteamResolved = Find-SteamDir
    if ($script:SteamResolved) { $script:Libs = Get-SteamLibraries $script:SteamResolved }
    $bd = $BaronyDir
    if (-not $bd) { $bd = $env:BARONY_DIR }
    if (-not $bd -and $script:SteamResolved) { $bd = Find-InLibs $script:Libs 'steamapps\common\Barony' }
    if ($bd) { $script:BaronyDirResolved = Get-FullPath $bd }
    $ws = $WorkshopDir
    if (-not $ws) { $ws = $env:BARONY_WORKSHOP_DIR }
    if (-not $ws -and $script:SteamResolved) {
        $wr = Find-InLibs $script:Libs "steamapps\workshop\content\$BARONY_APP\$WR_ID"
        if ($wr) { $ws = Split-Path -Parent $wr }
    }
    if ($ws) { $script:WorkshopResolved = Get-FullPath $ws }
    if ($Required -and -not ($script:SteamResolved -or ($script:BaronyDirResolved -and $script:WorkshopResolved))) {
        Die "Steam not found. Run again with -SteamDir C:\path\to\Steam (or -BaronyDir and -WorkshopDir)."
    }
}

# ---------------------------------------------------------------------------------------------------- uninstall
if ($Uninstall) {
    Resolve-SteamStuff $false
    Assert-SafeInstallDir (Get-ProtectedPaths $Libs)
    Say "This removes $InstallDir and the Start Menu shortcut."
    Say "Barony, the Steam folders and (unless -RemoveSaves) your saves in $UserDir are not touched."
    if ($Dry) {
        Say "What if: would remove $InstallDir (junctions unlinked, never followed) and $ShortcutPath"
        return
    }
    if (-not (Test-IsDir $InstallDir)) {
        Say "Nothing to remove at $InstallDir."
    } elseif (-not [System.IO.File]::Exists((Join-Path $InstallDir $MARKER))) {
        Die "$InstallDir was not created by this installer (no $MARKER file inside); refusing to delete it."
    } else {
        if (-not $Yes) {
            $ans = Read-Host 'Continue? [y/N]'
            if ($ans -ne 'y' -and $ans -ne 'Y') { return }
        }
        Remove-TreeSafe $InstallDir
        Say "Removed $InstallDir"
    }
    if ([System.IO.File]::Exists($ShortcutPath)) {
        $ours = $true
        try {
            $sh = (New-Object -ComObject WScript.Shell).CreateShortcut($ShortcutPath)
            if (-not (Test-UnderPath $sh.TargetPath $InstallDir)) { $ours = $false }
        } catch { }
        if ($ours) { [System.IO.File]::Delete($ShortcutPath); Say "Removed $ShortcutPath" }
        else { Say "Left $ShortcutPath alone (it does not point into $InstallDir)." }
    }
    if ($RemoveSaves) {
        $leaf = Split-Path -Leaf $UserDir
        if ($leaf -ne 'barony-wr' -and $leaf -ne '.barony-wr') {
            Say "Not deleting $UserDir automatically (its name is not 'barony-wr'); delete it yourself if you want."
        } elseif (Test-IsDir $UserDir) {
            Remove-TreeSafe $UserDir
            Say "Removed your saves and settings in $UserDir"
        }
    } else {
        Say "Kept your saves and settings in $UserDir (run with -RemoveSaves to delete them)."
    }
    Say 'Uninstalled. Barony itself was not touched.'
    return
}

# ---------------------------------------------------------------------------------------------------- install: find everything
Resolve-SteamStuff $true

if (-not ($BaronyDirResolved -and (Test-Path -LiteralPath (Join-Path $BaronyDirResolved 'barony.exe')))) {
    Die @"
Barony (Windows version) not found in your Steam libraries.
Install Barony from Steam and run this again (or pass -BaronyDir C:\path\to\Barony).
"@
}
if (-not ($WorkshopResolved -and (Test-IsDir (Join-Path (Join-Path $WorkshopResolved $WR_ID) 'maps')))) {
    Die @"
The Wicked Rendition Workshop mod isn't downloaded.
Subscribe to it on the Steam Workshop:
  https://steamcommunity.com/sharedfiles/filedetails/?id=$WR_ID
let Steam finish downloading it, then run this again.
(Keep it DISABLED in the official game's Mods menu: on Barony 5 it crashes there. This package only reads its files.)
"@
}

# our files: game program, libraries, converter, tools
$PkgRoot = ''
foreach ($c in @($PkgDir, (Split-Path -Parent (Split-Path -Parent $PkgDir)))) {
    if ($c -and (Test-Path -LiteralPath (Join-Path (Join-Path $c 'tools') 'convert.py')) -and
        (Test-Path -LiteralPath (Join-Path (Join-Path $c 'patches') 'json_deltas.json'))) { $PkgRoot = $c; break }
}
$BinDir = ''
foreach ($c in @((Join-Path $PkgDir 'bin'), $PkgDir)) {
    if (Test-Path -LiteralPath (Join-Path $c 'barony.exe')) { $BinDir = $c; break }
}
if (-not $BinDir) {
    Die "barony.exe is not in this package (looked in $PkgDir\bin and $PkgDir). Download the whole 'barony-wr-windows-installer' package and unpack all of it."
}
if (-not $PkgRoot) {
    Die "The tools\ and patches\ folders are missing next to install.ps1. Unpack the whole package, not just the script."
}
$Converter = ''          # an exe, or empty to use python
if ($ConverterPath) {
    $Converter = Get-FullPath $ConverterPath
} else {
    foreach ($c in @((Join-Path $PkgDir 'wr-convert.exe'), (Join-Path $BinDir 'wr-convert.exe'), (Join-Path $PkgRoot 'wr-convert.exe'))) {
        if (Test-Path -LiteralPath $c) { $Converter = $c; break }
    }
}
$Python = @()
if (-not $Converter -and -not $SkipConvert) {
    foreach ($cmd in @('python', 'python3')) {
        $found = Get-Command $cmd -ErrorAction SilentlyContinue | Select-Object -First 1
        # the Microsoft Store stub in WindowsApps is not a real Python
        if ($found -and $found.Source -notmatch 'WindowsApps') { $Python = @($found.Source); break }
    }
    if (-not $Python) {
        $py = Get-Command 'py' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($py) { $Python = @($py.Source, '-3') }
    }
    if (-not $Python) {
        Die "wr-convert.exe is missing from the package and Python 3 is not installed. Unpack the whole package (wr-convert.exe sits next to install.ps1), or install Python 3."
    }
}

Say "Barony:            $BaronyDirResolved"
Say "Workshop mods:     $WorkshopResolved"
$modNames = @{ '1649360178' = 'music pack'; '2665193278' = 'Morshu shopkeepers'; '3421925871' = 'Flintlocks';
               '3664363246' = 'Item Randomizer V501'; '3555910208' = 'Prince of Nightmares (campaign)' }
foreach ($id in ($modNames.Keys | Sort-Object)) {
    if (Test-IsDir (Join-Path $WorkshopResolved $id)) { Say "  also found:      $($modNames[$id]) ($id)" }
}
Say "Game program:      $BinDir"
if ($Converter) { Say "Converter:         $Converter" } elseif ($Python) { Say "Converter:         $($Python -join ' ') tools\convert.py" }
Say "Saves/settings:    $UserDir"
Say "Installing to:     $InstallDir"

Assert-SafeInstallDir (Get-ProtectedPaths $Libs)
if (Test-IsDir $InstallDir) {
    $existing = @(Get-ChildItem -LiteralPath $InstallDir -Force -ErrorAction SilentlyContinue)
    if ($existing.Count -gt 0 -and -not [System.IO.File]::Exists((Join-Path $InstallDir $MARKER))) {
        Die "$InstallDir exists, is not empty and was not created by this installer. Pick an empty or new folder with -InstallDir."
    }
}

# ---------------------------------------------------------------------------------------------------- what to link / copy
$skipNames = @('barony.exe', 'editor.exe', 'wr-data', 'wr-data.new', '.build', $MARKER)
$items = @(Get-ChildItem -LiteralPath $BaronyDirResolved -Force)
$linkDirs = @(); $copyFiles = @()
foreach ($it in $items) {
    if ($skipNames -contains $it.Name.ToLowerInvariant()) { continue }
    if ($it.PSIsContainer) { $linkDirs += $it }
    elseif ($it.Extension -ieq '.dll') {
        if ($it.Name -ieq 'steam_api64.dll' -or $it.Name -ieq 'fmod.dll') { $copyFiles += $it }    # our own libraries are used instead of the rest
    }
    elseif ($it.Extension -ieq '.pdb' -or $it.Extension -ieq '.lib') { continue }
    else { $copyFiles += $it }
}

if ($Dry) {
    $mode = 'junction'; if ($CopyData) { $mode = 'COPY' }
    Say ''
    Say 'What if: nothing below was done.'
    Say "  create $InstallDir (marker $MARKER)"
    foreach ($d in $linkDirs) { Say "  $mode  $($d.Name)\  ->  $($d.FullName)" }
    foreach ($f in $copyFiles) { Say "  copy      $($f.Name)" }
    Say "  copy      barony.exe + DLLs from $BinDir"
    if (-not (Test-Path -LiteralPath (Join-Path $BaronyDirResolved 'steam_api64.dll'))) { Say '  (no steam_api64.dll in Barony: DLC would not be unlocked)' }
    if (-not (Test-Path -LiteralPath (Join-Path $BaronyDirResolved 'fmod.dll'))) { Say '  (no fmod.dll in Barony: the game will be silent)' }
    if (-not (Test-Path -LiteralPath (Join-Path $BaronyDirResolved 'steam_appid.txt'))) { Say "  write     steam_appid.txt ($BARONY_APP)" }
    Say '  write     play.bat'
    if (-not $SkipConvert) { Say "  build     wr-data in $InstallDir (BARONY_DIR=$BaronyDirResolved BARONY_WORKSHOP_DIR=$WorkshopResolved BARONY_WR_USER_DIR=$UserDir)" }
    if (-not $NoShortcut) { Say "  shortcut  $ShortcutPath  (working directory $InstallDir)" }
    return
}

# ---------------------------------------------------------------------------------------------------- game folder
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Set-Content -LiteralPath (Join-Path $InstallDir $MARKER) -Value 'Created by the Barony: Wicked Rendition installer. install.ps1 -Uninstall removes this folder.' -Encoding ASCII

# an earlier install: unlink/delete everything except the current wr-data (replaced only after a good build)
foreach ($old in [System.IO.Directory]::GetFileSystemEntries($InstallDir)) {
    $leaf = Split-Path -Leaf $old
    if ($leaf -ieq $MARKER -or $leaf -ieq 'wr-data') { continue }
    Remove-TreeSafe $old
}

$linked = 0; $copied = 0
foreach ($d in $linkDirs) {
    $dst = Join-Path $InstallDir $d.Name
    $ok = $false
    if (-not $CopyData) { $ok = New-DirLink $dst $d.FullName }
    if ($ok) { $linked++ }
    else {
        if (-not $CopyData) { Say "warning: could not link $($d.Name); copying it instead (this takes space and time)." }
        Copy-Item -LiteralPath $d.FullName -Destination $dst -Recurse -Force
        $copied++
    }
}
foreach ($f in $copyFiles) {
    Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $InstallDir $f.Name) -Force
    Clear-ReadOnly (Join-Path $InstallDir $f.Name)
}
Say "Game data: $linked folders linked to Barony's, $copied folders copied, $($copyFiles.Count) files copied."

# our program and its libraries
foreach ($f in (Get-ChildItem -LiteralPath $BinDir -Force | Where-Object { -not $_.PSIsContainer -and ($_.Extension -ieq '.exe' -or $_.Extension -ieq '.dll') })) {
    if ($f.Name -ieq 'wr-convert.exe') { continue }
    try {
        Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $InstallDir $f.Name) -Force
    } catch {
        Die "Could not write $($f.Name) into $InstallDir. Is the game still running? Close it and run this again."
    }
}
if (-not (Test-Path -LiteralPath (Join-Path $InstallDir 'steam_api64.dll'))) {
    Say "warning: Barony's steam_api64.dll not found; DLC will not be unlocked from Steam."
}
if (-not (Test-Path -LiteralPath (Join-Path $InstallDir 'fmod.dll'))) {
    Say "warning: no fmod.dll in Barony: the game will be silent."
}
if (-not (Test-Path -LiteralPath (Join-Path $InstallDir 'steam_appid.txt'))) {
    Set-Content -LiteralPath (Join-Path $InstallDir 'steam_appid.txt') -Value $BARONY_APP -Encoding ASCII
}
Set-Content -LiteralPath (Join-Path $InstallDir 'play.bat') -Encoding ASCII -Value @(
    '@echo off',
    'rem Barony: Wicked Rendition. Add this file to Steam as a non-Steam game if you like.',
    'cd /d "%~dp0"',
    'start "" "%~dp0barony.exe" %*'
)

# old model caches may not match the new data
if (Test-IsDir $UserDir) {
    Get-ChildItem -LiteralPath $UserDir -Filter 'models*.cache' -File -ErrorAction SilentlyContinue | ForEach-Object { [System.IO.File]::Delete($_.FullName) }
}

# ---------------------------------------------------------------------------------------------------- Wicked Rendition data
if ($SkipConvert) {
    Say 'Skipping the data build (-SkipConvert).'
} else {
    Say 'Building Wicked Rendition data (about a minute)...'
    $stage = Join-Path $InstallDir '.build'
    $new = Join-Path $InstallDir 'wr-data.new'
    Remove-TreeSafe $stage
    Remove-TreeSafe $new
    # the converter writes next to its tools (index_maps.json), so it runs from a private copy of tools\ and patches\
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    foreach ($sub in @('tools', 'patches')) {
        Copy-Item -LiteralPath (Join-Path $PkgRoot $sub) -Destination (Join-Path $stage $sub) -Recurse -Force
    }
    Get-ChildItem -LiteralPath $stage -Recurse -Force -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue | ForEach-Object { Remove-TreeSafe $_.FullName }
    $saved = @{}
    foreach ($n in @('BARONY_DIR', 'BARONY_WORKSHOP_DIR', 'BARONY_WR_USER_DIR', 'STEAM_DIR', 'WR_PKG_DIR', 'PYTHONUTF8')) {
        $saved[$n] = [Environment]::GetEnvironmentVariable($n, 'Process')
    }
    $rc = 1
    try {
        $env:BARONY_DIR = $BaronyDirResolved
        $env:BARONY_WORKSHOP_DIR = $WorkshopResolved
        $env:BARONY_WR_USER_DIR = $UserDir
        if ($SteamResolved) { $env:STEAM_DIR = $SteamResolved }
        $env:WR_PKG_DIR = $stage
        $env:PYTHONUTF8 = '1'
        if ($Converter) {
            & $Converter 'convert' $new
        } else {
            $pyArgs = @()
            if ($Python.Count -gt 1) { $pyArgs += $Python[1..($Python.Count - 1)] }
            $pyExe = $Python[0]
            & $pyExe @pyArgs -I (Join-Path (Join-Path $stage 'tools') 'convert.py') $new
        }
        $rc = $LASTEXITCODE
    } finally {
        foreach ($n in $saved.Keys) { [Environment]::SetEnvironmentVariable($n, $saved[$n], 'Process') }
    }
    Remove-TreeSafe $stage
    if ($rc -ne 0 -or -not (Test-IsDir $new)) {
        Remove-TreeSafe $new
        Die "Building the Wicked Rendition data failed (exit code $rc; see the messages above). Barony's and Workshop's files were not changed."
    }
    Remove-TreeSafe (Join-Path $InstallDir 'wr-data')
    Move-Item -LiteralPath $new -Destination (Join-Path $InstallDir 'wr-data')
}

# ---------------------------------------------------------------------------------------------------- Start Menu
if (-not $NoShortcut) {
    New-Item -ItemType Directory -Force -Path $ShortcutDir | Out-Null
    $exe = Join-Path $InstallDir 'barony.exe'
    $sh = (New-Object -ComObject WScript.Shell).CreateShortcut($ShortcutPath)
    $sh.TargetPath = $exe
    $sh.WorkingDirectory = $InstallDir
    $sh.IconLocation = "$exe,0"
    $sh.Description = 'Barony: Wicked Rendition'
    $sh.Save()
    Say "Start Menu shortcut: $ShortcutPath"
}

Say ''
Say 'Done. Start it from the Start Menu ("Barony - Wicked Rendition") or run:'
Say "  $InstallDir\play.bat"
Say ('Keep Steam running if you want the DLC unlocked. Saves and settings: ' + $UserDir)

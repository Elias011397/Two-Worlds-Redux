# Two Worlds borderless-window launcher.
#
# Either, in Steam > Two Worlds > Properties > Launch Options (full path to PowerShell is required):
#   "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "<path to this repo>\tools\tw-borderless.ps1" %command%
# or run it without arguments (desktop shortcut): it then starts the game through Steam (steam://rungameid/1930).
#
# Steam replaces %command% with the game's exe (plus any arguments). This script starts it, waits for
# the game's window (any TwoWorlds.exe process), removes the title bar and frame, and places the window exactly over the primary monitor
# (or the monitor named in $Monitor, e.g. "\\.\DISPLAY1"). The game itself must be in windowed mode at
# that monitor's resolution (registry: HKCU\Software\Reality Pump\TwoWorlds\Graphics, FullScreen = 0,
# Width/Height). It keeps the window borderless while the game runs and exits with the game, so Steam
# still tracks play time. Log: tw-borderless.log next to this script.

$Monitor = ""   # "" = primary monitor

$ErrorActionPreference = "Stop"
$log = Join-Path $PSScriptRoot "tw-borderless.log"
function Log($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m" | Add-Content -Path $log }

Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class TWB {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr h, int i, int v);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int ht, uint f);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
[TWB]::SetProcessDPIAware() | Out-Null
Add-Type -AssemblyName System.Windows.Forms

$GWL_STYLE = -16; $GWL_EXSTYLE = -20
$FRAME   = 0x00C00000 -bor 0x00040000 -bor 0x00080000 -bor 0x00020000 -bor 0x00010000  # caption, thickframe, sysmenu, min, max
$EXFRAME = 0x00000001 -bor 0x00000100 -bor 0x00000200 -bor 0x00020000                 # dlgmodalframe, windowedge, clientedge, staticedge
$SWP     = 0x0020 -bor 0x0040                                                          # framechanged, showwindow


$screen = [System.Windows.Forms.Screen]::PrimaryScreen
if ($Monitor) { $screen = [System.Windows.Forms.Screen]::AllScreens | Where-Object { $_.DeviceName -eq $Monitor } | Select-Object -First 1 }
$b = $screen.Bounds
if ($args.Count -ge 1) {
    $exe = $args[0]
    $rest = @($args | Select-Object -Skip 1)
    Log "start $exe $rest -> $($screen.DeviceName) $($b.Width)x$($b.Height) at $($b.X),$($b.Y)"
    $startArgs = @{ FilePath = $exe; WorkingDirectory = (Split-Path $exe) }
    if ($rest.Count -gt 0) { $startArgs.ArgumentList = $rest }
    Start-Process @startArgs
} else {
    Log "start via Steam -> $($screen.DeviceName) $($b.Width)x$($b.Height) at $($b.X),$($b.Y)"
    Start-Process "steam://rungameid/1930"
}

# Passive performance watcher (tools\perfwatch.py): runs hidden while the game runs, as long as
# tools\perfwatch.on exists. Report: mod\out\perf\latest.txt. Delete perfwatch.on to stop it.
if (Test-Path (Join-Path $PSScriptRoot "perfwatch.on")) {
    try {
        $py = Join-Path (Split-Path $PSScriptRoot) ".venv\Scripts\pythonw.exe"
        Start-Process -FilePath $py -ArgumentList @("-I", "`"$(Join-Path $PSScriptRoot 'perfwatch.py')`"") -WindowStyle Hidden
        Log "perfwatch started"
    } catch { Log "perfwatch not started: $_" }
}

function Fix($h) {
    $s = [TWB]::GetWindowLong($h, $GWL_STYLE)
    $e = [TWB]::GetWindowLong($h, $GWL_EXSTYLE)
    $r = New-Object TWB+RECT
    [TWB]::GetWindowRect($h, [ref]$r) | Out-Null
    $placed = ($r.L -eq $b.X) -and ($r.T -eq $b.Y) -and (($r.R - $r.L) -eq $b.Width) -and (($r.B - $r.T) -eq $b.Height)
    if ((($s -band $FRAME) -eq 0) -and (($e -band $EXFRAME) -eq 0) -and $placed) { return $false }
    [TWB]::SetWindowLong($h, $GWL_STYLE, ($s -band -bnot $FRAME)) | Out-Null
    [TWB]::SetWindowLong($h, $GWL_EXSTYLE, ($e -band -bnot $EXFRAME)) | Out-Null
    [TWB]::SetWindowPos($h, [IntPtr]::Zero, $b.X, $b.Y, $b.Width, $b.Height, $SWP) | Out-Null
    return $true
}

# The game's own fullscreen mode is left alone (checked when the game has started, since the game may
# rewrite its settings on startup).
function GameIsFullscreen {
    $fs = (Get-ItemProperty -Path "HKCU:\Software\Reality Pump\TwoWorlds\Graphics" -Name FullScreen -ErrorAction SilentlyContinue).FullScreen
    return ($fs -eq 1)
}

# Watch every TwoWorlds.exe window until the game is gone (2 minutes to appear at first).
$fixes = 0
$seen = $false
$deadline = (Get-Date).AddMinutes(2)
while ($true) {
    $procs = @(Get-Process -Name "TwoWorlds" -ErrorAction SilentlyContinue)
    if ($procs.Count -eq 0) {
        if ($seen -or (Get-Date) -gt $deadline) { break }
    } else {
        if (-not $seen) { Start-Sleep -Seconds 3 }
        $seen = $true
        if (GameIsFullscreen) {
            Log "game is set to fullscreen (FullScreen = 1): not touching its window"
            while (@(Get-Process -Name "TwoWorlds" -ErrorAction SilentlyContinue).Count -gt 0) { Start-Sleep -Seconds 2 }
            break
        }
        foreach ($p in $procs) {
            $h = $p.MainWindowHandle
            if ($h -ne [IntPtr]::Zero -and (Fix $h)) { $fixes++; Log "made window $h borderless (#$fixes)" }
        }
    }
    Start-Sleep -Milliseconds 1000
}
if ($seen) { Log "game exited" } else { Log "game window never appeared" }

# Windows' own list of players (what the volume pop-up shows). pause / play / list, for browsers or any app whose id matches.
param([string]$Do = 'list', [string]$Who = '.', [double]$By = 0)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$wait = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Get-Result($op, $type) { $t = $wait.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(3000); $t.Result }
$m = Get-Result ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
$all = @($m.GetSessions() | Where-Object { $_.SourceAppUserModelId -match $Who })
if ($Do -eq 'pause') { $all = @($all | Where-Object { "$($_.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' }) }
if ($Do -eq 'play') { $all = @($all | Where-Object { "$($_.GetPlaybackInfo().PlaybackStatus)" -ne 'Playing' } | Select-Object -First 1) }
if ($Do -in 'seek', 'to') {
    $on = @($all | Where-Object { "$($_.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' })
    $all = @($(if ($on) { $on } else { $all }) | Select-Object -First 1)
}
foreach ($x in $all) {
    $ok = ''
    if ($Do -in 'seek', 'to') {
        $t = $x.GetTimelineProperties()
        $now = $t.Position.TotalSeconds
        if ("$($x.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing') { $now += ([DateTimeOffset]::Now - $t.LastUpdatedTime).TotalSeconds }
        $aim = [Math]::Max(0, $(if ($Do -eq 'to') { $By } else { $now + $By }))
        if ($t.EndTime.TotalSeconds -gt 1) { $aim = [Math]::Min($aim, $t.EndTime.TotalSeconds - 1) }
        $ok = Get-Result ($x.TryChangePlaybackPositionAsync([long]($aim * 10000000))) ([bool])
        $ok = "$ok|$([int]$aim)"
    }
    if ($Do -eq 'pause') { $ok = Get-Result ($x.TryPauseAsync()) ([bool]) }
    if ($Do -eq 'play') { $ok = Get-Result ($x.TryPlayAsync()) ([bool]) }
    if ($Do -eq 'next') { $ok = Get-Result ($x.TrySkipNextAsync()) ([bool]) }
    if ($Do -eq 'previous') { $ok = Get-Result ($x.TrySkipPreviousAsync()) ([bool]) }
    if ($Do -eq 'list') {
        $t = $x.GetTimelineProperties()
        $now = $t.Position.TotalSeconds
        if ("$($x.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing') { $now += ([DateTimeOffset]::Now - $t.LastUpdatedTime).TotalSeconds }
        $name = ''
        try {
            $i = Get-Result ($x.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime])
            $name = "$($i.Title) - $($i.Artist)" -replace '[|\r\n]', ' '
        } catch { }
        $ok = "$([int]$now)|$([int]$t.EndTime.TotalSeconds)|$name"
    }
    "$($x.SourceAppUserModelId)|$($x.GetPlaybackInfo().PlaybackStatus)|$ok"
}

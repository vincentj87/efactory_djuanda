<#
Start every REAL (live-data) collector, each in its own process/window.

One process per machine means a fault in one machine's collector never stops the
others. Only collector.real.mitutoyo_cmm is implemented today; the rest are
structure-only and exit immediately with a one-line "STRUCTURE ONLY" message
until their read_source() is wired (see COLLECTORS.md).

Usage (from this folder):
    .\run-collectors.ps1                       # start all real collectors
    .\run-collectors.ps1 -Modules mitutoyo_cmm # start a subset
    .\run-collectors.ps1 -NoWindow             # start hidden (no extra windows)
#>
param(
    [string[]] $Modules,
    [string]   $PythonExe = "python",
    [switch]   $NoWindow
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# All real collectors (module name = file in collector\real, '-' -> '_').
$all = @(
    "mazak_integrex", "mazak_vcn530", "gut_feeler", "fanuc_robot",
    "mitutoyo_cmm", "trubend", "panasonic_weld", "packaging", "pudu_amr",
    "energy"
)
if (-not $Modules) { $Modules = $all }

foreach ($m in $Modules) {
    Write-Host "Starting collector.real.$m"
    $args = @("-m", "collector.real.$m")
    if ($NoWindow) {
        Start-Process -FilePath $PythonExe -ArgumentList $args -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
    } else {
        Start-Process -FilePath $PythonExe -ArgumentList $args -WorkingDirectory $PSScriptRoot
    }
}

Write-Host "Started $($Modules.Count) real collector process(es)."

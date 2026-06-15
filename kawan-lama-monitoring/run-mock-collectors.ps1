<#
Start every DUMMY-data collector, each in its own process/window.

One process per machine means stopping or crashing one feed leaves the rest
running. Close a window (or Ctrl+C in it) to stop just that machine.

Usage (from this folder):
    .\run-mock-collectors.ps1                 # start all dummy collectors
    .\run-mock-collectors.ps1 -Modules mazak_vcn530,energy   # start a subset
    .\run-mock-collectors.ps1 -NoWindow       # start hidden (no extra windows)
#>
param(
    [string[]] $Modules,
    [string]   $PythonExe = "python",
    [switch]   $NoWindow
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# All dummy collectors (module name = file in collector\mock, '-' -> '_').
$all = @(
    "mazak_integrex", "mazak_vcn530", "gut_feeler", "fanuc_robot",
    "mitutoyo_cmm", "trubend", "panasonic_weld", "packaging", "pudu_amr",
    "energy"
)
if (-not $Modules) { $Modules = $all }

foreach ($m in $Modules) {
    Write-Host "Starting collector.mock.$m"
    $args = @("-m", "collector.mock.$m")
    if ($NoWindow) {
        Start-Process -FilePath $PythonExe -ArgumentList $args -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
    } else {
        Start-Process -FilePath $PythonExe -ArgumentList $args -WorkingDirectory $PSScriptRoot
    }
}

Write-Host "Started $($Modules.Count) dummy collector process(es)."

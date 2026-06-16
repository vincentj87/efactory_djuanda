<#
Start the data collector — ONE process, ONE database pool.

Every machine runs inside this single process; each is dummy or real per your
.env (COLLECTOR_MODE + COLLECTOR_REAL/MOCK/OFF). See collector/README.md.
Ctrl+C in the window stops everything.

Usage (from this folder):
    .\run-collectors.ps1                 # run per .env
    .\run-collectors.ps1 -List           # just print the plan and exit
    .\run-collectors.ps1 -Mode real      # default everything to real
    .\run-collectors.ps1 -Real gut-feeler,mitutoyo-cmm   # these real, rest default
    .\run-collectors.ps1 -Only mazak-vcn530              # run just one machine
    .\run-collectors.ps1 -NoWindow       # run hidden (no extra window)
#>
param(
    [string]   $PythonExe = "python",
    [string]   $Mode,                 # mock | real  (default for all machines)
    [string[]] $Real,                 # slugs to force real
    [string[]] $Mock,                 # slugs to force mock
    [string[]] $Only,                 # run only these slugs
    [switch]   $List,
    [switch]   $NoWindow
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$cmd = @("-m", "collector")
if ($Mode) { $cmd += @("--mode", $Mode) }
if ($Real) { $cmd += @("--real", ($Real -join ",")) }
if ($Mock) { $cmd += @("--mock", ($Mock -join ",")) }
if ($Only) { $cmd += @("--only", ($Only -join ",")) }
if ($List) { $cmd += "--list" }

# --list is a quick query: run it inline so you see the plan in this window.
if ($List) {
    & $PythonExe @cmd
    return
}

Write-Host "Starting collector (one process, one DB pool): python $($cmd -join ' ')"
if ($NoWindow) {
    Start-Process -FilePath $PythonExe -ArgumentList $cmd -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
} else {
    Start-Process -FilePath $PythonExe -ArgumentList $cmd -WorkingDirectory $PSScriptRoot
}
Write-Host "Collector started."

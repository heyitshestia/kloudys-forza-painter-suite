param(
    [Parameter(Mandatory)][string]$Runner,
    [Parameter(Mandatory)][ValidateSet("test","dev","holdout","all")][string]$Mode,
    [Parameter(Mandatory)][ValidatePattern("^gen-[a-z0-9-]{1,48}$")][string]$Label
)
& "$PSScriptRoot/run-private.ps1" -Runner $Runner -Label $Label -Executable "$PSScriptRoot/../../python/python.exe" -Arguments @(
    "-I","-B","-u","$PSScriptRoot/benchmark.py",$Mode,"results"
)
exit $LASTEXITCODE

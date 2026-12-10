param(
    [Parameter(Mandatory)][string]$Runner,
    [Parameter(Mandatory)][ValidatePattern("^gen-[a-z0-9-]{1,60}$")][string]$Label,
    [Parameter(Mandatory)][string]$Executable,
    [string[]]$Arguments = @()
)
$ErrorActionPreference = 'Stop'
$runnerFile = Get-Item -LiteralPath $Runner
$exeFile = Get-Item -LiteralPath $Executable
$hostPython = (Get-Command python -CommandType Application | Select-Object -First 1).Source
$lane = New-Item -ItemType Directory -ErrorAction Stop -Path (Join-Path $runnerFile.DirectoryName $Label)
$before = $env:OPENBLAS_NUM_THREADS
Push-Location -LiteralPath $lane.FullName
try {
    $env:OPENBLAS_NUM_THREADS = '1'
    & $hostPython -B $runnerFile.FullName $Label $exeFile.FullName @Arguments |
        Tee-Object -FilePath (Join-Path $lane.FullName 'instrumentation.txt')
    $result = $LASTEXITCODE
} finally {
    $env:OPENBLAS_NUM_THREADS = $before
    Pop-Location
}
exit $result

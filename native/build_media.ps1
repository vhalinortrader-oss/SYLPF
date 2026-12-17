$ErrorActionPreference = "Stop"

$nativeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectNames = @(
    "Sylpf.Audio",
    "Sylpf.Video",
    "Sylpf.Vision",
    "Sylpf.Effects"
)
$outputDirectory = Join-Path $nativeRoot "dist"
New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null

foreach ($projectName in $projectNames) {
    $projectPath = Join-Path (Join-Path $nativeRoot $projectName) "$projectName.csproj"
    & dotnet build $projectPath --configuration Release
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao compilar $projectName."
    }

    $projectOutput = Join-Path (Join-Path (Join-Path $nativeRoot $projectName) "bin\Release") "net10.0-windows"
    Get-ChildItem -Path $projectOutput -Filter "*.dll" -File |
        Copy-Item -Destination $outputDirectory -Force

    $nativeRuntimeOutput = Join-Path $projectOutput "runtimes\win-x64\native"
    if (Test-Path $nativeRuntimeOutput) {
        $nativeDllDirectory = Join-Path $outputDirectory "runtimes\win-x64\native"
        New-Item -ItemType Directory -Path $nativeDllDirectory -Force | Out-Null
        Get-ChildItem -Path $nativeRuntimeOutput -Filter "*.dll" -File |
            Copy-Item -Destination $nativeDllDirectory -Force
    }
}

Write-Host "Bibliotecas compiladas e copiadas para: $outputDirectory"

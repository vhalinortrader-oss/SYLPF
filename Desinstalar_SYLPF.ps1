param(
    [switch]$RemoverMemoria,
    [string]$InstallRoot = ""
)

$ErrorActionPreference = "Stop"

function Get-NormalizedPath([string]$PathValue) {
    return [System.IO.Path]::GetFullPath($PathValue).TrimEnd([char]92)
}

# O desinstalador fica em <InstallRoot>\Programa; deriva a raiz da própria pasta.
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    if ((Split-Path -Leaf $PSScriptRoot) -eq "Programa") {
        $InstallRoot = Split-Path -Parent $PSScriptRoot
    } else {
        $InstallRoot = "D:\SYLPF"
    }
}
$installRoot = Get-NormalizedPath $InstallRoot
$programRoot = Get-NormalizedPath (Join-Path $installRoot "Programa")
$programParent = $installRoot
$dataRoot = Get-NormalizedPath (Join-Path $installRoot "dados")
$dataParent = $installRoot
$localAppData = [Environment]::GetFolderPath("LocalApplicationData")
if ([string]::IsNullOrWhiteSpace($localAppData)) {
    throw "Não foi possível localizar a pasta LocalAppData desta conta."
}
$expectedProgram = Get-NormalizedPath (Join-Path $installRoot "Programa")
$expectedData = Get-NormalizedPath (Join-Path $installRoot "dados")

if (-not [string]::Equals($programRoot, $expectedProgram, [StringComparison]::OrdinalIgnoreCase)) {
    throw "O caminho de instalação não passou pela verificação de segurança."
}
if (-not [string]::Equals($dataRoot, $expectedData, [StringComparison]::OrdinalIgnoreCase)) {
    throw "O caminho de dados não passou pela verificação de segurança."
}
if ((Split-Path -Leaf $programRoot) -ne "Programa" -or (Split-Path -Leaf $dataRoot) -ne "dados") {
    throw "Os destinos não correspondem às pastas esperadas da Sylpf."
}

Write-Host "Esta operação removerá o programa instalado e seus atalhos."
Write-Host "A memória será preservada em: $dataRoot"
if ($RemoverMemoria) {
    Write-Warning "A opção -RemoverMemoria também apagará os dados locais da Sylpf."
}
$confirmacao = Read-Host "Digite DESINSTALAR para continuar"
if ($confirmacao -cne "DESINSTALAR") {
    Write-Host "Desinstalação cancelada."
    exit 0
}
if ($RemoverMemoria) {
    $confirmacaoDados = Read-Host "Para apagar a memória, digite APAGAR MEMORIA"
    if ($confirmacaoDados -cne "APAGAR MEMORIA") {
        Write-Host "A memória será preservada; desinstalação do programa cancelada."
        exit 0
    }
}

$launcherPath = Get-NormalizedPath (Join-Path $programRoot "Iniciar_SYLPF.bat")
$venvPythonw = Get-NormalizedPath (Join-Path $programRoot ".venv\Scripts\pythonw.exe")
$venvPython = Get-NormalizedPath (Join-Path $programRoot ".venv\Scripts\python.exe")

# Encerra somente o servidor executado pelos intérpretes deste ambiente virtual.
try {
    $pythonProcesses = Get-CimInstance -ClassName Win32_Process -ErrorAction Stop |
        Where-Object { $_.Name -in @("python.exe", "pythonw.exe") }
    foreach ($process in $pythonProcesses) {
        $image = $process.ExecutablePath
        $commandLine = [string]$process.CommandLine
        $isSylpfInterpreter = $false
        foreach ($candidate in @($venvPythonw, $venvPython)) {
            if ($image -and [string]::Equals(
                (Get-NormalizedPath $image), $candidate, [StringComparison]::OrdinalIgnoreCase
            )) {
                $isSylpfInterpreter = $true
                break
            }
        }
        if ($isSylpfInterpreter -and $commandLine -match "(?i)(-m\s+sylpf_server|sylpf_server\.py)") {
            Stop-Process -Id $process.ProcessId -Force -ErrorAction Stop
            Write-Host "Servidor Sylpf encerrado (PID $($process.ProcessId))."
        }
    }
} catch {
    throw "Não consegui verificar ou encerrar o servidor instalado. Feche o processo Sylpf e execute novamente. Detalhe: $($_.Exception.Message)"
}

function Remove-SylpfShortcut([string]$ShortcutPath, [string]$ExpectedTarget) {
    if (-not (Test-Path -LiteralPath $ShortcutPath -PathType Leaf)) { return }
    try {
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut($ShortcutPath)
        $target = [string]$shortcut.TargetPath
        if ($target -and [string]::Equals(
            (Get-NormalizedPath $target), $ExpectedTarget, [StringComparison]::OrdinalIgnoreCase
        )) {
            Remove-Item -LiteralPath $ShortcutPath -Force
            Write-Host "Atalho removido: $ShortcutPath"
        } else {
            Write-Warning "Atalho preservado porque aponta para outro destino: $ShortcutPath"
        }
    } catch {
        Write-Warning "Não foi possível conferir o atalho ${ShortcutPath}: $($_.Exception.Message)"
    }
}

$desktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "SYLPF.lnk"
$startMenuShortcut = Join-Path $localAppData "Microsoft\Windows\Start Menu\Programs\SYLPF.lnk"
Remove-SylpfShortcut $desktopShortcut $launcherPath
Remove-SylpfShortcut $startMenuShortcut $launcherPath

$uninstallerShortcut = Join-Path $localAppData "Microsoft\Windows\Start Menu\Programs\Desinstalar SYLPF.lnk"
if (Test-Path -LiteralPath $uninstallerShortcut -PathType Leaf) {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut($uninstallerShortcut)
        $argumentPath = Join-Path $programRoot "Desinstalar_SYLPF.ps1"
        if ($shortcut.Arguments -and $shortcut.Arguments.Contains($argumentPath)) {
            Remove-Item -LiteralPath $uninstallerShortcut -Force
            Write-Host "Atalho de desinstalação removido: $uninstallerShortcut"
        } else {
            Write-Warning "Atalho preservado porque não aponta para esta instalação: $uninstallerShortcut"
        }
    } catch {
        Write-Warning "Não foi possível conferir o atalho de desinstalação: $($_.Exception.Message)"
    }
}

# Evita apagar arquivos se algum caminho calculado sair dos diretórios previstos.
$programPrefix = $programParent + [System.IO.Path]::DirectorySeparatorChar
if (-not $programRoot.StartsWith($programPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw "A pasta do programa está fora do diretório permitido."
}
$dataPrefix = $dataParent + [System.IO.Path]::DirectorySeparatorChar
if (-not $dataRoot.StartsWith($dataPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw "A pasta de dados está fora do diretório permitido."
}

Set-Location -LiteralPath $env:TEMP
if (Test-Path -LiteralPath $programRoot) {
    Remove-Item -LiteralPath $programRoot -Recurse -Force
    Write-Host "Programa removido: $programRoot"
}

if ($RemoverMemoria -and (Test-Path -LiteralPath $dataRoot)) {
    Remove-Item -LiteralPath $dataRoot -Recurse -Force
    Write-Host "Dados locais removidos: $dataRoot"
    if (Test-Path -LiteralPath $dataParent -PathType Container) {
        $remaining = Get-ChildItem -LiteralPath $dataParent -Force
        if (-not $remaining) {
            Remove-Item -LiteralPath $dataParent -Force
        }
    }
} elseif (Test-Path -LiteralPath $dataRoot) {
Write-Host "Dados e memória preservados: $dataRoot"
}

Write-Host "Desinstalação da SYLPF concluída."

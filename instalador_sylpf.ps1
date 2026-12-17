param(
    [switch]$BaixarModeloOllama,
    [switch]$MigrarDadosLegados,
    [switch]$ComMidia,
    [switch]$ComTestes,
    [string]$ModeloOllama = "qwen2.5:7b",
    [string]$InstallRoot = "D:\SYLPF"
)

$ErrorActionPreference = "Stop"
$sourceDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$installRoot = $InstallRoot
$programDir = Join-Path $installRoot "Programa"
$dataDir = Join-Path $installRoot "dados"
$installDrive = [System.IO.Path]::GetPathRoot($installRoot)
if (-not (Test-Path -LiteralPath $installDrive -PathType Container)) {
    throw "A unidade $installDrive não está disponível. Conecte o disco ou use -InstallRoot para outro caminho."
}

$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCommand) {
    throw "Python 3.10 ou superior não foi encontrado. Instale o Python e execute este instalador novamente."
}
$pythonVersion = & $pythonCommand.Source -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($LASTEXITCODE -ne 0 -or [version]$pythonVersion -lt [version]"3.10") {
    throw "A Sylpf requer Python 3.10 ou superior. Versão encontrada: $pythonVersion"
}

New-Item -ItemType Directory -Path $programDir -Force | Out-Null
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null

function Copy-SylpfTree([string]$Source, [string]$Destination, [switch]$PreserveExisting) {
    if (Test-Path -LiteralPath $Source -PathType Container) {
        if ((Split-Path -Leaf $Source) -eq "__pycache__") { return }
        New-Item -ItemType Directory -Path $Destination -Force | Out-Null
        Get-ChildItem -LiteralPath $Source -Force | ForEach-Object {
            Copy-SylpfTree -Source $_.FullName -Destination (Join-Path $Destination $_.Name) `
                -PreserveExisting:$PreserveExisting
        }
        return
    }
    if ($PreserveExisting -and (Test-Path -LiteralPath $Destination)) { return }
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    [System.IO.File]::WriteAllBytes($Destination, [System.IO.File]::ReadAllBytes($Source))
}

$files = @(
    "sylpf.ai.py",
    "sylph.py",
    "sylph.bat",
    "sylpf_server.py",
    "sylpf_web.py",
    "sylpf_pesquisa_web.py",
    "sylpf_paths.py",
    "sylpf_native.py",
    "sylpf_linux_media.py",
    "sylpf_seguranca.py",
    "sylpf_defcom.py",
    "sylpf_config.json",
    "interact.py",
    "ia_sylpf.py",
    "effects_integracao_sylpf.py",
    "requirements-sylpf.txt",
    "requirements-sylpf.lock",
    "requirements-sylpf-media.txt",
    "Desinstalar_SYLPF.ps1",
    "Desinstalar_SYLPF.bat"
)
foreach ($file in $files) {
    Copy-SylpfTree -Source (Join-Path $sourceDir $file) `
        -Destination (Join-Path $programDir $file)
}
foreach ($directory in @("effects", "model", "avatar", "rede_neural")) {
    Copy-SylpfTree -Source (Join-Path $sourceDir $directory) `
        -Destination (Join-Path $programDir $directory)
}
# model/ pode conter memórias e dados pessoais em JSON; nunca entram na instalação.
$modelDirInstalado = Join-Path $programDir "model"
if (Test-Path -LiteralPath $modelDirInstalado -PathType Container) {
    Get-ChildItem -LiteralPath $modelDirInstalado -File -Force |
        Where-Object { $_.Extension -in @(".json", ".bak") } |
        Remove-Item -Force
}
if ($ComTestes -and (Test-Path -LiteralPath (Join-Path $sourceDir "tests") -PathType Container)) {
    Copy-SylpfTree -Source (Join-Path $sourceDir "tests") `
        -Destination (Join-Path $programDir "tests")
}
$mediaDist = Join-Path $sourceDir "native\dist"
if (Test-Path -LiteralPath $mediaDist -PathType Container) {
    Copy-SylpfTree -Source $mediaDist -Destination (Join-Path $programDir "native\dist")
}

# Verificação pós-cópia: todos os arquivos obrigatórios devem existir.
$arquivosFaltando = @($files | Where-Object {
    -not (Test-Path -LiteralPath (Join-Path $programDir $_) -PathType Leaf)
})
if ($arquivosFaltando.Count -gt 0) {
    throw "Instalação incompleta. Arquivos não copiados: $($arquivosFaltando -join ', ')"
}
foreach ($obrigatorio in @("rede_neural\__init__.py", "sylpf.ai.py", "interact.py", "Sentiment_inference.py")) {
    if (-not (Test-Path -LiteralPath (Join-Path $programDir $obrigatorio) -PathType Leaf)) {
        throw "Instalação incompleta. Arquivo obrigatório ausente: $obrigatorio"
    }
}
Write-Host "Arquivos do programa verificados: $($files.Count) itens + módulos auxiliares."

# Copia a memória existente uma única vez e nunca substitui a memória instalada.
$legacyData = Join-Path $sourceDir "dados"
$memoriaInstalada = @(
    (Join-Path $dataDir "memorias\memoria.json"),
    (Join-Path $dataDir "memorias\sylpf_memoria_longo_prazo.json"),
    (Join-Path $dataDir "memoria.json"),
    (Join-Path $dataDir "sylpf_memoria_longo_prazo.json")
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if ($MigrarDadosLegados -and -not $memoriaInstalada -and (Test-Path $legacyData)) {
    Get-ChildItem -LiteralPath $legacyData -Force | ForEach-Object {
        $target = Join-Path $dataDir $_.Name
        Copy-SylpfTree -Source $_.FullName -Destination $target -PreserveExisting
    }
}

$venvPython = Join-Path $programDir ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    & $pythonCommand.Source -m venv (Join-Path $programDir ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Não foi possível criar o ambiente Python da Sylpf." }
}

$env:SYLPF_DATA_DIR = $dataDir
try {
    & $venvPython -m pip install -r (Join-Path $programDir "requirements-sylpf.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "O cliente do Ollama não foi instalado. A Sylpf ainda abre em modo básico; execute o instalador novamente quando houver conexão à internet."
    }
    if ($ComMidia) {
        $requirementsMidia = Join-Path $programDir "requirements-sylpf-media.txt"
        if (Test-Path -LiteralPath $requirementsMidia -PathType Leaf) {
            & $venvPython -m pip install -r $requirementsMidia
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "As dependências de mídia não foram instaladas; a visão/áudio nativos ficam indisponíveis."
            }
        }
    }
} catch {
    Write-Warning "Não foi possível instalar dependências opcionais: $($_.Exception.Message)"
}

$launcherLines = @(
    "@echo off",
    "setlocal",
    'cd /d "%~dp0"',
    "set `"SYLPF_DATA_DIR=$dataDir`"",
    'powershell -NoProfile -Command "try { $r=Invoke-RestMethod ''http://127.0.0.1:8000/health'' -TimeoutSec 1; if ($r.service -eq ''SYLPF'') { exit 0 } } catch {}; exit 1" >nul 2>nul',
    'if errorlevel 1 start "SYLPF API" "%~dp0.venv\Scripts\pythonw.exe" -m sylpf_server',
    'powershell -NoProfile -Command "$fim=(Get-Date).AddSeconds(30); do { try { $r=Invoke-RestMethod ''http://127.0.0.1:8000/health'' -TimeoutSec 1; if ($r.service -eq ''SYLPF'') { exit 0 } } catch {}; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $fim); exit 1"',
    'if errorlevel 1 (echo O servidor Sylpf nao iniciou. & exit /b 1)',
    'start "" "http://127.0.0.1:8000/"',
    "endlocal"
)
Set-Content -LiteralPath (Join-Path $programDir "Iniciar_SYLPF.bat") -Value $launcherLines -Encoding Ascii

$shell = New-Object -ComObject WScript.Shell
$desktopShortcut = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "SYLPF.lnk"))
$desktopShortcut.TargetPath = Join-Path $programDir "Iniciar_SYLPF.bat"
$desktopShortcut.WorkingDirectory = $programDir
$desktopShortcut.Description = "Iniciar assistente local SYLPF"
$desktopShortcut.Save()

$localAppData = [Environment]::GetFolderPath("LocalApplicationData")
$startMenu = Join-Path $localAppData "Microsoft\Windows\Start Menu\Programs"
New-Item -ItemType Directory -Path $startMenu -Force | Out-Null
$startMenuShortcut = $shell.CreateShortcut((Join-Path $startMenu "SYLPF.lnk"))
$startMenuShortcut.TargetPath = Join-Path $programDir "Iniciar_SYLPF.bat"
$startMenuShortcut.WorkingDirectory = $programDir
$startMenuShortcut.Description = "Iniciar assistente local SYLPF"
$startMenuShortcut.Save()

$uninstallShortcut = $shell.CreateShortcut((Join-Path $startMenu "Desinstalar SYLPF.lnk"))
$uninstallShortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$uninstallShortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $programDir 'Desinstalar_SYLPF.ps1')`""
$uninstallShortcut.WorkingDirectory = $localAppData
$uninstallShortcut.Description = "Remover a SYLPF instalada; a memória é preservada por padrão"
$uninstallShortcut.Save()

if ($BaixarModeloOllama) {
    $ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollamaCommand) {
        Write-Warning "Ollama não foi encontrado. Instale o Ollama e execute: ollama pull $ModeloOllama"
    } else {
        & $ollamaCommand.Source pull $ModeloOllama
        if ($LASTEXITCODE -ne 0) { throw "O download do modelo Ollama falhou." }
    }
}

# Smoke test pós-instalação: carrega o motor e executa um ciclo cognitivo.
$smokeScript = @'
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

base = Path(sys.argv[1])
sys.path.insert(0, str(base))
spec = importlib.util.spec_from_file_location("sylpf_ai", base / "sylpf.ai.py")
modulo = importlib.util.module_from_spec(spec)
sys.modules["sylpf_ai"] = modulo
spec.loader.exec_module(modulo)
motor = modulo.InteligenciaSylpf(diretorio=tempfile.mkdtemp(prefix="sylpf_smoke_"))
resposta = motor.interagir("teste de instalação")
assert isinstance(resposta, str) and resposta.strip()
assert motor.cognicao is not None, "arquitetura cognitiva não inicializada"

# Sobe o servidor real e valida os endpoints principais.
import threading
import urllib.request
from sylpf_server import criar_servidor

servidor = criar_servidor("127.0.0.1", 0, motor)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
base = "http://127.0.0.1:{}".format(servidor.server_port)
try:
    health = json.load(urllib.request.urlopen(base + "/health", timeout=15))
    assert health.get("status") == "ok", "healthcheck falhou"
    pagina = urllib.request.urlopen(base + "/", timeout=15).read().decode("utf-8")
    assert "sylpf" in pagina.lower(), "página inicial não carregou"
    req = urllib.request.Request(
        base + "/api/chat",
        data=json.dumps({"message": "oi"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    chat = json.load(urllib.request.urlopen(req, timeout=120))
    assert chat.get("resposta"), "chat sem resposta"
    assert chat.get("estado"), "chat sem estado"
    req_stream = urllib.request.Request(
        base + "/api/chat",
        data=json.dumps({"message": "oi", "stream": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    sse = urllib.request.urlopen(req_stream, timeout=120).read().decode("utf-8")
    assert "data: [DONE]" in sse, "streaming SSE não concluiu"
finally:
    servidor.shutdown()
    servidor.server_close()
print("smoke test OK")
'@
$smokeFile = Join-Path $env:TEMP "sylpf_smoke_test.py"
Set-Content -LiteralPath $smokeFile -Value $smokeScript -Encoding UTF8
try {
    $smokeOutput = & $venvPython $smokeFile $programDir 2>&1
    if ($LASTEXITCODE -eq 0 -and ($smokeOutput -match "smoke test OK")) {
        Write-Host "Smoke test da instalação: OK (motor e arquitetura cognitiva ativos)."
    } else {
        Write-Warning "Smoke test falhou: $($smokeOutput | Select-Object -Last 3)"
    }
} catch {
    Write-Warning "Smoke test não pôde ser executado: $($_.Exception.Message)"
} finally {
    Remove-Item -LiteralPath $smokeFile -Force -ErrorAction SilentlyContinue
}

Write-Host "SYLPF instalada em: $programDir"
Write-Host "Dados e memória locais em: $dataDir"
Write-Host "Use o atalho SYLPF na Área de Trabalho ou no menu Iniciar."
if (-not $BaixarModeloOllama) {
    Write-Host "O modo básico já funciona. Para baixar o auxiliar, execute com -BaixarModeloOllama."
}

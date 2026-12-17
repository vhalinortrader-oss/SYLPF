# Instalação da SYLPF no Windows

## Requisitos

- Windows 10 ou 11.
- Python 3.10 ou superior no `PATH`.
- Ollama instalado e em execução para usar o modelo auxiliar. Sem Ollama, o modo básico continua disponível.

## Instalar

1. Extraia a pasta do programa para um local permanente.
2. Clique duas vezes em `Instalar_SYLPF.bat` ou execute `instalador_sylpf.ps1`.
3. Use o atalho **SYLPF** criado na Área de Trabalho ou no menu Iniciar.

O instalador cria um ambiente Python isolado, instala o cliente do Ollama, verifica todos os arquivos copiados, executa um teste de fumaça do motor e prepara os atalhos. A interface abre no navegador em `http://127.0.0.1:8000/`.

Opções do instalador:

- `-InstallRoot <caminho>`: muda a raiz de instalação (padrão `D:\SYLPF`).
- `-ComMidia`: instala também as dependências de visão/áudio (`requirements-sylpf-media.txt`).
- `-ComTestes`: copia a pasta `tests` para a instalação.
- `-BaixarModeloOllama`: baixa o modelo auxiliar indicado por `-ModeloOllama`.
- `-MigrarDadosLegados`: copia dados antigos de `dados` na primeira instalação.

## Memória e dados

Na instalação padrão, o programa fica em `D:\SYLPF\Programa` e os arquivos pessoais em `D:\SYLPF\dados\memorias` (ou no caminho definido por `-InstallRoot`). O instalador exige que a unidade da raiz de instalação esteja disponível. O programa cria a pasta de dados e inicializa os arquivos necessários ao primeiro uso. Ela contém memória de conversa, histórico longo, aprendizado, preferências, conhecimento, estado da consciência e pesos da rede de intenções. No Windows, esses arquivos são protegidos pelo DPAPI da conta atual.

O instalador não inclui nem copia dados pessoais por padrão. Para migrar a pasta `dados` deste projeto na mesma máquina, execute `Instalar_SYLPF.bat -MigrarDadosLegados`; a cópia só acontece se ainda não houver memória instalada. Na primeira inicialização, arquivos antigos que estejam diretamente em `dados` são movidos para `dados\memorias` sem substituir arquivos existentes. Atualizações não substituem a memória instalada.

## Modelo auxiliar Ollama

O modelo não é baixado por padrão. Se o Ollama já estiver instalado, abra um PowerShell na pasta do programa e execute:

```powershell
.\Instalar_SYLPF.bat -BaixarModeloOllama -ModeloOllama qwen2.5:7b
```

O Qwen2.5 7B ocupa cerca de 4,7 GB. Para uma variante menor, use `qwen2.5:0.5b`. Consulte os tamanhos atuais no [catálogo oficial do Ollama](https://ollama.com/library/qwen2.5). A Sylpf continua abrindo sem baixar o modelo, usando o modo básico.

## Arquitetura cognitiva L0–L6

`sylpf_arquitetura_cognitiva.py` implementa as camadas da especificação: entrada abstrata com estado de crença, memória multinível, núcleo de identidade auditável, afeto motivacional, modelo de mundo preditivo, planejamento deliberativo, normas como custo, seleção de ação rastreável e meta-cognição. O ciclo roda a cada mensagem via `interact.py` e pode ser desligado em `sylpf_config.json` (`arquitetura_cognitiva.habilitada`). Para verificar a cobertura dos princípios, execute `python inspecionar_principios.py` na pasta do programa.

## Rede neural e intenções

`neural.py` fornece a rede residual da classificação de intenções. Ela é usada pelo núcleo quando PyTorch está instalado; sem PyTorch, a aplicação continua abrindo e informa que a rede está indisponível. Exemplos de intenção ensinados explicitamente são mantidos na memória protegida e usados em treinamento com replay para reduzir o esquecimento de rótulos anteriores. Pesos antigos do classificador são carregados pela camada compatível.

## Abrir ou parar

O atalho inicia a API local e abre a interface no navegador. O servidor escuta somente em `127.0.0.1:8000`. Para pará-lo, encerre o processo **pythonw.exe** iniciado pela Sylpf no Gerenciador de Tarefas.

Para consultar dependências e o estado de permissão do microfone no macOS sem abrir o microfone nem solicitar permissão, execute `python sylph.py doctor`. No Windows instalado, use `sylph.bat doctor`. Em macOS, o diagnóstico consulta o estado do TCC via Swift; se a permissão ainda não foi solicitada, ele informa `not_determined` e não exibe o pedido de acesso.

## Desinstalar

Use **Desinstalar SYLPF** no menu Iniciar ou execute `Desinstalar_SYLPF.bat`. O desinstalador remove `D:\SYLPF\Programa` e os atalhos que apontam para ela. Os dados em `D:\SYLPF\dados` são mantidos. Para apagá-los também, execute `Desinstalar_SYLPF.bat -RemoverMemoria` e confirme a remoção quando solicitado.

## Segurança e DefCom

No Windows, os arquivos de memória, aprendizado, preferências e conhecimento são protegidos em repouso pelo DPAPI da conta atual. Arquivos JSON legados são migrados para esse formato ao iniciar o núcleo; backups também ficam protegidos. Fora do Windows, a proteção DPAPI não está disponível.

A seção Segurança/DefCom informa o estado da criptografia, detecta distros WSL/Kali e ferramentas defensivas disponíveis. A verificação Nmap é opcional, exige Nmap no `PATH` e está fixa em `127.0.0.1`, portas 8000 e 11434. Lynis, ClamAV e Fail2ban são apenas detectados; a Sylpf não os executa automaticamente nem instala ferramentas do Kali.

## Resposta por voz

A interface web lê as respostas automaticamente usando somente vozes locais de síntese de fala do navegador. É possível escolher uma voz em português, desligar a leitura automática ou repetir a última resposta. O áudio é produzido no navegador e não é enviado à API da Sylpf.

## Atualizar

Execute `Instalar_SYLPF.bat` novamente a partir da nova pasta do programa. Os arquivos de memória instalados em `D:\SYLPF\dados` são preservados.

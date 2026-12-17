# Bibliotecas de mídia da SYLPF

Estas bibliotecas são implementações originais em C# para Windows x64/.NET 10.
Elas não reutilizam nem renomeiam os binários do Cici.

## Componentes

- `Sylpf.Audio.dll`: os **ouvidos** da SYLPF; gravação WAV iniciada explicitamente.
- `Sylpf.Video.dll`: os **olhos** da SYLPF; captura de uma foto solicitada explicitamente.
- `Sylpf.Vision.dll`: leitura de dimensões, redimensionamento e conversão para tons de cinza.
- `Sylpf.Effects.dll`: ajustes básicos de brilho/contraste e desfoque.
- `Sensorial.cs`: fachada unificada para visão, áudio, fala e atuadores seriais.

A memória continua sendo gerenciada pelo motor Python existente. Os efeitos
AmazingFeature são apenas inventariados pelo código atual; não são executados
por estas bibliotecas.

## Compilação

Instale o SDK do .NET 10 e execute:

```bat
native\build_media.bat
```

O script compila os projetos e reúne as DLLs gerenciadas em `native\dist` e os
binários nativos do OpenCV em `native\dist\runtimes\win-x64\native`.

## Integração Python

Instale a ponte opcional `pythonnet` no mesmo ambiente Python usado para iniciar o SYLPF:

```powershell
python -m pip install -r requirements-sylpf-media.txt
```

Use `SylpfNativeMedia` de `sylpf_native.py` para carregar as bibliotecas. A
captura só começa quando um método de microfone ou webcam é chamado. Na API
local, consulte `GET /api/senses`. Use `POST /api/senses/audio/start` e
`POST /api/senses/audio/stop` para gravação contínua, ou
`POST /api/senses/audio/utterance` para parar após silêncio (máximo de 30 s).
Para visão, use `POST /api/senses/vision/capture` para uma foto ou
`POST /api/senses/vision/sequence` com `duracao_segundos` (0,1–30) e `fps`
(1–10) para uma sequência limitada. As falas nativas são solicitadas em
`POST /api/senses/speech/speak` com o campo `texto`. Os arquivos ficam
localmente em `dados/capturas`.

O ditado do navegador reconhece fala localmente e envia apenas o texto à
conversa. `MicrophoneRecorder` grava áudio, mas não faz transcrição. A webcam
captura pixels e a biblioteca Vision fornece metadados e efeitos; ainda não há
reconhecimento de objetos conectado à conversa.

O controlador serial de movimento do arquivo está disponível como componente
de baixo nível, mas não é configurado nem acionado pela API da SYLPF. Nenhum
movimento ocorre na inicialização.

`ProcessSpeech` só informa disponibilidade quando encontra `say` no macOS,
`espeak-ng`/`espeak` no Linux ou PowerShell no Windows. Em imagens Linux, instale
um desses engines na própria imagem; este repositório não contém Dockerfile.
`SerialMotionController` reabre a porta e tenta o envio até três vezes quando
detecta falha de conexão. `ImageEffects.ApplyPipelineInPlace` oferece uma opção
de menor alocação para filtros que aceitem modificar o `Mat` recebido; o ganho
depende dos filtros e do hardware e precisa ser medido no equipamento-alvo.

As gravações e fotos ficam em `dados/capturas` no computador. Esses arquivos de
mídia não usam a proteção DPAPI aplicada aos arquivos JSON da memória; revise e
apague as capturas quando não precisar mais delas. A SYLPF não as envia ao
modelo de conversa.

Exemplo de integração:

```python
from sylpf_native import SylpfNativeMedia

media = SylpfNativeMedia()
media.iniciar_gravacao("dados/capturas/microfone.wav")
# Depois de capturar o áudio:
arquivo = media.parar_gravacao()
```

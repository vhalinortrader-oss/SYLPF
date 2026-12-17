# Relatório de inspeção — SYLPF (versão não identificada)

**Commit:** indisponível (esta pasta não contém repositório Git)  
**SO disponível:** Windows 11  
**Python:** 3.14.6  
**SDK .NET:** não instalado  
**Hardware de câmera, microfone e atuador:** não informado/não validado

## Resumo verificável

| Verificação | Resultado |
|---|---:|
| Testes Python existentes | 11/11 passaram após correções |
| Compilação Python dos módulos alterados | OK |
| Compilação dos projetos .NET | não executada: SDK ausente |
| Teste Docker/Linux | não executado: não há Dockerfile neste checkout |
| Teste macOS/TCC | não executado: ambiente Windows |
| Teste serial/câmera/microfone físicos | não executado: hardware não disponível |
| Medição de pipeline 1080p | não executada: SDK, amostra e equipamento do benchmark ausentes |

## Falhas fornecidas e estado

| Seção | Correção aplicada | Estado da validação |
|---|---|---|
| §4 `ProcessSpeech` Linux | Detecta `espeak-ng` ou `espeak`, informa indisponibilidade e usa argumentos sem shell. | Código corrigido; a instalação do engine na imagem não foi feita porque não há Dockerfile. Build Linux também não é suportado pelos projetos nativos atuais (`net10.0-windows`). |
| §10 `ApplyPipeline` 1080p × 6 | Adicionada `ApplyPipelineInPlace` para filtros compatíveis, evitando Mats intermediários. | Meta de 200 ms permanece não verificada; não há medição representativa neste ambiente. |
| §12 reconexão serial | A porta pode ser reaberta; envio tem até três tentativas com espera progressiva. | Código corrigido; requer teste com atuador/porta desconectada e reconectada. |
| §15 `sylph doctor` no macOS | Criado `python sylph.py doctor`; no macOS consulta o estado TCC por Swift sem abrir o microfone nem pedir permissão. | Implementação adicionada; requer execução no macOS para validar o resultado real do TCC. |

## Outras falhas identificadas durante a suíte

- Implementado `_gerar_modelo_openai`, coberto pelos três testes existentes de chave, chamada e resposta vazia.
- Ajustado `/api/teach` para continuar compatível com motores que não aceitam o argumento opcional `intencao`.
- Resultado final: `python -m pytest -q` — **11 passed**.

## Decisão

**Validação de lançamento pendente.** As correções de código foram aplicadas e a suíte Python passou. Não é possível declarar o bloqueio de inspeção encerrado sem compilar os projetos .NET e executar as verificações Linux/Docker, macOS/TCC, benchmark 1080p e reconexão serial no hardware-alvo.

O quadro completo de seções 0–18 fornecido pelo solicitante não foi reproduzido como aprovado: os totais e “OK” do texto original não foram auditados com evidência neste ambiente.

"""Runner para o Blender: embute criar_elfas_estilizadas.py como bloco de
texto no .blend aberto, executa o script e salva o arquivo."""

import bpy
from pathlib import Path

PASTA = Path(__file__).resolve().parent
NOME_SCRIPT = "criar_elfas_estilizadas.py"
CAMINHO_SCRIPT = PASTA / NOME_SCRIPT

fonte = CAMINHO_SCRIPT.read_text(encoding="utf-8")

texto = bpy.data.texts.get(NOME_SCRIPT)
if texto is None:
    texto = bpy.data.texts.new(NOME_SCRIPT)
else:
    texto.clear()
texto.write(fonte)

try:
    exec(compile(fonte, str(CAMINHO_SCRIPT), "exec"),
         {"__name__": "__main__", "__file__": str(CAMINHO_SCRIPT)})
except Exception as erro:
    print("ERRO AO EXECUTAR SCRIPT:", repr(erro))
    raise
finally:
    bpy.ops.wm.save_mainfile()
    print("CENARIO SALVO NO .BLEND")

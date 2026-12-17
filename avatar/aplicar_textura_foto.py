"""Aplica avatar/avatar.jpeg.jpeg como textura nos materiais de pele do modelo."""

import bpy
from pathlib import Path

PASTA = Path(__file__).resolve().parent
FOTO = PASTA / "avatar.jpeg.jpeg"

if not FOTO.exists():
    raise FileNotFoundError(f"Foto não encontrada: {FOTO}")

imagem = bpy.data.images.load(str(FOTO), check_existing=True)
imagem.pack()

materiais = [m for m in bpy.data.materials if m.name.startswith("PeleElfa")]
if not materiais:
    raise RuntimeError("Nenhum material 'PeleElfa*' encontrado na cena.")

for mat in materiais:
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        continue
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.name = "FotoAvatar"
    tex.image = imagem
    tex.interpolation = "Cubic"
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Generated"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    print("Textura aplicada em:", mat.name)

bpy.ops.wm.save_mainfile()
print("TEXTURA SALVA NO .BLEND")

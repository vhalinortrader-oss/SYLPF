"""Edita o modelo do Untitled.blend com base na paleta de avatar.jpeg.jpeg:
- cabelo azul -> castanho (cor dominante da foto)
- adiciona olhos azuis com leve emissao na face de cada elfa
- adiciona torso/bege (cor dominante clara da foto) sobre as esferas de pele
"""

import bpy
from mathutils import Vector


def cor(rgb):
    return (*[c / 255.0 for c in rgb], 1.0)


# ---------- 1. RECOLORIR CABELO ----------
for mat in bpy.data.materials:
    if not mat.name.startswith("CabeloAzul") or mat.node_tree is None:
        continue
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        continue
    bsdf.inputs["Base Color"].default_value = cor((128, 64, 32))
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Sheen Weight"].default_value = 0.15
    print("Cabelo ajustado:", mat.name)


# ---------- 2. MATERIAIS NOVOS ----------
def novo_material(nome, rgb, roughness=0.6, emissao=None, forca_emissao=0.0):
    mat = bpy.data.materials.new(name=nome)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = cor(rgb)
    bsdf.inputs["Roughness"].default_value = roughness
    if emissao is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = cor(emissao)
        bsdf.inputs["Emission Strength"].default_value = forca_emissao
    return mat


mat_olho = novo_material("OlhoAzulNeon", (123, 233, 255), 0.25,
                         emissao=(123, 233, 255), forca_emissao=2.0)
mat_tecido = novo_material("TecidoBege", (224, 224, 192), 0.85)
mat_cinto = novo_material("CintoAzul", (64, 128, 192), 0.6)


def aplicar(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()


def esfera(nome, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=loc)
    obj = bpy.context.active_object
    obj.name = nome
    obj.scale = scale
    aplicar(obj, mat)
    return obj


# ---------- 3. EDITAR CADA ELFA ----------
# Mesmas posicoes/rotacoes do criar_elfas_estilizadas.py
ELFAS = [(-1.8, 0.0), (1.8, 3.141592653589793)]

for indice, (pos_x, rot) in enumerate(ELFAS, start=1):
    # direcao da face: rotacao 0 -> frente em -Y ; rotacao pi -> frente em +Y
    frente = -1.0 if abs(rot) < 0.01 else 1.0

    # olhos azuis levemente protuberantes
    for lado in (-1, 1):
        esfera(
            f"Olho{indice}_{'E' if lado < 0 else 'D'}",
            (pos_x + lado * 0.17, frente * 0.40, 2.38),
            (0.09, 0.06, 0.09),
            mat_olho,
        )

    # torso de tecido bege cobrindo a esfera de pele
    esfera(
        f"Tecido{indice}",
        (pos_x, 0, 1.15),
        (0.58, 0.40, 0.72),
        mat_tecido,
    )
    # faixa azul na cintura (detalhe da paleta da foto)
    esfera(
        f"Cinto{indice}",
        (pos_x, 0, 0.78),
        (0.60, 0.42, 0.14),
        mat_cinto,
    )

bpy.ops.wm.save_mainfile()
print("MODELO EDITADO E SALVO NO .BLEND")

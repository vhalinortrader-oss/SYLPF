import bpy
import os
import math
from mathutils import Vector

# --------------------------
# 1. LIMPAR CENÁRIO E CONFIGURAR RENDER
# --------------------------
for _obj in list(bpy.data.objects):
    bpy.data.objects.remove(_obj, do_unlink=True)

# Mudar para Cycles (Render realista)
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 128
bpy.context.scene.cycles.use_denoising = True

# ==============================================
# FUNÇÃO PARA CRIAR A ELFA ESTILIZADA
# ==============================================
def criar_elfa(pos_x, rotacao):
    # --- PELE (Material com SSS - Subsurface Scattering) ---
    mat_pele = bpy.data.materials.new(name="PeleElfa")
    mat_pele.use_nodes = True
    bsdf_pele = mat_pele.node_tree.nodes["Principled BSDF"]
    bsdf_pele.inputs['Base Color'].default_value = (0.9, 0.75, 0.65, 1) # Tom de pele
    bsdf_pele.inputs['Roughness'].default_value = 0.5
    # O "pulo do gato" para realismo em formas básicas: SSS
    bsdf_pele.inputs['Subsurface Weight'].default_value = 0.15 
    bsdf_pele.inputs['Subsurface Radius'].default_value = (1.0, 0.2, 0.1)

    # --- CABELO (Material brilhante) ---
    mat_cabelo = bpy.data.materials.new(name="CabeloAzul")
    mat_cabelo.use_nodes = True
    bsdf_cabelo = mat_cabelo.node_tree.nodes["Principled BSDF"]
    bsdf_cabelo.inputs['Base Color'].default_value = (0.05, 0.2, 0.6, 1)
    bsdf_cabelo.inputs['Roughness'].default_value = 0.2
    bsdf_cabelo.inputs['Sheen Weight'].default_value = 0.5 # Brilho sedoso

    # Função auxiliar para aplicar material e suavizar
    def aplicar_mat_e_suavizar(obj, material):
        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()

    # Tronco
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(pos_x, 0, 1.2))
    corpo = bpy.context.active_object
    corpo.scale = (0.5, 0.35, 0.65)
    corpo.rotation_euler = (0, rotacao, 0)
    aplicar_mat_e_suavizar(corpo, mat_pele)

    # Cabeça
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(pos_x, 0, 2.3))
    cabeca = bpy.context.active_object
    cabeca.rotation_euler = (0, rotacao, 0)
    aplicar_mat_e_suavizar(cabeca, mat_pele)

    # Orelhas
    for lado in [-1, 1]:
        bpy.ops.mesh.primitive_cone_add(radius1=0.12, radius2=0.02, depth=0.4, location=(pos_x + (lado * 0.45), 0, 2.4))
        orelha = bpy.context.active_object
        orelha.rotation_euler = (0, lado * 0.3, lado * -0.5)
        aplicar_mat_e_suavizar(orelha, mat_pele)

    # Braços (Usando esferas alongadas para compatibilidade com Blender 4.x)
    for lado in [-1, 1]:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(pos_x + (lado * 0.75), 0, 1.3))
        braco = bpy.context.active_object
        braco.scale = (1, 1, 4.5) # Alonga a esfera para virar um braço
        braco.rotation_euler = (0, 0, lado * 0.25)
        aplicar_mat_e_suavizar(braco, mat_pele)

    # Pernas
    for lado in [-1, 1]:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=(pos_x + (lado * 0.22), 0, 0))
        perna = bpy.context.active_object
        perna.scale = (1, 1, 4.5)
        aplicar_mat_e_suavizar(perna, mat_pele)

    # Cabelo
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(pos_x, 0.15, 2.25))
    cabelo = bpy.context.active_object
    cabelo.scale = (1.05, 1.2, 1.1)
    aplicar_mat_e_suavizar(cabelo, mat_cabelo)

# ==============================================
# 2. CRIAR AS FIGURAS
# ==============================================
criar_elfa(-1.8, 0)      
criar_elfa(1.8, math.pi) # 180 graus em radianos

# ==============================================
# 3. CRIAR CHÃO COM MATERIAL REALISTA
# ==============================================
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -0.5))
areia = bpy.context.active_object
mat_areia = bpy.data.materials.new(name="AreiaRealista")
mat_areia.use_nodes = True
bsdf_areia = mat_areia.node_tree.nodes["Principled BSDF"]
bsdf_areia.inputs['Base Color'].default_value = (0.85, 0.78, 0.62, 1)
bsdf_areia.inputs['Roughness'].default_value = 0.85 # Areia é fosca
areia.data.materials.append(mat_areia)
bpy.context.view_layer.objects.active = areia
bpy.ops.object.shade_smooth()

# ==============================================
# 4. ILUMINAÇÃO DE ESTÚDIO (3 PONTOS)
# ==============================================
# Luz Principal (Key Light)
bpy.ops.object.light_add(type='AREA', radius=3, location=(3, -3, 4))
luz_principal = bpy.context.active_object
luz_principal.data.energy = 150
luz_principal.data.color = (1, 0.95, 0.9) # Levemente quente
luz_principal.rotation_euler = (math.radians(45), 0, math.radians(45))

# Luz de Preenchimento (Fill Light)
bpy.ops.object.light_add(type='AREA', radius=2, location=(-3, -2, 2))
luz_preenchimento = bpy.context.active_object
luz_preenchimento.data.energy = 40
luz_preenchimento.data.color = (0.8, 0.9, 1.0) # Levemente fria/azulada

# Luz de Contorno (Rim Light / Backlight)
bpy.ops.object.light_add(type='AREA', radius=2, location=(0, 4, 3))
luz_contorno = bpy.context.active_object
luz_contorno.data.energy = 100
luz_contorno.rotation_euler = (math.radians(-45), 0, 0)

# ==============================================
# 5. CÂMERA PROFISSIONAL
# ==============================================
bpy.ops.object.camera_add(location=(0, -6, 2.5))
camera = bpy.context.active_object
camera.data.lens = 50 # Lente 50mm (retrato clássico)
bpy.context.scene.camera = camera

# Apontar a câmera para o centro das elfas
direction = Vector((0, 0, 1.5)) - camera.location
rot_quat = direction.to_track_quat('-Z', 'Y')
camera.rotation_euler = rot_quat.to_euler()

# ==============================================
# 6. EXPORTAR
# ==============================================
caminho_saida = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "animacoes",
    "Sylpf_Estilizado.glb",
)
os.makedirs(os.path.dirname(caminho_saida), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=caminho_saida,
    export_format='GLB',
    use_selection=False
)

print(f"✅ Arquivo salvo: {caminho_saida}")
print("✨ Renderização de alta qualidade concluída!")

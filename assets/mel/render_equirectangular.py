"""
Blender 5.3+ Script: Renderiza personagem Mel em Equirectangular 2:1 (2048x1024)
GPU: Cycles + CUDA (RTX 4050/4070)
Saída: assets/avatar/boca-fechada.jpg

Uso:
    blender -b -P render_equirectangular.py
"""

import bpy
import math
import os
from mathutils import Vector, Euler

# =============================================================================
# CONFIGURAÇÕES
# =============================================================================

OUTPUT_PATH = r"C:\Users\julio.correa\OneDrive - UNIQUE RUBBER TECHNOLOGIES LTDA\Documentos\Mel\assets\avatar\boca-fechada.jpg"
RENDER_WIDTH = 2048
RENDER_HEIGHT = 1024
SAMPLES = 128  # Qualidade GPU (128 = bom equilíbrio velocidade/qualidade)
USE_DENOISING = True

# Cores da personagem (baseadas no SVG mel-base.svg)
COR_PELE_BASE = (0.996, 0.973, 0.906, 1.0)      # #FFF8E7
COR_PELE_SOMBRA = (1.0, 0.894, 0.710, 1.0)       # #FFE4B5
COR_CONTORNO = (1.0, 0.843, 0.0, 1.0)            # #FFD700
COR_IRIS = (0.290, 0.565, 0.851, 1.0)            # #4A90D9
COR_PUPILA = (0.102, 0.227, 0.361, 1.0)          # #1A3A5C
COR_BRANCO_OLHO = (1.0, 1.0, 1.0, 1.0)
COR_SOBRA = (0.2, 0.2, 0.2, 1.0)                 # #333

# =============================================================================
# FUNÇÕES AUXILIARES
# =============================================================================

def limpar_cena():
    """Remove tudo da cena padrão."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # Limpar dados órfãos
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)
    for block in bpy.data.images:
        if block.users == 0:
            bpy.data.images.remove(block)


def configurar_gpu_cycles():
    """Configura Cycles para usar GPU CUDA."""
    prefs = bpy.context.preferences
    cycles_prefs = prefs.addons['cycles'].preferences
    cycles_prefs.compute_device_type = 'CUDA'

    # Ativar todos os dispositivos CUDA
    cycles_prefs.get_devices()
    for device in cycles_prefs.devices:
        if device.type == 'CUDA':
            device.use = True
            print(f"GPU ativada: {device.name}")

    # Configurar cena
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = USE_DENOISING
    scene.cycles.denoiser = 'OPTIX'  # RTX denoising
    scene.cycles.preview_samples = 32


def criar_material(nome, cor_base, cor_sombra=None, roughness=0.3, metallic=0.0, emission=None):
    """Cria material PBR estilizado."""
    mat = bpy.data.materials.new(name=nome)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (400, 0)

    # Principled BSDF
    principled = nodes.new('ShaderNodeBsdfPrincipled')
    principled.location = (0, 0)
    principled.inputs['Base Color'].default_value = cor_base
    principled.inputs['Roughness'].default_value = roughness
    principled.inputs['Metallic'].default_value = metallic
    # Blender 5.3: Specular removido do Principled BSDF
    try:
        principled.inputs['Specular'].default_value = 0.1
    except KeyError:
        pass

    if emission:
        principled.inputs['Emission Color'].default_value = emission
        principled.inputs['Emission Strength'].default_value = 0.5

    links.new(principled.outputs['BSDF'], output.inputs['Surface'])

    return mat


def criar_material_contorno():
    """Material dourado para contornos."""
    return criar_material("Mat_Contorno", COR_CONTORNO, roughness=0.1, metallic=0.8)


def criar_material_pele():
    """Material da pele com gradiente sutil."""
    mat = bpy.data.materials.new(name="Mat_Pele")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (500, 0)

    principled = nodes.new('ShaderNodeBsdfPrincipled')
    principled.location = (0, 0)
    principled.inputs['Base Color'].default_value = COR_PELE_BASE
    principled.inputs['Roughness'].default_value = 0.4
    principled.inputs['Metallic'].default_value = 0.0
    principled.inputs['Subsurface Weight'].default_value = 0.15
    principled.inputs['Subsurface Radius'].default_value = (1.2, 0.8, 0.6)
    # Blender 5.3: Subsurface Color pode ser 'Subsurface Color' ou não existir
    try:
        principled.inputs['Subsurface Color'].default_value = COR_PELE_SOMBRA
    except KeyError:
        pass  # Ignorar se não existir nesta versão

    # Gradient based on Z
    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-400, 200)

    separate = nodes.new('ShaderNodeSeparateXYZ')
    separate.location = (-200, 200)

    map_range = nodes.new('ShaderNodeMapRange')
    map_range.location = (0, 200)
    map_range.inputs['From Min'].default_value = -1.5
    map_range.inputs['From Max'].default_value = 1.5
    map_range.inputs['To Min'].default_value = 0.0
    map_range.inputs['To Max'].default_value = 1.0

    mix_color = nodes.new('ShaderNodeMix')
    mix_color.location = (200, 0)
    mix_color.data_type = 'RGBA'
    mix_color.inputs[6].default_value = COR_PELE_BASE      # Color1
    mix_color.inputs[7].default_value = COR_PELE_SOMBRA    # Color2

    links.new(tex_coord.outputs['Object'], separate.inputs['Vector'])
    links.new(separate.outputs['Z'], map_range.inputs['Value'])
    links.new(map_range.outputs['Result'], mix_color.inputs['Factor'])
    links.new(mix_color.outputs['Result'], principled.inputs['Base Color'])

    links.new(principled.outputs['BSDF'], output.inputs['Surface'])

    return mat


def criar_material_olho():
    """Material do olho (branco + íris + pupila via geometry)."""
    return criar_material("Mat_Olho_Branco", COR_BRANCO_OLHO, roughness=0.05)


def criar_material_iris():
    return criar_material("Mat_Iris", COR_IRIS, roughness=0.1)


def criar_material_pupila():
    return criar_material("Mat_Pupila", COR_PUPILA, roughness=0.0)


def criar_material_sombra():
    return criar_material("Mat_Sombra", COR_SOBRA, roughness=0.5)


def criar_material_brilho():
    return criar_material("Mat_Brilho", (1, 1, 1, 1), roughness=0.0, emission=(1, 1, 1, 1))


# =============================================================================
# MODELAGEM DA PERSONAGEM
# =============================================================================

def criar_cabeca():
    """Cria cabeça elíptica estilo anime."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=64, ring_count=32)
    head = bpy.context.active_object
    head.name = "Cabeca"
    head.scale = (1.1, 1.0, 1.0)  # Ligeiramente mais larga
    head.location = (0, 0, 1.8)
    bpy.ops.object.shade_smooth()
    return head


def criar_corpo():
    """Cria corpo elíptico."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=48, ring_count=24)
    body = bpy.context.active_object
    body.name = "Corpo"
    body.scale = (1.4, 1.4, 1.0)  # Mais largo que alto
    body.location = (0, 0, 0.2)
    bpy.ops.object.shade_smooth()
    return body


def criar_orelha(lado='esq'):
    """Cria orelha elíptica."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=24, ring_count=16)
    ear = bpy.context.active_object
    ear.name = f"Orelha_{lado}"
    ear.scale = (0.25, 0.35, 0.25)
    x = -1.15 if lado == 'esq' else 1.15
    ear.location = (x, -0.2, 1.9)
    ear.rotation_euler = (0, math.radians(-20 if lado == 'esq' else 20), 0)
    bpy.ops.object.shade_smooth()
    return ear


def criar_olho(lado='esq'):
    """Cria olho completo: branco + íris + pupila + brilhos."""
    x = -0.45 if lado == 'esq' else 0.45
    y = -0.92
    z = 1.7

    parts = []

    # Branco do olho
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16)
    white = bpy.context.active_object
    white.name = f"Olho_Branco_{lado}"
    white.scale = (0.35, 0.4, 0.3)
    white.location = (x, y, z)
    parts.append(white)

    # Íris
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16)
    iris = bpy.context.active_object
    iris.name = f"Iris_{lado}"
    iris.scale = (0.18, 0.22, 0.18)
    iris.location = (x, y - 0.02, z + 0.02)
    parts.append(iris)

    # Pupila
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=8)
    pupil = bpy.context.active_object
    pupil.name = f"Pupila_{lado}"
    pupil.scale = (0.08, 0.1, 0.08)
    pupil.location = (x, y - 0.02, z + 0.06)
    parts.append(pupil)

    # Brilhos (pequenas esferas)
    for i, (bx, by, bz, scale) in enumerate([
        (x - 0.07, y - 0.07, z + 0.07, 0.05),
        (x + 0.05, y + 0.08, z + 0.05, 0.03),
    ]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=12, ring_count=8)
        highlight = bpy.context.active_object
        highlight.name = f"Brilho_{lado}_{i}"
        highlight.scale = (scale, scale, scale)
        highlight.location = (bx, by, bz)
        parts.append(highlight)

    return parts


def criar_sobrancelha(lado='esq'):
    """Cria sobrancelha como curva bezier."""
    x = -0.45 if lado == 'esq' else 0.45

    curve_data = bpy.data.curves.new(name=f"Sobrancelha_{lado}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.resolution_u = 12
    curve_data.bevel_depth = 0.025
    curve_data.bevel_resolution = 4

    # Spline
    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)  # 3 pontos

    if lado == 'esq':
        pts = [
            (-0.75, 0.0, 0.0),   # Inicio
            (-0.45, 0.15, 0.0),  # Meio (arco)
            (-0.15, 0.0, 0.0),   # Fim
        ]
    else:
        pts = [
            (0.15, 0.0, 0.0),
            (0.45, 0.15, 0.0),
            (0.75, 0.0, 0.0),
        ]

    for i, (px, py, pz) in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = (x + px, -0.95 + py, 1.7 + pz)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    obj = bpy.data.objects.new(f"Sobrancelha_{lado}", curve_data)
    bpy.context.collection.objects.link(obj)
    return obj


def criar_boca():
    """Cria boca como curva bezier."""
    curve_data = bpy.data.curves.new(name="Boca", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.resolution_u = 12
    curve_data.bevel_depth = 0.02
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)

    pts = [
        (-0.5, 0.0, 0.0),
        (0.0, -0.3, 0.0),
        (0.5, 0.0, 0.0),
    ]

    for i, (px, py, pz) in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = (px, -1.45 + py, 1.78 + pz)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    obj = bpy.data.objects.new("Boca", curve_data)
    bpy.context.collection.objects.link(obj)
    return obj


def aplicar_materiais():
    """Aplica materiais aos objetos por nome."""
    mats = {
        'Cabeca': criar_material_pele(),
        'Corpo': criar_material_pele(),
        'Orelha_esq': criar_material_pele(),
        'Orelha_dir': criar_material_pele(),
    }

    for obj_name, mat in mats.items():
        obj = bpy.data.objects.get(obj_name)
        if obj:
            if obj.data.materials:
                obj.data.materials[0] = mat
            else:
                obj.data.materials.append(mat)

    # Olhos
    for lado in ['esq', 'dir']:
        for part_name, mat_func in [
            (f"Olho_Branco_{lado}", criar_material_olho),
            (f"Iris_{lado}", criar_material_iris),
            (f"Pupila_{lado}", criar_material_pupila),
            (f"Brilho_{lado}_0", criar_material_brilho),
            (f"Brilho_{lado}_1", criar_material_brilho),
        ]:
            obj = bpy.data.objects.get(part_name)
            if obj:
                mat = mat_func()
                if obj.data.materials:
                    obj.data.materials[0] = mat
                else:
                    obj.data.materials.append(mat)

    # Sobrancelhas e boca
    for obj_name in ['Sobrancelha_esq', 'Sobrancelha_dir', 'Boca']:
        obj = bpy.data.objects.get(obj_name)
        if obj:
            mat = criar_material_sombra()
            if obj.data.materials:
                obj.data.materials[0] = mat
            else:
                obj.data.materials.append(mat)


def criar_luzes():
    """Configura iluminação three-point + HDRI sutil."""
    # Key light
    bpy.ops.object.light_add(type='SUN', location=(5, -5, 10))
    key = bpy.context.active_object
    key.name = "Key_Light"
    key.data.energy = 3.0
    key.data.color = (1.0, 0.95, 0.9)

    # Fill light
    bpy.ops.object.light_add(type='AREA', location=(-4, -3, 4))
    fill = bpy.context.active_object
    fill.name = "Fill_Light"
    fill.data.energy = 50
    fill.data.color = (0.9, 0.95, 1.0)
    fill.data.size = 3

    # Rim light
    bpy.ops.object.light_add(type='SPOT', location=(0, 6, 5))
    rim = bpy.context.active_object
    rim.name = "Rim_Light"
    rim.data.energy = 200
    rim.data.color = (1.0, 1.0, 0.95)
    rim.rotation_euler = (math.radians(-60), 0, 0)

    # Ambient world
    world = bpy.data.worlds['World']
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (0.1, 0.1, 0.12, 1)
    bg.inputs[1].default_value = 0.3


def configurar_camera_equirectangular():
    """Configura câmera panorâmica equirectangular."""
    # Remover câmera padrão se existir
    if 'Camera' in bpy.data.objects:
        bpy.data.objects['Camera'].select_set(True)
        bpy.ops.object.delete()

    # Nova câmera
    cam_data = bpy.data.cameras.new(name="Cam_Equirectangular")
    cam_data.type = 'PANO'
    cam_data.panorama_type = 'EQUIRECTANGULAR'  # Blender 5.3: propriedade direta
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100

    cam_obj = bpy.data.objects.new("Cam_Equirectangular", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Posicionar no centro da personagem
    cam_obj.location = (0, -3.5, 1.6)
    cam_obj.rotation_euler = (math.radians(90), 0, 0)  # Olhar para frente

    bpy.context.scene.camera = cam_obj
    return cam_obj


def configurar_render():
    """Configura saída de render."""
    scene = bpy.context.scene
    scene.render.resolution_x = RENDER_WIDTH
    scene.render.resolution_y = RENDER_HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True  # Fundo transparente
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 95
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = OUTPUT_PATH

    # Color management
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def main():
    print("=" * 60)
    print("RENDER EQUIRETANGULAR - PERSONAGEM MEL")
    print("=" * 60)

    limpar_cena()
    print("✓ Cena limpa")

    configurar_gpu_cycles()
    print("✓ GPU Cycles configurada (CUDA + OptiX)")

    # Criar personagem
    criar_cabeca()
    criar_corpo()
    criar_orelha('esq')
    criar_orelha('dir')
    criar_olho('esq')
    criar_olho('dir')
    criar_sobrancelha('esq')
    criar_sobrancelha('dir')
    criar_boca()
    print("✓ Personagem modelada")

    aplicar_materiais()
    print("✓ Materiais aplicados")

    criar_luzes()
    print("✓ Luzes criadas")

    configurar_camera_equirectangular()
    print("✓ Câmera equirectangular configurada")

    configurar_render()
    print("✓ Render configurado: {}x{}".format(RENDER_WIDTH, RENDER_HEIGHT))

    # Render!
    print("\n>>> INICIANDO RENDER GPU <<<")
    bpy.ops.render.render(write_still=True)
    print(f"\n✓ Render salvo em: {OUTPUT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
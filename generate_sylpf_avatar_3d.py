"""Generate the SYLPF fairy GLB model and its animated GUI preview."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.colors import to_rgba
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image


BASE_DIR = Path(__file__).resolve().parent
AVATAR_DIR = BASE_DIR / "avatar" / "animacoes"
GLB_PATH = AVATAR_DIR / "sylpf_avatar_3d.glb"
GIF_PATH = AVATAR_DIR / "sylpf_avatar_3d.gif"
FRAME_COUNT = 24

skin = [238, 196, 190, 255]
silver = [205, 218, 244, 255]
blue = [70, 155, 235, 255]
cyan = [80, 230, 245, 255]
violet = [160, 125, 240, 255]
dark = [35, 55, 105, 255]
pearl = [245, 250, 255, 255]

scene = trimesh.Scene()


def material_mesh(mesh, color, name):
    mesh.visual.face_colors = color
    scene.add_geometry(mesh, node_name=name, geom_name=name)


def ellipsoid(name, pos, scale, color, subdivisions=2):
    mesh = trimesh.creation.icosphere(subdivisions=subdivisions, radius=1)
    mesh.apply_scale(scale)
    mesh.apply_translation(pos)
    material_mesh(mesh, color, name)


def rod(name, point_a, point_b, radius, color, sections=12):
    point_a = np.array(point_a, dtype=float)
    point_b = np.array(point_b, dtype=float)
    vector = point_b - point_a
    length = np.linalg.norm(vector)
    if length < 1e-5:
        return
    mesh = trimesh.creation.cylinder(
        radius=radius,
        height=length,
        sections=sections,
    )
    mesh.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], vector))
    mesh.apply_translation((point_a + point_b) / 2)
    material_mesh(mesh, color, name)


def wing(name, points, color):
    vertices = np.array(points, dtype=float)
    center = vertices.mean(axis=0)
    vertices = np.vstack([vertices, center + np.array([0, -0.025, 0])])
    center_index = len(vertices) - 1
    faces = [
        [index, (index + 1) % (len(vertices) - 1), center_index]
        for index in range(len(vertices) - 1)
    ]
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    material_mesh(mesh, color, name)
    for index, point in enumerate(points):
        rod(name + "_vein_" + str(index), center, point, 0.009, cyan, 8)


def build_model():
    ellipsoid("face", (0, 0, 3.15), (0.34, 0.28, 0.43), skin, 3)
    ellipsoid("hair_cap", (0, 0.045, 3.43), (0.37, 0.31, 0.29), silver, 3)
    ellipsoid("neck", (0, 0, 2.72), (0.12, 0.13, 0.20), skin)
    ellipsoid("torso", (0, 0, 2.32), (0.34, 0.22, 0.48), skin, 3)
    ellipsoid("waist", (0, 0, 1.94), (0.22, 0.18, 0.27), skin)
    ellipsoid("hips", (0, 0, 1.72), (0.38, 0.23, 0.24), skin, 3)

    ellipsoid("crystal_bodice", (0, -0.045, 2.43), (0.36, 0.235, 0.22), blue, 3)
    ellipsoid("left_bodice_panel", (-0.15, -0.205, 2.44), (0.15, 0.055, 0.15), violet)
    ellipsoid("right_bodice_panel", (0.15, -0.205, 2.44), (0.15, 0.055, 0.15), violet)
    ellipsoid("waist_gem", (0, -0.205, 2.12), (0.055, 0.035, 0.09), cyan)

    for side, label in [(-1, "left"), (1, "right")]:
        shoulder = (side * 0.34, 0, 2.58)
        elbow = (side * 0.49, -0.01, 2.22)
        wrist = (side * 0.52, -0.02, 1.88)
        rod(label + "_upper_arm", shoulder, elbow, 0.095, skin)
        ellipsoid(label + "_elbow", elbow, (0.09, 0.09, 0.09), skin)
        rod(label + "_forearm", elbow, wrist, 0.075, skin)
        ellipsoid(label + "_hand", (side * 0.53, -0.025, 1.78), (0.09, 0.07, 0.14), skin)

    for side, label in [(-1, "left"), (1, "right")]:
        hip = (side * 0.20, 0, 1.62)
        knee = (side * 0.25, -0.005, 0.91)
        ankle = (side * 0.27, 0, 0.18)
        rod(label + "_thigh", hip, knee, 0.145, skin, 16)
        ellipsoid(label + "_knee", knee, (0.13, 0.13, 0.14), skin)
        rod(label + "_calf", knee, ankle, 0.105, skin, 16)
        ellipsoid(label + "_foot", (side * 0.27, -0.12, 0.09), (0.13, 0.27, 0.075), blue)
        rod(
            label + "_sandal_strap",
            (side * 0.27, -0.20, 0.12),
            (side * 0.27, 0.02, 0.23),
            0.018,
            pearl,
        )

    for side, label in [(-1, "left"), (1, "right")]:
        ear_points = [
            (side * 0.25, 0, 3.20),
            (side * 0.57, 0.015, 3.29),
            (side * 0.32, -0.005, 3.03),
        ]
        mesh = trimesh.Trimesh(
            vertices=ear_points,
            faces=[[0, 1, 2]],
            process=True,
        )
        material_mesh(mesh, [225, 165, 170, 255], label + "_elf_ear")

    for side, label in [(-1, "left"), (1, "right")]:
        ellipsoid(label + "_eye", (side * 0.135, -0.258, 3.20), (0.075, 0.035, 0.052), cyan, 3)
        ellipsoid(label + "_pupil", (side * 0.135, -0.291, 3.20), (0.025, 0.014, 0.036), dark, 2)
    ellipsoid("nose", (0, -0.286, 3.10), (0.035, 0.035, 0.06), skin)
    rod("mouth", (-0.045, -0.286, 3.00), (0.045, -0.286, 3.00), 0.009, [145, 65, 95, 255], 8)

    hair_locks = [
        (-0.22, 3.34, 0.12, 0.24),
        (-0.10, 3.49, 0.12, 0.20),
        (0, 3.51, 0.12, 0.20),
        (0.12, 3.46, 0.13, 0.22),
        (0.23, 3.32, 0.12, 0.23),
        (-0.18, 3.12, 0.09, 0.20),
        (0.18, 3.13, 0.09, 0.20),
    ]
    for index, (x, z, scale_x, scale_z) in enumerate(hair_locks):
        ellipsoid(
            "hair_lock_" + str(index),
            (x, -0.12, z),
            (scale_x, 0.16, scale_z),
            silver,
            2,
        )
    for side in [-1, 1]:
        rod(
            "long_hair_" + str(side),
            (side * 0.22, 0.10, 3.35),
            (side * 0.30, 0.16, 2.42),
            0.075,
            silver,
        )

    wing_designs = [
        (
            "upper",
            [
                (0.18, 0.12, 2.72),
                (0.48, 0.16, 3.12),
                (1.05, 0.18, 3.42),
                (0.82, 0.16, 2.91),
                (0.42, 0.12, 2.58),
            ],
            [125, 190, 255, 210],
        ),
        (
            "mid",
            [
                (0.30, 0.14, 2.54),
                (0.78, 0.18, 2.80),
                (1.12, 0.18, 2.82),
                (0.78, 0.15, 2.43),
                (0.42, 0.12, 2.30),
            ],
            [160, 135, 250, 205],
        ),
        (
            "lower",
            [
                (0.25, 0.14, 2.28),
                (0.70, 0.18, 2.35),
                (1.02, 0.18, 2.08),
                (0.68, 0.15, 1.92),
                (0.35, 0.12, 2.02),
            ],
            [100, 205, 245, 200],
        ),
        (
            "tail",
            [
                (0.20, 0.16, 1.98),
                (0.48, 0.20, 1.76),
                (0.82, 0.20, 1.22),
                (0.55, 0.16, 1.47),
                (0.30, 0.13, 1.70),
            ],
            [170, 155, 245, 190],
        ),
    ]
    for side, label in [(-1, "L"), (1, "R")]:
        for wing_name, points, color in wing_designs:
            wing(
                label + "_" + wing_name + "_wing",
                [(side * x, y, z) for x, y, z in points],
                color,
            )

    for index in range(7):
        x = -0.22 + index * 0.073
        ellipsoid(
            "necklace_pearl_" + str(index),
            (x, -0.235, 2.72 - 0.04 * abs(index - 3)),
            (0.025, 0.025, 0.025),
            pearl,
            2,
        )
    for side in [-1, 1]:
        ellipsoid(
            "shoulder_jewel_" + str(side),
            (side * 0.36, -0.13, 2.57),
            (0.06, 0.05, 0.06),
            cyan,
            2,
        )
        ellipsoid(
            "thigh_jewel_" + str(side),
            (side * 0.31, -0.12, 1.28),
            (0.04, 0.035, 0.055),
            cyan,
            2,
        )

    base = trimesh.creation.cylinder(radius=0.55, height=0.045, sections=48)
    base.apply_translation((0, 0, -0.02))
    material_mesh(base, [30, 90, 150, 255], "display_base")
    return scene


def render_turntable(model_scene):
    meshes = [
        geometry
        for geometry in model_scene.geometry.values()
        if isinstance(geometry, trimesh.Trimesh)
    ]
    if not meshes:
        raise RuntimeError("O modelo 3D não contém malhas para renderizar.")
    mesh = trimesh.util.concatenate(meshes)
    colors = np.asarray(mesh.visual.face_colors, dtype=np.float32)
    normals = np.asarray(mesh.face_normals, dtype=np.float32)
    light = np.array([-0.5, -0.8, 0.7], dtype=np.float32)
    light /= np.linalg.norm(light)
    frames = []

    for index in range(FRAME_COUNT):
        angle = 2 * math.pi * index / FRAME_COUNT
        cosine = math.cos(angle)
        sine = math.sin(angle)
        rotation = np.array(
            [
                [cosine, -sine, 0],
                [sine, cosine, 0],
                [0, 0, 1],
            ],
            dtype=np.float32,
        )
        vertices = np.asarray(mesh.vertices, dtype=np.float32) @ rotation.T
        rotated_normals = normals @ rotation.T
        intensity = 0.38 + 0.62 * np.clip(rotated_normals @ light, 0, 1)
        shaded_colors = colors.copy()
        shaded_colors[:, :3] *= intensity[:, None]
        shaded_colors /= 255.0

        figure = plt.figure(figsize=(3.2, 4.3), dpi=100, facecolor="#070b17")
        axes = figure.add_subplot(111, projection="3d")
        axes.set_proj_type("ortho")
        axes.view_init(elev=8, azim=-90)
        axes.set_xlim(-1.3, 1.3)
        axes.set_ylim(-0.75, 0.75)
        axes.set_zlim(-0.12, 3.8)
        axes.set_box_aspect((2.6, 1.5, 3.92))
        axes.set_axis_off()
        axes.set_facecolor("#070b17")
        axes.add_collection3d(
            Poly3DCollection(
                vertices[mesh.faces],
                facecolors=shaded_colors,
                edgecolors="none",
                linewidths=0,
                antialiased=False,
                zsort="average",
            )
        )
        figure.subplots_adjust(left=0, right=1, bottom=0, top=1)
        figure.canvas.draw()
        image = np.asarray(figure.canvas.buffer_rgba()).copy()
        frames.append(Image.fromarray(image, mode="RGBA").convert("RGB"))
        plt.close(figure)

    frames[0].save(
        GIF_PATH,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=75,
        loop=0,
        optimize=True,
    )


def main():
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    model_scene = build_model()
    model_scene.export(GLB_PATH)
    render_turntable(model_scene)
    print("GLB:", GLB_PATH.name, "{:.1f} KB".format(GLB_PATH.stat().st_size / 1024))
    print("Preview:", GIF_PATH.name, "{:.1f} KB".format(GIF_PATH.stat().st_size / 1024))


if __name__ == "__main__":
    main()

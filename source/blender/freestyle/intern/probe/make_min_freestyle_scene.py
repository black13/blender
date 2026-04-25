import math
import os
import sys

import bpy
from mathutils import Vector


def parse_output_path():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    if argv:
        return os.path.abspath(argv[0])
    return os.path.abspath("freestyle_min_cube.blend")


def look_at(obj, target):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for datablock_collection in (
        bpy.data.meshes,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.materials,
        bpy.data.curves,
        bpy.data.images,
    ):
        for datablock in list(datablock_collection):
            if datablock.users == 0:
                datablock_collection.remove(datablock)


def create_camera():
    camera_data = bpy.data.cameras.new("FS_Camera")
    camera = bpy.data.objects.new("FS_Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)

    camera.location = (6.5, -6.5, 4.75)
    look_at(camera, Vector((0.0, 0.0, 0.0)))
    camera.data.lens = 50.0
    camera.data.clip_start = 0.1
    camera.data.clip_end = 100.0
    bpy.context.scene.camera = camera
    return camera


def create_light():
    light_data = bpy.data.lights.new("FS_Sun", type="SUN")
    light = bpy.data.objects.new("FS_Sun", light_data)
    bpy.context.scene.collection.objects.link(light)
    light.location = (4.0, -2.0, 8.0)
    light.rotation_euler = (math.radians(40.0), 0.0, math.radians(35.0))
    light.data.energy = 2.5
    return light


def create_cube():
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, 0.0))
    cube = bpy.context.active_object
    cube.name = "FS_Cube"
    cube.rotation_euler = (
        math.radians(28.0),
        math.radians(0.0),
        math.radians(33.0),
    )

    material = bpy.data.materials.new("FS_Mat")
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.55
    cube.data.materials.append(material)
    return cube


def configure_render(output_blend_path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.frame_start = 1
    scene.frame_end = 1

    render_dir = os.path.join(os.path.dirname(output_blend_path), "renders")
    os.makedirs(render_dir, exist_ok=True)
    scene.render.filepath = os.path.join(render_dir, "frame_")

    world = scene.world
    if world is not None:
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            bg.inputs["Strength"].default_value = 1.0


def configure_freestyle():
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer

    scene.render.use_freestyle = True
    view_layer.use_freestyle = True

    freestyle = view_layer.freestyle_settings
    freestyle.mode = "EDITOR"
    freestyle.crease_angle = math.radians(120.0)
    freestyle.as_render_pass = False

    if len(freestyle.linesets) == 0:
        lineset = freestyle.linesets.new("FS_LineSet")
    else:
        lineset = freestyle.linesets[0]
        lineset.name = "FS_LineSet"

    freestyle.linesets.active_index = 0
    lineset.show_render = True

    lineset.select_by_visibility = True
    lineset.visibility = "VISIBLE"

    lineset.select_by_edge_types = True
    lineset.edge_type_combination = "OR"
    lineset.edge_type_negation = "INCLUSIVE"

    lineset.select_silhouette = True
    lineset.select_border = False
    lineset.select_crease = True
    lineset.select_ridge_valley = False
    lineset.select_suggestive_contour = False
    lineset.select_material_boundary = False
    lineset.select_contour = True
    lineset.select_external_contour = True
    lineset.select_edge_mark = False

    lineset.exclude_silhouette = False
    lineset.exclude_border = False
    lineset.exclude_crease = False
    lineset.exclude_ridge_valley = False
    lineset.exclude_suggestive_contour = False
    lineset.exclude_material_boundary = False
    lineset.exclude_contour = False
    lineset.exclude_external_contour = False
    lineset.exclude_edge_mark = False

    linestyle = lineset.linestyle
    linestyle.color = (0.0, 0.0, 0.0)
    linestyle.alpha = 1.0
    linestyle.thickness = 3.0
    linestyle.caps = "ROUND"
    linestyle.use_chaining = True
    linestyle.use_same_object = False
    linestyle.use_split_pattern = False
    linestyle.use_dashed_line = False


def main():
    output_path = parse_output_path()
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    reset_scene()
    create_cube()
    create_camera()
    create_light()
    configure_render(output_path)
    configure_freestyle()

    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print(f"wrote {output_path}")


if __name__ == "__main__":
    main()

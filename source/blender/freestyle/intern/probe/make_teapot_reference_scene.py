import math
import os
import sys

import bpy
from mathutils import Matrix, Vector


def parse_paths():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    import_path = None
    output_path = os.path.abspath("freestyle_teapot_reference.blend")

    if argv:
        first = os.path.abspath(argv[0])
        if first.lower().endswith(".3ds"):
            import_path = first
            if len(argv) > 1:
                output_path = os.path.abspath(argv[1])
        else:
            output_path = first

    return import_path, output_path


def look_at(obj, target):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def purge_orphans():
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


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    purge_orphans()


def import_3ds(filepath):
    module_name = "io_scene_3ds"
    if module_name not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module=module_name)

    bpy.ops.import_scene.autodesk_3ds(
        filepath=filepath,
        constrain_size=0.0,
        use_image_search=False,
        use_apply_transform=True,
        read_keyframe=False,
        use_world_matrix=False,
    )
    bpy.context.view_layer.update()


def imported_mesh_objects():
    selected_meshes = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
    if selected_meshes:
        return selected_meshes

    scene_meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    return scene_meshes


def print_mesh_summary(label, objects):
    print(f"{label}: {len(objects)} mesh object(s)")
    for obj in objects:
        print(
            "  "
            f"{obj.name}: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} "
            f"location={tuple(round(v, 4) for v in obj.location)} "
            f"rotation={tuple(round(math.degrees(v), 3) for v in obj.rotation_euler)} "
            f"scale={tuple(round(v, 4) for v in obj.scale)} "
            f"hide_viewport={obj.hide_viewport} hide_render={obj.hide_render}"
        )


def combined_world_bbox(objects):
    min_corner = None
    max_corner = None

    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            if min_corner is None:
                min_corner = world.copy()
                max_corner = world.copy()
            else:
                min_corner.x = min(min_corner.x, world.x)
                min_corner.y = min(min_corner.y, world.y)
                min_corner.z = min(min_corner.z, world.z)
                max_corner.x = max(max_corner.x, world.x)
                max_corner.y = max(max_corner.y, world.y)
                max_corner.z = max(max_corner.z, world.z)

    if min_corner is None:
        raise RuntimeError("No mesh objects found for teapot reference scene.")

    return min_corner, max_corner


def print_bbox(label, bbox_min, bbox_max):
    print(
        f"{label}: "
        f"min={tuple(round(v, 4) for v in bbox_min)} "
        f"max={tuple(round(v, 4) for v in bbox_max)}"
    )


def center_objects(objects):
    bbox_min, bbox_max = combined_world_bbox(objects)
    center = (bbox_min + bbox_max) * 0.5
    for obj in objects:
        obj.location -= center
    return combined_world_bbox(objects)


def scale_objects(objects, target_extent=4.0):
    bbox_min, bbox_max = combined_world_bbox(objects)
    extent = bbox_max - bbox_min
    max_extent = max(extent.x, extent.y, extent.z)
    if max_extent <= 1.0e-8:
        return combined_world_bbox(objects)

    scale = target_extent / max_extent
    for obj in objects:
        obj.scale *= scale

    bpy.context.view_layer.update()
    return combined_world_bbox(objects)


def ensure_material(objects):
    material = bpy.data.materials.get("FS_Teapot_Mat")
    if material is None:
        material = bpy.data.materials.new("FS_Teapot_Mat")
        material.use_nodes = True
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.6

    for obj in objects:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(material)


def shade_smooth(objects):
    for obj in objects:
        if obj.type != "MESH":
            continue
        for polygon in obj.data.polygons:
            polygon.use_smooth = True


def ensure_visible(objects):
    for obj in objects:
        obj.hide_viewport = False
        obj.hide_render = False
        if hasattr(obj, "hide_set"):
            obj.hide_set(False)
        obj.select_set(True)

    if objects:
        bpy.context.view_layer.objects.active = objects[0]


def set_origin_to_geometry(objects):
    if not objects:
        return
    bpy.ops.object.select_all(action="DESELECT")
    ensure_visible(objects)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    bpy.context.view_layer.update()


def canonicalize_orientation(objects):
    if not objects:
        return

    rot = Matrix.Rotation(-math.pi / 2.0, 4, "X")
    for obj in objects:
        if obj.type != "MESH":
            continue
        obj.data.transform(rot)
        obj.rotation_euler = (0.0, 0.0, 0.0)

    bpy.context.view_layer.update()


def remove_non_mesh_objects():
    for obj in list(bpy.context.scene.objects):
        if obj.type not in {"MESH"}:
            bpy.data.objects.remove(obj, do_unlink=True)


def create_camera(target, bbox_min, bbox_max):
    camera_data = bpy.data.cameras.new("FS_Teapot_Camera")
    camera = bpy.data.objects.new("FS_Teapot_Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)

    extent = bbox_max - bbox_min
    radius = max(extent.x, extent.y, extent.z)
    if radius <= 1.0e-8:
        radius = 4.0

    # Favor a broad side view so the teapot silhouette reads clearly.
    camera.location = Vector((0.0, -radius * 3.2, radius * 0.55))
    look_at(camera, target + Vector((0.0, 0.0, radius * 0.08)))
    camera.data.lens = 70.0
    camera.data.clip_start = 0.01
    camera.data.clip_end = radius * 20.0
    bpy.context.scene.camera = camera
    print(
        "camera: "
        f"name={camera.name} "
        f"location={tuple(round(v, 4) for v in camera.location)} "
        f"rotation={tuple(round(v, 4) for v in camera.rotation_euler)} "
        f"lens={camera.data.lens}"
    )
    return camera


def create_light(radius):
    light_data = bpy.data.lights.new("FS_Teapot_Sun", type="SUN")
    light = bpy.data.objects.new("FS_Teapot_Sun", light_data)
    bpy.context.scene.collection.objects.link(light)
    light.location = (radius * 1.8, -radius * 1.0, radius * 3.0)
    light.rotation_euler = (math.radians(38.0), 0.0, math.radians(32.0))
    light.data.energy = 2.5
    return light


def configure_render(output_blend_path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.frame_start = 1
    scene.frame_end = 1
    scene.eevee.taa_render_samples = 64
    scene.eevee.taa_samples = 16

    render_dir = os.path.join(os.path.dirname(output_blend_path), "renders")
    os.makedirs(render_dir, exist_ok=True)
    scene.render.filepath = os.path.join(render_dir, "teapot_ref_")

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
        lineset = freestyle.linesets.new("FS_Teapot_LineSet")
    else:
        lineset = freestyle.linesets[0]
        lineset.name = "FS_Teapot_LineSet"

    freestyle.linesets.active_index = 0
    lineset.show_render = True
    lineset.select_by_visibility = True
    lineset.visibility = "VISIBLE"

    lineset.select_by_edge_types = True
    lineset.edge_type_combination = "OR"
    lineset.edge_type_negation = "INCLUSIVE"

    lineset.select_silhouette = True
    lineset.select_border = True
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
    import_path, output_path = parse_paths()
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if import_path is not None:
        if not os.path.exists(import_path):
            raise RuntimeError(f"3DS file not found: {import_path}")
        clear_scene()
        import_3ds(import_path)

    meshes = imported_mesh_objects()
    if not meshes:
        raise RuntimeError("Import the teapot first, then run this script.")
    print_mesh_summary("imported", meshes)

    remove_non_mesh_objects()
    bpy.context.view_layer.update()

    meshes = imported_mesh_objects()
    ensure_visible(meshes)
    set_origin_to_geometry(meshes)
    canonicalize_orientation(meshes)
    bbox_min, bbox_max = combined_world_bbox(meshes)
    print_bbox("bbox_before_normalize", bbox_min, bbox_max)
    bbox_min, bbox_max = center_objects(meshes)
    bbox_min, bbox_max = scale_objects(meshes)
    bpy.context.view_layer.update()
    bbox_min, bbox_max = combined_world_bbox(meshes)
    print_bbox("bbox_after_normalize", bbox_min, bbox_max)

    ensure_material(meshes)
    shade_smooth(meshes)
    ensure_visible(meshes)
    print_mesh_summary("normalized", meshes)

    target = (bbox_min + bbox_max) * 0.5
    radius = max((bbox_max - bbox_min).x, (bbox_max - bbox_min).y, (bbox_max - bbox_min).z)
    create_camera(target, bbox_min, bbox_max)
    create_light(radius if radius > 1.0e-8 else 4.0)
    configure_render(output_path)
    configure_freestyle()
    purge_orphans()

    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print(f"wrote {output_path}")


if __name__ == "__main__":
    main()

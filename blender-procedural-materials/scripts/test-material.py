#!/usr/bin/env python3
"""
Quick test harness for procedural Blender materials.
Renders a single material on a subdivided plane with dimetric camera.

Usage (requires bpy-capable Python):
  .venv/bin/python scripts/test-material.py --material dirt --out /tmp/test.png
  .venv/bin/python scripts/test-material.py --mask puddle_mask --out /tmp/mask.png

Use --mask to render just a mask channel as black/white for debugging.
"""
import logging
logging.disable(logging.WARNING)
import bpy
import argparse


MAP_SCALE = (2.5, 2.5, 2.5)
XZ_DIST = 3.0
ORTHO_SCALE = 2.75


def setup_scene(width=192, height=96):
    """Set up dimetric camera, sun light, subdivided plane."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = ORTHO_SCALE
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (XZ_DIST, -XZ_DIST, 0.825 * XZ_DIST)

    target = bpy.data.objects.new("Target", None)
    target.location = (0, 0, 0)
    scene.collection.objects.link(target)
    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    light_data = bpy.data.lights.new("Sun", type='SUN')
    light_data.energy = 3.0
    light = bpy.data.objects.new("Sun", light_data)
    scene.collection.objects.link(light)
    light.rotation_euler = (0.8, 0.0, -0.9)

    bpy.ops.mesh.primitive_plane_add(size=2)
    obj = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    for _ in range(5):
        bpy.ops.mesh.subdivide()
    bpy.ops.object.mode_set(mode='OBJECT')

    return scene, obj


def setup_material(obj):
    """Create empty material with texcoord+mapping, return (N, L, vec, bsdf)."""
    mat = bpy.data.materials.new("Test")
    mat.use_nodes = True
    N = mat.node_tree.nodes
    L = mat.node_tree.links
    N.clear()

    output = N.new('ShaderNodeOutputMaterial')
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    L.new(bsdf.outputs[0], output.inputs[0])

    texcoord = N.new('ShaderNodeTexCoord')
    mapping = N.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = MAP_SCALE
    L.new(texcoord.outputs['UV'], mapping.inputs['Vector'])

    obj.data.materials.append(mat)
    return N, L, mapping.outputs['Vector'], bsdf


def render(scene, output_path):
    scene.render.filepath = output_path
    bpy.ops.render.render(write_still=True)
    print(f"Rendered -> {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, default=192)
    parser.add_argument("--height", type=int, default=96)
    args = parser.parse_args()

    scene, obj = setup_scene(args.width, args.height)
    N, L, vec, bsdf = setup_material(obj)

    # === PUT YOUR TEST MATERIAL HERE ===
    # Example: simple noise texture
    noise = N.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 10.0
    noise.inputs['Detail'].default_value = 16.0
    L.new(vec, noise.inputs['Vector'])

    ramp = N.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.05, 0.04, 0.03, 1)
    ramp.color_ramp.elements[1].color = (0.15, 0.12, 0.08, 1)
    L.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    L.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    # === END TEST MATERIAL ===

    render(scene, args.out)

---
name: blender-procedural-materials
description: Create procedural Blender materials via Python (bpy) for terrain tiles and game assets. Use when building or modifying procedural shader node graphs, terrain materials, or any bpy material code. Triggers include "procedural material", "blender material", "terrain texture", "shader nodes", "make it look like dirt/rock/toxic", or modifications to render-terrain-tile.
---

# Blender Procedural Materials

Build realistic procedural materials in Blender via Python `bpy` code. All materials are fully procedural (no image textures). Target renderer: EEVEE Next.

## Core Techniques (from Ryan King Art tutorials)

### 1. Vector Distortion (most important technique)

Distort a texture's Vector input with noise for organic-looking results. **Linear Light** blend mode is critical — prevents texture from sliding when adjusting factor. Without this, Voronoi and other textures look obviously CG.

```python
# Mapping → Mix(Linear Light) → target texture Vector
noise = N.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 50
noise.inputs['Detail'].default_value = 15
noise.inputs['Roughness'].default_value = 0.65
L.new(vec, noise.inputs['Vector'])

mix = N.new('ShaderNodeMix')
mix.data_type = 'RGBA'
mix.blend_type = 'LINEAR_LIGHT'
mix.inputs['Factor'].default_value = 0.04  # VERY subtle: 0.005-0.06
L.new(vec, mix.inputs[6])            # Color A: undistorted
L.new(noise.outputs['Fac'], mix.inputs[7])  # Color B: distortion
distorted_vec = mix.outputs[2]
# Feed distorted_vec into target texture's Vector input
```

### 2. Color Ramp Contrast Control

Drag black/white stops close together for sharp transitions. Used before Factor inputs, bump heights, and color mixing. Flip stops (white left, black right) to invert masks.

### 3. Chained Bump Nodes

Multiple Bump nodes chained through Normal inputs for layered detail at different scales. Typical: 4-5 layers, strengths 0.08–0.68. Each adds a different frequency.

```python
bump1 = N.new('ShaderNodeBump')
bump1.inputs['Strength'].default_value = 0.5
L.new(height_1, bump1.inputs['Height'])

bump2 = N.new('ShaderNodeBump')
bump2.inputs['Strength'].default_value = 0.3
L.new(height_2, bump2.inputs['Height'])
L.new(bump1.outputs['Normal'], bump2.inputs['Normal'])  # chain!
L.new(bump2.outputs['Normal'], bsdf.inputs['Normal'])
```

### 4. Voronoi Distance-to-Edge for Cracks

The defining technique for crack patterns. Tight Color Ramp for thin lines.

```python
vor = N.new('ShaderNodeTexVoronoi')
vor.feature = 'DISTANCE_TO_EDGE'
vor.inputs['Scale'].default_value = 2.0

ramp = N.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[1].position = 0.04  # tight = thin cracks
L.new(vor.outputs['Distance'], ramp.inputs['Fac'])
```

### 5. Two-Zone Materials (puddles, moss, etc.)

For materials with distinct sub-regions: build a mask from noise/voronoi, mix two color outputs. Key lessons:

- **Voronoi F1 Distance** is small at cell centers, large at edges
- Use a Color Ramp threshold to carve out zones
- Add noise to the voronoi distance to break up circular edges
- When using vertex displacement separately, **displacement and shader masks won't align** because they sample noise differently. Either keep displacement subtle/generic or drive both from the same data.

```python
# Puddle mask: voronoi + noise for organic edges
vor = _add_voronoi(N, L, dvec, 3.0, 'F1')
edge_noise = _add_noise(N, L, dvec, 8.0, detail=15.0, roughness=0.7)
edge_offset = _math(N, L, 'MULTIPLY', a=edge_noise[0].outputs[edge_noise[1]], b_val=0.15)
puddle_dist = _math(N, L, 'ADD', a=vor[0].outputs[vor[1]], b=edge_offset.outputs[0])

# Ramp: small distance = zone A, large distance = zone B
mask = _color_ramp(N, L, puddle_dist.outputs[0], [
    (0.15, (0.0, 0.0, 0.0, 1.0)),  # zone A (cell centers)
    (0.35, (1.0, 1.0, 1.0, 1.0)),  # zone B (elsewhere)
])
color_out = _mix_rgb(N, L, mask.outputs['Color'], color_A, color_B)
```

## Parameter Ranges (from tutorials)

| Parameter | Typical Range | Notes |
|-----------|--------------|-------|
| Noise Detail | 15–16 | Max detail for natural look |
| Noise Scale | 6–50 | Low=large features, high=fine grain |
| Voronoi Scale | 2–250 | 2=big cracks, 50=pebbles, 250=dots |
| Distortion Factor | 0.005–0.06 | Linear Light mix factor |
| Bump Strength | 0.08–0.68 | Per-layer, 4-5 layers typical |
| Displacement Scale | 0.008–0.02 | Very subtle geometry offset |
| Roughness | 0.8–0.95 | Dirt/rock is rough |

## SC1 Badlands Palette (dark, desaturated)

| Material | Dark | Mid | Light |
|----------|------|-----|-------|
| Dirt | #0D0805 | #2F251D | #6F6052 |
| Rock/Cliff | R≈G≈B cool grey | #38332F | #58524E |
| Gravel | #0F0C08 | #261F16 | #4D4030 |
| Toxic ground | Same as dirt | — | — |
| Toxic pools | #1E3305 | #476A0D | — |

## Common Mistakes (learned the hard way)

- **Obvious Voronoi cells**: Always distort the vector input. Raw Voronoi looks CG.
- **Mask direction confusion**: Voronoi F1 Distance is SMALL at cell centers. Know which end of your Color Ramp is which zone.
- **Displacement/shader mismatch**: Vertex displacement (via mathutils.noise) and shader textures (via node graph) sample noise differently even with same params. Don't try to align displacement valleys with shader puddle masks — keep displacement generic.
- **Emission bleeding**: Emission color affects the whole surface even at low strength. Mask it strictly to the intended pixels via a Mix node with the zone mask.
- **Green = grass trap**: For toxic terrain, don't make the ground green. Use dirt-colored ground with green only in puddle zones. Otherwise it reads as grass.
- **Flat geometry**: Bump mapping alone looks painted on. Add actual vertex displacement for real shadows, but fade to zero at tile edges for seamless tiling.

## EEVEE Compatibility

All nodes work in EEVEE Next: Noise, Voronoi, Wave, Musgrave, Color Ramp, Mix, Bump, Math. Material Output displacement socket does NOT work in EEVEE — use vertex manipulation instead.

## Bundled Resources

- **[references/tutorial-transcripts.md](references/tutorial-transcripts.md)**: Full extracted transcripts from Ryan King Art tutorials with exact parameter values. Covers: Gardening Soil, Mossy Dirt, Dry Cracked Ground, Cracked Ball.
- **[references/mud-tutorial-transcript.srt](references/mud-tutorial-transcript.srt)**: Raw SRT transcript of Procedural Mud Material tutorial. Key technique: two-shader (dirt+puddles) joined by Mix Shader with noise mask. Puddles are shinier/lighter versions of the base — for toxic, tint puddle color green.
- **[scripts/test-material.py](scripts/test-material.py)**: Quick test harness — renders a material on a subdivided plane with dimetric camera. Edit the marked section to prototype new materials.

## Project-Specific: render-terrain-tile

This project's terrain tile renderer is at `ws/default/tools/render-terrain-tile`. It renders 192x96 dimetric megatiles with procedural materials. Each material builder function returns `(color_output, height_node_tuple)` for the blending system. Vertex displacement is applied separately via `_apply_displacement()` with edge fade for seamless tiling.

Helper functions available in render-terrain-tile:
- `_distort_vec(N, L, vec, noise_scale, detail, roughness, factor)` — Linear Light vector distortion
- `_add_noise(N, L, vec, scale, detail, roughness)` — returns (node, 'Fac')
- `_add_voronoi(N, L, vec, scale, feature, dims)` — returns (node, 'Distance')
- `_math(N, L, op, a, b, a_val, b_val)` — math node helper
- `_mix_rgb(N, L, fac, color_a, color_b)` — mix colors, supports socket or tuple
- `_color_ramp(N, L, fac, stops)` — color ramp with [(position, (r,g,b,a)), ...]
- `_chain_bumps(N, L, bsdf, bump_list)` — chain bump nodes, [(height_output, strength), ...]

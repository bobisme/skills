# Blender Procedural Material Reference — Extracted from Video Tutorials

Extracted from four YouTube tutorial transcripts. All timestamps, parameter values, hex
colors, and node connections are taken directly from the audio. Where auto-generated
subtitles produced garbled names, corrections are noted in [brackets].

---

## Tutorial 1: Procedural Gardening Soil / Dirt Material

**Channel:** Ryan King Art (inferred from style)
**Scene setup:** Icosphere (subdivisions=6), scaled to real-life scale (~4 grid squares),
Ctrl+A apply scale, shade smooth. Subdivision Surface modifier (viewport=1, render=3).
Camera focal length = 80. HDRI: "Machine Shop 02" from polyhaven.com (1K HDR),
world strength = 0.6. Color management: Filmic, Very High Contrast. Film > Transparent
checked. Cycles renderer. Material settings > Surface > Displacement = "Displacement and Bump".
Node Wrangler add-on enabled.

### Architecture
Two sub-shaders ("Dirt" and "Clumps") joined by a Mix Shader, plus displacement output.

---

### PART A — Dirt Shader (~06:00 - ~14:30)

#### Step 1: Voronoi Texture base (~06:10)
- **Voronoi Texture**
  - Scale: **35** (~06:48)
  - Feature output: Distance (default)
- Add **Texture Coordinate** + **Mapping** via Ctrl+T
  - Texture Coordinate: **Object** output -> Mapping Vector input
  - Mapping -> Voronoi Vector input

#### Step 2: Noise distortion of Voronoi (~06:56)
- **Noise Texture** placed between Mapping and Voronoi (through the vector chain)
  - Scale: **50** (~07:23)
  - Detail: **15** (~07:23)
  - Roughness: **0.65** (~07:32)

#### Step 3: Mix node to control distortion amount (~07:46)
- **Mix (Color mode, Linear Light blend type)** (~08:44)
  - Color A: Mapping Vector output (undistorted)
  - Color B: Noise Texture Factor output (distortion data)
  - Factor: **0.04** (~08:56) — very subtle distortion
  - Mix Result -> Voronoi Vector input
- **Key insight:** Using Linear Light blend mode prevents the texture from sliding
  around when adjusting the factor; normal Mix mode moves the texture too much.

#### Step 4: Color mapping with Mix Color node (~09:42)
- **Mix (Color mode)** after Voronoi
  - Factor: Voronoi Distance output
  - Color A (dark brown): hex **#2F251D** (~10:15)
  - Color B (lighter brown): hex **#6F6052** (~10:29)

#### Step 5: Color Ramp for contrast (~10:35)
- **Color Ramp** between Voronoi Distance and Mix Factor
  - Black tab: dragged slightly right
  - White tab: dragged slightly left
  - Purpose: make voronoi pattern more contrasty

#### Step 6: Second Mix for noise variation (~11:00)
- Duplicate the Mix (Color) node, chain after the first
  - Factor: Noise Texture Factor (through a Color Ramp for contrast)
  - Color A: Result from first Mix
  - Color B (dark brown): hex **#2F281F** (~12:28) [transcript: "2f to 8 1 F" = 2F281F]
- **Color Ramp** on the Noise Factor wire going to this Mix's factor
  - Black and white tabs dragged closer for contrast

#### Step 7: Connect to Principled BSDF
- Second Mix Result -> Base Color

#### Step 8: Roughness (~12:50)
- Color Ramp Color -> Roughness (same color ramp from step 5)
- **Additional Color Ramp** before Roughness input to control roughness range
  - Black tab color changed to gray: hex **#5E5E5E** (~13:32)
  - This ensures minimum roughness is ~0.37, so dirt is never fully shiny

#### Step 9: Bump (~13:42)
- **Bump** node
  - Height: Voronoi Distance
  - Strength: **0.5** (~14:10) [transcript: "8.5" likely means 0.5]
  - Normal output -> Principled BSDF Normal input

---

### PART B — Clumps Shader (~14:47 - ~17:55)

Created by duplicating (Ctrl+Shift+D) the entire Dirt frame, then modifying:

#### Changes from Dirt shader:
- Delete the second Mix node and its color ramp (not needed)
- **Noise Texture** (distortion):
  - Scale: **150** (~16:10)
  - Roughness: **0.55** (~16:16)
- **Voronoi Texture**:
  - Scale: **45** (~16:24)
- **Mix (Linear Light)** distortion factor: **0.005** (~16:53) — extremely subtle
- Use Noise Texture **Color** output (not Factor) into the Mix's Color B (~17:06)
- **Bump** node: Invert = **ON** (clumps pop outward) (~15:50)
- **Color Ramp** before base color:
  - White tab color: hex **#D9D9D9** (~17:47) — slightly off-white
  - White tab dragged out to make clumps smaller
- **Mix (Color)** colors:
  - Color A (lighter brown): hex **#624F3F** [transcript: "6 2 for f 3F"] (~18:28)
  - Color B (darker brown): hex **#3C3028** (~18:39)
- Roughness Color Ramp: uses Voronoi Distance directly (not through the first color ramp)

---

### PART C — Joining Shaders + Displacement (~18:47 - ~22:57)

#### Step 1: Mix Shader
- **Mix Shader** node
  - Shader 1 (top): Dirt principled BSDF
  - Shader 2 (bottom): Clumps principled BSDF
  - Mix Shader output -> Material Output Surface

#### Step 2: Factor mask for Mix Shader (~19:28)
- **Mix (Color, Darken blend type)** (~20:04)
  - Factor: Voronoi Distance (from clumps)
  - Color A: Noise Texture Factor (from clumps)
  - Color B: fully **black** (#000000)
- **Color Ramp** after Darken mix (~20:20)
  - Values **flipped**: white tab on left, black tab on right
  - Tabs dragged close together for high contrast
  - Result: tops of clumps = black, rest = white
  - Color Ramp Color -> Mix Shader Factor

#### Step 3: Displacement (~22:14)
- From the Dirt shader's Color Ramp (the one controlling contrast)
- Color Ramp Color -> **Displacement** node Height input
- **Displacement** node
  - Scale: **0.008** (~22:52)
  - Displacement output -> Material Output Displacement

---

### Custom Node Group (~23:00+)
All nodes (except Material Output) selected, Ctrl+G to create node group.
Group Input values exposed:
- Scale (Float, default=1) -> Mapping Scale (all three axes)
- Clumps Color 1, Clumps Color 2 -> Mix node colors
- Dirt Color 1, Dirt Color 2, Dirt Color 3 -> various Mix node colors
- Clumps Amount -> Color Ramp controlling Mix Shader factor
- Roughness -> roughness Color Ramp
- Bump Strength -> Bump node strength
- Displacement Strength -> Displacement node scale

---
---

## Tutorial 2: Procedural Mossy Dirt Material

**Channel:** Ryan King Art (same author)
**Scene setup:** Icosphere (subdivisions=6), scaled by 0.2, Ctrl+A apply scale, shade smooth.
Adaptive subdivision (experimental feature set, dicing scale=10). Camera pointed at sphere.
Four area lights (first at 80W, second at 75W for rim, three others at 70W with slightly
yellow color, rectangle shape). HDRI from polyhaven.com (1K HDR). Color management: Filmic,
Very High Contrast. Film > Transparent. Cycles with Experimental feature set.
Material > Displacement = "Displacement and Bump".

### Architecture
Two sub-shaders ("Moss" and "Dirt") joined by Mix Shader, plus displacement.

---

### PART A — Moss Shader (~05:20 - ~10:30)

#### Step 1: Principled BSDF base color (~05:34)
- Base Color: dark yellowish-green, hex **#222F11** (~05:53)
- Roughness: **0.8** (~06:02)
- Subsurface: **0.001** (~06:21) — very subtle light transmission
- Subsurface Color: very dark green, hex **#1A220D** (~06:41)

#### Step 2: Noise Texture for moss bump (~06:49)
- **Noise Texture**
  - Scale: **20** (~07:39)
  - Detail: **15** (max) (~07:43)
  - Roughness: **0.9** (~07:49)
- Texture Coordinate (Object) + Mapping via Ctrl+T

#### Step 3: Bump node (~07:58)
- **Bump** node
  - Height: Noise Texture Factor
  - Normal -> Principled BSDF Normal
- **Key insight:** Must use Bump node to convert black-and-white data to normal data;
  plugging factor directly into Normal causes shading artifacts.

#### Step 4: Color Ramp for bump contrast (~08:55)
- **Color Ramp** between Noise Texture and Bump
  - Black and white tabs dragged closer together
  - Makes some parts very bumpy, others smooth

#### Step 5: Second Bump for overall detail (~09:25)
- Duplicate Bump node (Shift+D), place after first Bump
  - First Bump Normal -> Second Bump Normal (chaining bumps)
  - Second Bump Height: Noise Texture Factor (original, without color ramp)
  - Second Bump Strength: **0.3** (~10:05) [first tried 0.1, too subtle]

---

### PART B — Dirt Shader (~11:00 - ~17:30)

#### Step 1: Noise Texture for dirt (~11:24)
- **Noise Texture**
  - Scale: **20** (~11:44)
  - Detail: **15** (max) (~11:47)
  - Roughness: **0.55** (~11:52)
  - Distortion: **0.2** (~12:01) — makes it look more natural
- Mapping Vector from shared Texture Coordinate

#### Step 2: Musgrave Texture for distortion (~12:24)
- **Musgrave Texture** placed between Mapping and Noise Texture (in vector chain)
  - Type: **Multifractal** (~12:48)
  - Scale: **5** (default left) (~12:50)
  - Detail: **15** (max) (~12:54)
  - Dimension: **0.8** (~13:01)

#### Step 3: Mix node for Musgrave distortion control (~13:19)
- **Mix (Color mode, Linear Light blend type)** (~14:09)
  - Color A: Mapping Vector (undistorted)
  - Color B: Musgrave Texture output
  - Factor: **0.03** (~14:17) — very subtle
  - Result -> Noise Texture Vector

#### Step 4: Bump for dirt (~14:43)
- **Bump** node
  - Height: Noise Texture Factor
  - Strength: **0.3** (~15:15)

#### Step 5: Dirt base color (~15:40)
- Principled BSDF Roughness: **0.8** (~15:28)
- **Mix (Color mode)** for base color
  - Factor: Noise Texture Factor
  - Color A (very dark brown): hex **#0D0805** (~16:25)
  - Color B (dark brown): hex **#331F14** (~16:33) [transcript: "3 3 1 f 1 4"]
- **Color Ramp** between Noise Factor and Mix Factor
  - Black and white tabs dragged together for contrast

---

### PART C — Joining Moss + Dirt (~18:00 - ~21:40)

#### Step 1: Mix Shader
- Select both Principled BSDFs, press Ctrl+0 (Node Wrangler shortcut)
  - Adds Mix Shader automatically
  - Moss -> top shader slot
  - Dirt -> bottom shader slot

#### Step 2: Factor control
- Noise Texture Factor (from Moss shader) -> Color Ramp -> Mix Shader Factor
- **Color Ramp** tabs:
  - Dragged very close together for sharp transition
  - Values flipped (black on right side) so mostly dirt shows
  - Adjustable: drag tabs to control moss vs dirt ratio

#### Step 3: Displacement (~19:59)
- Noise Texture Factor (from Dirt shader) -> **Displacement** node Height
- **Displacement** node
  - Scale: **0.02** (~21:30)
- Displacement output -> Material Output Displacement

---

### Custom Node Group Inputs
- Scale -> Mapping Scale
- Moss Scale, Dirt Scale -> individual texture scales
- Dirt Color -> Mix Color A/B
- Moss Color -> Principled BSDF Base Color
- Moss Amount -> Color Ramp tabs (Mix Shader factor)
- Roughness
- Moss Bump Strength, Dirt Bump Strength
- Displacement Strength -> Displacement Scale

---
---

## Tutorial 3: Procedural Dry Cracked Ground Material

**Channel:** Ryan King Art (same author)
**Scene setup:** Icosphere (high subdivisions), shade smooth. Camera pointed at sphere.
HDRI: "Brick Factory 01" 1K from polyhaven.com. Adaptive subdivision (experimental,
dicing scale=10). Subdivision Surface modifier with Adaptive checked.
Color management: Filmic, Very High Contrast. Film > Transparent. Cycles with Experimental.
Material > Displacement = "Displacement and Bump". Node Wrangler enabled.

### Architecture
Single Principled BSDF with layered bump (4 chained bumps), cracks via Voronoi
Distance to Edge, masked noise for crack placement, color mixing, and roughness control.

---

### Step 1: Base Noise Texture (~02:04)
- **Texture Coordinate** (Object) -> **Noise Texture** Vector
- **Noise Texture**
  - Scale: **6** (~02:51)
  - Detail: **16** (~02:55)
  - Roughness: **0.65** (~03:00)
- Factor -> Color Ramp -> Base Color

### Step 2: Color Ramp for base color (~03:20)
- **Color Ramp**
  - Black stop: leave at position 0, color = black
  - White stop: change to light brown, hex **#CCB180** (~03:45)
  - Add new stop (+): darker brown, hex **#955E2F** (~04:02)
    - Drag slightly left to show more light brown

### Step 3: First Voronoi Texture — pebble dots (~04:17)
- **Voronoi Texture**
  - Scale: **50** (~04:33)
  - Feature: **Smooth F1** (~04:38)
  - Vector: Object from Texture Coordinate
- **Color Ramp** after Voronoi for contrast (~04:44)
  - Black tab dragged slightly right
  - White tab dragged significantly left
  - Makes dots very contrasty

### Step 4: Mix RGB — dots into base color (~05:06)
- **Mix RGB** [MixRGB in older Blender]
  - Factor: Voronoi Color Ramp Color output
  - Color 1 (dots color): dark brown, hex **#855126** (~05:38)
  - Color 2: base color from step 2 Color Ramp
  - Result -> Principled BSDF Base Color

### Step 5: Bump for pebble dots (~05:54)
- **Bump** node
  - Height: Voronoi Color Ramp Color
  - Invert: **ON** (dots pop out) (~06:17)
  - Strength: **0.31** (~06:24)
  - Normal -> Principled BSDF Normal

### Step 6: Second Bump — noise texture detail (~06:30)
- Duplicate Bump, chain through Normal
- **Second Bump** node
  - Height: Noise Color Ramp Color (from step 2)
  - Invert: **OFF** (~07:16)
  - Strength: **0.57** (~07:09)
  - First Bump Normal -> Second Bump Normal input

### Step 7: Third layer — tiny pebble dots (~07:29)
- **Second Voronoi Texture**
  - Scale: **250** (~07:49) — very small dots
  - Feature: **Smooth F1** (~07:35)
  - Vector: Object
- **Color Ramp** (duplicate of earlier one)
  - Tabs adjusted: white pulled out more, black pushed in more, centered
- **Third Bump** node (duplicate, chained)
  - Height: second Voronoi Color Ramp
  - Invert: **OFF** (~08:36)
  - Strength: **0.28** (~08:48)

### Step 8: Fourth layer — chunks/rocks (~09:00)
- **Third Voronoi Texture**
  - Feature: **Distance to Edge** (~09:49) — creates crack lines
  - Scale: on the Voronoi itself (not specified precisely, uses default + noise distortion)
  - Vector: through a Noise Texture for distortion
- **Noise Texture** (distortion for third Voronoi)
  - Scale: **3.6** (~09:35)
  - Detail: **16** (~09:38)
  - Roughness: **0.48** (~09:42)
- **Color Ramp** after Voronoi (~09:53)
  - Values flipped (white on left, black on right)
  - Black tab dragged way out, white tab dragged out a bit
  - Creates subtle patches in a few places
- **Fourth Bump** node (chained)
  - Height: this Color Ramp Color
  - Invert: **OFF**
  - Strength: **0.68** (~10:44)

### Step 9: Crack layer (~10:56)
- Duplicate the Voronoi+Noise pair from step 8
- **Noise Texture** (crack distortion):
  - Scale: **2.3** (~11:19)
  - Detail/Roughness: inherited from duplicate
- **Voronoi Texture** (cracks):
  - Scale: **2.0** (~11:23) [transcript: "like a 2"]
  - Feature: **Distance to Edge** (inherited)
- **Color Ramp** for crack thinness (~11:34)
  - White tab dragged **very close** to black tab
  - Makes cracks very thin and sharp
  - **Key technique:** tighter color ramp = thinner cracks

### Step 10: Crack mask — noise texture (~11:47)
- **Noise Texture** (mask)
  - Scale: **5** (default)
  - Roughness: **0.52** (~12:07)
  - Vector: Object
- **Color Ramp** for mask contrast (~12:17)
  - Values flipped (white on left, black on right)
  - Tabs dragged very close -> sharp patches
  - Creates a mask: black = where cracks appear, white = no cracks

### Step 11: Merge cracks with mask (~12:39)
- **Mix RGB**
  - Factor: mask Color Ramp Color
  - Color 1: crack Color Ramp Color
  - Color 2: white (no cracks)
  - Result: masked cracks texture

### Step 12: Add cracks to bump (~13:16)
- **Fifth Bump** node (duplicate, chained)
  - Height: masked crack Mix RGB output
  - Strength: **0.5** (~13:36) [transcript: "8.5" = 0.5]

### Step 13: Darken cracks in color (~13:44)
- **Mix RGB** (duplicate)
  - Factor: masked crack Mix output
  - Color 1 (crack color): dark brown, hex **#7C4E2E** (~14:14) [transcript: "7 7c 4e 2e"]
  - Color 2: existing base color from step 4
  - Result -> Principled BSDF Base Color

### Step 14: Roughness control (~14:35)
- Final base color -> **Color Ramp** -> Roughness input
  - Black tab color: light gray (nearly white) — dry ground is very rough (~14:57)
  - Not fully white, but close — "pretty white because it is a dry dirt ground"

---
---

## Tutorial 4: Cracked Ball Effect

**Channel:** Unknown (short tutorial, ~54 seconds of content)
**Scene setup:** UV Sphere, shade smooth, Subdivision Surface modifier (level=5).

### Technique: Modifier-based (not shader nodes)

#### Step 1: Displace Modifier
- Add **Displace** modifier
  - Strength: **0.5** [transcript: "05" = 0.5] (~00:14)
  - Create new texture

#### Step 2: Texture Settings
- In Texture Properties, change type to **Musgrave** (~00:19)
  - Noise basis: **Voronoi Crackle** (~00:21)
  - Size: **0.5** (~00:25)
  - Dimension: **1.5** (~00:27) [transcript: "in dimension to 1.5"]

#### Step 3: Color Ramp in Texture (~00:30)
- Colors tab > enable **Color Ramp**
- Add new color stop near the black stop
- Move it to the left
- Set its value to **0.8** [transcript: "value to8" = value to 0.8] (~00:35)
- Purpose: fine-tune crack contrast

#### Step 4: Material (~00:39)
- Shader Editor > new material
- Principled BSDF:
  - Base Color: pick any color
  - Roughness: **1.0** (~00:42)
  - IOR: **1.0** (~00:42) [transcript: "the I to one" = IOR to 1]
  - This gives a matte, non-reflective look

---
---

## Cross-Tutorial Patterns and Tips

### Recurring technique: Noise-through-vector distortion
All three Ryan King Art tutorials use the same pattern to make textures look organic:
1. Put a Noise (or Musgrave) texture **into the Vector** input of another texture
2. This distorts the placement of the second texture
3. Control distortion amount with a **Mix (Color, Linear Light)** node:
   - Color A = undistorted Mapping vector
   - Color B = distortion texture output
   - Factor = very small (0.005 to 0.04)
4. **Linear Light** blend mode is critical — prevents texture from sliding around

### Recurring technique: Color Ramp for contrast
- Used everywhere to sharpen transitions
- Black and white tabs dragged close together = more contrast
- Can be flipped (white on left) to invert the mask
- Used before Factor inputs to control where effects appear

### Recurring technique: Chained Bump nodes
- Multiple Bump nodes chained through Normal inputs
- Each adds a different layer of detail at a different scale
- First Bump converts height data to normals
- Subsequent Bumps receive normals through their Normal input
- Typical strength values: 0.1 to 0.68

### Recurring technique: Mix Shader for combining sub-materials
- Two Principled BSDFs with completely different setups
- Mix Shader blends between them
- Factor controlled by a contrasty Color Ramp (from a noise texture)
- Sharp color ramp transitions = clear material boundaries

### Key insight: Object coordinates
- Always use **Texture Coordinate > Object** (not Generated/UV)
- Places texture evenly on object
- Works well when putting material on different objects

### Key insight: Displacement requirements
- Must use Cycles renderer
- Material Settings > Surface > Displacement = "Displacement and Bump"
- For adaptive subdivision: Feature Set = Experimental
- Always convert data with a **Displacement** node (Height input)
- Typical displacement scale: 0.008 to 0.02 (very small values)
- Direct plug without Displacement node causes geometry to jut sideways

### What makes materials look good vs bad
- **Bad:** Pure noise texture as color (looks like TV static)
- **Good:** Noise through Color Ramp with brown colors
- **Bad:** Too much distortion (texture unrecognizable)
- **Good:** Very subtle distortion factor (0.005-0.04)
- **Bad:** Flat, no bump (looks painted on)
- **Good:** Multiple bump layers at different scales (macro + micro detail)
- **Bad:** Too shiny for dirt (default roughness ~0.5)
- **Good:** High roughness (0.8+) for dry materials, controlled via color ramp
- **Bad:** Uniform bump everywhere
- **Good:** Color Ramp before bump to create patches of smooth and rough areas

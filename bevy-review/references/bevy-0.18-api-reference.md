# Bevy 0.18.1 API Quick Reference

Verified against source at `~/.cargo/registry/src/index.crates.io-*/bevy*-0.18.1/`.

This document covers API changes that trip up LLMs trained on Bevy 0.13-0.15 patterns.

---

## 1. Event System: Events vs Messages

**The biggest breaking change.** Bevy 0.18 split the old `Event` + `EventReader`/`EventWriter`
system into two separate concepts:

### Events (observer-based, immediate)

Events are now **observer-triggered** and run **immediately** when triggered.
There is no `EventReader` or `EventWriter` anymore.

```rust
// WRONG (old Bevy 0.13-0.15):
#[derive(Event)]
struct Collision;

fn read_collisions(mut reader: EventReader<Collision>) {  // DOES NOT EXIST
    for event in reader.read() { /* ... */ }
}
fn write_collisions(mut writer: EventWriter<Collision>) {  // DOES NOT EXIST
    writer.send(Collision);
}

// CORRECT (Bevy 0.18):
#[derive(Event)]
struct Collision;

// Register an observer (runs immediately when triggered):
app.add_observer(|event: On<Collision>| {
    println!("collision!");
});

// Trigger the event:
commands.trigger(Collision);
// or from World:
world.trigger(Collision);
```

- `Event` trait: `bevy::ecs::event::Event` (in prelude)
- `On<E>`: `bevy::ecs::observer::On` (in prelude) -- the system param for observer closures
- `EntityEvent`: for events targeting a specific entity, use `#[derive(EntityEvent)]` with an `entity: Entity` field
- `Observer`: `bevy::ecs::observer::Observer` (in prelude)

### Messages (buffered, polled -- replaces old EventReader/EventWriter pattern)

For batched/buffered processing at schedule time (the old `EventReader`/`EventWriter` pattern),
use **Messages**:

```rust
// CORRECT (Bevy 0.18) -- buffered polling:
#[derive(Message)]
struct Damage(f32);

fn deal_damage(mut writer: MessageWriter<Damage>) {
    writer.write(Damage(10.0));
}

fn receive_damage(mut reader: MessageReader<Damage>) {
    for Damage(amount) in reader.read() {
        println!("took {amount} damage");
    }
}

app.add_systems(Update, (deal_damage, receive_damage).chain());
```

- `Message` trait: `bevy::ecs::message::Message` (in prelude)
- `MessageReader<M>`: `bevy::ecs::message::MessageReader` (in prelude)
- `MessageWriter<M>`: `bevy::ecs::message::MessageWriter` (in prelude)
- `MessageMutator<M>`: `bevy::ecs::message::MessageMutator` (in prelude)
- `Messages<M>`: the backing resource (in prelude)

**Key difference:** `MessageWriter::write()` not `send()`. `MessageReader::read()` returns
an iterator of `&M`, same pattern as old `EventReader`.

Bevy's built-in "events" like `AssetEvent<T>` are actually `Message`s now -- they use
`MessageReader<AssetEvent<Mesh>>` etc.

---

## 2. Camera / Projection

### Projection is now an enum, not a component trait

```rust
// WRONG (old Bevy):
commands.spawn(Camera3dBundle {
    projection: OrthographicProjection { ... }.into(),
    ..default()
});

// CORRECT (Bevy 0.18):
// Camera2d and Camera3d are simple marker components with #[require(Camera, Projection)]
commands.spawn(Camera2d);  // gets ortho projection via required components
commands.spawn(Camera3d::default());  // gets perspective projection via required components

// To customize projection:
commands.spawn((
    Camera3d::default(),
    Projection::Orthographic(OrthographicProjection {
        scaling_mode: ScalingMode::Fixed { width: 1920.0, height: 1080.0 },
        ..OrthographicProjection::default_3d()
    }),
));
```

### OrthographicProjection constructors

```rust
OrthographicProjection::default_2d()  // near: -1000.0, far: 1000.0 (for 2D scenes)
OrthographicProjection::default_3d()  // near: 0.0, far: 1000.0 (for 3D scenes)
```

Do NOT use `Default::default()` for OrthographicProjection -- it calls `default_3d()` via
`FromWorld`, but using the explicit constructors is clearer and correct.

### Projection enum variants

```rust
pub enum Projection {
    Perspective(PerspectiveProjection),
    Orthographic(OrthographicProjection),
    Custom(CustomProjection),       // for custom CameraProjection impls
}

// Custom projection:
Projection::custom(my_projection)  // wraps in a Box<dyn DynCameraProjection>
```

### ScalingMode

```rust
// Path: bevy::camera::ScalingMode (in prelude via bevy_camera)
pub enum ScalingMode {
    WindowSize,                                    // default -- 1:1 pixel mapping
    Fixed { width: f32, height: f32 },             // fixed world-unit area
    AutoMin { min_width: f32, min_height: f32 },   // keep aspect, minimum bounds
    AutoMax { max_width: f32, max_height: f32 },   // keep aspect, maximum bounds
}
```

### Prelude exports (from bevy_camera)

`Camera`, `Camera2d`, `Camera3d`, `ClearColor`, `ClearColorConfig`, `MsaaWriteback`,
`OrthographicProjection`, `PerspectiveProjection`, `Projection`,
`Visibility`, `InheritedVisibility`, `ViewVisibility`

---

## 3. Mesh Creation

### No more bundles -- use component tuples

```rust
// WRONG (old Bevy):
commands.spawn(PbrBundle {
    mesh: meshes.add(shape::Cube { size: 1.0 }),
    material: materials.add(Color::RED.into()),
    ..default()
});

// CORRECT (Bevy 0.18):
commands.spawn((
    Mesh3d(meshes.add(Capsule3d::default())),
    MeshMaterial3d(materials.add(StandardMaterial {
        base_color: Srgba::RED.into(),
        ..Default::default()
    })),
    Transform::from_xyz(0.0, 1.0, 0.0),
));
```

### Creating a Mesh manually (LineList, TriangleList, vertex colors)

```rust
use bevy::mesh::{Mesh, PrimitiveTopology};
use bevy::asset::RenderAssetUsages;

// Create mesh with topology:
let mut mesh = Mesh::new(
    PrimitiveTopology::LineList,    // or TriangleList, TriangleStrip, PointList, LineStrip
    RenderAssetUsages::default(),
);

// Set vertex positions (Float32x3):
mesh.insert_attribute(
    Mesh::ATTRIBUTE_POSITION,
    vec![[0.0, 0.0, 0.0], [1.0, 1.0, 0.0]],
);

// Set vertex colors (Float32x4 -- RGBA):
mesh.insert_attribute(
    Mesh::ATTRIBUTE_COLOR,
    vec![[1.0, 0.0, 0.0, 1.0], [0.0, 1.0, 0.0, 1.0]],
);

// Builder-style alternative:
let mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default())
    .with_inserted_attribute(
        Mesh::ATTRIBUTE_POSITION,
        vec![[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.5, 1.0, 0.0]],
    )
    .with_inserted_attribute(
        Mesh::ATTRIBUTE_COLOR,
        vec![[1.0, 0.0, 0.0, 1.0], [0.0, 1.0, 0.0, 1.0], [0.0, 0.0, 1.0, 1.0]],
    );
```

### Mesh components

- `Mesh3d(Handle<Mesh>)` -- for 3D rendering. Path: `bevy::mesh::Mesh3d` (in prelude)
- `Mesh2d(Handle<Mesh>)` -- for 2D rendering. Path: `bevy::mesh::Mesh2d` (in prelude)
- Both `#[require(Transform)]`

### Key mesh attributes

```rust
Mesh::ATTRIBUTE_POSITION  // Float32x3
Mesh::ATTRIBUTE_NORMAL    // Float32x3
Mesh::ATTRIBUTE_UV_0      // Float32x2
Mesh::ATTRIBUTE_UV_1      // Float32x2
Mesh::ATTRIBUTE_TANGENT   // Float32x4
Mesh::ATTRIBUTE_COLOR     // Float32x4
```

---

## 4. Materials

`bevy_pbr` provides `Material` trait and `StandardMaterial`. These are NOT in `bevy_render`
or `bevy_mesh` -- they are in `bevy_pbr` which is a separate feature-gated crate.

### Spawning with a material

```rust
// WRONG (old Bevy):
commands.spawn(MaterialMeshBundle { mesh, material, ..default() });

// CORRECT (Bevy 0.18):
commands.spawn((
    Mesh3d(mesh_handle),
    MeshMaterial3d(material_handle),
));

// For 2D:
commands.spawn((
    Mesh2d(mesh_handle),
    MeshMaterial2d(material_handle),
));
```

`MeshMaterial3d<M>` and `MeshMaterial2d<M>` are defined in `bevy_pbr` and `bevy_sprite`
respectively (not in bevy_mesh). They wrap `Handle<M>`.

### Primitive meshes (math shapes auto-convert)

Bevy math primitives implement `Meshable`, so you can do:

```rust
meshes.add(Circle::new(50.0))      // returns Handle<Mesh>
meshes.add(Capsule3d::default())
meshes.add(Sphere::new(0.5))
```

---

## 5. Window Configuration

### WindowPlugin

```rust
// Path: bevy::window::WindowPlugin
app.add_plugins(DefaultPlugins.set(WindowPlugin {
    primary_window: Some(Window {
        title: "My Game".to_string(),
        resolution: WindowResolution::new(1280, 720),
        present_mode: PresentMode::AutoVsync,
        ..default()
    }),
    ..default()
}));
```

### WindowResolution

```rust
// WRONG (old Bevy -- used f32):
resolution: (1280.0, 720.0).into(),

// CORRECT (Bevy 0.18 -- uses u32 for physical pixels):
resolution: WindowResolution::new(1280, 720),   // u32, u32
// or via From impls:
resolution: (1280u32, 720u32).into(),
resolution: [1280u32, 720u32].into(),
resolution: UVec2::new(1280, 720).into(),
```

Default resolution: 1280x720 physical pixels, scale factor 1.0.

### Window struct key fields

```rust
pub struct Window {
    pub present_mode: PresentMode,
    pub mode: WindowMode,
    pub position: WindowPosition,
    pub resolution: WindowResolution,
    pub title: String,
    pub composite_alpha_mode: CompositeAlphaMode,
    pub resize_constraints: WindowResizeConstraints,
    // ... many more
}
```

---

## 6. Input

### Keyboard

```rust
// WRONG (old Bevy 0.13):
fn movement(keys: Res<Input<KeyCode>>) {
    if keys.pressed(KeyCode::W) { /* ... */ }
}

// CORRECT (Bevy 0.18):
fn movement(keys: Res<ButtonInput<KeyCode>>) {
    if keys.pressed(KeyCode::KeyW) { /* ... */ }
}
```

**Two changes:**
1. `Input<T>` renamed to `ButtonInput<T>` (path: `bevy::input::ButtonInput`, in prelude)
2. KeyCode variants use web-standard names: `KeyW` not `W`, `KeyA` not `A`, `Space` not `Space` (same), `ArrowUp` not `Up`

Common KeyCode variants:
```rust
KeyCode::KeyW, KeyCode::KeyA, KeyCode::KeyS, KeyCode::KeyD
KeyCode::Space
KeyCode::ArrowUp, KeyCode::ArrowDown, KeyCode::ArrowLeft, KeyCode::ArrowRight
KeyCode::Escape
KeyCode::Enter
```

### Mouse

```rust
fn mouse_input(buttons: Res<ButtonInput<MouseButton>>) {
    if buttons.just_pressed(MouseButton::Left) { /* ... */ }
}
```

`MouseButton` variants: `Left`, `Right`, `Middle`, `Back`, `Forward`, `Other(u16)`

### ButtonInput methods

`pressed()`, `just_pressed()`, `just_released()` -- same as before, just the type name changed.

---

## 7. Post-Processing / Custom Render Passes

### FullscreenMaterial (bevy_core_pipeline)

For simple post-processing effects, use `FullscreenMaterial`:

```rust
use bevy::core_pipeline::fullscreen_material::{FullscreenMaterial, FullscreenMaterialPlugin};

#[derive(Component, Clone, Copy, Default, ShaderType, ExtractComponent)]
struct MyPostProcess {
    intensity: f32,
}

impl FullscreenMaterial for MyPostProcess {
    fn fragment_shader() -> ShaderRef {
        "shaders/my_post_process.wgsl".into()
    }

    fn node_edges() -> Vec<InternedRenderLabel> {
        vec![
            Node3d::Tonemapping.intern(),
            MyPostProcessLabel.intern(),
            Node3d::EndMainPassPostProcessing.intern(),
        ]
    }

    fn sub_graph() -> Option<InternedRenderSubGraph> {
        Some(Core3d.intern())
    }
}
```

Trait bounds: `Component + ExtractComponent + Clone + Copy + ShaderType + WriteInto + Default`

### Manual render graph nodes

For full control, use `ViewNode` + `ViewNodeRunner` with the render graph API:
```rust
render_app.add_render_graph_node::<ViewNodeRunner<MyNode>>(Core3d, MyLabel);
```

---

## 8. Asset Loading

### AssetServer::load

```rust
fn setup(asset_server: Res<AssetServer>) {
    let texture: Handle<Image> = asset_server.load("textures/foo.png");
    let mesh: Handle<Mesh> = asset_server.load("models/bar.gltf#Mesh0/Primitive0");
}
```

`AssetServer::load` returns `Handle<A>` (inferred from context). Path: `bevy::asset::AssetServer`.

### Assets<A> resource

```rust
fn setup(mut meshes: ResMut<Assets<Mesh>>) {
    let handle: Handle<Mesh> = meshes.add(my_mesh);  // takes impl Into<A>
}
```

### Handle<A>

```rust
// Path: bevy::asset::Handle
pub enum Handle<A: Asset> {
    Strong(Arc<StrongHandle>),
    Uuid(Uuid, PhantomData<fn() -> A>),
}
```

Handle is a **Component** and can be stored on entities.

---

## 9. Color Types

### Color enum (convenience wrapper)

```rust
// Path: bevy::color::Color (in prelude via bevy_color)
let c = Color::srgb(1.0, 0.0, 0.0);          // opaque red (sRGB)
let c = Color::srgba(1.0, 0.0, 0.0, 0.5);    // semi-transparent red
let c = Color::linear_rgb(1.0, 0.0, 0.0);     // linear RGB
let c = Color::linear_rgba(1.0, 0.0, 0.0, 1.0);
let c = Color::hsv(0.0, 1.0, 1.0);            // HSV
```

**Color is an enum** wrapping concrete types:
```rust
pub enum Color {
    Srgba(Srgba),
    LinearRgba(LinearRgba),
    Hsla(Hsla),
    Hsva(Hsva),
    Hwba(Hwba),
    Laba(Laba),
    Lcha(Lcha),
    Oklaba(Oklaba),
    Oklcha(Oklcha),
    Xyza(Xyza),
}
```

### Concrete color types (all in prelude)

```rust
// sRGB:
Srgba::new(1.0, 0.0, 0.0, 1.0)  // const fn
Srgba::RED, Srgba::GREEN, Srgba::BLUE, Srgba::WHITE, Srgba::BLACK, Srgba::NONE

// Linear RGB (used by shaders/GPU):
LinearRgba::new(1.0, 0.0, 0.0, 1.0)
LinearRgba::RED, LinearRgba::WHITE, LinearRgba::BLACK, LinearRgba::NONE
```

### Conversions

```rust
// Srgba -> Color (via From):
let c: Color = Srgba::RED.into();

// Color -> LinearRgba (for GPU):
let linear: LinearRgba = Color::srgb(1.0, 0.0, 0.0).into();
```

### Named palettes

```rust
use bevy::color::palettes::basic::RED;    // Srgba
use bevy::color::palettes::css::TOMATO;   // Srgba
```

### WRONG patterns

```rust
// WRONG (old Bevy 0.13):
Color::rgb(1.0, 0.0, 0.0)         // DOES NOT EXIST
Color::rgba(1.0, 0.0, 0.0, 1.0)   // DOES NOT EXIST
Color::RED                          // DOES NOT EXIST on Color enum

// CORRECT (Bevy 0.18):
Color::srgb(1.0, 0.0, 0.0)
Color::srgba(1.0, 0.0, 0.0, 1.0)
Srgba::RED  // or Color::from(Srgba::RED)
```

---

## 10. System Scheduling

### Adding systems

```rust
// Schedule labels are unit structs, not enum variants:
app.add_systems(Startup, setup_system);
app.add_systems(Update, (system_a, system_b));
app.add_systems(PostUpdate, cleanup);
app.add_systems(Update, (a, b).chain());  // ordering

// WRONG (old Bevy):
app.add_system(my_system)                        // singular form DOES NOT EXIST
app.add_startup_system(setup)                    // DOES NOT EXIST
app.add_system_to_stage(CoreStage::Update, sys)  // DOES NOT EXIST
```

### Schedule labels (all unit structs in `bevy::app`)

Startup (run once): `PreStartup`, `Startup`, `PostStartup`

Every frame: `First`, `PreUpdate`, `Update`, `SpawnScene`, `PostUpdate`, `Last`

Fixed timestep: `FixedFirst`, `FixedPreUpdate`, `FixedUpdate`, `FixedPostUpdate`, `FixedLast`

### System sets and ordering

```rust
app.add_systems(Update, my_system.in_set(MySet));
app.add_systems(Update, (a, b).chain());
app.add_systems(Update, a.before(b));
app.add_systems(Update, a.after(b));
app.configure_sets(Update, MySet.run_if(some_condition));
```

### Required Components (replaces bundles)

```rust
// WRONG (old Bevy):
#[derive(Bundle)]
struct PlayerBundle { mesh: Mesh3d, transform: Transform, player: Player }

// CORRECT (Bevy 0.18) -- use #[require]:
#[derive(Component)]
#[require(Transform, Visibility)]
struct Player;

// Spawning just Player will auto-insert Transform and Visibility:
commands.spawn(Player);
```

---

## Quick Migration Cheat Sheet

| Old (0.13-0.15) | New (0.18) |
|---|---|
| `EventReader<E>` | `MessageReader<E>` (for buffered) or `On<E>` (for observer) |
| `EventWriter<E>` | `MessageWriter<E>` (for buffered) or `commands.trigger(e)` |
| `#[derive(Event)]` + EventReader | `#[derive(Message)]` + MessageReader (buffered) |
| `#[derive(Event)]` + Observer | `#[derive(Event)]` + `app.add_observer(\|e: On<E>\| { })` |
| `Input<KeyCode>` | `ButtonInput<KeyCode>` |
| `KeyCode::W` | `KeyCode::KeyW` |
| `Camera3dBundle { .. }` | `Camera3d::default()` (component, not bundle) |
| `PbrBundle { .. }` | `(Mesh3d(..), MeshMaterial3d(..))` tuple |
| `Color::rgb()` | `Color::srgb()` |
| `Color::RED` | `Srgba::RED` (or `Color::from(Srgba::RED)`) |
| `#[derive(Bundle)]` | `#[derive(Component)]` + `#[require(..)]` |
| `add_startup_system(f)` | `add_systems(Startup, f)` |
| `add_system(f)` | `add_systems(Update, f)` |
| `WindowDescriptor` | `Window` struct directly in `WindowPlugin` |
| `(1280.0, 720.0).into()` (resolution) | `WindowResolution::new(1280, 720)` (u32) |

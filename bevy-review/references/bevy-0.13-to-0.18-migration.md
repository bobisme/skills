# Bevy Engine Changes: 0.13 through 0.18

Comprehensive reference for detecting outdated patterns and understanding migration paths.
This project (command-lattice) is currently on **Bevy 0.18**.

---

## Table of Contents

1. [Bevy 0.13 → 0.14](#bevy-013--014)
2. [Bevy 0.14 → 0.15](#bevy-014--015)
3. [Bevy 0.15 → 0.16](#bevy-015--016)
4. [Bevy 0.16 → 0.17](#bevy-016--017)
5. [Bevy 0.17 → 0.18](#bevy-017--018)
6. [Cumulative Pattern Changes](#cumulative-pattern-changes)
7. [Outdated Pattern Detection Checklist](#outdated-pattern-detection-checklist)

---

## Bevy 0.13 → 0.14

Released: July 2024

### ECS Changes

#### Component Lifecycle Hooks (NEW)
Per-component-type functions that execute on add/overwrite/remove:
```rust
impl Component for MyComponent {
    fn register_component_hooks(hooks: &mut ComponentHooks) {
        hooks.on_add(|mut world, entity, _| { /* ... */ });
        hooks.on_remove(|mut world, entity, _| { /* ... */ });
    }
}
```

#### Observers & Triggers (NEW)
Immediate "push-style" event system complementing buffered events:
```rust
// Spawn global observer
commands.observe(|trigger: Trigger<MyEvent>| { /* ... */ });

// Entity-scoped observer
commands.entity(id).observe(|trigger: Trigger<MyEvent>| { /* ... */ });

// Trigger events
world.trigger(MyEvent { /* ... */ });
commands.trigger_targets(MyEvent { /* ... */ }, entity);
```

#### Computed States & Sub-States (NEW)
```rust
#[derive(ComputedStates)]
#[source(GameState = GameState::InGame(..))]
struct InGame;

#[derive(SubStates)]
#[source(InGame = InGame)]
enum GamePhase { #[default] Setup, Battle }

app.init_state::<GameState>()
   .add_computed_state::<InGame>()
   .add_sub_state::<GamePhase>();
```

#### State Scoped Entities (NEW)
Auto-despawn entities on state exit:
```rust
commands.spawn((StateScoped(GameState::InGame), SpriteBundle::default()));
app.enable_state_scoped_entities::<GameState>();
```

#### Query Joins (NEW)
```rust
let a_and_b: QueryLens<(Entity, &A, &B)> = query_a.join(&mut query_b);
```

#### Query Iteration Sorting (NEW)
```rust
query.iter_sorted(); // deterministic entity ordering
```

#### World Command Queue (NEW)
```rust
let mut commands = world.commands();
commands.spawn(MyComponent);
world.flush_commands();
```

### Breaking Changes

#### Color System Overhaul
```rust
// OLD (0.13)
Color::rgb(1.0, 0.0, 0.0)
Color::Rgba { r, g, b, a }
Color::BLUE

// NEW (0.14)
Color::srgb(1.0, 0.0, 0.0)
Color::Srgba(Srgba { red, green, blue, alpha })
use bevy::color::palettes::css::BLUE;
```

Color-space-specific types: `LinearRgba`, `Srgba`, `Hsla`, `Oklaba`, `Oklcha`.

#### Direction Types Renamed
```rust
// OLD
Direction2d, Direction3d

// NEW
Dir2, Dir3
```

#### Plane3d Changed
```rust
// OLD: Plane3d was infinite
// NEW: Plane3d is finite; use InfinitePlane3d for the old behavior
```

#### NextState Changed
```rust
// OLD
next_state.set(MyState::Playing); // was NextState(Option<S>)

// NEW
next_state.set(MyState::Playing); // is NextState::Pending(S)
// Check: NextState::Unchanged instead of None
```

#### AppExit Changed to Enum
```rust
// OLD
events.send(AppExit);

// NEW
events.send(AppExit::Success);
events.send(AppExit::Error(code));
```

#### Transform Rotation Requires Dir3
```rust
// OLD
transform.rotate_axis(Vec3::Y, angle);

// NEW
transform.rotate_axis(Dir3::Y, angle);
```

#### Animation Requires AnimationGraph
```rust
// OLD
player.play(clip_handle);

// NEW
let (graph, idx) = AnimationGraph::from_clip(clip);
player.play(idx);
commands.spawn((player, graphs.add(graph)));
```

#### Asset Loader Async
```rust
// OLD: returned BoxedFuture
// NEW: async fn trait methods
impl AssetLoader for MyLoader {
    async fn load<'a>(
        &'a self,
        reader: &'a mut Reader<'_>,
        _settings: &'a (),
        _load_context: &'a mut LoadContext<'_>,
    ) -> Result<Self::Asset, Self::Error> { /* ... */ }
}
```

#### glTF Asset Labels
```rust
// OLD: string-based labels "Scene0"
// NEW: typed labels
GltfAssetLabel::Scene(0)
GltfAssetLabel::Mesh(0)
GltfAssetLabel::Animation(0)
```

#### Reflect Auto-Registers Dependencies
```rust
// OLD
app.register_type::<Data<Blob>>()
   .register_type::<Blob>()
   .register_type::<Vec<u8>>();

// NEW
app.register_type::<Data<Blob>>(); // dependencies auto-registered
```

#### Component Storage Syntax
```rust
// OLD
impl Component for MyComponent {
    type Storage = TableStorage;
}

// NEW
impl Component for MyComponent {
    const STORAGE_TYPE: StorageType = StorageType::Table;
}
```

#### Removed Items
- `WorldCell` — use `SystemState` or `UnsafeWorldCell`
- `Color::as_rgba()`, `Color::set_r()` etc — convert explicitly
- `dynamic_plugins` — compile plugins into binary
- `close_on_esc` system — copy implementation if needed
- `RenderMaterials` → `RenderAssets<PreparedMaterial<T>>`

#### Cargo Feature Changes
- `multi-threaded` → `multi_threaded` (underscore)
- `sysinfo_plugin` now optional in `bevy_diagnostic`
- `FloatOrd` moved from `bevy::utils` to `bevy::math`

### New Features Summary
- Virtual Geometry (meshlet-based, experimental)
- Screen-Space Reflections (deferred only)
- Volumetric Fog & Lighting
- Per-Object Motion Blur
- Filmic Color Grading
- Auto Exposure
- Depth of Field
- PBR Anisotropy
- SMAA Anti-Aliasing
- Visibility Ranges (HLODs)
- Animation Blending with AnimationGraph
- UI Node Border Radius
- BackgroundColor decoupled from UiImage

---

## Bevy 0.14 → 0.15

Released: December 2024

### The Big Change: Required Components Replace Bundles

**ALL built-in bundles are deprecated.** This is the single biggest migration in Bevy history.

#### The Pattern
```rust
// OLD: Bundles
commands.spawn(SpriteBundle {
    sprite: Sprite::default(),
    transform: Transform::default(),
    ..default()
});

// NEW: Required Components
commands.spawn(Sprite::default());
// Transform, Visibility, etc. are automatically inserted
```

#### Defining Required Components
```rust
#[derive(Component, Default)]
#[require(Team, Sprite)]
struct Player { name: String }

// With custom initializers
#[derive(Component)]
#[require(Team(blue_team))]
#[require(Health(|| Health(100.0)))]
struct Player { name: String }

fn blue_team() -> Team { Team::Blue }

// Runtime registration
app.register_required_components::<Bird, Wings>();
app.register_required_components_with::<Wings, FlapSpeed>(|| FlapSpeed::new(1.0/80.0));
```

### Bundle → Required Component Migration Table

| Old Bundle (DEPRECATED) | New Component |
|------------------------|---------------|
| `SpriteBundle` | `Sprite` |
| `NodeBundle` | `Node` |
| `ButtonBundle` | `Button` (with `Node`) |
| `ImageBundle` | `ImageNode` |
| `TextBundle` | `Text` |
| `PbrBundle` | `Mesh3d` + `MeshMaterial3d<StandardMaterial>` |
| `MaterialMeshBundle` | `Mesh3d` + `MeshMaterial3d<M>` |
| `Camera2dBundle` | `Camera2d` |
| `Camera3dBundle` | `Camera3d` |
| `PointLightBundle` | `PointLight` |
| `DirectionalLightBundle` | `DirectionalLight` |
| `SpotLightBundle` | `SpotLight` |
| `AudioBundle` / `AudioSourceBundle` | `AudioPlayer<T>` |
| `SceneBundle` | `SceneRoot` |
| `DynamicSceneBundle` | `DynamicSceneRoot` |
| `SpatialBundle` | `Transform` (requires `GlobalTransform` automatically) |
| `TransformBundle` | `Transform` |
| `VisibilityBundle` | `Visibility` |
| `ScreenSpaceReflectionsBundle` | `ScreenSpaceReflections` |
| `MotionBlurBundle` | `MotionBlur` |
| `DepthOfFieldBundle` | (component-based) |

### Mesh Rendering Changes
```rust
// OLD
commands.spawn(PbrBundle {
    mesh: meshes.add(Cuboid::new(1.0, 1.0, 1.0)),
    material: materials.add(StandardMaterial::default()),
    ..default()
});

// NEW
commands.spawn((
    Mesh3d(meshes.add(Cuboid::new(1.0, 1.0, 1.0))),
    MeshMaterial3d(materials.add(StandardMaterial::default())),
));
```

For 2D:
```rust
// OLD
commands.spawn(MaterialMesh2dBundle { mesh, material, ..default() });

// NEW
commands.spawn((Mesh2d(mesh), MeshMaterial2d(material)));
```

### Handle<T> No Longer a Component
```rust
// OLD: Handle<Mesh>, Handle<Image> etc. were Components
// NEW: Must wrap in semantic types
// Mesh3d(Handle<Mesh>), MeshMaterial3d(Handle<M>), etc.
```

### UI Component Restructuring

#### Style Merged into Node
```rust
// OLD
commands.spawn(NodeBundle {
    style: Style { width: Val::Px(100.), ..default() },
    ..default()
});

// NEW
commands.spawn(Node { width: Val::Px(100.), ..default() });
```

#### UiImage → ImageNode
```rust
// OLD: UiImage
// NEW: ImageNode
```

### Text API Rewrite
```rust
// OLD
commands.spawn(TextBundle {
    text: Text {
        sections: vec![TextSection { value: "Hello".into(), style: TextStyle { .. } }],
        ..default()
    },
    ..default()
});

// NEW
commands.spawn((
    Text::new("Hello"),
    TextFont { font_size: 24.0, ..default() },
    TextColor(Color::WHITE),
));

// Rich text uses child entities
commands.spawn(Text::new("Hello "))
    .with_child((TextSpan::new("world"), TextColor::from(BLUE)));
```

### Camera Simplification
```rust
// OLD
commands.spawn(Camera3dBundle::default());
commands.spawn(Camera2dBundle::default());

// NEW
commands.spawn(Camera3d::default());
commands.spawn(Camera2d::default());
```

### Light Simplification
```rust
// OLD
commands.spawn(PointLightBundle {
    point_light: PointLight { intensity: 1000.0, ..default() },
    transform: Transform::from_xyz(0.0, 5.0, 0.0),
    ..default()
});

// NEW
commands.spawn((
    PointLight { intensity: 1000.0, ..default() },
    Transform::from_xyz(0.0, 5.0, 0.0),
));
```

### Audio Changes
```rust
// OLD
commands.spawn(AudioBundle {
    source: assets.load("music.mp3"),
    settings: PlaybackSettings::LOOP,
});

// NEW
commands.spawn((
    AudioPlayer::new(assets.load("music.mp3")),
    PlaybackSettings::LOOP,
));
```

### Scene Spawning
```rust
// OLD
commands.spawn(SceneBundle { scene: handle, ..default() });

// NEW
commands.spawn(SceneRoot(handle));
```

### API Renames
| Old | New |
|-----|-----|
| `Commands::add` / `Commands::push` | `Commands::queue` |
| `App::observe` | `App::add_observer` |
| `World::init_component` | `World::register_component` |
| `push_children` | `add_children` |
| `Color::linear` | `Color::to_linear` |
| `DebugName` | `NameOrEntity` |
| `ManualEventReader` | `EventCursor` |
| `Events::get_reader()` | `Events::get_cursor()` |

### Entity Access Returns Result
```rust
// OLD: get_entity() returned Option
world.get_entity(e) // Option<EntityRef>

// NEW: returns Result
world.get_entity(e) // Result<EntityRef, Entity>
world.get_entity_mut(e) // Result<EntityMut, EntityFetchError>
```

### New Major Features
- **Entity Picking System** (upstreamed from bevy_mod_picking)
  - UI picking, sprite picking, mesh picking backends
  - Pointer events: `Pointer<Click>`, `Pointer<Over>`, `Pointer<Out>`, etc.
- **Bubbling Observers** — events propagate up entity hierarchies
- **Retained Rendering World** — render world no longer clears every frame
  - `MainEntity` / `RenderEntity` for cross-world tracking
  - `SyncToRenderWorld` marker component
- **Curves API** — `Curve<T>` trait with `EasingCurve`, adapters (map, chain, zip, reverse, repeat, ping_pong)
- **EaseFunction** enum (~30 easing types)
- **Bevy Remote Protocol (BRP)** — JSON-RPC for runtime ECS inspection
- **Gamepads as Entities** — `Gamepad` component instead of resource
- **Cosmic Text** — font shaping, bidirectional text, system fonts
- **UI Box Shadows** — `BoxShadow` component
- **UI Scrolling** — `ScrollPosition` component with `Overflow::scroll()`
- **PartialReflect trait** — split from Reflect for dynamic types
- **Function Reflection** — `into_function()`, `FunctionRegistry`
- **Stable Interpolation & Smooth Following**
- **Custom Cursors**
- **Isometry Types**

### Cargo Feature Changes
- `reflect_functions` feature for function reflection

---

## Bevy 0.15 → 0.16

Released: April 2025

### Entity Relationships (Major New System)

#### Parent → ChildOf
```rust
// OLD (0.15)
commands.spawn_empty().set_parent(parent);
// Parent component, Children component (special-cased)

// NEW (0.16)
commands.spawn(ChildOf(parent));
// ChildOf is a Relationship; Children is a RelationshipTarget
```

#### Accessing Parent
```rust
// OLD
let parent_entity = *parent_component; // Deref

// NEW
let parent_entity = child_of.parent();
```

#### children! Macro (NEW)
```rust
// OLD
commands.spawn(Player).with_children(|p| {
    p.spawn(RightHand).with_children(|p| {
        p.spawn(Glove);
    });
});

// NEW
commands.spawn((
    Player,
    children![
        (RightHand, children![Glove]),
    ],
));
```

#### Despawn Changes
```rust
// OLD
commands.entity(parent).despawn_recursive(); // parent + children
commands.entity(parent).despawn_descendants(); // only children

// NEW
commands.entity(parent).despawn(); // parent + children (default!)
commands.entity(parent).despawn_related::<Children>(); // only children
```

#### ChildBuilder → ChildSpawnerCommands
```rust
// OLD
commands.spawn_empty().with_children(|builder: &mut ChildBuilder| {
    let parent = builder.parent_entity();
    builder.spawn(Component);
});

// NEW
commands.spawn_empty().with_children(|spawner: &mut ChildSpawnerCommands| {
    let parent = spawner.target_entity();
    spawner.spawn(Component);
});
```

### Entity Disabling (NEW)
```rust
commands.entity(entity).insert(Disabled);
// ALL queries now exclude Disabled entities by default
// Use With<Disabled> or Has<Disabled> to include them

// Custom disabling components:
app.register_disabling_component::<MyDisable>();
```

### Immutable Components (NEW)
```rust
#[derive(Component)]
#[component(immutable)]
pub struct MyComponent(pub u32);
// Cannot query &mut MyComponent
// Must insert/replace to modify
```

### Unified Error Handling
```rust
// OLD: panicking APIs
let transform = query.single(); // panics if not exactly one
let [t1, t2] = query.many([e1, e2]); // panics

// NEW: fallible APIs
let transform = query.single()?; // Returns Result
let [t1, t2] = query.get_many([e1, e2])?; // Returns Result

// Systems can return Result
fn move_player(mut query: Query<&mut Transform, With<Player>>) -> Result {
    let mut player = query.single_mut()?;
    player.translation.x += 1.0;
    Ok(())
}
```

### Component Hook Registration Simplified
```rust
// OLD (0.14-0.15)
fn register_component_hooks(hooks: &mut ComponentHooks) {
    hooks.on_add(my_hook);
}

// NEW (0.16)
fn on_add() -> Option<ComponentHook> {
    Some(my_hook)
}
```

### Event Writer Method Renames
```rust
// OLD
writer.send(event);
writer.send_batch(events);

// NEW
writer.write(event);
writer.write_batch(events);
```

### Audio Changes
```rust
// OLD
sink.toggle();
sink.set_volume(0.5);
Volume(1.0)

// NEW
sink.toggle_playback();
sink.set_volume(Volume::Linear(0.5));
Volume::Linear(1.0) // or Volume::Decibels(0.0)
```

### Entity Cloning (NEW)
```rust
#[derive(Component, Clone)]
struct Potion;
commands.entity(potion).clone_and_spawn();
```

### GPU-Driven Rendering (NEW)
Custom materials need bindless annotation:
```rust
#[derive(AsBindGroup)]
pub struct CustomMaterial {
    #[texture(0)]
    #[sampler(1)]
    #[bindless]
    pub texture: Handle<Image>,
}
```

### AssetChanged Query Filter (NEW)
```rust
fn update_aabbs(query: Query<&mut Aabb, With<AssetChanged<Mesh3d>>>) {
    // Triggered when mesh asset itself changes, not just handle
}
```

### Input Focus System
```rust
// OLD: bevy_a11y::Focus
// NEW: bevy_input_focus::InputFocus resource
```

### Text Shadows (NEW)
```rust
commands.spawn((
    Text::new("Hello"),
    TextShadow { offset: Vec2::new(2.0, 2.0), color: Color::BLACK },
));
```

### Cargo Feature Changes
- `shader_format_wesl` — experimental WESL shader support
- `pbr_specular_textures` — specular tint maps
- `track_location` (renamed from `track_change_detection`)
- `no_std` support via `default-features = false`

### no_std Requires Explicit Features
```toml
# If using default-features = false:
bevy = { version = "0.16", default-features = false,
         features = ["std", "async_executor"] }
```

### Removed/Deprecated
- `Parent` component → `ChildOf` relationship
- `Children` component → `Children` relationship target
- `Query::many()` panicking variant
- Old hierarchy APIs requiring specialized commands

---

## Bevy 0.16 → 0.17

Released: September 2025

### Event/Message Split (MAJOR)

The most significant conceptual change. Buffered events are now called **Messages**.

```rust
// OLD (0.16) — buffered events
EventWriter<MyEvent>::write(event)
EventReader<MyEvent>::read()
Events<MyEvent>

// NEW (0.17) — buffered events are now "Messages"
MessageWriter<MyMessage>::write(message)
MessageReader<MyMessage>::read()
Messages<MyMessage>

// The Event trait is now exclusively for observer-triggered events
// The Message trait is for buffered/polled messages
```

#### Event Trait Redesign
```rust
// OLD
trait Event {
    type Traversal: Traversal<Self>;
    const AUTO_PROPAGATE: bool = false;
}

// NEW
trait Event {
    type Trigger<'a>: Trigger<Self>;
}
```

### Observer API: Trigger → On
```rust
// OLD (0.16)
world.add_observer(|trigger: Trigger<GameOver>| {
    let entity = trigger.entity();
});

// NEW (0.17)
world.add_observer(|game_over: On<GameOver>| {
    let entity = game_over.entity;
});
```

### EntityEvent Replaces trigger_targets
```rust
// OLD
#[derive(Event)]
struct Click;
world.trigger_targets(Click, entity);

// NEW
#[derive(EntityEvent)]
struct Click {
    entity: Entity,
}
world.trigger(Click { entity });
```

### Component Lifecycle Events Renamed
```rust
// OLD (0.14-0.16)
app.add_observer(|trigger: Trigger<OnAdd, Player>| {
    info!("Added player {}", trigger.entity());
});

// NEW (0.17)
app.add_observer(|add: On<Add, Player>| {
    info!("Added player {}", add.entity);
});
```

| Old Name | New Name |
|----------|----------|
| `OnAdd` | `Add` |
| `OnInsert` | `Insert` |
| `OnRemove` | `Remove` |
| `OnReplace` | `Replace` |

### Pointer Event Renames
```rust
// OLD
Pointer<Pressed>
Pointer<Released>

// NEW
Pointer<Press>
Pointer<Release>
```

### System Set Naming Convention
All sets must end with `*Systems`:

| Old | New |
|-----|-----|
| `PickSet` | `PickingSystems` |
| `RenderSet` | `RenderSystems` |
| `UiSystem` | `UiSystems` |
| `TransformSystem` | `TransformSystems` |
| `Animation` | `AnimationSystems` |
| `GizmoRenderSystem` | `GizmoRenderSystems` |

### State Management Renames
```rust
// OLD
StateScoped(MyState::Playing)
app.add_state_scoped_event::<MyEvent, MyState>();

// NEW
DespawnOnExit(MyState::Playing)
app.add_event::<MyEvent>().clear_events_on_exit::<MyEvent, MyState>();
```

### bevy_render Split Into Multiple Crates
```rust
// OLD (0.16)
use bevy_render::{Camera, Mesh, Image};

// NEW (0.17) — but usually accessed through bevy:: prelude
use bevy_camera::Camera;
use bevy_mesh::Mesh;
use bevy_image::Image;
```

#### Text2d Relocation
```rust
// OLD: bevy_text::Text2d
// NEW: bevy_sprite::Text2d
```

### Anchor Is Now a Separate Component
```rust
// OLD
Sprite { anchor: Anchor::Center, ..default() }

// NEW
(Sprite::default(), Anchor::CENTER)
// Anchor is a required component with associated constants (not enum variants)
```

### Handle Utilities Renamed
```rust
// OLD
weak_handle!("uuid-string")
handle.clone_weak()

// NEW
uuid_handle!("uuid-string")
handle.clone()  // standard Clone, no weak variant
```

### Timer Method Renames
```rust
// OLD
timer.paused()
timer.finished()

// NEW
timer.is_paused()
timer.is_finished()
```

### Condition Trait Renamed
```rust
// OLD
Condition trait

// NEW
SystemCondition trait
```

### Window Component Split
```rust
// OLD
window.cursor_options.grab_mode = CursorGrabMode::Locked;

// NEW
cursor_options.grab_mode = CursorGrabMode::Locked;
// CursorOptions is now a separate component from Window
```

### EntityRef/EntityMut Default Filter
```rust
// OLD (0.16): automatically included Disabled entities
Query<EntityRef>

// NEW (0.17): must explicitly allow
Query<EntityRef, Allows<Disabled>>
```

### UI Transform Specialization
```rust
// OLD: UI used generic Transform/GlobalTransform
// NEW: UI uses UiTransform and UiGlobalTransform
```

### RenderStartup Schedule (NEW)
```rust
// OLD
fn finish(&self, app: &mut App) {
    let render_app = app.get_sub_app_mut(RenderApp)?;
    render_app.init_resource::<MyRenderResource>();
}

// NEW
fn build(&self, app: &mut App) {
    let render_app = app.get_sub_app_mut(RenderApp)?;
    render_app.add_systems(RenderStartup, init_my_resource);
}
```

### Val Helper Functions (NEW)
```rust
// OLD
Node { width: Val::Px(200.) }
Node { border: UiRect::all(Val::Px(2.)) }

// NEW
Node { width: px(200) }
Node { border: px(2).all() }
// Also: percent(), vw(), vh(), vmin(), vmax()
// Fluent: percent(20).horizontal().with_top(px(10.))
```

### Web Build Requirements
```toml
# Required for WASM builds in 0.17+
getrandom = { version = "0.3", features = ["wasm_js"] }
# And: RUSTFLAGS='--cfg getrandom_backend="wasm_js"'
```

### Assets Methods Return Result
```rust
// OLD: Assets::insert(id, asset)
// NEW: Assets::insert(id, asset)? // Returns Result
```

### System::run Returns Result
```rust
// OLD: system.run(&mut world)
// NEW: system.run(&mut world)? // Returns Result<Out, RunSystemError>
```

### New Major Features
- **Bevy Solari** — raytraced lighting (experimental)
- **Bevy Feathers** — tooling-focused UI widgets (experimental)
- **Headless UI Widgets** — Button, Slider, Scrollbar, Checkbox, RadioButton
- **Hot Patching** — modify Rust systems at runtime via `dx serve --hot-patch`
- **DLSS Support** — NVIDIA deep learning super sampling
- **Tilemap Chunk Rendering** — first-party tilemap support
- **Web Asset Loading** — `http`/`https` features for URL-based assets
- **Reflect Auto-Registration** — no manual `app.register_type::<T>()` needed
- **Entity Spawn Tracking** — `SpawnDetails`, `Spawned` filter
- **ButtonInput<Key>** resource
- **ViewportNode** — render camera to UI node
- **Light Textures** ("cookies") — PointLightTexture, SpotLightTexture, DirectionalLightTexture
- **Component Propagation** — `HierarchyPropagatePlugin<C, F, R>`
- **RealTime-Filtered Environment Maps**

### Cargo Feature Changes (0.17)
- `hotpatching` — system hot-reloading
- `dlss` — DLSS anti-aliasing/upscaling
- `http`, `https` — web asset loading
- `web_asset_cache` — cache downloaded assets
- `experimental_bevy_feathers` — Feathers UI widgets
- `experimental_bevy_ui_widgets` — headless widgets
- `bevy_solari` — raytraced lighting
- `bevy_dev_tools` — frame time graph/dev tools
- `track_location` — entity spawn location tracking

---

## Bevy 0.17 → 0.18

Released: January 2026

### Entity API Restructuring
```rust
// OLD
entity.from_row(row_id)
Entity::row()
EntityDoesNotExistError

// NEW
entity.from_index(index_id)
Entity::index()
EntityNotSpawnedError / InvalidEntityError
```

### Entity Access Returns More Specific Results
```rust
// OLD: entities.get(id) returned Option
// NEW: entities.get(id) returns Result with Ok(Some(loc)), Ok(None), Err(_)

// get_components() returns Result<_, QueryAccessError> instead of Option
```

### AmbientLight Split
```rust
// OLD
app.insert_resource(AmbientLight { brightness: 2000., ..default() });

// NEW
app.insert_resource(GlobalAmbientLight { brightness: 2000., ..default() });
// AmbientLight is now a camera component override
```

### Feature Renames
| Old | New |
|-----|-----|
| `animation` | `gltf_animation` |
| `bevy_sprite_picking_backend` | `sprite_picking` |

### Removed Items
- `SimpleExecutor` — completely removed
- `FontAtlasSets` resource — removed
- `Internal` component — removed
- `Gizmos::cuboid()` → `Gizmos::cube()`

### State Transition Behavior Change
```rust
// OLD: Setting same state did NOT trigger OnEnter/OnExit
next_state.set(current_state); // no-op

// NEW: Setting same state DOES trigger transitions
next_state.set(current_state); // triggers OnExit + OnEnter
next_state.set_if_neq(current_state); // use this for old behavior
```

### UI Component Restructuring
- `BorderRadius` moved from standalone component to field on `Node`
- `LineHeight` is now a separate component
- `ExtractedUiNode::stack_index` → `z_order` (f32)

### Asset System Changes
- Custom asset sources require readers; `AssetSourceBuilder` now takes a reader parameter
- `AssetServer::new()` requires `Arc<AssetSources>`
- `ProcessContext` replaced `asset_bytes` with `asset_reader`
- Short-type-path asset processors (simplified syntax)

### Safe Multi-Component Access (NEW)
```rust
// OLD: unsafe only
let (a, b) = entity.get_components_mut_unchecked::<(&mut A, &mut B)>();

// NEW: safe with runtime checks
let (a, b) = entity.get_components_mut::<(&mut A, &mut B)>()?;
```

### Feature Collections (NEW)
```toml
# High-level feature collections
bevy = { default-features = false, features = ["2d"] }
bevy = { default-features = false, features = ["3d"] }
bevy = { default-features = false, features = ["ui"] }

# Mid-level: API without renderer
bevy = { default-features = false, features = ["2d_api"] }
```

### System Removal (NEW)
```rust
// OLD: only run conditions
system.run_if(should_run_condition)

// NEW: complete removal from schedule
app.remove_systems_in_set(MySet, ScheduleCleanupPolicy::RemoveSetAndSystems);
```

### FullscreenMaterial (NEW)
```rust
impl FullscreenMaterial for MyEffect {
    fn fragment_shader() -> ShaderRef { "my_effect.wgsl".into() }
    fn node_edges() -> Vec<InternedRenderLabel> {
        vec![
            Node3d::Tonemapping.intern(),
            Self::node_label().intern(),
            Node3d::EndMainPassPostProcessing.intern(),
        ]
    }
}
```

### glTF Extension Handler (NEW)
```rust
impl GltfExtensionHandler for CustomHandler {
    // Stateful processing of extension data
    // Can insert components, replace materials, build animation graphs
}
```

### New Features
- **Atmosphere Occlusion & PBR Shading** — procedural atmosphere affects lighting
- **ScatteringMedium** — customizable atmospheres
- **Solari Improvements** — specular, reflections, soft shadows
- **PBR Shading Fixes** — corrected specular and fresnel
- **Standard Widgets** — Popover, MenuPopup, RadioButton/RadioGroup improvements
- **ColorPlane widget** — 2D color picker
- **Automatic Directional Navigation** — gamepad UI navigation
- **Strikethrough/Underline** text components
- **Variable weight fonts** — `FontWeight` field (1-1000)
- **OpenType font features** — ligatures, small caps
- **First-Party Camera Controllers** — `FreeCamera`, `PanCamera`
- **Easy Screenshot/Video Recording** plugins
- **IgnoreScroll** — sticky headers in scrollable UI

---

## Cumulative Pattern Changes

### The Evolution of Entity Spawning (0.13 → 0.18)

```rust
// 0.13: Bundles
commands.spawn(PbrBundle { mesh, material, transform, ..default() });

// 0.14: Same, but hooks/observers available
commands.spawn(PbrBundle { mesh, material, ..default() });

// 0.15: Required components (bundles deprecated)
commands.spawn((Mesh3d(mesh), MeshMaterial3d(material)));

// 0.16: Relationships + children! macro
commands.spawn((
    Mesh3d(mesh),
    MeshMaterial3d(material),
    children![/* child entities */],
));

// 0.17-0.18: Same pattern, stable
commands.spawn((
    Mesh3d(mesh),
    MeshMaterial3d(material),
    children![/* child entities */],
));
```

### The Evolution of Events (0.13 → 0.18)

```rust
// 0.13: Only buffered events
fn reader(mut events: EventReader<MyEvent>) {
    for event in events.read() { /* ... */ }
}
fn writer(mut events: EventWriter<MyEvent>) {
    events.send(MyEvent);
}

// 0.14: Observers added (alongside buffered events)
commands.observe(|trigger: Trigger<MyEvent>| { /* ... */ });
commands.trigger_targets(MyEvent, entity);

// 0.15: Same, but App::observe → App::add_observer
app.add_observer(|trigger: Trigger<MyEvent>| { /* ... */ });

// 0.16: EventWriter::send → EventWriter::write
fn writer(mut events: EventWriter<MyEvent>) {
    events.write(MyEvent);
}

// 0.17: SPLIT — Message (buffered) vs Event (observed)
// Buffered:
fn reader(mut messages: MessageReader<MyMessage>) {
    for msg in messages.read() { /* ... */ }
}
fn writer(mut messages: MessageWriter<MyMessage>) {
    messages.write(MyMessage);
}
// Observed:
app.add_observer(|event: On<MyEvent>| { /* ... */ });
// Trigger → On rename

// 0.18: Same as 0.17
```

### The Evolution of Hierarchy (0.13 → 0.18)

```rust
// 0.13-0.15: Parent/Children special-cased components
commands.spawn(A).with_children(|p| { p.spawn(B); });
let parent = *parent_component; // Deref

// 0.16: ChildOf relationship system
commands.spawn((A, children![B]));
let parent = child_of.parent(); // Method call
commands.entity(e).despawn(); // recursive by default!

// 0.17-0.18: Same relationship system, children! macro expanded
```

### The Evolution of Error Handling (0.13 → 0.18)

```rust
// 0.13-0.15: Panicking APIs
let t = query.single();
let e = world.get_entity(id).unwrap();

// 0.16: Fallible APIs, systems return Result
let t = query.single()?;
fn my_system(q: Query<&T>) -> Result { /* ... */ }

// 0.17-0.18: Even more Result-returning APIs
system.run(&mut world)?;
assets.insert(id, asset)?;
```

### The Evolution of States (0.13 → 0.18)

```rust
// 0.13: Basic states
app.add_state::<GameState>();

// 0.14: ComputedStates, SubStates, StateScoped
app.init_state::<GameState>();
app.add_computed_state::<InGame>();
commands.spawn(StateScoped(GameState::InGame));

// 0.17: StateScoped → DespawnOnExit
commands.spawn(DespawnOnExit(GameState::InGame));

// 0.18: set() triggers transitions even for same state
next_state.set_if_neq(state); // use this for old behavior
```

---

## Outdated Pattern Detection Checklist

Use this checklist to identify code that needs updating. Patterns are listed roughly
in order of how likely they are to appear in real codebases.

### CRITICAL — Will Not Compile

- [ ] Any `*Bundle` type usage (`SpriteBundle`, `PbrBundle`, `Camera3dBundle`, `NodeBundle`, etc.) — removed in 0.15+
- [ ] `Handle<Mesh>` / `Handle<Image>` as component — use `Mesh3d`, `MeshMaterial3d`, etc.
- [ ] `EventWriter::send()` / `EventReader::read()` — renamed to `MessageWriter::write()` / `MessageReader::read()` in 0.17
- [ ] `Trigger<T>` in observers — renamed to `On<T>` in 0.17
- [ ] `OnAdd` / `OnInsert` / `OnRemove` lifecycle events — renamed to `Add` / `Insert` / `Remove` in 0.17
- [ ] `Parent` component — replaced with `ChildOf` in 0.16
- [ ] `Color::rgb()` — use `Color::srgb()` since 0.14
- [ ] `Direction2d` / `Direction3d` — renamed to `Dir2` / `Dir3` in 0.14
- [ ] `Style` component in UI — merged into `Node` in 0.15
- [ ] `UiImage` — renamed to `ImageNode` in 0.15
- [ ] `StateScoped` — renamed to `DespawnOnExit` in 0.17
- [ ] `weak_handle!` — renamed to `uuid_handle!` in 0.17
- [ ] `AmbientLight` as resource — use `GlobalAmbientLight` in 0.18
- [ ] `Entity::row()` — use `Entity::index()` in 0.18

### HIGH — Logic/Behavior Changes

- [ ] `query.single()` without `?` — returns `Result` since 0.16
- [ ] `despawn_recursive()` — `despawn()` is recursive by default since 0.16
- [ ] `world.get_entity()` returns `Option` — returns `Result` since 0.15
- [ ] `timer.paused()` / `timer.finished()` — use `is_paused()` / `is_finished()` since 0.17
- [ ] `next_state.set(x)` for same-state — triggers transitions in 0.18 (use `set_if_neq`)
- [ ] `trigger_targets()` — use `EntityEvent` pattern in 0.17
- [ ] Old system set names without `*Systems` suffix — convention changed in 0.17
- [ ] `sink.toggle()` — use `sink.toggle_playback()` since 0.16
- [ ] `Volume(f32)` — use `Volume::Linear(f32)` since 0.16

### MEDIUM — Deprecated but May Still Compile

- [ ] `App::observe()` — use `App::add_observer()` since 0.15
- [ ] `Commands::add()` / `Commands::push()` — use `Commands::queue()` since 0.15
- [ ] `push_children()` — use `add_children()` since 0.15
- [ ] Manual `app.register_type::<T>()` for non-generic types — auto-registered since 0.17
- [ ] `with_children(|builder: &mut ChildBuilder|)` — use `ChildSpawnerCommands` since 0.16
- [ ] `builder.parent_entity()` — use `spawner.target_entity()` since 0.16
- [ ] `register_component_hooks()` with `ComponentHooks` — simplified in 0.16
- [ ] `Sprite { anchor: Anchor::Center }` — `Anchor` is a separate component since 0.17

### LOW — Style/Best Practice

- [ ] Using `.unwrap()` on query results — prefer `?` with `Result` return
- [ ] Using `Condition` trait name — renamed to `SystemCondition` in 0.17
- [ ] `LoadState::Failed` without error info — has error payload since 0.14
- [ ] `AppExit` without variant — use `AppExit::Success` since 0.14
- [ ] Using `Text` with sections array — use `TextSpan` children since 0.15
- [ ] `SpatialBundle` — just use `Transform` since 0.15
- [ ] `Plugin::finish()` for render init — use `RenderStartup` schedule since 0.17
- [ ] `Val::Px(200.)` — can use `px(200)` helper since 0.17
- [ ] `handle.clone_weak()` — just use `handle.clone()` since 0.17

### Headless/Minimal App Setup Changes

```rust
// 0.13-0.15
App::new().add_plugins(MinimalPlugins)

// 0.16+ (with no_std support)
App::new().add_plugins(MinimalPlugins)
// If default-features = false, must add "std", "async_executor" features

// 0.18: feature collections available
// features = ["2d_api"] gives API without renderer
```

### Cargo.toml Feature Flag Evolution
```toml
# 0.13
bevy = { version = "0.13", features = ["multi-threaded"] }

# 0.14+
bevy = { version = "0.14", features = ["multi_threaded"] }  # underscore!

# 0.16+
bevy = { version = "0.16", default-features = false, features = ["std", "async_executor"] }

# 0.17+
bevy = { version = "0.17", features = ["hotpatching", "http"] }  # new features

# 0.18
bevy = { version = "0.18", features = ["2d", "ui"] }  # feature collections
# "animation" feature renamed to "gltf_animation"
# "bevy_sprite_picking_backend" → "sprite_picking"
```

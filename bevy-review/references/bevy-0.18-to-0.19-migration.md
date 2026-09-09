# Bevy 0.18 → 0.19 Migration Reference

Released: June 2026 (261 contributors, 1185 PRs). Verified against the `v0.19.0` tag of
`github.com/bevyengine/bevy` and the official migration guide at
`https://bevy.org/learn/migration-guides/0-18-to-0-19/`.

This document covers the breaking changes most relevant to ECS/gameplay code review.
For the previous versions, see `bevy-0.13-to-0.18-migration.md`.

---

## 1. Resources Are Now Components (headline ECS change)

`Resource` is now a **subtrait of `Component`**. Verified in source:

```rust
// crates/bevy_ecs/src/resource.rs
pub trait Resource: Component {}
```

Resources are stored as components on singleton entities. This unifies the internals and
means resources can now use component hooks, observers, relationships, and immutability.

### A type can no longer be both a Component and a Resource

```rust
// 0.18 — allowed:
#[derive(Component, Resource)]
struct MyData(f32);

// 0.19 — split into two types:
#[derive(Component)]
struct MyDataComp(f32);

#[derive(Resource)]
struct MyDataRes(f32);
```

### Broad entity queries can now conflict with resource access

Because resources live on entities, queries like `Query<()>`, `Query<Entity>`, and
`Query<EntityMut>` may now conflict with `Res<T>`/`ResMut<T>` in the same system. Filter
them out:

```rust
fn system(entity_query: Query<EntityMut, Without<IsResource>>, res: Res<MyResource>) {}
```

### `ResMut` requires `Mutability = Mutable`

Generic code over resources now needs the bound:

```rust
// 0.18
fn system<R: Resource>(mut res: ResMut<R>) {}
// 0.19
fn system<R: Resource<Mutability = Mutable>>(mut res: ResMut<R>) {}
```

For immutable resources use `World::modify_resource` (or `*_assume_mutable` unsafe variants).

### Non-send resources renamed to "non-send data"

- `App::init_non_send_resource` → `App::init_non_send`
- `App::insert_non_send_resource` → `App::insert_non_send`
- `World::non_send_resource_mut` → `World::non_send_mut`
- Equivalent renames on `UnsafeWorldCell`, `DeferredWorld`, `EntityWorldMut`

### `MapEntities` no longer needs explicit derivation

```rust
// 0.18
#[derive(Resource, MapEntities)]
struct MyResource(#[entities] Entity);
// 0.19 — #[entities] field attribute is enough
#[derive(Resource)]
struct MyResource(#[entities] Entity);
```

### Other resource/world cleanups

- `World::clear_entities` now also clears resources.
- `World::remove_resource_by_id` returns `bool` instead of `Option<()>`.
- `Access` no longer distinguishes components from resources:
  `add_component_read`/`add_resource_read` → `add_read`;
  `add_component_write`/`add_resource_write` → `add_write`;
  `is_components_compatible` → `is_compatible`.

---

## 2. Error Handling

### `DefaultErrorHandler` → `FallbackErrorHandler`

Verified in source (`crates/bevy_ecs/src/error/handler.rs`): `DefaultErrorHandler` is a
deprecated type alias.

```rust
// 0.18
world.insert_resource(DefaultErrorHandler(handler));
// 0.19
world.insert_resource(FallbackErrorHandler(handler));
```

---

## 3. Scheduling & Executors

### `ExecutorKind` removed → executor instances

```rust
// 0.18
schedule.set_executor_kind(ExecutorKind::SingleThreaded);
schedule.set_executor_kind(ExecutorKind::MultiThreaded);

// 0.19
use bevy::ecs::schedule::{SingleThreadedExecutor, MultiThreadedExecutor};
schedule.set_executor(SingleThreadedExecutor::new());
schedule.set_executor(MultiThreadedExecutor::new());
```

### `System::type_id` → `System::system_type`

`System::system_type()` is the new accessor for a system's type id (used to identify a
system by its function type). Prefer it over `type_id()`.

### `SystemParam` validation timing

Validation now occurs during data fetching rather than system setup. Only matters for
custom `SystemParam` implementations.

---

## 4. Observers

### Observers now support run conditions

Observers can be gated with chainable `.run_if(...)` — works with `add_observer()`,
entity `.observe(...)`, and the `Observer` builder. Verified in observer tests.

```rust
app.add_observer(on_hit.run_if(game_running));
commands.entity(e).observe(on_click.run_if(in_state(AppState::Menu)));
```

### Lifecycle observers expose archetypes

`EntityComponentsTrigger` gained `old_archetype` and `new_archetype` fields:

```rust
// 0.18
let EntityComponentsTrigger { components } = trigger;
// 0.19
let EntityComponentsTrigger { components, old_archetype, new_archetype } = trigger;
// or destructure with `..`
```

---

## 5. Relationships

### Self-referential relationships (opt-in)

Relationships can now point an entity at itself when you opt in with
`allow_self_referential`, enabling semantic relationships like `Likes(self)`.

```rust
#[derive(Component)]
#[relationship(relationship_target = LikedBy, allow_self_referential)]
struct Likes(Entity);
```

Without the attribute, a self-referential relationship still errors (the previous default).

---

## 6. Commands & Queries (new capabilities to recommend)

### Delayed commands

```rust
commands.delayed().secs(1.0).spawn(Explosion);
// chainable; no built-in cancellation — embed the originating Entity if you need to cancel
```

### Contiguous (SIMD-friendly) query access

`Query::contiguous_iter()` / `contiguous_iter_mut()` return `Ok` only for dense queries
(table storage, no archetype-disrupting filters), giving bulk array access. Pair with
`bypass_change_detection()` for the fastest path. ~13% faster normal iteration, up to ~3x
with AVX2.

### `Ref<T>` is now `Clone + Copy`

`Ref<T>::clone()` now returns another `Ref<T>` (cheap copy of the reference), **not** a
clone of the inner `T`. To clone the inner value: `(*r).clone()` / `r.as_ref().clone()`.

---

## 7. Scene System Renamed → `bevy_world_serialization`

The old reflection-based scene crate was renamed to make room for the new BSN
("Bevy Scene Notation") system. **`bevy_scene` is now the BSN crate** (`bsn!` macro,
`Scene`, `Template`), while the old serialize/deserialize-a-`World` types moved to the new
`bevy_world_serialization` crate (both crates exist at `v0.19.0`).

| 0.18 (`bevy_scene`) | 0.19 (`bevy_world_serialization`) |
|---|---|
| `Scene` | `WorldAsset` |
| `SceneRoot` | `WorldAssetRoot` |
| `DynamicScene` | `DynamicWorld` |
| `DynamicSceneBuilder` | `DynamicWorldBuilder` |
| `SceneSpawner` | `WorldInstanceSpawner` |
| `SceneLoader` | `WorldAssetLoader` |
| `SceneFilter` | `WorldFilter` |

```rust
// 0.18
commands.spawn(SceneRoot(asset_server.load("scene.gltf#Scene0")));
// 0.19
commands.spawn(WorldAssetRoot(asset_server.load("scene.gltf#Scene0")));
```

`DynamicWorldBuilder::from_world` now also takes a `&TypeRegistry`.

> Note: `SceneRoot`/`Scene` for glTF scene instances are extremely common. Flag old names
> but confirm against the project's actual import paths — the BSN `Scene` reuses the name.

---

## 8. Cargo Features

### Default features changed; audio is now explicit

Root `Cargo.toml` at `v0.19.0`: `default = ["2d", "3d", "ui", "audio"]`.

- **Audio is no longer implied by `2d`/`3d`/`ui`** — enable the `audio` feature explicitly
  if you turn defaults off.
- `audio` pulls in `bevy_audio` + `vorbis`. Per-format features were reorganized (rodio
  0.22): `vorbis`, `wav`, `mp3`, `flac`, `aac`, and `audio-all-formats`.
- `bevy_window` → moved under `common_api`; `bevy_input_focus` → `ui_api`;
  `custom_cursor` → `default_platform`. If you relied on `default_app`, add these
  explicitly.
- `bevy_picking` no longer pulls in `bevy_input_focus`; use the `ui_picking` feature for UI
  picking.

```toml
# 0.19 — typical headless/server: opt back into only what you need
bevy = { version = "0.19", default-features = false, features = ["bevy_state", "bevy_log"] }
# 0.19 — full game with audio (audio must be listed; not implied by 2d/3d/ui)
bevy = { version = "0.19", features = ["3d", "audio"] }
```

---

## 9. Text & Font (cosmic-text → parley)

If the project renders text, the font system was rewritten on `parley`:

- `Font::try_from_bytes(bytes).unwrap()` → `Font::from_bytes(bytes)` (no longer fallible).
- `TextFont.font` is now `FontSource` (enum: `Handle`/`Family`/`Monospace`/...). Use
  `asset_server.load("font.ttf").into()`.
- `TextFont.font_size` is now `FontSize` (enum: `Px`, `Vw`, `Vh`, `VMin`, `VMax`, `Rem`):
  `font_size: FontSize::Px(35.)`.
- `TextLayout::new_with_justify`/`new_with_linebreak`/`new_with_no_wrap` →
  `TextLayout::justify`/`linebreak`/`no_wrap`.
- New: `RemSize` resource, `LetterSpacing` component, variable-font `weight`/`width`/`style`
  on `TextFont`, and `EditableText` for text input.
- `PositionedGlyph::span_index` → `section_index`.

---

## 10. Rendering (only if the project has rendering code)

- **Render graph is now systems, not nodes**: the node/`RenderLabel`-trait API is replaced
  by systems on the `Core2d`/`Core3d` schedules in the render world. Custom render nodes
  need rewriting.
- HDR moved from `bevy_render` to `bevy_camera`; use `ExtractedCamera::hdr`.
  `ViewTarget::TEXTURE_FORMAT_HDR` deprecated → `ExtractedView::target_format`.
- `Atmosphere` is now entity-based and lives in `bevy_light`; `Atmosphere::earthlike` →
  `Atmosphere::earth`; `AtmosphereSettings.scene_units_to_m` replaced by a `Transform` scale.
- `Skybox` moved to `bevy_light`; `Skybox.image` is now `Option<Handle<Image>>`.
- New `bevy_material` crate: `AlphaMode`, `OpaqueRendererMethod`, `MaterialProperties`, etc.
  moved out of `bevy_pbr`/`bevy_render`.
- glTF materials load as `Handle<GltfMaterial>`; the `StandardMaterial` is at the
  `#Material0/std` sub-path. `bevy_gltf` no longer depends on `bevy_pbr`.
- `WgpuSettingsPriority::Compatibility` → `WgpuSettingsPriority::WebGPU`.
- New `RenderErrorHandler` resource + `RenderErrorPolicy` for typed GPU error recovery.

---

## 11. Misc renames / behavior changes

- UI: `Core`-prefix dropped from widgets (`CoreScrollbarThumb` → `ScrollbarThumb`, etc.);
  `UiWidgetsPlugins`/`InputDispatchPlugin` now in `DefaultPlugins` (remove manual adds);
  `InputFocus` fields are private — use `.get()`/`.set()`/`.clear()`.
- `World::entities_allocator` → `World::entity_allocator` (and `_mut`).
- `AssetPath::get_full_extension` returns `Option<&str>` (was `Option<String>`).
- `image.pixel_bytes(coords)` returns `Result<_, TextureAccessError>` (was `Option`).
- `bevy_reflect` reorganized into `array`/`enums`/`list`/`map`/`set`/`structs`/`tuple`/
  `tuple_struct` modules — update `use` paths.
- `rand` updated to 0.10: `RngCore` → `Rng`, old `Rng` → `RngExt`.
- Web: dropping a `Task<T>` now cancels it — call `Task::detach()` for the old fire-and-forget
  behavior.

---

## Outdated-pattern detection checklist (0.18 → 0.19)

- [ ] `#[derive(Component, Resource)]` on one type — split into two types (Resource is now a Component).
- [ ] `Query<()>` / `Query<Entity>` / `Query<EntityMut>` alongside `Res`/`ResMut` — add `Without<IsResource>`.
- [ ] `fn f<R: Resource>(mut r: ResMut<R>)` — add `Resource<Mutability = Mutable>` bound.
- [ ] `init_non_send_resource` / `insert_non_send_resource` / `non_send_resource_mut` — drop the `_resource`.
- [ ] `#[derive(.., MapEntities)]` — remove; the `#[entities]` field attribute suffices.
- [ ] `DefaultErrorHandler` — renamed to `FallbackErrorHandler`.
- [ ] `set_executor_kind(ExecutorKind::..)` — use `set_executor(SingleThreadedExecutor::new())` etc.
- [ ] `SceneRoot` / `Scene` / `DynamicScene` / `SceneSpawner` for serialized scenes — moved to
      `bevy_world_serialization` as `WorldAssetRoot` / `WorldAsset` / `DynamicWorld` / `WorldInstanceSpawner`.
- [ ] Cargo: `default-features = false` build that assumed audio came with `2d`/`3d`/`ui` — add `audio`.
- [ ] `Font::try_from_bytes(..).unwrap()` — use `Font::from_bytes(..)`.
- [ ] `TextFont { font_size: 35., .. }` — use `FontSize::Px(35.)`; `font: handle.into()`.
- [ ] `ref_val.clone()` expecting an inner-`T` clone — `Ref<T>` is now `Copy`; use `(*ref_val).clone()`.
- [ ] Custom render-graph `Node`/`RenderLabel` impls — render graph is now systems on `Core2d`/`Core3d`.
</content>
</invoke>

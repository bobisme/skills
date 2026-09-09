---
name: bevy-review
description: Thorough Bevy ECS code review for idiomatic, performant, maintainable, and up-to-date Bevy 0.19 patterns. Checks systems, components, events/messages, plugins, bundles, cargo config, scheduling, queries, resources, and observers. Recommends concrete refactoring suggestions. Use when reviewing Bevy game code, auditing ECS architecture, or ensuring code uses the latest Bevy 0.19 APIs instead of deprecated patterns. Triggers include "bevy review", "review bevy code", "check bevy patterns", "audit ECS", "bevy code review", "check for deprecated bevy".
---

# Bevy Code Review

Conduct a thorough review of Bevy ECS code for idiomatic structure, performance, maintainability, and correct use of Bevy 0.19 APIs. Flag deprecated patterns from older Bevy versions (0.13-0.18) and recommend concrete refactoring.

> **Bevy 0.19 was released June 2026.** The biggest ECS change is that **`Resource` is now a subtrait of `Component`** (resources live on singleton entities). Other notable changes: `DefaultErrorHandler` → `FallbackErrorHandler`, `ExecutorKind` removed, observers gained run conditions, the serialized-scene crate was renamed to `bevy_world_serialization`, and audio is no longer implied by the `2d`/`3d`/`ui` features. See `references/bevy-0.18-to-0.19-migration.md` for the full verified delta.

## Reference Materials

This skill includes verified reference examples in `references/` (relative to this SKILL.md):

- `bevy-0.18-to-0.19-migration.md` — **Verified 0.18→0.19 delta** (Resources-as-Components, error-handler/executor renames, observer run conditions, scene-crate rename, feature-flag changes, text/parley rewrite). Read this first when checking 0.19 compliance.
- `bevy-0.18-api-reference.md` — Verified base API reference with migration cheat sheet (0.13→0.18). The Event/Message split, camera, mesh, color, input, and scheduling APIs documented here are unchanged in 0.19.
- `observers.rs` — Observer pattern: `On<E>`, `EntityEvent`, `commands.trigger()`, run conditions
- `message.rs` — Buffered messages: `MessageWriter`/`MessageReader`/`MessageMutator`, ordering
- `component_hooks.rs` — Component lifecycle hooks: `on_add`, `on_insert`, `on_discard`, `on_remove`
- `relationships.rs` — Entity relationships: `#[relationship]`/`#[relationship_target]`, traversal
- `custom_schedule.rs` — Custom schedules: `ScheduleLabel`, `MainScheduleOrder`
- `parallel_query.rs` — `par_iter_mut()`, `BatchingStrategy`
- `fallible_params.rs` — `Single<T>`, `Option<Single<T>>`
- `change_detection.rs` — `Changed<T>`, `Added<T>`, `Ref<T>`
- `run_conditions.rs` — `.run_if()`, custom conditions
- `bevy-0.13-to-0.18-migration.md` — Complete version-by-version migration guide with outdated pattern detection checklist (covers everything through 0.18)

When unsure about correct 0.19 API usage, read the relevant reference file before making recommendations.

## How to Run This Review

### 1. Discover Bevy Code

Find all relevant files:

```bash
# Find all Rust source files
# Use Glob: "**/*.rs"

# Find all Cargo.toml files to check bevy dependency config
# Use Glob: "**/Cargo.toml"
```

Read the project's AGENTS.md or README for architecture context before reviewing.

### 2. Check Cargo Configuration

Read every `Cargo.toml` that references bevy. Verify:

- **Version**: Must be `0.19` (or `0.19.x`). Flag any older version.
- **Default features**: Should use `default-features = false` with explicit feature selection for headless/server builds. Using `default-features = true` pulls in rendering, windowing, audio — wasteful for servers. In 0.19 the default feature set is `["2d", "3d", "ui", "audio"]`.
- **Audio is no longer implied by `2d`/`3d`/`ui` (0.19 change)**: If a build turns defaults off and still expects audio, it must list the `audio` feature explicitly. Flag code that uses `bevy_audio` / `AudioPlayer` without the `audio` feature enabled. Per-format features were reorganized (rodio 0.22): `vorbis`, `wav`, `mp3`, `flac`, `aac`, `audio-all-formats`.
- **Relocated default features (0.19)**: `bevy_window` moved under `common_api`, `bevy_input_focus` under `ui_api`, `custom_cursor` under `default_platform`. A `default-features = false` build that relied on `default_app` must add these back explicitly. `bevy_picking` no longer pulls in `bevy_input_focus` — use `ui_picking` for UI picking.
- **Feature flags to check**:
  - `bevy_state` — needed if using `States`
  - `bevy_log` — needed for `info!`, `warn!`, etc.
  - `bevy_remote` — needed for BRP (Bevy Remote Protocol) dev tools
  - `bevy_render`, `bevy_pbr`, `bevy_sprite`, `bevy_ui` — only for rendering builds, never for headless
  - `audio` — needed for any `bevy_audio` use (not implied by 2d/3d/ui since 0.19)
  - `async_executor` — needed for async task pools
  - `serialize` — needed if using reflection-based serialization
- **Workspace dependencies**: Bevy should be defined once in `[workspace.dependencies]` and inherited. Flag duplicate version specs.
- **Resolver**: Must be `resolver = "3"` for Rust edition 2024.
- **Stub crates**: Check for `[patch.crates-io]` entries that stub out rendering crates for headless builds — this is a valid pattern.

### 3. Review Components

Search for `#[derive(Component)]` and `#[derive(Bundle)]`.

#### Deprecated: `#[derive(Bundle)]`

Bundles are **deprecated since Bevy 0.15** and should be replaced with required components.

**Old pattern (flag this):**
```rust
#[derive(Bundle)]
struct UnitBundle {
    unit: UnitComponent,
    position: Position,
    health: Health,
    velocity: Velocity,
}
```

**Recommended replacement:**
```rust
#[derive(Component)]
#[require(Position, Health, Velocity)]
struct UnitComponent { /* ... */ }

// Spawning is now simpler:
commands.spawn(UnitComponent::new(kind));
// Position, Health, Velocity auto-inserted with defaults

// For custom initial values, add them explicitly:
commands.spawn((
    UnitComponent::new(kind),
    Position::new(x, y),
    Health::new(100, 100),
));
```

**Review checklist for components:**
- [ ] No `#[derive(Bundle)]` anywhere — use `#[require(...)]` on the primary component instead
- [ ] Required components have sensible `Default` implementations (required by `#[require]`)
- [ ] Components are small and focused — no god-components with 10+ fields
- [ ] Marker components (zero-size types) used for filtering where appropriate
- [ ] `#[derive(Component)]` uses correct storage type — `Table` (default) for frequently queried, `SparseSet` for rarely-present components: `#[component(storage = "SparseSet")]`
- [ ] Components that are always added together use `#[require]` to express that relationship
- [ ] No unnecessary `Clone` derives on components with large data (use `Handle<T>` or `Entity` references)

### 4. Review Events and Messages

Bevy 0.17/0.18 split the old event system into two concepts (unchanged in 0.19). This remains the **most common source of outdated patterns** in code written against older Bevy.

#### Events (observer-based, immediate)

```rust
#[derive(Event)]
struct UnitDied { entity: Entity }

// Register observer:
app.add_observer(|trigger: On<UnitDied>, mut commands: Commands| {
    commands.entity(trigger.target()).despawn();
});

// Trigger:
commands.trigger(UnitDied { entity });
// Or target a specific entity:
commands.trigger_targets(UnitDied { entity }, entity);
```

Use events + observers when:
- The response should happen **immediately** (same frame, inline)
- It's a one-to-one or one-to-few notification
- You need entity-targeted responses (e.g., "when this entity dies")
- The action is a side-effect (despawn, play sound, spawn particles)

**0.19: observers now support run conditions.** Gate an observer with chainable `.run_if(...)` — works with `add_observer()`, entity `.observe()`, and the `Observer` builder. Recommend this instead of an early-return guard inside the observer body:

```rust
// Instead of `if !game_running { return }` at the top of the observer:
app.add_observer(on_hit.run_if(game_running));
commands.entity(e).observe(on_click.run_if(in_state(AppState::Playing)));
```

Also in 0.19: lifecycle observers' `EntityComponentsTrigger` gained `old_archetype`/`new_archetype` fields — destructuring it by fields needs `..` or the new fields.

#### Messages (buffered, polled — replaces old EventReader/EventWriter)

```rust
#[derive(Message)]
struct DamageDealt { amount: i32, target: Entity }

fn deal_damage(mut writer: MessageWriter<DamageDealt>) {
    writer.write(DamageDealt { amount: 10, target: e });
}

fn process_damage(mut reader: MessageReader<DamageDealt>) {
    for msg in reader.read() {
        // handle damage
    }
}
```

Use messages when:
- Multiple systems produce the same type of data per frame
- A system needs to batch-process all occurrences
- Ordering matters (writer runs before reader via `.chain()` or system sets)
- It's the classic "event bus" pattern

#### What to flag:

- [ ] **`EventReader<E>`** — does not exist in 0.18. Replace with `MessageReader<E>` or observer `On<E>`
- [ ] **`EventWriter<E>`** — does not exist in 0.18. Replace with `MessageWriter<E>` or `commands.trigger(e)`
- [ ] **`app.add_event::<E>()`** — does not exist in 0.18. Messages auto-register. Observers use `app.add_observer()`
- [ ] **`#[derive(Event)]` used with `MessageReader`** — should be `#[derive(Message)]` for buffered pattern
- [ ] **`MessageWriter::send()`** — method is `write()`, not `send()`
- [ ] **Observers used for batch processing** — if an observer iterates over many items per frame, a Message + system is more appropriate
- [ ] **Messages without ordering** — writer and reader systems must be ordered (`.chain()`, `.before()`/`.after()`, or system sets)
- [ ] **Missing `app.add_message::<T>()`** — messages require explicit registration in plugin `build()`. Without it, `MessageWriter` writes succeed silently but `MessageReader` never sees anything. This is the most common silent failure in Bevy 0.18. Grep for every `#[derive(Message)]` type and verify each has a corresponding `add_message` call in a plugin.

### 5. Review Systems

#### System Function Signatures

Check for idiomatic system parameter usage:

- [ ] **Queries**: Use `&T` (read) vs `&mut T` (write) correctly. Don't take `&mut` when only reading.
- [ ] **Query filters**: Use `With<T>` / `Without<T>` in the filter position (second generic), not `Option<&T>` when you only need existence checks.
- [ ] **`Single`**: Prefer `Single<&T>` / `Single<&mut T>` system params over `query.single()` for singleton queries. `Single` is more ergonomic and idiomatic — if the invariant fails, the default error handler logs a warning and skips the system (safe for game loops). Use `query.single()?` with `-> Result` only when you need custom error handling in the system body itself.
- [ ] **`Option<Single<&T>>`**: Use when 0-or-1 matches is a valid state, not an error.
- [ ] **Resource access**: Prefer `Res<T>` over `ResMut<T>` when not mutating. Don't hold `ResMut` when only reading — it blocks parallel execution.
- [ ] **Commands vs direct world access**: Systems should use `Commands` for deferred mutations (spawn/despawn/insert). Only use `&mut World` exclusive systems when immediate world access is truly needed.
- [ ] **System complexity**: Systems should do one thing. A system that reads input AND moves units AND checks combat is doing too much. Split into focused systems with proper ordering.
- [ ] **No `.unwrap()`**: Use `.expect("reason")`, `?` (in exclusive systems), or handle the `None`/`Err` case.

#### Query Best Practices

```rust
// GOOD: Minimal query, only what's needed
fn movement(mut query: Query<(&mut Position, &Velocity), With<UnitComponent>>) { }

// BAD: Fetching components not used in this system
fn movement(mut query: Query<(&mut Position, &Velocity, &Health, &Owner, &AttackStats)>) { }

// GOOD: Use Changed<T> filter to only process modified components
fn on_health_change(query: Query<(Entity, &Health), Changed<Health>>) { }

// GOOD: Use Added<T> for newly-inserted components
fn on_spawn(query: Query<Entity, Added<UnitComponent>>) { }
```

**Flag these query anti-patterns:**
- [ ] Queries that fetch more components than the system body uses
- [ ] Missing `Changed<T>` / `Added<T>` filters where the system only cares about changes
- [ ] `Query::iter()` when `Query::par_iter()` would be safe and beneficial (no mutation dependencies, large entity counts)
- [ ] Nested query iteration (O(n*m)) without `QueryState` or lookup tables
- [ ] `query.get(entity).unwrap()` — use `.get(entity).expect("reason")` or handle the error
- [ ] `query.iter().for_each(|..| { commands.spawn(..) })` — fine but be aware of deferred execution timing

#### System Ordering and Scheduling

- [ ] Systems that read messages must be ordered after the system that writes them
- [ ] Systems within the same `SystemSet` have **no guaranteed order** unless explicitly ordered with `.before()` / `.after()` / `.chain()`
- [ ] Verify that custom schedules are configured with explicit set ordering (like `SimSchedule` with `SimSet`)
- [ ] `FixedUpdate` schedule: use for physics/sim tick if not using a custom schedule. Systems here run at a fixed timestep.
- [ ] Don't put rendering systems in gameplay schedules and vice versa
- [ ] **`schedule.set_executor_kind(ExecutorKind::..)`** — removed in 0.19. `ExecutorKind` is gone; pass an executor instance: `schedule.set_executor(SingleThreadedExecutor::new())` / `MultiThreadedExecutor::new()`.
- [ ] **`System::type_id()`** — use `System::system_type()` in 0.19 to identify a system by its function type.

#### System Ambiguity Detection

Two systems in the same schedule that access the same component (at least one mutably) with no ordering constraint are **ambiguous**. In a deterministic sim, ambiguity = nondeterminism bug.

**Check for:**
- [ ] Two `&mut T` queries on the same component in unordered systems
- [ ] One `Res<T>` and one `ResMut<T>` on the same resource in unordered systems
- [ ] `MessageWriter<T>` and `MessageReader<T>` for the same `T` without ordering

**Recommend enabling ambiguity detection** in custom schedules for deterministic sims:
```rust
use bevy::ecs::schedule::LogLevel;

schedule.set_build_settings(ScheduleBuildSettings {
    ambiguity_detection: LogLevel::Warn, // or Error to hard-fail
    ..default()
});
```

This logs (or panics on) any unordered system pairs with conflicting access. Essential for catching determinism bugs at startup rather than in production.

#### Command Flush Timing (`apply_deferred`)

`Commands` (spawn, despawn, insert, remove) are **deferred** — they don't take effect until the next sync point. In Bevy 0.18, sync points are automatically inserted between systems that have an explicit ordering relationship (`.before()`/`.after()`/`.chain()`), but **NOT between unordered systems within the same set**.

This means:
```rust
// System A spawns a unit
fn spawn_unit(mut commands: Commands) {
    commands.spawn(UnitComponent::new(UnitKind::Worker));
}

// System B queries for new units — WILL NOT SEE units spawned by A
// unless A and B have an ordering constraint
fn count_units(query: Query<&UnitComponent>) {
    // If A and B are unordered in the same set, this may run before A's commands flush
}
```

**Check for:**
- [ ] System B queries for entities/components that system A spawns/inserts in the same tick, without explicit ordering between A and B
- [ ] Systems that `despawn()` an entity while another unordered system still queries it
- [ ] Systems that `insert()` a component that another system uses `Added<T>` to detect — the `Added` filter only works after the command flushes

**In custom schedules for deterministic sims**, this is especially critical — every spawn/despawn/insert must be visible to downstream systems in the correct order. Verify the system set chain guarantees flush points between sets (Bevy inserts `apply_deferred` between chained sets automatically).

### 6. Review Plugins

#### Plugin Structure

```rust
pub struct MyPlugin;

impl Plugin for MyPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<MyResource>()
           .add_systems(Update, (system_a, system_b).chain())
           .add_observer(|trigger: On<MyEvent>| { /* ... */ });
    }
}
```

**Review checklist:**
- [ ] Each plugin is focused — one domain/feature per plugin
- [ ] Plugins register their own resources, systems, messages, and observers
- [ ] Plugin does not depend on registration order with other plugins (use system sets for ordering)
- [ ] No `fn finish()` abuse — `finish` is for render pipeline setup, not general initialization
- [ ] Plugin groups (`PluginGroup`) used to bundle related plugins
- [ ] Configurable plugins use builder pattern or `impl Plugin for MyPlugin { fn build(&self, ..) }` with fields
- [ ] Test plugins can replace production plugins cleanly (no hidden global state)

#### Plugin Anti-patterns

- [ ] **God plugin**: One plugin that registers everything. Split into focused domain plugins.
- [ ] **Hidden coupling**: Plugin A's systems depend on Plugin B's resources but this isn't documented or enforced
- [ ] **Schedule pollution**: Plugin adds systems to wrong schedule (e.g., sim logic in `Update` instead of custom sim schedule)
- [ ] **Resource initialization in systems**: Resources should be `init_resource` or `insert_resource` in plugin `build()`, not created lazily in systems (unless there's a good reason)

### 7. Review Resources

#### Resources Are Now Components (0.19)

In Bevy 0.19, `Resource` is a **subtrait of `Component`** (`pub trait Resource: Component {}`). Resources are stored as components on singleton entities. Implications to flag:

- [ ] **`#[derive(Component, Resource)]` on the same type** — no longer allowed. A type is either a Component or a Resource, not both. Split into two types.
- [ ] **`Query<()>` / `Query<Entity>` / `Query<EntityMut>` next to `Res<T>`/`ResMut<T>` in one system** — these broad queries can now conflict with resource access and fail the ambiguity/conflict check. Add `Without<IsResource>` to the query filter.
- [ ] **Generic resource code** — `ResMut<R>` now needs `R: Resource<Mutability = Mutable>`. For immutable resources use `World::modify_resource`.
- [ ] **Non-send API** — `init_non_send_resource`/`insert_non_send_resource`/`non_send_resource_mut` lost the `_resource` segment: `init_non_send`/`insert_non_send`/`non_send_mut`.
- [ ] **`#[derive(.., MapEntities)]`** — no longer needed; the `#[entities]` field attribute alone is enough.
- [ ] Upside to recommend: resources can now use component hooks, observers, relationships, and `#[component(immutable)]` — useful for config resources that should never change after init.

#### General Resource Review

- [ ] Resources have `#[derive(Resource)]` (required since Bevy 0.14)
- [ ] Resources that are always present use `init_resource::<T>()` (requires `Default`) or `insert_resource(T { .. })`
- [ ] Resources that may not exist are accessed via `Option<Res<T>>` or `Option<ResMut<T>>`
- [ ] Large resources that change rarely: consider using `DetectChanges` trait (`is_changed()`, `is_added()`) to skip work
- [ ] No global mutable state outside ECS — all shared state should be Resources, not `static mut` or `lazy_static`
- [ ] Config resources are immutable after initialization (use `Res<T>`, never `ResMut<T>` in gameplay systems)

### 8. Review Rendering Code (if applicable)

Only check rendering crates/modules, skip for headless-only code.

#### Mesh and Material Patterns (0.18)

```rust
// CORRECT:
commands.spawn((
    Mesh3d(meshes.add(Capsule3d::default())),
    MeshMaterial3d(materials.add(StandardMaterial { .. })),
    Transform::from_xyz(0.0, 1.0, 0.0),
));
```

**Flag these deprecated patterns:**
- [ ] `PbrBundle`, `MaterialMeshBundle`, `SpriteBundle`, `Camera3dBundle`, `Camera2dBundle` — all bundles removed, use component tuples
- [ ] `Color::rgb()` / `Color::rgba()` — use `Color::srgb()` / `Color::srgba()`
- [ ] `Color::RED` — use `Srgba::RED` or `Color::from(Srgba::RED)`
- [ ] `OrthographicProjection { .. Default::default() }` — use `OrthographicProjection::default_2d()` or `default_3d()`
- [ ] `WindowDescriptor` — use `Window` struct directly in `WindowPlugin`
- [ ] `WindowResolution` from f32 — takes u32 since 0.18: `WindowResolution::new(1280, 720)`

#### Scene Loading Renamed (0.19)

The reflection-based scene crate was renamed to `bevy_world_serialization` to free up `bevy_scene` for the new BSN (`bsn!`) system. Flag the old serialized-scene types — but confirm against the project's actual imports, since the new BSN `Scene` reuses the name:

| 0.18 (`bevy_scene`) | 0.19 (`bevy_world_serialization`) |
|---|---|
| `SceneRoot(handle)` | `WorldAssetRoot(handle)` |
| `Scene` | `WorldAsset` |
| `DynamicScene` | `DynamicWorld` |
| `DynamicSceneBuilder` | `DynamicWorldBuilder` (now also takes `&TypeRegistry`) |
| `SceneSpawner` | `WorldInstanceSpawner` |
| `SceneFilter` | `WorldFilter` |

```rust
// 0.18: commands.spawn(SceneRoot(asset_server.load("level.gltf#Scene0")));
// 0.19:
commands.spawn(WorldAssetRoot(asset_server.load("level.gltf#Scene0")));
```

#### Other 0.19 Rendering Changes (flag only if rendering code exists)

- [ ] **Custom render-graph `Node` / `RenderLabel` impls** — the render graph is now systems on the `Core2d`/`Core3d` schedules in the render world. Node-based custom passes need rewriting.
- [ ] `Hdr` moved to `bevy_camera`; read it via `ExtractedCamera::hdr`. `ViewTarget::TEXTURE_FORMAT_HDR` deprecated → `ExtractedView::target_format`.
- [ ] `Skybox` moved to `bevy_light`; `Skybox.image` is now `Option<Handle<Image>>`.
- [ ] `Atmosphere` moved to `bevy_light`, is now entity-based; `Atmosphere::earthlike` → `Atmosphere::earth`.
- [ ] glTF materials load as `Handle<GltfMaterial>`; `StandardMaterial` is at the `#Material0/std` sub-path. New `bevy_material` crate holds `AlphaMode`, `OpaqueRendererMethod`, etc.
- [ ] `WgpuSettingsPriority::Compatibility` → `WgpuSettingsPriority::WebGPU`.

#### Camera Setup (0.18)

```rust
// 2D camera:
commands.spawn(Camera2d);

// 3D camera with custom projection:
commands.spawn((
    Camera3d::default(),
    Projection::Orthographic(OrthographicProjection {
        scaling_mode: ScalingMode::Fixed { width: 1920.0, height: 1080.0 },
        ..OrthographicProjection::default_3d()
    }),
));
```

#### Post-Processing (0.18)

- [ ] Use `FullscreenMaterial` trait for simple post-processing (requires `Component + ExtractComponent + Clone + Copy + ShaderType + Default`)
- [ ] Manual render graph nodes use `ViewNode` + `ViewNodeRunner`
- [ ] Render graph labels use `.intern()` for `InternedRenderLabel`

### 9. Review Input Handling (if applicable)

- [ ] `ButtonInput<KeyCode>` not `Input<KeyCode>` (renamed in 0.15)
- [ ] `KeyCode::KeyW` not `KeyCode::W` (web-standard naming since 0.15)
- [ ] `MouseButton::Left` not `MouseButton::Left` (unchanged but verify)
- [ ] Gamepad API: `Gamepad` resource, not old `Gamepad` entity approach

### 10. Performance Review

#### ECS Performance

- [ ] **Archetype fragmentation**: Too many unique component combinations creates archetype sprawl. Group commonly-used-together components.
- [ ] **Query over-fetching**: Don't fetch components you don't use — it wastes cache lines.
- [ ] **Changed/Added filters**: Use them to skip unchanged entities.
- [ ] **SparseSet storage**: Use for components added/removed frequently (e.g., status effects, timers). Table storage (default) is better for components that persist.
- [ ] **`par_iter()`**: Use for read-only or embarrassingly parallel iteration over large entity sets. Bevy's `par_iter()` uses `ComputeTaskPool`.
- [ ] **Entity lookup**: `Query::get(entity)` is O(1). Don't iterate to find an entity by ID.
- [ ] **Avoid `Commands` in hot loops**: `Commands` are deferred. If you spawn/despawn thousands of entities, consider batching or using `World` directly in exclusive systems.

#### Memory

- [ ] **Large components**: Components > 256 bytes should be behind `Box<T>` or `Handle<T>` to keep archetype tables compact.
- [ ] **String components**: Avoid `String` in components — use `Name` (interned), enum variants, or `Handle<T>`.
- [ ] **Vec in components**: If it grows unboundedly, consider a separate entity-per-item pattern or a resource.

#### Scheduling

- [ ] **System parallelism**: Systems that access disjoint data run in parallel automatically. Verify that `ResMut` / `&mut` access doesn't unnecessarily serialize systems.
- [ ] **Exclusive systems**: `fn my_system(world: &mut World)` blocks all other systems. Minimize use.
- [ ] **Custom schedules**: For deterministic sims, a custom schedule (like `SimSchedule`) is correct. Verify it's not accidentally running in `Update` too.

### 11. Determinism Review (Game-Specific)

For deterministic simulation code:

- [ ] **No f32/f64 in game state**: Floating point is nondeterministic across platforms. Use integer/fixed-point math.
- [ ] **No wall-clock time**: No `Instant::now()`, `SystemTime`, or `Duration` from std in sim systems. Use tick counter.
- [ ] **Seeded RNG only**: All randomness from a deterministic RNG seeded from match seed. No `thread_rng()`, no `OsRng`.
- [ ] **Deterministic iteration**: `HashMap` iteration order is random. Use `BTreeMap`, `IndexMap`, or sorted iteration for deterministic behavior.
- [ ] **System ordering**: Every system pair that touches the same data must have explicit ordering. Unordered systems with shared data = nondeterminism.
- [ ] **Entity ordering**: `Query::iter()` returns entities in archetype order, which is deterministic IF spawn order is deterministic. Verify spawn order is deterministic.
- [ ] **No parallel iteration in sim**: `par_iter()` in sim systems may reorder operations. Only use in rendering or non-sim code.
- [ ] **Ambiguity detection enabled**: Custom sim schedules should use `ambiguity_detection: LogLevel::Warn` (or `Error`) in build settings to catch unordered conflicting access at startup.

### 12. Review Tests

Bevy ECS tests need specific patterns to be meaningful. Skim the test modules and check:

#### Test Setup

- [ ] **Tests run the schedule**: A test that inserts components, runs one system in isolation, and checks output is a unit test — fine, but insufficient. Integration tests should run `world.run_schedule(SimSchedule)` (or equivalent) to catch system interaction bugs.
- [ ] **All plugins registered**: Test worlds must add the same plugins as production. Missing a plugin means missing systems, messages, observers, and resources. If a `TestWorld` helper exists, verify it includes all sim plugins.
- [ ] **Messages registered**: Every `#[derive(Message)]` type needs `app.add_message::<T>()`. If a test world omits this, writers succeed silently and readers see nothing — the test passes but the behavior is wrong.
- [ ] **Observers registered**: If production code uses `app.add_observer(...)`, test worlds need the same observers or the behavior diverges.

#### Test Quality

- [ ] **Determinism tests**: For deterministic sims, at least one test should run the same command sequence twice and assert identical final state. This should run on every change.
- [ ] **Multi-tick tests**: Single-tick tests miss command flush timing bugs. Test sequences that span multiple ticks (spawn on tick N, verify queryable on tick N+1, etc.).
- [ ] **Message flow tests**: Verify the full writer→reader chain works end-to-end. A common bug: writer and reader are in the wrong system sets, so messages arrive one tick late.
- [ ] **Edge cases in system ordering**: Test what happens when the "expected" ordering assumption breaks — e.g., what if no units exist when the combat system runs?

#### Test Anti-patterns

- [ ] **Testing components without systems**: Spawning an entity with components and checking component values tests data structures, not game logic. The value is in testing that *systems* produce the right *output* given *input*.
- [ ] **Mocking ECS internals**: Don't mock `Query`, `Commands`, etc. Bevy's test infrastructure (`World`, `App`) is designed to be used directly. If you need isolation, use a minimal `App` with only the plugins under test.
- [ ] **Ignoring command flush**: Test inserts a component with `commands.entity(e).insert(T)` then immediately queries for it without running the schedule — the component isn't there yet. Always `world.flush()` or run the schedule between command and query.

### 13. Common Anti-patterns Checklist

| Anti-pattern | Fix |
|---|---|
| `query.single()` / `query.single_mut()` | Use `Single<&T>` / `Single<&mut T>` system param (idiomatic, logs + skips on failure) |
| `query.iter().count()` to check emptiness | Use `query.is_empty()` |
| `query.iter().next()` for first match | Use `query.iter().next()` is fine, but consider if `Single` fits |
| `commands.entity(e).insert(A).insert(B).insert(C)` | `commands.entity(e).insert((A, B, C))` — one insert with tuple |
| `app.add_systems(Update, a); app.add_systems(Update, b);` | `app.add_systems(Update, (a, b))` — combine into one call |
| `if let Ok(x) = query.get_single()` | `Option<Single<&T>>` system param |
| Spawning with all required components explicitly | Just spawn the root component if `#[require]` is set up |
| Manual component cleanup on despawn | Use component hooks or observers for cleanup |
| `world.resource::<T>()` in non-exclusive system | Use `Res<T>` system param |
| `HashMap<Entity, T>` for entity-associated data | Make it a Component on the entity instead |
| `despawn_recursive()` | Just `despawn()` — recursive by default since 0.16 |
| `Parent` component | Use `ChildOf` relationship (0.16+) |
| `with_children(\|builder: &mut ChildBuilder\|)` | Use `ChildSpawnerCommands` or `children![]` macro (0.16+) |
| `builder.parent_entity()` | Use `spawner.target_entity()` (0.16+) |
| `Trigger<T>` in observers | Renamed to `On<T>` (0.17+) |
| `OnAdd` / `OnInsert` / `OnRemove` lifecycle | Renamed to `Add` / `Insert` / `Remove` (0.17+) |
| `StateScoped(state)` | Use `DespawnOnExit(state)` (0.17+) |
| `Plugin::finish()` for render init | Use `RenderStartup` schedule (0.17+) |
| `timer.paused()` / `timer.finished()` | Use `is_paused()` / `is_finished()` (0.17+) |
| `next_state.set(x)` for same state | Triggers transitions since 0.18! Use `set_if_neq()` for old behavior |
| `AmbientLight` as resource | Use `GlobalAmbientLight` resource (0.18+) |
| `Entity::row()` | Use `Entity::index()` (0.18+) |
| `Val::Px(200.)` in UI | Can use `px(200)` helper (0.17+) |
| `handle.clone_weak()` | Just use `handle.clone()` (0.17+) |
| `weak_handle!("...")` | Use `uuid_handle!("...")` (0.17+) |
| `Commands::add()` / `Commands::push()` | Use `Commands::queue()` (0.15+) |
| `App::observe()` | Use `App::add_observer()` (0.15+) |
| `#[derive(Component, Resource)]` on one type | Split into two types — `Resource` is a subtrait of `Component` (0.19+) |
| `fn f<R: Resource>(mut r: ResMut<R>)` | Add `R: Resource<Mutability = Mutable>` bound (0.19+) |
| `init_non_send_resource` / `non_send_resource_mut` | `init_non_send` / `non_send_mut` (0.19+) |
| `#[derive(.., MapEntities)]` | Remove — `#[entities]` field attribute suffices (0.19+) |
| `DefaultErrorHandler(h)` | Use `FallbackErrorHandler(h)` (0.19+) |
| `schedule.set_executor_kind(ExecutorKind::..)` | `set_executor(SingleThreadedExecutor::new())` etc. (0.19+) |
| `System::type_id()` | Use `System::system_type()` (0.19+) |
| `SceneRoot` / `Scene` / `DynamicScene` (serialized) | `WorldAssetRoot` / `WorldAsset` / `DynamicWorld` in `bevy_world_serialization` (0.19+) |
| `Font::try_from_bytes(b).unwrap()` | `Font::from_bytes(b)` (0.19+) |
| `TextFont { font_size: 35., .. }` | `font_size: FontSize::Px(35.)`, `font: handle.into()` (0.19+) |
| `if !cond { return }` guard atop an observer | `app.add_observer(sys.run_if(cond))` (0.19+) |
| `ref_val.clone()` expecting inner `T` | `Ref<T>` is `Copy` in 0.19 — use `(*ref_val).clone()` |

### 14. Review Hierarchy and Relationships

#### Entity Hierarchy (0.16+ pattern)

```rust
// OLD (flag this):
commands.spawn(Player).with_children(|builder: &mut ChildBuilder| {
    builder.spawn(Weapon);
});
let parent = *parent_component; // Deref on Parent

// CORRECT (0.16+):
commands.spawn((Player, children![Weapon]));
// or:
commands.spawn(ChildOf(parent_entity));
let parent = child_of.parent(); // Method call
```

**Checklist:**
- [ ] No `Parent` component — use `ChildOf` relationship
- [ ] No `ChildBuilder` — use `ChildSpawnerCommands` or `children![]` macro
- [ ] No `despawn_recursive()` — plain `despawn()` is recursive since 0.16
- [ ] No `builder.parent_entity()` — use `spawner.target_entity()`
- [ ] No `push_children()` — use `add_children()`

#### Custom Relationships (0.16+)

For entity-to-entity relationships beyond parent-child:

```rust
#[derive(Component)]
#[relationship(relationship_target = TargetedBy)]
struct Targeting(Entity);

#[derive(Component)]
#[relationship_target(relationship = Targeting)]
struct TargetedBy(Vec<Entity>);
```

**When to recommend:**
- Any `HashMap<Entity, Entity>` tracking ownership/targeting — use a relationship instead
- Manual bookkeeping of bidirectional entity references
- Components that store `Vec<Entity>` for "who's targeting me" patterns

**0.19: self-referential relationships are now opt-in.** If a relationship needs an entity to point at itself (e.g. `Likes(self)`), add `allow_self_referential` to the attribute — otherwise it still errors as before:

```rust
#[derive(Component)]
#[relationship(relationship_target = LikedBy, allow_self_referential)]
struct Likes(Entity);
```

#### Entity Disabling (0.16+)

```rust
commands.entity(e).insert(Disabled);
// ALL queries exclude Disabled entities by default
// Use With<Disabled> or Has<Disabled> to include them
```

Flag if the project manually tracks "active" state with a custom component when `Disabled` would work.

### 15. Review State Management

- [ ] `StateScoped(state)` — renamed to `DespawnOnExit(state)` in 0.17
- [ ] `next_state.set(x)` where x might equal current state — in 0.18, this triggers OnExit+OnEnter even for same state. Use `set_if_neq()` for old behavior.
- [ ] `app.add_state::<T>()` — use `app.init_state::<T>()` (0.14+)
- [ ] Missing `ComputedStates` / `SubStates` where they'd simplify logic (0.14+)

### 16. Review Error Handling (0.16+ patterns)

```rust
// OLD (flag):
let transform = query.single(); // panics
let entity_ref = world.get_entity(id).unwrap(); // panics

// CORRECT:
let transform = query.single()?; // Returns Result
fn my_system(q: Query<&T>) -> Result {
    let item = q.single()?;
    Ok(())
}
```

- [ ] `query.single()` — prefer `Single<&T>` system param instead (more ergonomic, idiomatic). Only use `query.single()?` when custom error handling is needed in the system body.
- [ ] `world.get_entity()` treated as `Option` — returns `Result` since 0.15
- [ ] Systems that could return `Result` but don't — simpler error propagation
- [ ] **`DefaultErrorHandler`** — renamed to `FallbackErrorHandler` in 0.19 (`DefaultErrorHandler` is now a deprecated alias). `world.insert_resource(FallbackErrorHandler(handler))`.
- [ ] Startup validation: for hard invariants ("exactly one X must exist"), assert in a `Startup` system before the game loop rather than relying on runtime single-query checks

### 17. Bevy 0.18/0.19-Specific Features to Recommend

When reviewing, actively recommend these newer features where they'd improve the code:

**New in 0.19:**
- **Observer run conditions** (`add_observer(sys.run_if(cond))`): Replace early-return guards in observer bodies (0.19+)
- **Resources as Components**: Config resources can use `#[component(immutable)]`, component hooks, and observers now that `Resource: Component` (0.19+)
- **Delayed commands** (`commands.delayed().secs(1.0).spawn(..)`): Schedule a command to run after a delay — replaces manual timer-component bookkeeping (0.19+)
- **Contiguous query access** (`contiguous_iter()` / `contiguous_iter_mut()`): SIMD-friendly bulk iteration over dense (table-storage) queries; pair with `bypass_change_detection()` for the hottest loops (0.19+)
- **Self-referential relationships** (`#[relationship(.., allow_self_referential)]`): For semantic relationships like `Likes(self)` (0.19+)
- **Text Gizmos** (`gizmos.text()` / `text_2d()`): World-space debug labels (0.19+)
- **Settings framework** (`SettingsGroup` + `SettingsPlugin`): Persistent app settings to disk (0.19+)

**Earlier (0.15–0.18):**

- **Required Components** (`#[require(..)]`): Replace all Bundle usage (0.15+)
- **Observers** (`app.add_observer()`): For reactive entity lifecycle with `On<Add, T>`, `On<Remove, T>` (0.17 naming)
- **Entity Events** (`#[derive(EntityEvent)]`): For entity-targeted events (0.17+)
- **Messages** (`#[derive(Message)]`): For buffered cross-system communication (0.17+)
- **`Single<T>` system param**: For singleton queries (0.16+)
- **Component Hooks**: `on_add`, `on_insert`, `on_discard`, `on_remove` hooks on components (0.14+, simplified in 0.16)
- **Entity Relationships** (`#[relationship]`/`#[relationship_target]`): For parent-child, ownership, targeting (0.16+)
- **`children![]` macro**: Declarative hierarchy spawning (0.16+)
- **Entity Disabling** (`Disabled` component): Excludes from all queries by default (0.16+)
- **Immutable Components** (`#[component(immutable)]`): Prevent accidental mutation (0.16+)
- **Entity Cloning** (`clone_and_spawn()`): Deep-clone entities (0.16+)
- **Fallible Systems** (returning `Result`): Cleaner error handling (0.16+)
- **`DespawnOnExit(state)`**: Auto-cleanup on state exit (0.17+, replaces `StateScoped`)
- **`RenderStartup` schedule**: For render pipeline initialization instead of `Plugin::finish()` (0.17+)
- **`FullscreenMaterial` trait**: Simple post-processing effects (0.18+)
- **Feature Collections** (`features = ["2d"]`, `["3d"]`, `["ui"]`): Simpler Cargo config (0.18+)
- **Val helpers** (`px()`, `percent()`, `vw()`): Cleaner UI sizing (0.17+)
- **`AssetChanged<T>` query filter**: React to asset content changes (0.16+)

### 18. Output Format

For each finding, report:

```
## [SEVERITY] Category: Brief description

**File:** path/to/file.rs:LINE
**Pattern:** What was found (with code snippet)
**Issue:** Why this is a problem
**Fix:** Concrete code change (show before → after)
**Impact:** Performance / correctness / maintainability / API compatibility
```

Severity levels:
- **[CRITICAL]** — Breaks on Bevy 0.19, won't compile, or causes UB/crash
- **[HIGH]** — Deprecated API still compiles but will be removed, or significant perf issue
- **[MEDIUM]** — Non-idiomatic, maintainability concern, or minor perf issue
- **[LOW]** — Style/convention, could be better but works fine

### 19. Summary Template

After reviewing all files, provide:

```markdown
# Bevy Code Review Summary

## Bevy Version Compliance
- Target: 0.19
- Cargo config: [OK/ISSUES]
- Deprecated APIs found: N

## Findings by Severity
- CRITICAL: N
- HIGH: N
- MEDIUM: N
- LOW: N

## Top Refactoring Recommendations
1. [Most impactful change]
2. [Second most impactful]
3. ...

## Architecture Notes
[Overall observations about ECS structure, plugin organization, system design]

## Detailed Findings
[List all findings using the format above]
```

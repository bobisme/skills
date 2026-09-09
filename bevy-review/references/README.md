# Bevy Reference Examples

These files demonstrate idiomatic Bevy patterns. The `.rs` examples and the `bevy-0.18-api-reference.md` show the modern API (Event/Message split, cameras, meshes, colors, input, scheduling) that is **stable through 0.19**. The `bevy-0.18-to-0.19-migration.md` file documents the 0.19-specific deltas (verified against the `v0.19.0` tag).

## Files

| File | Demonstrates |
|------|-------------|
| `bevy-0.18-to-0.19-migration.md` | **0.18→0.19 breaking changes**: Resources-as-Components (`Resource: Component`), `FallbackErrorHandler`, `ExecutorKind` removal, observer run conditions, self-referential relationships, `bevy_world_serialization` scene rename, feature-flag/audio changes, parley text rewrite. Verified against `v0.19.0`. |
| `bevy-0.18-api-reference.md` | Verified base API reference: Event/Message split, cameras, meshes, colors, input, scheduling, required components. Migration cheat sheet from 0.13-0.15 to 0.18. Still accurate in 0.19. |
| `observers.rs` | Observer pattern: `#[derive(Event)]`, `#[derive(EntityEvent)]`, `app.add_observer()`, `On<E>`, `commands.trigger()`, entity-targeted events, observer run conditions |
| `message.rs` | Buffered messages: `#[derive(Message)]`, `MessageWriter`, `MessageReader`, `MessageMutator`, `app.add_message()`, system ordering with `.chain()` |
| `component_hooks.rs` | Component lifecycle: `on_add`, `on_insert`, `on_discard`, `on_remove` hooks, `register_component_hooks()`, derive-based hooks |
| `relationships.rs` | Entity relationships: `#[relationship]`, `#[relationship_target]`, `Targeting`/`TargetedBy` pattern, `iter_ancestors()`, relationship traversal |
| `custom_schedule.rs` | Custom schedules: `ScheduleLabel`, `Schedule::new()`, `MainScheduleOrder`, `insert_after()`, `SingleThreadedExecutor` |
| `parallel_query.rs` | Parallel iteration: `par_iter_mut()`, `BatchingStrategy`, `ComputeTaskPool` |
| `change_detection.rs` | Change detection: `Changed<T>`, `Added<T>`, `Ref<T>`, `DetectChanges` trait |
| `run_conditions.rs` | Run conditions: `.run_if()`, common conditions, custom conditions |
| `ecs_guide.rs` | Comprehensive ECS overview: components, resources, systems, queries, commands |
| `removal_detection.rs` | Detecting component removal |
| `fallible_params.rs` | `Single<T>`, `Option<Single<T>>`, fallible system params |

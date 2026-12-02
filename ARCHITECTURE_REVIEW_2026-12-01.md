# MountWizzard4 Architecture and Simplification Review

Date: 2026-12-01

## Executive summary

MountWizzard4 has a useful and mostly enforced architecture:

- GUI, logic, mount protocol, and base layers are separated.
- Import-linter contracts cover controller/driver independence, foundation imports,
  Qt boundaries, and the main dependency direction.
- Device implementations use a common facade and protocol-oriented backend table.
- Structural application protocols reduce inheritance coupling.
- Tests mirror the source tree and cover most major modules.

The largest simplification opportunity is not a wholesale rewrite. It is to remove
the remaining high-level service-locator and string-keyed data patterns, then split
a small number of oversized modules into explicit state and orchestration objects.
The existing 303 source modules and 249 unit-test modules are already large enough
that incremental, compatibility-preserving changes will have the best payoff.

## Review scope

The review covered:

- `pyproject.toml`
- Package layout and 303 Python source files
- Composition and application startup
- Device registry and backend abstractions
- Mount-control, model, and GUI modules
- Import-layer contracts and test layout

This review made no source or test changes.

## Key findings

### 1. The base package contains composition-root behavior

**Priority: High**

`src/mw4/base/deviceRegistry.py` imports and instantiates 18 logic drivers plus the
mount device. This is explicitly permitted as an exception in `pyproject.toml`,
but it means `base` is no longer a low-level foundation package: it is also the
dependency wiring root.

This also obscures the intended `gui -> logic -> mountcontrol -> base` rule.
`base/deviceRegistry.py` is a controlled exception today, not an architectural
simplification.

**Recommendation**

Move composition to a dedicated package, for example:

```text
src/mw4/composition/
  deviceRegistry.py
  services.py
```

Make `mw4.deviceRegistry` or `mw4.composition` the only module that knows concrete
camera, dome, mount, and other implementations. Remove the old
`base.deviceRegistry` import exceptions from import-linter and add a direct
contract that composition may depend on all lower layers.

Keep `DeviceEntry` and generic protocol definitions in `base`. Move only concrete
construction and signal routing out.

### 2. `DeviceRegistry` combines several responsibilities

**Priority: High**

`DeviceRegistry` is approximately 353 lines and currently combines:

- concrete device construction
- typed and dynamic device lookup
- signal-to-device-name routing
- configuration collection and writing
- device start/stop operations
- status updates

The 21 properties and 21 overloads are mostly a workaround for heterogeneous
string-key access. They add type-checker declarations but make the public API
lengthier and more error-prone.

**Recommendation**

Use a small registry for dynamic lookup and explicit service properties only where
they communicate a stable domain concept. Split configuration and lifecycle:

```text
DeviceRegistry       lookup and status
DeviceConfiguration  collect/write device settings
DeviceLifecycle      start/stop devices
DeviceSignalRouter   connected/disconnected routing
```

Replace repeated service properties with a typed dataclass only if it provides real
domain naming and fewer magic strings:

```python
@dataclass
class Devices:
    mount: DeviceEntry[MountDevice]
    camera: DeviceEntry[Camera]
    dome: DeviceEntry[Dome]
```

Do not maintain both the dataclass and a second synchronized `dict`. Use one source
of truth and access it consistently.

### 3. String-keyed dictionaries hide model and UI state shapes

**Priority: High**

Several important paths use large `dict[str, Any]` values. Examples include model
run records in `modelRun.py`, build/model GUI progress, external-window state, and
addons.

This is one of the largest remaining maintainability risks because misspelled keys
and optional values are not visible to static checking.

**Recommendation**

Introduce focused dataclasses or `TypedDict` types for JSON/config boundaries and
runtime state.

Priority candidates:

- Model build points and plate-solve results
- Progressive, normal, and conservative model-run records
- External window descriptors
- Main-window smart-tab descriptors
- Device configuration sections
- FITS analysis datasets

Retain dictionaries at serialization boundaries. Convert data to typed objects
before domain logic or GUI code uses it.

For configuration, prefer a versioned document model or section dataclasses where
possible. Keep legacy profile import isolated in `profiles/legacyImport.py`.

### 4. The complete `AppProtocol` creates a large implicit dependency

**Priority: Medium**

`AppProtocol` combines configuration, thread pool, devices, messaging, time,
mount state, build points, and the main window. It is a useful structural protocol,
and existing `Has*` role protocols are a good foundation.

The concern is adoption: many constructors may still accept the combined protocol
instead of the role they actually use. This preserves the global application
service-locator pattern even after typing it.

**Recommendation**

Require the smallest role protocol in constructors. Examples:

- `HasDevices` for model or device orchestration
- `HasThreadPool` for worker-backed logic
- `HasMessaging` for message or audio adapters
- `HasConfig` for profile and settings logic

Keep `AppProtocol` only as the concrete application implementation type and in
tests that intentionally exercise the whole composition. Where a module needs
several roles, explicitly declare a small module-specific protocol.

### 5. GUI addon and window registries can be made declarative

**Priority: Medium**

`MainWindowAddons` maintains a dictionary of 21 addon instances and repeatedly
calls identical lifecycle methods. `ExternalWindows` uses a nested
`dict[str, dict[str, Any]]` for button, class, name, instance, and destroyed-token
state.

The pattern works, but nested dictionaries make lifecycle and ownership harder to
review.

**Recommendation**

- Define a `TabLifecycle` protocol for addon lifecycle methods.
- Define an `ExternalWindowEntry` dataclass containing button, window class,
  name, instance, and token.
- Centralize lifecycle calls in a generic helper that accepts the protocol.
- Keep the declarative window spec at the composition edge.

This will remove `Any` from both registries and make missing lifecycle methods
visible to the type checker.

### 6. Oversized modules mix data, algorithms, orchestration, and adaptation

**Priority: Medium**

The largest non-generated files include:

| File | Lines |
|---|---:|
| `gui/widgets/main_ui.py` | 9,010 |
| `gui/widgets/setting_ui.py` | 2,594 |
| `logic/controllers/model/alignstars.py` | 830 |
| `gui/mainWaddon/tabModel_BuildPoints.py` | 475 |
| `mountcontrol/mount.py` | 476 |
| `mountcontrol/geometry.py` | 442 |
| `gui/extWindows/hemisphere/hemisphereDraw.py` | 448 |
| `logic/profiles/legacyImport.py` | 456 |
| `gui/mainWaddon/tabImage_Manage.py` | 423 |
| `mainWindow/mainWindow.py` | 381 |

The generated widget files are expected to be large and should remain excluded from
manual maintenance. The remaining files warrant selective splitting.

**Recommended splits**

- `alignstars.py`: separate the alignment-star catalog/data from star selection
  and candidate-calculation logic.
- `mount.py`: keep transport-facing commands and lifecycle here; extract mount
  polling state machines, cycle scheduling, and alert classification into
  mount-control collaborators.
- `geometry.py`: separate pure geometry calculations from QObject state and signals.
- `tabImage_Manage.py`: split input/config binding, capability presentation, and
  device action methods.
- `tabModel_BuildPoints.py`: separate build-point presentation from validation,
  sorting, import/export, and horizon filtering.
- `legacyImport.py`: retain the migration boundary but isolate each profile format
  and migration stage.

Do not split files solely to reduce line counts. Split when units have different
change reasons or can be tested as pure functions.

### 7. Naming is consistent internally but retains legacy abbreviations

**Priority: Low**

The project convention is intentionally camelCase and Ruff correctly excludes
`N999`. That should remain stable for compatibility.

Some names obscure whether a value is a list, map, model, or Qt widget:

- `d`, `dReg`
- `data`
- `item`, `point`, `x`, `y`
- `_buildP`, `_horizonP`
- short local names in astronomy calculations

**Recommendation**

Prefer descriptive names at module and public API boundaries. Rename only with
editor-assisted symbol operations and direct test updates.

Examples:

- `dReg` -> `deviceRegistry`
- `_buildP` -> `_buildPoints`
- `_horizonP` -> `_horizonPoints`
- `data` -> `deviceData`, `modelData`, or `profileData` based on context

Keep legacy compatibility aliases temporarily when public code or plugins rely on
them.

### 8. Worker lifecycle can be represented more explicitly

**Priority: Medium**

The custom worker wrapper is effective, and worker variables consistently use names
such as `worker{NameOfFunction}`. Several modules, especially mount control and
model runs, hold many `Worker | None` fields and orchestrate callbacks.

**Recommendation**

Create a small worker registry or batch-workflow abstraction only if it removes
real duplication. The immediate improvement is to add a lifecycle state dataclass
for each workflow and centralize cancellation and completion state.

Keep the existing `runner{NameOfFunction}` and `worker{NameOfFunction}` naming
conventions; they give workers predictable ownership.

### 9. Test layout is strong, but test doubles should move up one boundary

**Priority: Medium**

The test tree mirrors `src/mw4` and has 249 test modules across base, GUI, logic,
mount control, and entry points. This is a strong structure.

The remaining risk is over-coupling tests to the global application object and
Qt-heavy fixture graph.

**Recommendation**

- Continue module-based test scope.
- Prefer narrow role protocols and local stubs over the full application fixture.
- Keep expensive GUI and real-I/O tests under explicit integration or GUI markers.
- Split model execution state from Qt signal wiring so its core can be tested
  without a running GUI.
- Treat 100% coverage as a floor for behavior, not as a reason to test every
  implementation branch directly.

## Proposed target structure

Do not move every module in one change. The target can remain src-layout and retain
the current package names while introducing two boundaries:

```text
src/mw4/
  cli.py
  mainApp.py
  composition/
    __init__.py
    deviceRegistry.py
    services.py
  base/
  mountcontrol/
  logic/
    controllers/
    drivers/
    fits/
    profiles/
  gui/
```

Within this structure:

1. `composition` constructs concrete objects.
2. `mainApp` coordinates lifecycle and application services.
3. Controllers depend on mount-control protocols and focused role protocols.
4. Drivers depend on framework abstractions and their own backend types.
5. Mount control exposes explicit protocol/state objects, not an ever-growing
   application object.
6. GUI tabs and windows depend on typed view models or small logic callbacks
   instead of reaching through the full application.

## Implementation sequence

### Phase 1: type and ownership boundaries

1. Replace nested external-window dictionaries with a dataclass.
2. Replace addon dictionaries with typed lifecycle protocols.
3. Introduce typed model-build and plate-solve records.
4. Identify constructors that use `AppProtocol` and narrow them to role protocols.

### Phase 2: composition simplification

1. Move concrete `DeviceRegistry` wiring to `mw4.composition`.
2. Split registry lookup, configuration, lifecycle, and signal routing.
3. Remove base-to-logic/mount import exemptions from import-linter.
4. Add a contract that composition may import concrete lower layers.

### Phase 3: module extraction

1. Extract pure functions from `alignstars`, build-point, geometry, and image
   modules.
2. Split mount polling and alert state into dedicated collaborators.
3. Separate GUI action/configuration sections in the largest addon modules.
4. Keep public class names stable during extraction.

### Phase 4: consistency checks

1. Run Ruff and import-linter.
2. Run focused module tests first.
3. Run the full package suite at 100% coverage.
4. Reassess import-linter exemptions and remove them wherever ownership is explicit.

## Rules to enforce

Add or retain import-linter contracts for:

- composition as the only concrete dependency assembler
- controllers independent of drivers
- controllers independent of each other
- foundations Qt-free
- GUI-free mount-control and logic foundations
- no GUI types outside `mw4.gui`, entry points, and explicitly allowed workers

Add static checks for:

- no new `dict[str, Any]` in runtime domain models
- no `AppProtocol` constructor where a smaller role protocol is sufficient
- no concrete composition imports in base-foundation modules

## What not to change

- Do not rename the complete public camelCase API as an isolated cleanup.
- Do not replace Qt signals and slots with an unrelated event framework.
- Do not rewrite generated UI modules.
- Do not merge device backend families just to reduce file count.
- Do not add a dependency-injection framework until constructor graph errors or
  test setup complexity justify one.

## Bottom line

The architecture is in good enough shape to improve rather than replace. The
highest-value work is:

1. move construction out of `base`,
2. replace heterogeneous dictionaries with typed state,
3. narrow application protocol usage,
4. split mixed-responsibility registry and GUI modules,
5. preserve the already-effective import contracts and test mirror.

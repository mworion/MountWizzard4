# MountWizzard4 – GitHub Copilot Instructions

## Project Description
MountWizzard4 is a Python desktop application for controlling **10micron mounts**
for astronomical observations. It provides a full GUI and supports camera, dome,
weather, and satellite workflows.

---

## Tech Stack

| Area              | Technology                                |
|-------------------|-------------------------------------------|
| Language          | Python 3.12–3.14 (`requires-python` in pyproject.toml) |
| GUI               | PySide6 (Qt6), PyQtGraph                  |
| Astronomy         | Astropy, Skyfield, SGP4, SEP, PyERFA      |
| Data Processing   | NumPy, SciPy, OpenCV (headless)           |
| Protocols         | INDI (indipyclient), WebSocket, HID, REST |
| Image Formats     | FITS, XISF                                |
| Configuration     | PyYAML, JSON                              |
| Build             | uv / uv_build                             |
| Testing           | pytest, pytest-qt, pytest-cov             |
| Linting           | Ruff                                      |

---

## Project Structure

```
src/mw4/          → Main source code (src layout)
  mainApp.py      → Application object, wires the layers together
  deviceRegistry.py → Composition root, creates the mount and all drivers
  gui/            → PySide6 GUI (widgets, windows, styles)
  logic/          → Device logic (camera, dome, weather, ...)
  base/           → Base classes and utilities
  mountcontrol/   → Communication with 10micron mount
tests/
  unit_tests/     → Unit tests (mirror the src/mw4/ structure)
  testData/       → Test data (FITS, WCS, JSON, ...)
src_add/
  widgets/        → Qt Designer .ui files
```

---

## Coding Conventions

- **Line length**: max. length out of pyproject.toml (Ruff)
- **Indentation**: 4 spaces
- **Imports**: sorted without sections (isort via Ruff)
- **GUI communication**: Qt Signals & Slots
- **Tests**: pytest, mocking with `unittest.mock`
- **Naming**: camelCase for classes and modules and variable
- **No** direct dependencies between GUI tabs (loose coupling)

---

## Typical Patterns

### Device Class (Logic Layer)
```python
class MyDevice:
    def __init__(self, app):
        self.app = app
        self.signals = MyDeviceSignals()
```

### GUI Mixin
```python
class TabMyFeatureMixin:
    def initConfig(self): ...
    def storeConfig(self): ...
    def setupGui(self): ...
```

### Unit Test
```python
def test_myFunction(app):
    # arrange
    ...
    # act
    result = app.myFunction()
    # assert
    assert result == expected
```

---

## Important Notes for Copilot

- Tests must always be placed under `tests/unit_tests/` mirroring the
  `src/mw4/` folder structure.
- GUI widgets are generated from `.ui` files – do **not** edit them manually.
- Astronomical calculations should preferably use **Astropy** or **Skyfield**.
- Platform-specific code (Windows) must be guarded with
  `platform_system == 'Windows'`.
- Method names, function names, variables, etc. stay in camelCase format.
- Line length must not exceed the limit defined in `pyproject.toml` (Ruff). but still use this length as a guideline for readability.
- Source code is located in `src/mw4`.
- Unit tests are located in `tests/unit_tests`.
- scope of test should be module not function
- Every test checks behavior: state, stored values, emitted signals or calls with their arguments.
  Names say what is expected (`test_method_expectedBehavior`), no numbered names. Use `parametrize`
  for cases with the same structure.
- no "# pragma: no cover" comments should be used
- windows related tests should be added, but only tracked for coverage when run on windos machine.  
- All code must be covered by tests with a test coverage of 100%.
- if larger changes (more than one class) are needed, a plan must be created before implementing any changes.
- The plan will be saved as a Markdown file with an appropriate name in the
  root directory.
- After all changes, the package will be tested to 100% coverage.
- Ruff will be used as formatter and linter when finished. All findings will
  be resolved.
- As the last step before completion, the overall package will be tested.
- Python 3.12 language features should be used (minimum of `requires-python`).
- There is a clear separation between business logic in `src/mw4/logic` and
  the GUI in `src/mw4/gui`.
- Layering is enforced by `uv run lint-imports` (contracts in `pyproject.toml`):
  `gui → logic → mountcontrol → base`; `logic/controllers` never import `logic/drivers`
  (and the reverse); controllers and foundations (`fits`, `profiles`, `databaseProcessing`)
  stay free of Qt except `QObject` workers. `QtWidgets`/`QtGui` outside `gui` are rejected
  by ruff (`TID251`).
- `mw4/deviceRegistry.py` is the composition root: the only module that creates the mount and
  the device drivers. It stays outside the four layers and must not be moved
  to `base`. Layers import `DeviceRegistry` only under `TYPE_CHECKING`. Do not add
  `ignore_imports` entries to the layer contract; fix the import direction instead.
- `mountcontrol/mountCommands.py` holds the mount command table and its analysis as functions
  without state. Add a new mount command once to `COMMANDS` with its `Reply` type. `Connection`
  and `MountLink` both use it; `mountLink.py` must not import `connection.py`.
- Devices are accessed by the typed properties of the registry, for example
  `dReg.mount.instance.obsSite`. `DeviceEntry` only offers `signals`, `data`, `run` and `framework`
  directly, because every device has them. Use `dReg[name]` only for variable names.
- Points of a model run are `ModelPoint` objects with a `PointStatus`. Dictionaries are used only for
  the solver result and in `fromDict` / `toDict` for model files. Keep unknown keys in `extra`.
- Values polled from the mount are frozen dataclasses (`PointingState`, `SettingState`,
  `StaticSettingState`). A worker returns a new state, only the GUI thread assigns it. A new polled
  value needs a field in the state, its parsing in `fromResponse` and a `StateField` in `ObsSite` or
  `Setting`.
- The mount has only one target. Code that sets a target and then uses it (slew, sync) must hold
  `dReg.mount.instance.targetLock` for the whole sequence, because workers may set targets as well.
- For the GUI, PySide6 is used.
- All longer-running calculations must be separated into workers of the main
  threadPool.
- If a worker is needed, the variable holding the worker should be named
  `worker{NameOfFunction}` and the worker method should be named
  `runner{NameOfFunction}`; full names comply with camelCase.
- Type annotations must be used for all functions and methods, including
  return types.
- Do not take `src/mw4/gui/widgets` into account, as those files are
  automatically generated.
- no local methods and functions with leading underscore (e.g., `_myFunction`) should be used
- check the line length – it must not exceed the limit, but use the line length limit as much as possible to avoid unnecessary line breaks
  defined in `pyproject.toml`; split long comments into multiple lines.
- stay close with the task description and do not add any additional features or changes that are not
  explicitly mentioned in the task description.
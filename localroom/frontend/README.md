# Localroom desktop frontend

A native Qt presentation package with its own launch entry point:

```powershell
.\.venv\Scripts\python.exe -m localroom.frontend
```

The root `.bat` and `.cmd` launchers use this entry point. It starts the existing local controller and renderer; there is no browser server, HTTP API, or network dependency.

- `shell.py`: workspace layout, toolbars, history drawer, Library grid, filmstrip, and panel registry.
- `widgets.py`: viewer, histogram, slider/number controls, and collapsible sections.
- `theme.py`: centralized visual theme.
- `icons.py`: vector-drawn icons without a dependency on installed symbol fonts.
- `__main__.py`: application entry point.

`build_frontend(controller)` binds widgets to controller callbacks and exposes widget handles for updates. The controller in `localroom/app.py` owns recipes, history, worker lifecycle, catalog persistence, profile settings, and file actions. Image decoding/rendering remains in the imaging modules.

To add a Develop panel, add its schema/processing behavior and controls, then register its stable key, title, and control names in `PANEL_GROUPS`. Existing collapse preferences use stable keys rather than display titles. Complex future panels can be inserted alongside these reusable sections; unimplemented tools are not shown as functioning controls.

The Library currently displays the catalog's most recent 100 files. Search filters filenames across Library, the filmstrip, and the recent-file drawer. Thumbnails are source previews generated when a photo opens, cached beside the catalog, and reused on later launches. Files without a cached thumbnail show a file icon until opened. There is no thumbnail eviction, background backfill, full catalog virtualization, or rating/flag workflow yet.

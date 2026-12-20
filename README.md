# West Marches Hex & Square Map Generator (CustomTkinter Edition)

A desktop app with a dark theme that generates hex **or square** exploration maps for D&D West Marches style campaigns, with real height data, setting-specific flavour, a 3D view, and exports to Foundry VTT and TaleSpire.

> **This is a fork** of [Caliban0101/westmarches-hexmapgenerator](https://github.com/Caliban0101/westmarches-hexmapgenerator). The original is a single-file hex map generator with a fixed set of biomes. This fork adds everything listed under [What's new in this fork](#whats-new-in-this-fork); the rest of this README describes the app as it is now.

## What's new in this fork

Compared with the original repository:

| Area | Original | This fork |
|---|---|---|
| Grid | Hexes only | **Hexes or squares** (8-way square grid, diagonal step = one move) |
| Campaign setting | One generic grimdark flavour | **Generic Fantasy**, **Forgotten Realms** and **Planescape** (pick any of 17 planes, including the Outlands with its 16 gate-towns); names, settlements, factions, POIs and hazards all follow the setting |
| Terrain | All biomes always used | **Choose which terrains and water features** to use; **terrain subtypes** (Tundra Hills, Oasis, Canyon, Mangrove Swamp, Floodplain...); more **tile symbols** |
| Height and water | No elevation | **Height for every cell**; seas below sea level, level lakes only in real basins with outlets, rivers that always flow downhill; **Terrain Height** settings (lowest/highest height, ruggedness, landform size, canyons, presets) |
| Frontier | Fixed opposite side | **Dark Frontier Percentage** (0-100% of the land) with a ragged border |
| Climate | — | Cold / Temperate / Warm / Tropical |
| Map shape | Rectangle | **Shape from an image**: trace an island or region from any map picture, edit it freehand, pick the scale |
| Places | One list of custom locations | **Unique places** (placed exactly once each) and **repeatable places**; **Save/Load Places** and **Save/Load Factions** |
| Map screen | Scrolling only | **Zoom** (mouse wheel around the pointer, − / + / Fit / 1:1 buttons), drag to pan, **🔁 Regenerate** with the same settings, **Height View** and hillshading |
| 3D | — | **Tilted 3D view** you can rotate 360°, tilt, exaggerate, zoom and save as PNG |
| Export | JSON save | **Foundry VTT scene** (image + scene file, grid aligned for v11-v13) and **TaleSpire slabs** built from real tiles, with a per-cell reveal kit for fog of war |
| Code | One file | Split into modules (`map_generation.py`, `setting_data.py`, `render.py`, `view3d.py`, `shape_editor.py`, `foundry_export.py`, `talespire_export.py`); Pillow added as a dependency |

Maps saved with the original app still load.

## ✨ CustomTkinter Interface

The app uses **CustomTkinter** for a modern interface:
- 🎨 **Dark theme** optimized for long sessions
- 🔘 **Modern widgets** with smooth animations
- 📱 **Better scaling** on high-DPI displays
- 🎯 **Improved UX** with clearer visual hierarchy

## Features

- **Dynamic Map Generation** with intelligent terrain continuity
- **Campaign settings** – every name, settlement, faction, point of interest and frontier hazard follows the setting you pick:
  - **Generic Fantasy** – the original flavour, with a grimdark frontier (Blighted Lands, Corrupted Forest, Shadowlands, Deadlands, Cursed Wastes, Abyssal Depths)
  - **Forgotten Realms** – Harpers, Zhentarim and the Lords' Alliance; Netherese ruins, Uthgardt barrows, Delzoun gates and moonwells; a dark frontier of Spellplague scars, Thayan Dread Ring wastes, demon-tainted woods, wild/dead magic zones and Underdark breaches
  - **Planescape** – choose the plane: **the Outlands** (start in any of the 16 gate-towns, with the Spireward rings of fading magic on the far side) or any Outer Plane: Mount Celestia, Bytopia, Elysium, the Beastlands, Arborea, Ysgard, Limbo, Pandemonium, the Abyss, Carceri, the Gray Waste, Gehenna, Baator, Acheron, Mechanus and Arcadia. Each plane has its own terrain, settlements, factions, landmarks (Golden Hills, Tower of Khin-Oin, Regulus, Nishrek...) and water (the River Styx in the Lower Planes, the River Oceanus in Elysium, the Beastlands and Arborea; none on Mechanus, Acheron or Limbo)
- **Choose your terrain** – tick exactly which terrain types (and which water features) the generator may use
- **Height data** – every hex has an elevation. Water follows it:
  - **Oceans** fill low ground connected to the map edge, below sea level
  - **Lakes** form only in real basins; the surface is level, never higher than the shore, and every lake drains through an outlet stream
  - **Rivers** flow strictly downhill to a lake, the sea or the map edge, growing as tributaries join; waterfalls and rapids appear where they drop steeply
- **Terrain subtypes** chosen from height, climate and surroundings – e.g. Tundra Hills, Permafrost Bog, Oasis, Canyon, Salt Flats, Snowcapped Peaks, Foothills, Sea Cliffs, Mangrove Swamp, Floodplain, Farmland near towns
- **Tile symbol variety** – each subtype has its own glyphs, plus distinct symbols for cities, ports, forts, camps, temples, ruins, tombs, caves, portals, mines, towers, battlefields, springs and landmarks
- **Height View** and hillshading to see the terrain's relief
- **3D View** – a tilted perspective model of the map: each hex is a column at its real height. Rotate it a full 360°, tilt it from a low angle to straight down, exaggerate the heights, zoom, pan, colour by terrain or by height, spin it, click a column to select that hex, and save the view as a PNG
- **Dark Frontier Percentage** – choose how much of the land (0–100%) the perilous frontier covers
- **Map shape from an image** – trace an island, desert or region from any map picture (for example Chult or Anauroch), touch it up freehand, choose the scale and generate a map in that shape
- **Climate** – Cold, Temperate, Warm or Tropical (sea ice and taiga, or jungle and mangroves)
- **Terrain Height** – set the lowest and highest heights, how quickly height changes, landform size and canyon carving, or use the Lowlands / Highlands / Badlands / Alpine presets
- **🔁 Regenerate** – re-roll the map with the same settings and a new seed, to find a good one quickly
- **Configurable Map Size** and an optional **seed** to reproduce a map
- **Hexes or squares** – generate the map on a hex grid or a square grid; everything (rivers, 3D view, map shapes, Foundry and TaleSpire exports) works with both
- **Zoom** – mouse wheel zooms around the pointer, **− / + / Fit / 1:1** buttons on the map, drag to pan
- **Custom Factions** and **Custom Places** – places come in two lists: **unique** places (each placed exactly once) and **repeatable** places (can turn up many times). **Save/Load Factions** and **Save/Load Places** buttons (JSON or text)
- **Fog of War**, **Notes**, **Save/Load Maps** (older maps still load)
- **Foundry VTT export** – a map image plus a scene file with a matching hex grid and map pins
- **TaleSpire export** – the map built from real TaleSpire tiles and props as paste-ready slabs, with a per-hex reveal kit for fog of war

## Installation & Running

### Option 1: Run the Python Script Directly

**Requirements:**
- Python 3.8 or higher
- CustomTkinter and Pillow (Pillow is used for the Foundry VTT map image)

**Steps:**
1. Install the libraries:
   ```bash
   pip install customtkinter pillow
   ```
   
2. Navigate to the folder containing `hex_map_generator.py`

3. Run the application:
   ```bash
   python hex_map_generator.py
   ```

### Option 2: Install from Requirements File

```bash
pip install -r requirements.txt
python hex_map_generator.py
```

### Option 3: Create a Standalone .EXE File

**Requirements:**
- Python 3.8 or higher
- PyInstaller
- CustomTkinter and Pillow

**Steps:**

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install pyinstaller
   ```

2. **Use the build script** (Windows)
   ```bash
   build.bat
   ```
   
   Or manually:
   ```bash
   pyinstaller --onefile --windowed --name "HexMapGenerator" --collect-all customtkinter --hidden-import PIL.ImageTk --hidden-import shape_editor --hidden-import view3d --hidden-import talespire_export hex_map_generator.py
   ```

3. **Find your executable**
   - The .exe file will be in the `dist` folder
   - `dist/HexMapGenerator.exe`

### Building Options

- `--onefile`: Creates a single .exe file (slower startup, easier distribution)
- `--windowed`: Hides the console window (GUI apps only)
- `--name`: Sets the name of the output executable
- `--icon`: Adds a custom icon (you'll need to provide an .ico file)
- `--hidden-import`: the shape editor, 3D view and TaleSpire export are loaded only when you open them, so PyInstaller has to be told to include them (`build.bat` and the `.spec` files already do)

## How to Use

### 1. Main Menu
- **📍 New Map**: Start creating a new hex or square map
- **📂 Load Map**: Import a previously saved map (JSON file)
- **⚙ Settings**: Configure the default cell size and display options

### 2. Map Setup
- **Map Size**: Set the width and height (5-80 cells each) and, optionally, a seed
- **Grid**: **Hexes** or **Squares**. Square maps use the 8-way grid: a diagonal step counts as one move (the D&D 5e rule), and rivers can flow diagonally through a corner. Coasts, borders and cliff walls follow the square edges. Switching the grid with a custom shape redraws the shape with the new cells at the same scale
- **Map Shape**: Keep the rectangle, or click **🖼 Shape from Image…** to trace a shape from a map picture (see below). **✏ Edit Shape** reopens it, **▭ Rectangle** goes back to a plain map
- **Climate**: Shifts temperatures, which decides subtypes such as sea ice, taiga, jungle, mangroves and savanna
- **Terrain Height**:
  - **Lowest land height** and **Highest peak** (metres or feet, following Settings; leave empty for automatic). The land is stretched between them, and seas, lakes and rivers still follow the heights
  - **How quickly height changes**: from very gentle, rolling country to jagged terrain with big steps between neighbouring hexes
  - **Landform size**: small, busy hills and valleys or broad plateaus and basins
  - **Canyon carving**: cuts river beds down into the land, deepest where the most water flows. Rivers still run downhill, never drop below sea level or your lowest height, and never undercut a lake. Gorge and ravine subtypes appear (River Gorge, Deep Gorge, Ravine Country, Wooded Ravine, desert Canyon)
  - Presets: **Lowlands**, **Highlands**, **Badlands**, **Alpine**, and **Reset to defaults**
- **Campaign Setting**: Generic Fantasy, Forgotten Realms or Planescape
  - For Planescape, pick the **plane**; for the Outlands you can also pick your starting **gate-town**
- **Starting Direction**: Choose where your players start (North, South, East, West)
  - The perilous frontier appears on the opposite side (in the Outlands, that is Spireward)
- **Dark Frontier Percentage**: How much of the land the perilous frontier covers, from 0% (none) to 100% (the whole map). The border is ragged rather than a straight line, and it is re-balanced after seas form, so the share of the remaining land stays on target. The legend shows the share each map actually got
- **Terrain Types**: Tick the land terrains, perilous terrains and water features to use
  - **No Perilous Frontier** removes the dangerous zone entirely
- **Factions**: Add custom faction names, or click **⭐ Setting Defaults** for the setting's canon factions
  - **💾 Save Factions** / **📂 Load Factions** keep a list for later campaigns
  - Leave the list empty to use the setting's factions automatically
- **Custom Places**: Add your own points of interest, in two lists
  - **★ Unique places** are each placed exactly once, on their own land cell, spread out across the map and away from settlements (for example the Tomb of the Dragon King)
  - **↻ Repeatable places** can turn up in many cells, mixed in with the generated points of interest (for example Goblin Camp)
  - A name lives in one list only; **⇄ Move to…** moves the selected place to the other list
  - **💾 Save Places** / **📂 Load Places** save and load both lists together (JSON, or text with `[Unique]` and `[Repeatable]` headings). A places file from an earlier version loads as repeatable places, which is how it used to work
- Click **▶ Generate Map** to create your world

### 3. Map View
- **Interactive Canvas**: Click on any hex (or square) to select it
  - **Zoom**: mouse wheel zooms in and out around the pointer; the **−** / **+** buttons, **Fit** (whole map in the window) and **1:1** (your default size from Settings) float over the map's top-right corner. The keys **+**, **−** and **0** (fit) work after clicking the map
  - **Pan**: drag the map with the left, middle or right mouse button; **Shift+wheel** scrolls sideways and **Ctrl+wheel** up and down
  - Zoomed far out, terrain symbols are hidden so the map stays readable
  - **👁 Reveal Selected** / **🔒 Hide Selected** mark hexes explored or unexplored
  - **🌫️ Toggle Fog** shows or hides unexplored hexes
  - **⛰ Height View** colours hexes by elevation and prints the height of each hex
  - **🧊 3D** opens the tilted perspective view (see below)
  - **🏰 TaleSpire** exports the map as TaleSpire slabs (see below)
  - **🔁 Regenerate** makes a new map with the same settings and a new seed (the seed is shown top right; type it into Map Setup to get that map back). If an open 3D view is showing, it switches to the new map and keeps the camera
- **Legend**: The terrains and subtypes on this map, plus the symbol key
- **Notes Panel**: terrain and subtype, elevation, climate, river (name and flow direction), lake or sea name and depth, settlements, POIs, and your own notes
- **💾 Save Map**: Save your map as a JSON file for later use
- **🎲 Foundry VTT**: Export the map as a Foundry scene (see below)

### 4. Settings
- **Default cell size**: The size of hexes or squares at 1:1 zoom (15-50 pixels)
- **Show Grid Lines**: Toggle hex borders
- **Show Coordinates**: Display coordinate numbers on hexes
- **Elevation Shading**: Hillshade the map from the height data
- **Show Rivers** and **Show Settlement Names**
- **Elevation units**: metres or feet

## Map Shape from an Image

1. Click **🖼 Shape from Image…** in Map Setup and **📂 Open Image…** (PNG, JPG, WEBP...).
2. **Select the area** by clicking on the picture:
   - **Land (not water)** picks the land mass you click, separated from blue/teal sea (good for islands like Chult)
   - **Colour match** picks the connected area of a similar colour; adjust **Colour tolerance** (good for regions like the Anauroch desert)
   - **Water** picks seas and lakes
   - **Skip the picture's border/frame** stops map frames and margins from joining unrelated areas
   - **Replace / Add / Subtract** decide how a click changes the current selection
3. **Edit freehand** with the **Brush** (paint, or right-drag to erase) and the **Lasso** (draw a loop to add, or cut with Subtract). **Fill holes** swallows labels, symbols, lakes and peaks inside the area; **Smooth**, **Grow**, **Shrink**, **Invert** and **↶ Undo** (Ctrl+Z) help tidy up.
4. **Scale**: either *hexes across the area*, or *map distance* (the picture's width in miles plus miles per hex). Choose how much of a hex must be covered to count, and watch the yellow hex preview and the size readout.
5. **Outside the shape**: *open sea* (islands and coasts) or *empty*, not part of the map (inland regions).
6. Click **✔ Use This Shape**, then **▶ Generate Map**.

The starting town is placed on the shape's edge in the chosen direction, the dark frontier percentage applies to the shape's land, rivers run off the shape's edge or into the sea, and the shape is saved with the map so **Regenerate** reuses it.

## 3D View

Click **🧊 3D View** on the map screen to open a separate window with a perspective model of the map.
- **Rotation** (0–360°) and **Tilt** (10° low angle to 90° top-down) sliders, or drag on the view: left/right rotates, up/down tilts. Arrow keys work too
- **Height exaggeration** makes the relief easier to read (heights are to scale with each other, exaggerated against the hex width)
- **Views**: Top-down, Isometric, Low angle, From the south, ±45° steps, **Spin** to turn it continuously, and **Reset view**
- Mouse wheel zooms, right-drag (or middle-drag) pans
- **Colour** by terrain or by height; toggle rivers, settlements and landmarks, all POIs, settlement names, hex outlines and perspective
- **Respect fog of war** flattens unexplored hexes to grey so the view doesn't spoil the map
- Click a hex column to select it on the main map
- **📷 Save Image** writes the current view to a PNG (needs Pillow)

On very large maps, side walls and markers are skipped while you drag, then redrawn when you let go.

## TaleSpire Export

Click **🏰 TaleSpire** on the map screen. TaleSpire builds boards from 3D tiles and shares them as *slabs* (text you paste with Ctrl+V), so the export builds your map out of real TaleSpire tiles:
- Each hex becomes a hex-shaped patch of 1×1 ground tiles (on a square map, each square becomes an exact block of N×N tiles) (grass, snow, sand, stone, mud, cracked dirt, jungle) at the hex's height. Cliffs are filled solid, rivers are cut as channels, and sea and lake beds sit below the shore.
- Trees, pines, jungle trees, dead trees, cacti, boulders and rocks are scattered by terrain.

Options: **tiles per hex** (3–12; 1 tile = 5 ft), **tallest ground** in tiles, **smooth slopes** or **terraced hexes**, tree and rock density, river channels, **all hexes** or **explored hexes only**, and a **reveal kit**.

**Fog of war.** The terrain is real geometry aligned to TaleSpire's 1×1×1 grid, so creature line of sight (Vision Limits) and fog of war are blocked by hills, cliffs and trees. The reveal kit adds one slab per hex plus a base slab of the explored hexes. Paste the base, then paste each hex as the party discovers it. Alternatively, paste the whole map and use hide volumes.

**Pasting.** TaleSpire accepts about 30 KB per paste, so bigger maps come in several pieces. Every slab has a small pebble at the map's south-west corner: place each piece (and each reveal hex) so its pebble sits on the first piece's pebble, and everything lines up. The result window has a **📋 Copy** button for each piece. The export also writes:
- `<name>-talespire.txt` – all pieces plus instructions
- `<name>-talespire-places.txt` – every settlement and point of interest with its tile position from the pebble
- `<name>-talespire-reveal.txt` – the reveal kit

Notes: TaleSpire has one water level per board. Set it just above the sea floor for seas; lakes above sea level appear as dug hollows. Very large maps (more than ~300 tiles across) can't be seen from a single spot in TaleSpire. The slabs use TaleSpire's published slab format (version 2) and built-in assets only, so no mods are needed.

## Foundry VTT Export

Click **🎲 Foundry VTT** on the map screen and choose a scene name, grid size (pixels per hex), distance per hex (default 6 miles) and the folder the image will live in inside Foundry (default `hexmaps`). Options:
- **Map pins**: explored hexes only (spoiler-free), every settlement and POI (GM), or none. Pins have no journal entry, so players can see them.
- **Bake fog of war into the image** to make a player-facing map
- **Show settlement names on the image**

The export writes `<name>-<date-time>.png` and `<name>-foundry-scene.json`. Each export gets a new image name on purpose: Foundry and browsers cache images by path, and an older image of a different size would be stretched over the new scene and drift out of alignment. To use them:
1. Put the PNG in your Foundry user data folder under `Data/hexmaps/` (or upload it there with Foundry's File Browser).
2. In Foundry, create a new scene, right-click it in the Scenes sidebar, choose **Import Data** and pick the JSON file.
3. The scene's grid is set to **Hexagonal Columns (Odd)**, sized to the image, so every hex lines up with a Foundry grid space. Square maps use Foundry's **Square** grid, and the image is exactly width × height grid squares.

Pick your **Foundry version** in the export dialog (v12 or newer is the default). Foundry v12+ centres the top row of half the columns on the scene's top edge, so in that mode the image has a half-hex margin along the top and your map starts in Foundry's second row. The scene file is stamped with a Foundry core version and `legacyHex: false`; older exports without these made Foundry fall back to pre-v10 "legacy" hex sizing (hexes about 13% too small), so re-export any map you imported with an earlier version of this app.

The scene format targets Foundry VTT v11-v13. You can also export a saved map from the command line:
```bash
python foundry_export.py my-map.json output-folder
```

## Map Features

### Terrain Continuity
The generator uses a cluster-based system with weighted compatibility to ensure natural terrain transitions:
- Biomes form coherent clusters of 5-12 hexes, and only the terrains you selected are used
- Mountains form ranges and connect through hills; forests and swamps form blobs
- Cold terrain leans north and arid terrain leans south on Prime Material maps
- The perilous frontier forms opposite the starting area

### Height and Water
- Elevation follows the terrain (swamps low, mountains high) with fractal noise and smoothing
- The sea floor deepens away from the coast
- Drainage is computed for the whole map, so lakes sit in basins and rivers run downhill. Gehenna is tilted, because it has no level ground

### Settlements
- Placed in habitable terrain, preferring river banks, coasts and lakeshores; coastal towns become ports
- Never placed in the perilous frontier or on water
- Named in the setting's style, with your factions (or the setting's)
- The starting hex gets the setting's capital: a City, a Planescape gate-town, a Pilgrim Haven, a Fortified Refuge...

### Points of Interest
- Setting- and terrain-specific names (Netherese Ruin, Uthgardt Barrow, Rilmani Way-Stone, Blood War Battlefield...)
- Rare canonical landmarks for some settings and planes
- Your **unique places**, each exactly once, spread out across the map (the notes panel marks them "(unique)")
- Your **repeatable places**, mixed in at random

## File Format

Maps are saved as JSON files with the following structure:
```json
{
  "grid": [...],
  "width": 25,
  "height": 20,
  "start_direction": "W",
  "factions": ["Red Hand", "Silver Circle"],
  "custom_locations": ["Goblin Camp"],
  "unique_places": ["The Crying Tower"],
  "grid_type": "hex",
  "created_at": "2025-01-01T12:00:00",
  "version": 2,
  "setting": "planescape",
  "plane": "outlands",
  "seed": 123456,
  "enabled_terrains": ["OUT_PLAINS", "OUT_FOREST"],
  "enabled_water": ["LAKE", "RIVER"],
  "frontier_pct": 40,
  "height_opts": {"min": null, "max": null, "ruggedness": 50, "feature": 50, "canyons": 20},
  "frontier_actual": 39.6,
  "water_bodies": {"river0": {"type": "river", "name": "the Grey River", "cells": 14}}
}
```

`grid_type` is `"hex"` (flat-topped, odd columns shifted down) or `"square"`; maps saved before it existed are hex maps. `custom_locations` holds the repeatable places.

Each cell contains:
- `terrain`: Biome type
- `explored`: Whether players have revealed this hex
- `settlement`: Settlement data (if present)
- `poi`: Point of interest data (if present); each item has a `kind`: `poi`, `landmark`, `unique` or `custom` (repeatable)
- `notes`: Custom campaign notes
- `subtype`: Terrain subtype (e.g. "Tundra Hills")
- `elevation`: Metres above sea level (negative = sea depth; for lakes, the water surface)
- `temperature`: Approximate °C
- `river`: Flow direction (`to`), what it flows into (`kind`), flow, name and any waterfall or rapids
- `water_name`, `depth`, `lake_id`, `outlet`: Lake and sea details

## Project Files

- `hex_map_generator.py` – the app (run this)
- `map_generation.py` – terrain, heights, hydrology, settlements, subtypes and POIs
- `setting_data.py` – settings, planes, terrains, subtypes, names and factions
- `render.py` – shared map drawing for the screen and the Foundry image
- `foundry_export.py` – Foundry VTT scene export
- `view3d.py` – the 3D tilted perspective view
- `shape_editor.py` – map shape from an image
- `talespire_export.py` – TaleSpire slab export

## Tips for West Marches Campaigns

1. **Start Small**: Begin with a 15x15 or 20x20 map, you can always generate a larger one later
2. **Use the Notes System**: Track important discoveries, rumors, or quest hooks for each location
3. **Toggle Fog of War**: Only reveal hexes as players explore them using the Reveal/Hide buttons
4. **Export Regularly**: Save your map after each session to track player progress
5. **Custom Content**: Add your campaign's unique factions and locations before generating
6. **Grimdark Zones**: Use these as endgame content - deadly areas far from civilization

## Troubleshooting

**"No module named 'customtkinter'" error:**
```bash
pip install customtkinter
```

**CustomTkinter installation fails:**
- Ensure you have Python 3.7+
- Try: `pip install --upgrade pip` then retry

**Executable won't run:**
- Ensure all dependencies are installed before building
- Try the `--onefile` build
- Check Windows Defender/antivirus isn't blocking it

**Foundry grid doesn't line up with the map image:**
- Make sure the scene uses the image from the *same* export as the JSON (the names share the export date/time)
- Import into a new scene, and pick the matching **Foundry version** in the export dialog

**Map looks too small/large:**
- Adjust hex size in Settings before generating
- Or regenerate with different map dimensions

## Dependencies

- **Python 3.8+**
- **customtkinter** >= 5.2.0
- **pillow** >= 9.2.0 (shape editor, Foundry VTT map image, saving 3D views)

## License

This tool is free to use and modify for your campaigns. Like the original, it is released under the GNU General Public License v3.0 (see `LICENSE`).

## Credits

Created for D&D West Marches campaigns - explore, survive, and map the wilderness!

- Original app: [Caliban0101/westmarches-hexmapgenerator](https://github.com/Caliban0101/westmarches-hexmapgenerator)
- This fork: [Acememo/westmarches-hex-square-mapgenerator](https://github.com/Acememo/westmarches-hex-square-mapgenerator)
- **CustomTkinter** by Tom Schimansky - https://github.com/TomSchimansky/CustomTkinter
- Forgotten Realms and Planescape are settings of Dungeons & Dragons by Wizards of the Coast; this is an unofficial fan tool. TaleSpire is made by Bouncyrock; Foundry Virtual Tabletop by Foundry Gaming. Neither is affiliated with this project.

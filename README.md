# West Marches Hex & Square Map Generator (CustomTkinter Edition)

A desktop app with a dark theme that generates hex **or square** exploration maps for D&D West Marches style campaigns, with real height data, setting-specific flavour, a 3D view, and exports to Foundry VTT, Roll20 and TaleSpire.

> **This is a fork** of [Caliban0101/westmarches-hexmapgenerator](https://github.com/Caliban0101/westmarches-hexmapgenerator). The original is a single-file hex map generator with a fixed set of biomes. This fork adds everything listed under [What's new in this fork](#whats-new-in-this-fork); the rest of this README describes the app as it is now.

## What's new in this fork

Compared with the original repository:

| Area | Original | This fork |
|---|---|---|
| Grid | Hexes only | **Hexes or squares** (8-way square grid, diagonal step = one move) |
| Campaign setting | One generic grimdark flavour | **Generic Fantasy**, **Forgotten Realms** and **Planescape** (pick any of 17 planes and any of their **76 known layers** - all nine Hells, the Seven Heavens, 21 well-known Abyss layers... - or, on the Outlands, any of its 16 gate-towns); names, settlements, factions, POIs and hazards all follow the setting |
| Terrain | All biomes always used | **Choose which terrains and water features** to use; **terrain subtypes** (Tundra Hills, Oasis, Canyon, Mangrove Swamp, Floodplain...); more **tile symbols** |
| Height and water | No elevation | **Height for every cell**; seas below sea level, level lakes only in real basins with outlets, rivers that always flow downhill; **Terrain Height** settings (lowest/highest height, ruggedness, landform size, canyons, presets) |
| Frontier | Fixed opposite side | **Dark Frontier Percentage** (0-100% of the land) with a ragged border |
| Climate | — | Cold / Temperate / Warm / Tropical |
| Map shape | Rectangle | **Shape from an image**: trace an island or region from any map picture, edit it freehand, pick the scale |
| Places | One list of custom locations | **Unique places** (placed exactly once each) and **repeatable places**; **Save/Load Places** and **Save/Load Factions** |
| Map screen | Scrolling only | **Zoom** (mouse wheel around the pointer, − / + / Fit / 1:1 buttons), drag to pan, **🔁 Regenerate** with the same settings, **Height View** and hillshading, **🔎 Find a place** (jump to each unique place, landmark or settlement) |
| Water editing | — | **🖌 Paint water**: paint lakes, sea, rivers, springs or dry land by hand; the app works out where the water flows from the heights |
| Land editing | — | **⛏ Sculpt land**: raise, lower, smooth, flatten, slope, roughen or set the ground height; rivers and lakes follow the new heights |
| 3D | — | **Tilted 3D view** you can rotate 360°, tilt, exaggerate, zoom and save as PNG |
| Export | JSON save | **Foundry VTT scene** (image + scene file, grid aligned for v11-v13), **Roll20 page** (Universal VTT file sized to Roll20's grid) and **TaleSpire slabs** built from real tiles, with a per-cell reveal kit for fog of war |
| Language | English only | **14 interface languages**: English, Español, Français, Deutsch, Português (Brasil), Italiano, Nederlands, Polski, Русский, Українська, Türkçe, 中文（简体）, 日本語, 한국어 |
| Install | `pip install` by hand | **setup.bat** makes a private `.venv` with the requirements; **run.bat** starts the app from it |
| Code | One file | Split into modules (`map_generation.py`, `setting_data.py`, `render.py`, `view3d.py`, `shape_editor.py`, `foundry_export.py`, `roll20_export.py`, `talespire_export.py`, `i18n.py`); Pillow added as a dependency |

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
  - **Planescape** – choose the plane: **the Outlands** (start in any of the 16 gate-towns, with the Spireward rings of fading magic on the far side) or any Outer Plane: Mount Celestia, Bytopia, Elysium, the Beastlands, Arborea, Ysgard, Limbo, Pandemonium, the Abyss, Carceri, the Gray Waste, Gehenna, Baator, Acheron, Mechanus and Arcadia. Each plane has its own terrain, settlements, factions, landmarks (Golden Hills, Tower of Khin-Oin, Regulus, Nishrek...) and water (the River Styx in the Lower Planes, the River Oceanus in Elysium, the Beastlands and Arborea; none on Mechanus, Acheron or Limbo). Then pick the **layer** (see [Planescape Layers](#planescape-layers))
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
- **Paint water** – paint lakes, sea, rivers, springs or dry land on a generated map; lakes fill their basin and drain through an outlet river, painted rivers and springs run downhill
- **Sculpt land** – reshape the ground with raise, lower, smooth, flatten, slope, roughen and set-height brushes; the water re-flows to match
- **Find a place** – jump to each unique place, landmark or settlement, with gold rings showing where they all are
- **Custom Factions** and **Custom Places** – places come in two lists: **unique** places (each placed exactly once) and **repeatable** places (can turn up many times). **Save/Load Factions** and **Save/Load Places** buttons (JSON or text)
- **Fog of War**, **Notes**, **Save/Load Maps** (older maps still load)
- **Foundry VTT export** – a map image plus a scene file with a matching hex grid and map pins
- **Roll20 export** – a Universal VTT file for Roll20's Upload Background: a new page with the map sized to Roll20's hex or square grid
- **TaleSpire export** – the map built from real TaleSpire tiles and props as paste-ready slabs, with a per-hex reveal kit for fog of war

## Installation & Running

### Quick start on Windows: setup.bat and run.bat

1. Install [Python](https://www.python.org/downloads/) 3.8 or newer. In the installer tick **Add python.exe to PATH** (and keep **tcl/tk and IDLE** ticked).
2. Double-click **`setup.bat`**. It creates a private Python environment in a `.venv` folder next to the app and installs the requirements into it, so nothing is installed into your main Python. Run it again any time to repair or update the environment.
3. Double-click **`run.bat`** to start the app. If the environment isn't set up yet it offers to run `setup.bat` first. `run.bat console` (from a Command Prompt) keeps a console window open, which shows any error messages.

On macOS or Linux the same thing by hand:
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python hex_map_generator.py
```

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
- **🌐 Language** (top right): switch the whole app to another language

### 2. Map Setup
Each part of the setup page is its own bordered panel with a header bar and icon, so the sections are easy to tell apart.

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
  - For Planescape, pick the **plane**, then the **layer** in the box below it. On the Outlands that same box picks your starting **gate-town** instead (the Outlands is a single layer). Limbo and Mechanus have no layers. The terrain list, description, climate and water change with the layer, and the layer you picked is remembered for each plane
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
  - **🐉 Roll20** exports the map for Roll20 (see below)
  - **🏰 TaleSpire** exports the map as TaleSpire slabs (see below)
  - **🔁 Regenerate** makes a new map with the same settings and a new seed (the seed is shown top right; type it into Map Setup to get that map back). If an open 3D view is showing, it switches to the new map and keeps the camera
- **🔎 Find a place** (top of the sidebar): pick **★ Unique places**, **✪ Landmarks** or **⌂ Settlements**, then choose a name or step through them with **◀ ▶**. The map scrolls to it, selects it and flashes a ring around it; the count shows how many are explored. **Ring them** draws a gold ring around every place of that kind
- **🖌 Paint water** and **⛏ Sculpt land** (top-left of the map): see [Painting Water](#painting-water) and [Sculpting Land](#sculpting-land)
- **Legend**: The terrains and subtypes on this map, plus the symbol key
- **Notes Panel**: terrain and subtype, elevation, climate, river (name and flow direction), lake or sea name and depth, settlements, POIs, and your own notes
- **💾 Save Map**: Save your map as a JSON file for later use
- **🎲 Foundry VTT**: Export the map as a Foundry scene (see below)

### 4. Settings
- **Language**: the interface language; the whole app switches at once and remembers the choice
- **Default cell size**: The size of hexes or squares at 1:1 zoom (15-50 pixels)
- **Show Grid Lines**: Toggle hex borders
- **Show Coordinates**: Display coordinate numbers on hexes
- **Coordinate style**: `12,7` (column, row from 0, as in the notes panel) or `1308` (column and row from 01, the classic hex-crawl style); also the default for exports
- **Elevation Shading**: Hillshade the map from the height data
- **Show Rivers** and **Show Settlement Names**
- **Elevation units**: metres or feet

## Languages

The interface is translated into 14 languages: English, Spanish, French, German, Portuguese (Brazil), Italian, Dutch, Polish, Russian, Ukrainian, Turkish, Chinese (Simplified), Japanese and Korean. Pick one from **🌐 Language** on the main menu or at the top of **⚙ Settings**. On first start the app uses your system language if it is one of these, and English otherwise. The choice is saved in `settings.json` (in `%APPDATA%\westmarches-mapgen` on Windows, `~/.config/westmarches-mapgen` elsewhere), together with the display settings.

What is translated: every screen, button, dialog and message, the legend, the cell info panel, and the terrain, subtype, settlement, water and plane names.

What stays in English: the generated proper names (settlements, rivers, lakes, seas, places of interest, factions), the setting and layer descriptions, Planescape layer names such as Avernus or Stygia, and the instruction `.txt` files written next to the TaleSpire, Foundry and Roll20 exports. Saved maps store the internal keys, so a map saved in one language opens in any other.

Arabic, Hebrew, Hindi and other right-to-left or complex scripts are not offered, because Tk (the toolkit under CustomTkinter) does not lay them out correctly.

**Adding or fixing a translation.** `locales/messages.json` is the numbered list of English texts. Each `locales/<code>.tsv` file has one line per text: the number, a tab, then the translation (write a line break as `\n`, keep every `{placeholder}` and separate plural forms with `|`). After you add new texts to the code, run `python tools/extract_messages.py` to append them to the list, then `python tests/check_translations.py` to see what each language is missing. A text with no translation shows in English.

## Planescape Layers

Every Outer Plane except Limbo and Mechanus is a stack of layers, and each layer makes a different map. A layer changes the terrain mix (its own terrain is common, terrains it doesn't have are left out of the list), the temperature, the water and the realms placed on it.

| Plane | Layers |
|---|---|
| Mount Celestia | Lunia, Mercuria, Venya (Green Fields), Solania (Erackinor), Mertion, Jovar, Chronias |
| Bytopia | Dothion, Shurrock |
| Elysium | Amoria, Eronia, Belierin, Thalasia (mostly sea) |
| The Beastlands | Krigala, Brux (eternal night), Karasuthra (eternal twilight) |
| Arborea | Olympus, Ossa, Pelion |
| Ysgard | Ysgard, Muspelheim (fire), Nidavellir (caverns) |
| Pandemonium | Pandesmos, Cocytus, Phlegethon, Agathion |
| The Abyss | 21 well-known layers: 1 Plain of Infinite Portals, 4 Grand Abyss, 13 Blood Tor, 23 Iron Wastes, 45–47 Azzagrat, 66 Demonweb Pits, 74 Smaragd, 79 Emessu Tunnels, 88 Gaping Maw, 89 Shadowsea, 113 Thanatos, 176 Hollow's Heart, 181 Rotting Plain, 222 Shedaklah, 400 Woeful Escarand, 422 Death Dells, 471 Androlynne, 503 Torremor, 570 Shendilavri, 600 Endless Maze, 663 Zionyn |
| Carceri | Othrys, Cathrys, Minethys, Colothys, Porphatys (acid sea), Agathys (black ice) |
| The Gray Waste | Oinos, Niflheim, Pluton |
| Gehenna | Khalas, Chamada, Mungoth, Krangath |
| Baator | Avernus, Dis, Minauros, Phlegethos, Stygia (frozen sea), Malbolge, Maladomini, Cania, Nessus |
| Acheron | Avalas, Thuldanin, Tintibulus, Ocanthus |
| Arcadia | Abellio, Buxenus, and an unnamed third layer |

Abyss layer numbers follow the usual Planescape catalogue; different books number some layers differently. The layer is saved with the map, so **Regenerate** and **Load Map** keep it.

## Painting Water

Click **🖌 Paint water** on the map screen to paint water by hand. Pick a tool and a brush size (1–3 cells across), then click or drag on the map; right-drag still pans and the wheel still zooms.

| Tool | What happens |
|---|---|
| 🏞 **Lake** | The painted cells become a lake. The water fills the basin up to its lowest edge (the spill point) and leaves through an outlet river that runs downhill. If the basin around it is lower, the lake can spread a little to fill it. A lake touching the sea joins the sea |
| 🌊 **Sea** | The cells become sea, deepening away from the shore |
| 〰 **River** | Draw the river's course cell by cell. It runs from the higher end of your stroke to the lower end (or into the sea or lake it reaches), and its bed is cut down where needed so it always runs downhill; where it can't be cut lower it runs on a raised bank. After your last cell it carries on downhill to the nearest river, lake, sea or map edge. It stays where you drew it when you edit the map again |
| 💧 **Spring** | A river rises in that cell and runs downhill until it meets another river, a lake, the sea or the map edge |
| ⛰ **Land** | Dries cells out (sea or lake become land, taking the terrain around them) |
| ✕ **River** | Removes rivers: a painted river or spring is removed from that cell upstream, and no river from rainfall forms there or above it |

After each stroke the app works out the flow from the heights again (untick **Work out the flow after each stroke** to paint several strokes first, then press **💧 Work out flow**):
- every river runs downhill, every lake is level and drains through its outlet, and no land sits below sea level - the same rules the generator follows
- **Keep rivers from rainfall** keeps the rivers that rain on the land produces; untick it to keep only rivers from springs and lake outlets
- water that is still there keeps its name; new lakes, seas and rivers get names from the setting
- subtypes that depend on water (Floodplain, River Gorge, Oasis...) are updated where needed
- settlements are never flooded

**↶ Undo** goes back one step (up to 15). Painted water is saved with the map, and the 3D view updates as you paint. Planes without flowing water (Limbo, Acheron, Mechanus) have nothing to paint.

## Sculpting Land

Click **⛏ Sculpt land** on the map screen to change the ground height. The map switches to the height colours while you sculpt (untick **Show heights** to keep the normal map). Changed cells are previewed as you drag; when you let go, the water re-flows to fit the new ground.

| Tool | What it does |
|---|---|
| ⬆ **Raise** | Lifts the ground by the strength (a hill or ridge; with **Soft edges** the sides slope down) |
| ⬇ **Lower** | Digs the ground down (a valley or basin) |
| ≈ **Smooth** | Evens out bumps by blending each cell with its neighbours |
| ▬ **Flatten** | Brings the ground to the height of the cell where the stroke starts (a plateau or terrace) |
| ◢ **Slope** | Drag from one cell to another: an even slope between their two heights, as wide as the brush (a ramp, pass or valley floor) |
| ✶ **Rough** | Random bumps up to the strength (crags, badlands) |
| = **Set** | Sets the ground to the exact height typed in **Set height** |

- **Brush** is 1 to 13 cells across; **Strength** is how far one stroke raises or lowers (5–600 m, or feet if your units are feet). In one stroke each cell is changed once, so drag freely; stroke again to go further.
- Dry land stays above sea level and the sea floor stays under water (use Paint water's **Sea** and **Land** to change the coastline).
- **Deep basins fill with water**: a hollow you dig at least 5 m deep fills to its brim and becomes a lake (untick to have the ground fill in instead). Lowering the edge of a lake can drain it; lakes you didn't touch keep their level.
- Rivers re-flow to the new slopes; painted rivers stay on their course. Terrain types stay the same, and temperature and water-related subtypes update.
- **↶ Undo** shares the 15 steps with Paint water.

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

## Roll20 Export

Click **🐉 Roll20** on the map screen. Roll20 shows a map as a picture on a page, with its own grid drawn on top, so the export draws the picture to line up exactly with Roll20's grid:
- **Square maps**: one grid square per cell.
- **Hex maps** use Roll20's **Hex (H)** grid (flat-topped hexes in columns, the same layout as the app). Roll20 has two hex grids, so pick the one your game uses:
  - **Jumpgate** (Roll20's current engine) draws regular hexes, as wide across the flats as one grid square.
  - **Legacy** (older games) draws slightly irregular hexes. The picture is stretched 0.8% sideways to match, and you set the cell width to 0.8784171527.

The geometry comes from the hex grid values used by Roll20's own Hexploration mod script.

The export writes three files:
- `<name>-roll20.uvtt` – a **Universal VTT** file with the picture and its grid size. In Roll20 open the **Page Menu**, choose **Upload Background** and pick it: Roll20 makes a new page with the map on the Map layer and sets the page size and grid size. On a hex map, then open **Page Settings > Grid** and set the type to **Hex (H)** (for Legacy, also set the cell width as above), and set the page scale (for example 6 mi per cell).
- `<name>-roll20.png` (or `.jpg`) – the same picture, if you'd rather upload it yourself. The `.txt` file gives the page size, grid settings and image dimensions to use.
- `<name>-roll20.txt` – these steps, plus every settlement and place with its position on the page (as a GM list, explored cells only, or none).

Options: picture pixels per cell (50–200; more is sharper but bigger), PNG or JPEG, fog of war baked into the picture (a player map), settlement names on or off, and **cell coordinates baked on the picture** (all cells or explored only, `12,7` or `1308` style; the places list in the `.txt` uses the same style). Roll20 accepts uploads of up to 20 MB (Free), 50 MB (Plus) or 100 MB (Pro); the export warns when the file is bigger, or when the picture is over 8192 px on a side. Roll20's own **Fog of War** / **Explorer Mode** (Plus and Pro) can hide the map until the party explores it. If the grid is slightly off anyway, Roll20's **Grid Alignment** tool (Ctrl+Shift+A) can nudge it.

## Foundry VTT Export

Click **🎲 Foundry VTT** on the map screen and choose a scene name, grid size (pixels per hex), distance per hex (default 6 miles) and the folder the image will live in inside Foundry (default `hexmaps`). Options:
- **Map pins**: explored hexes only (spoiler-free), every settlement and POI (GM), or none. Pins have no journal entry, so players can see them.
- **Bake fog of war into the image** to make a player-facing map
- **Show settlement names on the image**
- **Bake cell coordinates on the image**: on **all cells** or **explored cells only**, in the app's style (`12,7`) or the classic hex-crawl style (`1308`: column then row, counted from 01). Your choice is remembered for the next export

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
- `roll20_export.py` – Roll20 export (Universal VTT file and picture)
- `planescape_layers.py` – the layers of the Planescape Outer Planes
- `talespire_export.py` – TaleSpire slab export
- `i18n.py` – interface languages; `locales/` holds the translations
- `tools/extract_messages.py` / `tests/check_translations.py` – update the list of texts / check every translation
- `setup.bat` / `run.bat` – Windows: create the `.venv` and install requirements / start the app from it

## Tips for West Marches Campaigns

1. **Start Small**: Begin with a 15x15 or 20x20 map, you can always generate a larger one later
2. **Use the Notes System**: Track important discoveries, rumors, or quest hooks for each location
3. **Toggle Fog of War**: Only reveal hexes as players explore them using the Reveal/Hide buttons
4. **Export Regularly**: Save your map after each session to track player progress
5. **Custom Content**: Add your campaign's unique factions and locations before generating
6. **Grimdark Zones**: Use these as endgame content - deadly areas far from civilization

## Troubleshooting

**"No module named 'customtkinter'" error:**
- Start the app with `run.bat` (after `setup.bat`), or install the requirements: `pip install -r requirements.txt`

**setup.bat says Python or tkinter is missing:**
- Install Python from python.org with **Add python.exe to PATH** ticked; for tkinter, run the installer again, choose **Modify** and tick **tcl/tk and IDLE**
- If `.venv` gets into a bad state, delete the `.venv` folder and run `setup.bat` again

**CustomTkinter installation fails:**
- Ensure you have Python 3.8+
- Try: `pip install --upgrade pip` then retry

**Executable won't run:**
- Ensure all dependencies are installed before building
- Try the `--onefile` build
- Check Windows Defender/antivirus isn't blocking it

**Foundry grid doesn't line up with the map image:**
- Make sure the scene uses the image from the *same* export as the JSON (the names share the export date/time)
- Import into a new scene, and pick the matching **Foundry version** in the export dialog

**Roll20 grid doesn't line up with the map:**
- On a hex map, set the page grid to **Hex (H)**, not Hex (V)
- Check you exported for the right engine: Legacy needs the cell width from the export (0.8784171527); Jumpgate keeps it as Roll20 set it
- If you uploaded the picture by hand, give it exactly the dimensions in the `.txt` file and put its top-left corner on the page's top-left corner

**Map looks too small/large:**
- Zoom with the mouse wheel or the − / + / Fit buttons, or change the default cell size in Settings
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

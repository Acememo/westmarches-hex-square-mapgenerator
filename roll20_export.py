"""Roll20 export.

Roll20 takes a map as a picture on a page whose grid you line up with it.  This
module renders the map so it lines up with Roll20's own grid without manual
fiddling, and writes:

* ``<name>-roll20.uvtt`` - a Universal VTT file.  In Roll20 choose
  Page Menu > Upload Background and pick it: Roll20 makes a new page with the
  map on the Map layer and the page size and grid cell size already set.
* ``<name>-roll20.png`` (or ``.jpg``) - the same picture, for a manual upload.
* ``<name>-roll20.txt`` - the page settings to use, and where every settlement
  and point of interest is on the page.

Grid geometry (page pixels, 70 per grid unit, times the page's cell width):

* Square: cells of 70 px from the page's top-left corner.
* Hex (H), the flat-topped column layout this app uses (odd columns shifted
  down half a hex):
  - Jumpgate (Roll20's current engine) draws regular hexagons 70 px across the
    flats, cell (0,0) centred at (70/sqrt(3), 35).
  - The legacy engine draws slightly wide hexagons: column step
    69.585127490377 px, row step 79.688789983504 px, cell (0,0) at (47, 40.5).
    With a cell width of 70 / 79.688789983504 = 0.87842 the rows are 70 px apart,
    and the picture is stretched 0.83% sideways to match.
  These are the values Roll20's own Hexploration mod script uses.
"""
import base64
import io
import json
import math
import os
import re

import render
from foundry_export import paint_ops
from map_generation import SQRT3, grid_geometry

UNIT = 70.0                                   # Roll20 page pixels per grid unit
LEGACY_COL = 69.585127490377
LEGACY_ROW = 79.688789983504
LEGACY_ORIGIN = (47.0, 40.5)
LEGACY_CELL = UNIT / LEGACY_ROW               # cell width that makes legacy rows 70 px apart
LEGACY_STRETCH = (LEGACY_COL / LEGACY_ROW) / (1.5 / SQRT3)   # ~1.00830

UPLOAD_LIMITS_MB = {'Free': 20, 'Plus': 50, 'Pro': 100}
BIG_SIDE = 8192                               # browsers may scale textures above this down


def _slug(name):
    s = re.sub(r'[^A-Za-z0-9]+', '-', name or 'map').strip('-').lower()
    return s or 'map'


def page_geometry(map_data, px_per_cell, engine='jumpgate'):
    """Picture layout for Roll20.

    Returns dict(size, kx, ox, oy, w, h, units_w, units_h, cell_width, grid) where
    size is the renderer's cell size, kx the sideways stretch, (ox, oy) where cell
    (0,0)'s centre goes in the unstretched picture, (w, h) the final picture size in
    pixels (a whole number of grid units), units_* the page size in grid units, and
    cell_width the Roll20 cell width to use.
    """
    G = grid_geometry(map_data)
    W, H = map_data['width'], map_data['height']
    p = float(px_per_cell)                    # picture pixels per 70 page pixels
    size = p / SQRT3
    if G.kind == 'square':
        kx, ox, oy, cell_width, grid = 1.0, p / 2, p / 2, 1.0, 'Square'
    elif engine == 'legacy':
        kx = LEGACY_STRETCH
        ox = LEGACY_ORIGIN[0] * LEGACY_CELL * p / UNIT / kx
        oy = LEGACY_ORIGIN[1] * LEGACY_CELL * p / UNIT
        cell_width, grid = LEGACY_CELL, 'Hex (H)'
    else:
        kx, ox, oy, cell_width, grid = 1.0, size, p / 2, 1.0, 'Hex (H)'
    x0, y0, x1, y1 = G.bounds(W, H, size)
    right = (ox + x1) * kx                    # right edge of the last cell, final pixels
    bottom = oy + y1
    units_w = max(1, int(math.ceil(right / p - 1e-6)))
    units_h = max(1, int(math.ceil(bottom / p - 1e-6)))
    return {'size': size, 'kx': kx, 'ox': ox, 'oy': oy, 'p': p,
            'w': int(round(units_w * p)), 'h': int(round(units_h * p)),
            'units_w': units_w, 'units_h': units_h, 'cell_width': cell_width, 'grid': grid}


def cell_page_xy(map_data, q, r, geo):
    """Centre of cell (q, r) in Roll20 page pixels (the picture spans units_w x units_h x 70 px)."""
    G = grid_geometry(map_data)
    x, y = G.center(q, r, geo['size'])
    px = (x + geo['ox']) * geo['kx']
    py = y + geo['oy']
    scale = UNIT / geo['p']
    return px * scale, py * scale


def render_image(map_data, profile, px_per_cell=100, engine='jumpgate', fog=False, labels=True,
                 supersample=2, coords=False, coords_format='qr'):
    """Render the map picture for Roll20.  Returns (PIL image, geometry)."""
    from PIL import Image
    geo = page_geometry(map_data, px_per_cell, engine)
    ss = supersample
    raw_w = int(math.ceil(geo['w'] / geo['kx']))
    ops = render.build_ops(map_data, profile, geo['size'] * ss, geo['ox'] * ss, geo['oy'] * ss, {
        'fog': fog, 'selected': None, 'grid': True, 'coords': coords, 'coords_format': coords_format,
        'labels': labels, 'shading': True, 'rivers': True, 'height_view': False,
    })
    img = Image.new('RGB', (raw_w * ss, geo['h'] * ss), '#1f2937')
    paint_ops(img, ops, ss)
    img = img.resize((geo['w'], geo['h']), Image.LANCZOS)
    return img, geo


def build_uvtt(image_bytes, geo):
    """A Universal VTT (format 0.3) document holding the picture and its grid."""
    return {
        'format': 0.3,
        'resolution': {
            'map_origin': {'x': 0, 'y': 0},
            'map_size': {'x': geo['units_w'], 'y': geo['units_h']},
            'pixels_per_grid': int(round(geo['p'])),
        },
        'line_of_sight': [],
        'objects_line_of_sight': [],
        'portals': [],
        'environment': {'baked_lighting': True, 'ambient_light': 'ffffffff'},
        'lights': [],
        'image': base64.b64encode(image_bytes).decode('ascii'),
    }


def _places(map_data, geo, explored_only, coords_format='qr'):
    rows = []
    for r, row in enumerate(map_data['grid']):
        for q, c in enumerate(row):
            if c.get('terrain') == 'VOID' or (explored_only and not c.get('explored')):
                continue
            what = []
            s = c.get('settlement')
            if s:
                what.append(f"{s.get('name', 'Settlement')} ({s.get('type', 'settlement')})")
            for i in (c.get('poi') or {}).get('items', []):
                tag = ' [unique]' if i.get('kind') == 'unique' else ' [landmark]' if i.get('kind') == 'landmark' else ''
                what.append(i['name'] + tag)
            if what:
                x, y = cell_page_xy(map_data, q, r, geo)
                rows.append((render.coord_label(q, r, coords_format), x, y, '; '.join(what)))
    return rows


def export(map_data, profile, out_dir, name, px_per_cell=100, engine='jumpgate', image_format='png',
           fog=False, labels=True, distance=6, units='mi', places='all', coords=False, coords_format='qr'):
    """Write the Roll20 files.  Returns dict(paths, geometry, warnings, uvtt_mb, image_mb)."""
    G = grid_geometry(map_data)
    cn = G.cell_name
    img, geo = render_image(map_data, profile, px_per_cell, engine, fog, labels, coords=coords,
                            coords_format=coords_format)
    slug = _slug(name)
    fmt = 'jpg' if str(image_format).lower() in ('jpg', 'jpeg') else 'png'
    buf = io.BytesIO()
    if fmt == 'jpg':
        img.save(buf, 'JPEG', quality=90)
    else:
        img.save(buf, 'PNG')
    data = buf.getvalue()

    img_path = os.path.join(out_dir, f'{slug}-roll20.{fmt}')
    with open(img_path, 'wb') as f:
        f.write(data)
    uvtt_path = os.path.join(out_dir, f'{slug}-roll20.uvtt')
    with open(uvtt_path, 'w', encoding='utf-8') as f:
        json.dump(build_uvtt(data, geo), f)

    image_mb = len(data) / 1e6
    uvtt_mb = os.path.getsize(uvtt_path) / 1e6
    warnings = []
    biggest = max(uvtt_mb, image_mb)
    over = [t for t, lim in UPLOAD_LIMITS_MB.items() if biggest > lim]
    if over:
        warnings.append(f"The upload is {biggest:.1f} MB, over Roll20's limit for {', '.join(over)} accounts "
                        f"({', '.join(f'{t} {UPLOAD_LIMITS_MB[t]} MB' for t in UPLOAD_LIMITS_MB)}). Use fewer "
                        f"pixels per {cn} or JPEG.")
    if max(geo['w'], geo['h']) > BIG_SIDE:
        warnings.append(f"The picture is {geo['w']} × {geo['h']} px. Pictures over {BIG_SIDE} px on a side "
                        f"may look blurry or load slowly in Roll20; fewer pixels per {cn} helps.")

    hexy = G.kind != 'square'
    pw, ph = geo['units_w'], geo['units_h']
    cw = geo['cell_width']
    lines = [
        f"Roll20 export: {name}",
        f"{map_data['width']} × {map_data['height']} {cn}{'es' if cn == 'hex' else 's'}, "
        f"{px_per_cell} picture pixels per {cn}, {'legacy' if engine == 'legacy' and hexy else 'Jumpgate'} grid",
        "",
        "EASIEST: UPLOAD THE .uvtt FILE",
        f"1. In your Roll20 game open the Page Menu, choose Upload Background and pick {os.path.basename(uvtt_path)}.",
        "   Roll20 makes a new page with the map on the Map layer and sets the page size and grid size.",
    ]
    if hexy and engine == 'legacy':
        lines += [
            "2. Open that page's Page Settings > Grid and set the type to Hex (H) (flat-topped hexes in columns).",
            f"3. Multiply the Cell Width Roll20 set by {LEGACY_CELL:.10f} (if it says 1, enter {LEGACY_CELL:.10f}).",
            "   The legacy hex grid is not quite regular; this picture is drawn to match it.",
        ]
    elif hexy:
        lines += [
            "2. Open that page's Page Settings > Grid and set the type to Hex (H) (flat-topped hexes in columns).",
            "   Leave the cell width as it is: Jumpgate hexes are as wide across the flats as one grid square.",
        ]
    else:
        lines += ["2. The grid is already right (Square)."]
    lines += [
        f"{'4' if hexy and engine == 'legacy' else '3'}. Set the page scale to {distance:g} {units} per cell "
        f"(Page Settings > Grid > Scale).",
        "",
        "Or upload the picture yourself:",
        f"- Page Settings: width {pw}, height {ph} units; grid {geo['grid']}; cell width "
        f"{cw if cw != 1 else 1:.10g}; scale {distance:g} {units}.",
        f"- Drag {os.path.basename(img_path)} onto the Map layer, then right-click it > Advanced > Set Dimensions "
        f"and enter {int(round(pw * UNIT))} × {int(round(ph * UNIT))} px. Drag it so its top-left "
        "corner sits exactly on the page's top-left corner (hold Alt while dragging to turn off snapping).",
        "",
        "If the grid is a little off, the Grid Alignment tool (Ctrl+Shift+A) can nudge it.",
        "Roll20's Fog of War / Explorer Mode (Plus and Pro) can hide the map until the party explores it.",
    ]
    if warnings:
        lines += ["", "WARNINGS"] + ['- ' + w for w in warnings]
    if places != 'none':
        rows = _places(map_data, geo, places == 'explored', coords_format)
        lines += ["", f"PLACES (page pixels from the page's top-left corner; "
                      f"{'explored ' + cn + 's only' if places == 'explored' else 'GM list - spoilers'})"]
        lines += [f"  {cn} {lab:>5}  x {x:7.0f}  y {y:7.0f}  {what}" for lab, x, y, what in rows] or ["  (none)"]
    txt_path = os.path.join(out_dir, f'{slug}-roll20.txt')
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return {'paths': [uvtt_path, img_path, txt_path], 'geometry': geo, 'warnings': warnings,
            'uvtt_mb': uvtt_mb, 'image_mb': image_mb}

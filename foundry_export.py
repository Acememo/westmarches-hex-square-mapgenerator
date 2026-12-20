"""
Foundry VTT scene export.

Writes two files:
  * <name>.png               the map image, sized to Foundry's hex grid
  * <name>-foundry-scene.json scene data for Foundry's "Import Data"

The scene uses Foundry's "Hexagonal Columns - Odd" grid (flat-topped hexes,
odd columns shifted down), which is the layout this app uses, so every hex in
the picture sits exactly in a Foundry grid space. Settlements and points of
interest become map notes (pins). Square maps use Foundry's square grid.

Alignment details:
  * The scene carries a core version stamp and flags.core.legacyHex = false.
    Without them Foundry treats the import as a pre-v10 scene and switches on
    "legacy" hex sizing, which makes its hexes 0.866x too small.
  * Foundry v12 and newer centre the first row of the unshifted (even) columns
    on the scene's top edge. The image therefore gets a half-row margin at the
    top and the map's row r sits in Foundry row r + 1 ("v12" layout).
  * Foundry v11 starts the grid with whole hexes at the top-left ("v11" layout).
"""

import json
import math
import os
import random
import string
import sys

import render
from map_generation import SQRT3, grid_geometry

FOUNDRY_HEX_COLUMNS_ODD = 4   # CONST.GRID_TYPES.HEXODDQ
FOUNDRY_SQUARE = 1            # CONST.GRID_TYPES.SQUARE

SYMBOL_FONTS = [
    'C:/Windows/Fonts/seguisym.ttf',
    '/System/Library/Fonts/Apple Symbols.ttf',
    '/Library/Fonts/Arial Unicode.ttf',
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/TTF/DejaVuSans.ttf',
    '/usr/share/fonts/dejavu/DejaVuSans.ttf',
    'seguisym.ttf', 'DejaVuSans.ttf',
]
LABEL_FONTS = [
    'C:/Windows/Fonts/segoeuib.ttf', 'C:/Windows/Fonts/arialbd.ttf',
    '/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/Library/Fonts/Arial Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf',
]

NOTE_ICONS = [
    (('gate-town', 'city', 'capital', 'temple-city'), 'icons/svg/city.svg'),
    (('port',), 'icons/svg/anchor.svg'),
    (('fort', 'keep', 'citadel', 'fortress', 'hold', 'garrison', 'bastion', 'castle',
      'stronghold', 'war-hold', 'armory'), 'icons/svg/castle.svg'),
    (('tower', 'spire', 'lighthouse', 'watch'), 'icons/svg/tower.svg'),
    (('temple', 'shrine', 'monastery', 'altar', 'abbey', 'hospice', 'cloister', 'chapel',
      'hermitage', 'oracle'), 'icons/svg/temple.svg'),
    (('camp', 'outpost', 'post', 'caravanserai', 'warcamp', 'battlefield', 'front'), 'icons/svg/sword.svg'),
    (('inn', 'hall', 'tavern', 'mead'), 'icons/svg/tankard.svg'),
    (('village', 'hamlet', 'thorp', 'steading', 'burg', 'town', 'den', 'lodge', 'hut', 'hovel',
      'farmstead', 'burrow'), 'icons/svg/village.svg'),
    (('ruin', 'wreckage', 'remains'), 'icons/svg/ruins.svg'),
    (('cave', 'cavern', 'grotto', 'lair', 'warren', 'tunnel', 'sinkhole', 'pit', 'shaft', 'hollow'),
     'icons/svg/cave.svg'),
    (('tomb', 'crypt', 'barrow', 'grave', 'ossuary', 'mausoleum', 'cairn', 'bone', 'necropolis', 'mound'),
     'icons/svg/skull.svg'),
    (('mine', 'forge', 'quarry', 'delve', 'vault', 'hoard'), 'icons/svg/coins.svg'),
    (('portal', 'gate', 'rift', 'crossing', 'arch', 'nexus', 'stones', 'monolith', 'obelisk', 'stone'),
     'icons/svg/obelisk.svg'),
    (('wreck', 'dock', 'cove', 'pier', 'harbor', 'isle', 'islet', 'island'), 'icons/svg/anchor.svg'),
    (('grove', 'tree', 'glade', 'wood', 'thicket', 'circle', 'bower', 'orchard'), 'icons/svg/oak.svg'),
    (('falls', 'spring', 'well', 'pool', 'oasis', 'fountain', 'moonwell'), 'icons/svg/waterfall.svg'),
    (('mill', 'windmill', 'workshop'), 'icons/svg/windmill.svg'),
    (('bridge',), 'icons/svg/bridge.svg'),
    (('peak', 'pass', 'aerie', 'eyrie', 'summit'), 'icons/svg/mountain.svg'),
    (('statue', 'monument', 'realm', 'palace', 'estate'), 'icons/svg/statue.svg'),
]


def note_icon(text, default='icons/svg/book.svg'):
    t = text.lower()
    for keys, icon in NOTE_ICONS:
        if any(k in t for k in keys):
            return icon
    return default


def foundry_id():
    alphabet = string.ascii_letters + string.digits
    return ''.join(random.choice(alphabet) for _ in range(16))


def slugify(text):
    keep = ''.join(ch if ch.isalnum() else '-' for ch in text.lower())
    while '--' in keep:
        keep = keep.replace('--', '-')
    return keep.strip('-') or 'hex-map'


def _find_font(candidates, px):
    from PIL import ImageFont
    for path in candidates:
        try:
            return ImageFont.truetype(path, px)
        except (OSError, IOError):
            continue
    try:
        return ImageFont.load_default(size=px)
    except TypeError:
        return ImageFont.load_default()


LAYOUTS = {'v12': '12.331', 'v11': '11.315'}   # layout -> core version stamped on the scene


def scene_geometry(map_data, grid_px, layout='v12'):
    """Return (cell size, image width, image height, centre x of cell 0,0, centre y of cell 0,0).

    For square maps Foundry's squares start at the scene's top-left corner, so the
    picture is exactly width x height grid squares (cell side = grid_px)."""
    size = grid_px / SQRT3
    W, H = map_data['width'], map_data['height']
    if grid_geometry(map_data).kind == 'square':
        return size, int(grid_px * W), int(grid_px * H), grid_px / 2, grid_px / 2
    img_w = int(math.ceil(1.5 * size * (W - 1) + 2 * size))
    if layout == 'v11':
        oy = grid_px / 2
        img_h = int(math.ceil(grid_px * H + (grid_px / 2 if W > 1 else 0)))
    else:
        # Foundry v12+: even-column row centres lie on multiples of the grid size,
        # starting on the top edge, so the map starts in Foundry row 1.
        oy = grid_px
        img_h = int(math.ceil(grid_px * (H + (1 if W > 1 else 0.5))))
    return size, img_w, img_h, size, oy


def paint_ops(img, ops, ss=1):
    """Draw render operations (polygons, lines, text) onto a Pillow image.
    Coordinates in ops must already be multiplied by ss (the supersample factor)."""
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    fonts = {}

    def font(kind, px):
        key = (kind, px)
        if key not in fonts:
            fonts[key] = _find_font(SYMBOL_FONTS if kind == 'symbol' else LABEL_FONTS, px)
        return fonts[key]

    for op in ops:
        if op['t'] == 'poly':
            pts = [(x, y) for x, y in op['pts']]
            if op['fill']:
                draw.polygon(pts, fill=op['fill'])
            if op['outline'] and op['width']:
                w = max(1, int(round(op['width'] * ss * 0.6)))
                draw.line(pts + [pts[0]], fill=op['outline'], width=w, joint='curve')
        elif op['t'] == 'line':
            pts = op['pts']
            if op.get('smooth') and len(pts) == 3:
                (x0, y0), (x1, y1), (x2, y2) = pts
                pts = []
                for i in range(13):
                    t = i / 12
                    a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
                    pts.append((a * x0 + b * x1 + c * x2, a * y0 + b * y1 + c * y2))
            w = max(1, int(round(op['width'])))
            draw.line(pts, fill=op['color'], width=w, joint='curve')
            rad = w / 2
            for x, y in (pts[0], pts[-1]):
                draw.ellipse([x - rad, y - rad, x + rad, y + rad], fill=op['color'])
        elif op['t'] == 'text':
            f = font(op.get('font', 'symbol'), max(6, int(op['px'])))
            if op.get('shadow'):
                d = max(1, int(op['px'] * 0.06))
                draw.text((op['x'] + d, op['y'] + d), op['text'], font=f, fill=op['shadow'], anchor='mm')
            draw.text((op['x'], op['y']), op['text'], font=f, fill=op['color'], anchor='mm')


def render_png(map_data, profile, path, grid_px=100, fog=False, labels=True, supersample=2, layout='v12',
               coords=False, coords_format='qr'):
    """Render the map to a PNG that lines up with a Foundry hex grid."""
    from PIL import Image
    size, img_w, img_h, ox, oy = scene_geometry(map_data, grid_px, layout)
    ss = supersample
    ops = render.build_ops(map_data, profile, size * ss, ox * ss, oy * ss, {
        'fog': fog, 'selected': None, 'grid': True, 'coords': coords, 'coords_format': coords_format,
        'labels': labels, 'shading': True, 'rivers': True, 'height_view': False,
    })
    img = Image.new('RGB', (img_w * ss, img_h * ss), '#1f2937')
    paint_ops(img, ops, ss)

    if ss > 1:
        img = img.resize((img_w, img_h), Image.LANCZOS)
    img.save(path)
    return img_w, img_h


def build_scene(map_data, profile, img_src, img_w, img_h, grid_px=100, distance=6, units='mi',
                pins='explored', scene_name='Hex Map', layout='v12'):
    size, _, _, ox, oy = scene_geometry(map_data, grid_px, layout)
    G = grid_geometry(map_data)
    notes = []
    grid = map_data['grid']
    for r in range(map_data['height']):
        for q in range(map_data['width']):
            cell = grid[r][q]
            if pins == 'none':
                continue
            if pins == 'explored' and not cell.get('explored'):
                continue
            cx, cy = G.center(q, r, size)
            x, y = int(round(cx + ox)), int(round(cy + oy))
            if cell.get('settlement'):
                s = cell['settlement']
                label = f"{s.get('name', '')} ({s.get('type', '')})"
                if s.get('gate_to'):
                    label += f" - gate to {s['gate_to']}"
                icon = note_icon(('port ' if s.get('port') else '') + s.get('type', '') + ' ' + s.get('name', ''))
                notes.append(_note(x, y, label, icon, int(grid_px * 0.42), q, r))
            elif cell.get('poi'):
                items = cell['poi'].get('items') or [{'name': n.strip()} for n in cell['poi']['name'].split(',')]
                label = ' / '.join(i['name'] for i in items)
                notes.append(_note(x, y, label, note_icon(items[0]['name']), int(grid_px * 0.32), q, r))

    title = profile.get('name', 'Hex Map')
    return {
        '_id': foundry_id(),
        'name': scene_name,
        'active': False,
        'navigation': True,
        'navName': '',
        'background': {'src': img_src, 'offsetX': 0, 'offsetY': 0, 'scaleX': 1, 'scaleY': 1,
                       'rotation': 0, 'tint': '#ffffff'},
        'width': img_w,
        'height': img_h,
        'padding': 0,
        'backgroundColor': '#1f2937',
        'grid': {'type': FOUNDRY_SQUARE if G.kind == 'square' else FOUNDRY_HEX_COLUMNS_ODD, 'size': int(grid_px), 'style': 'solidLines',
                 'thickness': 1, 'color': '#000000', 'alpha': 0.25, 'distance': distance, 'units': units},
        'tokenVision': False,
        'fog': {'exploration': False},
        'environment': {'globalLight': {'enabled': True}},
        'globalLight': True,
        'notes': notes,
        'drawings': [], 'tokens': [], 'lights': [], 'sounds': [], 'templates': [],
        'tiles': [], 'walls': [], 'regions': [],
        '_stats': {'coreVersion': LAYOUTS.get(layout, LAYOUTS['v12'])},
        'flags': {
            'core': {'legacyHex': False},
            'westmarches-hexmap': {
                'generator': 'West Marches Hex Map Generator', 'layout': layout,
                'row_offset': 1 if layout == 'v12' else 0,
                'setting': title, 'seed': map_data.get('seed'),
                'columns': map_data['width'], 'rows': map_data['height'],
            },
        },
    }


def _note(x, y, text, icon, icon_size, q, r):
    return {
        '_id': foundry_id(), 'entryId': None, 'pageId': None, 'x': x, 'y': y,
        'texture': {'src': icon, 'tint': '#ffffff'}, 'iconSize': max(24, icon_size),
        'text': text, 'fontFamily': 'Signika', 'fontSize': 24, 'textAnchor': 1,
        'textColor': '#ffffff', 'global': False,
        'flags': {'westmarches-hexmap': {'hex': [q, r]}},
    }


def export_scene(map_data, profile, out_dir, base_name, grid_px=100, distance=6, units='mi',
                 image_folder='hexmaps', fog=False, labels=True, pins='explored', scene_name=None,
                 layout='v12', coords=False, coords_format='qr'):
    """Write the PNG and scene JSON. Returns (png_path or None, json_path, image_src, warning)."""
    slug = slugify(base_name)
    # A unique image name per export: Foundry (and browsers) cache textures by path, and an
    # older image of a different size would be stretched over the new scene and misalign.
    from datetime import datetime
    png_name = f'{slug}-{datetime.now().strftime("%Y%m%d-%H%M%S")}.png'
    png_path = os.path.join(out_dir, png_name)
    json_path = os.path.join(out_dir, f'{slug}-foundry-scene.json')
    folder = image_folder.strip().strip('/').replace('\\', '/')
    img_src = f'{folder}/{png_name}' if folder else png_name
    warning = None
    try:
        img_w, img_h = render_png(map_data, profile, png_path, grid_px, fog=fog, labels=labels, layout=layout,
                                  coords=coords, coords_format=coords_format)
    except ImportError:
        _, img_w, img_h, _, _ = scene_geometry(map_data, grid_px, layout)
        png_path = None
        warning = ('Pillow is not installed, so no map image was written. Install it with '
                   '"pip install pillow" and export again, or the scene will have no background.')
    scene = build_scene(map_data, profile, img_src, img_w, img_h, grid_px, distance, units, pins,
                        scene_name or base_name, layout)
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(scene, f, indent=2, ensure_ascii=False)
    return png_path, json_path, img_src, warning


if __name__ == '__main__':   # simple command-line export of a saved map
    if len(sys.argv) < 3:
        print('usage: python foundry_export.py saved-map.json output-folder')
        sys.exit(1)
    import setting_data as sd
    with open(sys.argv[1], encoding='utf-8') as fh:
        data = json.load(fh)
    prof = sd.get_profile(data.get('setting', 'generic'), data.get('plane'))
    print(export_scene(data, prof, sys.argv[2], os.path.splitext(os.path.basename(sys.argv[1]))[0]))

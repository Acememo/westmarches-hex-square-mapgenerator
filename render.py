"""
Shared map renderer.

build_ops() turns map data into simple drawing operations (polygons, lines,
text). The Tk canvas in the app and the Pillow image used for the Foundry VTT
export both consume the same operations, so the exported scene looks like
the map on screen.
"""

import math
import random

import setting_data as sd
from map_generation import HexGrid, grid_geometry

FOG_COLOR = '#374151'
SELECT_COLOR = '#fbbf24'
HEIGHT_STOPS = [(0, '#3f8f4f'), (150, '#7fbf6a'), (500, '#d9d27e'), (1000, '#c9a063'),
                (1800, '#9c7b5b'), (2800, '#d6d3d1'), (4200, '#ffffff')]


# ----------------------------------------------------------------- colours
def hex_to_rgb(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def blend(c1, c2, t):
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    return rgb_to_hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def luminance(c):
    r, g, b = hex_to_rgb(c)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def contrast_glyph(fill):
    return blend(fill, '#000000', 0.55) if luminance(fill) > 0.5 else blend(fill, '#ffffff', 0.62)


def height_color(e, terrain_id):
    if terrain_id == 'OCEAN':
        return blend('#9cc3f0', '#13285e', min(1.0, -e / 2500))
    if terrain_id == 'LAKE':
        return '#5b9bea'
    for i in range(len(HEIGHT_STOPS) - 1):
        e0, c0 = HEIGHT_STOPS[i]
        e1, c1 = HEIGHT_STOPS[i + 1]
        if e <= e1:
            return blend(c0, c1, max(0.0, (e - e0) / (e1 - e0)))
    return HEIGHT_STOPS[-1][1]


# ------------------------------------------------------------ data helpers
UNKNOWN_TERRAIN = {'id': '?', 'name': 'Unknown', 'role': 'flat', 'color': '#9ca3af', 'sym': ['?'],
                   'subtypes': [], 'perilous': False, 'water': False}


def terrain_def(profile, tid):
    t = profile['terrains'].get(tid)
    if t is None:
        for p in (sd.get_profile('generic'),):
            if tid in p['terrains']:
                return p['terrains'][tid]
        return UNKNOWN_TERRAIN
    return t


def subtype_def(profile, cell):
    t = terrain_def(profile, cell.get('terrain'))
    name = cell.get('subtype')
    for s in t.get('subtypes', []):
        if s['name'] == name:
            return s
    return None


def cell_fill(profile, cell):
    t = terrain_def(profile, cell.get('terrain'))
    st = subtype_def(profile, cell)
    return (st and st.get('color')) or t['color']


def is_visible(map_data, cell, fog=None):
    if fog is None:
        fog = map_data.get('fog_of_war_enabled', True)
    return cell.get('explored') or not fog


def format_elev(e, units='m'):
    if units == 'ft':
        return f'{int(round(e * 3.28084)):,} ft'
    return f'{int(round(e)):,} m'


def settlement_symbol(s):
    if s.get('capital'):
        return '♛'
    if s.get('port'):
        return '⚓'
    return sd.symbol_for(s.get('type', ''), sd.SETTLEMENT_SYMBOLS, '⌂')


def _edge_mid(a, b, size, ox, oy, G=HexGrid):
    """Shared-edge midpoint between cells a and b, nudged deterministically."""
    ax, ay = G.center(a[0], a[1], size)
    bx, by = G.center(b[0], b[1], size)
    mx, my = (ax + bx) / 2 + ox, (ay + by) / 2 + oy
    key = tuple(sorted([tuple(a), tuple(b)]))
    jr = random.Random(key[0][0] * 92821 + key[0][1] * 68917 + key[1][0] * 43853 + key[1][1] * 19937)
    j = (jr.random() - 0.5) * 0.36 * size
    dx, dy = bx - ax, by - ay
    if G.SIDES == 4 and abs(dx) > 1e-9 and abs(dy) > 1e-9:
        j = 0.0   # a diagonal step on a square grid passes exactly through the shared corner
    ln = math.hypot(dx, dy) or 1
    return mx - dy / ln * j, my + dx / ln * j


def _edge_points(a, b, size, ox, oy, G=HexGrid):
    return [(x + ox, y + oy) for x, y in G.edge_points(a, b, size)]


GLYPH_LAYOUT = {
    1: [(0.0, 0.02)],
    2: [(-0.3, -0.08), (0.3, 0.14)],
    3: [(0.0, -0.33), (-0.32, 0.22), (0.32, 0.22)],
}


def _shade(map_data, q, r, size):
    """Hillshade factor in [-0.2, 0.2] (light from the north-west)."""
    grid = map_data['grid']
    W, H = map_data['width'], map_data['height']
    e = grid[r][q].get('elevation')
    if e is None:
        return 0.0
    G = grid_geometry(map_data)
    x0, y0 = G.center(q, r, 1)
    lx, ly = -0.7071, -0.7071
    tot, n = 0.0, 0
    for nq, nr in G.edge_neighbors(q, r):
        if 0 <= nq < W and 0 <= nr < H:
            ne = grid[nr][nq].get('elevation')
            if ne is None or grid[nr][nq].get('terrain') == 'VOID':
                continue
            x1, y1 = G.center(nq, nr, 1)
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            tot += (max(ne, 0) - max(e, 0)) * ((dx * lx + dy * ly) / ln)
            n += 1
    if not n:
        return 0.0
    return max(-0.2, min(0.2, -tot / n / 900.0))


COORD_FORMATS = {'qr': '12,7 (as in the app)', 'cr': '1308 (column, row from 01)'}


def coord_label(q, r, fmt='qr'):
    """A cell's coordinate as printed on the map."""
    if fmt == 'cr':
        return f'{q + 1:02d}{r + 1:02d}'
    return f'{q},{r}'


def build_ops(map_data, profile, size, ox, oy, opts=None):
    """Return a list of drawing operations for the whole map.

    opts: fog (bool|None), selected ((q,r)|None), grid, coords, shading,
          rivers, labels, height_view, units ('m'|'ft'), symbols
    coords: False, True / 'all' (every cell) or 'explored' (explored cells only);
    coords_format: 'qr' ("12,7", as in the app) or 'cr' ("1308": column and row from 01).
    """
    o = {'fog': None, 'selected': None, 'grid': True, 'coords': False, 'shading': True,
         'rivers': True, 'labels': True, 'height_view': False, 'units': 'm', 'symbols': True,
         'terrain_glyphs': True, 'poi_marks': True, 'coords_format': 'qr'}
    o.update(opts or {})
    fog = map_data.get('fog_of_war_enabled', True) if o['fog'] is None else o['fog']
    grid = map_data['grid']
    W, H = map_data['width'], map_data['height']
    seed = map_data.get('seed') or 0
    water_cfg = profile.get('water', {})
    river_color = water_cfg.get('river_color') or '#60a5fa'
    G = grid_geometry(map_data)

    polys, coast, rivers, glyphs, marks, labels, top = [], [], [], [], [], [], []

    for r in range(H):
        for q in range(W):
            cell = grid[r][q]
            if not cell or cell.get('terrain') == 'VOID':
                continue
            cx, cy = G.center(q, r, size)
            cx += ox
            cy += oy
            visible = is_visible(map_data, cell, fog)
            tid = cell.get('terrain')
            t = terrain_def(profile, tid)
            st = subtype_def(profile, cell)
            e = cell.get('elevation')

            if not visible:
                fill = FOG_COLOR
            elif o['height_view'] and e is not None:
                fill = height_color(e, tid)
            else:
                fill = cell_fill(profile, cell)
                jr = random.Random(q * 7919 + r * 104729 + seed)
                fill = blend(fill, '#ffffff' if jr.random() < 0.5 else '#000000', jr.random() * 0.05)
                if o['shading'] and e is not None:
                    if tid == 'OCEAN':
                        fill = blend(fill, '#081436', min(0.55, -e / 3000))
                    elif tid != 'LAKE':
                        s = _shade(map_data, q, r, size)
                        fill = blend(fill, '#ffffff' if s > 0 else '#000000', abs(s))
            outline = ''
            width = 0
            if o['grid']:
                outline = '#4b5563' if not visible else blend(fill, '#000000', 0.45)
                width = 1
            polys.append({'t': 'poly', 'pts': G.corners(cx, cy, size), 'fill': fill,
                          'outline': outline, 'width': width})

            if not visible:
                continue

            # Coastline along hex edges that meet the sea or a lake
            if tid not in ('OCEAN', 'LAKE') and not o['height_view']:
                for nq, nr in G.edge_neighbors(q, r):
                    if 0 <= nq < W and 0 <= nr < H and grid[nr][nq]['terrain'] in ('OCEAN', 'LAKE'):
                        coast.append({'t': 'line', 'pts': _edge_points((q, r), (nq, nr), size, ox, oy, G),
                                      'color': '#e2d9b8' if grid[nr][nq]['terrain'] == 'OCEAN' else '#cfe3c4',
                                      'width': max(1.5, size * 0.09), 'smooth': False})

            # Rivers
            rv = cell.get('river')
            if rv and o['rivers']:
                w = max(1.3, size * 0.055 * rv.get('strength', 1))
                out_pt = _edge_mid((q, r), tuple(rv['to']), size, ox, oy, G) if rv.get('to') else (cx, cy)
                sources = rv.get('from') or []
                if not sources:
                    rivers.append({'t': 'line', 'pts': [(cx, cy), out_pt], 'color': river_color,
                                   'width': w * 0.8, 'smooth': False})
                for d in sources:
                    in_pt = _edge_mid(tuple(d), (q, r), size, ox, oy, G)
                    rivers.append({'t': 'line', 'pts': [in_pt, (cx, cy), out_pt], 'color': river_color,
                                   'width': w, 'smooth': True})
                if cell.get('spring'):       # a hand-placed spring: a small pool where the river starts
                    rad = max(2.5, size * 0.16)
                    rivers.append({'t': 'poly', 'pts': [(cx + rad * math.cos(k * math.pi / 5),
                                                         cy + rad * math.sin(k * math.pi / 5)) for k in range(10)],
                                   'fill': river_color, 'outline': '#f8fafc', 'width': max(1, size * 0.04)})

            # Terrain glyphs, settlements, POIs
            if o['height_view']:
                if size >= 22 and e is not None:
                    val = format_elev(e, o['units']).replace(' m', '').replace(' ft', '')
                    marks.append({'t': 'text', 'x': cx, 'y': cy, 'text': val, 'px': max(8, int(size * 0.3)),
                                  'color': '#111827' if luminance(fill) > 0.5 else '#f9fafb', 'font': 'label'})
            elif o['symbols']:
                syms = (st and st.get('sym')) or t.get('sym') or ['·']
                gcol = (st and st.get('symcolor')) or contrast_glyph(fill)
                has_mark = cell.get('settlement') or (cell.get('poi') and o['poi_marks'])
                jr = random.Random(q * 31 + r * 977 + seed * 3)
                if not o['terrain_glyphs']:
                    pass
                elif has_mark:
                    glyphs.append({'t': 'text', 'x': cx - 0.5 * size, 'y': cy + 0.3 * size,
                                   'text': syms[0], 'px': max(7, int(size * 0.3)), 'color': gcol,
                                   'font': 'symbol'})
                else:
                    count = min(3, len(syms)) if size >= 18 else 1
                    layout = GLYPH_LAYOUT[count]
                    px = int(size * (0.5 if count == 1 else 0.36))
                    for i, (dx, dy) in enumerate(layout):
                        glyphs.append({'t': 'text', 'x': cx + (dx + (jr.random() - 0.5) * 0.08) * size,
                                       'y': cy + (dy + (jr.random() - 0.5) * 0.08) * size,
                                       'text': syms[i % len(syms)], 'px': max(7, px), 'color': gcol,
                                       'font': 'symbol'})

                if cell.get('settlement'):
                    s = cell['settlement']
                    sym = settlement_symbol(s)
                    col = '#fde68a' if s.get('capital') else '#ffffff'
                    marks.append({'t': 'text', 'x': cx, 'y': cy - 0.04 * size, 'text': sym,
                                  'px': max(9, int(size * 0.62)), 'color': col, 'shadow': '#111827',
                                  'font': 'symbol'})
                    if o['labels'] and size >= 16:
                        labels.append({'t': 'text', 'x': cx, 'y': cy + 0.6 * size, 'text': s.get('name', ''),
                                       'px': max(8, int(size * 0.3)), 'color': '#ffffff', 'shadow': '#111827',
                                       'font': 'label', 'bold': True})
                elif cell.get('poi') and o['poi_marks']:
                    p = cell['poi']
                    sym = p.get('symbol') or '★'
                    landmark = any(i.get('kind') == 'landmark' for i in p.get('items', []))
                    marks.append({'t': 'text', 'x': cx + 0.06 * size, 'y': cy - 0.02 * size, 'text': sym,
                                  'px': max(8, int(size * 0.5)),
                                  'color': '#fde68a' if landmark else '#ffffff', 'shadow': '#111827',
                                  'font': 'symbol'})
                    if p.get('type') == 'multiple':
                        marks.append({'t': 'text', 'x': cx + 0.42 * size, 'y': cy - 0.36 * size, 'text': '+',
                                      'px': max(7, int(size * 0.34)), 'color': '#ffffff', 'shadow': '#111827',
                                      'font': 'label', 'bold': True})

            if o['coords'] and (o['coords'] != 'explored' or cell.get('explored')):
                top.append({'t': 'text', 'x': cx, 'y': cy - 0.66 * size,
                            'text': coord_label(q, r, o['coords_format']),
                            'px': max(7, int(size * 0.24)), 'color': '#e5e7eb', 'shadow': '#111827',
                            'font': 'label'})

    sel = []
    if o['selected']:
        q, r = o['selected']
        if 0 <= q < W and 0 <= r < H:
            cx, cy = G.center(q, r, size)
            sel.append({'t': 'poly', 'pts': G.corners(cx + ox, cy + oy, size), 'fill': '',
                        'outline': SELECT_COLOR, 'width': 3})
    return polys + coast + rivers + glyphs + marks + labels + top + sel


def canvas_extent(map_data, size, margin):
    W, H = map_data['width'], map_data['height']
    x0, y0, x1, y1 = grid_geometry(map_data).bounds(W, H, size)
    return x1 - x0 + 2 * margin, y1 - y0 + 2 * margin

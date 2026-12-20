"""
TaleSpire export.

TaleSpire boards are built from 3D tiles and props, and builds are shared as
"slabs": a base64 string you paste straight into TaleSpire (Ctrl+V). This
module turns a hex map into slabs of real terrain:

  * every hex becomes a hex-shaped patch of 1x1 ground tiles (grass, snow,
    sand, stone, mud, cracked dirt, jungle) standing at the hex's height;
  * cliffs between hexes are filled so there are no holes to see through;
  * rivers are cut as channels, sea and lake beds sit below the shore;
  * trees, rocks, cacti and dead wood are scattered by terrain.

Fog of war: TaleSpire's line-of-sight vision (Vision Limits) and its
volumetric fog-of-war design work on 1x1x1 cells and on the actual geometry.
Because the export is real terrain aligned to whole tiles, hills, cliffs and
forests block sight the way they should. For revealing the map as players
explore, the export can also write one small slab per hex (and a base slab of
the explored hexes only). All slabs share the same corner anchor, so a hex
pasted later drops exactly into place.

Slab format v2 (Bouncyrock's published spec): gzip of
  u32 magic 0xD1CEFACE, u16 version 2, u16 layout count, u16 creature count (0)
  layouts: 16-byte asset UUID (.NET Guid byte order), u16 count, u16 reserved
  assets:  u64 per instance, x/y/z (y = up) in 1/100 tile, 18 bits each,
           then 5 bits of rotation in 15 degree steps
  u16 0
all little-endian, base64 encoded, at most 30720 bytes after decoding.
"""

import base64
import gzip
import math
import os
import random
import struct
import uuid as uuidlib

from map_generation import SQRT3, grid_geometry

SLAB_LIMIT = 30720                 # bytes of gzip data TaleSpire accepts in one paste
MAGIC = 0xD1CEFACE
LEVEL = 0.5                        # ground tiles are half a tile thick

# Built-in TaleSpire assets (Bouncyrock asset IDs). Ground tiles are 1x1 and 0.5 tall.
TILES = {
    'grass': 'ad6c985c-8d8b-44f2-abd5-edc9de568d30',
    'snow': '9b13871f-e338-4525-b9be-37f8870509e8',
    'sand': '3723541f-4c2d-46df-9ed4-5dbafff1146f',
    'stone': 'ce6a2235-664f-43e8-a744-d5743623701d',
    'stone2': 'ea5589dc-507a-4e0d-bf48-b097c8318a38',
    'mud': '503f0799-b652-4d81-b202-d4473caecee4',
    'dirt': '853c67c9-178e-49b2-9b76-f7f80c0060a3',      # cracked dirt
    'jungle': 'bdf12fe7-8fa6-4474-878e-7e5847a34407',
    'jungle2': 'dc860f1a-ebeb-491d-a75d-8b87ce51a808',
}
PROPS = {
    'tree': ['28b95682-24d4-48c1-ae40-c5f02404c9b1'],
    'pine': ['e5a66bdc-37cc-4317-b4c6-a1b88c3392e9', '4b4ffc04-4534-4924-84d4-9f3b9e438d81',
             'ee63836f-b03a-428b-8fb9-9848595124a4'],
    'jungle_tree': ['6a7b1080-8aa4-4725-a2c7-8c3612f14d81', 'f73916c8-23b7-4bc7-bd19-869bc701de01',
                    'c0a9dd10-96b7-46fe-8ff3-9d46184f106f'],
    'dead_tree': ['afc09e2f-3673-4f91-b8b1-5b9df1537da6', 'ecac8c32-c044-4e97-8d8f-157a83968956',
                  '431d6291-4b36-4c52-89da-db337a0c6073'],
    'cactus': ['58c490aa-ccd3-4008-87f3-13935b8a4f1c', 'a40f8e11-9143-45b6-b81d-2d78b81b917d'],
    'boulder': ['451e9727-bc73-462c-8c46-512687e6e170'],
    'boulder_snow': ['7c29ce52-5f82-4889-9579-3d6bd6c280a5'],
    'rock': ['c4bb44f6-ecff-444d-a196-49eaa76f4aa7', '3f5088fa-09eb-403c-a395-a131406f046f',
             '899deb17-89db-4c21-96a5-3bc2ba603d68'],
    'desert_rock': ['31a706bc-f39a-427b-b66d-80f7d52e80e2'],
    'dead_bush': ['c3aa7f07-217c-4f99-81c6-6137637692c7', '5b6166d1-98c7-46d3-83e6-040ad6231621'],
    'moss_rock': ['2e255c74-6c6a-463d-a2a2-d8d97c327bfe'],
    'mushroom': ['0424e451-fd2b-428f-8daf-f01d3ccb2d35', '3dab9ecb-f25d-43ed-aec1-719d3e5a8928'],
    'bones': ['5d773e2c-ca2f-4c44-88d0-f9b4a7afaf5a', '587da238-dda5-4fa1-b816-b41ac4dfe098'],
    'pebbles': ['6ba81f8e-9a9c-4745-990f-2cb27bb29cfc'],
}
ANCHOR = PROPS['pebbles'][0]       # small marker at the shared corner of every slab


# ------------------------------------------------------------------ encoding
def _uuid_bytes(text):
    return uuidlib.UUID(text).bytes_le          # .NET Guid byte order


def encode_slab(assets):
    """assets: list of (uuid, x, y, z, rot) with x/y/z in tiles (y up), rot 0-23.
    Returns (slab string, compressed byte length)."""
    by_kind = {}
    for a, x, y, z, rot in assets:
        sx, sy, sz = int(round(x * 100)), int(round(y * 100)), int(round(z * 100))
        if min(sx, sy, sz) < 0 or max(sx, sy, sz) >= (1 << 18):
            raise ValueError('asset position out of range for a slab')
        packed = (sx & 0x3FFFF) | ((sy & 0x3FFFF) << 18) | ((sz & 0x3FFFF) << 36) | ((int(rot) % 24) << 54)
        by_kind.setdefault(a, []).append(packed)
    layouts, data = [], []
    for a, items in by_kind.items():
        items.sort()
        for i in range(0, len(items), 65535):
            chunk = items[i:i + 65535]
            layouts.append(_uuid_bytes(a) + struct.pack('<HH', len(chunk), 0))
            data.append(struct.pack('<%dQ' % len(chunk), *chunk))
    raw = struct.pack('<IHHH', MAGIC, 2, len(layouts), 0) + b''.join(layouts) + b''.join(data) + b'\x00\x00'
    comp = gzip.compress(raw, compresslevel=9, mtime=0)
    return '```' + base64.b64encode(comp).decode('ascii') + '```', len(comp)


def decode_slab(text):
    """Decode a slab string back to [(uuid, x, y, z, rot)] (used for checking)."""
    raw = gzip.decompress(base64.b64decode(text.strip().strip('`')))
    magic, version, n_layouts, n_creatures = struct.unpack_from('<IHHH', raw, 0)
    assert magic == MAGIC and version == 2 and n_creatures == 0
    off = 10
    layouts = []
    for _ in range(n_layouts):
        g = str(uuidlib.UUID(bytes_le=raw[off:off + 16]))
        count, _res = struct.unpack_from('<HH', raw, off + 16)
        layouts.append((g, count))
        off += 20
    out = []
    for g, count in layouts:
        for v in struct.unpack_from('<%dQ' % count, raw, off):
            out.append((g, (v & 0x3FFFF) / 100, ((v >> 18) & 0x3FFFF) / 100, ((v >> 36) & 0x3FFFF) / 100,
                        (v >> 54) & 0x1F))
        off += 8 * count
    return out


# ------------------------------------------------------------- terrain model
def tile_kind(profile, cell):
    """Which ground tile a hex uses."""
    t = profile['terrains'].get(cell.get('terrain'), {})
    role = t.get('role', 'flat')
    sub = (cell.get('subtype') or '').lower()
    temp = cell.get('temperature', 12)
    e = cell.get('elevation') or 0
    if cell.get('terrain') == 'OCEAN':
        return 'sand' if cell.get('land_dist', 9) <= 1 else 'mud'
    if cell.get('terrain') == 'LAKE':
        return 'mud'
    if 'jungle' in sub or 'mangrove' in sub:
        return 'jungle'
    if 'snow' in sub or 'glacier' in sub or 'ice' in sub or role == 'cold' or temp <= -4:
        return 'snow'
    if any(k in sub for k in ('beach', 'sandy', 'dune', 'salt flat', 'ash dune')):
        return 'sand'
    if role == 'mountain':
        return 'snow' if (e >= 2800 or temp <= -2) else 'stone'
    if role == 'dry':
        return 'dirt' if any(k in sub for k in ('badland', 'mesa', 'canyon', 'scrub', 'cracked', 'rock')) else 'sand'
    if role == 'wetland':
        return 'mud'
    if role == 'hill':
        return 'dirt' if ('rocky' in sub or 'badland' in sub or temp >= 26) else 'grass'
    if t.get('perilous'):
        return 'dirt' if role in ('flat', 'dry') else 'stone' if role in ('mountain', 'hill') else 'mud'
    if role == 'chaos':
        return 'stone'
    return 'grass'


def prop_choices(profile, cell):
    """(probability per tile, [prop groups]) for a hex."""
    t = profile['terrains'].get(cell.get('terrain'), {})
    role = t.get('role', 'flat')
    sub = (cell.get('subtype') or '').lower()
    temp = cell.get('temperature', 12)
    if cell.get('terrain') in ('OCEAN', 'LAKE', 'VOID'):
        return 0.0, []
    peril = t.get('perilous')
    if role == 'forest':
        if peril or 'dead' in sub or 'blight' in sub:
            return 0.3, ['dead_tree', 'dead_tree', 'mushroom']
        if 'jungle' in sub or 'mangrove' in sub or temp >= 23:
            return 0.45, ['jungle_tree', 'jungle_tree', 'mushroom']
        if 'pine' in sub or 'taiga' in sub or temp <= 6:
            return 0.4, ['pine']
        return 0.38, ['tree', 'tree', 'pine', 'mushroom']
    if role == 'mountain':
        return 0.12, ['boulder_snow' if temp <= 0 else 'boulder', 'rock']
    if role == 'hill':
        return 0.08, ['rock', 'boulder', 'tree' if 'wooded' in sub else 'rock']
    if role == 'dry':
        return 0.06, ['cactus', 'desert_rock', 'dead_bush', 'bones' if peril else 'dead_bush']
    if role == 'wetland':
        return 0.1, ['moss_rock', 'mushroom', 'dead_tree']
    if role == 'cold':
        return 0.04, ['boulder_snow', 'pine']
    if peril:
        return 0.06, ['bones', 'dead_bush', 'dead_tree']
    if 'savanna' in sub:
        return 0.05, ['tree', 'dead_bush']
    return 0.025, ['dead_bush' if temp >= 22 else 'rock', 'pebbles']


class TaleSpireModel:
    """Tiles and props for the whole map, grouped by hex."""

    def __init__(self, map_data, profile, tiles_per_hex=6, max_height=12.0, smooth=True,
                 props='normal', rivers=True, seed=None):
        self.md = map_data
        self.profile = profile
        self.G = grid_geometry(map_data)
        self.T = max(3, int(tiles_per_hex))                 # cell width (hex across flats / square side) in tiles
        self.s = self.T / SQRT3                              # shared cell `size` in tiles
        self.max_height = max(2.0, float(max_height))
        self.smooth = smooth
        self.density = {'none': 0.0, 'light': 0.5, 'normal': 1.0, 'dense': 1.7}.get(props, 1.0)
        self.rivers = rivers
        self.rng = random.Random(seed if seed is not None else (map_data.get('seed') or 1))
        self.sea_level = 2                                  # levels above the slab floor
        self._levels()
        self._build()

    # heights -------------------------------------------------------------
    def _levels(self):
        g = self.md['grid']
        land = [c.get('elevation') or 0 for row in g for c in row
                if c and c.get('terrain') not in ('OCEAN', 'VOID')]
        top = max(land) if land else 1.0
        self.m_per_level = max(1.0, top) / (self.max_height / LEVEL)
        self.hex_level = {}
        for r, row in enumerate(g):
            for q, c in enumerate(row):
                if not c or c.get('terrain') == 'VOID':
                    continue
                e = c.get('elevation') or 0
                if c.get('terrain') == 'OCEAN':
                    lvl = 1 if c.get('land_dist', 9) <= 1 else 0
                else:
                    lvl = self.sea_level + 1 + int(round(max(0.0, e) / self.m_per_level))
                self.hex_level[(q, r)] = lvl

    def _water(self, key):
        c = self.md['grid'][key[1]][key[0]]
        return c.get('terrain') in ('OCEAN', 'LAKE')

    # geometry ------------------------------------------------------------
    def hex_center(self, q, r):
        x, y = self.G.center(q, r, self.s)
        x0, y0 = self.G.bounds(1, 1, self.s)[:2]
        return x - x0, y - y0

    def pixel_to_hex(self, x, y):
        if self.G.kind == 'square':
            return int(x // self.T), int(y // self.T)
        x -= self.s
        y -= self.T / 2.0
        qf = (2.0 / 3.0) * x / self.s
        zf = (-x / 3.0 + SQRT3 / 3.0 * y) / self.s
        yf = -qf - zf
        rq, rz, ry = round(qf), round(zf), round(yf)
        dq, dz, dy = abs(rq - qf), abs(rz - zf), abs(ry - yf)
        if dq > dz and dq > dy:
            rq = -rz - ry
        elif dz > dy:
            rz = -rq - ry
        q = int(rq)
        row = int(rz + (q - (q & 1)) // 2)
        return q, row

    def _build(self):
        md = self.md
        W, H = md['width'], md['height']
        g = md['grid']
        x0, y0, x1, y1 = self.G.bounds(W, H, self.s)
        self.width_tiles = int(math.ceil(x1 - x0 - 1e-9))
        self.height_tiles = int(math.ceil(y1 - y0 - 1e-9))
        owner = {}
        for i in range(self.width_tiles):
            for j in range(self.height_tiles):
                q, r = self.pixel_to_hex(i + 0.5, j + 0.5)
                if 0 <= q < W and 0 <= r < H and (q, r) in self.hex_level:
                    owner[(i, j)] = (q, r)
        self.owner = owner

        # tile surface levels
        level = {}
        for (i, j), key in owner.items():
            base = self.hex_level[key]
            if self.smooth and not self._water(key):
                x, y = i + 0.5, j + 0.5
                tot_w, tot = 0.0, 0.0
                for nk in [key] + self.G.neighbors(*key):
                    if nk not in self.hex_level or self._water(nk):
                        continue
                    cx, cy = self.hex_center(*nk)
                    d = max(0.35, math.hypot(x - cx, y - cy)) / self.s
                    w = 1.0 / d ** 6
                    tot_w += w
                    tot += w * self.hex_level[nk]
                lvl = int(round(tot / tot_w)) if tot_w else base
                level[(i, j)] = max(self.sea_level + 1, lvl)
            else:
                level[(i, j)] = base
        # lake beds sit one level under the hex's water surface
        for (i, j), key in owner.items():
            if g[key[1]][key[0]].get('terrain') == 'LAKE':
                level[(i, j)] = max(0, self.hex_level[key] - 1)

        # river channels: one level down along the river's path through the hex
        self.river_tiles = set()
        if self.rivers:
            for (i, j), key in owner.items():
                rv = g[key[1]][key[0]].get('river')
                if not rv:
                    continue
                cx, cy = self.hex_center(*key)
                ends = []
                if rv.get('to'):
                    tx, ty = self.hex_center(*rv['to'])
                    ends.append(((cx + tx) / 2, (cy + ty) / 2))
                for d in rv.get('from') or []:
                    dx, dy = self.hex_center(*d)
                    ends.append(((cx + dx) / 2, (cy + dy) / 2))
                px, py = i + 0.5, j + 0.5
                width = 0.55 + 0.25 * min(3, rv.get('strength', 1))
                for ex, ey in ends:
                    if _dist_to_segment(px, py, cx, cy, ex, ey) <= width:
                        self.river_tiles.add((i, j))
                        level[(i, j)] = max(self.sea_level, level[(i, j)] - 1)
                        break
        self.level = level

        # tiles (with fill down to the lowest neighbour) and props, grouped by hex
        self.by_hex = {}
        for (i, j), key in owner.items():
            cell = g[key[1]][key[0]]
            kind = 'mud' if (i, j) in self.river_tiles else tile_kind(self.profile, cell)
            top = level[(i, j)]
            lows = [level.get(n, 0) for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1))]
            bottom = min([top] + [lv + 1 for lv in lows])
            bottom = max(0, min(bottom, top))
            z = self.height_tiles - 1 - j               # north stays at the top (+Z)
            out = self.by_hex.setdefault(key, [])
            for lv in range(bottom, top + 1):
                k = kind if lv == top else ('stone' if top - lv >= 2 and kind not in ('sand', 'mud') else kind)
                if k == 'jungle' and (i + j) % 2:
                    k = 'jungle2'
                if k == 'stone' and (i * 7 + j * 3) % 5 == 0:
                    k = 'stone2'
                out.append((TILES[k], float(i), lv * LEVEL, float(z), 0))
            # props on the surface
            if (i, j) in self.river_tiles or self.density <= 0:
                continue
            p, groups = prop_choices(self.profile, cell)
            if groups and self.rng.random() < p * self.density:
                grp = self.rng.choice(groups)
                a = self.rng.choice(PROPS[grp])
                out.append((a, i + 0.5 + self.rng.uniform(-0.25, 0.25), (top + 1) * LEVEL,
                            z + 0.5 + self.rng.uniform(-0.25, 0.25), self.rng.randrange(24)))

    # slabs ----------------------------------------------------------------
    def _with_anchor(self, assets):
        return [(ANCHOR, 0.0, 0.0, 0.0, 0)] + assets

    def slab_for(self, keys, anchor=True):
        assets = [a for k in keys for a in self.by_hex.get(k, [])]
        return encode_slab(self._with_anchor(assets) if anchor else assets)

    def chunks(self, keys, limit=SLAB_LIMIT):
        """Split a set of hexes into spatially compact slabs that each fit TaleSpire's limit."""
        keys = sorted(keys)
        if not keys:
            return []
        text, size = self.slab_for(keys)
        if size <= limit:
            return [(keys, text, size)]
        qs = [k[0] for k in keys]
        rs = [k[1] for k in keys]
        if (max(qs) - min(qs)) * 1.5 >= (max(rs) - min(rs)):
            mid = sorted(qs)[len(qs) // 2]
            mid += mid % 2               # split between column pairs
            a = [k for k in keys if k[0] < mid]
            b = [k for k in keys if k[0] >= mid]
        else:
            mid = sorted(rs)[len(rs) // 2]
            a = [k for k in keys if k[1] < mid]
            b = [k for k in keys if k[1] >= mid]
        if not a or not b:
            half = len(keys) // 2
            a, b = keys[:half], keys[half:]
        parts = self.chunks(a, limit) + self.chunks(b, limit)
        # merge neighbouring pieces back together while they still fit: fewer pastes
        merged = [parts[0]]
        for part in parts[1:]:
            both = merged[-1][0] + part[0]
            text2, size2 = self.slab_for(both)
            if size2 <= limit:
                merged[-1] = (sorted(both), text2, size2)
            else:
                merged.append(part)
        return merged

    def tile_position(self, key):
        cx, cy = self.hex_center(*key)
        return int(cx), int(self.height_tiles - 1 - cy)

    def count(self, keys=None):
        keys = self.by_hex.keys() if keys is None else keys
        return sum(len(self.by_hex.get(k, [])) for k in keys)


def _dist_to_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    ln = dx * dx + dy * dy
    t = 0.0 if ln == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / ln))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


# -------------------------------------------------------------------- export
def export(map_data, profile, out_dir, base_name, tiles_per_hex=6, max_height=12, smooth=True,
           props='normal', rivers=True, scope='all', reveal_kit=False):
    """Write the TaleSpire files. scope: 'all' or 'explored'.
    Returns dict(paths, main_slabs, model)."""
    import foundry_export
    slug = foundry_export.slugify(base_name)
    model = TaleSpireModel(map_data, profile, tiles_per_hex, max_height, smooth, props, rivers)
    g = map_data['grid']
    all_keys = list(model.by_hex.keys())
    explored = [k for k in all_keys if g[k[1]][k[0]].get('explored')]
    main_keys = explored if scope == 'explored' else all_keys
    main = model.chunks(main_keys)

    title = profile.get('name', 'Hex map')
    cn = model.G.cell_name           # 'hex' or 'square'
    cns = cn + ('es' if cn == 'hex' else 's')
    header = [
        f"TaleSpire slabs for: {base_name} ({title})",
        f"Map: {map_data['width']} x {map_data['height']} {cns}, {model.T} tiles per {cn} "
        f"({model.T * 5} ft), {model.width_tiles} x {model.height_tiles} tiles, tallest ground "
        f"{model.max_height:g} tiles above sea level.",
        "",
        "HOW TO PASTE",
        "1. In TaleSpire, open a board in build mode (GM).",
        "2. Copy one slab below: everything from the first ``` to the last ```, on one line.",
        "3. Press Ctrl+V in TaleSpire and click to place it.",
        "4. Every slab has a small pebble marker at the map's south-west corner. When a map is in several",
        "   pieces, place each piece so its pebble lands on the first piece's pebble and they join up.",
        "",
        "FOG OF WAR AND VISION",
        "- The map is built from real tiles at their heights, aligned to TaleSpire's 1x1x1 grid, so",
        "  creature line of sight (Vision Limits) and fog of war are blocked by hills, cliffs and trees.",
        f"- To reveal the map as the party explores, paste the base slab of explored {cns}, then paste",
        f"  each newly discovered {cn} from the reveal file (it lines up through the shared pebble). Or",
        "  paste everything and cover unexplored areas with hide volumes in GM mode.",
        "- Sea: set the board's water level to just over the sand/mud of the sea floor",
        f"  (about {model.sea_level * LEVEL + 0.5:g} tiles above the base). Lake beds are dug one step below",
        "  their shore; TaleSpire has a single water level per board, so lakes above sea level show",
        "  as hollows.",
        "",
    ]
    lines = list(header)
    lines.append(f"MAP ({f'explored {cns} only' if scope == 'explored' else f'all {cns}'}): "
                 f"{len(main)} slab{'s' if len(main) != 1 else ''}")
    lines.append("")
    for n, (keys, text, size) in enumerate(main, 1):
        qs = [k[0] for k in keys]
        rs = [k[1] for k in keys]
        lines.append(f"--- Piece {n} of {len(main)}: {cn} columns {min(qs)}-{max(qs)}, rows {min(rs)}-{max(rs)}, "
                     f"{model.count(keys)} assets, {size / SLAB_LIMIT:.0%} of the slab limit")
        lines.append(text)
        lines.append("")

    main_path = os.path.join(out_dir, f'{slug}-talespire.txt')
    with open(main_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    paths = [main_path]

    # settlement / POI key with tile positions
    key_lines = [f"Places on {base_name}: TaleSpire tile position (x east, z north) from the pebble marker", ""]
    for r in range(map_data['height']):
        for q in range(map_data['width']):
            c = g[r][q]
            if not c or (q, r) not in model.by_hex:
                continue
            tx, tz = model.tile_position((q, r))
            if c.get('settlement'):
                s = c['settlement']
                key_lines.append(f"x {tx:4d}  z {tz:4d}  {cn} {q},{r}  {s.get('name')} ({s.get('type')})"
                                 + (f" - gate to {s['gate_to']}" if s.get('gate_to') else ''))
            elif c.get('poi'):
                key_lines.append(f"x {tx:4d}  z {tz:4d}  {cn} {q},{r}  {c['poi'].get('name')}")
    key_path = os.path.join(out_dir, f'{slug}-talespire-places.txt')
    with open(key_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(key_lines))
    paths.append(key_path)

    if reveal_kit:
        rl = [f"Reveal kit for {base_name}: one slab per {cn}. Paste a {cn} when the party discovers it,",
              "lining its pebble up with the pebble of the map already on the board.", ""]
        base = model.chunks(explored) if explored else []
        rl.append(f"BASE: explored {cns} ({len(explored)}), {len(base)} slab{'s' if len(base) != 1 else ''}")
        for n, (keys, text, size) in enumerate(base, 1):
            rl.append(f"--- Base piece {n} of {len(base)}")
            rl.append(text)
            rl.append("")
        rl.append(cns.upper())
        for r in range(map_data['height']):
            for q in range(map_data['width']):
                if (q, r) not in model.by_hex:
                    continue
                c = g[r][q]
                label = ''
                if c.get('settlement'):
                    label = f" - {c['settlement'].get('name')}"
                elif c.get('poi'):
                    label = f" - {c['poi'].get('name')}"
                text, size = model.slab_for([(q, r)])
                rl.append(f"--- {cn.title()} {q},{r}: {c.get('subtype') or c.get('terrain')}{label}")
                rl.append(text)
                rl.append("")
        reveal_path = os.path.join(out_dir, f'{slug}-talespire-reveal.txt')
        with open(reveal_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(rl))
        paths.append(reveal_path)
    return {'paths': paths, 'main': main, 'model': model}

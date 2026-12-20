"""
Map generation for the West Marches Hex Map Generator.

Pipeline:
  1. Land terrain clusters (only the terrains the user selected), with the
     perilous/grimdark frontier on the far side from the start.
  2. Height data: every hex gets an elevation in metres. Elevation follows
     the terrain (mountains high, swamps low) plus fractal noise.
  3. Water that obeys the heights:
       * Ocean fills edge-connected land that sits below sea level.
       * Lakes form in real depressions; the surface is the basin's spill
         level, so a lake is never higher than the land around it.
       * Rivers follow the drainage network downhill from high, wet ground
         to a lake, the sea or the map edge and never run uphill.
  4. Climate, settlements (which like rivers and coasts), terrain subtypes
     and points of interest, all named in the selected setting's style.
"""

import copy
import heapq
import math
import random
from collections import Counter, deque
from typing import Dict, List, Optional, Tuple

import setting_data as sd

SQRT3 = math.sqrt(3)
RIVER_EPS = 0.01          # metres added per hex when draining flats
LAKE_MIN_DEPTH = 18.0     # a basin must be at least this deep to hold a lake
LAKE_MAX_FRACTION = 0.07  # lakes may cover at most this share of the land
RIVER_FRACTION = 0.08     # roughly this share of land hexes carries a river
PAINT_LAKE_DIG = 4.0      # a painted lake is at least this deep below its spill point
SCULPT_LAKE_MIN_DEPTH = 5.0   # a sculpted basin this deep fills with water
# Temperature shift (deg C) for the Climate option; it drives subtypes such as sea ice,
# taiga, jungle, mangroves and savanna.
CLIMATE_SHIFT = {'cold': -12.0, 'temperate': 0.0, 'warm': 8.0, 'tropical': 15.0}
# Terrain height options (Map Setup > Terrain Height). min/max are metres (None = automatic);
# ruggedness, feature (landform size) and canyons run 0-100.
HEIGHT_DEFAULTS = {'min': None, 'max': None, 'ruggedness': 50, 'feature': 50, 'canyons': 20}


class HexGrid:
    """Flat-topped hexes in an "odd-q" layout (odd columns shifted down).

    This is the layout Foundry VTT calls "Hexagonal Columns - Odd", so the
    exported scene lines up with Foundry's own grid.
    """

    EVEN_DIRS = [(1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (0, 1)]
    ODD_DIRS = [(1, 1), (1, 0), (0, -1), (-1, 0), (-1, 1), (0, 1)]

    kind = 'hex'
    cell_name = 'hex'
    SIDES = 6            # polygon corners
    A0 = 0.0             # angle of corner 0 (radians, y down)
    RF = 1.0             # corner radius as a multiple of `size`

    @staticmethod
    def center(q: int, r: int, size: float) -> Tuple[float, float]:
        return 1.5 * size * q, SQRT3 * size * (r + 0.5 * (q & 1))

    # Backwards-compatible name used by older code
    axial_to_pixel = center

    @staticmethod
    def corners(x: float, y: float, size: float) -> List[Tuple[float, float]]:
        return [(x + size * math.cos(math.pi / 3 * i), y + size * math.sin(math.pi / 3 * i))
                for i in range(6)]

    get_hex_corners = corners

    @staticmethod
    def neighbors(q: int, r: int) -> List[Tuple[int, int]]:
        dirs = HexGrid.ODD_DIRS if q & 1 else HexGrid.EVEN_DIRS
        return [(q + dq, r + dr) for dq, dr in dirs]

    get_neighbors = neighbors

    @staticmethod
    def to_cube(q: int, r: int) -> Tuple[int, int, int]:
        x = q
        z = r - (q - (q & 1)) // 2
        return x, -x - z, z

    @staticmethod
    def distance(a: Tuple[int, int], b: Tuple[int, int]) -> int:
        ax, ay, az = HexGrid.to_cube(*a)
        bx, by, bz = HexGrid.to_cube(*b)
        return max(abs(ax - bx), abs(ay - by), abs(az - bz))

    @classmethod
    def compass(cls, a: Tuple[int, int], b: Tuple[int, int]) -> str:
        ax, ay = cls.center(a[0], a[1], 1)
        bx, by = cls.center(b[0], b[1], 1)
        ang = math.degrees(math.atan2(-(by - ay), bx - ax)) % 360
        names = ['E', 'NE', 'N', 'NW', 'W', 'SW', 'S', 'SE']
        return names[int(((ang + 22.5) % 360) // 45)]

    @staticmethod
    def edge_neighbors(q: int, r: int) -> List[Tuple[int, int]]:
        """Neighbours that share a whole edge (all six for hexes)."""
        return HexGrid.neighbors(q, r)

    @staticmethod
    def bounds(W: int, H: int, size: float) -> Tuple[float, float, float, float]:
        """(min_x, min_y, max_x, max_y) of all cell polygons, cell (0,0) centred on the origin."""
        return (-size, -SQRT3 / 2 * size, 1.5 * size * (W - 1) + size, SQRT3 * size * H)

    @staticmethod
    def cell_at(px: float, py: float, size: float, W: int, H: int):
        """The cell containing point (px, py), or None (cell (0,0) centred on the origin)."""
        q0 = int(round(px / (1.5 * size)))
        best, best_d = None, None
        for q in (q0 - 1, q0, q0 + 1):
            if not 0 <= q < W:
                continue
            r0 = int(round(py / (SQRT3 * size) - 0.5 * (q & 1)))
            for r in (r0 - 1, r0, r0 + 1):
                if not 0 <= r < H:
                    continue
                cx, cy = HexGrid.center(q, r, size)
                d = math.hypot(px - cx, py - cy)
                if best_d is None or d < best_d:
                    best, best_d = (q, r), d
        return best if best is not None and best_d <= size else None

    @classmethod
    def edge_points(cls, a, b, size: float) -> List[Tuple[float, float]]:
        """The two corners of the edge of cell a that faces edge-neighbour b."""
        ax, ay = cls.center(a[0], a[1], size)
        bx, by = cls.center(b[0], b[1], size)
        ang = math.atan2(by - ay, bx - ax)
        half = math.pi / cls.SIDES
        R = size * cls.RF
        return [(ax + R * math.cos(ang + s * half), ay + R * math.sin(ang + s * half)) for s in (-1, 1)]

    @classmethod
    def unit_corners(cls) -> List[Tuple[float, float]]:
        return cls.corners(0.0, 0.0, 1.0)

    @classmethod
    def edge_index(cls, dx: float, dy: float) -> int:
        """Index i of the edge (corner i to corner i+1) facing direction (dx, dy)."""
        step = 2 * math.pi / cls.SIDES
        ang = math.atan2(dy, dx) - cls.A0 - step / 2
        return int(round(ang / step)) % cls.SIDES

    @classmethod
    def edge_normal(cls, i: int) -> float:
        step = 2 * math.pi / cls.SIDES
        return cls.A0 + step / 2 + step * i

    @staticmethod
    def area_factor() -> float:
        """Cell area as a multiple of (cell width across flats) squared."""
        return SQRT3 / 2


class SquareGrid(HexGrid):
    """Square cells. `size` is shared with hexes: a square is as wide as a
    hex is across its flats (sqrt(3) * size), so both grids look alike in scale.

    Terrain, rivers and distances use all eight neighbours (diagonal steps count
    as one move, like the D&D 5e grid rule); borders, coasts and cliff walls use
    the four edge neighbours.
    """

    DIRS8 = [(1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1)]
    DIRS4 = [(1, 0), (0, -1), (-1, 0), (0, 1)]

    kind = 'square'
    cell_name = 'square'
    SIDES = 4
    A0 = math.pi / 4
    RF = SQRT3 / 2 * math.sqrt(2)

    @staticmethod
    def side(size: float) -> float:
        return SQRT3 * size

    @staticmethod
    def center(q: int, r: int, size: float) -> Tuple[float, float]:
        return SQRT3 * size * q, SQRT3 * size * r

    axial_to_pixel = center

    @staticmethod
    def corners(x: float, y: float, size: float) -> List[Tuple[float, float]]:
        h = SQRT3 / 2 * size
        return [(x + h, y + h), (x - h, y + h), (x - h, y - h), (x + h, y - h)]

    get_hex_corners = corners

    @staticmethod
    def neighbors(q: int, r: int) -> List[Tuple[int, int]]:
        return [(q + dq, r + dr) for dq, dr in SquareGrid.DIRS8]

    get_neighbors = neighbors

    @staticmethod
    def edge_neighbors(q: int, r: int) -> List[Tuple[int, int]]:
        return [(q + dq, r + dr) for dq, dr in SquareGrid.DIRS4]

    @staticmethod
    def distance(a: Tuple[int, int], b: Tuple[int, int]) -> int:
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

    @staticmethod
    def bounds(W: int, H: int, size: float) -> Tuple[float, float, float, float]:
        h = SQRT3 / 2 * size
        return (-h, -h, SQRT3 * size * (W - 1) + h, SQRT3 * size * (H - 1) + h)

    @staticmethod
    def cell_at(px: float, py: float, size: float, W: int, H: int):
        s = SQRT3 * size
        q, r = int(math.floor(px / s + 0.5)), int(math.floor(py / s + 0.5))
        return (q, r) if 0 <= q < W and 0 <= r < H else None

    @staticmethod
    def area_factor() -> float:
        return 1.0


GRIDS = {'hex': HexGrid, 'square': SquareGrid}


def grid_geometry(kind_or_map=None):
    """HexGrid or SquareGrid for a grid kind ('hex'/'square') or a map_data dict."""
    if isinstance(kind_or_map, dict):
        kind_or_map = kind_or_map.get('grid_type', 'hex')
    return GRIDS.get(kind_or_map or 'hex', HexGrid)


class ValueNoise:
    """Small fractal value-noise helper (no external dependencies)."""

    def __init__(self, rng: random.Random, cells: int = 64):
        self.n = cells
        self.vals = [[rng.random() for _ in range(cells)] for _ in range(cells)]

    def _sample(self, x: float, y: float) -> float:
        n = self.n
        x0, y0 = math.floor(x), math.floor(y)
        fx, fy = x - x0, y - y0
        sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        x0 %= n
        y0 %= n
        x1, y1 = (x0 + 1) % n, (y0 + 1) % n
        v = self.vals
        top = v[y0][x0] + (v[y0][x1] - v[y0][x0]) * sx
        bot = v[y1][x0] + (v[y1][x1] - v[y1][x0]) * sx
        return top + (bot - top) * sy

    def fractal(self, x: float, y: float, octaves: int = 4) -> float:
        total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
        for _ in range(octaves):
            total += self._sample(x * freq, y * freq) * amp
            norm += amp
            amp *= 0.5
            freq *= 2.0
        return total / norm


class MapGenerator:
    """Builds a complete hex map for one setting/plane."""

    def __init__(self, width: int, height: int, start_dir: str, factions: List[str],
                 custom_locations: List[str], profile: Optional[dict] = None,
                 enabled_terrains: Optional[List[str]] = None,
                 enabled_water: Optional[List[str]] = None,
                 seed: Optional[int] = None, gate_town: Optional[str] = None,
                 frontier_pct: float = 40.0, shape: Optional[dict] = None, climate: str = 'temperate',
                 heights: Optional[dict] = None, grid_type: str = 'hex',
                 unique_locations: Optional[List[str]] = None):
        # grid_type: 'hex' or 'square'.  custom_locations are repeatable places (may appear many
        # times); unique_locations are placed exactly once each.
        self.grid_type = grid_type if grid_type in GRIDS else 'hex'
        self.G = grid_geometry(self.grid_type)
        # shape: {'rows': ['0110', ...], 'outside': 'sea' | 'void'} from the shape editor.
        # Hexes marked '1' are the map; the rest become open sea or empty (not part of the map).
        self.shape = None
        if shape and shape.get('rows'):
            rows = [str(row) for row in shape['rows']]
            width, height = max(len(row) for row in rows), len(rows)
            mask = {(q, r) for r, row in enumerate(rows) for q, ch in enumerate(row) if ch == '1'}
            if mask:
                self.shape = {'rows': rows, 'outside': 'sea' if shape.get('outside') == 'sea' else 'void',
                              'source': shape.get('source')}
        self.width = max(1 if self.shape else 5, int(width))
        self.height = max(1 if self.shape else 5, int(height))
        if self.shape:
            self.active = mask
        else:
            self.active = {(q, r) for r in range(self.height) for q in range(self.width)}
        self.start_dir = start_dir
        self.profile = profile or sd.get_profile('generic')
        self.factions = list(factions) if factions else list(self.profile['factions'])
        self.custom_locations = [str(x).strip() for x in (custom_locations or []) if str(x).strip()]
        seen = set()
        self.unique_locations = []
        for x in unique_locations or []:
            x = str(x).strip()
            if x and x.lower() not in seen:
                seen.add(x.lower())
                self.unique_locations.append(x)
        self.seed = seed if seed is not None else random.randrange(1, 10 ** 9)
        self.rng = random.Random(self.seed)
        self.gate_town = gate_town
        # Share of the land (in %) the perilous "dark frontier" should cover
        self.frontier_pct = max(0.0, min(100.0, float(frontier_pct)))
        self.climate = climate if climate in CLIMATE_SHIFT else 'temperate'
        self.heights = dict(HEIGHT_DEFAULTS)
        for k, v in (heights or {}).items():
            if k in self.heights:
                self.heights[k] = v
        for k in ('ruggedness', 'feature', 'canyons'):
            self.heights[k] = max(0.0, min(100.0, float(self.heights[k] if self.heights[k] is not None
                                                        else HEIGHT_DEFAULTS[k])))
        for k in ('min', 'max'):
            v = self.heights[k]
            self.heights[k] = float(v) if v not in (None, '') and float(v) > 0 else None
        if self.heights['min'] and self.heights['max'] and self.heights['max'] <= self.heights['min']:
            self.heights['max'] = self.heights['min'] + 50.0

        terrains = self.profile['terrains']
        land = [t for t in self.profile['land_order']]
        chosen = enabled_terrains if enabled_terrains is not None else land
        self.enabled = [t for t in land if t in chosen]
        if not self.enabled:
            self.enabled = [land[0]]
        self.standard = [t for t in self.enabled if not terrains[t]['perilous']]
        self.perilous = [t for t in self.enabled if terrains[t]['perilous']]
        # terrains a Planescape layer does not have (weight 0) are left out where others remain
        absent = {t for t, w in (self.profile.get('terrain_bias') or {}).items() if w == 0}
        if absent:
            self.standard = [t for t in self.standard if t not in absent] or self.standard
            self.perilous = [t for t in self.perilous if t not in absent] or self.perilous

        water_cfg = self.profile['water']
        ew = set(enabled_water if enabled_water is not None else ['OCEAN', 'LAKE', 'RIVER'])
        self.use_ocean = 'OCEAN' in ew and water_cfg['ocean']
        self.use_lake = 'LAKE' in ew and water_cfg['lake']
        self.use_river = 'RIVER' in ew and water_cfg['river']
        self.grid: List[List[Optional[Dict]]] = []
        self.water_bodies: Dict[str, Dict] = {}
        self._wb_members: Dict[str, List[Tuple[int, int]]] = {}
        # Set by reflow_water() (hand-painted water); the defaults give normal generation.
        self.forced_lakes: Optional[set] = None      # lakes must be exactly the basins holding these
        self.no_edge_seed: set = set()               # boundary cells that must not drain off the map
        self.springs: set = set()                    # rivers start here and flow downhill
        self.forced_rcv: Dict[Tuple[int, int], Tuple[int, int]] = {}   # painted rivers: cell -> next cell
        self.dry: set = set()                        # no rainfall river here or upstream of here
        self.basin_cells: set = set()                # sculpted cells: a deep enough basin here holds a lake
        self.keep_flow_rivers = True                 # rivers from rainfall (flow accumulation)
        self.skip_canyons = False

    # ------------------------------------------------------------------ utils
    def in_bounds(self, q: int, r: int) -> bool:
        return 0 <= q < self.width and 0 <= r < self.height

    def nbrs(self, q: int, r: int) -> List[Tuple[int, int]]:
        """Neighbours that are part of the map (inside the bounds and the shape)."""
        return [(nq, nr) for nq, nr in self.G.neighbors(q, r)
                if self.in_bounds(nq, nr) and (nq, nr) in self.active]

    def nbrs_all(self, q: int, r: int) -> List[Tuple[int, int]]:
        """Neighbours inside the bounds, including sea or empty hexes outside the shape."""
        return [(nq, nr) for nq, nr in self.G.neighbors(q, r) if self.in_bounds(nq, nr)]

    def cells(self):
        """The hexes that make up the map (all of them unless a shape is used)."""
        for r in range(self.height):
            for q in range(self.width):
                if (q, r) in self.active:
                    yield q, r

    def all_cells(self):
        for r in range(self.height):
            for q in range(self.width):
                yield q, r

    def on_boundary(self, q: int, r: int) -> bool:
        """True for map hexes on the map edge or next to a hex outside the shape."""
        if q in (0, self.width - 1) or r in (0, self.height - 1):
            return True
        return any(n not in self.active for n in self.G.neighbors(q, r))

    def terrain(self, tid: str) -> dict:
        return self.profile['terrains'][tid]

    def role(self, q: int, r: int) -> str:
        return self.terrain(self.grid[r][q]['terrain'])['role']

    def is_water(self, q: int, r: int) -> bool:
        return self.grid[r][q]['terrain'] in ('OCEAN', 'LAKE')

    def _extreme(self, direction: str) -> Tuple[int, int]:
        """The map hex furthest in a compass direction, nearest the shape's middle."""
        pts = {c: self.G.center(c[0], c[1], 1) for c in self.active}
        mx = sum(p[0] for p in pts.values()) / len(pts)
        my = sum(p[1] for p in pts.values()) / len(pts)
        key = {'N': lambda c: (pts[c][1], abs(pts[c][0] - mx)),
               'S': lambda c: (-pts[c][1], abs(pts[c][0] - mx)),
               'E': lambda c: (-pts[c][0], abs(pts[c][1] - my)),
               'W': lambda c: (pts[c][0], abs(pts[c][1] - my))}[direction]
        # stay a little inside so the start is not on a one-hex spit
        ranked = sorted(self.active, key=key)
        inner = [c for c in ranked[:max(3, len(ranked) // 25)]
                 if sum(1 for n in self.G.neighbors(*c) if n in self.active) >= 3]
        return inner[0] if inner else ranked[0]

    def start_position(self) -> Tuple[int, int]:
        if self.shape:
            return self._extreme(self.start_dir if self.start_dir in 'NSEW' else 'W')
        return {
            'N': (self.width // 2, 0),
            'S': (self.width // 2, self.height - 1),
            'E': (self.width - 1, self.height // 2),
        }.get(self.start_dir, (0, self.height // 2))

    def opposite_position(self) -> Tuple[int, int]:
        if self.shape:
            return self._extreme({'N': 'S', 'S': 'N', 'E': 'W'}.get(self.start_dir, 'E'))
        return {
            'N': (self.width // 2, self.height - 1),
            'S': (self.width // 2, 0),
            'E': (0, self.height // 2),
        }.get(self.start_dir, (self.width - 1, self.height // 2))

    @staticmethod
    def distance_from_start(q, r, sq, sr) -> float:
        return math.sqrt((q - sq) ** 2 + (r - sr) ** 2)

    def new_cell(self, terrain: str, explored: bool = False) -> Dict:
        return {'terrain': terrain, 'subtype': None, 'elevation': 0.0, 'poi': None,
                'settlement': None, 'explored': explored, 'notes': '', 'river': None}

    # ------------------------------------------------------------ clustering
    def _cluster(self, sq: int, sr: int, tid: str, min_size: int) -> set:
        shape = sd.ROLE_SHAPE.get(self.terrain(tid)['role'], 'standard')
        if shape == 'range':
            return self._range(sq, sr, min_size)
        if shape == 'blob':
            return self._blob(sq, sr, min_size)
        if shape == 'scatter':
            return self._grow(sq, sr, self.rng.randint(1, 3), 0.35)
        return self._grow(sq, sr, min_size, 0.6)

    def _range(self, sq, sr, min_size) -> set:
        rng = self.rng
        cluster = {(sq, sr)}
        kind = rng.choice(['horizontal', 'vertical', 'diagonal'])
        q, r = sq, sr
        for _ in range(rng.randint(min_size, min_size + 5)):
            if kind == 'horizontal':
                q += rng.choice([-1, 0, 1, 1])
                r += rng.choice([0, 1]) if rng.random() < 0.3 else 0
            elif kind == 'vertical':
                r += rng.choice([-1, 0, 1, 1])
                q += rng.choice([0, 1]) if rng.random() < 0.3 else 0
            else:
                q += rng.choice([-1, 0, 1])
                r += rng.choice([-1, 0, 1])
            q = max(0, min(self.width - 1, q))
            r = max(0, min(self.height - 1, r))
            cluster.add((q, r))
            if rng.random() < 0.4:
                for n in self.nbrs(q, r):
                    if rng.random() < 0.5:
                        cluster.add(n)
        return cluster

    def _blob(self, sq, sr, min_size) -> set:
        rng = self.rng
        cluster = {(sq, sr)}
        target = rng.randint(min_size, min_size + 8)
        while len(cluster) < target:
            cands = []
            for c in cluster:
                for n in self.nbrs(*c):
                    if n not in cluster:
                        d = self.G.distance(n, (sq, sr))
                        cands.extend([n] * max(1, 10 - 2 * d))
            if not cands:
                break
            cluster.add(rng.choice(cands))
        return cluster

    def _grow(self, sq, sr, min_size, expand) -> set:
        rng = self.rng
        cluster = {(sq, sr)}

        def frontier():
            return list({n for c in cluster for n in self.nbrs(*c) if n not in cluster})

        while len(cluster) < min_size:
            f = frontier()
            if not f:
                break
            cluster.add(rng.choice(f))
        while rng.random() < expand:
            f = frontier()
            if not f:
                break
            cluster.add(rng.choice(f))
            expand *= 0.7
        return cluster

    def _climate_weight(self, tid: str, r: int) -> float:
        role = self.terrain(tid)['role']
        shift = CLIMATE_SHIFT[self.climate]
        factor = 1.0
        if role == 'cold':
            factor = max(0.08, 1.0 - shift / 16.0)
        elif role == 'dry':
            factor = max(0.3, 1.0 + shift / 30.0)
        lat = self.profile['climate'].get('lat_range', 0)
        if not lat:
            return factor
        yf = r / max(1, self.height - 1)
        if role == 'cold':
            return factor * (0.25 + 1.75 * (1 - yf))
        if role == 'dry':
            return factor * (0.25 + 1.75 * yf)
        return factor

    def _pick_terrain(self, options: List[str], r: int) -> str:
        bias = self.profile.get('terrain_bias') or {}
        weights = [self._climate_weight(t, r) * bias.get(t, 1.0) for t in options]
        if not any(w > 0 for w in weights):
            weights = [self._climate_weight(t, r) for t in options]
        return self.rng.choices(options, weights=weights)[0]

    def _frontier_field(self):
        """Distance from the start (in hex widths) plus noise, so the frontier
        border is ragged rather than a perfect arc."""
        sq, sr = self.start
        sx, sy = self.G.center(sq, sr, 1)
        noise = ValueNoise(self.rng)
        ox, oy = self.rng.uniform(0, 40), self.rng.uniform(0, 40)
        far = max(1.0, math.hypot(*[a - b for a, b in zip(self.G.center(*self.opposite_position(), 1),
                                                          (sx, sy))]))
        field = {}
        for q, r in self.cells():
            x, y = self.G.center(q, r, 1)
            field[(q, r)] = math.hypot(x - sx, y - sy) + (noise.fractal(x / 6 + ox, y / 6 + oy) - 0.5) * 0.45 * far
        field[(sq, sr)] = -1.0
        return field

    def _frontier_zone(self):
        """Pick the cells of the perilous zone: the highest share of the field."""
        if not self.perilous or self.frontier_pct <= 0:
            return set()
        if not self.standard or self.frontier_pct >= 100:
            return set(self.cells())
        ordered = sorted(self.cells(), key=lambda c: -self.field[c])
        n = int(round(len(ordered) * self.frontier_pct / 100.0))
        return set(ordered[:n])

    def _assign_terrain(self):
        rng = self.rng
        W, H = self.width, self.height
        self.grid = [[None for _ in range(W)] for _ in range(H)]
        for q, r in self.all_cells():
            if (q, r) not in self.active:
                self.grid[r][q] = self.new_cell('VOID')
        sq, sr = self.start_position()
        self.start = (sq, sr)
        self.field = self._frontier_field()
        self.peril_zone = self._frontier_zone()

        def zone_list(c):
            return self.perilous if c in self.peril_zone else self.standard

        # Starting cluster: the most habitable selected terrain of the start's zone
        pool = zone_list((sq, sr))
        start_t = max(pool, key=lambda t: (self.terrain(t)['habitable'],
                                           self.terrain(t)['role'] == 'flat'))
        assigned = set()
        start_in_peril = (sq, sr) in self.peril_zone
        for q, r in self._grow(sq, sr, 7, 0.6):
            if ((q, r) in self.peril_zone) == start_in_peril:
                self.grid[r][q] = self.new_cell(start_t, (q, r) == (sq, sr))
                assigned.add((q, r))

        total = len(self.active)
        attempts, max_attempts = 0, total * 3
        while len(assigned) < total and attempts < max_attempts:
            attempts += 1
            border = [(n, self.grid[r][q]['terrain'])
                      for (q, r) in assigned for n in self.nbrs(q, r) if n not in assigned]
            if border:
                (seed_q, seed_r), adj_t = rng.choice(border)
                zone = zone_list((seed_q, seed_r))
                allowed = sd.ROLE_NEIGHBORS.get(self.terrain(adj_t)['role'], set())
                options = [t for t in zone if self.terrain(t)['role'] in allowed] or zone
            else:
                free = [c for c in self.cells() if c not in assigned]
                seed_q, seed_r = rng.choice(free)
                options = zone_list((seed_q, seed_r))
            seed_peril = (seed_q, seed_r) in self.peril_zone
            new_t = self._pick_terrain(options, seed_r)
            for q, r in self._cluster(seed_q, seed_r, new_t, rng.randint(5, 12)):
                # clusters stop at the frontier border so the coverage stays on target
                if (q, r) in self.active and (q, r) not in assigned \
                        and ((q, r) in self.peril_zone) == seed_peril:
                    self.grid[r][q] = self.new_cell(new_t)
                    assigned.add((q, r))

        for q, r in self.cells():
            if self.grid[r][q] is None:
                zone = zone_list((q, r))
                near = [self.grid[nr][nq]['terrain'] for nq, nr in self.nbrs(q, r)
                        if self.grid[nr][nq] and self.grid[nr][nq]['terrain'] in zone]
                self.grid[r][q] = self.new_cell(near[0] if near else rng.choice(zone))

    def _convert_zone(self, cell, to_peril):
        """Switch one land hex to a terrain of the other zone, keeping its role if possible."""
        q, r = cell
        zone = self.perilous if to_peril else self.standard
        role = self.terrain(self.grid[r][q]['terrain'])['role']
        near = [self.grid[nr][nq]['terrain'] for nq, nr in self.nbrs(q, r)
                if self.grid[nr][nq]['terrain'] in zone]
        same_role = [t for t in zone if self.terrain(t)['role'] == role]
        choice = (near and self.rng.choice(near)) or (same_role and self.rng.choice(same_role)) \
            or self.rng.choice(zone)
        self.grid[r][q]['terrain'] = choice
        if to_peril:
            self.peril_zone.add(cell)
        else:
            self.peril_zone.discard(cell)

    def _rebalance_frontier(self, land):
        """Seas can swallow part of either zone. Move the border so the frontier
        still covers the requested share of the remaining land."""
        if not self.perilous or not self.standard or not land:
            return
        if self.frontier_pct <= 0 or self.frontier_pct >= 100:
            return
        target = int(round(len(land) * self.frontier_pct / 100.0))
        peril = [c for c in land if c in self.peril_zone]
        if len(peril) < target:
            cands = sorted((c for c in land if c not in self.peril_zone and c != self.start),
                           key=lambda c: -self.field[c])
            for c in cands[:target - len(peril)]:
                self._convert_zone(c, True)
        elif len(peril) > target:
            cands = sorted(peril, key=lambda c: self.field[c])
            for c in cands[:len(peril) - target]:
                self._convert_zone(c, False)

    # -------------------------------------------------------------- heights
    def _smooth(self, elev, passes, land=None):
        for _ in range(passes):
            new = [row[:] for row in elev]
            for q, r in self.cells():
                if land is not None and (q, r) not in land:
                    continue
                ns = [elev[nr][nq] for nq, nr in self.nbrs(q, r)
                      if land is None or (nq, nr) in land]
                if ns:
                    new[r][q] = 0.55 * elev[r][q] + 0.45 * sum(ns) / len(ns)
            elev = new
        return elev

    def _band(self, q, r):
        return self.terrain(self.grid[r][q]['terrain'])['elev']

    def _build_heights(self):
        rng = self.rng
        W, H = self.width, self.height
        n_big, n_small, n_coast = ValueNoise(rng), ValueNoise(rng), ValueNoise(rng)
        ox, oy = rng.uniform(0, 50), rng.uniform(0, 50)
        elev = [[0.0] * W for _ in range(H)]
        rug = self.heights['ruggedness'] / 100.0          # 0 gentle .. 1 rugged
        feature_scale = 4.0 + 12.0 * self.heights['feature'] / 100.0   # hexes per broad landform
        big_amp = 0.7 * (0.3 + 1.4 * rug)
        small_amp = 0.5 * rug
        for q, r in self.cells():
            lo, hi, base = self._band(q, r)
            x, y = self.G.center(q, r, 1)
            big = n_big.fractal(x / feature_scale + ox, y / feature_scale + oy)
            small = n_small.fractal(x / 2.5 + oy, y / 2.5 + ox, 2)
            span = hi - lo
            elev[r][q] = base + (big - 0.5) * big_amp * span + (small - 0.5) * small_amp * span
        # gentle land is smoothed more, rugged land barely at all
        self.smooth_passes = 6 if rug < 0.15 else 4 if rug < 0.3 else 3 if rug < 0.4 else 2 if rug < 0.7 \
            else 1 if rug < 0.9 else 0
        elev = self._smooth(elev, self.smooth_passes)

        # Planes like Gehenna have no level ground: tilt the whole map
        tilt = self.profile.get('tilt') or 0.0
        if tilt:
            ang = rng.uniform(0, 2 * math.pi)
            dx, dy = math.cos(ang), math.sin(ang)
            for q, r in self.cells():
                t = ((q / max(1, W - 1)) - 0.5) * dx + ((r / max(1, H - 1)) - 0.5) * dy
                elev[r][q] += tilt * (t + 0.7)

        # Ocean: drop one or two map edges (never the starting edge) below sea level
        ocean = set()
        if self.shape:
            # The shape decides the coastline: outside hexes are open sea or empty
            if self.shape['outside'] == 'sea':
                ocean = {c for c in self.all_cells() if c not in self.active}
        elif self.use_ocean:
            sides = [s for s in 'NSEW' if s != self.start_dir]
            first = rng.choice(sides)
            chosen = [first]
            adjacent = {'N': 'EW', 'S': 'EW', 'E': 'NS', 'W': 'NS'}[first]
            extra = [s for s in adjacent if s in sides]
            if extra and rng.random() < 0.3:
                chosen.append(rng.choice(extra))
            frac = rng.uniform(*self.profile.get('sea_frac', (0.15, 0.27)))
            for q, r in self.cells():
                drop = 0.0
                for s in chosen:
                    if s in 'NS':
                        d = r if s == 'N' else H - 1 - r
                        span = H * frac
                    else:
                        d = q if s == 'W' else W - 1 - q
                        span = W * frac
                    x, y = self.G.center(q, r, 1)
                    wobble = (n_coast.fractal(x / 5 + 7, y / 5 + 3) - 0.5) * 0.9
                    t = d / max(1.0, span) + wobble
                    if t < 1:
                        drop = max(drop, (1 - t) ** 1.2 * 3200)
                elev[r][q] -= drop
            # Sea = below sea level AND connected to the map edge
            queue = deque()
            for q, r in self.cells():
                if (q in (0, W - 1) or r in (0, H - 1)) and elev[r][q] < 0 and (q, r) != self.start:
                    ocean.add((q, r))
                    queue.append((q, r))
            while queue:
                c = queue.popleft()
                for n in self.nbrs(*c):
                    if n not in ocean and elev[n[1]][n[0]] < 0 and n != self.start:
                        ocean.add(n)
                        queue.append(n)

        land = {c for c in self.cells() if c not in ocean}
        self._rebalance_frontier(land)
        # Land stays inside its terrain's elevation band and above sea level
        for q, r in land:
            lo, hi, _ = self._band(q, r)
            elev[r][q] = min(hi, max(lo, elev[r][q], 1.0))
        elev = self._smooth(elev, (3 if rug < 0.2 else 1) if rug < 0.75 else 0, land)
        for q, r in land:
            lo, hi, _ = self._band(q, r)
            elev[r][q] = min(hi, max(lo, elev[r][q], 1.0))
        # Custom height range: stretch the land between the lowest and highest heights asked for
        want_lo, want_hi = self.heights['min'], self.heights['max']
        if (want_lo or want_hi) and land:
            vals = [elev[r][q] for q, r in land]
            emin, emax = min(vals), max(vals)
            new_lo = max(1.0, want_lo) if want_lo else emin
            new_hi = want_hi if want_hi else max(emax, new_lo + 50.0)
            if new_hi <= new_lo:
                new_hi = new_lo + 50.0
            span = max(1e-6, emax - emin)
            for q, r in land:
                elev[r][q] = new_lo + (elev[r][q] - emin) / span * (new_hi - new_lo)

        # Sea floor deepens with distance from the shore
        if ocean:
            dist = {}
            queue = deque()
            for c in ocean:
                if any(n in land for n in self.nbrs_all(*c)):
                    dist[c] = 1
                    queue.append(c)
            while queue:
                c = queue.popleft()
                for n in self.nbrs_all(*c):
                    if n in ocean and n not in dist:
                        dist[n] = dist[c] + 1
                        queue.append(n)
            for q, r in ocean:
                d = dist.get((q, r), 6)
                cell = self.grid[r][q]
                cell['terrain'] = 'OCEAN'
                cell['land_dist'] = d
                elev[r][q] = -(10 + 45 * d ** 1.4 + rng.uniform(0, 25))
        self.ocean = ocean
        self.land = land
        self.elev = elev

    # ------------------------------------------------------------- hydrology
    def _hydrology(self):
        """Priority-flood drainage; lakes in true basins; rivers downhill."""
        elev = self.elev
        land = self.land
        filled = {}
        receiver = {}
        order = []
        heap = []
        counter = 0
        for q, r in land:
            edge = self.on_boundary(q, r) and (q, r) not in self.no_edge_seed
            sea = [n for n in self.nbrs_all(q, r) if n in self.ocean]
            if (edge or sea) and (q, r) not in self.forced_rcv:
                filled[(q, r)] = elev[r][q]
                receiver[(q, r)] = sea[0] if sea else 'EDGE'
                heapq.heappush(heap, (elev[r][q], counter, (q, r)))
                counter += 1
        visited = set(filled)
        while heap:
            f, _, c = heapq.heappop(heap)
            order.append(c)
            for n in self.nbrs(*c):
                if n in land and n not in visited:
                    if n in self.forced_rcv and self.forced_rcv[n] != c:
                        continue      # a painted river cell drains only into the next cell of its river
                    visited.add(n)
                    fn = max(elev[n[1]][n[0]], f + RIVER_EPS)
                    filled[n] = fn
                    receiver[n] = c
                    heapq.heappush(heap, (fn, counter, n))
                    counter += 1
            if not heap and len(visited) < len(land):
                # cut off from every outlet (only possible with painted water): drain off the edge
                rest = [c for c in land if c not in visited]
                edge = [c for c in rest if self.on_boundary(*c)]
                rest = [c for c in edge if c not in self.no_edge_seed] or edge or rest
                c = min(rest, key=lambda x: elev[x[1]][x[0]])
                filled[c] = max(elev[c[1]][c[0]], 1.0)     # water leaves here, above sea level
                receiver[c] = 'EDGE'
                visited.add(c)
                heapq.heappush(heap, (filled[c], counter, c))
                counter += 1

        # --- lakes: connected flooded regions deep enough to hold water
        flooded = {c for c in land if filled[c] - elev[c[1]][c[0]] > 0.5}
        if self.forced_rcv:
            # a painted river is raised onto a bank where it must be, never turned into a lake
            flooded -= set(self.forced_rcv) | set(self.forced_rcv.values())
        comps, seen = [], set()
        for c in flooded:
            if c in seen:
                continue
            comp, queue = [], deque([c])
            seen.add(c)
            while queue:
                x = queue.popleft()
                comp.append(x)
                for n in self.nbrs(*x):
                    if n in flooded and n not in seen:
                        seen.add(n)
                        queue.append(n)
            comps.append(comp)

        lakes = []
        if self.forced_lakes is not None:
            # hand-painted water: exactly the flooded basins that hold a painted or kept lake
            lakes = [comp for comp in comps if self.forced_lakes.intersection(comp)
                     or (self.basin_cells.intersection(comp)
                         and max(filled[c] - elev[c[1]][c[0]] for c in comp) >= SCULPT_LAKE_MIN_DEPTH)]
        elif self.use_lake:
            scored = []
            for comp in comps:
                if self.start in comp:
                    continue
                depth = max(filled[c] - elev[c[1]][c[0]] for c in comp)
                if depth >= LAKE_MIN_DEPTH:
                    scored.append((depth * len(comp) ** 0.5, comp))
            scored.sort(key=lambda s: -s[0])
            budget = max(1, int(len(land) * LAKE_MAX_FRACTION))
            used = 0
            for _, comp in scored:
                if used + len(comp) > budget and lakes:
                    continue
                lakes.append(comp)
                used += len(comp)

        lake_cells = {}
        self.lake_outlets = {}
        for li, comp in enumerate(lakes):
            cs = set(comp)
            rim = {n for c in comp for n in self.nbrs(*c) if n not in cs and n in land}
            if rim:
                outlet = min(rim, key=lambda n: filled[n])
                surface = filled[outlet]
                self.lake_outlets[li] = outlet
            else:
                surface = min(filled[c] for c in comp)
            for c in comp:
                lake_cells[c] = (li, surface)

        # Guarantee at least one lake when lakes are on and the land allows it
        if self.use_lake and not lakes and self.forced_lakes is None:
            cands = []
            for c in land:
                q, r = c
                if self.on_boundary(q, r) or c == self.start:
                    continue
                if self.terrain(self.grid[r][q]['terrain'])['role'] in ('mountain',):
                    continue
                recv = receiver.get(c)
                others = [n for n in self.nbrs(*c) if n != recv and n in land]
                if recv in land and all(filled[n] >= filled[c] for n in others):
                    cands.append(c)
            if cands:
                c = self.rng.choice(cands)
                lakes.append([c])
                lake_cells[c] = (0, filled[c])
                self.lake_outlets[0] = receiver[c]

        # --- final heights: lakes sit at their surface, other land is filled
        for c in land:
            q, r = c
            cell = self.grid[r][q]
            if c in lake_cells:
                li, surface = lake_cells[c]
                cell['terrain'] = 'LAKE'
                cell['depth'] = round(max(1.0, surface - elev[r][q]), 1)
                cell['lake_id'] = li
                if li in self.lake_outlets:
                    cell['outlet'] = list(self.lake_outlets[li])
                elev[r][q] = surface
            else:
                elev[r][q] = filled[c]

        # --- flow accumulation and rivers
        acc = {c: 0.0 for c in land}
        for c in reversed(order):
            q, r = c
            rain = 0.0 if c in lake_cells else self.terrain(self.grid[r][q]['terrain'])['rain']
            acc[c] += rain
            recv = receiver.get(c)
            if recv in acc:
                acc[recv] += acc[c]
        self.acc = acc
        self.receiver = receiver
        self.drain_order = order
        self.lakes = lakes
        self.lake_cells = lake_cells

        if not self.use_river and not self.springs:
            return
        river_land = [c for c in land if c not in lake_cells]
        if not river_land:
            return
        vals = sorted((acc[c] for c in river_land), reverse=True)
        idx = min(len(vals) - 1, max(0, int(len(vals) * RIVER_FRACTION)))
        threshold = max(vals[idx], 4.0)
        river = {c for c in river_land if acc[c] >= threshold} \
            if (self.use_river and self.keep_flow_rivers) else set()
        if self.dry and river:
            # an erased river: no rainfall river at a dry cell or anywhere upstream of it
            gone = set()
            for c in order:
                if c in self.dry or receiver.get(c) in gone:
                    gone.add(c)
            river -= gone
        # Every lake drains through a visible outlet stream down to the sea,
        # the map edge, another lake or a larger river.
        targets = set(self.forced_rcv.values())
        heads = sorted(c for c in self.forced_rcv if c not in targets and c in land and c not in lake_cells)
        sources = list(self.lake_outlets.values()) + sorted(s for s in self.springs if s in land) + heads
        n_outlets = len(self.lake_outlets)
        for i, outlet in enumerate(sources):
            c, walk = outlet, []
            while c in land and c not in lake_cells and c not in river:
                walk.append(c)
                c = receiver.get(c)
            if i >= n_outlets and self.dry.intersection(walk):
                continue        # a spring or painted river whose water runs through an erased cell
            river.update(walk)
        self.river_threshold = threshold
        if not self.skip_canyons:
            self._carve_canyons(river, receiver, order, lake_cells, threshold)
        for c in river:
            q, r = c
            recv = receiver.get(c)
            to = None
            if recv == 'EDGE':
                off = [n for n in self.G.neighbors(q, r)
                       if not self.in_bounds(*n) or (n not in self.active and n not in self.ocean)]
                to = list(off[0]) if off else None
                kind = 'edge'
            elif recv in self.ocean:
                to, kind = list(recv), 'sea'
            elif recv in lake_cells:
                to, kind = list(recv), 'lake'
            else:
                to, kind = list(recv), 'river'
            donors = [list(n) for n in self.nbrs(q, r)
                      if (receiver.get(n) == c and (n in river or n in lake_cells))
                      or (n in lake_cells and self.lake_outlets.get(lake_cells[n][0]) == c)]
            drop = elev[r][q] - (elev[recv[1]][recv[0]] if isinstance(recv, tuple) else elev[r][q])
            feature = None
            if kind in ('river', 'lake', 'sea') and drop >= 220:
                feature = 'Waterfall'
            elif kind in ('river', 'lake') and drop >= 110:
                feature = 'Rapids'
            elif kind == 'sea' and acc[c] >= threshold * 4:
                feature = 'Delta'
            self.grid[r][q]['river'] = {
                'to': to, 'kind': kind, 'flow': round(acc[c], 1),
                'from': donors, 'feature': feature,
                'strength': round(min(4.0, 1.0 + math.log2(acc[c] / threshold + 1)), 2),
            }
        self.river_cells = river

    def _carve_canyons(self, river, receiver, order, lake_cells, threshold):
        """Cut river beds down into the land: deeper where more water flows.

        The heights stay consistent: every river still runs downhill, no river bed
        drops below sea level, and a river next to a lake (other than that lake's
        outlet) stays above the lake's surface so the lake cannot spill into it."""
        strength = self.heights['canyons'] / 100.0
        if strength <= 0 or not river:
            return
        elev = self.elev
        vals = [elev[r][q] for q, r in self.land if (q, r) not in lake_cells]
        if not vals:
            return
        relief = max(vals) - min(vals)
        depth_max = min(1500.0, 0.45 * relief) * strength
        acc = self.acc
        for c in river:
            q, r = c
            flow = min(1.0, math.log2(acc[c] / threshold + 1) / 2.5)
            floor = max(1.0, self.heights['min'] or 1.0)   # never below the lowest height asked for
            for n in self.nbrs(q, r):
                if n in lake_cells:
                    li, surface = lake_cells[n]
                    if self.lake_outlets.get(li) != c:
                        floor = max(floor, surface + 0.5)
            elev[r][q] = max(elev[r][q] - depth_max * flow, floor)
        # downstream first: each river hex must stay above the hex it drains into
        for c in order:
            if c not in river:
                continue
            recv = receiver.get(c)
            q, r = c
            if recv in river:
                elev[r][q] = max(elev[r][q], elev[recv[1]][recv[0]] + RIVER_EPS)
            elif recv in lake_cells:
                elev[r][q] = max(elev[r][q], lake_cells[recv][1] + RIVER_EPS)

    # --------------------------------------------------------------- naming
    def _name_water(self):
        names = self.profile['names']
        used = set()

        def fresh(spec):
            for _ in range(20):
                n = sd.gen_name(spec, self.rng)
                if n not in used:
                    used.add(n)
                    return n
            return sd.gen_name(spec, self.rng)

        # Rivers: one name per drainage system (cells sharing a mouth)
        river_cells = getattr(self, 'river_cells', set())
        mouths = [c for c in river_cells
                  if self.grid[c[1]][c[0]]['river']['kind'] != 'river']
        systems = []
        for m in mouths:
            members, queue = [m], deque([m])
            seen = {m}
            while queue:
                x = queue.popleft()
                for d in self.grid[x[1]][x[0]]['river']['from']:
                    d = tuple(d)
                    if d in river_cells and d not in seen:
                        seen.add(d)
                        members.append(d)
                        queue.append(d)
            systems.append(members)
        systems.sort(key=lambda s: -len(s))
        canonical = self.profile['water'].get('canonical_river')
        for i, members in enumerate(systems):
            name = canonical if (i == 0 and canonical) else fresh(names['river'])
            wid = f'river{i}'
            self.water_bodies[wid] = {'type': 'river', 'name': name, 'cells': len(members)}
            self._wb_members[wid] = list(members)
            for c in members:
                self.grid[c[1]][c[0]]['river']['name'] = name
                self.grid[c[1]][c[0]]['river']['id'] = wid

        for li, comp in enumerate(getattr(self, 'lakes', [])):
            name = fresh(names['lake'])
            wid = f'lake{li}'
            surface = self.elev[comp[0][1]][comp[0][0]]
            self.water_bodies[wid] = {'type': 'lake', 'name': name, 'cells': len(comp),
                                      'surface': round(surface, 1)}
            self._wb_members[wid] = list(comp)
            for q, r in comp:
                self.grid[r][q]['water_name'] = name
                self.grid[r][q]['lake_size'] = len(comp)

        # Seas: one name per connected body of ocean
        seen = set()
        si = 0
        for c in self.ocean:
            if c in seen:
                continue
            comp, queue = [], deque([c])
            seen.add(c)
            while queue:
                x = queue.popleft()
                comp.append(x)
                for n in self.nbrs_all(*x):
                    if n in self.ocean and n not in seen:
                        seen.add(n)
                        queue.append(n)
            name = fresh(names['sea'])
            self.water_bodies[f'sea{si}'] = {'type': 'sea', 'name': name, 'cells': len(comp)}
            self._wb_members[f'sea{si}'] = list(comp)
            for q, r in comp:
                self.grid[r][q]['water_name'] = name
            si += 1

    # --------------------------------------------------------------- climate
    def _climate(self):
        clim = self.profile['climate']
        base, lat = clim.get('base', 12), clim.get('lat_range', 0)
        base += CLIMATE_SHIFT[self.climate]
        if self.climate == 'tropical':
            lat *= 0.4      # little north-south difference near the equator
        for q, r in self.all_cells():
            yf = r / max(1, self.height - 1)
            e = max(0.0, self.elev[r][q])
            self.grid[r][q]['temperature'] = round(base + lat * (yf - 0.5) - 6.5 * e / 1000.0, 1)

    # ----------------------------------------------------------- settlements
    def _settlement_name(self, used):
        for _ in range(30):
            n = sd.gen_name(self.profile['names']['settlement'], self.rng)
            if n not in used:
                used.add(n)
                return n
        return sd.gen_name(self.profile['names']['settlement'], self.rng)

    def _place_settlements(self):
        rng = self.rng
        used = set()
        sq, sr = self.start
        start_cell = self.grid[sr][sq]
        faction = self.factions[0] if self.factions else None
        cap_type = self.profile['capital']
        gate = None
        if self.profile.get('gate_towns'):
            towns = dict(self.profile['gate_towns'])
            if self.gate_town in towns:
                gate = (self.gate_town, towns[self.gate_town])
            else:
                gate = rng.choice(self.profile['gate_towns'])
        if gate:
            name = gate[0]
            used.add(name)
        else:
            name = self._settlement_name(used)
        coastal = any(self.is_water(*n) for n in self.nbrs_all(sq, sr))
        start_cell['settlement'] = {
            'type': cap_type, 'name': name, 'faction': faction, 'capital': True,
            'port': coastal and cap_type in ('City', 'Market Town', 'Orchard Town'),
        }
        if gate:
            start_cell['settlement']['gate_to'] = gate[1]
        self.settlements = [(sq, sr)]

        target = max(3, (self.width * self.height) // 50 + rng.randint(0, 3))
        cands = []
        for q, r in self.cells():
            cell = self.grid[r][q]
            if cell['terrain'] in ('OCEAN', 'LAKE') or (q, r) == self.start:
                continue
            t = self.terrain(cell['terrain'])
            w = t['habitable']
            if w <= 0:
                continue
            if cell.get('river'):
                w *= 3.0
            ns = self.nbrs_all(q, r)
            if any(self.grid[nr][nq]['terrain'] == 'OCEAN' for nq, nr in ns):
                w *= 2.2
            if any(self.grid[nr][nq]['terrain'] == 'LAKE' for nq, nr in ns):
                w *= 2.0
            cands.append(((q, r), w))
        types = self.profile['settlements']
        tries = 0
        while len(self.settlements) < target and cands and tries < 400:
            tries += 1
            (q, r), _ = rng.choices(cands, weights=[w for _, w in cands])[0]
            if any(self.G.distance((q, r), s) < 3 for s in self.settlements):
                cands = [c for c in cands if c[0] != (q, r)]
                continue
            stype = rng.choices([t for t, _ in types], weights=[w for _, w in types])[0]
            coastal = any(self.grid[nr][nq]['terrain'] in ('OCEAN', 'LAKE') for nq, nr in self.nbrs_all(q, r))
            self.grid[r][q]['settlement'] = {
                'type': stype, 'name': self._settlement_name(used),
                'faction': rng.choice(self.factions) if self.factions else None,
                'port': coastal and stype in ('Town', 'Walled Town', 'Village', 'Market Town', 'Burg',
                                              'Riverside Village', 'Fishing Village'),
            }
            self.settlements.append((q, r))
            cands = [c for c in cands if c[0] != (q, r)]

    # --------------------------------------------------------------- subtypes
    def _context(self, q, r) -> dict:
        cell = self.grid[r][q]
        ns = self.nbrs_all(q, r)
        roles = set()
        coast = adj_lake = False
        slope = 0.0
        for nq, nr in ns:
            nt = self.grid[nr][nq]['terrain']
            role = self.terrain(nt)['role']
            roles.add(role)
            if nt == 'OCEAN':
                coast = True
            elif nt == 'LAKE':
                adj_lake = True
            if nt not in ('OCEAN', 'VOID'):
                slope = max(slope, abs(self.elev[r][q] - self.elev[nr][nq]))
        near = any(self.G.distance((q, r), s) <= 2 for s in getattr(self, 'settlements', []))
        return {
            'elev': self.elev[r][q], 'temp': cell.get('temperature', 12), 'slope': slope,
            'river': bool(cell.get('river')), 'coast': coast, 'adj_lake': adj_lake,
            'adj_roles': roles, 'near_settlement': near,
            'lake_size': cell.get('lake_size', 99), 'depth': cell.get('depth', 0),
            'land_dist': cell.get('land_dist', 0),
        }

    def _assign_subtypes(self):
        for q, r in self.all_cells():
            cell = self.grid[r][q]
            if cell['terrain'] == 'VOID':
                continue
            t = self.terrain(cell['terrain'])
            ctx = self._context(q, r)
            opts = [s for s in t['subtypes'] if s['cond'] is None or s['cond'](ctx)]
            if not opts:
                opts = t['subtypes'][:1]
            st = self.rng.choices(opts, weights=[s['w'] for s in opts])[0]
            cell['subtype'] = st['name']

    # ------------------------------------------------------------------ POIs
    def _poi_vocab(self, tid):
        t = self.terrain(tid)
        role = t['role']
        p = self.profile
        adjs = t.get('poi_adj') or p['poi_adj'].get(role) or p['poi_adj'].get('any') \
            or p['poi_adj'].get('flat') or ['Hidden']
        nouns = t.get('poi_nouns') or p['poi_nouns'].get(role) or p['poi_nouns'].get('any') \
            or p['poi_nouns'].get('flat') or ['Ruins']
        return adjs, nouns

    def generate_poi(self, terrain: str) -> Tuple[str, str]:
        """Return (name, symbol); the symbol comes from the noun, not the adjective."""
        adjs, nouns = self._poi_vocab(terrain)
        noun = self.rng.choice(nouns)
        return f"{self.rng.choice(adjs)} {noun}", sd.symbol_for(noun, sd.POI_SYMBOLS, '★')

    def generate_poi_name(self, terrain: str) -> str:
        return self.generate_poi(terrain)[0]

    def _place_pois(self):
        rng = self.rng
        landmark_cells = {}
        lms = list(self.profile.get('landmarks', []))
        rng.shuffle(lms)
        n_lm = min(len(lms), 1 + (self.width * self.height) // 350)
        for name, roles in lms[:n_lm]:
            spots = [(q, r) for q, r in self.cells()
                     if not self.grid[r][q]['settlement'] and (q, r) not in landmark_cells
                     and self.role(q, r) in roles and not self.terrain(self.grid[r][q]['terrain'])['perilous']]
            if spots:
                landmark_cells[rng.choice(spots)] = name

        unique_cells = self._spread_unique(set(landmark_cells))

        for q, r in self.all_cells():
            cell = self.grid[r][q]
            if cell['settlement'] or cell['terrain'] == 'VOID':
                continue
            items = []
            if (q, r) in landmark_cells:
                items.append({'name': landmark_cells[(q, r)], 'symbol': '✪', 'kind': 'landmark'})
            if (q, r) in unique_cells:
                nm = unique_cells[(q, r)]
                items.append({'name': nm, 'symbol': sd.symbol_for(nm, sd.POI_SYMBOLS, '★'), 'kind': 'unique'})
            chance = 0.5
            if cell['terrain'] == 'OCEAN':
                chance = 0.25 if cell.get('land_dist', 9) <= 2 else 0.0
            if rng.random() < chance:
                for _ in range(rng.choices([1, 2, 3], weights=[70, 25, 5])[0]):
                    if self.custom_locations and rng.random() < 0.3:
                        nm = rng.choice(self.custom_locations)
                        items.append({'name': nm, 'symbol': sd.symbol_for(nm, sd.POI_SYMBOLS, '★'),
                                      'kind': 'custom'})
                    else:
                        nm, sym = self.generate_poi(cell['terrain'])
                        items.append({'name': nm, 'symbol': sym, 'kind': 'poi'})
            river = cell.get('river')
            if river and river.get('feature') == 'Waterfall' and rng.random() < 0.6:
                items.append({'name': f"Falls on {river.get('name', 'the river')}",
                              'symbol': '♨', 'kind': 'poi'})
            if not items:
                continue
            if len(items) == 1:
                cell['poi'] = {'name': items[0]['name'], 'type': 'poi', 'symbol': items[0]['symbol'],
                               'items': items}
            else:
                cell['poi'] = {'name': ', '.join(i['name'] for i in items), 'type': 'multiple',
                               'count': len(items), 'symbol': items[0]['symbol'], 'items': items}

    def _spread_unique(self, taken) -> Dict[Tuple[int, int], str]:
        """Put each unique place on its own land cell, spread out across the map.

        Returns {(q, r): name}.  Prefers land away from settlements, landmarks and
        the other unique places; uses coastal sea cells only if there is no land left.
        """
        rng = self.rng
        out: Dict[Tuple[int, int], str] = {}
        if not self.unique_locations:
            return out
        land = [c for c in self.cells() if not self.grid[c[1]][c[0]]['settlement'] and c not in taken
                and self.grid[c[1]][c[0]]['terrain'] not in ('OCEAN', 'LAKE')]
        if len(land) < len(self.unique_locations):
            land += [c for c in self.cells() if not self.grid[c[1]][c[0]]['settlement'] and c not in taken
                     and c not in land and self.grid[c[1]][c[0]]['terrain'] != 'VOID']
        anchors = list(getattr(self, 'settlements', []))
        for name in self.unique_locations:
            free = [c for c in land if c not in out]
            if not free:
                break
            others = anchors + list(out)
            cands = rng.sample(free, min(len(free), 40))
            if others:
                cands.sort(key=lambda c: -min(self.G.distance(c, o) for o in others) + rng.random() * 2)
            out[cands[0]] = name
        return out

    # ------------------------------------------------------ hand-painted water
    @classmethod
    def from_map(cls, map_data: dict, profile: Optional[dict] = None) -> 'MapGenerator':
        """A generator holding an existing map (for editing it), with the map's own settings."""
        md = map_data
        profile = profile or sd.get_profile(md.get('setting', 'generic'), md.get('plane'), md.get('layer'))
        g = cls(md['width'], md['height'], md.get('start_direction', 'W'),
                md.get('user_factions', md.get('factions') or []), md.get('custom_locations') or [], profile,
                md.get('enabled_terrains'), md.get('enabled_water'), seed=md.get('seed') or 1,
                gate_town=md.get('gate_town_choice'), frontier_pct=md.get('frontier_pct', 40),
                shape=md.get('shape'), climate=md.get('climate', 'temperate'), heights=md.get('height_opts'),
                grid_type=md.get('grid_type', 'hex'), unique_locations=md.get('unique_places') or [])
        g.width, g.height = md['width'], md['height']
        if not g.shape:
            g.active = {(q, r) for r in range(g.height) for q in range(g.width)}
        g.grid = copy.deepcopy(md['grid'])
        g.elev = [[float(c.get('elevation') or 0.0) for c in row] for row in g.grid]
        g.water_bodies = copy.deepcopy(md.get('water_bodies') or {})
        g.settlements = [(q, r) for r, row in enumerate(g.grid) for q, c in enumerate(row) if c.get('settlement')]
        g.start = None
        return g

    def _land_like(self, q, r) -> str:
        """A land terrain for a cell that stops being water: the commonest land around it."""
        cnt = Counter(self.grid[nr][nq]['terrain'] for nq, nr in self.nbrs_all(q, r)
                      if self.grid[nr][nq]['terrain'] not in ('OCEAN', 'LAKE', 'VOID'))
        if cnt:
            return cnt.most_common(1)[0][0]
        return (self.standard or self.enabled)[0]

    def _clean_path(self, path) -> List[Tuple[int, int]]:
        """A painted stroke as a chain of neighbouring map cells, without loops."""
        out: List[Tuple[int, int]] = []
        for c in path:
            c = (int(c[0]), int(c[1]))
            if c not in self.active or not self.in_bounds(*c) or self.grid[c[1]][c[0]]['terrain'] == 'VOID':
                continue
            if out and c == out[-1]:
                continue
            if out and c not in self.G.neighbors(*out[-1]):
                # fill a gap left by a fast stroke with a straight run of cells
                a = out[-1]
                while a != c and c not in self.G.neighbors(*a):
                    ax, ay = self.G.center(a[0], a[1], 1)
                    cx, cy = self.G.center(c[0], c[1], 1)
                    nxt = min((n for n in self.G.neighbors(*a) if n in self.active and self.in_bounds(*n)),
                              key=lambda n: math.dist(self.G.center(n[0], n[1], 1), (cx, cy)), default=None)
                    if nxt is None or math.dist(self.G.center(nxt[0], nxt[1], 1), (cx, cy)) >= \
                            math.dist((ax, ay), (cx, cy)):
                        break
                    a = nxt
                    if a in out:
                        del out[out.index(a) + 1:]
                    else:
                        out.append(a)
                if c not in self.G.neighbors(*out[-1]) and c != out[-1]:
                    continue
            if c in out:                      # the stroke crossed itself: cut the loop
                del out[out.index(c) + 1:]
                continue
            out.append(c)
        return out

    def _subtype_ok(self, q, r) -> bool:
        cell = self.grid[r][q]
        t = self.terrain(cell['terrain'])
        ctx = self._context(q, r)
        return any(s['name'] == cell.get('subtype') and (s['cond'] is None or s['cond'](ctx))
                   for s in t['subtypes'])

    def reflow_water(self, edits: Dict[Tuple[int, int], str], keep_rivers: bool = True,
                     ground: Optional[Dict[Tuple[int, int], float]] = None,
                     river_paths: Optional[List[List[Tuple[int, int]]]] = None,
                     basins_hold_water: bool = True) -> dict:
        """Apply hand-painted water and work out where the water flows from the heights.

        edits maps cells to 'lake', 'sea', 'land', 'spring', 'unspring' or 'erase' (the
        last tool painted on that cell; 'erase' removes painted rivers and springs and
        keeps rainfall rivers away from that cell and everything upstream of it).
        ground gives new ground heights in metres (sculpting; a lake cell's ground is
        its bed).  river_paths are painted rivers, each a list of neighbouring cells:
        the river runs from the higher end to the lower end (or into the water it
        reaches), and its bed is cut down where needed so it always runs downhill.  Lakes fill their basin up to the spill point and
        drain through an outlet river; springs start a river that runs downhill; rivers
        from rainfall are kept when keep_rivers is True.  Every rule validate_water()
        checks still holds afterwards.  Returns a short report.
        """
        grid, elev = self.grid, self.elev
        self.rng = random.Random((self.seed or 1) * 31 + 7)
        rep = {'skipped': 0, 'joined_sea': 0}
        # remember names so water that is still there keeps them
        old = {'river': {}, 'lake': {}, 'sea': {}}
        for q, r in self.all_cells():
            c = grid[r][q]
            if c.get('river') and c['river'].get('name'):
                old['river'][(q, r)] = c['river']['name']
            if c.get('water_name'):
                old['lake' if c['terrain'] == 'LAKE' else 'sea'][(q, r)] = c['water_name']
        old_terrain = {(q, r): grid[r][q]['terrain'] for q, r in self.all_cells()}

        # ground heights: a lake cell's ground is its bed
        old_surface = {}
        for q, r in self.cells():
            c = grid[r][q]
            if c['terrain'] == 'LAKE':
                old_surface[(q, r)] = elev[r][q]
                elev[r][q] -= float(c.get('depth') or 1.0)
        springs = {(q, r) for q, r in self.cells() if grid[r][q].get('spring')}
        forced = {(q, r) for q, r in self.cells() if grid[r][q]['terrain'] == 'LAKE'}
        frcv = {(q, r): tuple(grid[r][q]['river_to']) for q, r in self.cells() if grid[r][q].get('river_to')}
        dry = {(q, r) for q, r in self.cells() if grid[r][q].get('dry')}
        # sculpted ground
        for (q, r), h in (ground or {}).items():
            if (q, r) not in self.active or not self.in_bounds(q, r) or grid[r][q]['terrain'] == 'VOID':
                continue
            h = float(h)
            if grid[r][q]['terrain'] == 'OCEAN':
                elev[r][q] = min(h, -5.0)          # the sea floor stays under water
            elif grid[r][q]['terrain'] == 'LAKE':
                elev[r][q] = h
            else:
                elev[r][q] = max(h, 1.0)           # dry land stays above sea level
        rep['sculpted'] = len(ground or {})
        new_sea = set()
        for (q, r), tool in edits.items():
            if (q, r) not in self.active or not self.in_bounds(q, r):
                continue
            c = grid[r][q]
            t = c['terrain']
            if t == 'VOID':
                continue
            if tool in ('lake', 'sea') and c.get('settlement'):
                rep['skipped'] += 1
                continue
            if tool == 'sea':
                if t != 'OCEAN':
                    c['terrain'] = 'OCEAN'
                    new_sea.add((q, r))
                forced.discard((q, r))
                springs.discard((q, r))
            elif tool == 'lake':
                if t != 'OCEAN':
                    forced.add((q, r))
                    springs.discard((q, r))
            elif tool == 'land':
                if t == 'OCEAN':
                    c['terrain'] = self._land_like(q, r)
                    elev[r][q] = round(self.rng.uniform(2.0, 8.0), 2)
                elif t == 'LAKE':
                    c['terrain'] = self._land_like(q, r)
                forced.discard((q, r))
            elif tool == 'spring':
                if t not in ('OCEAN',) and (q, r) not in forced:
                    springs.add((q, r))
                    dry.discard((q, r))
            elif tool == 'unspring':
                springs.discard((q, r))
            elif tool == 'erase':
                springs.discard((q, r))
                frcv.pop((q, r), None)
                dry.add((q, r))
                # the painted river above the erased cell goes too
                up, stack = set(), [(q, r)]
                while stack:
                    x = stack.pop()
                    for k in [k for k, v in frcv.items() if v == x and k not in up]:
                        up.add(k)
                        stack.append(k)
                for k in up:
                    frcv.pop(k, None)
                    springs.discard(k)
            if tool in ('lake', 'sea', 'erase'):
                for k in [k for k, v in frcv.items() if v == (q, r)]:
                    del frcv[k]         # the river above now ends here
                if tool != 'erase':
                    frcv.pop((q, r), None)
        # old lake cells left out of every lake become land again
        for q, r in self.cells():
            c = grid[r][q]
            if c['terrain'] == 'LAKE' and (q, r) not in forced:
                c['terrain'] = self._land_like(q, r)
            for k in ('river', 'depth', 'lake_id', 'outlet', 'water_name', 'lake_size', 'spring',
                      'river_to', 'dry'):
                c.pop(k, None)
        for q, r in self.all_cells():
            if grid[r][q]['terrain'] in ('OCEAN', 'VOID'):
                grid[r][q].pop('river', None)
                grid[r][q].pop('spring', None)

        self.ocean = {(q, r) for q, r in self.all_cells() if grid[r][q]['terrain'] == 'OCEAN'}
        # painted lakes: those touching the sea join it; the rest are dug below their spill point
        comps, seen = [], set()
        for c0 in sorted(forced):
            if c0 in seen:
                continue
            comp, queue = [], deque([c0])
            seen.add(c0)
            while queue:
                x = queue.popleft()
                comp.append(x)
                for n in self.nbrs(*x):
                    if n in forced and n not in seen:
                        seen.add(n)
                        queue.append(n)
            comps.append(comp)
        self.no_edge_seed = set()
        for comp in comps:
            if any(n in self.ocean for c in comp for n in self.nbrs_all(*c)):
                for q, r in comp:
                    grid[r][q]['terrain'] = 'OCEAN'
                    new_sea.add((q, r))
                    forced.discard((q, r))
                    springs.discard((q, r))
                self.ocean.update(comp)
                rep['joined_sea'] += len(comp)
                continue
            cs = set(comp)
            rim = {n for c in comp for n in self.nbrs(*c) if n not in cs and n not in self.ocean}
            if not rim:
                continue
            kept = [old_surface[c] for c in comp if c in old_surface]
            if kept:
                # a lake that was already there keeps its level: an outlet gorge cut below it (canyons)
                # is filled up to the surface again, unless you sculpted that cell yourself
                level = max(kept)
                for q, r in rim:
                    if elev[r][q] < level and (q, r) not in (ground or {}):
                        elev[r][q] = level
            spill = min(elev[r][q] for q, r in rim)
            for q, r in comp:
                elev[r][q] = min(elev[r][q], spill - PAINT_LAKE_DIG)
                if self.on_boundary(q, r):
                    self.no_edge_seed.add((q, r))
        self.land = {c for c in self.cells() if c not in self.ocean}
        # dry land never sits at or below sea level (an old lake bed painted as land, say)
        for q, r in self.land:
            if (q, r) not in forced and elev[r][q] <= 0.5:
                elev[r][q] = round(self.rng.uniform(1.0, 4.0), 2)

        # painted rivers: from the higher end to the lower end, bed cut so it runs downhill
        for path in river_paths or []:
            path = self._clean_path(path)
            if not path:
                continue
            def wet(c):
                return c in self.ocean or c in forced
            if wet(path[0]) and not wet(path[-1]):
                path = path[::-1]              # drawn from the water outwards: flip it
            while path and wet(path[0]):
                path = path[1:]
            cut = next((i for i, c in enumerate(path) if wet(c)), None)
            if cut is not None:
                path = path[:cut]              # the river ends where it reaches water
            elif path and elev[path[-1][1]][path[-1][0]] > elev[path[0][1]][path[0][0]]:
                path = path[::-1]              # water runs from the higher end
            if not path:
                continue
            for i in range(1, len(path)):
                (pq, pr), (q, r) = path[i - 1], path[i]
                elev[r][q] = max(1.0, min(elev[r][q], elev[pr][pq] - 1.0))
            for a, b in zip(path, path[1:]):
                frcv[a] = b
            for c in path:
                dry.discard(c)
                springs.discard(c)
            frcv.pop(path[-1], None)
            if len(path) == 1:
                springs.add(path[0])
        frcv = {a: b for a, b in frcv.items() if a in self.land and b in self.land
                and a not in forced and b not in forced}
        # no painted river may loop back on itself
        for start in list(frcv):
            seen, c = {start}, frcv.get(start)
            while c in frcv:
                if c in seen:
                    frcv.pop(c, None)
                    break
                seen.add(c)
                c = frcv[c]

        # sea floor: painted sea deepens away from the shore
        dist, queue = {}, deque()
        for c in self.ocean:
            if any(n in self.land for n in self.nbrs_all(*c)):
                dist[c] = 1
                queue.append(c)
        while queue:
            c = queue.popleft()
            for n in self.nbrs_all(*c):
                if n in self.ocean and n not in dist:
                    dist[n] = dist[c] + 1
                    queue.append(n)
        for q, r in self.ocean:
            d = dist.get((q, r), 6)
            grid[r][q]['land_dist'] = d
            if (q, r) in new_sea or elev[r][q] >= 0:
                elev[r][q] = -(10 + 45 * d ** 1.4 + self.rng.uniform(0, 25))

        # flow: the generator's own drainage, with the painted lakes and springs
        self.forced_lakes = forced
        self.forced_rcv = frcv
        self.dry = {c for c in dry if c in self.land}
        self.springs = {c for c in springs if c in self.land}
        self.keep_flow_rivers = keep_rivers
        self.skip_canyons = True
        self.use_lake = self.use_lake or bool(forced)
        self.basin_cells = set(ground or {}) & self.land if (basins_hold_water and self.use_lake) else set()
        self.lakes, self.lake_cells, self.river_cells, self.lake_outlets = [], {}, set(), {}
        if self.land and self.profile.get('hydrology', True):
            self._hydrology()
        for q, r in self.cells():
            c = grid[r][q]
            if c['terrain'] == 'LAKE' and (q, r) not in self.lake_cells:
                c['terrain'] = self._land_like(q, r)
        for q, r in self.springs:
            if (q, r) not in self.lake_cells and grid[r][q].get('river'):
                grid[r][q]['spring'] = True
        for (q, r), b in self.forced_rcv.items():
            if (q, r) not in self.lake_cells and b not in self.lake_cells and grid[r][q].get('river'):
                grid[r][q]['river_to'] = list(b)
        for q, r in self.dry:
            if not grid[r][q].get('river'):
                grid[r][q]['dry'] = True

        # names: water that is still there keeps its name
        self.water_bodies, self._wb_members = {}, {}
        self._name_water()
        used = set()
        for wid, body in sorted(self.water_bodies.items(), key=lambda kv: -kv[1]['cells']):
            votes = Counter(old[body['type']].get(c) for c in self._wb_members.get(wid, ()))
            votes.pop(None, None)
            for name, _ in votes.most_common():
                if name not in used:
                    body['name'] = name
                    for q, r in self._wb_members[wid]:
                        if body['type'] == 'river':
                            grid[r][q]['river']['name'] = name
                        else:
                            grid[r][q]['water_name'] = name
                    break
            used.add(body['name'])

        self._climate()
        for q, r in self.all_cells():
            c = grid[r][q]
            if c['terrain'] == 'VOID':
                continue
            if c['terrain'] != old_terrain[(q, r)] or not self._subtype_ok(q, r):
                t = self.terrain(c['terrain'])
                ctx = self._context(q, r)
                opts = [s for s in t['subtypes'] if s['cond'] is None or s['cond'](ctx)] or t['subtypes'][:1]
                c['subtype'] = self.rng.choices(opts, weights=[s['w'] for s in opts])[0]['name']
        for q, r in self.all_cells():
            grid[r][q]['elevation'] = round(elev[r][q], 2)
        rep['painted_rivers'] = len([1 for c in self.forced_rcv if c not in set(self.forced_rcv.values())])
        rep.update({'lakes': len(self.lakes), 'river_cells': len(self.river_cells),
                    'springs': len([s for s in self.springs if s not in self.lake_cells])})
        return rep

    # -------------------------------------------------------------- generate
    def generate(self) -> List[List[Dict]]:
        self._assign_terrain()
        self._build_heights()
        self.lakes, self.lake_cells, self.river_cells = [], {}, set()
        if self.profile.get('hydrology', True) and (self.use_lake or self.use_river):
            self._hydrology()
        self._name_water()
        self._climate()
        self._place_settlements()
        self._assign_subtypes()
        self._place_pois()
        for q, r in self.all_cells():
            self.grid[r][q]['elevation'] = round(self.elev[r][q], 2)
        return self.grid

    def frontier_actual(self) -> float:
        """Share of land hexes (lakes count as land) that ended up perilous, in %."""
        land = [c for c in self.cells() if self.grid[c[1]][c[0]]['terrain'] != 'OCEAN']
        if not land:
            return 0.0
        terr = self.profile['terrains']
        peril = 0
        for q, r in land:
            t = self.grid[r][q]['terrain']
            if t == 'LAKE':
                if (q, r) in getattr(self, 'peril_zone', set()):
                    peril += 1
            elif terr[t]['perilous']:
                peril += 1
        return round(100.0 * peril / len(land), 1)

    def map_metadata(self) -> dict:
        return {
            'seed': self.seed,
            'setting': self.profile['setting'],
            'plane': self.profile.get('plane'),
            'layer': self.profile.get('layer_key'),
            'enabled_terrains': self.enabled,
            'enabled_water': [w for w, on in (('OCEAN', self.use_ocean), ('LAKE', self.use_lake),
                                              ('RIVER', self.use_river)) if on],
            'water_bodies': self.water_bodies,
            'river_threshold': getattr(self, 'river_threshold', None),
            'frontier_pct': self.frontier_pct,
            'shape': self.shape,
            'climate': self.climate,
            'height_opts': self.heights,
            'gate_town_choice': self.gate_town,
            'grid_type': self.grid_type,
            'unique_places': list(self.unique_locations),
            'repeatable_places': list(self.custom_locations),
            'frontier_actual': self.frontier_actual(),
        }


def validate_water(grid, width, height, tol=0.05, grid_type='hex') -> List[str]:
    """Return a list of problems where water disagrees with the height data."""
    problems = []
    G = grid_geometry(grid_type)

    def nb(q, r):
        return [(nq, nr) for nq, nr in G.neighbors(q, r) if 0 <= nq < width and 0 <= nr < height]

    for r in range(height):
        for q in range(width):
            c = grid[r][q]
            e = c['elevation']
            t = c['terrain']
            if t == 'VOID':
                if c.get('river'):
                    problems.append(f'river in an empty hex at {q},{r}')
                continue
            if t == 'OCEAN':
                if e >= 0:
                    problems.append(f'ocean at {q},{r} is above sea level ({e})')
                continue
            if e <= 0:
                problems.append(f'land/lake at {q},{r} not above sea level ({e})')
            if t == 'LAKE':
                for nq, nr in nb(q, r):
                    n = grid[nr][nq]
                    if n['terrain'] == 'LAKE' and n.get('lake_id') == c.get('lake_id'):
                        if abs(n['elevation'] - e) > tol:
                            problems.append(f'lake {c.get("lake_id")} surface not level at {q},{r}')
                    elif n['terrain'] != 'OCEAN' and n['elevation'] < e - tol:
                        # a lower neighbour is only allowed where water leaves the lake
                        if c.get('outlet') != [nq, nr]:
                            problems.append(f'lake at {q},{r} ({e:.1f}) spills into lower land at '
                                            f'{nq},{nr} ({n["elevation"]:.1f}) with no outflow river')
            rv = c.get('river')
            if rv:
                if t in ('LAKE', 'OCEAN'):
                    problems.append(f'river inside water at {q},{r}')
                to = rv.get('to')
                if rv['kind'] == 'edge':
                    if to and 0 <= to[0] < width and 0 <= to[1] < height \
                            and grid[to[1]][to[0]]['terrain'] != 'VOID':
                        problems.append(f'edge river at {q},{r} does not leave the map')
                    continue
                tq, tr = to
                dst = grid[tr][tq]
                if dst['terrain'] == 'OCEAN':
                    continue
                if dst['elevation'] > e + tol:
                    problems.append(f'river runs uphill {q},{r} ({e:.2f}) -> {tq},{tr} ({dst["elevation"]:.2f})')
                if rv['kind'] == 'river' and not dst.get('river'):
                    problems.append(f'river at {q},{r} flows into a hex with no river')
    return problems

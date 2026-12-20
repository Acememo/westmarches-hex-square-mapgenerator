"""
Campaign-setting data for the West Marches Hex Map Generator.

Everything that gives a map its flavour lives here: terrains and their
subtypes, settlement types, factions, place names and points of interest for
each campaign setting (Generic Fantasy, Forgotten Realms, Planescape) and for
every Planescape plane.

Terrain "roles" (flat, forest, hill, mountain, wetland, dry, cold, chaos) tie
setting-specific terrains back to the generator: a role decides the shape of a
terrain cluster, its elevation band, how much rain it catches and which other
terrains may border it.
"""

import random

# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------

ROLE_NEIGHBORS = {
    'flat':     {'flat', 'forest', 'hill', 'wetland', 'dry', 'cold', 'chaos'},
    'forest':   {'forest', 'flat', 'hill', 'wetland', 'cold', 'chaos'},
    'hill':     {'hill', 'flat', 'forest', 'mountain', 'dry', 'cold', 'chaos'},
    'mountain': {'mountain', 'hill', 'cold', 'chaos'},
    'wetland':  {'wetland', 'flat', 'forest', 'chaos'},
    'dry':      {'dry', 'flat', 'hill', 'chaos'},
    'cold':     {'cold', 'flat', 'hill', 'mountain', 'forest', 'chaos'},
    'chaos':    {'flat', 'forest', 'hill', 'mountain', 'wetland', 'dry', 'cold', 'chaos'},
}

# (lowest, highest, typical) elevation in metres above sea level
ROLE_ELEVATION = {
    'flat':     (5, 650, 140),
    'forest':   (5, 1500, 260),
    'hill':     (220, 1400, 600),
    'mountain': (1250, 5200, 2100),
    'wetland':  (1, 220, 35),
    'dry':      (5, 1300, 320),
    'cold':     (5, 1600, 380),
    'chaos':    (1, 3000, 900),
}

# Relative rainfall / runoff a hex contributes to rivers
ROLE_RAIN = {'flat': 1.0, 'forest': 1.3, 'hill': 1.15, 'mountain': 1.6,
             'wetland': 1.25, 'dry': 0.15, 'cold': 0.7, 'chaos': 1.0}

# How attractive a role is for settlements (0 = never)
ROLE_HABITABLE = {'flat': 1.0, 'forest': 0.7, 'hill': 0.8, 'wetland': 0.25,
                  'dry': 0.35, 'cold': 0.3, 'mountain': 0.15, 'chaos': 0.0}

# Cluster shape used when the role is placed
ROLE_SHAPE = {'mountain': 'range', 'forest': 'blob', 'wetland': 'blob', 'chaos': 'scatter'}

ROLE_LABEL = {'flat': 'open ground', 'forest': 'woodland', 'hill': 'hills',
              'mountain': 'mountains', 'wetland': 'wetland', 'dry': 'arid',
              'cold': 'frozen', 'chaos': 'chaotic', 'lake': 'lake', 'ocean': 'sea'}


# ---------------------------------------------------------------------------
# Subtype conditions. Each takes the cell context built by the generator:
#   elev, temp, slope, river, coast, adj_lake, adj_roles, near_settlement,
#   lake_size, depth, land_dist
# ---------------------------------------------------------------------------

def high(m):
    return lambda c: c['elev'] >= m


def low(m):
    return lambda c: c['elev'] <= m


def cold(t=2):
    return lambda c: c['temp'] <= t


def warm(t=20):
    return lambda c: c['temp'] >= t


def adj(*roles):
    return lambda c: any(r in c['adj_roles'] for r in roles)


def steep(d=350):
    return lambda c: c['slope'] >= d


def gentle(d=150):
    return lambda c: c['slope'] < d


def both(*fs):
    return lambda c: all(f(c) for f in fs)


def either(*fs):
    return lambda c: any(f(c) for f in fs)


def NOT(f):
    return lambda c: not f(c)


RIVER = lambda c: c['river']
COAST = lambda c: c['coast']
LAKESIDE = lambda c: c['adj_lake']
WATERSIDE = lambda c: c['river'] or c['coast'] or c['adj_lake']
NEAR_TOWN = lambda c: c['near_settlement']
SMALL_LAKE = lambda c: c.get('lake_size', 99) <= 1
SHORE = lambda c: c.get('land_dist', 99) <= 1
DEEP_SEA = lambda c: c.get('land_dist', 0) >= 4


def S(name, cond=None, w=1.0, sym=None, color=None, symcolor=None):
    """A terrain subtype. cond=None means always allowed."""
    return {'name': name, 'cond': cond, 'w': w, 'sym': sym,
            'color': color, 'symcolor': symcolor}


def T(tid, name, role, color, sym, subtypes, perilous=False, desc='',
      habitable=None, rain=None, elev=None, adjs=None, nouns=None):
    """A terrain definition."""
    if habitable is None:
        habitable = 0.0 if perilous else ROLE_HABITABLE.get(role, 0.5)
    return {
        'id': tid, 'name': name, 'role': role, 'color': color, 'sym': sym,
        'subtypes': subtypes, 'perilous': perilous, 'desc': desc,
        'habitable': habitable,
        'rain': ROLE_RAIN.get(role, 1.0) if rain is None else rain,
        'elev': elev or ROLE_ELEVATION.get(role, (5, 1000, 300)),
        'poi_adj': adjs, 'poi_nouns': nouns, 'water': False,
    }


def _tone(color, other, t):
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join('%02x' % int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def lake_def(name='Lake', color='#3b82f6', subtypes=None, sym=None):
    lighter, darker = _tone(color, '#ffffff', 0.25), _tone(color, '#000000', 0.2)
    return {
        'id': 'LAKE', 'name': name, 'role': 'lake', 'color': color,
        'sym': sym or ['≈', '~'], 'perilous': False, 'desc': '', 'habitable': 0,
        'rain': 0.0, 'elev': (0, 0, 0), 'poi_adj': None, 'poi_nouns': None,
        'water': True,
        'subtypes': subtypes or [
            S(name, None, 2),
            S('Mountain Tarn', high(1200), 5, ['○'], darker),
            S('Glacial Lake', cold(0), 4, ['≈', '❄'], _tone(color, '#e0f2fe', 0.45)),
            S('Pond', SMALL_LAKE, 3, ['∘'], lighter),
            S('Reed-Fringed ' + name, adj('wetland'), 3, ['≈', 'ψ'], _tone(color, '#4d7c0f', 0.2)),
        ],
    }


def ocean_def(name='Ocean', color='#1e40af', subtypes=None, sym=None):
    shallow, deep = _tone(color, '#60a5fa', 0.3), _tone(color, '#000000', 0.3)
    return {
        'id': 'OCEAN', 'name': name, 'role': 'ocean', 'color': color,
        'sym': sym or ['≈', '∼'], 'perilous': False, 'desc': '', 'habitable': 0,
        'rain': 0.0, 'elev': (0, 0, 0), 'poi_adj': None, 'poi_nouns': None,
        'water': True,
        'subtypes': subtypes or [
            S('Open Sea', None, 2, ['≈']),
            S('Coastal Shallows', SHORE, 6, ['∼'], shallow),
            S('Deep Water', DEEP_SEA, 6, ['≋'], deep),
            S('Coral Reef', both(SHORE, warm(21)), 8, ['⁘', '∼'], _tone(color, '#0e7490', 0.6)),
            S('Kelp Forest', both(SHORE, cold(16), NOT(cold(4))), 2, ['ψ', '∼'], _tone(color, '#166534', 0.2)),
            S('Sea Ice', cold(-1), 8, ['❅'], _tone(color, '#e0f2fe', 0.75)),
        ],
    }


# ---------------------------------------------------------------------------
# Natural (Prime Material style) terrains, shared by Generic and Forgotten
# Realms and reused for the most earth-like planes.
# ---------------------------------------------------------------------------

def nat_plains(tid='PLAINS', name='Plains', color='#86efac', extra=()):
    return T(tid, name, 'flat', color, ['·', '˙'], [
        S('Grassland', None, 2, ['·', '˙']),
        S('Wildflower Meadow', None, 1, ['✿', '·'], '#9ef0a8'),
        S('Farmland', NEAR_TOWN, 4, ['≡'], '#bef264'),
        S('Floodplain', both(RIVER, low(300)), 3, ['≈', '·'], '#6ee7b7'),
        S('Steppe', either(high(400), cold(6)), 1.5, ['˙', '·'], '#c5e1a5'),
        S('Savanna', warm(22), 3, ['♣', '·'], '#d9f99d'),
        S('Moor', both(cold(8), adj('hill', 'mountain', 'wetland')), 1.5, ['∵'], '#a3b18a'),
        S('Sandy Coast', both(COAST, low(40)), 4, ['⁘'], '#fde68a'),
        S('Barrow Downs', adj('hill'), 0.5, ['∩', '·'], '#9bd49b'),
        S('Ravine Country', both(RIVER, steep(180)), 5, ['∨', '·'], '#9cc994'),
        *extra,
    ])


def nat_forest(tid='FOREST', name='Forest', color='#166534', extra=()):
    return T(tid, name, 'forest', color, ['♣', '♠'], [
        S('Deciduous Woods', None, 2, ['♣']),
        S('Old-Growth Forest', None, 1, ['♣', '♣'], '#14532d'),
        S('Pine Forest', either(high(900), cold(6)), 3, ['♠'], '#1e5631'),
        S('Taiga', cold(0), 4, ['♠', '❄'], '#2f5d50'),
        S('Jungle', warm(23), 5, ['♣', 'ψ'], '#15803d'),
        S('Riverine Woods', RIVER, 2, ['♣', '≈'], '#1a7040'),
        S('Mangrove Forest', both(COAST, warm(21)), 6, ['Ψ', '≈'], '#3f6212'),
        S('Deadfall Thicket', None, 0.3, ['†', '♣'], '#3f4a2a'),
        S('Wooded Ravine', both(RIVER, steep(220)), 5, ['∨', '♣'], '#185a32'),
        *extra,
    ])


def nat_hills(tid='HILLS', name='Hills', color='#a16207', extra=()):
    return T(tid, name, 'hill', color, ['∩', '◠'], [
        S('Rolling Hills', None, 2, ['∩', '◠']),
        S('Rocky Hills', steep(250), 2, ['∩', '·'], '#92400e'),
        S('Wooded Hills', adj('forest'), 2.5, ['♣', '∩'], '#6b7d1f'),
        S('Foothills', adj('mountain'), 3, ['∩', '▴'], '#8a5a12'),
        S('Highland Moor', both(high(800), cold(8)), 2, ['∩', '∵'], '#8d8a5a'),
        S('Sea Cliffs', COAST, 4, ['∩', '≈'], '#7c6a4a'),
        S('Downs', gentle(150), 1, ['◠']),
        S('Badland Hills', warm(24), 2, ['⊓', '∩'], '#b45309'),
        S('River Gorge', both(RIVER, steep(260)), 7, ['∨', '≈'], '#87562a'),
        *extra,
    ])


def nat_mountains(tid='MOUNTAINS', name='Mountains', color='#78716c', extra=()):
    return T(tid, name, 'mountain', color, ['▲', '▴'], [
        S('Peaks', None, 2, ['▲', '▴']),
        S('Snowcapped Peaks', either(high(2800), both(high(1800), cold(4))), 4, ['▲'], '#cbd5e1', '#f8fafc'),
        S('Glacier', both(high(2200), cold(-4)), 3, ['◇', '▲'], '#e2e8f0'),
        S('Mountain Pass', both(low(1700), adj('flat', 'hill', 'forest')), 1.5, ['Λ'], '#8f8780'),
        S('Crags', steep(700), 2, ['◭', '▲'], '#57534e'),
        S('Volcanic Peak', None, 0.25, ['▲', '♨'], '#5b3b34', '#f97316'),
        S('Coastal Cliffs', COAST, 3, ['▲', '≈'], '#6b625c'),
        S('Deep Gorge', both(RIVER, steep(400)), 7, ['∨', '▲'], '#584a43'),
        *extra,
    ])


def nat_swamp(tid='SWAMP', name='Swamp', color='#4d7c0f', extra=()):
    return T(tid, name, 'wetland', color, ['ψ', '≋'], [
        S('Marsh', None, 2, ['ψ', '≋']),
        S('Bog', None, 1.5, ['≋'], '#556b2f'),
        S('Fen', RIVER, 2, ['ψ', '~'], '#65a30d'),
        S('Salt Marsh', COAST, 4, ['ψ', '≈'], '#6b8e23'),
        S('Mangrove Swamp', both(COAST, warm(21)), 5, ['Ψ', '≋'], '#3f6212'),
        S('Cypress Swamp', warm(18), 2, ['♠', '≋'], '#365314'),
        S('Peat Moor', cold(4), 2, ['≋', '∵'], '#6b6b3a'),
        *extra,
    ])


def nat_desert(tid='DESERT', name='Desert', color='#fbbf24', extra=()):
    return T(tid, name, 'dry', color, ['∴', '∵'], [
        S('Sand Dunes', None, 2, ['∽', '∴']),
        S('Rocky Desert', None, 1.5, ['∴', '·'], '#d4a373'),
        S('Scrubland', adj('flat', 'hill'), 1, ['·', '∴'], '#e9c46a'),
        S('Oasis', either(LAKESIDE, both(RIVER, gentle(120))), 6, ['♣', '≈'], '#a3e635'),
        S('Salt Flats', both(low(250), gentle(60), NOT(RIVER)), 2, ['·', '◦'], '#f5f0dc'),
        S('Badlands', steep(250), 2.5, ['⊓'], '#c2410c'),
        S('Mesa Country', high(700), 2, ['⊓', '∴'], '#d97706'),
        S('Canyon', both(RIVER, steep(180)), 6, ['∨', '≈'], '#b45309'),
        S('Cold Desert', cold(5), 3, ['∴', '❄'], '#e7d8a9'),
        *extra,
    ])


def nat_tundra(tid='TUNDRA', name='Tundra', color='#e0f2fe', extra=()):
    return T(tid, name, 'cold', color, ['❄', '❅'], [
        S('Frozen Plains', None, 2, ['❄', '·']),
        S('Tundra Hills', high(500), 2.5, ['∩', '❄'], '#cfe3ee'),
        S('Permafrost Bog', either(RIVER, LAKESIDE), 2.5, ['≋', '❄'], '#c7d9d1'),
        S('Ice Field', cold(-10), 2, ['❆'], '#f0f9ff'),
        S('Taiga Edge', adj('forest'), 2, ['♠', '❄'], '#cde4dd'),
        S('Frozen Coast', COAST, 3, ['❅', '≈'], '#dbeafe'),
        S('Lichen Barrens', None, 1, ['·', '∵'], '#d6e4d0'),
        *extra,
    ])


def natural_set(prefix='', names=None, colors=None):
    names = names or {}
    colors = colors or {}

    def nm(k, d):
        return names.get(k, d)

    def cl(k, d):
        return colors.get(k, d)

    return [
        nat_plains(prefix + 'PLAINS', nm('PLAINS', 'Plains'), cl('PLAINS', '#86efac')),
        nat_forest(prefix + 'FOREST', nm('FOREST', 'Forest'), cl('FOREST', '#166534')),
        nat_hills(prefix + 'HILLS', nm('HILLS', 'Hills'), cl('HILLS', '#a16207')),
        nat_mountains(prefix + 'MOUNTAINS', nm('MOUNTAINS', 'Mountains'), cl('MOUNTAINS', '#78716c')),
        nat_swamp(prefix + 'SWAMP', nm('SWAMP', 'Swamp'), cl('SWAMP', '#4d7c0f')),
        nat_desert(prefix + 'DESERT', nm('DESERT', 'Desert'), cl('DESERT', '#fbbf24')),
        nat_tundra(prefix + 'TUNDRA', nm('TUNDRA', 'Tundra'), cl('TUNDRA', '#e0f2fe')),
    ]


# ---------------------------------------------------------------------------
# Naming
# ---------------------------------------------------------------------------

def gen_name(spec, rng=None):
    """spec = (templates, words). Templates use {key} placeholders."""
    rng = rng or random
    templates, words = spec
    template = rng.choice(templates)
    out = template
    for key, values in words.items():
        token = '{' + key + '}'
        while token in out:
            out = out.replace(token, rng.choice(values), 1)
    return out


# Symbol used for a settlement or POI, chosen by keywords in its name/type.
SETTLEMENT_SYMBOLS = [
    (('gate-town', 'city', 'capital', 'metropolis', 'temple-city', 'regulus'), '♛'),
    (('hive', 'station', 'archive', 'clockwork', 'gear'), '⚙'),
    (('port', 'harbor', 'harbour'), '⚓'),
    (('fort', 'keep', 'citadel', 'fortress', 'hold', 'garrison', 'bastion',
      'castle', 'tower', 'warcamp', 'war-hold', 'armory', 'stronghold'), '♜'),
    (('outpost', 'camp', 'post', 'caravanserai', 'pens', 'pit', 'shelter', 'encampment'), '⚑'),
    (('monastery', 'temple', 'shrine', 'hospice', 'abbey', 'cloister', 'court',
      'circle', 'lodge', 'hostel', 'covenstead', 'enclave'), '✦'),
    (('town', 'burg', 'market', 'mill'), '⌂'),
]

POI_SYMBOLS = [
    (('realm', 'landmark'), '✪'),
    (('portal', 'gate', 'rift', 'nexus', 'vortex', 'crossing', 'arch', 'breach', 'earthmote', 'void'), '◎'),
    (('tomb', 'crypt', 'barrow', 'grave', 'ossuary', 'mausoleum', 'cairn', 'mound',
      'necropolis', 'bone', 'boneyard', 'graveyard', 'tumulus'), '⚱'),
    (('cave', 'cavern', 'grotto', 'warren', 'den', 'lair', 'burrow', 'tunnel',
      'hollow', 'sinkhole', 'shaft', 'pit'), '◓'),
    (('mine', 'forge', 'quarry', 'delve', 'foundry', 'smithy'), '⚒'),
    (('shrine', 'temple', 'altar', 'monastery', 'chapel', 'sanctuary', 'church',
      'hermitage', 'cloister', 'oracle'), '✦'),
    (('tower', 'spire', 'lighthouse', 'watchtower', 'lookout', 'obelisk'), '♖'),
    (('keep', 'fort', 'stronghold', 'citadel', 'fortress', 'castle', 'bastion', 'hold'), '♜'),
    (('battlefield', 'warcamp', 'camp', 'battle', 'front', 'killing'), '⚔'),
    (('wreck', 'shipwreck', 'dock', 'harbor', 'cove', 'pier', 'port'), '⚓'),
    (('spring', 'well', 'pool', 'oasis', 'falls', 'fountain', 'moonwell', 'mere'), '♨'),
    (('grove', 'tree', 'glade', 'thicket', 'circle', 'bower', 'orchard'), '✿'),
    (('stones', 'monolith', 'menhir', 'monument', 'statue', 'waystone', 'way-stone', 'standing'), '⁂'),
    (('ruin', 'ruins', 'wreckage', 'remains'), '☗'),
    (('village', 'hut', 'hovel', 'shack', 'farmstead', 'inn', 'lodge', 'stilt'), '⌂'),
]


def symbol_for(text, table, default):
    t = text.lower()
    for keys, sym in table:
        for k in keys:
            if k in t:
                return sym
    return default


# ---------------------------------------------------------------------------
# GENERIC FANTASY (the original grimdark-frontier flavour)
# ---------------------------------------------------------------------------

GENERIC_ADJ = {
    'flat': ['Ancient', 'Forgotten', 'Hidden', 'Mysterious', 'Lost', 'Abandoned', 'Weathered', 'Crumbling', 'Sacred'],
    'forest': ['Verdant', 'Enchanted', 'Twisted', 'Overgrown', 'Mossy', 'Ancient', 'Shadowy', 'Whispering', 'Tangled'],
    'hill': ['Windswept', 'Rocky', 'Echoing', 'Lonely', 'Rugged', 'Steep', 'Towering', 'Ancient', 'Crumbling'],
    'mountain': ['Frozen', 'Treacherous', 'Sky-Piercing', 'Snow-Capped', 'Perilous', 'Jagged', 'Lofty', 'Storm-Wracked'],
    'wetland': ['Fetid', 'Murky', 'Mist-Shrouded', 'Decaying', 'Stagnant', 'Poisonous', 'Sodden', 'Rotting', 'Reeking'],
    'dry': ['Scorched', 'Buried', 'Sun-Bleached', 'Desiccated', 'Windswept', 'Barren', 'Parched', 'Shifting', 'Miraging'],
    'cold': ['Frozen', 'Icy', 'Howling', 'Desolate', 'Bitter', 'Glacial', 'Frostbitten', 'Wind-Scoured'],
    'lake': ['Serene', 'Deep', 'Crystalline', 'Mist-Covered', 'Reflective', 'Tranquil', 'Sunken', 'Rippling'],
    'ocean': ['Storm-Tossed', 'Sunken', 'Barnacled', 'Lonely', 'Wave-Battered', 'Hidden', 'Drowned'],
}
GENERIC_NOUNS = {
    'flat': ['Ruins', 'Tower', 'Shrine', 'Stones', 'Monument', 'Cairn', 'Settlement', 'Battlefield', 'Outpost', 'Well'],
    'forest': ['Grove', 'Glade', 'Hollow', 'Circle', 'Tree', 'Path', 'Glen', 'Thicket', 'Bower', 'Dell'],
    'hill': ['Keep', 'Fort', 'Lookout', 'Cave', 'Mine', 'Warren', 'Barrow', 'Tumulus', 'Stronghold'],
    'mountain': ['Peak', 'Pass', 'Cave', 'Mine', 'Monastery', 'Refuge', 'Aerie', 'Cavern', 'Grotto', 'Chasm'],
    'wetland': ['Bog', 'Fen', 'Marsh', 'Mire', 'Pool', 'Grove', 'Hut', 'Hovel', 'Shack', 'Hideout'],
    'dry': ['Oasis', 'Tomb', 'Temple', 'Pyramid', 'Ruins', 'Vault', 'Crypt', 'Shrine', 'Monument'],
    'cold': ['Cave', 'Shelter', 'Outpost', 'Cairn', 'Barrow', 'Tomb', 'Shrine', 'Monolith'],
    'lake': ['Island', 'Dock', 'Shipwreck', 'Grotto', 'Spring', 'Falls', 'Reef', 'Wreck'],
    'ocean': ['Shipwreck', 'Sea Cave', 'Islet', 'Reef', 'Lighthouse', 'Sea Stack', 'Smugglers\' Cove'],
}


def _generic_profile():
    grim = [
        T('BLIGHTED', 'Blighted Lands', 'flat', '#3f1f3f', ['☠'], [
            S('Withered Fields', None, 2, ['☠', '·']),
            S('Plague Barrens', None, 1.5, ['☠'], '#4a1d3f'),
            S('Rotting Farmland', NEAR_TOWN, 3, ['≡', '☠'], '#4f2a3a'),
            S('Poisoned Floodplain', RIVER, 3, ['≈', '☠'], '#3a2340'),
        ], perilous=True,
            adjs=['Cursed', 'Corrupted', 'Diseased', 'Withered', 'Accursed', 'Tainted', 'Plagued', 'Malevolent', 'Festering'],
            nouns=['Altar', 'Site', 'Ground', 'Zone', 'Field', 'Pit', 'Scar', 'Wound', 'Blight']),
        T('CORRUPTED', 'Corrupted Forest', 'forest', '#1a1a2e', ['†'], [
            S('Twisted Thicket', None, 2, ['†', '†']),
            S('Weeping Woods', None, 1.5, ['†', '♣'], '#22223a'),
            S('Fungal Rot', either(RIVER, adj('wetland')), 3, ['ψ', '†'], '#2a1f33'),
        ], perilous=True,
            adjs=['Twisted', 'Dark', 'Corrupted', 'Malformed', 'Warped', 'Profane', 'Vile', 'Unholy', 'Defiled'],
            nouns=['Tree', 'Grove', 'Circle', 'Shrine', 'Pool', 'Spring', 'Hollow', 'Heart']),
        T('SHADOWLANDS', 'Shadowlands', 'hill', '#16213e', ['◆'], [
            S('Umbral Vale', None, 2, ['◆']),
            S('Shadow Hills', high(600), 2, ['◆', '∩'], '#1b2748'),
            S('Gloom Peaks', high(1100), 3, ['◆', '▲'], '#111a33'),
        ], perilous=True,
            adjs=['Shadowy', 'Darkened', 'Umbral', 'Tenebrous', 'Gloomy', 'Shrouded', 'Pitch-Black', 'Nightmarish'],
            nouns=['Portal', 'Gate', 'Rift', 'Void', 'Nexus', 'Well', 'Abyss', 'Chasm']),
        T('DEADLANDS', 'Deadlands', 'dry', '#4a4a4a', ['✝'], [
            S('Bone Fields', None, 2, ['✝', '·']),
            S('Ash Wastes', None, 1.5, ['∴', '✝'], '#555555'),
            S('Grave Barrens', NEAR_TOWN, 2, ['✝', '✝'], '#404040'),
        ], perilous=True,
            adjs=['Lifeless', 'Ashen', 'Barren', 'Skeletal', 'Deathly', 'Bone-Strewn', 'Macabre', 'Necrotic'],
            nouns=['Graveyard', 'Crypt', 'Ossuary', 'Barrow', 'Tomb', 'Grave', 'Boneyard', 'Mausoleum']),
        T('CURSED', 'Cursed Wastes', 'dry', '#5a1f5a', ['⚠'], [
            S('Hexed Badlands', None, 2, ['⚠', '⊓']),
            S('Witchlight Moor', either(RIVER, adj('wetland')), 2, ['⚠', '∵'], '#5f2a5f'),
            S('Broken Circle Country', None, 1, ['⚠', '⁂'], '#521a52'),
        ], perilous=True,
            adjs=['Hexed', 'Damned', 'Doomed', 'Forsaken', 'Accursed', 'Bewitched', 'Ill-Fated', 'Jinxed'],
            nouns=['Circle', 'Ground', 'Altar', 'Stone', 'Monument', 'Site', 'Place', 'Nexus']),
        T('ABYSSAL', 'Abyssal Depths', 'hill', '#0d1117', ['⚉'], [
            S('Sinkhole Fields', None, 2, ['⚉', '◓']),
            S('Bottomless Chasms', None, 1.5, ['⚉'], '#0a0d12'),
            S('Black Pits', None, 1, ['●', '⚉'], '#111418'),
        ], perilous=True, elev=(5, 400, 90),
            adjs=['Bottomless', 'Black', 'Yawning', 'Lightless', 'Hungry', 'Echoing'],
            nouns=['Pit', 'Chasm', 'Maw', 'Rift', 'Shaft', 'Descent']),
    ]
    return {
        'setting': 'generic', 'plane': None,
        'name': 'Generic Fantasy',
        'desc': 'A classic frontier: safe lands near your starting city give way to grimdark, '
                'corrupted wastes on the far side of the map.',
        'perilous_label': 'Grimdark frontier',
        'terrains': natural_set() + grim,
        'lake': lake_def(), 'ocean': ocean_def(),
        'water': {'ocean': True, 'lake': True, 'river': True, 'ocean_default': True,
                  'river_label': 'River', 'canonical_river': None},
        'hydrology': True,
        'climate': {'base': 12, 'lat_range': 24},
        'settlements': [('Village', 4), ('Hamlet', 3), ('Town', 2), ('Outpost', 2), ('Fort', 1), ('Keep', 1)],
        'capital': 'City',
        'factions': ['The Crown', "Merchants' Guild", 'Temple of the Dawn', 'Rangers of the Marches', 'Bandit Lords'],
        'names': {
            'settlement': (['{a}{b}', '{a}{b}', '{a} {c}'],
                           {'a': ['Ash', 'Oak', 'Thorn', 'Raven', 'Elm', 'Stone', 'Brook', 'Wolf', 'Kings', 'Mill',
                                  'Hart', 'Black', 'White', 'Red', 'Green', 'Cold', 'Fair', 'Iron', 'Barley', 'Holly'],
                            'b': ['ford', 'field', 'wick', 'ton', 'bury', 'stead', 'dale', 'mere', 'holm', 'haven',
                                  'bridge', 'gate', 'moor', 'wood', 'cross', 'well'],
                            'c': ['Hollow', 'Crossing', 'Rest', 'Hill', 'Watch', 'End', 'Green']}),
            'river': (['the {a} River', 'the River {b}', 'the {a}water'],
                      {'a': ['Silver', 'Black', 'Swift', 'Willow', 'Stone', 'Grey', 'Bright', 'Cold', 'Red', 'Winding'],
                       'b': ['Aldwin', 'Teme', 'Wenn', 'Harrow', 'Lune', 'Esk', 'Morrow', 'Tavy']}),
            'lake': (['{a}mere', 'Lake {b}', 'the {a} Lake'],
                     {'a': ['Still', 'Mirror', 'Deep', 'Grey', 'Reed', 'Swan', 'Cold', 'Moon'],
                      'b': ['Aldwin', 'Vess', 'Harrow', 'Lune', 'Orm', 'Ysolde']}),
            'sea': (['the {a} Sea', 'the Sea of {b}', '{b} Bay'],
                    {'a': ['Grey', 'Shattered', 'Sapphire', 'Stormy', 'Whispering', 'Western', 'Iron'],
                     'b': ['Storms', 'Sorrows', 'Tides', 'Mists', 'Aldwin', 'Kings']}),
        },
        'poi_adj': GENERIC_ADJ, 'poi_nouns': GENERIC_NOUNS,
        'landmarks': [],
    }


# ---------------------------------------------------------------------------
# FORGOTTEN REALMS
# ---------------------------------------------------------------------------

FR_ADJ = {
    'flat': ['Abandoned', 'Burned', 'Haunted', 'Forgotten', 'Ruined', 'Weathered', 'Orc-Sacked', 'Old'],
    'forest': ['Elven', 'Moonlit', 'Enchanted', 'Overgrown', 'Fey-Touched', 'Whispering', 'Ancient'],
    'hill': ['Windswept', 'Uthgardt', 'Giant-Built', 'Crumbling', 'Orc-Held', 'Lonely', 'Old'],
    'mountain': ['Delzoun', 'Dragon-Haunted', 'Frozen', 'Giant-Built', 'Sky-Piercing', 'Storm-Wracked'],
    'wetland': ['Fetid', 'Mist-Shrouded', 'Sunken', 'Drowned', 'Murky', 'Haunted'],
    'dry': ['Sun-Bleached', 'Buried', 'Netherese', 'Imaskari', 'Scorched', 'Sand-Choked'],
    'cold': ['Frozen', 'Rime-Covered', 'Howling', 'Frostbitten', 'Auril-Cursed', 'Ice-Bound'],
    'lake': ['Misty', 'Deep', 'Still', 'Sunken', 'Haunted'],
    'ocean': ['Storm-Tossed', 'Sunken', 'Pirate-Haunted', 'Hidden', 'Sahuagin-Haunted'],
}
FR_NOUNS = {
    'flat': ['Waystone', 'Shrine of Chauntea', 'Shrine of Lathander', 'Tymoran Shrine', 'Battlefield',
             'Zhentarim Waystation', 'Harper Safehouse', 'Caravan Camp', 'Farmstead', 'Standing Stones',
             'Watchtower', 'Wayside Inn', 'Netherese Ruin'],
    'forest': ['Moonwell', 'Elven Ruin', 'Druid Grove', 'Emerald Enclave Circle', 'Hunting Lodge',
               'Treant Glade', 'Fey Crossing', 'Bandit Camp', 'Shrine of Mielikki', 'Shrine of Silvanus',
               'Mythal Ruin'],
    'hill': ['Uthgardt Barrow', 'Ancestor Mound', 'Ostorian Ruin', 'Dwarven Cairn', 'Orc Lair',
             'Hill Giant Steading', 'Watch Fort', 'Goblin Warren', 'Old Mine', 'Abandoned Keep'],
    'mountain': ['Delzoun Gate', 'Dwarven Hold', 'Dragon Lair', 'Giant Ruin', 'Pass Fort', 'Hermitage',
                 'Griffon Aerie', 'Duergar Tunnel', 'Lost Mine'],
    'wetland': ['Lizardfolk Village', 'Black Dragon Lair', 'Hag Hut', 'Sunken Temple', 'Bullywug Mound',
                'Wisp Fen', 'Drowned Ruin'],
    'dry': ['Bedine Encampment', 'Netherese Ruin', 'Buried Tomb', 'Mulhorandi Tomb', 'Yuan-ti Temple',
            'Blue Dragon Lair', 'Imaskari Ruin', 'Sand-Buried Vault', 'Oasis Fort'],
    'cold': ['Reghed Camp', 'Frost Giant Fortress', 'Shrine of Auril', 'Ice Troll Den', 'Dwarven Outpost',
             'Frozen Shipwreck', 'White Dragon Lair', 'Goliath Cairn'],
    'lake': ['Island', 'Fishing Village Ruin', 'Sunken Tower', 'Nixie Grotto', 'Shrine of Eldath'],
    'ocean': ['Sahuagin Grotto', 'Shipwreck', 'Pirate Cove', 'Sea Hag Lair', 'Merfolk Reef',
              'Lighthouse Ruin', 'Islet'],
}


def _fr_profile():
    peril = [
        T('FR_SPELLPLAGUE', 'Spellplague Scar', 'flat', '#1d4ed8', ['✶', '◆'], [
            S('Blue-Fire Barrens', None, 2, ['✶']),
            S('Earthmote Fields', None, 1.5, ['◇', '✶'], '#1e3a8a'),
            S('Spellscarred Ruins', NEAR_TOWN, 2, ['☗', '✶'], '#2546a8'),
        ], perilous=True,
            desc='Land still warped by the blue fire of the Spellplague.',
            adjs=['Spellscarred', 'Blue-Burning', 'Plaguechanged', 'Warped'],
            nouns=['Earthmote', 'Blue-Fire Rift', 'Spellscarred Ruin', 'Plaguechanged Lair', 'Warped Shrine']),
        T('FR_SHADOW', 'Shadow-Touched Vale', 'hill', '#1e1b4b', ['◆'], [
            S('Shadowfell Crossing', None, 1.5, ['◎', '◆']),
            S('Netherese Shade Ruins', None, 2, ['☗', '◆'], '#25205a'),
            S('Gloom Fells', high(700), 2, ['◆', '∩'], '#17153b'),
        ], perilous=True,
            desc='Where the Shadowfell bleeds through; the old haunt of Netherese shades.',
            adjs=['Netherese', 'Umbral', 'Shade-Haunted', 'Lightless'],
            nouns=['Shadowfell Crossing', 'Shade Enclave Ruin', 'Shadow Gate', 'Umbral Obelisk']),
        T('FR_DREAD', 'Dread Ring Wastes', 'dry', '#3f3f46', ['☠', '✝'], [
            S('Thayan Bone Fields', None, 2, ['✝', '☠']),
            S('Necrotic Barrens', None, 1.5, ['☠', '∴'], '#36363d'),
            S('Ruined Dread Ring', None, 0.6, ['◎', '☠'], '#2c2c33'),
        ], perilous=True,
            desc='Lands drained by Thayan necromancy and the Red Wizards\' undead legions.',
            adjs=['Thayan', 'Necrotic', 'Deathless', 'Cursed'],
            nouns=['Dread Ring', 'Red Wizard Enclave', 'Zombie Pits', 'Necropolis', 'Bone Tower']),
        T('FR_DEMON', 'Demon-Tainted Woods', 'forest', '#3b0764', ['†'], [
            S('Hellgate-Tainted Forest', None, 2, ['†', '†']),
            S('Fiend-Blighted Glade', None, 1.5, ['†', '☠'], '#4a0f78'),
            S('Tanarukk Hunting Grounds', None, 1, ['†', '⚔'], '#33065a'),
        ], perilous=True,
            desc='Woods poisoned by Abyssal taint, like the lands around fallen Hellgate Keep.',
            adjs=['Fiend-Tainted', 'Abyssal', 'Corrupted', 'Blighted'],
            nouns=['Abyssal Rift', 'Ruined Keep', 'Demon Altar', 'Tanarukk Den', 'Blighted Grove']),
        T('FR_WILDMAGIC', 'Wild & Dead Magic Zone', 'dry', '#701a75', ['⚠', '✶'], [
            S('Wild Magic Zone', None, 2, ['✶', '⚠']),
            S('Dead Magic Zone', None, 2, ['⚠'], '#5b1660'),
            S('Mythal Wreckage', None, 1, ['☗', '✶'], '#7e2183'),
        ], perilous=True,
            desc='The Weave is torn here: spells misfire wildly or fail entirely.',
            adjs=['Unstable', 'Silent', 'Shimmering', 'Shattered'],
            nouns=['Collapsed Mythal', 'Wild Surge Crater', 'Dead-Magic Ruin', 'Mad Mage Tower']),
        T('FR_UNDERDARK', 'Underdark Breach', 'hill', '#0f172a', ['⚉', '◓'], [
            S('Sinkhole Fields', None, 2, ['⚉', '◓']),
            S('Drow Raiding Tunnels', None, 1.5, ['◓'], '#131c33'),
            S('Faerzress Rift', None, 1, ['◎', '⚉'], '#1e1a3a'),
        ], perilous=True, elev=(5, 450, 100),
            desc='Openings into the Underdark, raided by drow, duergar and worse.',
            adjs=['Lightless', 'Drow-Haunted', 'Bottomless', 'Faerzress-Lit'],
            nouns=['Drow Outpost', 'Underdark Sinkhole', 'Duergar Shaft', 'Mind Flayer Colony Entrance',
                   'Fungal Cavern']),
    ]
    return {
        'setting': 'forgotten_realms', 'plane': None,
        'name': 'Forgotten Realms',
        'desc': 'Faerûn: Harpers and Zhentarim, Netherese ruins, Uthgardt barrows and dwarven holds. '
                'The far frontier holds Spellplague scars, Thayan dread lands and Underdark breaches.',
        'perilous_label': 'Dark frontier',
        'terrains': natural_set() + peril,
        'lake': lake_def(), 'ocean': ocean_def('Sea'),
        'water': {'ocean': True, 'lake': True, 'river': True, 'ocean_default': True,
                  'river_label': 'River', 'canonical_river': None},
        'hydrology': True,
        'climate': {'base': 10, 'lat_range': 26},
        'settlements': [('Village', 4), ('Hamlet', 3), ('Town', 2), ('Walled Town', 1), ('Trading Post', 2),
                        ('Keep', 1), ('Abbey', 1)],
        'capital': 'City',
        'factions': ['Harpers', 'Order of the Gauntlet', 'Emerald Enclave', "Lords' Alliance", 'Zhentarim',
                     'Red Wizards of Thay', 'Cult of the Dragon'],
        'names': {
            'settlement': (['{a}{b}', '{a}{b}', '{a} {c}'],
                           {'a': ['Red', 'Black', 'Silver', 'Gold', 'High', 'Long', 'Dagger', 'Stag', 'Raven',
                                  'Thorn', 'Ash', 'Oak', 'Wolf', 'Holly', 'Iron', 'Amber', 'Mist', 'Dragon', 'Harp',
                                  'Moon', 'Star', 'Elf', 'Troll', 'Boar', 'Bridle', 'Fair', 'Deep', 'Hawk', 'Wyvern',
                                  'Lark', 'Bell', 'Glimmer', 'Sword', 'Shield', 'Winter', 'Summer', 'Elm', 'Tri'],
                            'b': ['ford', 'larch', 'boar', 'saddle', 'stone', 'water', 'hollow', 'dale', 'mere',
                                  'barrow', 'vale', 'wick', 'tor', 'burg', 'keep', 'cross', 'mouth', 'field', 'meet',
                                  'gate', 'watch', 'haven', 'spire', 'wood', 'ridge', 'bridge', 'fall'],
                            'c': ['Larch', 'Oak', 'Hill', 'Rock', 'Falls', 'Crossing', 'Hollow', 'Rest', 'Run']}),
            'river': (['the River {a}{b}', 'the {c}water', 'the {a}{b}'],
                      {'a': ['Dess', 'Surb', 'Lim', 'Mir', 'Chion', 'Arn', 'Thal', 'Ser', 'Tes', 'Van', 'Ast',
                             'Elen', 'Ilm', 'Kor', 'Del'],
                       'b': ['arin', 'rin', 'bryn', 'ar', 'thar', 'dor', 'ael', 'imbar', 'ith'],
                       'c': ['Winding', 'Reaching', 'Dark', 'Silver', 'Unicorn', 'Shining', 'Stag']}),
            'lake': (['{a}mere', 'Lake {b}{c}', 'the {a} Lake'],
                     {'a': ['Moon', 'Mirror', 'Dragon', 'Mist', 'Swan', 'Star', 'Silver', 'Long'],
                      'b': ['Thal', 'Ser', 'Ilm', 'Kor', 'Ast', 'Elen'],
                      'c': ['ar', 'ael', 'imbar', 'dor']}),
            'sea': (['the Sea of {a}', 'the {b} Sea', '{c} Bay'],
                    {'a': ['Fallen Stars', 'Mists', 'Storms', 'Shattered Shields'],
                     'b': ['Trackless', 'Shining', 'Moonsea', 'Dragonmere', 'Sapphire'],
                     'c': ['Dragon', 'Raven', 'Sahuagin', 'Pirate', 'Storm', 'Mermaid']}),
        },
        'poi_adj': FR_ADJ, 'poi_nouns': FR_NOUNS,
        'landmarks': [('Fallen Netherese Enclave', ('flat', 'dry', 'hill')),
                      ('Uthgardt Ancestor Mound', ('hill', 'flat')),
                      ('Sealed Delzoun Gate', ('mountain', 'hill')),
                      ('Ancient Moonwell', ('forest',))],
    }


# ---------------------------------------------------------------------------
# PLANESCAPE
# ---------------------------------------------------------------------------

STYX_PLANES = {'abyss', 'carceri', 'graywaste', 'gehenna', 'baator'}
OCEANUS_PLANES = {'elysium', 'beastlands', 'arborea'}

OUTLANDS_GATE_TOWNS = [
    ('Excelsior', 'Mount Celestia'), ('Tradegate', 'Bytopia'), ('Ecstasy', 'Elysium'),
    ('Faunel', 'the Beastlands'), ('Sylvania', 'Arborea'), ('Glorium', 'Ysgard'),
    ('Xaos', 'Limbo'), ('Bedlam', 'Pandemonium'), ('Plague-Mort', 'the Abyss'),
    ('Curst', 'Carceri'), ('Hopeless', 'the Gray Waste'), ('Torch', 'Gehenna'),
    ('Ribcage', 'Baator'), ('Rigus', 'Acheron'), ('Automata', 'Mechanus'),
    ('Fortitude', 'Arcadia'),
]


def _plane(key, name, layer, desc, terrains, settlements, capital, factions, name_words,
           adj_words, nouns, perilous_label='Perilous reaches', landmarks=(), climate=15,
           hydrology=True, ocean=False, ocean_default=False, lake=True, river=True,
           lake_name='Lake', lake_color='#3b82f6', lake_subtypes=None,
           ocean_name='Sea', ocean_color='#1e40af', ocean_subtypes=None,
           river_label='River', river_color=None, river_names=None, lake_names=None, sea_names=None,
           tilt=0.0, extra=None):
    canonical = None
    if key in STYX_PLANES:
        canonical = 'the River Styx'
    elif key in OCEANUS_PLANES:
        canonical = 'the River Oceanus'
    a, b, joiner = name_words
    p = {
        'setting': 'planescape', 'plane': key,
        'name': f'Planescape — {name}', 'plane_name': name, 'layer': layer,
        'desc': desc, 'perilous_label': perilous_label,
        'terrains': terrains,
        'lake': lake_def(lake_name, lake_color, lake_subtypes),
        'ocean': ocean_def(ocean_name, ocean_color, ocean_subtypes),
        'water': {'ocean': ocean and hydrology, 'lake': lake and hydrology, 'river': river and hydrology,
                  'ocean_default': ocean_default, 'river_label': river_label,
                  'canonical_river': canonical, 'river_color': river_color},
        'hydrology': hydrology,
        'climate': {'base': climate, 'lat_range': 0},
        'tilt': tilt,
        'settlements': settlements, 'capital': capital, 'factions': factions,
        'names': {
            'settlement': ([f'{{a}}{joiner}{{b}}'], {'a': a, 'b': b}),
            'river': river_names or (['the {a} Stream', 'the {a} River'], {'a': adj_words}),
            'lake': lake_names or (['the {a} Mere', 'Lake of {a} Waters'], {'a': adj_words}),
            'sea': sea_names or (['the {a} Sea'], {'a': adj_words}),
        },
        'poi_adj': {'any': adj_words}, 'poi_nouns': nouns,
        'landmarks': list(landmarks),
    }
    if extra:
        p.update(extra)
    return p


def _outlands():
    terr = [
        nat_plains('OUT_PLAINS', 'Grasslands', '#a3d977', extra=(
            S('Caravan Road Country', NEAR_TOWN, 3, ['≡', '·'], '#b5df8a'),)),
        nat_forest('OUT_FOREST', 'Woodlands', '#2f7d3b'),
        nat_hills('OUT_HILLS', 'Rolling Hills', '#b08d57'),
        nat_mountains('OUT_MOUNTAINS', 'Mountains', '#8a817c'),
        nat_swamp('OUT_MARSH', 'Marshes', '#5f7f2a'),
        nat_desert('OUT_BARRENS', 'Barrens', '#d6b46a'),
        T('OUT_MOORS', 'Highland Moors', 'cold', '#cbd5d1', ['∵', '·'], [
            S('Windswept Upland', None, 2, ['∵', '·']),
            S('Frost Moor', cold(2), 2, ['∵', '❄'], '#dbe4e1'),
            S('Stony Heath', steep(200), 1.5, ['∴', '∵'], '#b9c4be'),
        ]),
        T('OUT_DEADMAGIC', 'Spireward Rings (Fading Magic)', 'flat', '#9ca3af', ['⁂', '·'], [
            S('Faded-Magic Ring', None, 2, ['⁂']),
            S('Dead-Magic Ring', None, 1, ['⁂', '⁂'], '#8b9099'),
            S('Shadow of the Spire', high(500), 1.5, ['▲', '⁂'], '#a1a7b0'),
        ], perilous=True,
            desc='Toward the Spire magic weakens ring by ring until it fails entirely; even the powers are diminished.',
            adjs=['Silent', 'Powerless', 'Spell-Dead', 'Spireward', 'Hushed'],
            nouns=['Null Cairn', 'Abandoned Spell-Lab', 'Powerless Shrine', 'Silent Monolith', 'Ring-Stone']),
        T('OUT_FIENDLANDS', 'Lower-Planar Borderland', 'dry', '#6b4f4f', ['☠', '∴'], [
            S('Fiend-Haunted Waste', None, 2, ['☠', '∴']),
            S('Sliding Lands', None, 1.5, ['◎', '☠'], '#5e4040'),
            S('Blood War Skirmish Ground', None, 1, ['⚔', '☠'], '#703838'),
        ], perilous=True,
            desc='Land near an evil-aligned gate-town, sliding toward its Lower Plane.',
            adjs=['Fiend-Haunted', 'Sliding', 'Corrupted', 'Bloodstained'],
            nouns=['Fiend Camp', 'Blood War Battlefield', 'Bone Pit', 'Corrupted Shrine', 'Slaver Post']),
        T('OUT_BLEED', 'Planar Bleed Zone', 'hill', '#6d5a8a', ['◎', '∩'], [
            S('Wandering Portal Fields', None, 2, ['◎']),
            S('Half-Planar Hills', None, 1.5, ['◎', '∩'], '#62527c'),
            S('Twisted Copse', adj('forest'), 2, ['†', '◎'], '#5a4b72'),
        ], perilous=True,
            desc='A place where a neighbouring plane presses through: portals open and close unpredictably.',
            adjs=['Shifting', 'Wandering', 'Unstable', 'Bleeding'],
            nouns=['Planar Rift', 'Wandering Portal', 'Shifting Ruin', 'Portal Arch']),
    ]
    adjs = ['Wayfarer\'s', 'Petitioner', 'Forgotten', 'Rilmani', 'Portal-Marked', 'Caravan', 'Lonely',
            'Wind-Worn', 'Hidden', 'Abandoned', 'Neutral', 'Concordant']
    nouns = {
        'flat': ['Caravanserai Ruin', 'Portal Arch', 'Way-Stone', 'Crossroads Shrine', 'Petitioner Camp',
                 'Standing Stones', 'Battlefield', 'Trade Fair Grounds'],
        'forest': ['Grove', 'Hunting Lodge', 'Druid Circle', 'Glade', 'Portal Tree'],
        'hill': ['Barrow', 'Watchtower', 'Cave', 'Burrow', 'Hill Fort'],
        'mountain': ['Pass', 'Cavern', 'Monastery', 'Aerie', 'Mine'],
        'wetland': ['Bog-Shrine', 'Stilt-Hut', 'Sunken Ruin', 'Hag\'s Hovel'],
        'dry': ['Dry Well', 'Ruined Fortress', 'Bone Field', 'Sand-Buried Shrine'],
        'cold': ['Cairn', 'Wind-Shelter', 'Standing Stone'],
        'lake': ['Island', 'Sunken Portal', 'Fishing Camp'],
        'ocean': ['Islet', 'Wreck', 'Sea Cave'],
    }
    return _plane(
        'outlands', 'The Outlands', 'the Land',
        'The Concordant Domain: an endless land of balance between the Outer Planes. Sixteen gate-towns '
        'ring it, each holding a gate to an Outer Plane. At its heart rises the Spire, with Sigil floating '
        'above it, and magic fades the closer you travel to it.',
        terr,
        settlements=[('Thorp', 4), ('Village', 3), ('Burg', 2), ('Trading Post', 2), ('Caravanserai', 2),
                     ('Fortified Inn', 1), ('Petitioner Hamlet', 2)],
        capital='Gate-Town',
        factions=['Free League (Indeps)', 'Rilmani', 'Harmonium (Hardheads)', 'Xaositects (Chaosmen)',
                  'Gate-Town Council', 'Caravan Masters'],
        name_words=(['Dun', 'Grey', 'Mid', 'Cross', 'Way', 'Ring', 'Stone', 'Hollow', 'Fair', 'Bal', 'Even', 'Still'],
                    ['ford', 'stead', 'thorp', 'mark', 'holt', 'well', 'moot', 'reach', 'gate', 'rest'], ''),
        adj_words=adjs, nouns=nouns, climate=13, ocean=True, ocean_default=False,
        perilous_label='Perilous reaches (Spireward & borderlands)',
        landmarks=[('Tir na Og (realm of the Celtic powers)', ('forest', 'flat')),
                   ('Dwarven Mountain (realm of Dumathoin)', ('mountain',)),
                   ("Semuanya's Bog (lizardfolk realm)", ('wetland',)),
                   ("Thoth's Estate", ('flat', 'dry')),
                   ('Mausoleum of Chronepsis', ('hill', 'mountain', 'dry')),
                   ('Caverns of Thought (realm of Ilsensine)', ('hill', 'mountain')),
                   ('Palace of Judgment', ('flat',)),
                   ('Flowering Hill (realm of Sheela Peryroyl)', ('hill', 'flat')),
                   ('The Hidden Realm (realm of Annam)', ('mountain', 'hill'))],
        river_names=(['the {a} River', 'the River {b}'],
                     {'a': ['Wandering', 'Grey', 'Still', 'Caravan', 'Long', 'Ring'],
                      'b': ['Balance', 'Concord', 'Tides', 'Wayfarers']}),
        lake_names=(['Lake {b}', 'the {a} Mere'],
                    {'a': ['Still', 'Mirror', 'Grey', 'Even'], 'b': ['Concord', 'Equilibrium', 'Waymeet']}),
        extra={'gate_towns': OUTLANDS_GATE_TOWNS},
    )


def _celestia():
    terr = [
        T('CEL_SHORES', 'Silver Shores', 'flat', '#e7e5c4', ['⁘', '·'], [
            S('Pilgrim Beach', COAST, 4, ['⁘']),
            S('Starlit Meadow', None, 2, ['✿', '·'], '#c9f0d6'),
            S('Pilgrim Way', NEAR_TOWN, 3, ['≡'], '#ddd9b0'),
        ]),
        T('CEL_GROVES', 'Lantern-Lit Groves', 'forest', '#4f9a6e', ['♣', '✦'], [
            S('Lantern Grove', None, 2, ['♣', '✦']),
            S('Silverbark Wood', None, 1.5, ['♣'], '#5ea883'),
            S('Riverside Arbor', RIVER, 2, ['♣', '≈'], '#4a9268'),
        ]),
        T('CEL_TERRACES', 'Terraced Slopes', 'hill', '#c8b88a', ['◠', '≡'], [
            S('Prayer Terraces', None, 2, ['≡', '◠']),
            S('Gentle Ascent', gentle(200), 2, ['◠'], '#d3c599'),
            S('Shrine Steps', NEAR_TOWN, 2, ['✦', '◠'], '#bcae7f'),
        ]),
        T('CEL_MOUNT', 'Flanks of the Holy Mountain', 'mountain', '#d4d7de', ['▲', '✦'], [
            S('Radiant Slopes', None, 2, ['▲']),
            S('Snow of Mercuria', high(2800), 3, ['▲'], '#f1f5f9', '#fde68a'),
            S('Pilgrim Pass', low(1800), 1.5, ['Λ', '✦'], '#c7cbd3'),
        ]),
        T('CEL_FENS', 'Holy Water Fens', 'wetland', '#9fc9c0', ['ψ', '≈'], [
            S('Blessed Fen', None, 2, ['ψ', '≈']),
            S('Silver Reedbeds', COAST, 3, ['ψ'], '#a9d2c9'),
        ]),
        T('CEL_ASCENT', 'Sheer Ascent', 'mountain', '#f8fafc', ['▲', '▲'], [
            S('Cliffs of the Unworthy', None, 2, ['▲', '▲']),
            S('Blinding Heights', high(3000), 2, ['✶', '▲'], '#fffbeb'),
        ], perilous=True,
            desc='The mountain grows steeper the less virtuous the climber; few can scale these slopes.',
            adjs=['Unclimbable', 'Blinding', 'Testing', 'Sheer'],
            nouns=['Trial Stair', 'Watch of the Hound Archons', 'Broken Pilgrim Camp', 'Ledge of Doubt']),
        T('CEL_TRIALS', 'Trial Paths', 'hill', '#fde68a', ['✦', '∩'], [
            S('Path of Penance', None, 2, ['✦', '∩']),
            S('Archon Proving Ground', None, 1, ['⚔', '✦'], '#fcd34d'),
        ], perilous=True,
            desc='Routes where archons test the resolve and law of those who would climb higher.',
            adjs=['Testing', 'Unforgiving', 'Righteous', 'Lawful'],
            nouns=['Archon Tribunal', 'Gate of Judgment', 'Penitent\'s Cairn', 'Tower of Trials']),
    ]
    return _plane(
        'celestia', 'Mount Celestia', 'Lunia (first layer)',
        'The Seven Heavens. Lunia, the silver heaven, is a sea of holy water under a starry sky. The holy '
        'mountain rises from it toward six higher layers. Lawful good; home of the archons.',
        terr,
        settlements=[('Shrine-Village', 3), ('Pilgrim Hostel', 3), ('Monastery', 2), ('Archon Citadel', 1),
                     ('Lantern Tower', 2)],
        capital='Pilgrim Haven',
        factions=['Archon Hosts', 'Hound Archon Wardens', 'Pilgrims of the Ascent', 'Lantern Archon Choirs'],
        name_words=(['Radiant', 'Steadfast', 'Merciful', 'Dawn', 'Silver', 'Starlit', 'Hallowed', 'Faithful',
                     'Shining', 'Patient'], ['Haven', 'Hold', 'Spire', 'Rest', 'Watch', 'Light', 'Gate', 'Steps',
                                            'Cloister'], ' '),
        adj_words=['Hallowed', 'Radiant', 'Silver', 'Starlit', 'Peaceful', 'Lawful', 'Shining', 'Virtuous'],
        nouns={'flat': ['Pilgrim Shrine', 'Starlit Altar', 'Waystation', 'Lantern Post'],
               'forest': ['Lantern Grove', 'Hermit\'s Bower', 'Singing Tree'],
               'hill': ['Terrace Shrine', 'Prayer Stair', 'Watchtower'],
               'mountain': ['Monastery', 'Hermitage', 'Ascent Gate'],
               'wetland': ['Holy Spring', 'Healing Pool'],
               'lake': ['Island Shrine', 'Holy Spring'], 'ocean': ['Island Sanctuary', 'Silver Islet'],
               'any': ['Shrine', 'Pilgrim Camp']},
        ocean=True, ocean_default=True, ocean_name='Silver Sea of Holy Water', ocean_color='#7aa7c7',
        lake_name='Holy Water Tarn', lake_color='#93c5fd', river_label='Holy Stream', river_color='#bfdbfe',
        sea_names=(['the Silver Sea of Lunia'], {}),
        river_names=(['the {a} Stream'], {'a': ['Silver', 'Starlit', 'Blessed', 'Pure', 'Gentle', 'Holy']}),
        climate=14,
    )


def _bytopia():
    terr = [
        T('BYT_PASTURE', 'Pasturelands', 'flat', '#a5d97e', ['·', '≡'], [
            S('Pastures', None, 2, ['·', '˙']),
            S('Tilled Fields', NEAR_TOWN, 4, ['≡'], '#c4e27a'),
            S('Mill Meadows', RIVER, 3, ['≈', '≡'], '#9bd58a'),
        ]),
        T('BYT_ORCHARD', 'Orchard Woods', 'forest', '#3f8f3a', ['♣'], [
            S('Tended Orchard', NEAR_TOWN, 3, ['♣', '♣'], '#4c9a44'),
            S('Hardwood Forest', None, 2, ['♣']),
            S('Coppiced Woods', None, 1, ['♣', '·'], '#478f40'),
        ]),
        T('BYT_HILLS', 'Rolling Hills', 'hill', '#c09a54', ['∩', '⚒'], [
            S('Burrow Hills', None, 2, ['∩', '⌂']),
            S('Mine-Riddled Hills', None, 2, ['∩', '⚒'], '#b08b45'),
            S('Grassy Downs', gentle(150), 1.5, ['◠'], '#c9a862'),
        ]),
        T('BYT_PEAKS', 'Workshop Peaks', 'mountain', '#8c857e', ['▲', '⚒'], [
            S('Quarried Peaks', None, 2, ['▲', '⚒']),
            S('Snowy Summits', high(2800), 3, ['▲'], '#d1d5db'),
        ]),
        T('BYT_FENS', 'Millpond Fens', 'wetland', '#6c9a3c', ['ψ', '~'], [
            S('Millpond Fen', None, 2, ['ψ', '~']),
            S('Reed Beds', RIVER, 2, ['ψ'], '#78a645'),
        ]),
        T('BYT_SKYPEAKS', 'Sky-Reaching Peaks', 'mountain', '#bfb7ae', ['▲', '◇'], [
            S('Peaks Toward Shurrock', None, 2, ['▲', '◇']),
            S('Inverted Summit', high(3200), 1.5, ['◇'], '#e5e7eb'),
        ], perilous=True,
            desc='Mountains so tall they stretch toward Shurrock, the wild twin layer hanging overhead.',
            adjs=['Sky-Reaching', 'Dizzying', 'Inverted', 'Vertiginous'],
            nouns=['Crossing to Shurrock', 'Fallen Shurrock Boulder', 'Sky Ledge', 'Gnome Observatory']),
        T('BYT_WILDS', 'Untamed Wilds', 'forest', '#2c5e2a', ['♣', '†'], [
            S('Shurrock-Wild Thicket', None, 2, ['♣', '†']),
            S('Beast-Haunted Glen', None, 1.5, ['♣', '⚔'], '#244f22'),
        ], perilous=True,
            desc='Ground where Dothion\'s order gives way to the wildness of Shurrock.',
            adjs=['Untamed', 'Overgrown', 'Wild', 'Thorny'],
            nouns=['Beast Den', 'Lost Workshop', 'Overgrown Mill', 'Wild Grove']),
    ]
    return _plane(
        'bytopia', 'Bytopia', 'Dothion (first layer)',
        'The Twin Paradises: two layers face each other across the sky. Dothion is a pastoral land of farms, '
        'workshops and gentle hills; the untamed layer Shurrock hangs overhead. Neutral good with a lawful bent; '
        'gnomes and hard-working petitioners.',
        terr,
        settlements=[('Farming Village', 4), ('Gnome Burrow-Village', 3), ('Dwarven Hold', 1), ('Market Town', 2),
                     ('Mill-Town', 2)],
        capital='Market Town',
        factions=['Gnome Clans', 'Dwarven Hold-Kin', 'Bytopian Craft Guilds', 'Shurrock Rangers'],
        name_words=(['Mill', 'Cog', 'Tinker', 'Plough', 'Copper', 'Honey', 'Barley', 'Gem', 'Brass', 'Hearth'],
                    ['bury', 'stead', 'ton', 'dell', 'burrow', 'field', 'works', 'combe'], ''),
        adj_words=['Tidy', 'Industrious', 'Golden', 'Gnomish', 'Busy', 'Well-Kept', 'Clever'],
        nouns={'flat': ['Workshop', 'Windmill', 'Market Cross', 'Granary'],
               'forest': ['Woodcutter\'s Lodge', 'Orchard Shrine', 'Sawmill'],
               'hill': ['Gnome Burrow', 'Gem Mine', 'Tinker\'s Den'],
               'mountain': ['Quarry', 'Dwarven Forge', 'Mine'], 'wetland': ['Watermill', 'Eel Weir'],
               'lake': ['Fishing Pier', 'Island Workshop'], 'any': ['Workshop', 'Shrine']},
        landmarks=[('Golden Hills (realm of the gnome powers)', ('hill',))],
        river_names=(['the {a} Brook', 'the {a} Millrace'], {'a': ['Copper', 'Honey', 'Swift', 'Clear', 'Busy']}),
        climate=16,
    )


def _elysium():
    terr = [
        T('ELY_FIELDS', 'Blessed Fields', 'flat', '#b7f0a0', ['·', '✿'], [
            S('Golden Meadow', None, 2, ['✿', '·']),
            S('Petitioner Gardens', NEAR_TOWN, 3, ['≡', '✿'], '#c8f5a0'),
            S('Oceanus Water-Meadow', RIVER, 3, ['≈', '·'], '#a8ecb0'),
        ]),
        T('ELY_WOODS', 'Sunlit Woods', 'forest', '#3f9d56', ['♣'], [
            S('Sun-Dappled Wood', None, 2, ['♣']),
            S('Guardinal Grove', None, 1, ['♣', '✦'], '#47a65e'),
            S('Riverside Willows', RIVER, 2, ['♣', '≈'], '#3a944f'),
        ]),
        T('ELY_HILLS', 'Gentle Hills', 'hill', '#cdb27a', ['◠'], [
            S('Gentle Hills', None, 2, ['◠']),
            S('Vine-Clad Slopes', None, 1.5, ['◠', '♣'], '#c2a970'),
        ]),
        T('ELY_PEAKS', 'Serene Peaks', 'mountain', '#a8a29e', ['▲'], [
            S('Serene Peaks', None, 2, ['▲']),
            S('Snowy Crowns', high(2700), 3, ['▲'], '#e7e5e4'),
        ]),
        T('ELY_MEADOW', 'Water-Meadows', 'wetland', '#86c98a', ['ψ', '~'], [
            S('Lotus Pools', None, 2, ['✿', '~']),
            S('Reed Meadow', RIVER, 2, ['ψ'], '#7cc184'),
        ]),
        T('ELY_TORPOR', 'Lotus Meadows (Elysian Torpor)', 'flat', '#f9c8e0', ['✿', '✿'], [
            S('Drowsing Meadow', None, 2, ['✿', '✿']),
            S('Fields of Forgetting', None, 1, ['✿', '·'], '#f5b8d6'),
        ], perilous=True,
            desc='Elysium\'s peace grows overwhelming here: visitors who linger may never want to leave.',
            adjs=['Drowsy', 'Sweet', 'Lulling', 'Blissful'],
            nouns=['Sleeper\'s Glade', 'Abandoned Camp', 'Lotus Pool', 'Dreamer\'s Shrine']),
        T('ELY_DREAM', 'Dreaming Vales', 'forest', '#6fb98f', ['♣', '✿'], [
            S('Dreaming Vale', None, 2, ['♣', '✿']),
            S('Mist of Contentment', None, 1, ['~', '♣'], '#7fc39b'),
        ], perilous=True,
            desc='Lush valleys where the plane\'s pull on the will is strongest.',
            adjs=['Dreaming', 'Contented', 'Misty', 'Hushed'],
            nouns=['Petitioner Reverie', 'Forgotten Pilgrim Camp', 'Still Pool', 'Moss Bower']),
    ]
    return _plane(
        'elysium', 'Elysium', 'Amoria (first layer)',
        'The Blessed Fields: lush, peaceful countryside where the River Oceanus meanders. Neutral good; '
        'the guardinals keep watch. The danger is the peace itself: visitors are lulled into never leaving.',
        terr,
        settlements=[('Riverside Village', 4), ('Petitioner Hamlet', 3), ('Hospice', 2), ('Guardinal Grove', 1),
                     ('Pilgrim Inn', 2)],
        capital='Hospice',
        factions=['Guardinals', 'Leonal Prides', 'Riverfolk of the Oceanus', 'Petitioner Communes'],
        name_words=(['Sun', 'Rose', 'Peace', 'Glad', 'Honey', 'Calm', 'Amber', 'Merry'],
                    ['meadow', 'haven', 'brook', 'field', 'rest', 'dale'], ''),
        adj_words=['Blessed', 'Peaceful', 'Golden', 'Gentle', 'Serene', 'Kindly', 'Warm'],
        nouns={'flat': ['Hospice', 'Garden Shrine', 'Wayside Rest', 'Guardinal Post'],
               'forest': ['Grove', 'Bower', 'Healer\'s Glade'], 'hill': ['Vineyard', 'Watch-Shrine'],
               'mountain': ['Retreat', 'Hermitage'], 'wetland': ['Lotus Pool', 'Healing Spring'],
               'lake': ['Island Retreat', 'Swan Isle'], 'ocean': ['Islet'], 'any': ['Shrine']},
        river_names=(['the {a} Brook'], {'a': ['Gentle', 'Laughing', 'Golden', 'Clear']}),
        climate=19,
    )


def _beastlands():
    terr = [
        T('BST_PLAINS', 'Wild Plains', 'flat', '#b6d96a', ['·', '♣'], [
            S('Tallgrass Plains', None, 2, ['·', '˙']),
            S('Herd Grounds', None, 2, ['·', '⁘'], '#c1de76'),
            S('River Grassland', RIVER, 2, ['≈', '·'], '#a9d469'),
        ]),
        T('BST_FOREST', 'Primeval Forest', 'forest', '#1f6b35', ['♣', '♣'], [
            S('Primeval Forest', None, 2, ['♣', '♣']),
            S('Giant-Tree Canopy', None, 1, ['♣'], '#185c2c'),
        ]),
        T('BST_JUNGLE', 'Steaming Jungle', 'forest', '#18803f', ['♣', 'ψ'], [
            S('Steaming Jungle', None, 2, ['♣', 'ψ']),
            S('Vine-Choked Ravine', steep(200), 2, ['ψ', '∨'], '#137036'),
        ], rain=1.6),
        T('BST_HILLS', 'Beast Hills', 'hill', '#a68a4f', ['∩'], [
            S('Den Hills', None, 2, ['∩', '◓']),
            S('Grazing Downs', gentle(160), 1.5, ['◠'], '#b39858'),
        ]),
        T('BST_CRAGS', 'Crag Mountains', 'mountain', '#857a6e', ['▲'], [
            S('Eyrie Crags', None, 2, ['▲', '▴']),
            S('Snow Peaks', high(2800), 3, ['▲'], '#d6d3d1'),
        ]),
        T('BST_FENS', 'Fen Wilds', 'wetland', '#4e8a35', ['ψ', '≋'], [
            S('Croc Fen', None, 2, ['ψ', '≋']),
            S('Heron Marsh', RIVER, 2, ['ψ'], '#5a9640'),
        ]),
        T('BST_APEX', 'Apex Hunting Grounds', 'forest', '#14532d', ['♣', '⚔'], [
            S('Predator Range', None, 2, ['♣', '⚔']),
            S('Bone-Strewn Thicket', None, 1, ['†', '♣'], '#11482a'),
        ], perilous=True,
            desc='Territory of the greatest predators; trespassers are prey.',
            adjs=['Blood-Scented', 'Hungry', 'Stalking', 'Savage'],
            nouns=['Apex Den', 'Kill Site', 'Bone Tree', 'Animal Lord\'s Lair']),
        T('BST_PRIMORDIAL', 'Primordial Thicket', 'forest', '#0f3d22', ['ψ', '♣'], [
            S('Primordial Thicket', None, 2, ['ψ', '♣']),
            S('Dawn-Age Swamp-Wood', adj('wetland'), 2, ['ψ', '≋'], '#0d3520'),
        ], perilous=True,
            desc='Ancient, near-impenetrable growth where prehistoric beasts still roam.',
            adjs=['Primordial', 'Impenetrable', 'Ancient', 'Colossal'],
            nouns=['Dinosaur Wallow', 'Titan Nest', 'Elder Tree', 'Lost Druid Camp']),
    ]
    return _plane(
        'beastlands', 'The Beastlands', 'Krigala (first layer)',
        'The Land of Beasts: untamed forest, jungle, plain and marsh where animals and beasts reign. Krigala '
        'basks in eternal daylight, and the River Oceanus flows through. Chaotic good; the animal lords.',
        terr,
        settlements=[('Ranger Lodge', 3), ('Druid Circle', 2), ('Treetop Village', 3), ('Hunter\'s Camp', 3),
                     ('Petitioner Den', 2)],
        capital='Ranger Lodge',
        factions=['Animal Lords', 'Druid Circles', 'Beastlands Rangers', 'Werebear Clans'],
        name_words=(['Elk', 'Fang', 'Hawk', 'Bear', 'Stag', 'Lion', 'Otter', 'Boar', 'Wolf', 'Owl'],
                    ['den', 'run', 'lodge', 'brake', 'hollow', 'leap', 'crossing', 'tree'], ''),
        adj_words=['Wild', 'Untamed', 'Savage', 'Green', 'Thundering', 'Feral', 'Sunlit'],
        nouns={'flat': ['Watering Hole', 'Herd Trail', 'Totem Stone'], 'forest': ['Great Tree', 'Den', 'Grove'],
               'hill': ['Den', 'Cave'], 'mountain': ['Eyrie', 'Cavern'], 'wetland': ['Wallow', 'Nest'],
               'lake': ['Watering Lake Isle'], 'any': ['Totem', 'Den']},
        river_names=(['the {a} Run'], {'a': ['Thundering', 'Otter', 'Green', 'Clear', 'Swift']}),
        climate=24,
    )


def _arborea():
    terr = [
        T('ARB_GLADES', 'Olympian Glades', 'flat', '#b9e88a', ['·', '✿'], [
            S('Sunlit Glade', None, 2, ['✿', '·']),
            S('Olive Groves', NEAR_TOWN, 3, ['♣', '·'], '#a8d878'),
            S('Revel Lawn', None, 1, ['✿'], '#c7f09a'),
        ]),
        T('ARB_FOREST', 'Towering Forest', 'forest', '#1d7a43', ['♣', '♣'], [
            S('Towering Forest', None, 2, ['♣', '♣']),
            S('Eladrin Woodland', None, 1.5, ['♣', '✦'], '#22874b'),
        ]),
        T('ARB_HILLS', 'Vineyard Hills', 'hill', '#b99a5f', ['◠', '♣'], [
            S('Vineyard Hills', None, 2, ['◠', '♣']),
            S('Rocky Hillsides', steep(250), 2, ['∩'], '#a8894f'),
        ]),
        T('ARB_HEIGHTS', 'Olympian Heights', 'mountain', '#9b948d', ['▲'], [
            S('Olympian Heights', None, 2, ['▲']),
            S('Cloud-Wreathed Summit', high(2800), 3, ['▲'], '#e7e5e4', '#fef9c3'),
        ]),
        T('ARB_SPRINGS', 'Nymph Springs', 'wetland', '#5aaa6a', ['ψ', '~'], [
            S('Nymph Springs', None, 2, ['~', 'ψ']),
            S('Reed Delta', COAST, 3, ['ψ', '≈'], '#64b273'),
        ]),
        T('ARB_REVEL', 'Revel Groves (Bacchanal)', 'forest', '#7e22ce', ['♣', '✿'], [
            S('Endless Bacchanal', None, 2, ['✿', '♣']),
            S('Maenad Thicket', None, 1, ['†', '✿'], '#6b21a8'),
        ], perilous=True,
            desc='Wild revels that never end; joining is easy, leaving is not.',
            adjs=['Frenzied', 'Wine-Soaked', 'Ecstatic', 'Reckless'],
            nouns=['Revel Circle', 'Satyr Camp', 'Wine Spring', 'Torn Pavilion']),
        T('ARB_STORM', 'Storm-Lashed Heights', 'hill', '#475569', ['∩', '✶'], [
            S('Storm-Lashed Heights', None, 2, ['∩', '✶']),
            S('Thunder Crags', high(900), 2, ['▲', '✶'], '#3b4757'),
        ], perilous=True,
            desc='Arborea is a plane of extremes; here its passions show as violent weather.',
            adjs=['Storm-Lashed', 'Thundering', 'Wind-Torn', 'Furious'],
            nouns=['Lightning Tree', 'Shattered Temple', 'Storm Giant Ruin', 'Hero\'s Grave']),
    ]
    return _plane(
        'arborea', 'Arborea', 'Olympus (first layer)',
        'The Olympian Glades: a plane of passion and extremes, with towering forests, wild seas and Mount '
        'Olympus itself. Chaotic good; the eladrin and the Olympian powers.',
        terr,
        settlements=[('Elven Village', 3), ('Eladrin Court', 1), ('Temple-Town', 2), ('Revel Hall', 2),
                     ('Hero\'s Shrine', 2)],
        capital='Temple-City',
        factions=['Society of Sensation (Sensates)', 'Eladrin Courts', 'Olympian Faithful', 'Maenads of the Revel'],
        name_words=(['Thal', 'Kal', 'Ar', 'Ely', 'Del', 'Ner', 'Hel', 'Myr', 'Pyl', 'Zan'],
                    ['assa', 'ia', 'os', 'ene', 'ion', 'ara', 'ope'], ''),
        adj_words=['Passionate', 'Golden', 'Heroic', 'Wild', 'Verdant', 'Glorious', 'Fey'],
        nouns={'flat': ['Temple', 'Hero\'s Tomb', 'Amphitheatre', 'Olive Shrine'],
               'forest': ['Eladrin Bower', 'Dryad Tree', 'Grove'], 'hill': ['Vineyard Shrine', 'Oracle'],
               'mountain': ['Temple of the Heights', 'Cavern'], 'wetland': ['Nymph Spring'],
               'lake': ['Island Temple'], 'ocean': ['Sea Cave', 'Islet', 'Wreck'], 'any': ['Shrine']},
        ocean=True, ocean_default=True, ocean_name='Wine-Dark Sea',
        river_names=(['the {a} River'], {'a': ['Laughing', 'Golden', 'Wild', 'Singing']}),
        climate=20,
    )


def _ysgard():
    terr = [
        T('YSG_BATTLE', 'Battle Plains', 'flat', '#b7c98a', ['·', '⚔'], [
            S('Battle Plains', None, 2, ['·', '⚔']),
            S('Steading Fields', NEAR_TOWN, 3, ['≡'], '#c4d494'),
        ]),
        T('YSG_PINES', 'Pine Forest', 'forest', '#1f5a3a', ['♠'], [
            S('Pine Forest', None, 2, ['♠']),
            S('Snowbound Pines', cold(0), 3, ['♠', '❄'], '#2c6248'),
        ]),
        T('YSG_EARTHBERG', 'Earthberg Highlands', 'hill', '#8f7a5a', ['∩', '◇'], [
            S('Earthberg Highlands', None, 2, ['∩']),
            S('Drifting Earthberg', None, 1, ['◇', '∩'], '#9b8665'),
        ]),
        T('YSG_PEAKS', 'Mighty Peaks', 'mountain', '#7d7a78', ['▲'], [
            S('Mighty Peaks', None, 2, ['▲']),
            S('Glacier Crowns', high(2500), 3, ['▲', '❄'], '#e2e8f0'),
        ]),
        T('YSG_BOG', 'Fjord Bogs', 'wetland', '#5c7a4a', ['≋'], [
            S('Peat Bog', None, 2, ['≋']),
            S('Fjord Shallows', COAST, 3, ['≈', 'ψ'], '#577a56'),
        ]),
        T('YSG_FELLS', 'Frost Fells', 'cold', '#dbe7ef', ['❄'], [
            S('Frost Fells', None, 2, ['❄', '∩']),
            S('Ice Fields', None, 1, ['❆'], '#eef5fa'),
        ]),
        T('YSG_ETERNAL', 'Eternal Battlefield', 'flat', '#9f3a3a', ['⚔', '⚔'], [
            S('Field of the Einheriar', None, 2, ['⚔', '⚔']),
            S('Spear-Forest Ground', None, 1, ['†', '⚔'], '#8f3333'),
        ], perilous=True,
            desc='Slain warriors fight here forever and rise again each dawn to fight once more.',
            adjs=['Glorious', 'Blood-Soaked', 'Endless', 'Clamorous'],
            nouns=['Fallen Banner', 'Shield Wall', 'Hero\'s Barrow', 'Valkyrie Perch']),
        T('YSG_RIFT', 'Earthberg Rift', 'mountain', '#4b3f33', ['◇', '▲'], [
            S('Rift Over the Earth-Rivers', None, 2, ['◇']),
            S('Crumbling Earthberg Edge', None, 1, ['◇', '▲'], '#41362c'),
        ], perilous=True,
            desc='Gaps between drifting earthbergs, falling away to Ysgard\'s rivers of earth.',
            adjs=['Crumbling', 'Plunging', 'Drifting', 'Shattered'],
            nouns=['Rope Bridge', 'Collapsed Hall', 'Giant\'s Leap', 'Broken Earthberg']),
    ]
    return _plane(
        'ysgard', 'Ysgard', 'Ysgard (first layer)',
        'The Heroic Domains: vast earthbergs drift over rivers of earth, and slain warriors fight endless '
        'battles, rising again each dawn. Chaotic good-neutral; einheriar, bariaur and the Norse powers.',
        terr,
        settlements=[('Longhouse Steading', 4), ('Mead Hall', 2), ('Einheriar Camp', 2), ('Forge-Hold', 1),
                     ('Bariaur Encampment', 2)],
        capital='Mead Hall',
        factions=['The Fated (Heartless)', 'Einheriar', 'Bariaur Herds', 'Valkyries'],
        name_words=(['Ulf', 'Thor', 'Rag', 'Grim', 'Bjorn', 'Hrafn', 'Sig', 'Ein', 'Vig', 'Hald'],
                    ['heim', 'stad', 'vik', 'garth', 'hall', 'holm', 'fell', 'gard'], ''),
        adj_words=['Heroic', 'Frost-Rimed', 'Glorious', 'Mighty', 'Wind-Torn', 'Ancient', 'Valiant'],
        nouns={'flat': ['Battle Cairn', 'Rune-Stone', 'Shield Ring'], 'forest': ['Hunting Lodge', 'Sacred Ash'],
               'hill': ['Barrow', 'Hill Fort'], 'mountain': ['Dwarf Forge', 'Giant Cave'],
               'wetland': ['Bog Offering Site'], 'cold': ['Frost Cairn', 'Ice Cave'],
               'lake': ['Island Hall'], 'ocean': ['Longship Wreck', 'Sea Cave'], 'any': ['Rune-Stone']},
        ocean=True, ocean_default=False, ocean_name='Fjord Sea',
        river_names=(['the {a} River'], {'a': ['Roaring', 'Iron', 'Grey', 'Raven', 'Frost']}),
        climate=6,
    )


def _limbo():
    terr = [
        T('LIM_CHURN', 'Chaos-Stuff Churn', 'chaos', '#7c3aed', ['✶', '≋'], [
            S('Chaos-Stuff Churn', None, 2, ['✶', '≋']),
            S('Shifting Colour-Storm', None, 1, ['✶'], '#8b5cf6'),
        ]),
        T('LIM_MAELSTROM', 'Elemental Maelstrom', 'chaos', '#db2777', ['♨', '≋'], [
            S('Fire-and-Ice Swirl', None, 2, ['♨', '❄']),
            S('Lightning Squall', None, 1, ['✶', '≋'], '#e11d48'),
        ]),
        T('LIM_ISLAND', 'Githzerai-Stabilized Island', 'flat', '#a78bfa', ['·', '⁂'], [
            S('Willed Island', None, 2, ['⁂', '·']),
            S('Monastery Terraces', NEAR_TOWN, 3, ['≡', '⁂'], '#b9a2fb'),
        ], habitable=1.0),
        T('LIM_EARTH', 'Drifting Earth-Chunks', 'hill', '#92400e', ['◇', '∩'], [
            S('Tumbling Boulders', None, 2, ['◇', '∩']),
            S('Floating Crag', None, 1, ['▲', '◇'], '#7c350c'),
        ], habitable=0.2),
        T('LIM_WATER', 'Boiling Water-Globes', 'chaos', '#0ea5e9', ['≈', '◦'], [
            S('Drifting Water-Globes', None, 2, ['◦', '≈']),
            S('Steam Clouds', None, 1, ['~'], '#38bdf8'),
        ]),
        T('LIM_SLAAD', 'Slaad Breeding Grounds', 'chaos', '#16a34a', ['☠', '✶'], [
            S('Slaad Spawning Mire', None, 2, ['☠', '≋']),
            S('Croaking Chaos', None, 1, ['✶', '☠'], '#15803d'),
        ], perilous=True,
            desc='Where the slaadi breed in the raw chaos; an infestation waiting to happen.',
            adjs=['Croaking', 'Writhing', 'Spawning', 'Chaotic'],
            nouns=['Slaad Hatchery', 'Spawning Stone', 'Slaad Lord\'s Lair', 'Egg Clutch']),
        T('LIM_RAW', 'Raw Chaos', 'chaos', '#f43f5e', ['✶', '✶'], [
            S('Unshaped Chaos', None, 2, ['✶', '✶']),
            S('Mind-Rending Flux', None, 1, ['✶', '◎'], '#e11d48'),
        ], perilous=True,
            desc='Chaos so wild that even a disciplined mind struggles to hold it still.',
            adjs=['Unshaped', 'Screaming', 'Formless', 'Mind-Rending'],
            nouns=['Flux Vortex', 'Shattered Island', 'Lost Githzerai Cell', 'Chaos Rift']),
    ]
    return _plane(
        'limbo', 'Limbo', 'the Ever-Changing Chaos',
        'A roiling soup of fire, water, earth and air with no fixed form unless a mind wills it to be still. '
        'Githzerai hold stabilized islands; slaadi breed in the chaos. Chaotic neutral. Terrain here is '
        'scattered and unstable, and normal water courses do not exist.',
        terr,
        settlements=[('Githzerai Monastery', 3), ('Githzerai Fortress', 2), ('Stabilized Enclave', 3),
                     ('Xaositect Commune', 1)],
        capital='Githzerai Monastery',
        factions=['Githzerai (followers of Zerthimon)', 'Slaadi', 'Xaositects (Chaosmen)', 'Chaos-Shapers'],
        name_words=(['Zer', 'Kth', 'Vrah', 'Sha', 'Tlor', 'Gith', 'Mek', 'Rrak'],
                    ["'ash", 'kt', 'ivor', "'ul", 'zai', 'thar'], ''),
        adj_words=['Shifting', 'Willed', 'Unstable', 'Swirling', 'Kaleidoscopic', 'Chaotic'],
        nouns={'flat': ['Meditation Stone', 'Anchor-Shrine', 'Githzerai Cell'], 'any': ['Chaos Rift', 'Drifting Ruin',
                                                                                         'Elemental Pocket']},
        landmarks=[("Shra'kt'lor (githzerai fortress-city)", ('flat', 'chaos'))],
        hydrology=False, ocean=False, lake=False, river=False,
        perilous_label='Perilous reaches (raw chaos)',
        climate=15,
    )


def _pandemonium():
    terr = [
        T('PAN_TUNNELS', 'Wind-Scoured Tunnels', 'flat', '#57534e', ['~', '◓'], [
            S('Wind-Scoured Tunnels', None, 2, ['~', '◓']),
            S('Moaning Galleries', None, 1, ['~'], '#615c57'),
        ]),
        T('PAN_CAVERNS', 'Vast Caverns', 'flat', '#44403c', ['◓', '·'], [
            S('Vast Cavern', None, 2, ['◓']),
            S('Stalactite Hall', None, 1.5, ['▾', '◓'], '#4a4541'),
        ]),
        T('PAN_FUNGUS', 'Fungal Grottoes', 'forest', '#4d6b23', ['♣', 'ψ'], [
            S('Fungus Forest', None, 2, ['♣', 'ψ']),
            S('Glow-Cap Grotto', RIVER, 2, ['ψ', '✶'], '#577a28'),
        ]),
        T('PAN_CHASM', 'Chasm Heights', 'mountain', '#292524', ['▲', '∨'], [
            S('Chasm Heights', None, 2, ['▲', '∨']),
            S('Spiral Shaft', steep(600), 2, ['◎', '▲'], '#1c1917'),
        ]),
        T('PAN_DRIP', 'Dripping Galleries', 'wetland', '#3f5a2a', ['≋', '~'], [
            S('Dripping Gallery', None, 2, ['≋', '~']),
            S('Slime Pools', None, 1, ['≋'], '#365024'),
        ]),
        T('PAN_GALE', 'Howling Gale Shafts', 'hill', '#a8a29e', ['~', '~'], [
            S('Howling Shaft', None, 2, ['~', '~']),
            S('Madness Wind Tunnel', None, 1, ['~', '⚠'], '#b8b2ae'),
        ], perilous=True,
            desc='Winds so loud and constant that they drive the unwary mad.',
            adjs=['Howling', 'Shrieking', 'Maddening', 'Gibbering'],
            nouns=['Madman\'s Warren', 'Wind-Mad Hermitage', 'Ear-Stopped Shrine', 'Scream Shaft']),
        T('PAN_DARK', 'Lightless Depths', 'flat', '#0c0a09', ['●', '◓'], [
            S('Lightless Depths', None, 2, ['●']),
            S('Silent Dark', None, 1, ['●', '·'], '#1c1917'),
        ], perilous=True,
            desc='Lightless tunnels where things that hate the light make their lairs.',
            adjs=['Lightless', 'Silent', 'Smothering', 'Endless'],
            nouns=['Lair', 'Lost Expedition', 'Bleaker Asylum Ruin', 'Echo Pit']),
    ]
    return _plane(
        'pandemonium', 'Pandemonium', 'Pandesmos (first layer)',
        'The Windswept Depths: an endless maze of tunnels and caverns through solid rock, scoured by howling '
        'winds that drive the unwary mad. Chaotic evil-neutral. This map shows a cavern network; heights '
        'are measured inside the rock.',
        terr,
        settlements=[('Wind-Shelter', 3), ('Cavern-Hold', 2), ('Exile Camp', 3), ('Cult Grotto', 1),
                     ('Hermit\'s Warren', 2)],
        capital='Wind-Shelter',
        factions=['Bleak Cabal (Bleakers)', 'Exiled Cultists', 'Wind-Mad Hermits', 'Cavern Scavengers'],
        name_words=(['Moan', 'Howl', 'Echo', 'Gust', 'Dark', 'Hollow', 'Drip', 'Screech'],
                    ['hole', 'hold', 'warren', 'den', 'deep', 'nook'], ''),
        adj_words=['Howling', 'Echoing', 'Lightless', 'Wind-Worn', 'Maddening', 'Dripping'],
        nouns={'flat': ['Wind-Break', 'Abandoned Camp', 'Carved Shrine'], 'forest': ['Fungus Farm', 'Spore Grotto'],
               'mountain': ['Shaft', 'Ledge Camp'], 'wetland': ['Drip Pool'], 'lake': ['Cavern Isle'],
               'any': ['Tunnel Shrine', 'Lost Camp']},
        lake_name='Cavern Lake', lake_color='#1e3a5f', river_label='Underground River', river_color='#3b6ea5',
        river_names=(['the {a} Underriver'], {'a': ['Black', 'Moaning', 'Cold', 'Echoing']}),
        lake_names=(['the {a} Cavern Lake'], {'a': ['Black', 'Still', 'Echoing', 'Cold']}),
        lake_subtypes=[S('Cavern Lake', None, 2, ['≈']), S('Still Pool', SMALL_LAKE, 3, ['∘'], '#244a75')],
        perilous_label='Perilous reaches (madness winds)',
        climate=8,
    )


def _abyss():
    terr = [
        T('ABY_BARRENS', 'Blasted Barrens', 'flat', '#6b4f3a', ['∴', '·'], [
            S('Blasted Barrens', None, 2, ['∴', '·']),
            S('Slave-Road Wastes', NEAR_TOWN, 2, ['≡', '∴'], '#735542'),
        ]),
        T('ABY_PORTALS', 'Portal-Pocked Plain', 'flat', '#5c4033', ['◎', '·'], [
            S('Portal-Pocked Plain', None, 2, ['◎', '·']),
            S('Pit Field', None, 1.5, ['●', '◎'], '#4f372c'),
        ]),
        T('ABY_RIDGES', 'Jagged Ridges', 'hill', '#57534e', ['∩', '◭'], [
            S('Jagged Ridges', None, 2, ['◭', '∩']),
            S('Razor Hills', steep(300), 2, ['◭'], '#4b4743'),
        ]),
        T('ABY_ASH', 'Ash Dunes', 'dry', '#78716c', ['∽', '∴'], [
            S('Ash Dunes', None, 2, ['∽']),
            S('Cinder Flats', gentle(80), 1.5, ['∴'], '#6d6762'),
        ]),
        T('ABY_RAZORVINE', 'Razorvine Thickets', 'forest', '#3f3f46', ['†', '♣'], [
            S('Razorvine Thicket', None, 2, ['†', '†']),
            S('Fleshwood Copse', None, 1, ['†', '♣'], '#4a3540'),
        ]),
        T('ABY_MIRES', 'Ichor Mires', 'wetland', '#4a044e', ['≋', '☠'], [
            S('Ichor Mire', None, 2, ['≋']),
            S('Boiling Bog', None, 1, ['≋', '♨'], '#5b0a5f'),
        ]),
        T('ABY_RIFTS', 'Layer-Rift Fields', 'flat', '#9f1239', ['◎', '◎'], [
            S('Layer-Rift Field', None, 2, ['◎', '◎']),
            S('Yawning Descent', None, 1, ['●', '◎'], '#881337'),
        ], perilous=True,
            desc='Gaping portals to deeper layers of the infinite Abyss; things climb out.',
            adjs=['Yawning', 'Screaming', 'Bottomless', 'Unholy'],
            nouns=['Portal to a Deeper Layer', 'Demon Lord\'s Gate', 'Rift Fortress', 'Abyssal Maw']),
        T('ABY_BONES', 'Bone Wastes', 'dry', '#d6d3d1', ['✝', '☠'], [
            S('Bone Wastes', None, 2, ['✝', '☠']),
            S('Blood War Graveyard', None, 1, ['⚔', '✝'], '#c7c2bf'),
        ], perilous=True,
            desc='Fields of bones left by endless battles of the Blood War.',
            adjs=['Bone-Strewn', 'Bleached', 'Haunted', 'Grisly'],
            nouns=['Bone Fortress', 'Ossuary', 'Mass Grave', 'Skull Throne']),
    ]
    return _plane(
        'abyss', 'The Abyss', 'the Plain of Infinite Portals (first layer)',
        'The Infinite Layers of chaos and evil. The first layer is a desolate, pitted plain full of portals to '
        'deeper layers, dotted with tanar\'ri fortresses and ruins. Chaotic evil; the River Styx winds through.',
        terr,
        settlements=[('Demon Fortress', 2), ('Slave Pit', 2), ('Ruined Fortress-City', 1), ('Cult Enclave', 2),
                     ('Warband Camp', 3), ('Mercenary Outpost', 2)],
        capital='Fortified Portal Camp',
        factions=["Tanar'ri Warbands", 'Demon Lord Cultists', 'Blood War Legions', 'Yugoloth Mercenaries'],
        name_words=(['Grax', 'Mor', 'Vel', 'Zhar', 'Kul', 'Ur', 'Skar', 'Nex', 'Bael', 'Gor'],
                    ['oth', 'ix', 'gul', 'esh', 'mor', 'zar', 'ath', 'un', 'rax'], ''),
        adj_words=['Blasted', 'Screaming', 'Defiled', 'Unholy', 'Blood-Soaked', 'Ruined', 'Chaotic'],
        nouns={'flat': ['Slave Pen', 'Demon Shrine', 'Ruined Fortress', 'Portal'],
               'forest': ['Razorvine Maze', 'Hanging Tree'], 'hill': ['Ridge Fort', 'Lair'],
               'dry': ['Buried Fortress', 'Ash Pit'], 'wetland': ['Ichor Pool', 'Spawning Pit'],
               'lake': ['Foul Isle'], 'any': ['Portal', 'Ruin']},
        lake_name='Foul Pool', lake_color='#4c1d3a', river_label='River', river_color='#4b5d6e',
        river_names=(['the {a} Tributary of the Styx'], {'a': ['Black', 'Bloody', 'Foul', 'Screaming']}),
        lake_names=(['the {a} Pool'], {'a': ['Foul', 'Bloody', 'Black', 'Boiling']}),
        lake_subtypes=[S('Foul Pool', None, 2, ['≈']), S('Boiling Pit-Lake', None, 1, ['♨'], '#5b1d3a')],
        climate=30,
    )


def _carceri():
    terr = [
        T('CAR_BOGS', 'Sucking Bogs', 'wetland', '#3f4f2a', ['≋', 'ψ'], [
            S('Sucking Bog', None, 2, ['≋']),
            S('Mosquito Fen', RIVER, 2, ['ψ', '≋'], '#465a2e'),
        ]),
        T('CAR_MOORS', 'Dismal Moors', 'flat', '#5b5340', ['∵', '·'], [
            S('Dismal Moor', None, 2, ['∵']),
            S('Prisoner Tracks', NEAR_TOWN, 2, ['≡', '∵'], '#655c47'),
        ]),
        T('CAR_WOODS', 'Mire Woods', 'forest', '#2f3b2a', ['♠', '≋'], [
            S('Mire Wood', None, 2, ['♠', '≋']),
            S('Hanging Moss Wood', None, 1, ['†', '♠'], '#36432f'),
        ]),
        T('CAR_HILLS', 'Brooding Hills', 'hill', '#6b5b4b', ['∩'], [
            S('Brooding Hills', None, 2, ['∩']),
            S('Cairn-Strewn Hills', None, 1, ['∩', '⚱'], '#625344'),
        ]),
        T('CAR_PEAKS', 'Titan Peaks', 'mountain', '#5c4033', ['▲'], [
            S('Titan Peaks', None, 2, ['▲']),
            S('Chained Summit', high(2500), 2, ['▲', '†'], '#523a2e'),
        ]),
        T('CAR_RIM', 'Orb Rim (Red Void Edge)', 'hill', '#b91c1c', ['◎', '∩'], [
            S('Orb Rim', None, 2, ['◎']),
            S('Red Void Overlook', None, 1, ['◎', '▲'], '#991b1b'),
        ], perilous=True,
            desc='The edge of the prison-orb, falling away into the red void between orbs.',
            adjs=['Crimson', 'Plunging', 'Vertiginous', 'Desolate'],
            nouns=['Void Ledge', 'Escapee Camp', 'Broken Tether', 'Watch of the Jailers']),
        T('CAR_GEHRELETH', 'Gehreleth Hunting Fens', 'wetland', '#365314', ['≋', '☠'], [
            S('Gehreleth Fens', None, 2, ['≋', '☠']),
            S('Rotting Lairs', None, 1, ['◓', '☠'], '#2f4711'),
        ], perilous=True,
            desc='Hunting grounds of the gehreleths, the plane\'s native fiends.',
            adjs=['Rotting', 'Treacherous', 'Fly-Blown', 'Lurking'],
            nouns=['Gehreleth Lair', 'Bone Mound', 'Drowned Cell', 'Traitor\'s Grave']),
    ]
    return _plane(
        'carceri', 'Carceri', 'Othrys (first layer)',
        'The Tarterian Depths: a prison plane of orbs floating in red air. Othrys is a land of bogs, moors '
        'and brooding mountains where the titans were imprisoned. Neutral evil with a chaotic bent; gehreleths. '
        'The River Styx winds through.',
        terr,
        settlements=[('Exiles\' Camp', 3), ('Prison-Town', 2), ('Warden Tower', 2), ('Titan Cult Shrine', 1),
                     ('Bog Hovels', 3)],
        capital='Exiles\' Camp',
        factions=['Gehreleths', 'Titan Cults', 'Exiles and Escapees', 'Jailer-Wardens'],
        name_words=(['Chain', 'Rot', 'Mire', 'Grim', 'Lock', 'Murk', 'Fetter', 'Bleak'],
                    ['hold', 'mire', 'cell', 'hollow', 'ditch', 'watch'], ''),
        adj_words=['Rotting', 'Dismal', 'Imprisoned', 'Treacherous', 'Fetid', 'Forsaken'],
        nouns={'flat': ['Prison Ruin', 'Gibbet', 'Escape Tunnel'], 'wetland': ['Drowned Cell', 'Bog Shrine'],
               'forest': ['Hanging Tree'], 'hill': ['Cairn', 'Hidden Cave'], 'mountain': ['Titan\'s Cave'],
               'lake': ['Island Gaol'], 'any': ['Ruin']},
        landmarks=[('Prison of a Titan', ('mountain', 'hill'))],
        lake_name='Stagnant Mere', lake_color='#3f5248', river_color='#4b5d6e',
        river_names=(['the {a} Tributary of the Styx'], {'a': ['Slow', 'Black', 'Rotting', 'Sullen']}),
        lake_names=(['the {a} Mere'], {'a': ['Stagnant', 'Black', 'Sullen', 'Fetid']}),
        climate=14,
    )


def _graywaste():
    terr = [
        T('GRY_PLAINS', 'Ashen Plains', 'flat', '#9ca3af', ['·', '∴'], [
            S('Ashen Plains', None, 2, ['·']),
            S('Gray Grassland', None, 1, ['˙', '·'], '#a3a8b0'),
        ]),
        T('GRY_WOODS', 'Dead Woods', 'forest', '#6b7280', ['†', '♠'], [
            S('Dead Woods', None, 2, ['†']),
            S('Gray Pines', None, 1, ['♠'], '#727884'),
        ]),
        T('GRY_HILLS', 'Gray Hills', 'hill', '#8b8f96', ['∩'], [
            S('Gray Hills', None, 2, ['∩']),
            S('Barrow Hills', None, 1, ['∩', '⚱'], '#81858c'),
        ]),
        T('GRY_PEAKS', 'Barren Peaks', 'mountain', '#4b5563', ['▲'], [
            S('Barren Peaks', None, 2, ['▲']),
            S('Fog-Shrouded Summit', high(2600), 2, ['▲', '~'], '#5b6473'),
        ]),
        T('GRY_FENS', 'Gray Fens', 'wetland', '#71717a', ['≋'], [
            S('Gray Fens', None, 2, ['≋']),
            S('Mist Marsh', None, 1, ['~', '≋'], '#7a7a83'),
        ]),
        T('GRY_DESPAIR', 'Despair Wastes (Color-Drained)', 'flat', '#d4d4d8', ['·', '·'], [
            S('Color-Drained Waste', None, 2, ['·']),
            S('Field of the Listless', None, 1, ['·', '⚱'], '#c8c8cd'),
        ], perilous=True,
            desc='The Waste drains colour and passion; those who linger lose the will to leave.',
            adjs=['Listless', 'Colorless', 'Forgotten', 'Hopeless'],
            nouns=['Abandoned Camp', 'Statue of the Listless', 'Gray Shrine', 'Forgotten Grave']),
        T('GRY_KILLING', 'Yugoloth Killing Fields', 'hill', '#3f3f46', ['⚔', '∩'], [
            S('Killing Fields', None, 2, ['⚔']),
            S('Mercenary Graveyard', None, 1, ['⚱', '⚔'], '#36363c'),
        ], perilous=True,
            desc='Battlefields where yugoloth mercenaries sell their blades in the Blood War.',
            adjs=['Mercenary', 'Bloodstained', 'Ravaged', 'Grim'],
            nouns=['Yugoloth War-Tower', 'Contract Stone', 'Mass Grave', 'Night Hag Market']),
    ]
    return _plane(
        'graywaste', 'The Gray Waste of Hades', 'Oinos (first layer)',
        'The Gray Waste: a colourless, joyless land that drains passion; visitors who linger become apathetic. '
        'Oinos holds yugoloth strongholds and the Tower of Khin-Oin. Neutral evil; the River Styx winds through.',
        terr,
        settlements=[('Mercenary Camp', 3), ('Yugoloth Citadel', 1), ('Hag Covenstead', 2), ('Despair-Town', 2),
                     ('Ruined Village', 3)],
        capital='Mercenary Camp',
        factions=['Yugoloths', 'Night Hag Coveys', 'Mercenary Companies', 'Bleak Cabal (Bleakers)'],
        name_words=(['Ash', 'Dreary', 'Murk', 'Pallid', 'Gloam', 'Dun', 'Sorrow', 'Bleak'],
                    ['hold', 'mire', 'watch', 'reach', 'rest', 'hollow'], ''),
        adj_words=['Gray', 'Listless', 'Colorless', 'Dreary', 'Joyless', 'Forgotten'],
        nouns={'flat': ['Gray Shrine', 'Ruined Hamlet', 'Hag\'s Hut'], 'forest': ['Dead Grove', 'Gallows Tree'],
               'hill': ['Barrow', 'Watch Fort'], 'mountain': ['Yugoloth Aerie', 'Cave'],
               'wetland': ['Mist Pool'], 'lake': ['Gray Isle'], 'any': ['Ruin']},
        landmarks=[('The Wasting Tower of Khin-Oin', ('flat', 'hill'))],
        lake_name='Gray Mere', lake_color='#6b7280', river_color='#4b5563',
        river_names=(['the {a} Tributary of the Styx'], {'a': ['Gray', 'Silent', 'Listless', 'Sullen']}),
        lake_names=(['the {a} Mere'], {'a': ['Gray', 'Still', 'Joyless', 'Leaden']}),
        lake_subtypes=[S('Gray Mere', None, 2, ['≈']), S('Leaden Pool', SMALL_LAKE, 3, ['∘'], '#707782')],
        climate=10,
    )


def _gehenna():
    terr = [
        T('GEH_CINDER', 'Cinder Slopes', 'hill', '#7c2d12', ['∴', '∩'], [
            S('Cinder Slope', None, 2, ['∴', '∩']),
            S('Ash-Fall Slope', None, 1.5, ['∴'], '#6f2a12'),
        ]),
        T('GEH_SCREE', 'Scree Slopes', 'hill', '#57534e', ['∩', '·'], [
            S('Scree Slope', None, 2, ['∩', '·']),
            S('Landslide Gully', steep(300), 2, ['∨'], '#4b4743'),
        ]),
        T('GEH_CRAGS', 'Obsidian Crags', 'mountain', '#1c1917', ['▲', '◭'], [
            S('Obsidian Crags', None, 2, ['◭', '▲']),
            S('Glassy Spires', high(2600), 2, ['▲'], '#292524', '#fca5a5'),
        ]),
        T('GEH_VENTS', 'Smoldering Vents', 'dry', '#b45309', ['♨', '∴'], [
            S('Smoldering Vents', None, 2, ['♨']),
            S('Sulfur Crust', None, 1.5, ['∴', '♨'], '#a16207'),
        ]),
        T('GEH_SEEPS', 'Sulfur Seeps', 'wetland', '#a16207', ['≋', '♨'], [
            S('Sulfur Seep', None, 2, ['≋', '♨']),
            S('Scalding Mud', None, 1, ['≋'], '#92400e'),
        ], elev=(40, 1200, 300)),
        T('GEH_LAVA', 'Lava Torrents', 'dry', '#ea580c', ['≋', '♨'], [
            S('Lava Torrent', None, 2, ['≋', '♨'], None, '#fde047'),
            S('Cooling Crust', None, 1, ['∴', '♨'], '#c2410c'),
        ], perilous=True,
            desc='Rivers of molten rock pour down the mountainside.',
            adjs=['Molten', 'Searing', 'Smoking', 'Incandescent'],
            nouns=['Lava Forge', 'Burned Bridge', 'Obsidian Tomb', 'Fire Shrine']),
        T('GEH_CALDERA', 'Caldera Rims', 'mountain', '#991b1b', ['▲', '♨'], [
            S('Caldera Rim', None, 2, ['▲', '♨']),
            S('Erupting Cone', None, 1, ['▲', '✶'], '#7f1d1d', '#fde047'),
        ], perilous=True,
            desc='Volcanic craters that erupt without warning.',
            adjs=['Erupting', 'Choking', 'Blistering', 'Ashen'],
            nouns=['Caldera Fortress', 'Smoking Pit', 'Yugoloth Forge', 'Cinder Throne']),
    ]
    return _plane(
        'gehenna', 'Gehenna', 'Khalas (first layer)',
        'The Bleak Eternity: four volcanic mountain-layers with no level ground anywhere, only slopes of ash, '
        'cinder and lava. Neutral evil with a lawful bent; the yugoloths. The River Styx winds down the slopes. '
        'Heights on this map climb steadily, because Gehenna has no flat land.',
        terr,
        settlements=[('Yugoloth Fortress', 2), ('Forge-Citadel', 2), ('Cliffside Warren', 3),
                     ('Mercenary Outpost', 3)],
        capital='Mercenary Outpost',
        factions=['Yugoloth Mercenaries', 'Arcanaloth Conclave', 'Blood War Recruiters', 'Forge-Thralls'],
        name_words=(['Cinder', 'Ash', 'Slag', 'Smoke', 'Brim', 'Char', 'Soot', 'Ember'],
                    ['ledge', 'hold', 'forge', 'shelf', 'crag', 'cut'], ''),
        adj_words=['Smoldering', 'Ashen', 'Searing', 'Bleak', 'Sulfurous', 'Steep'],
        nouns={'hill': ['Ledge Fort', 'Ash Cave', 'Cliff Shrine'], 'mountain': ['Crag Forge', 'Obsidian Cave'],
               'dry': ['Vent Forge', 'Sulfur Mine'], 'wetland': ['Mud Pit'], 'lake': ['Boiling Isle'],
               'any': ['Forge', 'Ruin']},
        lake_name='Boiling Pool', lake_color='#7c4a2a', river_color='#4b5d6e',
        river_names=(['the {a} Tributary of the Styx'], {'a': ['Steaming', 'Black', 'Falling', 'Ashen']}),
        lake_names=(['the {a} Pool'], {'a': ['Boiling', 'Steaming', 'Sulfur']}),
        lake_subtypes=[S('Boiling Pool', None, 2, ['♨', '≈'])],
        tilt=3500.0, climate=34,
    )


def _baator():
    terr = [
        T('BAA_ROCK', 'Blasted Rockfields', 'flat', '#8b3a2b', ['∴', '·'], [
            S('Blasted Rockfield', None, 2, ['∴', '·']),
            S('Legion March-Road', NEAR_TOWN, 2, ['≡', '∴'], '#933f2f'),
        ]),
        T('BAA_BADLANDS', 'Shattered Badlands', 'dry', '#a0522d', ['⊓', '∴'], [
            S('Shattered Badlands', None, 2, ['⊓']),
            S('Fireball Craters', None, 1.5, ['○', '∴'], '#94492a'),
        ]),
        T('BAA_RIDGES', 'Jagged Ridges', 'hill', '#6b2d22', ['∩', '◭'], [
            S('Jagged Ridges', None, 2, ['◭', '∩']),
            S('Siege Trench Hills', NEAR_TOWN, 2, ['∩', '⚔'], '#62291f'),
        ]),
        T('BAA_CRAGS', 'Infernal Crags', 'mountain', '#3b1d17', ['▲'], [
            S('Infernal Crags', None, 2, ['▲']),
            S('Smoking Summits', high(2600), 2, ['▲', '♨'], '#4a241c', '#f97316'),
        ]),
        T('BAA_MIRES', 'Fetid Mires', 'wetland', '#3f2a1f', ['≋'], [
            S('Fetid Mire', None, 2, ['≋']),
            S('Tar Pits', None, 1, ['●', '≋'], '#2f1f17'),
        ]),
        T('BAA_FRONT', 'Blood War Front', 'flat', '#991b1b', ['⚔', '⚔'], [
            S('Blood War Front', None, 2, ['⚔', '⚔']),
            S('Siege Lines', None, 1, ['♜', '⚔'], '#7f1d1d'),
        ], perilous=True,
            desc='The front lines of the endless war between devils and demons.',
            adjs=['Embattled', 'Blood-Soaked', 'Shell-Torn', 'Infernal'],
            nouns=['Legion Bastion', 'Siege Engine Wreck', 'Corpse Field', 'War Machine Graveyard']),
        T('BAA_FIRE', 'Fireball Wastes', 'dry', '#f97316', ['✶', '∴'], [
            S('Fireball Wastes', None, 2, ['✶', '∴']),
            S('Glassed Craters', None, 1, ['○', '✶'], '#ea580c'),
        ], perilous=True,
            desc='Balls of fire streak down from the red sky here with terrible frequency.',
            adjs=['Burning', 'Glassed', 'Cratered', 'Scorching'],
            nouns=['Crater Shelter', 'Burned Caravan', 'Fire-Scarred Ruin', 'Shelter Pit']),
    ]
    return _plane(
        'baator', 'Baator (the Nine Hells)', 'Avernus (first layer)',
        'Avernus, first layer of the Nine Hells: a rocky, blasted battlefield of the Blood War beneath a red '
        'sky streaked with falling fireballs. Lawful evil; the baatezu (devils). The River Styx winds across it.',
        terr,
        settlements=[('Infernal Citadel', 2), ('Warcamp', 3), ('Slave Pens', 2), ('Bastion', 2),
                     ('Fortified Refuge', 2)],
        capital='Fortified Refuge',
        factions=['The Dark Eight', 'Blood War Legions (Baatezu)', 'Cult of Tiamat', 'Hellriders'],
        name_words=(['Dis', 'Mal', 'Bel', 'Zar', 'Mol', 'Ash', 'Ker', 'Thul', 'Vor'],
                    ['goth', 'bol', 'zeth', 'arak', 'mir', 'oth', 'heim'], ''),
        adj_words=['Infernal', 'Burning', 'Blasted', 'Iron', 'Lawful', 'Contract-Bound', 'Bloody'],
        nouns={'flat': ['Legion Outpost', 'Soul Market', 'Contract Stone', 'Imp Roost'],
               'dry': ['Crater Fort', 'Slag Heap'], 'hill': ['Ridge Bastion', 'Lair'],
               'mountain': ['Pit Fiend Spire', 'Cavern'], 'wetland': ['Tar Pit', 'Bone Bog'],
               'lake': ['Boiling Isle'], 'any': ['Ruin', 'War Machine Wreck']},
        landmarks=[('The Bronze Citadel (seat of the Lord of Avernus)', ('flat', 'hill')),
                   ("Tiamat's Lair", ('mountain', 'hill'))],
        lake_name='Fetid Pool', lake_color='#5a2e2e', river_color='#4b5d6e',
        river_names=(['the {a} Tributary of the Styx'], {'a': ['Black', 'Bitter', 'Smoking', 'Blood-Dark']}),
        lake_names=(['the {a} Pool'], {'a': ['Fetid', 'Boiling', 'Bloody', 'Black']}),
        climate=32,
    )


def _acheron():
    terr = [
        T('ACH_IRON', 'Iron Plains', 'flat', '#6b7280', ['·', '▪'], [
            S('Iron Plain', None, 2, ['▪']),
            S('Marching Grounds', NEAR_TOWN, 2, ['≡', '▪'], '#737a86'),
        ]),
        T('ACH_RUST', 'Rust Fields', 'flat', '#9a3412', ['∴', '·'], [
            S('Rust Field', None, 2, ['∴']),
            S('Flaking Plates', None, 1, ['▪', '∴'], '#8d3110'),
        ]),
        T('ACH_TRENCH', 'Trench Works', 'hill', '#4b5563', ['≡', '∩'], [
            S('Trench Works', None, 2, ['≡', '∩']),
            S('Earthwork Bastions', None, 1, ['♜', '≡'], '#424a56'),
        ]),
        T('ACH_RIDGES', 'Bulwark Ridges', 'mountain', '#374151', ['▲', '♜'], [
            S('Bulwark Ridge', None, 2, ['▲']),
            S('Cube Corner Spire', high(2600), 1, ['▲', '◇'], '#2f3846'),
        ]),
        T('ACH_SHATTER', 'Shattered Iron', 'dry', '#78716c', ['◭', '∴'], [
            S('Shattered Iron', None, 2, ['◭']),
            S('Scrap Wastes', None, 1, ['∴', '◭'], '#6d6762'),
        ]),
        T('ACH_EDGE', 'Cube Edge (the Void)', 'hill', '#111827', ['◎', '▪'], [
            S('Cube Edge', None, 2, ['◎']),
            S('Edge of the Void', None, 1, ['●'], '#0b1120'),
        ], perilous=True,
            desc='The edge of the iron cube, where the ground ends and the void begins.',
            adjs=['Plunging', 'Void-Facing', 'Windless', 'Silent'],
            nouns=['Edge Watch', 'Grapple Station', 'Fallen Siege Tower', 'Void Gantry']),
        T('ACH_CLASH', 'Collision Scar', 'mountain', '#b91c1c', ['◭', '⚔'], [
            S('Collision Scar', None, 2, ['◭', '⚔']),
            S('Crumpled Plate', None, 1, ['◭'], '#991b1b'),
        ], perilous=True,
            desc='Where two cubes smashed together, crushing whole armies between them.',
            adjs=['Crushed', 'Twisted', 'Screaming', 'Grinding'],
            nouns=['Crushed Fortress', 'Mass Grave', 'Wrecked Legion', 'Iron Tomb']),
    ]
    return _plane(
        'acheron', 'Acheron', 'Avalas (first layer)',
        'The Infinite Battlefield: gigantic iron cubes drift through a void and crash together, and armies '
        'war endlessly on their faces. Avalas holds the realms of Gruumsh\'s orcs and Maglubiyet\'s goblins. '
        'Lawful evil-neutral. Iron cubes have no rivers or lakes.',
        terr,
        settlements=[('Iron Fortress', 2), ('Orc War-Hold', 3), ('Goblin Warren', 3), ('Siege Camp', 2),
                     ('Armory', 1)],
        capital='Siege Camp',
        factions=['Mercykillers (Red Death)', 'Orc Hordes of Gruumsh', 'Goblin Legions of Maglubiyet',
                  'Legions of Hextor'],
        name_words=(['Iron', 'Rust', 'Rivet', 'Clang', 'Steel', 'Anvil', 'Bolt', 'Plate'],
                    ['hold', 'works', 'keep', 'yard', 'wall', 'gate'], ''),
        adj_words=['Iron', 'Rusted', 'Clanging', 'Embattled', 'Regimented', 'Shattered'],
        nouns={'flat': ['Drill Yard', 'War Shrine', 'Supply Depot'], 'hill': ['Bunker', 'Redoubt'],
               'mountain': ['Watch Spire', 'Corner Fort'], 'dry': ['Scrap Pile', 'Slag Pit'],
               'any': ['Battlefield', 'Armory']},
        landmarks=[("Nishrek (Gruumsh's realm)", ('flat', 'hill')),
                   ("Clangor (Maglubiyet's realm)", ('flat', 'hill'))],
        hydrology=False, ocean=False, lake=False, river=False,
        climate=12,
    )


def _mechanus():
    terr = [
        T('MEC_GEARS', 'Gear Faces', 'flat', '#b08d57', ['⚙', '·'], [
            S('Turning Gear Face', None, 2, ['⚙']),
            S('Modron Thoroughfare', NEAR_TOWN, 3, ['≡', '⚙'], '#bb9862'),
        ]),
        T('MEC_COGS', 'Cog Ridges', 'hill', '#8d6e63', ['⚙', '∩'], [
            S('Cog Ridge', None, 2, ['⚙', '∩']),
            S('Toothed Rim', steep(250), 1.5, ['◭', '⚙'], '#81645a'),
        ]),
        T('MEC_AXLES', 'Axle Towers', 'mountain', '#78716c', ['▲', '⚙'], [
            S('Axle Tower', None, 2, ['▲', '⚙']),
            S('Great Spindle', high(2800), 2, ['▲'], '#8a837d'),
        ]),
        T('MEC_PLATES', 'Copper Plates', 'dry', '#c2410c', ['▪', '·'], [
            S('Copper Plating', None, 2, ['▪']),
            S('Verdigris Plates', None, 1, ['▪', '·'], '#4d9b8a'),
        ]),
        T('MEC_LATTICE', 'Crystal Lattice Groves', 'forest', '#64748b', ['◇', '◆'], [
            S('Crystal Lattice', None, 2, ['◇']),
            S('Formian Hive-Lattice', None, 1, ['◆', '◇'], '#5b6b80'),
        ]),
        T('MEC_TEETH', 'Grinding Teeth', 'hill', '#dc2626', ['◭', '⚙'], [
            S('Meshing Teeth', None, 2, ['◭', '⚙']),
            S('Crushing Gap', None, 1, ['◭'], '#b91c1c'),
        ], perilous=True,
            desc='Where two great gears mesh: anything caught between the teeth is crushed.',
            adjs=['Grinding', 'Crushing', 'Relentless', 'Precise'],
            nouns=['Crushed Expedition', 'Maintenance Hatch', 'Modron Repair Station', 'Jammed Gear']),
        T('MEC_GAPS', 'Gear Gaps', 'flat', '#0f172a', ['●', '⚙'], [
            S('Gap Between Gears', None, 2, ['●']),
            S('Spinning Void Drop', None, 1, ['●', '◎'], '#111827'),
        ], perilous=True,
            desc='Open space between the gears, falling away into the endless clockwork.',
            adjs=['Empty', 'Spinning', 'Bottomless', 'Ticking'],
            nouns=['Bridge-Strut', 'Fallen Rogue Modron', 'Inevitable Lookout', 'Lost Survey Post']),
    ]
    return _plane(
        'mechanus', 'Mechanus', 'the Clockwork Nirvana',
        'An infinite plane of interlocking gears turning in perfect order. Lawful neutral; modrons, formians '
        'and inevitables, ruled from Regulus, the modron capital. There is no free-flowing water on the gears.',
        terr,
        settlements=[('Modron Station', 3), ('Formian Hive', 2), ('Inevitable Bastion', 1), ('Guvner Archive', 1),
                     ('Clockwork Waystation', 2)],
        capital='Clockwork Waystation',
        factions=['Fraternity of Order (Guvners)', 'Modrons', 'Formians', 'Inevitables'],
        name_words=(['Unit', 'Gear', 'Axis', 'Cog', 'Sector', 'Node', 'Index'],
                    [' 1', ' 2', ' 3', ' 7', ' 12', ' 16', ' 24', ' 64'], ''),
        adj_words=['Precise', 'Ordered', 'Ticking', 'Calibrated', 'Regular', 'Synchronised'],
        nouns={'flat': ['Survey Post', 'Modron Relay', 'Archive Vault'], 'hill': ['Cog Station'],
               'mountain': ['Axle Shrine', 'Observation Deck'], 'forest': ['Formian Nest'],
               'dry': ['Calibration Plate'], 'any': ['Relay', 'Maintenance Hatch']},
        landmarks=[('Regulus (the modron capital)', ('flat',))],
        hydrology=False, ocean=False, lake=False, river=False,
        perilous_label='Perilous reaches (the machinery)',
        climate=18,
    )


def _arcadia():
    terr = [
        T('ARC_FIELDS', 'Ordered Fields', 'flat', '#bef264', ['≡'], [
            S('Ordered Fields', None, 2, ['≡']),
            S('Grid-Square Pasture', None, 1.5, ['▪', '≡'], '#c9f37a'),
            S('Canal Meadow', RIVER, 2, ['≈', '≡'], '#b2ea6a'),
        ]),
        T('ARC_ORCHARD', 'Orchard Rows', 'forest', '#4d7c0f', ['♣', '♣'], [
            S('Orchard Rows', None, 2, ['♣', '♣']),
            S('Symmetrical Wood', None, 1, ['♣'], '#56891a'),
        ]),
        T('ARC_TERRACE', 'Terraced Hills', 'hill', '#ca8a04', ['≡', '◠'], [
            S('Terraced Hills', None, 2, ['≡', '◠']),
            S('Stepped Vineyards', None, 1.5, ['≡', '♣'], '#b97f06'),
        ]),
        T('ARC_PEAKS', 'Orderly Peaks', 'mountain', '#a8a29e', ['▲'], [
            S('Orderly Peaks', None, 2, ['▲']),
            S('Even-Topped Summit', high(2800), 2, ['▲'], '#d6d3d1'),
        ]),
        T('ARC_PADDY', 'Regimented Paddies', 'wetland', '#84cc16', ['≡', '~'], [
            S('Regimented Paddies', None, 2, ['≡', '~']),
            S('Reed Squares', RIVER, 2, ['ψ', '≡'], '#79bb14'),
        ]),
        T('ARC_STORM', "Storm Kings' Tempest Fields", 'flat', '#64748b', ['✶', '~'], [
            S('Tempest Field', None, 2, ['✶', '~']),
            S('Lightning-Rod Grounds', None, 1, ['♖', '✶'], '#566479'),
        ], perilous=True,
            desc='Weather here obeys the Storm Kings, and it punishes trespassers.',
            adjs=['Thundering', 'Storm-Ruled', 'Hailing', 'Wind-Lashed'],
            nouns=['Storm Shrine', 'Lightning Tower', 'Hail-Shattered Ruin', 'Weather Altar']),
        T('ARC_PROVING', 'Harmonium Proving Grounds', 'hill', '#eab308', ['⚔', '≡'], [
            S('Proving Grounds', None, 2, ['⚔', '≡']),
            S('Re-Education Camp', None, 1, ['♜', '⚔'], '#ca9a07'),
        ], perilous=True,
            desc='Harmonium drill fields where outsiders who disrupt the peace are "corrected".',
            adjs=['Regimented', 'Watchful', 'Unyielding', 'Patrolled'],
            nouns=['Harmonium Checkpoint', 'Drill Field', 'Detention Hall', 'Watchtower']),
    ]
    return _plane(
        'arcadia', 'Arcadia', 'Abellio (first layer)',
        'The Peaceable Kingdoms: perfectly ordered orchards, fields and towns, where even the trees grow in '
        'straight rows. Lawful good with a neutral bent; home of the Harmonium.',
        terr,
        settlements=[('Orderly Village', 4), ('Orchard Town', 2), ('Harmonium Garrison', 2),
                     ('Monastery of Order', 1), ('Citadel', 1)],
        capital='Orchard Town',
        factions=['Harmonium (Hardheads)', 'Arcadian Petitioner Communes', 'Orderly Monasteries',
                  "Storm Kings' Heralds"],
        name_words=(['Order', 'Concord', 'Accord', 'Unity', 'Harmony', 'Measure', 'Plumb', 'True'],
                    ['ton', 'field', 'stead', 'square', 'row', 'gate'], ''),
        adj_words=['Orderly', 'Harmonious', 'Symmetrical', 'Peaceful', 'Regimented', 'Tidy'],
        nouns={'flat': ['Square Shrine', 'Boundary Stone', 'Granary'], 'forest': ['Orchard Shrine'],
               'hill': ['Terrace Watch'], 'mountain': ['Monastery'], 'wetland': ['Sluice Gate'],
               'lake': ['Island Chapel'], 'any': ['Shrine']},
        lake_name='Mirror Pond', lake_color='#60a5fa',
        river_names=(['the {a} Canal-River'], {'a': ['Straight', 'Even', 'Measured', 'True']}),
        lake_names=(['the {a} Mirror Pond'], {'a': ['Square', 'Still', 'Perfect']}),
        climate=17,
    )


PLANE_BUILDERS = [
    ('outlands', 'The Outlands', _outlands),
    ('celestia', 'Mount Celestia', _celestia),
    ('bytopia', 'Bytopia', _bytopia),
    ('elysium', 'Elysium', _elysium),
    ('beastlands', 'The Beastlands', _beastlands),
    ('arborea', 'Arborea', _arborea),
    ('ysgard', 'Ysgard', _ysgard),
    ('limbo', 'Limbo', _limbo),
    ('pandemonium', 'Pandemonium', _pandemonium),
    ('abyss', 'The Abyss', _abyss),
    ('carceri', 'Carceri', _carceri),
    ('graywaste', 'The Gray Waste of Hades', _graywaste),
    ('gehenna', 'Gehenna', _gehenna),
    ('baator', 'Baator (the Nine Hells)', _baator),
    ('acheron', 'Acheron', _acheron),
    ('mechanus', 'Mechanus', _mechanus),
    ('arcadia', 'Arcadia', _arcadia),
]

SETTINGS = [
    ('generic', 'Generic Fantasy'),
    ('forgotten_realms', 'Forgotten Realms'),
    ('planescape', 'Planescape'),
]

_CACHE = {}


def profile_key(setting, plane=None, layer=None):
    if setting != 'planescape':
        return setting
    return f'{setting}:{plane}:{layer}' if layer else f'{setting}:{plane}'


def _finish(p):
    """Index terrains and add the water terrains."""
    p['key'] = profile_key(p['setting'], p.get('plane'), p.get('layer_key'))
    p['land_order'] = [t['id'] for t in p['terrains']]
    p['terrains'] = {t['id']: t for t in p['terrains']}
    p['terrains']['LAKE'] = p['lake']
    p['terrains']['OCEAN'] = p['ocean']
    # Hexes outside a custom map shape that are not part of the map at all
    p['terrains']['VOID'] = {
        'id': 'VOID', 'name': 'Outside the map', 'role': 'void', 'color': '#1f2937', 'sym': [' '],
        'perilous': False, 'desc': '', 'habitable': 0, 'rain': 0.0, 'elev': (0, 0, 0),
        'poi_adj': None, 'poi_nouns': None, 'water': False,
        'subtypes': [S('Outside the map', None, 1, [' '])],
    }
    p.setdefault('tilt', 0.0)
    p['water'].setdefault('river_color', None)
    if not p['water'].get('river_color'):
        p['water']['river_color'] = '#60a5fa'
    return p


def get_profile(setting='generic', plane=None, layer=None):
    """The profile for a setting; for Planescape a plane and optionally one of its layers."""
    import planescape_layers as pl
    if setting not in dict(SETTINGS):
        setting = 'generic'
    idx, spec = 0, None
    if setting == 'planescape':
        plane = plane or 'outlands'
        if plane not in dict((k, n) for k, n, _ in PLANE_BUILDERS):
            plane = 'outlands'
        idx, spec = pl.layer_spec(plane, layer)
    else:
        plane = None
    layer_key = spec['id'] if (spec and idx > 0) else None
    key = profile_key(setting, plane, layer_key)
    if key not in _CACHE:
        if setting == 'generic':
            p = _generic_profile()
        elif setting == 'forgotten_realms':
            p = _fr_profile()
        else:
            p = dict((k, b) for k, _, b in PLANE_BUILDERS)[plane]()
            first = pl.LAYERS.get(plane, [None])[0]
            _apply_layer(p, plane, idx, spec or first)
            p['layer_key'] = layer_key
        _CACHE[key] = _finish(p)
    return _CACHE[key]


def _apply_layer(p, plane, idx, spec):
    """Turn a plane's first-layer profile into the profile of one of its layers."""
    import planescape_layers as pl
    if not spec:
        return
    p['layer_id'] = spec['id']
    p['layer_number'] = spec.get('number')
    if idx == 0:
        if spec.get('landmarks') and not p.get('landmarks'):
            p['landmarks'] = list(spec['landmarks'])
        elif spec.get('landmarks'):
            p['landmarks'] = list(p['landmarks']) + [l for l in spec['landmarks'] if l not in p['landmarks']]
        return
    name = spec['name']
    if spec.get('number') is not None:
        p['layer'] = f"layer {spec['number']}: {name}"
    else:
        p['layer'] = f"{name} ({pl.ORDINALS[idx] if idx < len(pl.ORDINALS) else str(idx + 1) + 'th'} layer)"
    p['desc'] = spec.get('desc', p['desc'])
    if 'climate' in spec:
        p['climate'] = dict(p['climate'], base=spec['climate'])
    if 'tilt' in spec:
        p['tilt'] = spec['tilt']
    if 'sea_frac' in spec:
        p['sea_frac'] = tuple(spec['sea_frac'])
    p['terrain_bias'] = dict(spec.get('bias', {}))
    p['terrains'] = list(p['terrains']) + list(spec.get('add', []))
    for t in spec.get('add', []):
        # a layer's own terrain is what sets it apart, so it is common there
        p['terrain_bias'].setdefault(t['id'], 1.6 if t['perilous'] else 2.5)
    p['landmarks'] = list(spec.get('landmarks', []))
    for k in ('capital', 'settlements', 'factions'):
        if k in spec:
            p[k] = spec[k]
    if spec.get('adjs'):
        p['poi_adj'] = {'any': list(spec['adjs'])}
    w = spec.get('water') or {}
    hydro = p.get('hydrology', True)
    for k in ('ocean', 'lake', 'river'):
        if k in w:
            p['water'][k] = bool(w[k]) and hydro
    for k in ('ocean_default', 'river_label', 'river_color'):
        if k in w:
            p['water'][k] = w[k]
    if 'ocean_name' in w or 'ocean_color' in w:
        p['ocean'] = ocean_def(w.get('ocean_name', p['ocean']['name']), w.get('ocean_color', p['ocean']['color']))
        if 'ocean_name' in w:
            p['names']['sea'] = ([f"the {w['ocean_name']}" if not w['ocean_name'].lower().startswith('the ')
                                  else w['ocean_name']], {})
    if 'lake_name' in w or 'lake_color' in w:
        p['lake'] = lake_def(w.get('lake_name', p['lake']['name']), w.get('lake_color', p['lake']['color']))


def layer_choices(plane):
    import planescape_layers as pl
    return pl.layer_choices(plane)


def plane_choices():
    return [(k, n) for k, n, _ in PLANE_BUILDERS]


def all_profiles():
    out = [get_profile('generic'), get_profile('forgotten_realms')]
    out += [get_profile('planescape', k) for k, _, _ in PLANE_BUILDERS]
    return out


def all_layer_profiles():
    """Every Planescape layer after the first, as profiles."""
    import planescape_layers as pl
    return [get_profile('planescape', k, lid) for k, _, _ in PLANE_BUILDERS
            for lid, _ in pl.layer_choices(k)[1:]]

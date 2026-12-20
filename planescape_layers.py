"""Layers of the Planescape Outer Planes.

Each Outer Plane is a stack of infinite layers. The plane builders in
setting_data.py describe a plane's first layer; this module lists every known
layer and what sets it apart from the first: a description, temperature,
which terrains are common or rare, extra terrains of its own, its water, and the
realms and places found there.

A layer entry is a dict:
    id, name          identifier and display name
    desc              shown on the setup screen
    climate           base temperature (°C)
    bias              {terrain id: weight}; 0 keeps a terrain out where others can be used
    add               extra terrains (T definitions) found only on this layer
    water             overrides: ocean, ocean_default, lake, river, ocean_name, ocean_color,
                      lake_name, lake_color, river_color, river_label
    sea_frac          (min, max) share of the map's width given to the sea when there is one
    tilt              metres of slope across the map (layers with no level ground)
    landmarks         [(name, roles)] realms and great places placed on suitable terrain
    capital, settlements, factions, adjs   optional replacements
The first entry of each plane is its first layer: it keeps the plane's own terrains and
description (a few add the realms found there). Limbo and Mechanus have no layers.
"""
from setting_data import S, T

ORDINALS = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth']


def X(tid, name, role, color, sym, subs, perilous=False, desc='', adjs=None, nouns=None):
    """A layer terrain: subs are (name, weight, symbols, colour) tuples."""
    return T(tid, name, role, color, sym,
             [S(n, None, w, sy, c) for n, w, sy, c in subs], perilous=perilous, desc=desc,
             adjs=adjs, nouns=nouns)


LAYERS = {
    # ------------------------------------------------------------------ upper planes
    'celestia': [
        {'id': 'lunia', 'name': 'Lunia'},
        {'id': 'mercuria', 'name': 'Mercuria',
         'desc': 'The Golden Heaven: the mountain\'s lower slopes bathed in golden light, lined with the '
                 'tombs and halls of honoured lawful good heroes and the strongholds of archon warriors.',
         'climate': 12, 'bias': {'CEL_SHORES': 0.2, 'CEL_FENS': 0.3, 'CEL_TERRACES': 1.6, 'CEL_MOUNT': 1.4},
         'water': {'ocean': False},
         'add': [X('CEL_HALLS', 'Halls of the Honoured Dead', 'hill', '#e3c770', ['⌂', '◠'], [
             ('Tomb Terraces', 2, ['⌂', '◠'], None), ('Hero\'s Barrow', 1, ['∩', '✦'], '#d6b85f'),
             ('Golden Mausoleum Row', 1, ['⌂', '⌂'], '#ecd37c')])],
         'landmarks': [('Tomb of the First Paladin', ('hill', 'mountain')),
                       ('Citadel of the Warrior Archons', ('mountain', 'hill'))]},
        {'id': 'venya', 'name': 'Venya',
         'desc': 'The Pearly Heaven: green terraced farmland and gentle valleys under a pale pearl glow. '
                 'The halfling realm of the Green Fields lies here.',
         'climate': 15, 'bias': {'CEL_SHORES': 0.2, 'CEL_TERRACES': 2.0, 'CEL_GROVES': 1.4, 'CEL_ASCENT': 0.6},
         'water': {'ocean': False},
         'add': [X('CEL_FARMS', 'Pearl-Lit Farmland', 'flat', '#b7e3a1', ['≡', '·'], [
             ('Terraced Fields', 2, ['≡'], None), ('Orchard Rows', 1.5, ['♣', '≡'], '#a3d68f'),
             ('Halfling Burrow-Hills', 1, ['∩', '⌂'], '#c4e8b2')])],
         'landmarks': [('Green Fields (realm of Yondalla and the halfling powers)', ('flat', 'hill'))]},
        {'id': 'solania', 'name': 'Solania',
         'desc': 'The Silver Heaven: steep, snowy heights of monasteries and hermitages where mystics seek '
                 'enlightenment. The dwarven realm of Erackinor is carved into its peaks.',
         'climate': 4, 'tilt': 1500.0, 'bias': {'CEL_SHORES': 0.1, 'CEL_FENS': 0.2, 'CEL_MOUNT': 2.0},
         'water': {'ocean': False},
         'add': [X('CEL_CLOISTERS', 'Silver Cloister Heights', 'cold', '#dfe6ef', ['▲', '⌂'], [
             ('Monastery Ledges', 2, ['⌂', '▲'], None), ('Silver Snowfields', 2, ['❄', '·'], '#eef2f7'),
             ('Hermit Caves', 1, ['∩'], '#cfd7e2')])],
         'landmarks': [('Erackinor (realm of Moradin and the dwarven powers)', ('mountain', 'cold')),
                       ('Monastery of the Silver Light', ('mountain', 'cold', 'hill'))]},
        {'id': 'mertion', 'name': 'Mertion',
         'desc': 'The Platinum Heaven: high, wind-scoured plateaus and fortresses where the most devoted '
                 'paladins and champions of law train and stand watch.',
         'climate': 0, 'tilt': 2000.0, 'bias': {'CEL_SHORES': 0.1, 'CEL_FENS': 0.1, 'CEL_GROVES': 0.5,
                                                 'CEL_MOUNT': 2.0, 'CEL_TRIALS': 1.5},
         'water': {'ocean': False},
         'add': [X('CEL_PLATEAU', 'Platinum Plateaus', 'cold', '#d9dde3', ['≡', '❄'], [
             ('Wind-Scoured Plateau', 2, ['≡'], None), ('Champion\'s Parade Ground', 1, ['⚔', '≡'], '#cfd4db')])],
         'landmarks': [('Fortress of the Paladin Champions', ('mountain', 'cold', 'flat'))]},
        {'id': 'jovar', 'name': 'Jovar',
         'desc': 'The Glittering Heaven: slopes studded with gems that flash in the light, ziggurats and towers '
                 'of the greatest archons, close to the summit.',
         'climate': -4, 'tilt': 2500.0, 'bias': {'CEL_SHORES': 0.1, 'CEL_FENS': 0.1, 'CEL_GROVES': 0.3,
                                                  'CEL_MOUNT': 2.2, 'CEL_ASCENT': 1.4},
         'water': {'ocean': False},
         'add': [X('CEL_GEMS', 'Glittering Gem Slopes', 'mountain', '#c7d2fe', ['✦', '▲'], [
             ('Gem-Studded Slope', 2, ['✦'], None), ('Ziggurat Terraces', 1, ['⌂', '✦'], '#b4c0fa')])],
         'landmarks': [('Ziggurat of the Tome Archons', ('mountain', 'hill'))]},
        {'id': 'chronias', 'name': 'Chronias',
         'desc': 'The Illuminated Heaven: the summit, a realm of pure light where the most perfected souls '
                 'merge with the plane itself. Almost no one is permitted to stay.',
         'climate': -8, 'tilt': 3000.0, 'bias': {'CEL_SHORES': 0, 'CEL_FENS': 0, 'CEL_GROVES': 0.2,
                                                  'CEL_TERRACES': 0.4, 'CEL_ASCENT': 2.0},
         'water': {'ocean': False, 'lake': False},
         'add': [X('CEL_RADIANCE', 'Radiant Summit', 'mountain', '#fffbeb', ['✶', '✦'], [
             ('Blinding Radiance', 2, ['✶'], None), ('Light-Woven Heights', 1, ['✦', '✶'], '#fef3c7')],
             perilous=True, desc='Light so pure that the unworthy are burned or turned away.',
             adjs=['Blinding', 'Pure', 'Transcendent'], nouns=['Light-Shrine', 'Gate of Perfection'])],
         'landmarks': [('The Summit of Celestia', ('mountain',))]},
    ],
    'bytopia': [
        {'id': 'dothion', 'name': 'Dothion'},
        {'id': 'shurrock', 'name': 'Shurrock',
         'desc': 'The wild twin of Dothion, hanging overhead: untamed forests, rugged mountains and harsh '
                 'storms, where gnomes and dwarves seek ore and challenge.',
         'climate': 10, 'bias': {'BYT_PASTURE': 0.3, 'BYT_ORCHARD': 0.3, 'BYT_WILDS': 2.0, 'BYT_PEAKS': 1.6,
                                 'BYT_SKYPEAKS': 1.4},
         'add': [X('BYT_ROUGHWOOD', 'Untamed Wilds', 'forest', '#2f6b3a', ['♣', '▲'], [
             ('Tangled Old Forest', 2, ['♣', '♣'], None), ('Storm-Felled Timber', 1, ['†', '♣'], '#3a7044'),
             ('Ore-Scarred Glen', 1, ['∩', '♣'], '#2a6034')])],
         'landmarks': [('Deepdelve Mines of the Gnome Lords', ('mountain', 'hill'))]},
    ],
    'elysium': [
        {'id': 'amoria', 'name': 'Amoria',
         'landmarks': [('Healing Glade (realm of Naralis Analor)', ('forest', 'flat'))]},
        {'id': 'eronia', 'name': 'Eronia',
         'desc': 'Steep hills, craggy mountains and white granite valleys: a rugged layer for hardy souls, '
                 'still threaded by the River Oceanus.',
         'climate': 13, 'bias': {'ELY_FIELDS': 0.4, 'ELY_MEADOW': 0.4, 'ELY_HILLS': 2.0, 'ELY_PEAKS': 2.0},
         'add': [X('ELY_GRANITE', 'White Granite Valleys', 'hill', '#e5e2da', ['∩', '·'], [
             ('Granite Valley', 2, ['∩'], None), ('Shepherd\'s Upland', 1, ['∵', '∩'], '#dcd8cf')])],
         'landmarks': [('The True Grove (realm of Eldath)', ('forest', 'hill')),
                       ('Soulearth (realm of Urogalan)', ('hill', 'mountain'))]},
        {'id': 'belierin', 'name': 'Belierin',
         'desc': 'Fog-bound marshes and fens, with lighthouses as the hubs of small communities. It is said '
                 'to be the prison of some deadly creature.',
         'climate': 14, 'bias': {'ELY_MEADOW': 2.5, 'ELY_FIELDS': 0.5, 'ELY_PEAKS': 0.2, 'ELY_HILLS': 0.5},
         'add': [X('ELY_FOGFEN', 'Fogbound Fens', 'wetland', '#9bb3a8', ['ψ', '≈'], [
             ('Misty Reed-Fen', 2, ['ψ'], None), ('Lighthouse Causeway', 1, ['⌂', '≈'], '#a8bdb3')])],
         'landmarks': [('The Sealed Prison of Belierin', ('wetland', 'flat'))]},
        {'id': 'thalasia', 'name': 'Thalasia',
         'desc': 'A sea dotted with the Heroic Isles, where the River Oceanus rises. The best departed souls '
                 'live on its islands.',
         'climate': 20, 'sea_frac': (0.45, 0.6),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Sea of Thalasia', 'ocean_color': '#2563eb'},
         'bias': {'ELY_PEAKS': 0.5, 'ELY_TORPOR': 0.6},
         'add': [X('ELY_ISLES', 'Heroic Isles', 'flat', '#bde7b0', ['✿', '·'], [
             ('Island Meadow', 2, ['✿'], None), ('Hero\'s Hall Isle', 1, ['⌂', '✿'], '#b0dea2')])],
         'landmarks': [("Selkies' Grotto (realm of Surminare)", ('flat', 'hill'))]},
    ],
    'beastlands': [
        {'id': 'krigala', 'name': 'Krigala'},
        {'id': 'brux', 'name': 'Brux',
         'desc': 'A layer of eternal night under a full moon: nocturnal hunters and moonlit forests, '
                 'where the beasts of the dark roam free.',
         'climate': 14, 'bias': {'BST_PLAINS': 0.6, 'BST_JUNGLE': 0.4, 'BST_FOREST': 1.6},
         'add': [X('BST_MOONWOOD', 'Moonlit Forest', 'forest', '#1f4d3a', ['♣', '○'], [
             ('Moonlit Pines', 2, ['♣'], None), ('Owl-Haunted Oaks', 1, ['♣', '○'], '#245640')])],
         'landmarks': [('The Moonlit Den of the Night Hunters', ('forest',))]},
        {'id': 'karasuthra', 'name': 'Karasuthra',
         'desc': 'A layer of endless twilight between day and night: deep primeval forests where the oldest '
                 'and greatest of beasts dwell.',
         'climate': 18, 'bias': {'BST_PLAINS': 0.4, 'BST_PRIMORDIAL': 2.0, 'BST_FOREST': 1.4},
         'add': [X('BST_DUSKWOOD', 'Twilight Forest', 'forest', '#264a36', ['♣', '✦'], [
             ('Dusk-Lit Grove', 2, ['♣'], None), ('Giant-Beast Trail', 1, ['♣', '∴'], '#2d533e')])],
         'landmarks': [('Grove of the Primeval Beasts', ('forest',))]},
    ],
    'arborea': [
        {'id': 'olympus', 'name': 'Olympus',
         'landmarks': [('Mount Olympus (realm of the Olympian powers)', ('mountain',)),
                       ('Arvandor (realm of the elven powers)', ('forest',))]},
        {'id': 'ossa', 'name': 'Ossa',
         'desc': 'The second layer of the Olympian Glades: wild woodland and open sea where passion and nature '
                 'rule, its shores home to sea powers and nature spirits.',
         'climate': 22, 'sea_frac': (0.3, 0.45),
         'water': {'ocean': True, 'ocean_default': True},
         'bias': {'ARB_HEIGHTS': 0.6, 'ARB_FOREST': 1.4, 'ARB_SPRINGS': 1.5},
         'add': [X('ARB_COAST', 'Wild Coast', 'flat', '#d7e8a9', ['⁘', '♣'], [
             ('Sunlit Strand', 2, ['⁘'], None), ('Sea-Cave Cliffs', 1, ['∩', '≈'], '#c8db9a')])],
         'landmarks': [('Sea-Palace of the Wave Powers', ('flat', 'hill'))]},
        {'id': 'pelion', 'name': 'Pelion',
         'desc': 'The third layer of the Olympian Glades: an untamed wilderness of rugged hills and wide wild '
                 'lands where few petitioners wander.',
         'climate': 16, 'bias': {'ARB_GLADES': 0.5, 'ARB_HILLS': 1.8, 'ARB_STORM': 1.5},
         'add': [X('ARB_WILDHILLS', 'Untrodden Hills', 'hill', '#9a8a55', ['∩', '♣'], [
             ('Wild Upland', 2, ['∩'], None), ('Satyr Dells', 1, ['♣', '∩'], '#8f7f4c')])],
         'landmarks': []},
    ],
    'ysgard': [
        {'id': 'ysgard', 'name': 'Ysgard',
         'landmarks': [('Asgard (realm of the Norse powers)', ('mountain', 'hill', 'flat'))]},
        {'id': 'muspelheim', 'name': 'Muspelheim',
         'desc': 'A layer of burning earthbergs and rivers of fire, the domain of fire giants. Nothing grows '
                 'except in the rare cool hollows.',
         'climate': 40, 'bias': {'YSG_PINES': 0.2, 'YSG_BOG': 0.2, 'YSG_FELLS': 0, 'YSG_BATTLE': 0.6},
         'water': {'ocean': False, 'lake_name': 'Fire-Lake', 'lake_color': '#c2410c', 'river_color': '#f97316',
                   'river_label': 'River of Fire'},
         'add': [X('YSG_FIRELAND', 'Burning Earthbergs', 'dry', '#b45309', ['♨', '▲'], [
             ('Smouldering Earthberg', 2, ['♨'], None), ('Lava Channels', 1, ['≋', '♨'], '#c2410c')],
             perilous=True, desc='Flame and lava everywhere; only the fire giants live here at ease.',
             adjs=['Burning', 'Molten', 'Smouldering'], nouns=['Fire Giant Hall', 'Forge of Surtr', 'Ash Cairn'])],
         'landmarks': [('Halls of Surtur (fire giant realm)', ('mountain', 'dry'))]},
        {'id': 'nidavellir', 'name': 'Nidavellir',
         'desc': 'A layer of caverns and tunnels within vast earthbergs, home to dwarves, svartalfar and '
                 'gnomes and their master forges.',
         'climate': 8, 'bias': {'YSG_BATTLE': 0.4, 'YSG_PINES': 0.3, 'YSG_EARTHBERG': 2.0, 'YSG_PEAKS': 1.5},
         'add': [X('YSG_DELVES', 'Earthberg Delves', 'hill', '#6b5a44', ['∩', '⌂'], [
             ('Tunnel Mouths', 2, ['∩'], None), ('Forge Galleries', 1, ['♨', '∩'], '#7a6750')])],
         'landmarks': [('Master Forges of the Svartalfar', ('hill', 'mountain'))]},
    ],
    'pandemonium': [
        {'id': 'pandesmos', 'name': 'Pandesmos'},
        {'id': 'cocytus', 'name': 'Cocytus',
         'desc': 'Tunnels where the winds howl so loudly they sound like the wails of the damned; the noise '
                 'alone drives travellers mad.',
         'climate': 4, 'bias': {'PAN_GALE': 2.0, 'PAN_FUNGUS': 0.5},
         'add': [X('PAN_WAILING', 'Wailing Tunnels', 'flat', '#4b5563', ['∼', '∩'], [
             ('Howling Passage', 2, ['∼'], None), ('Echo Chamber', 1, ['○', '∼'], '#525b69')], perilous=True,
             desc='The wind\'s screaming never stops.', adjs=['Wailing', 'Howling', 'Maddening'],
             nouns=['Mad Hermit\'s Cell', 'Wind-Scoured Ruin'])],
         'landmarks': []},
        {'id': 'phlegethon', 'name': 'Phlegethon',
         'desc': 'The wet, dripping layer: water seeps down every surface and grows into towering curtains of '
                 'flowstone, with dark pools in every hollow.',
         'climate': 9, 'bias': {'PAN_DRIP': 2.5, 'PAN_GALE': 0.5},
         'add': [X('PAN_FLOWSTONE', 'Flowstone Caverns', 'wetland', '#3f5560', ['≈', '∩'], [
             ('Dripping Galleries', 2, ['≈'], None), ('Stalactite Forest', 1, ['Λ', '≈'], '#46606c')])],
         'landmarks': []},
        {'id': 'agathion', 'name': 'Agathion',
         'desc': 'The deepest layer: isolated pockets of air sealed within endless stone, where the wind cannot '
                 'reach and some say powers are imprisoned.',
         'climate': 6, 'bias': {'PAN_DARK': 2.0, 'PAN_TUNNELS': 0.4, 'PAN_GALE': 0.3},
         'water': {'lake': False},
         'add': [X('PAN_SEALED', 'Sealed Hollows', 'flat', '#2b2f36', ['●', '·'], [
             ('Sealed Air Pocket', 2, ['●'], None), ('Forgotten Prison Vault', 1, ['♜', '●'], '#30343c')],
             perilous=True, desc='Pockets cut off from everything else.', adjs=['Sealed', 'Silent', 'Forgotten'],
             nouns=['Prison Vault', 'Silent Cell'])],
         'landmarks': [('Vault of a Forgotten Power', ('flat',))]},
    ],
    'carceri': [
        {'id': 'othrys', 'name': 'Othrys'},
        {'id': 'cathrys', 'name': 'Cathrys',
         'desc': 'Scarlet jungles and razor grasses under a red sky; the plants themselves draw blood from '
                 'any who pass.',
         'climate': 26, 'bias': {'CAR_WOODS': 2.0, 'CAR_MOORS': 0.6, 'CAR_PEAKS': 0.4},
         'add': [X('CAR_SCARLET', 'Scarlet Jungle', 'forest', '#9f1239', ['♣', '†'], [
             ('Razor-Grass Thicket', 2, ['†'], None), ('Blood-Red Canopy', 1, ['♣'], '#881337')],
             perilous=True, desc='Plants cut and drink blood.', adjs=['Scarlet', 'Bleeding', 'Razor'],
             nouns=['Bloody Clearing', 'Prisoner Camp'])]},
        {'id': 'minethys', 'name': 'Minethys',
         'desc': 'A desert of endless sandstorms whose grit flays skin from bone; whirlwinds roam the dunes.',
         'climate': 30, 'bias': {'CAR_BOGS': 0.1, 'CAR_GEHRELETH': 0.2, 'CAR_WOODS': 0.1, 'CAR_MOORS': 1.5},
         'water': {'lake': False, 'river': False},
         'add': [X('CAR_SANDSTORM', 'Flaying Sandstorms', 'dry', '#a8752d', ['∴', '∼'], [
             ('Storm Dunes', 2, ['∴'], None), ('Whirlwind Flats', 1, ['∼', '∴'], '#9a6a28')], perilous=True,
             desc='The wind strips flesh away.', adjs=['Flaying', 'Howling', 'Sand-Choked'],
             nouns=['Buried Prison', 'Storm Shelter Ruin'])]},
        {'id': 'colothys', 'name': 'Colothys',
         'desc': 'Mountains so steep and chasms so deep that the layer seems to be made only of cliffs, with '
                 'prisoners clinging to every ledge.',
         'climate': 12, 'tilt': 2500.0, 'bias': {'CAR_PEAKS': 2.5, 'CAR_RIM': 1.5, 'CAR_BOGS': 0.2,
                                                 'CAR_MOORS': 0.3},
         'add': [X('CAR_CHASM', 'Bottomless Chasms', 'mountain', '#3f3f46', ['▲', 'Λ'], [
             ('Cliff Ledges', 2, ['Λ'], None), ('Chasm Edge', 1, ['▲', '●'], '#36363c')])]},
        {'id': 'porphatys', 'name': 'Porphatys',
         'desc': 'A shallow, freezing, acidic sea dotted with drifting islands of rock; acid snow falls from '
                 'the sky.',
         'climate': 0, 'sea_frac': (0.45, 0.6),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Acid Sea', 'ocean_color': '#3f6212'},
         'bias': {'CAR_WOODS': 0.2, 'CAR_PEAKS': 0.5},
         'add': [X('CAR_ACIDISLE', 'Acid-Scoured Isles', 'flat', '#6b7a3a', ['∴', '·'], [
             ('Corroded Islet', 2, ['∴'], None), ('Acid Snow Field', 1, ['❄', '∴'], '#7a8746')])]},
        {'id': 'agathys', 'name': 'Agathys',
         'desc': 'The deepest prison: a sphere of black ice where the worst prisoners lie frozen, and the '
                 'cold drains the life from everything.',
         'climate': -20, 'bias': {'CAR_WOODS': 0, 'CAR_BOGS': 0.2, 'CAR_GEHRELETH': 0.3},
         'water': {'river': False},
         'add': [X('CAR_BLACKICE', 'Black Ice', 'cold', '#1e293b', ['❅', '·'], [
             ('Black Ice Plain', 2, ['❅'], None), ('Frozen Prisoners', 1, ['☠', '❅'], '#243042')], perilous=True,
             desc='Cold that drains life itself.', adjs=['Frozen', 'Black', 'Life-Draining'],
             nouns=['Frozen Tomb', 'Ice Prison'])]},
    ],
    'graywaste': [
        {'id': 'oinos', 'name': 'Oinos'},
        {'id': 'niflheim', 'name': 'Niflheim',
         'desc': 'Grey fog-bound forests of dead-looking pines where the mist never lifts. The realm of Hel, '
                 'the Norse goddess of the dead, lies here.',
         'climate': 2, 'bias': {'GRY_WOODS': 2.5, 'GRY_PLAINS': 0.5},
         'add': [X('GRY_FOGPINE', 'Fog Pines', 'forest', '#4b5552', ['♣', '∼'], [
             ('Mist-Drowned Pines', 2, ['♣'], None), ('Grey Clearing', 1, ['·', '∼'], '#565f5c')])],
         'landmarks': [('Helheim (realm of Hel)', ('forest', 'flat'))]},
        {'id': 'pluton', 'name': 'Pluton',
         'desc': 'The deepest gloom: barren, lifeless grey earth under a sky of utter darkness, where the '
                 'despair is strongest. Realms of death powers lie here.',
         'climate': 6, 'bias': {'GRY_WOODS': 0.2, 'GRY_FENS': 0.4, 'GRY_DESPAIR': 2.0},
         'add': [X('GRY_BARREN', 'Lifeless Grey Earth', 'flat', '#5b5b5b', ['·', '∴'], [
             ('Ash-Grey Barrens', 2, ['·'], None), ('Bone Hollows', 1, ['☠', '·'], '#525252')])],
         'landmarks': [('The realm of Hades (Greek lord of the dead)', ('flat', 'hill'))]},
    ],
    'gehenna': [
        {'id': 'khalas', 'name': 'Khalas'},
        {'id': 'chamada', 'name': 'Chamada',
         'desc': 'A volcanic mountain-layer even more violent than Khalas: endless eruptions, rivers of lava '
                 'and choking smoke.',
         'climate': 42, 'bias': {'GEH_LAVA': 2.0, 'GEH_VENTS': 1.6, 'GEH_SEEPS': 0.3},
         'add': [X('GEH_ERUPTION', 'Erupting Slopes', 'dry', '#9a3412', ['♨', '▲'], [
             ('Lava Sheets', 2, ['≋'], None), ('Smoke-Choked Slopes', 1, ['♨'], '#7c2d12')], perilous=True,
             desc='Constant eruptions.', adjs=['Erupting', 'Molten', 'Smoke-Choked'],
             nouns=['Yugoloth Forge', 'Lava-Cut Ruin'])]},
        {'id': 'mungoth', 'name': 'Mungoth',
         'desc': 'A cold, ash-grey mountain-layer where acidic snow falls and caustic slush slides down the '
                 'endless slopes.',
         'climate': -6, 'bias': {'GEH_LAVA': 0.1, 'GEH_VENTS': 0.3, 'GEH_SCREE': 1.6},
         'add': [X('GEH_ACIDSNOW', 'Acid Snowslopes', 'cold', '#9ca3a0', ['❄', '∴'], [
             ('Caustic Snowfield', 2, ['❄'], None), ('Slush Avalanche Track', 1, ['∼', '❄'], '#8f9692')])]},
        {'id': 'krangath', 'name': 'Krangath',
         'desc': 'The deepest layer: cold, utterly dark mountainsides with no light at all, where the '
                 'yugoloths\' deadliest secrets are kept.',
         'climate': -2, 'bias': {'GEH_LAVA': 0, 'GEH_VENTS': 0.2, 'GEH_CRAGS': 1.6},
         'add': [X('GEH_DARKSLOPE', 'Lightless Slopes', 'mountain', '#27272a', ['▲', '·'], [
             ('Lightless Crags', 2, ['▲'], None), ('Silent Caverns', 1, ['∩', '·'], '#2e2e32')], perilous=True,
             desc='No light ever falls here.', adjs=['Lightless', 'Silent', 'Hidden'],
             nouns=['Hidden Vault', 'Ultroloth Sanctum'])]},
    ],
    'baator': [
        {'id': 'avernus', 'name': 'Avernus'},
        {'id': 'dis', 'name': 'Dis',
         'desc': 'Second layer of the Nine Hells, ruled by Dispater: the Iron City of Dis sprawls across '
                 'mountains of iron, its streets glowing red hot. The Styx\'s tributaries wind between.',
         'climate': 34, 'bias': {'BAA_FIRE': 0.2, 'BAA_FRONT': 0.4, 'BAA_RIDGES': 1.4, 'BAA_CRAGS': 1.3},
         'add': [X('BAA_IRONCITY', 'Iron City Sprawl', 'flat', '#57534e', ['♜', '≡'], [
             ('Red-Hot Iron Streets', 2, ['♜'], None), ('Iron Watchtowers', 1, ['♜', '♜'], '#4b4743'),
             ('Iron Slag Hills', 1, ['∩', '♜'], '#615c57')])],
         'landmarks': [('The Iron City of Dis', ('flat', 'hill')),
                       ('Iron Tower of Dispater', ('mountain', 'hill'))]},
        {'id': 'minauros', 'name': 'Minauros',
         'desc': 'Third layer, ruled by Mammon: an endless stinking swamp under constant oily rain, with the '
                 'great city of Minauros slowly sinking into the mire.',
         'climate': 24, 'bias': {'BAA_MIRES': 3.0, 'BAA_FIRE': 0, 'BAA_BADLANDS': 0.2, 'BAA_CRAGS': 0.3},
         'add': [X('BAA_SINKSWAMP', 'Sinking Swamps', 'wetland', '#3f3a2b', ['≋', 'ψ'], [
             ('Oily Mire', 2, ['≋'], None), ('Sunken City Ruins', 1, ['♜', '≋'], '#47412f')])],
         'landmarks': [('The Sinking City of Minauros', ('wetland', 'flat'))]},
        {'id': 'phlegethos', 'name': 'Phlegethos',
         'desc': 'Fourth layer, ruled by Belial and Fierna: a land of volcanic fire, flowing lava and burning '
                 'rain, with the city of Abriymoch in a great caldera.',
         'climate': 48, 'bias': {'BAA_FIRE': 2.0, 'BAA_MIRES': 0, 'BAA_CRAGS': 1.4},
         'water': {'lake_name': 'Lava Lake', 'lake_color': '#c2410c', 'river_color': '#f97316',
                   'river_label': 'Lava River'},
         'add': [X('BAA_FLAMES', 'Fire Fields', 'dry', '#ea580c', ['✶', '♨'], [
             ('Burning Ground', 2, ['✶'], None), ('Lava Flows', 1, ['≋', '✶'], '#c2410c')], perilous=True,
             desc='The ground itself burns.', adjs=['Burning', 'Molten', 'Fiery'],
             nouns=['Fire-Wreathed Fort', 'Caldera Shrine'])],
         'landmarks': [('Abriymoch, city in the caldera', ('mountain', 'dry'))]},
        {'id': 'stygia', 'name': 'Stygia',
         'desc': 'Fifth layer, ruled by Levistus, who lies frozen in ice: a frozen sea of icebergs and black '
                 'water lit by flickering lightning, and the source of the River Styx\'s chill.',
         'climate': -16, 'sea_frac': (0.35, 0.5),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Frozen Sea of Stygia',
                   'ocean_color': '#1e3a5f'},
         'bias': {'BAA_FIRE': 0, 'BAA_BADLANDS': 0.2, 'BAA_MIRES': 0.3, 'BAA_FRONT': 0.3},
         'add': [X('BAA_ICEFIELD', 'Stygian Ice', 'cold', '#cbd5e1', ['❅', '·'], [
             ('Ice Shelf', 2, ['❅'], None), ('Iceberg Field', 1, ['▲', '❅'], '#b8c4d2'),
             ('Lightning-Scarred Floe', 1, ['✶', '❅'], '#c2cddb')])],
         'landmarks': [('The Iceberg Prison of Levistus', ('cold', 'flat'))]},
        {'id': 'malbolge', 'name': 'Malbolge',
         'desc': 'Sixth layer, ruled by Glasya: an endless slope where boulders forever tumble down, and the '
                 'ruins of the hag countess\'s fortress of Malagard.',
         'climate': 26, 'tilt': 3000.0, 'bias': {'BAA_RIDGES': 1.8, 'BAA_MIRES': 0.2, 'BAA_FRONT': 0.4},
         'add': [X('BAA_BOULDERS', 'Boulder Slopes', 'hill', '#7c5a45', ['●', '∩'], [
             ('Tumbling Boulder Field', 2, ['●'], None), ('Landslide Scar', 1, ['∴', '●'], '#6e4f3c')],
             perilous=True, desc='Boulders roll down without end.', adjs=['Crushing', 'Tumbling', 'Shattered'],
             nouns=['Crushed Camp', 'Boulder Shelter'])],
         'landmarks': [('Malagard', ('hill', 'mountain'))]},
        {'id': 'maladomini', 'name': 'Maladomini',
         'desc': 'Seventh layer, ruled by Baalzebul: a landscape of ruined cities, quarries and slag heaps, '
                 'begun and abandoned over and over at his whim.',
         'climate': 30, 'bias': {'BAA_FIRE': 0.4, 'BAA_BADLANDS': 1.6, 'BAA_ROCK': 1.4},
         'add': [X('BAA_RUINS', 'Abandoned Cities and Quarries', 'flat', '#6b5b50', ['♜', '∴'], [
             ('Ruined Avenues', 2, ['♜'], None), ('Quarry Pits', 1, ['○', '∴'], '#5f5047'),
             ('Slag Mounds', 1, ['∩'], '#75655a')])],
         'landmarks': [('The Palace of Baalzebul', ('flat', 'hill'))]},
        {'id': 'cania', 'name': 'Cania',
         'desc': 'Eighth layer, ruled by Mephistopheles: a bitterly cold realm of glaciers and howling '
                 'blizzards, with the citadel of Mephistar carved into the ice.',
         'climate': -24, 'bias': {'BAA_FIRE': 0, 'BAA_MIRES': 0, 'BAA_BADLANDS': 0.1, 'BAA_CRAGS': 1.6},
         'water': {'river': False, 'lake_name': 'Frozen Lake', 'lake_color': '#a5c3d9'},
         'add': [X('BAA_GLACIER', 'Glaciers of Cania', 'cold', '#e2e8f0', ['❄', '▲'], [
             ('Glacier', 2, ['❄'], None), ('Blizzard Wastes', 1, ['∼', '❄'], '#d6dee8')])],
         'landmarks': [('Mephistar, citadel in the ice', ('cold', 'mountain'))]},
        {'id': 'nessus', 'name': 'Nessus',
         'desc': 'Ninth and deepest layer, ruled by Asmodeus: a dark land of deep rifts and canyons, with the '
                 'citadel of Malsheem at the bottom of the greatest pit.',
         'climate': 18, 'bias': {'BAA_FIRE': 0.2, 'BAA_RIDGES': 1.6, 'BAA_CRAGS': 1.6},
         'add': [X('BAA_RIFTS', 'Rifts of Nessus', 'mountain', '#292524', ['Λ', '●'], [
             ('Bottomless Rift', 2, ['●'], None), ('Canyon Walls', 1, ['Λ'], '#322d2b')], perilous=True,
             desc='Canyons that seem to fall forever.', adjs=['Abyssal', 'Dark', 'Sheer'],
             nouns=['Pit Fiend Garrison', 'Rift Fortress'])],
         'landmarks': [('Malsheem, citadel of Asmodeus', ('mountain', 'flat'))]},
    ],
    'acheron': [
        {'id': 'avalas', 'name': 'Avalas'},
        {'id': 'thuldanin', 'name': 'Thuldanin',
         'desc': 'Cubes whose surfaces are strewn with petrified wreckage: weapons, war machines and relics of '
                 'every era, all turned to stone and preserved forever.',
         'climate': 10, 'bias': {'ACH_SHATTER': 1.8, 'ACH_CLASH': 0.5},
         'add': [X('ACH_PETRIFIED', 'Petrified Wreckage', 'dry', '#78716c', ['⚔', '∴'], [
             ('Stone War Machines', 2, ['⚔'], None), ('Petrified Relic Field', 1, ['∴', '⚔'], '#6c655f')])],
         'landmarks': [('The Graveyard of War Machines', ('dry', 'flat'))]},
        {'id': 'tintibulus', 'name': 'Tintibulus',
         'desc': 'Immense geometric shapes of volcanic rock tumbling slowly against each other, ground smooth by '
                 'endless collisions.',
         'climate': 14, 'bias': {'ACH_RUST': 0.3, 'ACH_RIDGES': 1.6},
         'add': [X('ACH_GEOMETRY', 'Grinding Geometry', 'hill', '#52525b', ['◭', '∩'], [
             ('Basalt Prisms', 2, ['◭'], None), ('Grinding Faces', 1, ['∩', '◭'], '#48484f')])]},
        {'id': 'ocanthus', 'name': 'Ocanthus',
         'desc': 'The deepest layer: a blackness filled with drifting razor-sharp shards of ice that slice '
                 'anything caught among them.',
         'climate': -14, 'bias': {'ACH_RUST': 0.2, 'ACH_IRON': 0.5, 'ACH_EDGE': 1.6},
         'add': [X('ACH_ICEBLADES', 'Razor Ice Shards', 'cold', '#bfdbfe', ['❅', 'Λ'], [
             ('Drifting Ice Blades', 2, ['❅'], None), ('Shard Storm', 1, ['Λ', '❅'], '#a8c9f0')], perilous=True,
             desc='Ice shards slice anything caught among them.', adjs=['Razor', 'Frozen', 'Slicing'],
             nouns=['Frozen Wreck', 'Shard-Torn Ruin'])]},
    ],
    'arcadia': [
        {'id': 'abellio', 'name': 'Abellio',
         'landmarks': [('Mount Clangeddin (realm of Clangeddin Silverbeard)', ('mountain', 'hill')),
                       ('Realm of Marduk', ('flat', 'hill'))]},
        {'id': 'buxenus', 'name': 'Buxenus',
         'desc': 'Much like Abellio but closely guarded: orderly lands with opposite seasons, home to realms '
                 'of magic, prophecy and the Mulhorandi powers.',
         'climate': 13, 'bias': {'ARC_TERRACE': 1.4, 'ARC_PROVING': 1.3},
         'landmarks': [('Heliopolis (realm of the Mulhorandi powers)', ('flat', 'hill')),
                       ("Azuth's Realm", ('hill', 'mountain')),
                       ("Savras's Realm", ('hill', 'flat'))]},
        {'id': 'third', 'name': 'Unnamed Layer',
         'desc': 'Arcadia\'s third layer is barely known; its name is not recorded. Portals to it are rare '
                 'and closely watched.',
         'climate': 11, 'bias': {'ARC_STORM': 1.6},
         'add': [X('ARC_HIDDEN', 'Sealed Perfect Lands', 'flat', '#c4d6a8', ['≡', '○'], [
             ('Unwalked Fields', 2, ['≡'], None), ('Watch-Gate Rings', 1, ['○', '≡'], '#b8cb9b')])]},
    ],
    # ------------------------------------------------------------------ the Abyss
    'abyss': [
        {'id': 'pazunia', 'name': 'the Plain of Infinite Portals', 'number': 1},
        {'id': 'grand_abyss', 'name': 'the Grand Abyss', 'number': 4,
         'desc': 'Layer 4: an immense, bottomless chasm opening off the first layer, its walls riddled with '
                 'portals to countless other layers. Contested by many demon lords.',
         'tilt': 2500.0, 'bias': {'ABY_RIFTS': 2.0, 'ABY_RIDGES': 1.6, 'ABY_MIRES': 0.3},
         'add': [X('ABY_CHASMWALL', 'Chasm Walls', 'mountain', '#3b1f2b', ['Λ', '◎'], [
             ('Portal-Riddled Cliffs', 2, ['◎'], None), ('Endless Drop', 1, ['●', 'Λ'], '#331a25')])]},
        {'id': 'blood_tor', 'name': 'the Blood Tor', 'number': 13,
         'desc': 'Layer 13: a great tor of rock rising from a blood-red land, claimed by evil powers of '
                 'misfortune and the sea.',
         'bias': {'ABY_RIDGES': 1.8, 'ABY_BONES': 1.3},
         'landmarks': [('The Blood Tor', ('hill', 'mountain'))]},
        {'id': 'iron_wastes', 'name': 'the Iron Wastes', 'number': 23,
         'desc': 'Layer 23, ruled by Kostchtchie: a frozen wasteland of ice and iron-hard ground swept by '
                 'bitter winds, home to frost giants and their demon prince.',
         'climate': -18, 'bias': {'ABY_RAZORVINE': 0.2, 'ABY_MIRES': 0.2, 'ABY_ASH': 0.3},
         'add': [X('ABY_FROZENIRON', 'Frozen Iron Wastes', 'cold', '#94a3b8', ['❅', '∴'], [
             ('Iron-Hard Ice', 2, ['❅'], None), ('Frost Giant Steading Lands', 1, ['⌂', '❅'], '#8796ab')])],
         'landmarks': [('Fortress of Kostchtchie', ('cold', 'mountain'))]},
        {'id': 'azzagrat', 'name': 'Azzagrat', 'number': '45-47',
         'desc': 'Layers 45 to 47, the Triple Realm of Graz\'zt, the Dark Prince: decadent cities and rich '
                 'lands under a sky that is never fully dark, linked across three layers.',
         'climate': 22, 'bias': {'ABY_PORTALS': 1.4, 'ABY_RAZORVINE': 0.6, 'ABY_BONES': 0.6},
         'add': [X('ABY_DECADENT', 'Decadent Countryside', 'flat', '#5b2a4e', ['⌂', '·'], [
             ('Pleasure Estates', 2, ['⌂'], None), ('Shadow Orchards', 1, ['♣', '·'], '#522646')])],
         'landmarks': [('Zelatar, city of Graz\'zt', ('flat', 'hill')),
                       ('The Argent Palace', ('flat', 'hill'))]},
        {'id': 'demonweb', 'name': 'the Demonweb Pits', 'number': 66,
         'desc': 'Layer 66, realm of Lolth, the Spider Queen: a web of black strands stretched across an '
                 'endless void, with tunnels and pits beneath and her iron fortress at its heart.',
         'climate': 18, 'water': {'lake': False, 'river': False},
         'bias': {'ABY_MIRES': 0, 'ABY_ASH': 0.3, 'ABY_RIFTS': 1.6},
         'add': [X('ABY_WEB', 'Web Strands', 'flat', '#1f1f2e', ['◎', '·'], [
             ('Web Bridges', 2, ['◎'], None), ('Cocoon Clusters', 1, ['●', '◎'], '#262636')], perilous=True,
             desc='Strands over an endless void.', adjs=['Webbed', 'Spider-Haunted', 'Silken'],
             nouns=['Drow Outpost', 'Yochlol Shrine', 'Cocoon Larder'])],
         'landmarks': [('The Spider Queen\'s Iron Fortress', ('flat',))]},
        {'id': 'smaragd', 'name': 'Smaragd', 'number': 74,
         'desc': 'Layer 74, jungle realm of the serpent powers: a steaming emerald jungle of ruined temples, '
                 'home to yuan-ti and stranger things.',
         'climate': 30, 'bias': {'ABY_RAZORVINE': 2.5, 'ABY_MIRES': 1.5, 'ABY_ASH': 0.2},
         'add': [X('ABY_EMERALD', 'Emerald Jungle', 'forest', '#14532d', ['♣', '⌂'], [
             ('Steaming Jungle', 2, ['♣'], None), ('Serpent Temple Ruins', 1, ['⌂', '♣'], '#166534')])],
         'landmarks': [('Temple of the Serpent Powers', ('forest',))]},
        {'id': 'emessu', 'name': 'the Emessu Tunnels', 'number': 79,
         'desc': 'Layer 79, realm of Anarazel: a maze of dark tunnels and caverns where darkness itself '
                 'seems alive.',
         'climate': 16, 'bias': {'ABY_RIDGES': 1.6, 'ABY_BARRENS': 0.5},
         'add': [X('ABY_TUNNELS', 'Living Darkness Tunnels', 'hill', '#1c1917', ['∩', '●'], [
             ('Black Tunnels', 2, ['∩'], None), ('Breathing Cavern', 1, ['●', '∩'], '#24201d')])]},
        {'id': 'gaping_maw', 'name': 'the Gaping Maw', 'number': 88,
         'desc': 'Layer 88, realm of Demogorgon, Prince of Demons: a primeval jungle continent ringed by an '
                 'endless sea and brine flats, with his twin-towered fortress rising from the water.',
         'climate': 28, 'sea_frac': (0.4, 0.55),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Brine Sea', 'ocean_color': '#134e4a'},
         'bias': {'ABY_RAZORVINE': 2.0, 'ABY_MIRES': 1.5},
         'add': [X('ABY_BRINE', 'Brine Flats', 'dry', '#a3a38a', ['∴', '·'], [
             ('Salt Crust', 2, ['∴'], None), ('Brine Pools', 1, ['○', '∴'], '#98987f')])],
         'landmarks': [('Abysm, twin-towered fortress of Demogorgon', ('flat', 'hill'))]},
        {'id': 'shadowsea', 'name': 'the Shadowsea', 'number': 89,
         'desc': 'Layer 89, realm of Dagon: a black, lightless ocean of unknown depth where ancient things stir '
                 'below the surface.',
         'climate': 10, 'sea_frac': (0.5, 0.65),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Shadowsea', 'ocean_color': '#0f172a'},
         'bias': {'ABY_RAZORVINE': 0.3},
         'landmarks': [('Drowned Temple of Dagon', ('flat', 'hill'))]},
        {'id': 'thanatos', 'name': 'Thanatos', 'number': 113,
         'desc': 'Layer 113, long the realm of Orcus: a frozen land of endless graveyards, mausoleums and '
                 'restless dead under a dark sky.',
         'climate': -4, 'bias': {'ABY_BONES': 2.5, 'ABY_RAZORVINE': 0.3, 'ABY_ASH': 0.5},
         'add': [X('ABY_GRAVES', 'Endless Graveyards', 'flat', '#4b4453', ['†', '☠'], [
             ('Tombstone Fields', 2, ['†'], None), ('Mausoleum Rows', 1, ['⌂', '†'], '#433d4a')], perilous=True,
             desc='The dead do not rest here.', adjs=['Restless', 'Cold', 'Necrotic'],
             nouns=['Ghoul Warren', 'Mausoleum', 'Bone Chapel'])],
         'landmarks': [('Naratyr, city of the dead', ('flat', 'hill')),
                       ('Everlost, the bone citadel', ('hill', 'mountain'))]},
        {'id': 'hollows_heart', 'name': 'Hollow\'s Heart', 'number': 176,
         'desc': 'Layer 176, realm of Fraz-Urb\'luu, Prince of Deception: a featureless land that takes on '
                 'whatever shape its master\'s illusions give it.',
         'bias': {'ABY_PORTALS': 1.2},
         'add': [X('ABY_ILLUSION', 'Shifting Illusions', 'flat', '#6b6b80', ['◎', '·'], [
             ('Mirage Lands', 2, ['◎'], None), ('False Paradise', 1, ['✿', '◎'], '#76768c')], perilous=True,
             desc='Nothing here is what it seems.', adjs=['False', 'Shifting', 'Deceiving'],
             nouns=['False Palace', 'Illusory Shrine'])]},
        {'id': 'rotting_plain', 'name': 'the Rotting Plain', 'number': 181,
         'desc': 'Layer 181, realm of Laogzed, the troglodyte power: a vast plain of rotting muck and filth.',
         'climate': 26, 'bias': {'ABY_MIRES': 2.5, 'ABY_ASH': 0.3},
         'add': [X('ABY_ROT', 'Rotting Muck', 'wetland', '#4d4a2e', ['≋', '·'], [
             ('Filth Plain', 2, ['≋'], None), ('Troglodyte Wallows', 1, ['∩', '≋'], '#555233')])]},
        {'id': 'slime_pits', 'name': 'Shedaklah, the Slime Pits', 'number': 222,
         'desc': 'Layer 222, ruled by Juiblex and Zuggtmoy: a fetid land of ooze, fungus and slime around a '
                 'bubbling sea of amoebic filth.',
         'climate': 24, 'sea_frac': (0.25, 0.4),
         'water': {'ocean': True, 'ocean_default': True, 'ocean_name': 'Amoebic Sea', 'ocean_color': '#3f6212',
                   'lake_name': 'Slime Pool', 'lake_color': '#65a30d'},
         'bias': {'ABY_MIRES': 2.0, 'ABY_RAZORVINE': 0.4},
         'add': [X('ABY_FUNGUS', 'Fungus Forests', 'forest', '#6b4f7a', ['♣', '●'], [
             ('Giant Toadstools', 2, ['♣'], None), ('Spore Clouds', 1, ['∵', '●'], '#755987')])],
         'landmarks': [('Court of Zuggtmoy', ('forest', 'wetland'))]},
        {'id': 'woeful_escarand', 'name': 'Woeful Escarand', 'number': 400,
         'desc': 'Layer 400, ruled by the nalfeshnee Lords of Woe: a grim land where souls are judged and '
                 'sorted, and despair hangs in the air.',
         'bias': {'ABY_BONES': 1.6, 'ABY_BARRENS': 1.3},
         'landmarks': [('Hall of the Lords of Woe', ('flat', 'hill'))]},
        {'id': 'death_dells', 'name': 'the Death Dells', 'number': 422,
         'desc': 'Layer 422, realm of Yeenoghu, the gnoll prince: a cruel, desolate land of dry ravines and '
                 'killing grounds stalked by gnoll packs.',
         'climate': 32, 'bias': {'ABY_ASH': 1.8, 'ABY_RIDGES': 1.4, 'ABY_MIRES': 0.2},
         'add': [X('ABY_DELLS', 'Killing Dells', 'hill', '#7c5a3a', ['∩', '☠'], [
             ('Dry Ravines', 2, ['∩'], None), ('Gnoll Hunting Grounds', 1, ['☠', '∩'], '#714f33')])],
         'landmarks': [('Yeenoghu\'s Hunting Lodge', ('hill', 'dry'))]},
        {'id': 'androlynne', 'name': 'Androlynne', 'number': 471,
         'desc': 'Layer 471, haunt of Pale Night, the Mother of Demons: a land of ghostly white veils and '
                 'unsettling quiet.',
         'climate': 8, 'bias': {'ABY_BARRENS': 1.4},
         'add': [X('ABY_VEILS', 'Pale Veil Lands', 'flat', '#d4d4d8', ['∼', '·'], [
             ('Drifting Veils', 2, ['∼'], None), ('Hushed Ruins', 1, ['⌂', '∼'], '#c8c8cd')])]},
        {'id': 'torremor', 'name': 'Torremor', 'number': 503,
         'desc': 'Layer 503, realm of Pazuzu: a sky of endless air dotted with floating towers and rocks, '
                 'where winged demons rule.',
         'tilt': 1200.0, 'bias': {'ABY_RIDGES': 1.6, 'ABY_MIRES': 0.2},
         'add': [X('ABY_SKYROCK', 'Floating Rocks', 'mountain', '#a8a29e', ['▲', '∼'], [
             ('Floating Crags', 2, ['▲'], None), ('Wind Towers', 1, ['♜', '∼'], '#9c9590')])],
         'landmarks': [('The Spire of Pazuzu', ('mountain',))]},
        {'id': 'shendilavri', 'name': 'Shendilavri', 'number': 570,
         'desc': 'Layer 570, realm of Malcanthet, Queen of the Succubi: a land of seductive beauty, gardens '
                 'and pleasure palaces hiding cruelty.',
         'climate': 24, 'bias': {'ABY_BONES': 0.3, 'ABY_RAZORVINE': 0.8},
         'add': [X('ABY_GARDENS', 'Seductive Gardens', 'forest', '#9d4b73', ['✿', '♣'], [
             ('Perfumed Gardens', 2, ['✿'], None), ('Pleasure Palaces', 1, ['⌂', '✿'], '#914469')])],
         'landmarks': [('Palace of Malcanthet', ('forest', 'flat'))]},
        {'id': 'endless_maze', 'name': 'the Endless Maze', 'number': 600,
         'desc': 'Layer 600, realm of Baphomet: an infinite labyrinth whose walls and corridors trap and hunt '
                 'all who enter.',
         'bias': {'ABY_RIDGES': 1.4, 'ABY_MIRES': 0.2},
         'add': [X('ABY_MAZE', 'Labyrinth Walls', 'hill', '#57534e', ['≡', '◭'], [
             ('Maze Corridors', 2, ['≡'], None), ('Minotaur Lair', 1, ['◭', '≡'], '#4e4a45')], perilous=True,
             desc='Every turn leads deeper in.', adjs=['Endless', 'Twisting', 'Hunting'],
             nouns=['Dead End Shrine', 'Minotaur Den'])],
         'landmarks': [('Lyktion, palace at the maze\'s heart', ('hill', 'flat'))]},
        {'id': 'zionyn', 'name': 'Zionyn', 'number': 663,
         'desc': 'Layer 663, realm of Obox-ob, Prince of Vermin: a land crawling with insects and vermin of '
                 'every size.',
         'climate': 28, 'bias': {'ABY_MIRES': 1.4, 'ABY_RAZORVINE': 1.2},
         'add': [X('ABY_VERMIN', 'Vermin-Crawling Lands', 'flat', '#5a4a2a', ['∵', '∴'], [
             ('Insect Swarm Fields', 2, ['∵'], None), ('Giant Hive Mounds', 1, ['∩', '∵'], '#514225')],
             perilous=True, desc='Everything crawls.', adjs=['Crawling', 'Swarming', 'Chitinous'],
             nouns=['Hive Mound', 'Carapace Ruin'])]},
    ],
}


def layer_choices(plane):
    """[(layer id, display label)] for a plane; empty for planes without layers."""
    out = []
    for i, L in enumerate(LAYERS.get(plane, [])):
        num = L.get('number')
        if num is not None:
            label = f"Layer {num}: {L['name'][0].upper() + L['name'][1:]}"
        else:
            label = f"{L['name'][0].upper() + L['name'][1:]} ({ORDINALS[i] if i < len(ORDINALS) else str(i + 1) + 'th'} layer)"
        out.append((L['id'], label))
    return out


def layer_label(plane, layer_id):
    for i, (lid, label) in enumerate(layer_choices(plane)):
        if lid == layer_id:
            return label
    return None


def layer_spec(plane, layer_id):
    """(index, spec) of a layer, or (0, None) when unknown or the plane has no layers."""
    for i, L in enumerate(LAYERS.get(plane, [])):
        if L['id'] == layer_id:
            return i, L
    return 0, None

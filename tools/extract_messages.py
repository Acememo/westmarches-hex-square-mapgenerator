"""Collect every interface text into locales/messages.json.

Run from the project folder:  python tools/extract_messages.py

It finds the texts passed to _(), _n() and N_() in the app's modules, plus the
setting content shown in the interface (terrain and subtype names, settlement
types, water names...). Texts already in messages.json keep their position, so
existing translations stay valid; new texts are added at the end, and
tools/check_translations.py lists what each language still needs.
"""
import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
MODULES = ['hex_map_generator.py', 'shape_editor.py', 'view3d.py', 'render.py']


def code_texts():
    out = []
    for mod in MODULES:
        tree = ast.parse(open(os.path.join(ROOT, mod), encoding='utf-8').read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('_', '_n', 'N_')
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                out.append((node.lineno, mod, node.args[0].value))
    order = {m: i for i, m in enumerate(MODULES)}
    return [t for _l, _m, t in sorted(out, key=lambda x: (order[x[1]], x[0]))]


def content_texts():
    import render
    import setting_data as sd
    out = ['hex', 'hexes', 'square', 'squares', 'Hex', 'Square', 'frigid', 'cold', 'temperate', 'warm', 'hot',
           'River', 'Dark frontier']
    out += [n for _k, n in sd.SETTINGS] + [n for _k, n in sd.plane_choices()]
    out += [p for _n, p in sd.OUTLANDS_GATE_TOWNS]
    out += list(render.COORD_FORMATS.values())
    for p in sd.all_profiles() + sd.all_layer_profiles():
        out += [p['name'], p['perilous_label'], p['capital'], p['ocean']['name'], p['lake']['name'],
                p['water'].get('river_label', 'River')]
        if p['setting'] == 'planescape' and not p.get('layer_id'):
            out.append(p.get('layer', ''))
        out += [n for n, _w in p['settlements']]
        for tid in p['land_order'] + ['OCEAN', 'LAKE']:
            t = p['terrains'][tid]
            out.append(t['name'])
            out += [s['name'] for s in t['subtypes']]
    return out


def main():
    path = os.path.join(ROOT, 'locales', 'messages.json')
    try:
        existing = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        existing = []
    seen = set(existing)
    added = []
    for t in code_texts() + content_texts():
        if t and t not in seen:
            seen.add(t)
            added.append(t)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(existing + added, f, ensure_ascii=False, indent=0)
    print(f'{len(existing)} texts kept, {len(added)} added, {len(existing) + len(added)} in all')


if __name__ == '__main__':
    main()

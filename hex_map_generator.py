"""
Hex Map Generator for West Marches D&D Campaigns (CustomTkinter Edition)
A modern desktop application for generating hex-based exploration maps.

Supports Generic Fantasy, the Forgotten Realms and Planescape (every Outer
Plane, including the Outlands), per-map terrain selection, height data with
water that follows it, terrain subtypes, saved faction/place lists and
Foundry VTT scene export.
"""

import json
import math
import os
import random
import sys
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

import copy

import customtkinter as ctk

import foundry_export
import i18n
from i18n import N_, _, _n
import render
import roll20_export
import setting_data as sd
import talespire_export
import view3d

# Shown through _() where they are used (river directions and features).
COMPASS_WORDS = (N_('E'), N_('NE'), N_('N'), N_('NW'), N_('W'), N_('SW'), N_('S'), N_('SE'),
                 N_('Waterfall'), N_('Rapids'), N_('Delta'))
CLIMATES = [(N_('Cold'), 'cold'), (N_('Temperate'), 'temperate'), (N_('Warm'), 'warm'), (N_('Tropical'), 'tropical')]
from map_generation import HEIGHT_DEFAULTS, MapGenerator, grid_geometry

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

if sys.platform.startswith('win'):
    SYMBOL_FONT, LABEL_FONT = 'Segoe UI Symbol', 'Segoe UI'
elif sys.platform == 'darwin':
    SYMBOL_FONT, LABEL_FONT = 'Apple Symbols', 'Helvetica'
else:
    SYMBOL_FONT, LABEL_FONT = 'DejaVu Sans', 'DejaVu Sans'

SECTION_BORDER = '#475569'           # setup screen section frames
SECTION_BG = '#1e293b'
SECTION_HEAD = '#334155'
SECTION_ROW = '#243247'
SECTION_ACCENT = '#38bdf8'

ZOOM_MIN, ZOOM_MAX = 5, 140         # cell size limits (px) on the map screen
ZOOM_STEP_WHEEL, ZOOM_STEP_BUTTON = 1.15, 1.35
ZOOM_REDRAW_MS = 180                 # crisp redraw this long after the last zoom step

SETTING_NAMES = dict(sd.SETTINGS)
PLANE_NAMES = dict(sd.plane_choices())


def setting_by_name(label):
    """Setting key for a (translated) setting name shown in the menu."""
    return {_(n): k for k, n in sd.SETTINGS}.get(label, 'generic')


def plane_by_name(label):
    return {_(n): k for k, n in sd.plane_choices()}.get(label, 'outlands')


def layer_labels(plane):
    """[(layer id, translated label)] for a Planescape plane's layers."""
    import planescape_layers as pl
    out = []
    for i, L in enumerate(pl.LAYERS.get(plane, [])):
        name = L['name'][0].upper() + L['name'][1:]
        if L.get('number') is not None:
            out.append((L['id'], _('Layer {n}: {name}', n=L['number'], name=name)))
        else:
            out.append((L['id'], _('{name} (layer {n})', name=name, n=i + 1)))
    return out


def layer_text(profile):
    """The current layer of a Planescape profile, translated where it can be."""
    import planescape_layers as pl
    idx, spec = pl.layer_spec(profile.get('plane'), profile.get('layer_id'))
    if spec is None:
        return _(profile.get('layer', ''))
    return dict(layer_labels(profile['plane'])).get(spec['id'], profile.get('layer', ''))
WATER_LABELS = {'OCEAN': N_('Ocean / sea'), 'LAKE': N_('Lakes'), 'RIVER': N_('Rivers')}

# Kept for compatibility with code that imported these names
STANDARD_TERRAINS = {k: v for k, v in sd.get_profile('generic')['terrains'].items() if not v['perilous']}
GRIMDARK_TERRAINS = {k: v for k, v in sd.get_profile('generic')['terrains'].items() if v['perilous']}
ALL_TERRAINS = sd.get_profile('generic')['terrains']


def climate_word(t):
    if t <= -5:
        return 'frigid'
    if t <= 5:
        return 'cold'
    if t <= 15:
        return 'temperate'
    if t <= 24:
        return 'warm'
    return 'hot'


class HexMapApp:
    """Main application class using CustomTkinter"""

    def __init__(self, root):
        self.root = root
        self.root.title(_('Hex Map Generator - West Marches'))
        self.root.geometry("1280x820")

        self.current_screen = 'menu'
        self.map_data = None
        self.profile = sd.get_profile('generic')
        self.settings = {
            'hex_size': 25,
            'show_grid': True,
            'show_coordinates': False,
            'elevation_shading': True,
            'show_rivers': True,
            'show_labels': True,
            'units': 'm',
            'language': None,          # None until chosen: the computer's language if the app has it
        }
        self.load_settings()
        i18n.set_language(self.settings.get('language') or i18n.system_language())
        self.root.title(_('Hex Map Generator - West Marches'))
        self.setup_data = {
            'start_direction': 'W',
            'factions': [],
            'custom_locations': [],      # repeatable places
            'unique_places': [],         # placed once each
            'grid_type': 'hex',
            'map_width': 25,
            'map_height': 20,
            'setting': 'generic',
            'plane': 'outlands',
            'gate_town': 'Random',
            'layers': {},            # chosen layer per Planescape plane
            'seed': '',
            'frontier_pct': 40,
            'climate': 'temperate',
            'shape': None,
            'heights': dict(HEIGHT_DEFAULTS),
            'terrain_choices': {},
            'water_choices': {},
        }
        self.selected_hex = None
        self.height_view = False
        self.view3d = None
        self.shape_state = None        # shape editor state, so "Edit Shape" reopens it
        self.zoom_size = None          # current cell size on the map screen (None = settings default)
        self.paint_mode = False        # painting water on the map screen
        self.sculpt_mode = False       # sculpting land heights on the map screen
        self.paint_rivers = []         # painted river strokes (lists of cells), not yet applied
        self.sculpt_pending = {}       # (q, r) -> new ground height (m), current stroke
        self.paint_edits = {}          # (q, r) -> tool, not yet applied
        self.paint_undo = []           # snapshots of (grid, water_bodies) before each change
        self._flash_job = None
        self._zoom_job = None
        self._drag = None

        self.container = ctk.CTkFrame(root)
        self.container.pack(fill='both', expand=True)
        self.show_menu()

    # ------------------------------------------------------------- helpers
    def clear_screen(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    SECTION_ICONS = {'Map Size': '📐', 'Map Shape': '🗺', 'Campaign Setting': '📜', 'Starting Direction': '🧭',
                     'Dark Frontier Percentage': '☠', 'Terrain Height': '⛰', 'Terrain Types': '🌲',
                     'Factions': '⚔', 'Custom Places': '★'}

    def section(self, parent, title):
        """A clearly bordered block with a header bar, so each setup section stands apart."""
        outer = ctk.CTkFrame(parent, border_width=2, border_color=SECTION_BORDER, corner_radius=12,
                             fg_color=SECTION_BG)
        outer.pack(fill='x', pady=(0, 18), padx=10)
        head = ctk.CTkFrame(outer, fg_color=SECTION_HEAD, corner_radius=10)
        head.pack(fill='x', padx=4, pady=(4, 0))
        icon = next((v for k, v in self.SECTION_ICONS.items() if _(k) == title), '•')
        ctk.CTkLabel(head, text=f"{icon}  {title}", font=("Arial", 15, "bold"), anchor='w').pack(
            side='left', padx=14, pady=8)
        ctk.CTkFrame(outer, height=3, fg_color=SECTION_ACCENT, corner_radius=2).pack(fill='x', padx=14,
                                                                                     pady=(0, 10))
        return outer

    def tint_sections(self, scroll):
        """Inner rows of each setup section take a shade of the section colour instead of plain grey."""
        default = ctk.ThemeManager.theme['CTkFrame']['fg_color']
        default_top = ctk.ThemeManager.theme['CTkFrame'].get('top_fg_color', default)

        def walk(w):
            for ch in w.winfo_children():
                if isinstance(ch, ctk.CTkFrame) and not isinstance(ch, ctk.CTkScrollableFrame):
                    try:
                        if ch.cget('fg_color') in (default, default_top):
                            ch.configure(fg_color=SECTION_ROW)
                    except (tk.TclError, ValueError):
                        pass
                walk(ch)
        for sec in scroll.winfo_children():
            if isinstance(sec, ctk.CTkFrame) and sec.cget('fg_color') == SECTION_BG:
                walk(sec)

    def current_setup_profile(self):
        setting = self.setup_data['setting']
        plane = self.setup_data['plane'] if setting == 'planescape' else None
        layer = self.setup_data.get('layers', {}).get(plane) if plane else None
        return sd.get_profile(setting, plane, layer)

    # ---------------------------------------------------------------- menu
    # ------------------------------------------------------------ settings file
    @staticmethod
    def settings_path():
        """Where settings are kept between runs (per user)."""
        base = os.environ.get('APPDATA') if sys.platform.startswith('win') else None
        base = base or os.path.join(os.path.expanduser('~'), '.config')
        return os.path.join(base, 'westmarches-mapgen', 'settings.json')

    def load_settings(self):
        try:
            with open(self.settings_path(), encoding='utf-8') as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                self.settings.update({k: v for k, v in saved.items() if k in self.settings or k in (
                    'coord_format', 'export_coords', 'export_coords_scope')})
        except (OSError, ValueError):
            pass

    def save_settings_file(self):
        try:
            os.makedirs(os.path.dirname(self.settings_path()), exist_ok=True)
            with open(self.settings_path(), 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2)
        except OSError:
            pass

    def set_language(self, code, redraw=None):
        """Switch the whole interface to another language and redraw the current screen."""
        if code == i18n.get_language():
            return
        if self.current_screen == 'setup':
            self.store_setup_choices()
        i18n.set_language(code)
        self.settings['language'] = code
        self.save_settings_file()
        self.root.title(_('Hex Map Generator - West Marches'))
        (redraw or self.show_menu)()

    def language_menu(self, parent, redraw=None, width=200):
        """A menu of the interface languages, each in its own language."""
        by_name = {name: code for code, name in i18n.LANGUAGES}
        var = tk.StringVar(value=i18n.LANGUAGE_NAMES[i18n.get_language()])
        return ctk.CTkOptionMenu(parent, values=[n for _c, n in i18n.LANGUAGES], variable=var, width=width,
                                 command=lambda v: self.set_language(by_name.get(v, 'en'), redraw))

    def show_menu(self):
        self.close_3d_view()
        self.clear_screen()
        self.current_screen = 'menu'
        self.root.title(_('Hex Map Generator - West Marches'))

        lang_row = ctk.CTkFrame(self.container, fg_color='transparent')
        lang_row.place(relx=1.0, x=-16, y=14, anchor='ne')
        ctk.CTkLabel(lang_row, text="🌐 " + _('Language:'), font=("Arial", 12)).pack(side='left', padx=(0, 6))
        self.language_menu(lang_row, self.show_menu, width=190).pack(side='left')

        menu_frame = ctk.CTkFrame(self.container)
        menu_frame.place(relx=0.5, rely=0.5, anchor='center')

        ctk.CTkLabel(menu_frame, text=_('Hex Map Generator'), font=("Arial", 32, "bold")).pack(pady=(20, 10))
        ctk.CTkLabel(menu_frame, text=_('West Marches Campaign Tool'), font=("Arial", 14)).pack(pady=(0, 30))

        for text, cmd in ((_('📍 New Map'), self.show_setup), (_('📂 Load Map'), self.load_map),
                          (_('⚙ Settings'), self.show_settings)):
            ctk.CTkButton(menu_frame, text=text, font=("Arial", 14, "bold"), height=50, width=300,
                          command=cmd).pack(padx=20, pady=10)

    # --------------------------------------------------------------- setup
    def show_setup(self):
        self.clear_screen()
        self.current_screen = 'setup'

        setup_frame = ctk.CTkFrame(self.container)
        setup_frame.pack(fill='both', expand=True, padx=20, pady=20)

        ctk.CTkButton(setup_frame, text=_('← Back'), width=80, command=self.leave_setup).pack(anchor='nw', pady=(0, 10))
        ctk.CTkLabel(setup_frame, text=_('Map Setup'), font=("Arial", 24, "bold")).pack(pady=(0, 20))

        scroll = ctk.CTkScrollableFrame(setup_frame, width=760, height=600)
        scroll.pack(fill='both', expand=True)

        # --- Map size and seed
        size_frame = self.section(scroll, _('Map Size'))
        size_inner = ctk.CTkFrame(size_frame)
        size_inner.pack(fill='x', padx=20, pady=10)
        self.width_var = tk.StringVar(value=str(self.setup_data['map_width']))
        self.height_var = tk.StringVar(value=str(self.setup_data['map_height']))
        self.seed_var = tk.StringVar(value=str(self.setup_data.get('seed', '')))
        self.size_entries = []
        self.size_labels = []
        for label, var, ph in ((_('Width ({cells}):'), self.width_var, ''), (_('Height ({cells}):'), self.height_var, ''),
                               (_('Seed (optional):'), self.seed_var, 'random')):
            f = ctk.CTkFrame(size_inner)
            f.pack(side='left', expand=True, fill='x', padx=10)
            lab = ctk.CTkLabel(f, text=label.format(cells=_(self.cells_word(self.setup_data['grid_type']))),
                               font=("Arial", 11))
            lab.pack(anchor='w')
            self.size_labels.append((lab, label))
            e = ctk.CTkEntry(f, textvariable=var, width=100, placeholder_text=ph)
            e.pack(fill='x', pady=5)
            self.size_entries.append(e)
        grow = ctk.CTkFrame(size_frame, fg_color='transparent')
        grow.pack(pady=(0, 10))
        ctk.CTkLabel(grow, text=_('Grid:'), font=("Arial", 12, "bold")).pack(side='left', padx=(0, 8))
        self.grid_var = tk.StringVar(value=_('Squares') if self.setup_data['grid_type'] == 'square' else _('Hexes'))
        ctk.CTkSegmentedButton(grow, values=[_('Hexes'), _('Squares')], variable=self.grid_var,
                               command=lambda _v: self.on_grid_change()).pack(side='left')
        ctk.CTkLabel(grow, text=_('  Squares use the 8-way grid: a diagonal step counts as one move.'),
                     font=("Arial", 10)).pack(side='left', padx=6)

        # --- Map shape
        shape_frame = self.section(scroll, _('Map Shape'))
        self.shape_label = ctk.CTkLabel(shape_frame, text="", font=("Arial", 11), wraplength=680, justify='left')
        self.shape_label.pack(pady=(0, 6))
        sb = ctk.CTkFrame(shape_frame, fg_color='transparent')
        sb.pack(pady=(0, 10))
        ctk.CTkButton(sb, text=_('🖼 Shape from Image…'), width=180, command=self.open_shape_editor).pack(
            side='left', padx=4)
        self.shape_edit_btn = ctk.CTkButton(sb, text=_('✏ Edit Shape'), width=120, command=self.open_shape_editor)
        self.shape_edit_btn.pack(side='left', padx=4)
        ctk.CTkButton(sb, text=_('▭ Rectangle'), width=120, fg_color="#6b7280", hover_color="#4b5563",
                      command=self.clear_shape).pack(side='left', padx=4)

        # --- Campaign setting
        set_frame = self.section(scroll, _('Campaign Setting'))
        row = ctk.CTkFrame(set_frame)
        row.pack(fill='x', padx=20, pady=(0, 5))
        ctk.CTkLabel(row, text=_('Setting:'), width=90, anchor='w').pack(side='left')
        self.setting_var = tk.StringVar(value=_(SETTING_NAMES[self.setup_data['setting']]))
        ctk.CTkOptionMenu(row, values=[_(n) for _k, n in sd.SETTINGS], variable=self.setting_var,
                          command=lambda _v: self.on_setting_change(), width=260).pack(side='left', padx=5)

        self.plane_row = ctk.CTkFrame(set_frame)
        ctk.CTkLabel(self.plane_row, text=_('Plane:'), width=90, anchor='w').pack(side='left')
        self.plane_var = tk.StringVar(value=_(PLANE_NAMES.get(self.setup_data['plane'], 'The Outlands')))
        ctk.CTkOptionMenu(self.plane_row, values=[_(n) for _k, n in sd.plane_choices()], variable=self.plane_var,
                          command=lambda _v: self.on_setting_change(), width=260).pack(side='left', padx=5)

        # Layer of the chosen plane; on the Outlands the same box picks the gate-town instead
        self.layer_row = ctk.CTkFrame(set_frame)
        self.layer_title = ctk.CTkLabel(self.layer_row, text=_('Layer:'), width=90, anchor='w')
        self.layer_title.pack(side='left')
        self.gate_by_label = {_('Random'): 'Random'}
        self.gate_by_label.update({_('{n} (gate to {p})', n=n, p=_(p)): n for n, p in sd.OUTLANDS_GATE_TOWNS})
        self.gate_values = list(self.gate_by_label)
        current_gate = self.setup_data.get('gate_town', 'Random')
        self.gate_label = next((lab for lab, town in self.gate_by_label.items() if town == current_gate),
                               _('Random'))
        self.layer_var = tk.StringVar(value='')
        self.layer_menu = ctk.CTkOptionMenu(self.layer_row, values=[''], variable=self.layer_var, width=300,
                                            dynamic_resizing=False, command=lambda _v: self.on_layer_change())
        self.layer_menu.pack(side='left', padx=5)
        self.layer_hint = ctk.CTkLabel(self.layer_row, text="", font=("Arial", 10))
        self.layer_hint.pack(side='left', padx=5)

        self.climate_row = ctk.CTkFrame(set_frame)
        ctk.CTkLabel(self.climate_row, text=_('Climate:'), width=90, anchor='w').pack(side='left')
        self.climate_var = tk.StringVar(value=dict((v, _(k)) for k, v in CLIMATES).get(
            self.setup_data.get('climate', 'temperate'), _('Temperate')))
        ctk.CTkOptionMenu(self.climate_row, values=[_(k) for k, _v in CLIMATES], variable=self.climate_var,
                          width=260).pack(side='left', padx=5)
        ctk.CTkLabel(self.climate_row, text=_('(sea ice and taiga when cold, jungle and mangroves when tropical)'),
                     font=("Arial", 10)).pack(side='left', padx=5)

        self.setting_desc = ctk.CTkLabel(set_frame, text="", font=("Arial", 11), wraplength=680, justify='left')
        self.setting_desc.pack(fill='x', padx=20, pady=(5, 10))

        # --- Starting direction
        dir_frame = self.section(scroll, _('Starting Direction'))
        self.dir_var = tk.StringVar(value=self.setup_data['start_direction'])
        dir_buttons = ctk.CTkFrame(dir_frame)
        dir_buttons.pack(pady=10)
        for text, value in [(_('North'), 'N'), (_('South'), 'S'), (_('East'), 'E'), (_('West'), 'W')]:
            ctk.CTkRadioButton(dir_buttons, text=text, variable=self.dir_var, value=value).pack(side='left', padx=10)
        self.dir_hint = ctk.CTkLabel(dir_frame, text="", font=("Arial", 10))
        self.dir_hint.pack(pady=(0, 8))

        # --- Dark frontier coverage
        frontier_frame = self.section(scroll, _('Dark Frontier Percentage'))
        frow = ctk.CTkFrame(frontier_frame, fg_color='transparent')
        frow.pack(pady=(0, 4))
        self.frontier_var = tk.IntVar(value=int(self.setup_data.get('frontier_pct', 40)))
        self.frontier_label = ctk.CTkLabel(frow, text=f"{self.frontier_var.get()}%", width=50,
                                           font=("Arial", 13, "bold"))
        ctk.CTkSlider(frow, from_=0, to=100, number_of_steps=100, variable=self.frontier_var, width=360,
                      command=lambda v: self.frontier_label.configure(text=f"{int(float(v))}%")).pack(
            side='left', padx=10)
        self.frontier_label.pack(side='left')
        self.frontier_var.trace_add('write', lambda *_e: self.frontier_label.configure(
            text=f"{int(float(self.frontier_var.get()))}%"))
        self.frontier_hint = ctk.CTkLabel(frontier_frame, text="", font=("Arial", 10), wraplength=680)
        self.frontier_hint.pack(pady=(0, 10))

        # --- Terrain height dynamics
        self.build_height_section(scroll)

        # --- Terrain selection
        terr_frame = self.section(scroll, _('Terrain Types'))
        btns = ctk.CTkFrame(terr_frame)
        btns.pack(pady=(0, 5))
        ctk.CTkButton(btns, text=_('Select All'), width=110, command=lambda: self.set_all_terrains(True)).pack(
            side='left', padx=5)
        ctk.CTkButton(btns, text=_('Clear All'), width=110, command=lambda: self.set_all_terrains(False)).pack(
            side='left', padx=5)
        ctk.CTkButton(btns, text=_('No Perilous Frontier'), width=160,
                      command=self.clear_perilous).pack(side='left', padx=5)
        self.terrain_box = ctk.CTkFrame(terr_frame)
        self.terrain_box.pack(fill='x', padx=20, pady=(5, 12))
        self.terrain_vars = {}
        self.water_vars = {}

        # --- Factions
        faction_frame = self.section(scroll, _('Factions'))
        self.faction_entry, self.faction_listbox = self._list_editor(
            faction_frame, _('Enter faction name'), self.add_faction, self.setup_data['factions'])
        fb = ctk.CTkFrame(faction_frame)
        fb.pack(pady=5)
        ctk.CTkButton(fb, text=_('Remove Selected'), width=140, fg_color="red", hover_color="dark red",
                      command=self.remove_faction).pack(side='left', padx=4)
        ctk.CTkButton(fb, text=_('Clear'), width=70, fg_color="#6b7280", hover_color="#4b5563",
                      command=lambda: self.clear_list('factions')).pack(side='left', padx=4)
        ctk.CTkButton(fb, text=_('⭐ Setting Defaults'), width=150, command=self.use_default_factions).pack(
            side='left', padx=4)
        fb2 = ctk.CTkFrame(faction_frame)
        fb2.pack(pady=(0, 10))
        ctk.CTkButton(fb2, text=_('💾 Save Factions'), width=150, fg_color="green", hover_color="dark green",
                      command=lambda: self.save_list('factions')).pack(side='left', padx=4)
        ctk.CTkButton(fb2, text=_('📂 Load Factions'), width=150,
                      command=lambda: self.load_list('factions')).pack(side='left', padx=4)
        self.faction_hint = ctk.CTkLabel(faction_frame, text="", font=("Arial", 10), wraplength=680)
        self.faction_hint.pack(pady=(0, 8))

        # --- Custom places: unique (once each) and repeatable
        location_frame = self.section(scroll, _('Custom Places'))
        self.place_entries, self.place_listboxes = {}, {}
        for kind, title, hint, ph in (
                ('unique_places', _('★ Unique places'),
                 _('Each one is placed exactly once, spread out across the map.'), _('e.g. Tomb of the Dragon King')),
                ('custom_locations', _('↻ Repeatable places'),
                 _('Can turn up many times, mixed in with the generated points of interest.'),
                 _('e.g. Goblin Camp'))):
            ctk.CTkLabel(location_frame, text=title, font=("Arial", 12, "bold"), anchor='w').pack(
                fill='x', padx=20, pady=(4, 0))
            ctk.CTkLabel(location_frame, text=hint, font=("Arial", 10), anchor='w').pack(fill='x', padx=20)
            entry, listbox = self._list_editor(location_frame, ph, lambda k=kind: self.add_place(k),
                                               self.setup_data[kind])
            self.place_entries[kind], self.place_listboxes[kind] = entry, listbox
            lb = ctk.CTkFrame(location_frame)
            lb.pack(pady=(0, 8))
            ctk.CTkButton(lb, text=_('Remove Selected'), width=140, fg_color="red", hover_color="dark red",
                          command=lambda k=kind: self.remove_place(k)).pack(side='left', padx=4)
            ctk.CTkButton(lb, text=_('Clear'), width=70, fg_color="#6b7280", hover_color="#4b5563",
                          command=lambda k=kind: self.clear_list(k)).pack(side='left', padx=4)
            other = 'custom_locations' if kind == 'unique_places' else 'unique_places'
            ctk.CTkButton(lb, text=_('⇄ Move to repeatable') if kind == 'unique_places' else _('⇄ Move to unique'),
                          width=160, fg_color="#475569", hover_color="#334155",
                          command=lambda k=kind, o=other: self.move_place(k, o)).pack(side='left', padx=4)
        lb2 = ctk.CTkFrame(location_frame)
        lb2.pack(pady=(4, 10))
        ctk.CTkButton(lb2, text=_('💾 Save Places'), width=150, fg_color="green", hover_color="dark green",
                      command=self.save_places).pack(side='left', padx=4)
        ctk.CTkButton(lb2, text=_('📂 Load Places'), width=150, command=self.load_places).pack(side='left', padx=4)

        ctk.CTkButton(scroll, text=_('▶ Generate Map'), font=("Arial", 16, "bold"), height=50, fg_color="green",
                      hover_color="dark green", command=self.generate_map).pack(pady=20)
        self.tint_sections(scroll)

        self.on_setting_change(initial=True)
        self.update_shape_ui()

    def _list_editor(self, parent, placeholder, add_cmd, items):
        entry_frame = ctk.CTkFrame(parent)
        entry_frame.pack(fill='x', padx=20, pady=10)
        entry = ctk.CTkEntry(entry_frame, placeholder_text=placeholder, width=300)
        entry.pack(side='left', padx=(0, 10))
        entry.bind('<Return>', lambda e: add_cmd())
        ctk.CTkButton(entry_frame, text=_('Add'), width=80, command=add_cmd).pack(side='left')
        box_frame = ctk.CTkFrame(parent)
        box_frame.pack(fill='x', padx=20, pady=(0, 10))
        listbox = tk.Listbox(box_frame, height=5, font=("Arial", 10), bg='#2b2b2b', fg='#e5e7eb',
                             selectbackground='#1f6aa5', highlightthickness=0, borderwidth=0)
        listbox.pack(fill='x')
        for item in items:
            listbox.insert(tk.END, item)
        return entry, listbox

    def leave_setup(self):
        self.store_setup_choices()
        self.show_menu()

    def store_setup_choices(self):
        """Remember the current setup screen selections."""
        if not hasattr(self, 'setting_var'):
            return
        try:
            self.setup_data['setting'] = setting_by_name(self.setting_var.get())
            self.setup_data['plane'] = plane_by_name(self.plane_var.get())
            self.store_layer_choice()
            self.setup_data['start_direction'] = self.dir_var.get()
            self.setup_data['seed'] = self.seed_var.get().strip()
            self.setup_data['frontier_pct'] = int(self.frontier_var.get())
            self.setup_data['climate'] = dict((_(k), v) for k, v in CLIMATES).get(self.climate_var.get(),
                                                                                 'temperate')
            self.setup_data['heights'] = self.read_heights()
            for key, var in (('map_width', self.width_var), ('map_height', self.height_var)):
                try:
                    self.setup_data[key] = int(var.get())
                except ValueError:
                    pass
        except tk.TclError:
            return
        self.store_terrain_choices()

    def store_terrain_choices(self):
        key = getattr(self, '_terrain_profile_key', None)
        if key and self.terrain_vars:
            try:
                self.setup_data['terrain_choices'][key] = [t for t, v in self.terrain_vars.items() if v.get()]
                self.setup_data['water_choices'][key] = [w for w, v in self.water_vars.items() if v.get()]
            except tk.TclError:
                pass

    def store_layer_choice(self):
        """Remember the layer (or, on the Outlands, the gate-town) shown in the layer box."""
        plane = self.setup_data.get('plane')
        value = self.layer_var.get()
        if plane == 'outlands':
            if value in self.gate_by_label:
                self.setup_data['gate_town'] = self.gate_by_label[value]
                self.gate_label = value
        else:
            lid = dict((lab, i) for i, lab in layer_labels(plane)).get(value)
            if lid:
                self.setup_data.setdefault('layers', {})[plane] = lid

    def on_layer_change(self):
        self.store_layer_choice()
        self.on_setting_change()

    def fill_layer_box(self, plane):
        """Layers of the plane, or the gate-towns on the Outlands, in the one box."""
        if plane == 'outlands':
            self.layer_title.configure(text=_('Gate-town:'))
            self.layer_menu.configure(values=self.gate_values, state='normal')
            self.layer_var.set(self.gate_label)
            self.layer_hint.configure(text=_('(your starting town)'))
            return None
        self.layer_title.configure(text=_('Layer:'))
        choices = layer_labels(plane)
        if not choices:
            self.layer_menu.configure(values=[_('A single infinite layer')], state='disabled')
            self.layer_var.set(_('A single infinite layer'))
            self.layer_hint.configure(text=_('(this plane has no layers)'))
            return None
        labels = [lab for _k, lab in choices]
        lid = self.setup_data.setdefault('layers', {}).get(plane)
        label = dict(choices).get(lid) or labels[0]
        self.layer_menu.configure(values=labels, state='normal')
        self.layer_var.set(label)
        self.layer_hint.configure(text=_n("({n} known layer)|({n} known layers)", len(labels)) if plane == 'abyss'
                                  else _n("({n} layer)|({n} layers)", len(labels)))
        return dict((lab, i) for i, lab in choices)[label]

    def on_setting_change(self, initial=False):
        if not initial:
            self.store_terrain_choices()
        setting = setting_by_name(self.setting_var.get())
        plane = plane_by_name(self.plane_var.get())
        self.setup_data['setting'] = setting
        self.setup_data['plane'] = plane
        layer = self.fill_layer_box(plane) if setting == 'planescape' else None
        profile = sd.get_profile(setting, plane, layer)

        self.plane_row.pack_forget()
        self.layer_row.pack_forget()
        self.climate_row.pack_forget()
        self.setting_desc.pack_forget()
        if setting == 'planescape':
            self.plane_row.pack(fill='x', padx=20, pady=5)
            self.layer_row.pack(fill='x', padx=20, pady=5)
        self.climate_row.pack(fill='x', padx=20, pady=5)
        desc = profile['desc']
        if setting == 'planescape':
            desc = f"{_(profile['plane_name'])} — {layer_text(profile)}.\n{desc}"
        self.setting_desc.configure(text=desc)
        self.setting_desc.pack(fill='x', padx=20, pady=(5, 10))

        if setting == 'planescape' and plane == 'outlands':
            self.dir_hint.configure(text=_('Your gate-town sits on this edge; the far side lies Spireward, where magic fades.'))
        else:
            self.dir_hint.configure(text=_('The far side of the map holds the {lower}.', lower=_(profile['perilous_label']).lower()))
        self.frontier_hint.configure(
            text=_('How much of the land the {lower} covers, measured from the far side of the map. 0% = none, 100% = the whole map. Only the perilous terrains ticked below are used; if none are ticked, there is no frontier.', lower=_(profile['perilous_label']).lower()))
        self.faction_hint.configure(
            text=_("If you leave the list empty, settlements use this setting's factions: ")
                 + ', '.join(profile['factions']))
        self.build_terrain_checkboxes(profile)

    def build_terrain_checkboxes(self, profile):
        for w in self.terrain_box.winfo_children():
            w.destroy()
        self._terrain_profile_key = profile['key']
        saved = self.setup_data['terrain_choices'].get(profile['key'])
        saved_water = self.setup_data['water_choices'].get(profile['key'])
        self.terrain_vars = {}
        self.water_vars = {}

        def group(title, ids):
            if not ids:
                return
            ctk.CTkLabel(self.terrain_box, text=title, font=("Arial", 12, "bold"), anchor='w').pack(
                fill='x', padx=8, pady=(8, 2))
            g = ctk.CTkFrame(self.terrain_box, fg_color='transparent')
            g.pack(fill='x', padx=8)
            for i, tid in enumerate(ids):
                t = profile['terrains'][tid]
                var = tk.BooleanVar(value=(tid in saved) if saved is not None else True)
                self.terrain_vars[tid] = var
                cb = ctk.CTkCheckBox(g, text=_(t['name']), variable=var, fg_color=t['color'],
                                     hover_color=t['color'], border_color=t['color'],
                                     checkmark_color='#111827' if render.luminance(t['color']) > 0.5 else '#ffffff')
                cb.grid(row=i // 3, column=i % 3, sticky='w', padx=6, pady=3)

        absent = {t for t, w in (profile.get('terrain_bias') or {}).items() if w == 0}
        land = [t for t in profile['land_order'] if t not in absent]   # terrains this layer has
        group(_('Land'), [t for t in land if not profile['terrains'][t]['perilous']])
        group(_(profile['perilous_label']), [t for t in land if profile['terrains'][t]['perilous']])

        ctk.CTkLabel(self.terrain_box, text=_('Water (placed to match the height data)'), font=("Arial", 12, "bold"),
                     anchor='w').pack(fill='x', padx=8, pady=(8, 2))
        g = ctk.CTkFrame(self.terrain_box, fg_color='transparent')
        g.pack(fill='x', padx=8, pady=(0, 6))
        water = profile['water']
        names = {'OCEAN': _(profile['ocean']['name']), 'LAKE': _(profile['lake']['name']),
                 'RIVER': _(water.get('river_label', 'River'))}
        for i, wid in enumerate(('OCEAN', 'LAKE', 'RIVER')):
            allowed = water[{'OCEAN': 'ocean', 'LAKE': 'lake', 'RIVER': 'river'}[wid]]
            default = water.get('ocean_default', True) if wid == 'OCEAN' else True
            on = (wid in saved_water) if saved_water is not None else default
            var = tk.BooleanVar(value=on and allowed)
            self.water_vars[wid] = var
            color = profile['ocean']['color'] if wid == 'OCEAN' else (
                profile['lake']['color'] if wid == 'LAKE' else water.get('river_color', '#60a5fa'))
            label = f"{_(WATER_LABELS[wid])} — {names[wid]}"
            cb = ctk.CTkCheckBox(g, text=label if allowed else _('{value} (not on this plane)', value=_(WATER_LABELS[wid])),
                                 variable=var, fg_color=color, hover_color=color, border_color=color,
                                 state='normal' if allowed else 'disabled')
            cb.grid(row=i, column=0, sticky='w', padx=6, pady=3)

    # ----------------------------------------------------- terrain height
    HEIGHT_WORDS = {
        'ruggedness': [N_('Very gentle'), N_('Gentle'), N_('Rolling'), N_('Moderate'), N_('Rugged'), N_('Very rugged'), N_('Jagged')],
        'feature': [N_('Small, busy landforms'), N_('Smallish landforms'), N_('Medium landforms'), N_('Large landforms'),
                    N_('Broad landforms')],
        'canyons': [N_('No canyons'), N_('Shallow river valleys'), N_('River valleys'), N_('Canyons'), N_('Deep canyons'),
                    N_('Very deep gorges')],
    }

    def _height_word(self, key, v):
        words = self.HEIGHT_WORDS[key]
        return _(words[min(len(words) - 1, int(float(v) / 100.0 * len(words)))])

    def build_height_section(self, scroll):
        ctk_ = ctk
        frame = self.section(scroll, _('Terrain Height'))
        h = self.setup_data.get('heights') or dict(HEIGHT_DEFAULTS)
        units = self.settings['units']
        conv = 3.28084 if units == 'ft' else 1.0
        self.height_unit_conv = conv

        def fmt(v):
            return '' if v in (None, '') else str(int(round(float(v) * conv)))

        row = ctk_.CTkFrame(frame, fg_color='transparent')
        row.pack(pady=(0, 6))
        self.height_min_var = tk.StringVar(value=fmt(h.get('min')))
        self.height_max_var = tk.StringVar(value=fmt(h.get('max')))
        for label, var in ((_('Lowest land height ({units}, empty = auto):', units=units), self.height_min_var),
                           (_('Highest peak ({units}, empty = auto):', units=units), self.height_max_var)):
            ctk_.CTkLabel(row, text=label, font=("Arial", 11)).pack(side='left', padx=(12, 4))
            ctk_.CTkEntry(row, textvariable=var, width=90, placeholder_text='auto').pack(side='left')

        self.height_vars = {}
        self.height_labels = {}
        for key, title in (('ruggedness', _('How quickly height changes')), ('feature', _('Landform size')),
                           ('canyons', _('Canyon carving'))):
            r = ctk_.CTkFrame(frame, fg_color='transparent')
            r.pack(fill='x', padx=40, pady=2)
            ctk_.CTkLabel(r, text=title, width=200, anchor='w', font=("Arial", 11)).pack(side='left')
            var = tk.IntVar(value=int(h.get(key, HEIGHT_DEFAULTS[key]) or 0))
            lab = ctk_.CTkLabel(r, text=self._height_word(key, var.get()), width=170, anchor='w',
                                font=("Arial", 11, "bold"))
            ctk_.CTkSlider(r, from_=0, to=100, number_of_steps=100, variable=var, width=280).pack(side='left',
                                                                                                padx=8)
            lab.pack(side='left')
            var.trace_add('write', lambda *_a, k=key, v=var, lb=lab: lb.configure(text=self._height_word(k, v.get())))
            self.height_vars[key] = var
            self.height_labels[key] = lab
        b = ctk_.CTkFrame(frame, fg_color='transparent')
        b.pack(pady=4)
        ctk_.CTkButton(b, text=_('Reset to defaults'), width=150, fg_color="#6b7280", hover_color="#4b5563",
                       command=self.reset_heights).pack(side='left', padx=4)
        for name, preset in ((_('Lowlands'), dict(min=None, max=900, ruggedness=25, feature=70, canyons=10)),
                             (_('Highlands'), dict(min=600, max=None, ruggedness=60, feature=50, canyons=40)),
                             (_('Badlands'), dict(min=None, max=None, ruggedness=85, feature=25, canyons=90)),
                             (_('Alpine'), dict(min=400, max=5500, ruggedness=75, feature=60, canyons=50))):
            ctk_.CTkButton(b, text=name, width=100, command=lambda p=preset: self.set_heights(p)).pack(
                side='left', padx=4)
        ctk_.CTkLabel(frame, text=_("Leave the heights empty for automatic (each terrain's natural range). A custom range stretches the land between your lowest and highest heights; seas, lakes and rivers still follow it. Canyon carving cuts river beds down into the land, deepest where most water flows, and adds gorge and ravine subtypes."),
                      font=("Arial", 10), wraplength=680, justify='left').pack(padx=20, pady=(4, 10))

    def set_heights(self, h):
        conv = getattr(self, 'height_unit_conv', 1.0)
        self.height_min_var.set('' if not h.get('min') else str(int(round(h['min'] * conv))))
        self.height_max_var.set('' if not h.get('max') else str(int(round(h['max'] * conv))))
        for key, var in self.height_vars.items():
            var.set(int(h.get(key, HEIGHT_DEFAULTS[key])))

    def reset_heights(self):
        self.set_heights(dict(HEIGHT_DEFAULTS))

    def read_heights(self):
        conv = getattr(self, 'height_unit_conv', 1.0)

        def metres(text):
            try:
                v = float(str(text).strip().replace(',', ''))
                return v / conv if v > 0 else None
            except ValueError:
                return None
        h = {'min': metres(self.height_min_var.get()), 'max': metres(self.height_max_var.get())}
        for key, var in self.height_vars.items():
            h[key] = int(var.get())
        return h

    # ------------------------------------------------------------- shape
    def update_shape_ui(self):
        shape = self.setup_data.get('shape')
        if shape:
            outside = _('open sea') if shape.get('outside') == 'sea' else _('empty (not part of the map)')
            self.shape_label.configure(
                text=_('Custom shape from {value}: {width} × {height} {cells_word}, {value2} in the shape. Outside the shape: {outside}.\nMap size and the starting edge follow the shape.', value=shape.get('source') or _('an image'), width=shape['width'], height=shape['height'], cells_word=_(self.cells_word(shape.get('grid_type', 'hex'))), value2=shape.get('count', '?'), outside=outside))
            self.width_var.set(str(shape['width']))
            self.height_var.set(str(shape['height']))
            for e in self.size_entries[:2]:
                e.configure(state='disabled')
            self.shape_edit_btn.configure(state='normal')
        else:
            self.shape_label.configure(text=_("Rectangle: the map fills the width and height above. Use 'Shape from Image' to trace an island, desert or region from any map picture."))
            for e in self.size_entries[:2]:
                e.configure(state='normal')
            self.shape_edit_btn.configure(state='normal' if self.shape_state else 'disabled')

    def open_shape_editor(self):
        try:
            import importlib
            importlib.import_module('PIL.ImageTk')   # the editor draws with Pillow
            import shape_editor
        except ImportError:
            messagebox.showerror(_('Map Shape'), _('The shape editor needs Pillow: pip install pillow'))
            return
        win = getattr(self, 'shape_window', None)
        try:
            if win is not None and win.win.winfo_exists():
                win.win.lift()
                return
        except tk.TclError:
            pass
        self.shape_window = shape_editor.ShapeEditorWindow(self, self.on_shape_done, self.shape_state,
                                                           grid_type=self.setup_data.get('grid_type', 'hex'))

    def on_shape_done(self, shape, state):
        self.setup_data['shape'] = shape
        self.shape_state = state
        try:
            self.update_shape_ui()
        except (tk.TclError, AttributeError):
            pass

    def clear_shape(self):
        self.setup_data['shape'] = None
        self.update_shape_ui()

    @staticmethod
    def cells_word(grid_type):
        return 'squares' if grid_type == 'square' else 'hexes'

    def on_grid_change(self):
        kind = 'square' if self.grid_var.get() == _('Squares') else 'hex'
        if kind == self.setup_data.get('grid_type', 'hex'):
            return
        self.setup_data['grid_type'] = kind
        for lab, text in getattr(self, 'size_labels', []):
            lab.configure(text=text.format(cells=_(self.cells_word(kind))))
        self.reshape_for_grid()
        try:
            self.update_shape_ui()
        except (tk.TclError, AttributeError):
            pass

    def reshape_for_grid(self):
        """Re-divide a custom shape into the chosen kind of cell (same picture, area and scale)."""
        shape = self.setup_data.get('shape')
        kind = self.setup_data.get('grid_type', 'hex')
        if not shape or shape.get('grid_type', 'hex') == kind:
            return True
        state = self.shape_state or {}
        model = state.get('model')
        info = model.divide(state, kind) if model is not None else None
        if not info or info.get('too_big') or info.get('count', 0) < 6:
            messagebox.showwarning(_('Map Shape'), _('The custom shape could not be redrawn with {cells_word} at its scale, so the map is a rectangle again. Use Edit Shape to set it up.', cells_word=_(self.cells_word(kind))))
            self.setup_data['shape'] = None
            return False
        new = dict(shape)
        new.update({'rows': info['rows'], 'width': info['width'], 'height': info['height'],
                    'count': info['count'], 'grid_type': kind})
        self.setup_data['shape'] = new
        return True

    def set_all_terrains(self, value):
        for v in self.terrain_vars.values():
            v.set(value)

    def clear_perilous(self):
        profile = self.current_setup_profile()
        for tid, v in self.terrain_vars.items():
            if profile['terrains'][tid]['perilous']:
                v.set(False)

    # ------------------------------------------------- factions and places
    def add_faction(self):
        faction = self.faction_entry.get().strip()
        if faction and faction not in self.setup_data['factions']:
            self.setup_data['factions'].append(faction)
            self.faction_listbox.insert(tk.END, faction)
        self.faction_entry.delete(0, tk.END)

    def remove_faction(self):
        selection = self.faction_listbox.curselection()
        if selection:
            index = selection[0]
            self.faction_listbox.delete(index)
            self.setup_data['factions'].pop(index)

    def add_place(self, kind):
        entry = self.place_entries[kind]
        name = entry.get().strip()
        other = 'custom_locations' if kind == 'unique_places' else 'unique_places'
        if name and name not in self.setup_data[kind]:
            if name in self.setup_data[other]:          # a place is either unique or repeatable
                self.setup_data[other].remove(name)
                self.refresh_list(other)
            self.setup_data[kind].append(name)
            self.place_listboxes[kind].insert(tk.END, name)
        entry.delete(0, tk.END)

    def remove_place(self, kind):
        selection = self.place_listboxes[kind].curselection()
        if selection:
            index = selection[0]
            self.place_listboxes[kind].delete(index)
            self.setup_data[kind].pop(index)

    def move_place(self, kind, other):
        selection = self.place_listboxes[kind].curselection()
        if not selection:
            return
        name = self.setup_data[kind].pop(selection[0])
        if name not in self.setup_data[other]:
            self.setup_data[other].append(name)
        self.refresh_list(kind)
        self.refresh_list(other)

    def _listbox_for(self, kind):
        return self.faction_listbox if kind == 'factions' else self.place_listboxes[kind]

    def refresh_list(self, kind):
        lb = self._listbox_for(kind)
        lb.delete(0, tk.END)
        for item in self.setup_data[kind]:
            lb.insert(tk.END, item)

    def clear_list(self, kind):
        self.setup_data[kind] = []
        self.refresh_list(kind)

    def use_default_factions(self):
        profile = self.current_setup_profile()
        merged = list(self.setup_data['factions'])
        for f in profile['factions']:
            if f not in merged:
                merged.append(f)
        self.setup_data['factions'] = merged
        self.refresh_list('factions')

    def save_list(self, kind):
        items = self.setup_data[kind]
        label = _('factions') if kind == 'factions' else _('places')
        title = _('Factions') if kind == 'factions' else _('Places')
        if not items:
            messagebox.showinfo(_('Save {title}', title=title), _('There are no {label} to save yet.', label=label))
            return
        filename = filedialog.asksaveasfilename(
            defaultextension='.json',
            filetypes=[(_('JSON files'), '*.json'), (_('Text files (one per line)'), '*.txt'), (_('All files'), '*.*')],
            initialfile='factions.json' if kind == 'factions' else 'places.json', title=_('Save {title}', title=title))
        if not filename:
            return
        try:
            if filename.lower().endswith('.txt'):
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(items) + '\n')
            else:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump({'kind': label, 'version': 1,
                               'setting': self.current_setup_profile()['key'],
                               'saved_at': datetime.now().isoformat(), 'items': items},
                              f, indent=2, ensure_ascii=False)
            messagebox.showinfo(_('Save {title}', title=title), _('Saved {len} {label}.', len=len(items), label=label))
        except OSError as e:
            messagebox.showerror(_('Save {title}', title=title), _('Could not save:\n{e}', e=e))

    def load_list(self, kind):
        label = _('factions') if kind == 'factions' else _('places')
        title = _('Factions') if kind == 'factions' else _('Places')
        filename = filedialog.askopenfilename(
            filetypes=[(_('JSON or text files'), '*.json *.txt'), (_('All files'), '*.*')], title=_('Load {title}', title=title))
        if not filename:
            return
        try:
            with open(filename, encoding='utf-8') as f:
                raw = f.read()
            items = []
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    data = data.get('items', data.get(label, []))
                items = [str(x).strip() for x in data if str(x).strip()]
            except (json.JSONDecodeError, TypeError):
                items = [line.strip() for line in raw.splitlines() if line.strip()]
        except OSError as e:
            messagebox.showerror(_('Load {title}', title=title), _('Could not load:\n{e}', e=e))
            return
        if not items:
            messagebox.showwarning(_('Load {title}', title=title), _('No {label} found in that file.', label=label))
            return
        current = self.setup_data[kind]
        if current:
            replace = messagebox.askyesnocancel(
                _('Load {title}', title=title),
                _('Replace the current {len} {label}?\n\nYes = replace, No = add to the list', len=len(current), label=label))
            if replace is None:
                return
            if not replace:
                items = current + [i for i in items if i not in current]
        self.setup_data[kind] = items
        self.refresh_list(kind)

    def save_places(self):
        uniq, rep = self.setup_data['unique_places'], self.setup_data['custom_locations']
        if not uniq and not rep:
            messagebox.showinfo(_('Save Places'), _('There are no places to save yet.'))
            return
        filename = filedialog.asksaveasfilename(
            defaultextension='.json',
            filetypes=[(_('JSON files'), '*.json'), (_('Text files'), '*.txt'), (_('All files'), '*.*')],
            initialfile="places.json", title=_('Save Places'))
        if not filename:
            return
        try:
            if filename.lower().endswith('.txt'):
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write('[Unique]\n' + ''.join(n + '\n' for n in uniq)
                            + '\n[Repeatable]\n' + ''.join(n + '\n' for n in rep))
            else:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump({'kind': 'places', 'version': 2,
                               'setting': self.current_setup_profile()['key'],
                               'saved_at': datetime.now().isoformat(), 'unique': uniq, 'repeatable': rep},
                              f, indent=2, ensure_ascii=False)
            messagebox.showinfo(_('Save Places'), _('Saved {len} unique and {len2} repeatable places.', len=len(uniq), len2=len(rep)))
        except OSError as e:
            messagebox.showerror(_('Save Places'), _('Could not save:\n{e}', e=e))

    @staticmethod
    def parse_places(raw):
        """Return (unique, repeatable) from a places file (JSON v1/v2 or text with [Unique] headers).

        Older files with one plain list load as repeatable places, which is how they used to work."""
        def clean(items):
            return [str(x).strip() for x in items or [] if str(x).strip()]
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                if 'unique' in data or 'repeatable' in data:
                    return clean(data.get('unique')), clean(data.get('repeatable'))
                data = data.get('items', data.get('places', []))
            if isinstance(data, list):
                return [], clean(data)
        except (json.JSONDecodeError, TypeError):
            pass
        uniq, rep, cur = [], [], None
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            head = line.lower().strip('[]: ')
            if line.startswith('[') and line.endswith(']') or line.endswith(':') and head in ('unique', 'repeatable'):
                cur = uniq if head.startswith('unique') else rep
                continue
            (cur if cur is not None else rep).append(line)
        return uniq, rep

    def load_places(self):
        filename = filedialog.askopenfilename(
            filetypes=[(_('JSON or text files'), '*.json *.txt'), (_('All files'), '*.*')], title=_('Load Places'))
        if not filename:
            return
        try:
            with open(filename, encoding='utf-8') as f:
                uniq, rep = self.parse_places(f.read())
        except OSError as e:
            messagebox.showerror(_('Load Places'), _('Could not load:\n{e}', e=e))
            return
        if not uniq and not rep:
            messagebox.showwarning(_('Load Places'), _('No places found in that file.'))
            return
        cur_u, cur_r = self.setup_data['unique_places'], self.setup_data['custom_locations']
        if cur_u or cur_r:
            replace = messagebox.askyesnocancel(
                _('Load Places'), _('Replace the current {value} places?\n\nYes = replace, No = add to the lists', value=len(cur_u) + len(cur_r)))
            if replace is None:
                return
            if not replace:
                uniq = cur_u + [n for n in uniq if n not in cur_u and n not in cur_r]
                rep = cur_r + [n for n in rep if n not in cur_r and n not in uniq]
        rep = [n for n in rep if n not in uniq]
        self.setup_data['unique_places'], self.setup_data['custom_locations'] = uniq, rep
        self.refresh_list('unique_places')
        self.refresh_list('custom_locations')

    # ------------------------------------------------------------ settings
    def show_settings(self):
        self.clear_screen()
        self.current_screen = 'settings'

        settings_frame = ctk.CTkFrame(self.container)
        settings_frame.pack(fill='both', expand=True, padx=20, pady=20)
        ctk.CTkButton(settings_frame, text=_('← Back'), width=80, command=self.show_menu).pack(anchor='nw', pady=(0, 10))
        ctk.CTkLabel(settings_frame, text=_('Settings'), font=("Arial", 24, "bold")).pack(pady=(0, 20))

        content = ctk.CTkFrame(settings_frame)
        content.pack(pady=20)

        lang_frame = ctk.CTkFrame(content)
        lang_frame.pack(fill='x', pady=10, padx=20)
        ctk.CTkLabel(lang_frame, text="🌐 " + _('Language:'), font=("Arial", 12, "bold")).pack(side='left', padx=10)
        self.language_menu(lang_frame, self.show_settings, width=220).pack(side='left', padx=8)
        ctk.CTkLabel(lang_frame, text=_('The whole app switches at once.'), font=("Arial", 10)).pack(
            side='left', padx=8)

        hex_size_frame = ctk.CTkFrame(content)
        hex_size_frame.pack(fill='x', pady=10, padx=20)
        ctk.CTkLabel(hex_size_frame, text=_('Default cell size (pixels):'), font=("Arial", 12)).pack(side='left',
                                                                                              padx=10)
        hex_size_var = tk.IntVar(value=self.settings['hex_size'])
        hex_value_label = ctk.CTkLabel(hex_size_frame, text=str(self.settings['hex_size']), width=40)
        slider = ctk.CTkSlider(hex_size_frame, from_=15, to=50, variable=hex_size_var, width=200,
                               command=lambda v: hex_value_label.configure(text=str(int(float(v)))))
        slider.pack(side='left', padx=10)
        hex_value_label.pack(side='left')

        toggles = [('show_grid', _('Show Grid Lines')), ('show_coordinates', _('Show Coordinates')),
                   ('elevation_shading', _('Elevation Shading (hillshade)')), ('show_rivers', _('Show Rivers')),
                   ('show_labels', _('Show Settlement Names'))]
        vars_ = {}
        for key, text in toggles:
            vars_[key] = tk.BooleanVar(value=self.settings[key])
            ctk.CTkCheckBox(content, text=text, variable=vars_[key], font=("Arial", 12)).pack(
                anchor='w', pady=6, padx=30)

        coord_frame = ctk.CTkFrame(content)
        coord_frame.pack(fill='x', pady=(10, 0), padx=20)
        ctk.CTkLabel(coord_frame, text=_('Coordinate style:'), font=("Arial", 12)).pack(side='left', padx=10)
        coord_var = tk.StringVar(value=_(render.COORD_FORMATS[self.settings.get('coord_format', 'qr')]))
        ctk.CTkOptionMenu(coord_frame, values=[_(v) for v in render.COORD_FORMATS.values()], variable=coord_var,
                          width=240).pack(side='left', padx=8)

        units_frame = ctk.CTkFrame(content)
        units_frame.pack(fill='x', pady=10, padx=20)
        ctk.CTkLabel(units_frame, text=_('Elevation units:'), font=("Arial", 12)).pack(side='left', padx=10)
        units_var = tk.StringVar(value=self.settings['units'])
        for text, val in ((_('Metres'), 'm'), (_('Feet'), 'ft')):
            ctk.CTkRadioButton(units_frame, text=text, variable=units_var, value=val).pack(side='left', padx=8)

        def save_settings():
            self.settings['hex_size'] = int(hex_size_var.get())
            self.zoom_size = None
            for key, _v in toggles:
                self.settings[key] = vars_[key].get()
            self.settings['units'] = units_var.get()
            self.settings['coord_format'] = {_(v): k for k, v in render.COORD_FORMATS.items()}.get(coord_var.get(),
                                                                                              'qr')
            self.save_settings_file()
            messagebox.showinfo(_('Settings'), _('Settings saved!'))

        ctk.CTkButton(content, text=_('Save Settings'), font=("Arial", 14, "bold"), height=40, fg_color="green",
                      hover_color="dark green", command=save_settings).pack(pady=20)

    # ---------------------------------------------------------- generation
    def generate_map(self):
        self.store_setup_choices()
        shape = self.setup_data.get('shape')
        try:
            w = int(self.width_var.get())
            h = int(self.height_var.get())
        except (ValueError, tk.TclError):
            messagebox.showerror(_('Error'), _('Please enter valid numbers for width and height'))
            return
        if shape:
            w, h = shape['width'], shape['height']
        elif not (5 <= w <= 80 and 5 <= h <= 80):
            messagebox.showerror(_('Error'), _('Width and height must be between 5 and 80 {cells_word}', cells_word=_(self.cells_word(self.setup_data.get('grid_type')))))
            return
        if shape and not self.reshape_for_grid():
            self.update_shape_ui()
            return
        shape = self.setup_data.get('shape')
        if shape:
            w, h = shape['width'], shape['height']
        hts = self.setup_data.get('heights') or {}
        if hts.get('min') and hts.get('max') and hts['max'] <= hts['min']:
            messagebox.showerror(_('Error'), _('The highest peak must be higher than the lowest land height'))
            return
        seed_text = self.seed_var.get().strip()
        if seed_text:
            try:
                seed = int(seed_text)
            except ValueError:
                seed = sum(ord(c) * (i + 1) for i, c in enumerate(seed_text))
        else:
            seed = random.randrange(1, 10 ** 9)

        profile = self.current_setup_profile()
        terrains = [t for t, v in self.terrain_vars.items() if v.get()]
        water = [wid for wid, v in self.water_vars.items() if v.get()]
        if not terrains:
            messagebox.showerror(_('Error'), _('Select at least one land terrain type'))
            return
        if not any(not profile['terrains'][t]['perilous'] for t in terrains):
            if not messagebox.askyesno(_('Only perilous terrain'),
                                       _('Only perilous terrain is selected, so the whole map will be dangerous frontier. Continue?')):
                return
        gate = self.setup_data.get('gate_town') if profile.get('gate_towns') else None
        if gate == 'Random':
            gate = None

        generator = MapGenerator(w, h, self.setup_data['start_direction'], self.setup_data['factions'],
                                 self.setup_data['custom_locations'], profile, terrains, water,
                                 seed=seed, gate_town=gate,
                                 frontier_pct=self.setup_data.get('frontier_pct', 40),
                                 shape=shape, climate=self.setup_data.get('climate', 'temperate'),
                                 heights=self.setup_data.get('heights'),
                                 grid_type=self.setup_data.get('grid_type', 'hex'),
                                 unique_locations=self.setup_data['unique_places'])
        self.zoom_size = None
        self.finish_generation(generator, profile, list(self.setup_data['factions']))

    def finish_generation(self, generator, profile, user_factions, keep_3d=False):
        grid = generator.generate()
        self.paint_undo = []
        self.profile = profile
        self.map_data = {
            'version': 2,
            'grid': grid,
            'width': generator.width,
            'height': generator.height,
            'start_direction': generator.start_dir,
            'factions': generator.factions,
            'user_factions': user_factions,
            'custom_locations': list(generator.custom_locations),
            'created_at': datetime.now().isoformat(),
            'fog_of_war_enabled': True,
            **generator.map_metadata(),
        }
        self.height_view = False
        self.show_map(keep_3d=keep_3d)

    def map_was_edited(self):
        md = self.map_data
        explored = sum(1 for row in md['grid'] for c in row if c and c.get('explored'))
        notes = any(c and c.get('notes') for row in md['grid'] for c in row)
        return notes or explored > 1

    def regenerate_map(self):
        """Generate again with exactly the same settings and a new random seed."""
        md = self.map_data
        if not md:
            return
        if self.map_was_edited() and not messagebox.askyesno(
                _('Regenerate Map'), _('This map has notes or revealed {cells_word} that will be lost. Regenerate anyway?', cells_word=_(self.cells_word(md.get('grid_type'))))):
            return
        profile = sd.get_profile(md.get('setting', 'generic'), md.get('plane'), md.get('layer'))
        user_factions = md.get('user_factions', md.get('factions') or [])
        generator = MapGenerator(md['width'], md['height'], md.get('start_direction', 'W'), user_factions,
                                 md.get('custom_locations') or [], profile, md.get('enabled_terrains'),
                                 md.get('enabled_water'), seed=random.randrange(1, 10 ** 9),
                                 gate_town=md.get('gate_town_choice'), frontier_pct=md.get('frontier_pct', 40),
                                 shape=md.get('shape'), climate=md.get('climate', 'temperate'),
                                 heights=md.get('height_opts'), grid_type=md.get('grid_type', 'hex'),
                                 unique_locations=md.get('unique_places') or [])
        keep = self.view3d is not None
        self.finish_generation(generator, profile, user_factions, keep_3d=keep)

    # ------------------------------------------------------------ map view
    def map_title(self):
        p = self.profile
        if p['setting'] == 'planescape':
            lt = layer_text(p)
            return f"{_(p['plane_name'])} — {lt[:1].upper() + lt[1:]}"
        return _(p['name'])

    def show_map(self, keep_3d=False):
        if not self.map_data:
            return
        if not keep_3d:
            self.close_3d_view()
        self.clear_screen()
        self.current_screen = 'map'
        self.selected_hex = None
        if self._zoom_job is not None:
            try:
                self.root.after_cancel(self._zoom_job)
            except (tk.TclError, ValueError):
                pass
            self._zoom_job = None
        self.zoom_label = None
        self.root.title(_('Hex Map Generator - {map_title}', map_title=self.map_title()))

        top_bar = ctk.CTkFrame(self.container, height=60)
        top_bar.pack(fill='x', padx=10, pady=5)
        buttons = [
            (_('← Menu'), 78, None, self.show_menu),
            (_('🔁 Regenerate'), 120, "#be185d", self.regenerate_map),
            (_('💾 Save'), 80, None, self.export_map),
            (_('🎲 Foundry'), 100, "#b45309", self.open_foundry_dialog),
            (_('🏰 TaleSpire'), 108, "#0f766e", self.open_talespire_dialog),
            (_('🐉 Roll20'), 92, "#9d174d", self.open_roll20_dialog),
            (_('👁 Reveal'), 90, "green", self.reveal_selected_hex),
            (_('🔒 Hide'), 80, "red", self.hide_selected_hex),
            (_('🌫️ Fog'), 76, "#8b5cf6", self.toggle_fog_of_war),
            (_('⛰ Heights'), 96, "#0e7490", self.toggle_height_view),
            ("🧊 3D", 70, "#4f46e5", self.open_3d_view),
        ]
        for text, width, color, cmd in buttons:
            kw = {'fg_color': color, 'hover_color': render.blend(color if color.startswith('#') else
                                                                 {'green': '#008000', 'red': '#cc0000'}[color],
                                                                 '#000000', 0.25)} if color else {}
            ctk.CTkButton(top_bar, text=text, width=width, command=cmd, **kw).pack(side='left', padx=3)
        seed = self.map_data.get('seed')
        # The title gets its own line: button labels are longer in some languages and would cover it.
        ctk.CTkLabel(self.container, text=self.map_title() + (_('  ·  seed {seed}', seed=seed) if seed else ''),
                     font=("Arial", 12, "bold"), anchor='w').pack(fill='x', padx=16, pady=(0, 0))

        content_frame = ctk.CTkFrame(self.container)
        content_frame.pack(fill='both', expand=True, padx=10, pady=5)

        canvas_container = ctk.CTkFrame(content_frame)
        canvas_container.pack(side='left', fill='both', expand=True, padx=(0, 5))
        self.canvas = tk.Canvas(canvas_container, bg='#1f2937', highlightthickness=0)
        h_scroll = tk.Scrollbar(canvas_container, orient='horizontal', command=self.canvas.xview)
        v_scroll = tk.Scrollbar(canvas_container, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        h_scroll.pack(side='bottom', fill='x')
        v_scroll.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)

        # zoom controls floating over the map's top-right corner
        zoom_bar = ctk.CTkFrame(canvas_container, fg_color='#111827', corner_radius=8)
        zoom_bar.place(relx=1.0, x=-26, y=8, anchor='ne')
        zb = dict(width=34, height=30, font=("Arial", 16, "bold"), fg_color='#374151', hover_color='#4b5563')
        ctk.CTkButton(zoom_bar, text="−", command=lambda: self.zoom_by(1 / ZOOM_STEP_BUTTON), **zb).pack(
            side='left', padx=(5, 2), pady=5)
        self.zoom_label = ctk.CTkLabel(zoom_bar, text="100%", width=50, font=("Arial", 11, "bold"))
        self.zoom_label.pack(side='left')
        ctk.CTkButton(zoom_bar, text="+", command=lambda: self.zoom_by(ZOOM_STEP_BUTTON), **zb).pack(
            side='left', padx=2, pady=5)
        zb.update(width=44, font=("Arial", 11, "bold"))
        ctk.CTkButton(zoom_bar, text=_('Fit'), command=self.zoom_fit, **zb).pack(side='left', padx=2, pady=5)
        ctk.CTkButton(zoom_bar, text="1:1", command=self.zoom_reset, **zb).pack(side='left', padx=(2, 5), pady=5)

        # water painting: a button over the map's top-left corner opens the brush palette
        self.paint_mode = False
        self.paint_edits = {}
        self.paint_btn = ctk.CTkButton(canvas_container, text=_('🖌 Paint water'), width=120, height=32,
                                       font=("Arial", 12, "bold"), fg_color='#0369a1', hover_color='#075985',
                                       command=self.toggle_paint_mode)
        self.paint_btn.place(x=8, y=8)
        self.sculpt_mode = False
        self.paint_rivers = []
        self.sculpt_pending = {}
        self.sculpt_btn = ctk.CTkButton(canvas_container, text=_('⛏ Sculpt land'), width=120, height=32,
                                        font=("Arial", 12, "bold"), fg_color='#92400e', hover_color='#78350f',
                                        command=self.toggle_sculpt_mode)
        self.sculpt_btn.place(x=136, y=8)
        self.paint_panel = self.build_paint_panel(canvas_container)
        self.sculpt_panel = self.build_sculpt_panel(canvas_container)

        sidebar = ctk.CTkFrame(content_frame, width=360)
        sidebar.pack(side='right', fill='y', padx=(5, 0))
        sidebar.pack_propagate(False)

        self.build_finder(sidebar)

        ctk.CTkLabel(sidebar, text=_('Legend'), font=("Arial", 16, "bold")).pack(pady=(6, 4))
        self.legend_frame = ctk.CTkScrollableFrame(sidebar, width=340, height=170)
        self.legend_frame.pack(fill='x', pady=(0, 10), padx=10)
        self.build_legend()

        ctk.CTkLabel(sidebar, text=_('Notes'), font=("Arial", 16, "bold")).pack(pady=(4, 4))
        ctk.CTkLabel(sidebar, text=_('Select a {cell_word} to view/edit notes · wheel = zoom, drag = pan', cell_word=_(self.cell_word())),
                     font=("Arial", 10), wraplength=320).pack(pady=(0, 5))
        self.notes_text = ctk.CTkTextbox(sidebar, width=340, height=180, font=("Arial", 11))
        self.notes_text.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        self.notes_text.insert('0.0', _('Click a {cell_word} to view details and edit notes...', cell_word=_(self.cell_word())))
        self.notes_text.configure(state='disabled')
        self.save_notes_btn = ctk.CTkButton(sidebar, text=_('💾 Save Notes'), font=("Arial", 12, "bold"), height=35,
                                            fg_color="green", hover_color="dark green", command=self.save_notes,
                                            state='disabled')
        self.save_notes_btn.pack(pady=(0, 10), padx=10)

        self.draw_map()
        if keep_3d and self.view3d is not None:
            try:
                self.view3d.retarget()
            except tk.TclError:
                self.view3d = None
        self.bind_map_canvas()

    # ----------------------------------------------------------- zoom/pan
    def bind_map_canvas(self):
        c = self.canvas
        c.bind('<ButtonPress-1>', self.on_press)
        c.bind('<B1-Motion>', self.on_drag)
        c.bind('<ButtonRelease-1>', self.on_release)
        for n in (2, 3):     # middle or right drag also pans
            c.bind(f'<ButtonPress-{n}>', lambda e: c.scan_mark(e.x, e.y))
            c.bind(f'<B{n}-Motion>', lambda e: c.scan_dragto(e.x, e.y, gain=1))
        # wheel zooms around the pointer; Shift+wheel scrolls sideways, Ctrl+wheel scrolls up/down
        c.bind('<MouseWheel>', lambda e: self.zoom_by(ZOOM_STEP_WHEEL if e.delta > 0 else 1 / ZOOM_STEP_WHEEL,
                                                      e.x, e.y))
        c.bind('<Button-4>', lambda e: self.zoom_by(ZOOM_STEP_WHEEL, e.x, e.y))
        c.bind('<Button-5>', lambda e: self.zoom_by(1 / ZOOM_STEP_WHEEL, e.x, e.y))
        c.bind('<Shift-MouseWheel>', lambda e: c.xview_scroll(-1 if e.delta > 0 else 1, 'units'))
        c.bind('<Shift-Button-4>', lambda e: c.xview_scroll(-1, 'units'))
        c.bind('<Shift-Button-5>', lambda e: c.xview_scroll(1, 'units'))
        c.bind('<Control-MouseWheel>', lambda e: c.yview_scroll(-1 if e.delta > 0 else 1, 'units'))
        c.bind('<Control-Button-4>', lambda e: c.yview_scroll(-1, 'units'))
        c.bind('<Control-Button-5>', lambda e: c.yview_scroll(1, 'units'))
        for key, f in (('plus', ZOOM_STEP_BUTTON), ('equal', ZOOM_STEP_BUTTON), ('KP_Add', ZOOM_STEP_BUTTON),
                       ('minus', 1 / ZOOM_STEP_BUTTON), ('KP_Subtract', 1 / ZOOM_STEP_BUTTON)):
            c.bind(f'<KeyPress-{key}>', lambda e, f=f: self.zoom_by(f))
        c.bind('<KeyPress-0>', lambda e: self.zoom_fit())
        c.configure(xscrollincrement=20, yscrollincrement=20)

    def cell_px(self):
        """Current cell size (hex radius) on the map screen."""
        return self.zoom_size or self.settings['hex_size']

    def cell_word(self):
        return grid_geometry(self.map_data).cell_name if self.map_data else 'hex'

    def on_press(self, event):
        self.flush_zoom()
        if self.sculpt_mode:
            self.canvas.focus_set()
            self.sculpt_press(event)
            return
        if self.paint_mode:
            self.canvas.focus_set()
            self._painting = True
            self.paint_at(event)
            return
        self._drag = (event.x, event.y, False)
        self.canvas.scan_mark(int(event.x), int(event.y))
        self.canvas.focus_set()

    def on_drag(self, event):
        if self.sculpt_mode:
            self.sculpt_drag(event)
            return
        if self.paint_mode:
            if getattr(self, '_painting', False):
                self.paint_at(event)
            return
        if not self._drag:
            return
        x0, y0, moved = self._drag
        if not moved and abs(event.x - x0) + abs(event.y - y0) < 5:
            return
        if not moved:
            self.canvas.configure(cursor='fleur')
        self._drag = (x0, y0, True)
        self.canvas.scan_dragto(int(event.x), int(event.y), gain=1)

    def on_release(self, event):
        if self.sculpt_mode:
            self.sculpt_release(event)
            return
        if self.paint_mode:
            if getattr(self, '_painting', False):
                self._painting = False
                stroke = getattr(self, '_river_stroke', None)
                if stroke:
                    self.paint_rivers.append(stroke)
                    self._river_stroke = None
                if self.paint_auto_var.get() and (self.paint_edits or self.paint_rivers):
                    self.apply_paint()
            return
        drag, self._drag = self._drag, None
        self.canvas.configure(cursor='')
        if drag and not drag[2]:
            self.on_canvas_click(event)

    def zoom_by(self, factor, sx=None, sy=None):
        """Zoom keeping the map point under (sx, sy) (widget pixels; default: view centre) in place.

        Each step scales what is already drawn straight away (cheap), and the map is redrawn
        crisply at the new size once the wheel stops turning."""
        if not self.map_data or not getattr(self, 'canvas', None):
            return
        c = self.canvas
        if sx is None:
            sx, sy = c.winfo_width() / 2, c.winfo_height() / 2
        if self._zoom_job is None:
            size = self.cell_px()
            # drawn canvas coordinate = a * unit + b on both axes
            self._zoom_map = (size, self.margin, self.margin)
            self._zoom_target = size
        else:
            c.after_cancel(self._zoom_job)
        old = self._zoom_target
        new = max(ZOOM_MIN, min(ZOOM_MAX, old * factor))
        if abs(new - old) > 1e-6:
            f = new / old
            px, py = c.canvasx(sx), c.canvasy(sy)
            c.scale('all', px, py, f, f)
            a, bx, by = self._zoom_map
            self._zoom_map = (a * f, px + f * (bx - px), py + f * (by - py))
        self._zoom_target = new
        self._zoom_pointer = (sx, sy)
        if getattr(self, 'zoom_label', None) is not None:
            self.zoom_label.configure(text=f"{new / self.settings['hex_size']:.0%}")
        self._zoom_job = c.after(ZOOM_REDRAW_MS, self._apply_zoom)

    def _apply_zoom(self):
        """Redraw at the zoomed size, keeping the point under the pointer where it is."""
        self._zoom_job = None
        sx, sy = self._zoom_pointer
        a, bx, by = self._zoom_map
        try:
            c = self.canvas
            ux, uy = (c.canvasx(sx) - bx) / a, (c.canvasy(sy) - by) / a
            self.zoom_size = self._zoom_target
            self.draw_map()
            size = self.cell_px()
            self._view_at(self.margin + ux * size, self.margin + uy * size, sx, sy)
        except tk.TclError:      # the map screen was closed meanwhile
            pass

    def flush_zoom(self):
        if self._zoom_job is not None:
            self.canvas.after_cancel(self._zoom_job)
            self._apply_zoom()

    def _view_at(self, cx, cy, sx, sy):
        """Scroll so canvas point (cx, cy) shows at widget pixel (sx, sy)."""
        x0, y0, x1, y1 = self.scroll_region
        self.canvas.xview_moveto(max(0.0, (cx - sx - x0) / max(1.0, x1 - x0)))
        self.canvas.yview_moveto(max(0.0, (cy - sy - y0) / max(1.0, y1 - y0)))

    def zoom_fit(self):
        if not self.map_data:
            return
        self.flush_zoom()
        c = self.canvas
        c.update_idletasks()
        cw, ch = max(100, c.winfo_width()), max(100, c.winfo_height())
        G = grid_geometry(self.map_data)
        x0, y0, x1, y1 = G.bounds(self.map_data['width'], self.map_data['height'], 1.0)
        # canvas extent is (span * s + 2 * (s + 30)) on each axis
        s = min((cw - 64) / (x1 - x0 + 2), (ch - 64) / (y1 - y0 + 2))
        self.zoom_size = max(ZOOM_MIN, min(ZOOM_MAX, s))
        self.draw_map()
        c.xview_moveto(0)
        c.yview_moveto(0)

    def zoom_reset(self):
        if not self.map_data:
            return
        self.flush_zoom()
        c = self.canvas
        size = self.cell_px()
        sx, sy = c.winfo_width() / 2, c.winfo_height() / 2
        ux, uy = (c.canvasx(sx) - self.margin) / size, (c.canvasy(sy) - self.margin) / size
        self.zoom_size = None
        self.draw_map()
        size = self.cell_px()
        self._view_at(self.margin + ux * size, self.margin + uy * size, sx, sy)

    def build_legend(self):
        frame = self.legend_frame
        for w in frame.winfo_children():
            w.destroy()
        grid = self.map_data['grid']
        present = {}
        for row in grid:
            for c in row:
                if c and c['terrain'] != 'VOID':
                    present.setdefault(c['terrain'], set()).add(c.get('subtype'))
        order = [t for t in self.profile['land_order'] if t in present]
        order += [t for t in ('LAKE', 'OCEAN') if t in present]
        order += [t for t in present if t not in order]

        if self.map_data.get('frontier_actual') is not None:
            ctk.CTkLabel(frame, text=_('{value}: {frontier_actual:g}% of the land (asked for {value2:g}%)', value=_(self.profile.get('perilous_label', 'Dark frontier')), frontier_actual=self.map_data['frontier_actual'], value2=self.map_data.get('frontier_pct', 0)),
                         font=("Arial", 10), anchor='w', wraplength=310, justify='left').pack(fill='x', padx=5,
                                                                                             pady=(0, 4))
        for tid in order:
            t = render.terrain_def(self.profile, tid)
            item = ctk.CTkFrame(frame)
            item.pack(fill='x', pady=2)
            ctk.CTkLabel(item, text=(t.get('sym') or [' '])[0], fg_color=t['color'], width=30,
                         text_color=render.contrast_glyph(t['color']), font=(SYMBOL_FONT, 13)).pack(side='left',
                                                                                                    padx=5)
            name = _(t['name']) + ('  ⚠' if t.get('perilous') else '')
            ctk.CTkLabel(item, text=name, font=("Arial", 11, "bold"), anchor='w').pack(side='left', fill='x',
                                                                                      expand=True)
            for st in t.get('subtypes', []):
                if st['name'] in present[tid]:
                    sym = ' '.join((st.get('sym') or t.get('sym') or ['·'])[:2])
                    col = st.get('color') or t['color']
                    sub = ctk.CTkFrame(frame, fg_color='transparent')
                    sub.pack(fill='x', padx=(28, 0))
                    ctk.CTkLabel(sub, text=sym, width=36, fg_color=col, text_color=render.contrast_glyph(col),
                                 font=(SYMBOL_FONT, 11), corner_radius=4).pack(side='left', padx=3, pady=1)
                    ctk.CTkLabel(sub, text=_(st['name']), font=("Arial", 10), anchor='w').pack(side='left')

        ctk.CTkLabel(frame, text=_('Water & symbols'), font=("Arial", 11, "bold"), anchor='w').pack(fill='x', pady=(8, 2),
                                                                                                padx=5)
        river_name = _(self.profile['water'].get('river_label', 'River'))
        sym_rows = [
            ('━', _('{river_name} (flows downhill)', river_name=river_name), self.profile['water'].get('river_color', '#60a5fa')),
            ('━', _('Coastline / lakeshore'), '#e2d9b8'),
            ('♛', _('Starting {capital}', capital=_(self.profile['capital']).lower()), '#fde68a'),
            ('⌂', _('Town / village'), None), ('♜', _('Fortress / keep'), None), ('⚑', _('Camp / outpost'), None),
            ('✦', _('Temple / shrine / monastery'), None), ('⚓', _('Port'), None),
            ('★', _('Point of interest ( + = several )'), None), ('✪', _('Landmark / realm'), '#fde68a'),
            ('☗', _('Ruins'), None), ('⚱', _('Tomb / barrow'), None), ('◓', _('Cave / lair'), None),
            ('◎', _('Portal / rift'), None), ('⚒', _('Mine / forge'), None), ('♖', _('Tower'), None),
            ('⚔', _('Battlefield'), None), ('♨', _('Spring / falls'), None),
        ]
        if self.profile.get('plane') == 'mechanus':
            sym_rows.insert(3, ('⚙', _('Modron / formian station'), None))
        for sym, text, col in sym_rows:
            rowf = ctk.CTkFrame(frame, fg_color='transparent')
            rowf.pack(fill='x', padx=5)
            ctk.CTkLabel(rowf, text=sym, width=30, font=(SYMBOL_FONT, 13), text_color=col or '#ffffff').pack(
                side='left')
            ctk.CTkLabel(rowf, text=text, font=("Arial", 10), anchor='w').pack(side='left')

    def save_notes(self):
        if not self.selected_hex:
            return
        q, r = self.selected_hex
        full_content = self.notes_text.get('0.0', 'end-1c')
        notes_separator = _('NOTES:\n') + "-" * 30 + "\n"
        notes_content = full_content.split(notes_separator, 1)[1] if notes_separator in full_content else ""
        self.map_data['grid'][r][q]['notes'] = notes_content
        messagebox.showinfo(_('Saved'), _('Notes saved successfully!'))

    def reveal_selected_hex(self):
        if self.selected_hex:
            q, r = self.selected_hex
            self.map_data['grid'][r][q]['explored'] = True
            self.draw_map()
            self.update_info_panel(q, r, self.map_data['grid'][r][q])

    def hide_selected_hex(self):
        if self.selected_hex:
            q, r = self.selected_hex
            self.map_data['grid'][r][q]['explored'] = False
            self.draw_map()
            self.update_info_panel(q, r, self.map_data['grid'][r][q])

    def toggle_fog_of_war(self):
        if not self.map_data:
            return
        self.map_data['fog_of_war_enabled'] = not self.map_data.get('fog_of_war_enabled', True)
        self.draw_map()
        if self.selected_hex:
            q, r = self.selected_hex
            self.update_info_panel(q, r, self.map_data['grid'][r][q])
        if self.map_data['fog_of_war_enabled']:
            messagebox.showinfo(_('Fog of War'), _('Fog of War enabled - unexplored {cells_word} are now hidden', cells_word=_(self.cells_word(self.map_data.get('grid_type')))))
        else:
            messagebox.showinfo(_('Fog of War'), _('Fog of War disabled - all {cells_word} are now visible', cells_word=_(self.cells_word(self.map_data.get('grid_type')))))

    def open_3d_view(self):
        if not self.map_data:
            return
        if self.view3d is not None:
            try:
                if self.view3d.win.winfo_exists():
                    self.view3d.win.lift()
                    self.view3d.win.focus_force()
                    return
            except tk.TclError:
                pass
        self.view3d = view3d.Terrain3DWindow(self)

    def close_3d_view(self):
        if self.view3d is not None:
            try:
                self.view3d.close()
            except tk.TclError:
                pass
            self.view3d = None

    def refresh_3d_view(self):
        if self.view3d is not None:
            try:
                if self.view3d.win.winfo_exists():
                    self.view3d.request()
                    return
            except tk.TclError:
                pass
            self.view3d = None

    def toggle_height_view(self):
        self.height_view = not self.height_view
        self.draw_map()

    def draw_map(self):
        if not self.map_data:
            return
        if self._zoom_job is not None:       # a zoom preview is pending: draw at its size now
            self.canvas.after_cancel(self._zoom_job)
            self._zoom_job = None
            self.zoom_size = self._zoom_target
        self.canvas.delete('all')
        size = self.cell_px()
        self.margin = size + 30
        max_x, max_y = render.canvas_extent(self.map_data, size, self.margin)
        # a map smaller than the window sits in the middle of it
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        ex, ey = max(0.0, (cw - max_x) / 2) if cw > 1 else 0.0, max(0.0, (ch - max_y) / 2) if ch > 1 else 0.0
        self.scroll_region = (-ex, -ey, max_x + ex, max_y + ey)
        self.canvas.configure(scrollregion=self.scroll_region)
        if getattr(self, 'zoom_label', None) is not None:
            try:
                self.zoom_label.configure(text=f"{size / self.settings['hex_size']:.0%}")
            except tk.TclError:
                pass
        ops = render.build_ops(self.map_data, self.profile, size, self.margin, self.margin, {
            'selected': None, 'grid': self.settings['show_grid'], 'coords': self.settings['show_coordinates'],
            'coords_format': self.settings.get('coord_format', 'qr'),
            'shading': self.settings['elevation_shading'], 'rivers': self.settings['show_rivers'],
            'labels': self.settings['show_labels'], 'height_view': self.height_view,
            'units': self.settings['units'],
            # zoomed far out, terrain glyphs (and then POI stars) would only be clutter
            'terrain_glyphs': size >= 12, 'poi_marks': size >= 8,
        })
        self.draw_ops(ops)
        self.draw_highlights()
        self.draw_paint_preview()
        self.draw_selection()
        self.refresh_3d_view()

    def draw_ops(self, ops, tag='map'):
        c = self.canvas
        for op in ops:
            if op['t'] == 'poly':
                pts = [v for p in op['pts'] for v in p]
                c.create_polygon(pts, fill=op['fill'], outline=op['outline'] or '', width=op['width'], tags=tag)
            elif op['t'] == 'line':
                pts = [v for p in op['pts'] for v in p]
                c.create_line(pts, fill=op['color'], width=op['width'], smooth=op.get('smooth', False),
                              capstyle='round', joinstyle='round', tags=tag)
            elif op['t'] == 'text':
                family = SYMBOL_FONT if op.get('font') == 'symbol' else LABEL_FONT
                font = (family, -max(6, int(op['px'])), 'bold') if op.get('bold') else (family, -max(6, int(op['px'])))
                if op.get('shadow'):
                    d = max(1, int(op['px'] * 0.06))
                    c.create_text(op['x'] + d, op['y'] + d, text=op['text'], font=font, fill=op['shadow'], tags=tag)
                c.create_text(op['x'], op['y'], text=op['text'], font=font, fill=op['color'], tags=tag)

    def draw_selection(self):
        self.canvas.delete('selection')
        if self.selected_hex:
            size = self.cell_px()
            G = grid_geometry(self.map_data)
            q, r = self.selected_hex
            cx, cy = G.center(q, r, size)
            pts = [v for p in G.corners(cx + self.margin, cy + self.margin, size) for v in p]
            self.canvas.create_polygon(pts, fill='', outline=render.SELECT_COLOR, width=3, tags='selection')

    # ----------------------------------------------------------- find a place
    FIND_KINDS = (N_('★ Unique places'), N_('✪ Landmarks'), N_('⌂ Settlements'))

    def find_kinds(self):
        return tuple(_(k) for k in self.FIND_KINDS)

    def build_finder(self, sidebar):
        box = ctk.CTkFrame(sidebar, border_width=1, border_color='#4b5563', corner_radius=8)
        box.pack(fill='x', padx=10, pady=(10, 2))
        head = ctk.CTkFrame(box, fg_color='transparent')
        head.pack(fill='x', padx=8, pady=(6, 2))
        ctk.CTkLabel(head, text=_('🔎 Find a place'), font=("Arial", 14, "bold")).pack(side='left')
        self.find_highlight_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(head, text=_('Ring them'), width=20, checkbox_width=18, checkbox_height=18,
                        font=("Arial", 11), variable=self.find_highlight_var,
                        command=self.draw_highlights).pack(side='right')
        row1 = ctk.CTkFrame(box, fg_color='transparent')
        row1.pack(fill='x', padx=8, pady=2)
        self.find_kind_var = tk.StringVar(value=self.find_kinds()[0])
        ctk.CTkOptionMenu(row1, values=list(self.find_kinds()), variable=self.find_kind_var, width=170,
                          command=lambda _v: self.refresh_finder()).pack(side='left')
        self.find_count = ctk.CTkLabel(row1, text='', font=("Arial", 11))
        self.find_count.pack(side='left', padx=8)
        row2 = ctk.CTkFrame(box, fg_color='transparent')
        row2.pack(fill='x', padx=8, pady=(2, 8))
        ctk.CTkButton(row2, text="◀", width=30, command=lambda: self.step_place(-1)).pack(side='left')
        self.find_name_var = tk.StringVar(value='')
        self.find_menu = ctk.CTkOptionMenu(row2, values=[''], variable=self.find_name_var, width=240,
                                           dynamic_resizing=False, command=lambda _v: self.go_to_place())
        self.find_menu.pack(side='left', padx=4, fill='x', expand=True)
        ctk.CTkButton(row2, text="▶", width=30, command=lambda: self.step_place(1)).pack(side='left')
        self.refresh_finder()

    def find_place_list(self):
        """[(label, (q, r))] for the chosen kind of place, sorted by name."""
        kind = self.find_kind_var.get() if getattr(self, 'find_kind_var', None) else self.find_kinds()[0]
        out = []
        for r, row in enumerate(self.map_data['grid']):
            for q, c in enumerate(row):
                hidden = '' if c.get('explored') else _('  · unexplored')
                if kind == self.find_kinds()[2]:
                    st = c.get('settlement')
                    if st:
                        out.append((f"{st.get('name', _('Settlement'))} ({_(st.get('type', '')).lower()}){hidden}", (q, r)))
                    continue
                want = 'unique' if kind == self.find_kinds()[0] else 'landmark'
                for i in (c.get('poi') or {}).get('items', []):
                    if i.get('kind') == want:
                        out.append((i['name'] + hidden, (q, r)))
        out.sort(key=lambda e: e[0].lower())
        return out

    def refresh_finder(self):
        if not getattr(self, 'find_menu', None):
            return
        self._find_entries = self.find_place_list()
        labels = [e[0] for e in self._find_entries]
        try:
            if labels:
                self.find_menu.configure(values=labels, state='normal')
                if self.find_name_var.get() not in labels:
                    self.find_name_var.set(_('Choose…'))
            else:
                none = {self.find_kinds()[0]: _('No unique places on this map'),
                        self.find_kinds()[1]: _('No landmarks on this map')}.get(self.find_kind_var.get(),
                                                                          _('No settlements'))
                self.find_menu.configure(values=[none], state='disabled')
                self.find_name_var.set(none)
            explored = sum(1 for e in self._find_entries if not e[0].endswith('unexplored'))
            self.find_count.configure(text=_('{len} · {explored} explored', len=len(labels), explored=explored) if labels else '')
        except tk.TclError:
            return
        self.draw_highlights()

    def step_place(self, d):
        entries = getattr(self, '_find_entries', [])
        if not entries:
            return
        labels = [e[0] for e in entries]
        cur = self.find_name_var.get()
        i = labels.index(cur) + d if cur in labels else (0 if d > 0 else len(labels) - 1)
        self.find_name_var.set(labels[i % len(labels)])
        self.go_to_place()

    def go_to_place(self):
        entries = dict(getattr(self, '_find_entries', []))
        target = entries.get(self.find_name_var.get())
        if not target:
            return
        q, r = target
        self.flush_zoom()
        self.selected_hex = (q, r)
        self.update_info_panel(q, r, self.map_data['grid'][r][q])
        self.draw_selection()
        G = grid_geometry(self.map_data)
        size = self.cell_px()
        x, y = G.center(q, r, size)
        c = self.canvas
        c.update_idletasks()
        self._view_at(x + self.margin, y + self.margin, c.winfo_width() / 2, c.winfo_height() / 2)
        self.flash_cell(q, r)
        self.refresh_3d_view()

    def flash_cell(self, q, r, times=6):
        """Blink a large gold ring around a cell so it is easy to spot."""
        c = self.canvas
        if self._flash_job is not None:
            try:
                c.after_cancel(self._flash_job)
            except (tk.TclError, ValueError):
                pass
            self._flash_job = None
        c.delete('flash')
        if times <= 0:
            return
        if times % 2 == 0:
            G = grid_geometry(self.map_data)
            size = self.cell_px()
            x, y = G.center(q, r, size)
            x, y = x + self.margin, y + self.margin
            for k, w in ((2.6, 4), (1.8, 3)):
                rad = size * k
                c.create_oval(x - rad, y - rad, x + rad, y + rad, outline='#fbbf24', width=w, tags='flash')
        self._flash_job = c.after(260, lambda: self.flash_cell(q, r, times - 1))

    def draw_highlights(self):
        """Gold rings around every place of the kind chosen in Find a place."""
        c = getattr(self, 'canvas', None)
        if c is None or not self.map_data or not hasattr(self, 'margin'):
            return
        try:
            c.delete('highlight')
            if not (getattr(self, 'find_highlight_var', None) and self.find_highlight_var.get()):
                return
            G = grid_geometry(self.map_data)
            size = self.cell_px()
            for _k, (q, r) in getattr(self, '_find_entries', []):
                x, y = G.center(q, r, size)
                x, y = x + self.margin, y + self.margin
                rad = size * 0.95
                c.create_oval(x - rad, y - rad, x + rad, y + rad, outline='#111827', width=5, tags='highlight')
                c.create_oval(x - rad, y - rad, x + rad, y + rad, outline='#fbbf24', width=2.5, tags='highlight')
            c.tag_raise('selection')
        except tk.TclError:
            pass

    # ------------------------------------------------------------ paint water
    PAINT_TOOLS = ((N_('🏞 Lake'), 'lake'), (N_('🌊 Sea'), 'sea'), (N_('〰 River'), 'river'), (N_('💧 Spring'), 'spring'),
                   (N_('⛰ Land'), 'land'), (N_('✕ River'), 'erase'))
    PAINT_COLORS = {'lake': '#7dd3fc', 'sea': '#1e3a8a', 'land': '#a16207', 'spring': '#38bdf8',
                    'unspring': '#ef4444', 'erase': '#ef4444', 'river': '#60a5fa'}

    def paint_tools(self):
        return tuple((_(a), b) for a, b in self.PAINT_TOOLS)

    def build_paint_panel(self, parent):
        cw = self.cell_word()
        panel = ctk.CTkFrame(parent, fg_color='#111827', corner_radius=10, border_width=1, border_color='#0369a1')
        head = ctk.CTkFrame(panel, fg_color='transparent')
        head.pack(fill='x', padx=10, pady=(8, 2))
        ctk.CTkLabel(head, text=_('🖌 Paint water'), font=("Arial", 14, "bold")).pack(side='left')
        ctk.CTkButton(head, text=_('Done'), width=60, height=26, command=self.toggle_paint_mode).pack(side='right')
        self.paint_tool_var = tk.StringVar(value=self.paint_tools()[0][0])
        ctk.CTkSegmentedButton(panel, values=[t[0] for t in self.paint_tools()], variable=self.paint_tool_var,
                               font=("Arial", 11)).pack(padx=10, pady=4)
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=10, pady=2)
        ctk.CTkLabel(row, text=_('Brush:'), font=("Arial", 11)).pack(side='left')
        self.paint_brush_var = tk.StringVar(value='1')
        ctk.CTkSegmentedButton(row, values=['1', '2', '3'], variable=self.paint_brush_var, width=90).pack(
            side='left', padx=6)
        ctk.CTkLabel(row, text=_('(1 = one {cw}; River and Spring use one {cw})', cw=_(cw)), font=("Arial", 10)).pack(side='left')
        self.paint_keep_var = tk.BooleanVar(value=True)
        self.paint_auto_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(panel, text=_('Keep rivers from rainfall'), variable=self.paint_keep_var,
                        font=("Arial", 11), command=lambda: self.apply_paint(force=True)).pack(
            anchor='w', padx=12, pady=2)
        ctk.CTkCheckBox(panel, text=_('Work out the flow after each stroke'), variable=self.paint_auto_var,
                        font=("Arial", 11)).pack(anchor='w', padx=12, pady=2)
        row2 = ctk.CTkFrame(panel, fg_color='transparent')
        row2.pack(fill='x', padx=10, pady=(4, 2))
        ctk.CTkButton(row2, text=_('↶ Undo'), width=80, command=self.undo_paint).pack(side='left')
        ctk.CTkButton(row2, text=_('💧 Work out flow'), width=130, fg_color='#0369a1', hover_color='#075985',
                      command=lambda: self.apply_paint(force=True)).pack(side='left', padx=6)
        self.paint_status = ctk.CTkLabel(panel, text=_('Paint on the map. Right-drag pans.'), font=("Arial", 10),
                                         wraplength=330, justify='left')
        self.paint_status.pack(anchor='w', padx=12, pady=(2, 8))
        return panel

    def toggle_paint_mode(self):
        if not self.map_data:
            return
        if not self.paint_mode and not self.profile.get('hydrology', True):
            messagebox.showinfo(_('Paint water'), _('{map_title} has no rivers or lakes that flow, so there is no water to paint here.', map_title=self.map_title()))
            return
        if self.paint_mode and (self.paint_edits or self.paint_rivers):
            self.apply_paint()
        if not self.paint_mode and self.sculpt_mode:
            self.toggle_sculpt_mode()
        self.paint_mode = not self.paint_mode
        if self.paint_mode:
            self.paint_btn.place_forget()
            self.sculpt_btn.place_forget()
            self.paint_panel.place(x=8, y=8)
            self.canvas.configure(cursor='pencil')
            self.paint_status.configure(text=(_('Lake fills its basin and drains away as a river. River: draw it; it runs from the higher end to the lower end, its bed cut where needed. ✕ River removes a river from there upstream. Right-drag pans.')))
        else:
            self.paint_panel.place_forget()
            self.paint_btn.place(x=8, y=8)
            self.sculpt_btn.place(x=136, y=8)
            self.canvas.configure(cursor='')
            self.canvas.delete('paint')

    def paint_cells(self, center):
        """Cells under the brush around a centre cell."""
        G = grid_geometry(self.map_data)
        rad = int(self.paint_brush_var.get()) - 1
        q0, r0 = center
        W, H = self.map_data['width'], self.map_data['height']
        out = []
        for q in range(q0 - rad - 1, q0 + rad + 2):
            for r in range(r0 - rad - 1, r0 + rad + 2):
                if 0 <= q < W and 0 <= r < H and G.distance((q, r), center) <= rad:
                    out.append((q, r))
        return out

    def paint_at(self, event):
        hit = self.hex_at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if not hit:
            return
        tool = dict(self.paint_tools()).get(self.paint_tool_var.get(), 'lake')
        if tool == 'river':
            stroke = getattr(self, '_river_stroke', None)
            if stroke is None:
                stroke = self._river_stroke = []
            if not stroke or stroke[-1] != hit:
                stroke.append(hit)
                self.draw_paint_preview()
            return
        cells = [hit] if tool in ('spring', 'unspring') else self.paint_cells(hit)
        new = False
        for q, r in cells:
            if self.map_data['grid'][r][q].get('terrain') == 'VOID':
                continue
            if self.paint_edits.get((q, r)) != tool:
                self.paint_edits[(q, r)] = tool
                new = True
        if new:
            self.draw_paint_preview()

    def draw_paint_preview(self):
        c = getattr(self, 'canvas', None)
        if c is None:
            return
        c.delete('paint')
        G = grid_geometry(self.map_data)
        size = self.cell_px()
        strokes = list(self.paint_rivers) + ([self._river_stroke] if getattr(self, '_river_stroke', None) else [])
        for stroke in strokes:
            pts = [v for q, r in stroke for v in (G.center(q, r, size)[0] + self.margin,
                                                  G.center(q, r, size)[1] + self.margin)]
            if len(pts) >= 4:
                c.create_line(pts, fill='#0f172a', width=max(4, size * 0.3), capstyle='round', joinstyle='round',
                              tags='paint')
                c.create_line(pts, fill=self.PAINT_COLORS['river'], width=max(2, size * 0.18), capstyle='round',
                              joinstyle='round', tags='paint')
            else:
                x, y = pts[0], pts[1]
                rad = size * 0.25
                c.create_oval(x - rad, y - rad, x + rad, y + rad, fill=self.PAINT_COLORS['river'], tags='paint')
        for (q, r), h in self.sculpt_pending.items():
            x, y = G.center(q, r, size)
            x, y = x + self.margin, y + self.margin
            col = render.height_color(h, self.map_data['grid'][r][q]['terrain'])
            pts = [v for p in G.corners(x, y, size * 0.9) for v in p]
            c.create_polygon(pts, fill=col, outline='#fbbf24', width=1, tags='paint')
        ramp = getattr(self, '_ramp_line', None)
        if ramp:
            (q0, r0), (q1, r1) = ramp
            x0, y0 = G.center(q0, r0, size)
            x1, y1 = G.center(q1, r1, size)
            c.create_line(x0 + self.margin, y0 + self.margin, x1 + self.margin, y1 + self.margin, fill='#fbbf24',
                          width=3, dash=(6, 4), arrow='last', tags='paint')
        for (q, r), tool in self.paint_edits.items():
            x, y = G.center(q, r, size)
            x, y = x + self.margin, y + self.margin
            col = self.PAINT_COLORS[tool]
            if tool in ('spring', 'unspring'):
                rad = size * 0.35
                c.create_oval(x - rad, y - rad, x + rad, y + rad, fill=col, outline='white', width=2, tags='paint')
            else:
                pts = [v for p in G.corners(x, y, size * 0.92) for v in p]
                c.create_polygon(pts, fill=col, stipple='gray50', outline=col, width=2, tags='paint')

    def apply_paint(self, force=False):
        """Apply the painted water and work out the flow from the heights."""
        if not self.map_data or (not self.paint_edits and not self.paint_rivers and not force):
            return
        edits, self.paint_edits = self.paint_edits, {}
        rivers, self.paint_rivers = self.paint_rivers, []
        self.run_reflow(edits, rivers=rivers, status=self.paint_status)

    def run_reflow(self, edits, rivers=None, ground=None, status=None):
        """Apply water edits, painted rivers and sculpted heights, then work out the water flow."""
        md = self.map_data
        self.paint_undo.append((copy.deepcopy(md['grid']), copy.deepcopy(md.get('water_bodies') or {}),
                                md.get('river_threshold')))
        del self.paint_undo[:-15]
        try:
            gen = MapGenerator.from_map(md, self.profile)
            rep = gen.reflow_water(edits, keep_rivers=self.paint_keep_var.get(), ground=ground,
                                   river_paths=rivers,
                                   basins_hold_water=bool(getattr(self, 'sculpt_basin_var', None)
                                                          and self.sculpt_basin_var.get()))
        except Exception as e:
            self.paint_undo.pop()
            messagebox.showerror(_('Map editing'), _('Could not work out the water flow:\n{e}', e=e))
            return
        md['grid'] = gen.grid
        md['water_bodies'] = gen.water_bodies
        md['river_threshold'] = getattr(gen, 'river_threshold', md.get('river_threshold'))
        md['water_edited'] = True
        self.after_water_change()
        sq = self.cell_word() == 'square'
        notes = [_n("{n} lake|{n} lakes", rep['lakes']) + ', '
                 + (_n("{n} river square|{n} river squares", rep['river_cells']) if sq
                    else _n("{n} river hex|{n} river hexes", rep['river_cells'])) + ', '
                 + _n("{n} spring.|{n} springs.", rep['springs'])]
        if rep['joined_sea']:
            notes.append(_n("{n} lake square touching the sea joined it.|{n} lake squares touching the sea joined it.",
                            rep['joined_sea']) if sq else
                         _n("{n} lake hex touching the sea joined it.|{n} lake hexes touching the sea joined it.",
                            rep['joined_sea']))
        if rep['skipped']:
            notes.append(_n("{n} settlement square was left dry.|{n} settlement squares were left dry.",
                            rep['skipped']) if sq else
                         _n("{n} settlement hex was left dry.|{n} settlement hexes were left dry.", rep['skipped']))
        if rep.get('sculpted'):
            notes.insert(0, _n("Reshaped {n} square.|Reshaped {n} squares.", rep['sculpted']) if sq
                         else _n("Reshaped {n} hex.|Reshaped {n} hexes.", rep['sculpted']))
        try:
            (status or self.paint_status).configure(text=' '.join(notes))
        except (tk.TclError, AttributeError):
            pass

    def undo_paint(self, status=None):
        status = status or self.paint_status
        if self.paint_edits or self.paint_rivers or self.sculpt_pending:
            self.paint_edits, self.paint_rivers, self.sculpt_pending = {}, [], {}
            self.draw_paint_preview()
            return
        if not self.paint_undo:
            status.configure(text=_('Nothing to undo.'))
            return
        grid, wb, thr = self.paint_undo.pop()
        self.map_data['grid'], self.map_data['water_bodies'], self.map_data['river_threshold'] = grid, wb, thr
        self.after_water_change()
        status.configure(text=_('Undone. {len} more step(s) can be undone.', len=len(self.paint_undo)))

    # ------------------------------------------------------------ sculpt land
    SCULPT_TOOLS = ((N_('⬆ Raise'), 'raise'), (N_('⬇ Lower'), 'lower'), (N_('≈ Smooth'), 'smooth'),
                    (N_('▬ Flatten'), 'flatten'), (N_('◢ Slope'), 'ramp'), (N_('✶ Rough'), 'roughen'), (N_('= Set'), 'set'))
    SCULPT_HELP = {
        'raise': N_('Raise: lifts the ground under the brush (a hill with soft edges on).'),
        'lower': N_('Lower: digs the ground down (a valley or basin).'),
        'smooth': N_('Smooth: evens out bumps by blending each {c} with its neighbours.'),
        'flatten': N_('Flatten: brings the ground to the height of the {c} where the stroke starts (a plateau).'),
        'ramp': N_('Slope: drag from one {c} to another for an even slope between their heights; the brush sets how wide it is.'),
        'roughen': N_('Rough: adds random bumps (crags, badlands).'),
        'set': N_('Set: sets the ground to the exact height typed below.'),
    }

    def sculpt_tools(self):
        return tuple((_(a), b) for a, b in self.SCULPT_TOOLS)

    def units_factor(self):
        return 3.28084 if self.settings.get('units') == 'ft' else 1.0

    def build_sculpt_panel(self, parent):
        cw = self.cell_word()
        u = 'ft' if self.settings.get('units') == 'ft' else 'm'
        panel = ctk.CTkFrame(parent, fg_color='#111827', corner_radius=10, border_width=1, border_color='#b45309')
        head = ctk.CTkFrame(panel, fg_color='transparent')
        head.pack(fill='x', padx=10, pady=(8, 2))
        ctk.CTkLabel(head, text=_('⛏ Sculpt land'), font=("Arial", 14, "bold")).pack(side='left')
        ctk.CTkButton(head, text=_('Done'), width=60, height=26, command=self.toggle_sculpt_mode).pack(side='right')
        self.sculpt_tool_var = tk.StringVar(value=self.sculpt_tools()[0][0])
        ctk.CTkSegmentedButton(panel, values=[t[0] for t in self.sculpt_tools()], variable=self.sculpt_tool_var,
                               font=("Arial", 11), command=lambda _v: self.sculpt_help()).pack(padx=10, pady=4)

        def slider_row(label, var, lo, hi, steps, fmt):
            row = ctk.CTkFrame(panel, fg_color='transparent')
            row.pack(fill='x', padx=10, pady=1)
            ctk.CTkLabel(row, text=label, width=70, anchor='w', font=("Arial", 11)).pack(side='left')
            val = ctk.CTkLabel(row, text='', width=70, anchor='e', font=("Arial", 11))
            ctk.CTkSlider(row, from_=lo, to=hi, number_of_steps=steps, variable=var, width=220,
                          command=lambda v: val.configure(text=fmt(v))).pack(side='left', padx=4)
            val.pack(side='left')
            val.configure(text=fmt(var.get()))
        self.sculpt_radius_var = tk.DoubleVar(value=1)
        self.sculpt_strength_var = tk.DoubleVar(value=100 * self.units_factor())
        slider_row(_('Brush:'), self.sculpt_radius_var, 0, 6, 6,
                   lambda v: (_n("{n} square|{n} squares", int(round(v)) * 2 + 1) if cw == 'square'
                              else _n("{n} hex|{n} hexes", int(round(v)) * 2 + 1)))
        slider_row(_('Strength:'), self.sculpt_strength_var, 5 * self.units_factor(), 600 * self.units_factor(), 119,
                   lambda v: f"{v:,.0f} {u}")
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=10, pady=2)
        ctk.CTkLabel(row, text=_('Set height ({u}):', u=u), font=("Arial", 11)).pack(side='left')
        self.sculpt_set_var = tk.StringVar(value=f"{500 * self.units_factor():.0f}")
        ctk.CTkEntry(row, textvariable=self.sculpt_set_var, width=80).pack(side='left', padx=6)
        self.sculpt_soft_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(row, text=_('Soft edges'), variable=self.sculpt_soft_var, font=("Arial", 11)).pack(
            side='left', padx=6)
        row2 = ctk.CTkFrame(panel, fg_color='transparent')
        row2.pack(fill='x', padx=10, pady=2)
        self.sculpt_heights_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(row2, text=_('Show heights'), variable=self.sculpt_heights_var, font=("Arial", 11),
                        command=self.sculpt_show_heights).pack(side='left')
        ctk.CTkCheckBox(row2, text=_('Keep rivers from rainfall'), variable=self.paint_keep_var,
                        font=("Arial", 11)).pack(side='left', padx=10)
        self.sculpt_basin_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(panel, text=_('Deep basins fill with water (lakes)'), variable=self.sculpt_basin_var,
                        font=("Arial", 11)).pack(anchor='w', padx=12, pady=2)
        row3 = ctk.CTkFrame(panel, fg_color='transparent')
        row3.pack(fill='x', padx=10, pady=(4, 2))
        ctk.CTkButton(row3, text=_('↶ Undo'), width=80,
                      command=lambda: self.undo_paint(self.sculpt_status)).pack(side='left')
        self.sculpt_status = ctk.CTkLabel(panel, text='', font=("Arial", 10), wraplength=420, justify='left')
        self.sculpt_status.pack(anchor='w', padx=12, pady=(2, 8))
        return panel

    def sculpt_help(self):
        tool = dict(self.sculpt_tools()).get(self.sculpt_tool_var.get(), 'raise')
        try:
            self.sculpt_status.configure(text=_(self.SCULPT_HELP[tool]).format(c=_(self.cell_word()))
                                         + _(' Rivers and lakes follow the new heights. Right-drag pans.'))
        except (tk.TclError, AttributeError):
            pass

    def toggle_sculpt_mode(self):
        if not self.map_data:
            return
        if not self.sculpt_mode and self.paint_mode:
            self.toggle_paint_mode()
        self.sculpt_mode = not self.sculpt_mode
        if self.sculpt_mode:
            self.paint_btn.place_forget()
            self.sculpt_btn.place_forget()
            self.sculpt_panel.place(x=8, y=8)
            self.canvas.configure(cursor='crosshair')
            self._height_view_before = self.height_view
            self.sculpt_show_heights()
            self.sculpt_help()
        else:
            self.sculpt_pending = {}
            self._ramp_line = None
            self.sculpt_panel.place_forget()
            self.paint_btn.place(x=8, y=8)
            self.sculpt_btn.place(x=136, y=8)
            self.canvas.configure(cursor='')
            if self.height_view != getattr(self, '_height_view_before', self.height_view):
                self.height_view = self._height_view_before
                self.draw_map()
            else:
                self.canvas.delete('paint')

    def sculpt_show_heights(self):
        want = bool(self.sculpt_heights_var.get())
        if want != self.height_view:
            self.height_view = want
            self.draw_map()

    def ground_of(self, q, r):
        """Ground height in metres: a lake cell's bed, otherwise its elevation."""
        c = self.map_data['grid'][r][q]
        e = float(c.get('elevation') or 0.0)
        return e - float(c.get('depth') or 0.0) if c['terrain'] == 'LAKE' else e

    def sculpt_weights(self, center, radius=None):
        """{cell: weight} under the brush; weights fall off towards the edge with soft edges on."""
        G = grid_geometry(self.map_data)
        rad = int(round(self.sculpt_radius_var.get())) if radius is None else radius
        soft = self.sculpt_soft_var.get()
        q0, r0 = center
        W, H = self.map_data['width'], self.map_data['height']
        out = {}
        for q in range(q0 - rad - 1, q0 + rad + 2):
            for r in range(r0 - rad - 1, r0 + rad + 2):
                if not (0 <= q < W and 0 <= r < H) or self.map_data['grid'][r][q]['terrain'] == 'VOID':
                    continue
                d = G.distance((q, r), center)
                if d <= rad:
                    out[(q, r)] = 1.0 - 0.75 * (d / (rad + 0.5)) ** 2 if (soft and rad > 0) else 1.0
        return out

    def sculpt_press(self, event):
        hit = self.hex_at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        self._sculpt_touched = {}
        self.sculpt_pending = {}
        self._sculpt_start = hit
        self._ramp_line = None
        self._sculpt_rng = random.Random()
        if hit is None:
            return
        tool = dict(self.sculpt_tools()).get(self.sculpt_tool_var.get(), 'raise')
        self._sculpt_target = self.ground_of(*hit)
        if tool == 'set':
            try:
                self._sculpt_target = float(self.sculpt_set_var.get()) / self.units_factor()
            except ValueError:
                self.sculpt_status.configure(text=_('Type a number for the height to set.'))
                self._sculpt_start = None
                return
        if tool == 'ramp':
            self._ramp_line = (hit, hit)
            self.draw_paint_preview()
            return
        self.sculpt_dab(hit)

    def sculpt_drag(self, event):
        if getattr(self, '_sculpt_start', None) is None:
            return
        hit = self.hex_at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if hit is None:
            return
        if dict(self.sculpt_tools()).get(self.sculpt_tool_var.get()) == 'ramp':
            if self._ramp_line and self._ramp_line[1] != hit:
                self._ramp_line = (self._sculpt_start, hit)
                self.draw_paint_preview()
            return
        self.sculpt_dab(hit)

    def sculpt_dab(self, center):
        """Apply the brush around a cell. Within one stroke each cell is changed once, at its strongest."""
        tool = dict(self.sculpt_tools()).get(self.sculpt_tool_var.get(), 'raise')
        amount = self.sculpt_strength_var.get() / self.units_factor()
        changed = False
        for cell, w in self.sculpt_weights(center).items():
            if w <= self._sculpt_touched.get(cell, 0.0):
                continue
            self._sculpt_touched[cell] = w
            old = self.ground_of(*cell)
            if tool == 'raise':
                new = old + amount * w
            elif tool == 'lower':
                new = old - amount * w
            elif tool == 'smooth':
                G = grid_geometry(self.map_data)
                ns = [n for n in G.neighbors(*cell) if 0 <= n[0] < self.map_data['width']
                      and 0 <= n[1] < self.map_data['height']
                      and self.map_data['grid'][n[1]][n[0]]['terrain'] not in ('VOID',)]
                avg = sum(self.ground_of(*n) for n in ns) / len(ns) if ns else old
                new = old + (avg - old) * min(1.0, w * (0.4 + amount / 300.0))
            elif tool in ('flatten', 'set'):
                new = old + (self._sculpt_target - old) * w
            elif tool == 'roughen':
                new = old + self._sculpt_rng.uniform(-1.0, 1.0) * amount * w
            else:
                continue
            self.sculpt_pending[cell] = round(new, 2)
            changed = True
        if changed:
            self.draw_paint_preview()

    def sculpt_release(self, event):
        start = getattr(self, '_sculpt_start', None)
        self._sculpt_start = None
        if start is None:
            return
        if dict(self.sculpt_tools()).get(self.sculpt_tool_var.get()) == 'ramp' and self._ramp_line:
            a, b = self._ramp_line
            self._ramp_line = None
            if a == b:
                self.draw_paint_preview()
                self.sculpt_status.configure(text=_('Slope: drag from one cell to another.'))
                return
            self.sculpt_pending = self.ramp_heights(a, b)
        if self.sculpt_pending:
            ground, self.sculpt_pending = self.sculpt_pending, {}
            self.run_reflow({}, ground=ground, status=self.sculpt_status)

    def ramp_heights(self, a, b):
        """An even slope from cell a's height to cell b's, as wide as the brush."""
        G = grid_geometry(self.map_data)
        ha, hb = self.ground_of(*a), self.ground_of(*b)
        ax, ay = G.center(a[0], a[1], 1)
        bx, by = G.center(b[0], b[1], 1)
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        rad = int(round(self.sculpt_radius_var.get()))
        step = math.sqrt(3)                     # distance between neighbouring cell centres
        reach = (rad + 0.5) * step
        soft = self.sculpt_soft_var.get()
        out = {}
        W, H = self.map_data['width'], self.map_data['height']
        for r in range(H):
            for q in range(W):
                if self.map_data['grid'][r][q]['terrain'] == 'VOID':
                    continue
                x, y = G.center(q, r, 1)
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
                d = math.hypot(x - (ax + t * dx), y - (ay + t * dy))
                if d > reach:
                    continue
                w = 1.0 - 0.75 * (d / reach) ** 2 if (soft and rad > 0) else 1.0
                old = self.ground_of(q, r)
                out[(q, r)] = round(old + (ha + (hb - ha) * t - old) * w, 2)
        return out

    def after_water_change(self):
        self.draw_map()
        try:
            for w in self.legend_frame.winfo_children():
                w.destroy()
            self.build_legend()
        except (tk.TclError, AttributeError):
            pass
        if self.selected_hex:
            q, r = self.selected_hex
            self.update_info_panel(q, r, self.map_data['grid'][r][q])
        if self.view3d is not None:
            try:
                self.view3d.retarget(reset_exaggeration=False)
            except tk.TclError:
                self.view3d = None
        self.refresh_finder()

    def hex_at(self, x, y):
        """The cell (hex or square) under canvas point (x, y), or None."""
        G = grid_geometry(self.map_data)
        return G.cell_at(x - self.margin, y - self.margin, self.cell_px(),
                         self.map_data['width'], self.map_data['height'])

    def on_canvas_click(self, event):
        hit = self.hex_at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if hit and self.map_data['grid'][hit[1]][hit[0]].get('terrain') == 'VOID':
            hit = None
        if hit:
            q, r = hit
            self.selected_hex = (q, r)
            self.update_info_panel(q, r, self.map_data['grid'][r][q])
            self.draw_selection()
            self.refresh_3d_view()

    def describe_river(self, rv, q, r):
        name = rv.get('name') or _(self.profile['water'].get('river_label', 'River'))
        to = rv.get('to')
        kind = rv.get('kind')
        if kind == 'edge':
            where = _('off the map')
        elif kind == 'sea':
            where = _('into {value}', value=self.map_data['grid'][to[1]][to[0]].get('water_name', _('the sea')))
        elif kind == 'lake':
            where = _('into {value}', value=self.map_data['grid'][to[1]][to[0]].get('water_name', _('a lake')))
        else:
            where = _('downstream')
        direction = _(grid_geometry(self.map_data).compass((q, r), tuple(to))) if to else ''
        text = _('{name}, flowing {direction} {where}', name=name, direction=direction, where=where).replace('  ', ' ')
        if rv.get('feature'):
            text += f" ({_(rv['feature'])})"
        return text

    def update_info_panel(self, q, r, hex_data):
        t = render.terrain_def(self.profile, hex_data['terrain'])
        self.notes_text.configure(state='normal')
        self.notes_text.delete('0.0', 'end')
        fog_enabled = self.map_data.get('fog_of_war_enabled', True)
        if fog_enabled and not hex_data['explored']:
            info_text = _('{title} ({q}, {r})\n{value}\n\nStatus: UNEXPLORED\n\n', title=_(self.cell_word().title()), q=q, r=r, value='=' * 30)
            info_text += (_('This {cell_word} has not been explored yet.\nReveal it to view terrain, POIs, and notes.', cell_word=_(self.cell_word())))
            self.notes_text.insert('0.0', info_text)
            self.notes_text.configure(state='disabled')
            self.save_notes_btn.configure(state='disabled')
            return

        units = self.settings['units']
        info = f"{_(self.cell_word().title())} ({q}, {r})\n{'=' * 30}\n\n"
        info += _('Terrain: {name}\n', name=_(t['name']))
        if hex_data.get('subtype'):
            info += _('Subtype: {subtype}\n', subtype=_(hex_data['subtype']))
        if t.get('perilous') and t.get('desc'):
            info += f"⚠ {t['desc']}\n"
        e = hex_data.get('elevation')
        if e is not None:
            if hex_data['terrain'] == 'OCEAN':
                info += _('Depth: {format_elev} below sea level\n', format_elev=render.format_elev(-e, units))
            elif hex_data['terrain'] == 'LAKE':
                info += _('Water surface: {format_elev}', format_elev=render.format_elev(e, units))
                if hex_data.get('depth'):
                    info += _(' (depth {format_elev})', format_elev=render.format_elev(hex_data['depth'], units))
                info += "\n"
            else:
                other = 'ft' if units == 'm' else 'm'
                info += _('Elevation: {format_elev} ({format_elev2})\n', format_elev=render.format_elev(e, units), format_elev2=render.format_elev(e, other))
        if hex_data.get('temperature') is not None:
            info += _('Climate: {climate_word} (~{temperature:.0f} °C)\n', climate_word=_(climate_word(hex_data['temperature'])), temperature=hex_data['temperature'])
        if hex_data.get('water_name'):
            info += _('Water: {water_name}\n', water_name=hex_data['water_name'])
        if hex_data.get('river'):
            info += _('River: {describe_river}\n', describe_river=self.describe_river(hex_data['river'], q, r))
            if hex_data.get('spring'):
                info += _('Spring: the river rises here\n')
        info += "\n"

        s = hex_data.get('settlement')
        if s:
            info += _('Settlement: {name}\nType: {type}{value}\n', name=s['name'], type=_(s['type']), value=_(' (port)') if s.get('port') else '')
            if s.get('gate_to'):
                info += _('Gate to: {gate_to}\n', gate_to=s['gate_to'])
            if s.get('faction'):
                info += _('Faction: {faction}\n', faction=s['faction'])
            info += "\n"
        p = hex_data.get('poi')
        if p:
            items = p.get('items') or []
            names = [i['name'] + (_(' (unique)') if i.get('kind') == 'unique' else
                                  _(' (landmark)') if i.get('kind') == 'landmark' else '') for i in items]
            if not names:
                names = [p['name']]
            if len(names) > 1:
                info += _('POIs ({len}): {join}\n\n', len=len(names), join=', '.join(names))
            else:
                info += _('POI: {value}\n\n', value=names[0])

        info += _('Status: {value}\n{value2}\n\n', value=_('EXPLORED') if hex_data['explored'] else _('UNEXPLORED'), value2='=' * 30)
        info += _('NOTES:\n') + "-" * 30 + "\n"
        self.notes_text.insert('0.0', info)
        if hex_data.get('notes'):
            self.notes_text.insert('end', hex_data['notes'])
        self.save_notes_btn.configure(state='normal')

    # ---------------------------------------------------------- save/load
    def export_map(self):
        if not self.map_data:
            return
        filename = filedialog.asksaveasfilename(
            defaultextension='.json', filetypes=[(_('JSON files'), '*.json'), (_('All files'), '*.*')],
            initialfile=_('hex-map-{strftime}.json', strftime=datetime.now().strftime('%Y-%m-%d')))
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(self.map_data, f, indent=2, ensure_ascii=False)
                messagebox.showinfo(_('Export'), _('Map exported successfully!'))
            except Exception as e:
                messagebox.showerror(_('Export Error'), _('Failed to export map:\n{str}', str=str(e)))

    def load_map(self):
        filename = filedialog.askopenfilename(filetypes=[(_('JSON files'), '*.json'), (_('All files'), '*.*')])
        if not filename:
            return
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            for r in range(data['height']):
                for q in range(data['width']):
                    cell = data['grid'][r][q]
                    if cell is None:
                        continue
                    cell.setdefault('notes', '')
                    cell.setdefault('river', None)
            data.setdefault('fog_of_war_enabled', True)
            data.setdefault('setting', 'generic')
            self.map_data = data
            self.zoom_size = None
            self.paint_undo = []
            self.profile = sd.get_profile(data.get('setting', 'generic'), data.get('plane'), data.get('layer'))
            self.height_view = False
            self.show_map()
        except Exception as e:
            messagebox.showerror(_('Load Error'), _('Failed to load map:\n{str}', str=str(e)))

    # ---------------------------------------------------- TaleSpire export
    def open_talespire_dialog(self):
        if not self.map_data:
            return
        win = ctk.CTkToplevel(self.root)
        win.title(_('Export to TaleSpire'))
        win.geometry("560x640")
        win.transient(self.root)
        win.after(150, lambda: (win.grab_set(), win.focus_force()))

        name_var = tk.StringVar(value=_('{map_title} hex map', map_title=self.map_title()))
        tph_var = tk.IntVar(value=6)
        height_var = tk.IntVar(value=12)
        shape_var = tk.StringVar(value=_('Smooth slopes'))
        props_var = tk.StringVar(value=_('Normal'))
        rivers_var = tk.BooleanVar(value=True)
        scope_var = tk.StringVar(value=_('All hexes'))
        kit_var = tk.BooleanVar(value=True)

        ctk.CTkLabel(win, text=_('Export to TaleSpire'), font=("Arial", 18, "bold")).pack(pady=(15, 4))
        ctk.CTkLabel(win, text=_('Builds the map from real TaleSpire tiles and props as slabs you paste with Ctrl+V.'), font=("Arial", 11), wraplength=500).pack(pady=(0, 8))
        form = ctk.CTkFrame(win)
        form.pack(fill='x', padx=20)

        def row(label, make):
            f = ctk.CTkFrame(form, fg_color='transparent')
            f.pack(fill='x', pady=4, padx=10)
            ctk.CTkLabel(f, text=label, width=200, anchor='w', justify='left', wraplength=196).pack(side='left')
            make(f).pack(side='left', fill='x', expand=True)

        size_label = ctk.CTkLabel(form, text="", font=("Arial", 10))

        def update_size(*_a):
            t = int(tph_var.get())
            G = grid_geometry(self.map_data)
            x0, y0, x1, y1 = G.bounds(self.map_data['width'], self.map_data['height'], t / math.sqrt(3))
            w, h = int(math.ceil(x1 - x0 - 1e-9)), int(math.ceil(y1 - y0 - 1e-9))
            size_label.configure(text=_('Each {cell_name} is {t} tiles ({value} ft) across; the map is about {w} × {h} tiles.{value2}', cell_name=_(G.cell_name), t=t, value=t * 5, w=w, h=h, value2=_('  TaleSpire shows about 300 tiles from one spot.') if max(w, h) > 300 else ''))

        row(_('Name:'), lambda f: ctk.CTkEntry(f, textvariable=name_var))
        row(_('Tiles per {cell_word}:', cell_word=_(self.cell_word())), lambda f: ctk.CTkSlider(f, from_=3, to=12, number_of_steps=9, variable=tph_var,
                                                      command=update_size))
        size_label.pack(anchor='w', padx=20)
        row(_('Tallest ground (tiles):'), lambda f: ctk.CTkSlider(f, from_=2, to=40, number_of_steps=38,
                                                               variable=height_var))
        hl = ctk.CTkLabel(form, text="", font=("Arial", 10))
        hl.pack(anchor='w', padx=20)
        height_var.trace_add('write', lambda *_e: hl.configure(
            text=_('The highest land stands {value} tiles ({value2} ft) above sea level.', value=height_var.get(), value2=height_var.get() * 5)))
        row(_('Terrain:'), lambda f: ctk.CTkSegmentedButton(f, values=[_('Smooth slopes'), _('Terraced hexes')],
                                                         variable=shape_var))
        row(_('Trees and rocks:'), lambda f: ctk.CTkSegmentedButton(f, values=[_('None'), _('Light'), _('Normal'), _('Dense')],
                                                                 variable=props_var))
        row(_('Include:'), lambda f: ctk.CTkSegmentedButton(f, values=[_('All hexes'), _('Explored hexes only')],
                                                         variable=scope_var))
        ctk.CTkCheckBox(win, text=_('Cut river channels'), variable=rivers_var).pack(anchor='w', padx=40, pady=(10, 3))
        ctk.CTkCheckBox(win, text=_('Reveal kit for fog of war (one slab per {cell_word} + explored base)', cell_word=_(self.cell_word())),
                        variable=kit_var).pack(anchor='w', padx=40, pady=3)
        ctk.CTkLabel(win, text=_("The terrain is real tiles on TaleSpire's 1×1 grid, so line of sight, Vision Limits and fog of war are blocked by hills, cliffs and trees. Use the reveal kit to paste hexes in as the party discovers them; every slab shares one corner pebble, so pieces line up."), font=("Arial", 10), wraplength=480, justify='left').pack(
            padx=20, pady=(8, 4))
        update_size()
        height_var.set(12)

        def do_export():
            out_dir = filedialog.askdirectory(title=_('Choose a folder for the TaleSpire files'), parent=win)
            if not out_dir:
                return
            win.configure(cursor='watch')
            win.update_idletasks()
            try:
                res = talespire_export.export(
                    self.map_data, self.profile, out_dir, name_var.get() or _('hex map'),
                    tiles_per_hex=int(tph_var.get()), max_height=int(height_var.get()),
                    smooth=shape_var.get() == _('Smooth slopes'),
                    props={_('None'): 'none', _('Light'): 'light', _('Normal'): 'normal',
                           _('Dense'): 'dense'}.get(props_var.get(), 'normal'),
                    rivers=rivers_var.get(), scope='explored' if scope_var.get() == _('Explored hexes only') else 'all',
                    reveal_kit=kit_var.get())
            except Exception as e:
                win.configure(cursor='')
                messagebox.showerror(_('TaleSpire Export'), _('Export failed:\n{e}', e=e), parent=win)
                return
            win.destroy()
            self.show_talespire_result(res)

        ctk.CTkButton(win, text=_('Export…'), font=("Arial", 14, "bold"), height=40, fg_color="green",
                      hover_color="dark green", command=do_export).pack(pady=14)

    def show_talespire_result(self, res):
        win = ctk.CTkToplevel(self.root)
        win.title(_('TaleSpire slabs'))
        win.geometry("560x520")
        win.transient(self.root)
        main = res['main']
        ctk.CTkLabel(win, text=_('TaleSpire slabs ready'), font=("Arial", 18, "bold")).pack(pady=(14, 4))
        ctk.CTkLabel(win, text=_("Copy a piece, switch to TaleSpire (build mode) and press Ctrl+V, then click to place it. Place every further piece so its corner pebble sits on the first piece's pebble."), font=("Arial", 11), wraplength=500, justify='left').pack(padx=16)
        box = ctk.CTkScrollableFrame(win, height=260)
        box.pack(fill='both', expand=True, padx=16, pady=10)
        status = ctk.CTkLabel(win, text="", font=("Arial", 11, "bold"))

        def copy(text, n):
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            status.configure(text=_('Piece {n} copied: paste it in TaleSpire with Ctrl+V.', n=n))

        for n, (keys, text, size) in enumerate(main, 1):
            r = ctk.CTkFrame(box)
            r.pack(fill='x', pady=3)
            ctk.CTkLabel(r, text=_('Piece {n} of {len}: {len2} hexes, {count:,} assets, {value:.0%} of the slab limit', n=n, len=len(main), len2=len(keys), count=res['model'].count(keys), value=size / talespire_export.SLAB_LIMIT), anchor='w').pack(side='left', padx=8)
            ctk.CTkButton(r, text=_('📋 Copy'), width=80,
                          command=lambda t=text, i=n: copy(t, i)).pack(side='right', padx=6, pady=4)
        status.pack(pady=(0, 4))
        files = '\n'.join(os.path.basename(p) for p in res['paths'])
        ctk.CTkLabel(win, text=_('Also saved in {dirname}:\n{files}', dirname=os.path.dirname(res['paths'][0]), files=files), font=("Arial", 10),
                     wraplength=520, justify='left').pack(padx=16, pady=(0, 12))

    # ------------------------------------------------------ Foundry export
    def open_foundry_dialog(self):
        if not self.map_data:
            return
        win = ctk.CTkToplevel(self.root)
        win.title(_('Export to Foundry VTT'))
        win.geometry("560x680")
        win.transient(self.root)
        win.after(150, lambda: (win.grab_set(), win.focus_force()))

        default_name = _('{map_title} hex map', map_title=self.map_title())
        name_var = tk.StringVar(value=default_name)
        grid_var = tk.StringVar(value='100')
        dist_var = tk.StringVar(value='6')
        units_var = tk.StringVar(value='mi')
        folder_var = tk.StringVar(value='hexmaps')
        fog_var = tk.BooleanVar(value=False)
        labels_var = tk.BooleanVar(value=True)
        cw, cws = self.cell_word(), self.cells_word(self.map_data.get('grid_type'))
        pins_var = tk.StringVar(value=_('Explored {cws} only', cws=_(cws)))
        version_var = tk.StringVar(value=_('v12 or newer'))

        ctk.CTkLabel(win, text=_('Export to Foundry VTT'), font=("Arial", 18, "bold")).pack(pady=(15, 5))
        ctk.CTkLabel(win, text=_("Creates a map image and a scene file for Foundry's Import Data."),
                     font=("Arial", 11)).pack(pady=(0, 10))
        form = ctk.CTkFrame(win)
        form.pack(fill='x', padx=20)

        def row(label, widget_fn):
            f = ctk.CTkFrame(form, fg_color='transparent')
            f.pack(fill='x', pady=4, padx=10)
            ctk.CTkLabel(f, text=label, width=200, anchor='w', justify='left', wraplength=196).pack(side='left')
            widget_fn(f).pack(side='left', fill='x', expand=True)

        row(_('Scene name:'), lambda f: ctk.CTkEntry(f, textvariable=name_var))
        row(_('Foundry version:'), lambda f: ctk.CTkOptionMenu(f, values=[_('v12 or newer'), 'v11'],
                                                            variable=version_var))
        row(_('Grid size (px per {cw}):', cw=_(cw)), lambda f: ctk.CTkEntry(f, textvariable=grid_var, width=80))
        row(_('Distance per {cw}:', cw=_(cw)), lambda f: ctk.CTkEntry(f, textvariable=dist_var, width=80))
        row(_('Distance units:'), lambda f: ctk.CTkEntry(f, textvariable=units_var, width=80))
        row(_('Image folder in Foundry:'), lambda f: ctk.CTkEntry(f, textvariable=folder_var))
        row(_('Map pins:'), lambda f: ctk.CTkOptionMenu(
            f, values=[_('Explored {cws} only', cws=_(cws)), _('All settlements & POIs (GM)'), _('None')], variable=pins_var))
        ctk.CTkCheckBox(win, text=_('Bake fog of war into the image (player map)'), variable=fog_var).pack(
            anchor='w', padx=40, pady=(12, 4))
        ctk.CTkCheckBox(win, text=_('Show settlement names on the image'), variable=labels_var).pack(
            anchor='w', padx=40, pady=4)
        coords_get = self.coords_option(win)
        ctk.CTkLabel(win, text=_("Map pins have no journal entry, so every player can see them. Use 'Explored {cws} only' to avoid spoilers.", cws=_(cws)), font=("Arial", 10),
                     wraplength=460, justify='left').pack(padx=20, pady=(8, 4))

        def do_export():
            try:
                grid_px = int(grid_var.get())
                distance = float(dist_var.get())
            except ValueError:
                messagebox.showerror(_('Foundry Export'), _('Grid size and distance must be numbers.'), parent=win)
                return
            if not 50 <= grid_px <= 400:
                messagebox.showerror(_('Foundry Export'), _('Grid size must be between 50 and 400 pixels.'), parent=win)
                return
            out_dir = filedialog.askdirectory(title=_('Choose a folder for the Foundry files'), parent=win)
            if not out_dir:
                return
            pins = {_('Explored {cws} only', cws=_(cws)): 'explored',
                    _('All settlements & POIs (GM)'): 'all'}.get(pins_var.get(),
                                                                                                'none')
            try:
                png, js, src, warning = foundry_export.export_scene(
                    self.map_data, self.profile, out_dir, name_var.get() or _('hex map'), grid_px=grid_px,
                    distance=distance, units=units_var.get() or 'mi', image_folder=folder_var.get(),
                    fog=fog_var.get(), labels=labels_var.get(), pins=pins, scene_name=name_var.get(),
                    **coords_get(),
                    layout='v11' if version_var.get() == 'v11' else 'v12')
            except Exception as e:
                messagebox.showerror(_('Foundry Export'), _('Export failed:\n{e}', e=e), parent=win)
                return
            win.destroy()
            folder = folder_var.get().strip().strip('/') or _('(your Data folder root)')
            msg = (_('Files written:\n  {value}\n  {basename}\n\nTo use them in Foundry:\n1. Put the image in your Foundry user data folder under Data/{folder}/ (or upload it there with the File Browser). The scene expects it at "{src}".\n2. Create a new scene, right-click it in the Scenes sidebar and choose Import Data, then pick the scene JSON file.\n3. The grid is set to {value2}, {grid_px} px, {distance:g} {value3} per {cw}.\n\nImport into a new scene rather than one you\'ve already used.', value=os.path.basename(png) if png else _('(no image)'), basename=os.path.basename(js), folder=folder, src=src, value2=_('Square') if cw == 'square' else _('Hexagonal Columns (Odd)'), grid_px=grid_px, distance=distance, value3=units_var.get(), cw=_(cw))
                   + ("" if cw == 'square' else _(' If the grid is still half a hex off vertically, export again with the other Foundry version setting.')))
            if warning:
                msg = warning + "\n\n" + msg
            messagebox.showinfo(_('Foundry Export'), msg)

        ctk.CTkButton(win, text=_('Export…'), font=("Arial", 14, "bold"), height=40, fg_color="green",
                      hover_color="dark green", command=do_export).pack(pady=15)

    def coords_option(self, win):
        """The 'bake cell coordinates on the image' row of an export dialog.

        Returns a function giving the export keyword arguments (coords, coords_format).
        The choices are remembered for the next export."""
        cws = self.cells_word(self.map_data.get('grid_type'))
        on_var = tk.BooleanVar(value=self.settings.get('export_coords', False))
        scope_labels = {'all': _('All {cws}', cws=_(cws)), 'explored': _('Explored {cws} only', cws=_(cws))}
        scope_var = tk.StringVar(value=scope_labels[self.settings.get('export_coords_scope', 'all')])
        fmt_by_label = {_(v): k for k, v in render.COORD_FORMATS.items()}
        fmt_var = tk.StringVar(value=_(render.COORD_FORMATS[self.settings.get('coord_format', 'qr')]))
        box = ctk.CTkFrame(win, fg_color='transparent')
        box.pack(anchor='w', padx=40, pady=4, fill='x')
        row1 = ctk.CTkFrame(box, fg_color='transparent')
        row1.pack(anchor='w', fill='x')
        seg_row = ctk.CTkFrame(box, fg_color='transparent')
        seg_row.pack(anchor='w', pady=(4, 0))
        row2 = ctk.CTkFrame(box, fg_color='transparent')
        row2.pack(anchor='w', pady=(4, 0))
        seg = ctk.CTkSegmentedButton(seg_row, values=list(scope_labels.values()), variable=scope_var)
        ctk.CTkLabel(row2, text=_('Coordinate style:'), font=("Arial", 11)).pack(side='left', padx=(28, 6))
        menu = ctk.CTkOptionMenu(row2, values=list(fmt_by_label), variable=fmt_var, width=230)
        menu.pack(side='left')

        def sync():
            state = 'normal' if on_var.get() else 'disabled'
            seg.configure(state=state)
            menu.configure(state=state)
        ctk.CTkCheckBox(row1, text=_('Bake cell coordinates on the image'), variable=on_var,
                        command=sync).pack(side='left')
        seg.pack(side='left', padx=(28, 0))
        sync()

        def get():
            scope = 'explored' if scope_var.get() == scope_labels['explored'] else 'all'
            fmt = fmt_by_label.get(fmt_var.get(), 'qr')
            self.settings['export_coords'] = bool(on_var.get())
            self.settings['export_coords_scope'] = scope
            self.settings['coord_format'] = fmt
            return {'coords': scope if on_var.get() else False, 'coords_format': fmt}
        return get

    # ------------------------------------------------------------- Roll20
    def open_roll20_dialog(self):
        if not self.map_data:
            return
        win = ctk.CTkToplevel(self.root)
        win.title(_('Export to Roll20'))
        win.geometry("560x720")
        win.transient(self.root)
        win.after(150, lambda: (win.grab_set(), win.focus_force()))
        cw, cws = self.cell_word(), self.cells_word(self.map_data.get('grid_type'))
        hexy = cw == 'hex'
        name_var = tk.StringVar(value=_('{map_title} {cw} map', map_title=self.map_title(), cw=_(cw)))
        px_var = tk.IntVar(value=100)
        engine_var = tk.StringVar(value=_('Jumpgate (current Roll20)'))
        format_var = tk.StringVar(value='PNG')
        dist_var = tk.StringVar(value='6')
        units_var = tk.StringVar(value='mi')
        places_var = tk.StringVar(value=_('All (GM list)'))
        fog_var = tk.BooleanVar(value=False)
        labels_var = tk.BooleanVar(value=True)

        ctk.CTkLabel(win, text=_('Export to Roll20'), font=("Arial", 18, "bold")).pack(pady=(15, 4))
        ctk.CTkLabel(win, text=_("Makes a Universal VTT file for Roll20's Upload Background: a new page with the map already sized to Roll20's grid."), font=("Arial", 11), wraplength=480).pack(
            pady=(0, 10))
        form = ctk.CTkFrame(win)
        form.pack(fill='x', padx=20)

        def row(label, widget_fn):
            f = ctk.CTkFrame(form, fg_color='transparent')
            f.pack(fill='x', pady=4, padx=10)
            ctk.CTkLabel(f, text=label, width=200, anchor='w', justify='left', wraplength=196).pack(side='left')
            w = widget_fn(f)
            w.pack(side='left', fill='x', expand=True)
            return w

        row(_('Page name:'), lambda f: ctk.CTkEntry(f, textvariable=name_var))
        if hexy:
            row(_('Roll20 grid engine:'), lambda f: ctk.CTkOptionMenu(
                f, values=[_('Jumpgate (current Roll20)'), _('Legacy')], variable=engine_var))
        px_label = ctk.CTkLabel(form, text='', font=("Arial", 10), anchor='w', justify='left', wraplength=460)

        def update_size(*_a):
            try:
                geo = roll20_export.page_geometry(self.map_data, px_var.get(),
                                                  'legacy' if engine_var.get() == _('Legacy') else 'jumpgate')
            except (tk.TclError, ValueError):
                return
            mp = geo['w'] * geo['h'] / 1e6
            px_label.configure(text=_('{value} px per {cw} → picture {w} × {h} px ({mp:.0f} megapixels), page {units_w} × {units_h} units', value=px_var.get(), cw=_(cw), w=geo['w'], h=geo['h'], mp=mp, units_w=geo['units_w'], units_h=geo['units_h'])
                               + (_('  ⚠ large') if max(geo['w'], geo['h']) > roll20_export.BIG_SIDE else ''))

        def px_row(f):
            fr = ctk.CTkFrame(f, fg_color='transparent')
            ctk.CTkSlider(fr, from_=50, to=200, number_of_steps=30, variable=px_var,
                          command=lambda v: (px_var.set(int(round(v / 5) * 5)), update_size())).pack(
                side='left', fill='x', expand=True)
            ctk.CTkLabel(fr, textvariable=px_var, width=36).pack(side='left')
            return fr
        row(_('Picture px per {cw}:', cw=_(cw)), px_row)
        px_label.pack(fill='x', padx=12, pady=(0, 4))
        engine_var.trace_add('write', update_size)
        update_size()
        row(_('Image format:'), lambda f: ctk.CTkOptionMenu(f, values=['PNG', _('JPEG (smaller)')], variable=format_var))
        row(_('Distance per {cw}:', cw=_(cw)), lambda f: ctk.CTkEntry(f, textvariable=dist_var, width=80))
        row(_('Distance units:'), lambda f: ctk.CTkEntry(f, textvariable=units_var, width=80))
        row(_('Places list:'), lambda f: ctk.CTkOptionMenu(
            f, values=[_('All (GM list)'), _('Explored {cws} only', cws=_(cws)), _('None')], variable=places_var))
        ctk.CTkCheckBox(win, text=_('Bake fog of war into the picture (player map)'), variable=fog_var).pack(
            anchor='w', padx=40, pady=(12, 4))
        ctk.CTkCheckBox(win, text=_('Show settlement names on the picture'), variable=labels_var).pack(
            anchor='w', padx=40, pady=4)
        coords_get = self.coords_option(win)
        ctk.CTkLabel(win, text=(_("Jumpgate is Roll20's current engine. Pick Legacy only for an older game that hasn't moved to Jumpgate: its hex grid is slightly irregular, and the picture is drawn to match it.") if hexy else
                                _('Square maps line up the same way on Jumpgate and legacy games.')),
                     font=("Arial", 10), wraplength=470, justify='left').pack(padx=20, pady=(8, 4))

        def do_export():
            try:
                distance = float(dist_var.get())
            except ValueError:
                messagebox.showerror(_('Roll20 Export'), _('Distance must be a number.'), parent=win)
                return
            out_dir = filedialog.askdirectory(title=_('Choose a folder for the Roll20 files'), parent=win)
            if not out_dir:
                return
            places = {_('All (GM list)'): 'all', _('None'): 'none'}.get(places_var.get(), 'explored')
            try:
                res = roll20_export.export(
                    self.map_data, self.profile, out_dir, name_var.get() or _('{cw} map', cw=_(cw)), px_per_cell=px_var.get(),
                    engine='legacy' if hexy and engine_var.get() == _('Legacy') else 'jumpgate',
                    image_format='jpg' if format_var.get() == _('JPEG (smaller)') else 'png',
                    fog=fog_var.get(), labels=labels_var.get(), distance=distance, **coords_get(),
                    units=units_var.get() or 'mi', places=places)
            except Exception as e:
                messagebox.showerror(_('Roll20 Export'), _('Export failed:\n{e}', e=e), parent=win)
                return
            win.destroy()
            geo = res['geometry']
            steps = [_('1. In Roll20 open the Page Menu, choose Upload Background and pick the .uvtt file.')]
            if hexy and geo['cell_width'] != 1:
                steps.append(_('2. Page Settings > Grid: type Hex (H), and multiply the cell width by {cell_width:.10f} (if it is 1, enter {cell_width:.10f}).', cell_width=geo['cell_width']))
            elif hexy:
                steps.append(_('2. Page Settings > Grid: set the type to Hex (H). Leave the cell width as it is.'))
            steps.append(_('{value}. Set the page scale to {distance:g} {value2} per cell.', value=len(steps) + 1, distance=distance, value2=units_var.get() or 'mi'))
            msg = (_('Files written:\n  ') + "\n  ".join(os.path.basename(p) for p in res['paths'])
                   + _('\n\nUpload size {uvtt_mb:.1f} MB (Roll20 allows 20 MB on Free, 50 MB on Plus, 100 MB on Pro).\n\n', uvtt_mb=res['uvtt_mb']) + "\n".join(steps)
                   + _('\n\nThe .txt file has these steps, the settings for uploading the picture by hand, and where each settlement and place is on the page.'))
            if res['warnings']:
                msg = "\n".join(res['warnings']) + "\n\n" + msg
            messagebox.showinfo(_('Roll20 Export'), msg)

        ctk.CTkButton(win, text=_('Export…'), font=("Arial", 14, "bold"), height=40, fg_color="#9d174d",
                      hover_color="#831843", command=do_export).pack(pady=15)


def main():
    root = ctk.CTk()
    HexMapApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()

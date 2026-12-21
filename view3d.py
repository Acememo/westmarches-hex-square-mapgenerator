"""
Tilted perspective (3D) view of the map.

Each hex or square is drawn as a column whose top sits at the hex's height (sea level
for open sea, the water surface for lakes). The view can be rotated a full
360 degrees and tilted from a low angle up to straight down, with height
exaggeration, zoom and pan. Scene3D builds plain drawing operations (the same
format as render.py), so the window can draw them on a Tk canvas and also
save them to a PNG with Pillow.
"""

import math
import tkinter as tk
from tkinter import filedialog, messagebox

import render
from i18n import N_, _
from map_generation import SQRT3, grid_geometry

METRES_PER_UNIT = 1500.0   # at x1 exaggeration, 1500 m of height = one hex radius
WALL_EARTH = '#3b2f24'
SEA_WALL = '#10264f'


class Scene3D:
    """Pre-computed 3D geometry for one map; builds ops for a given camera."""

    def __init__(self, map_data, profile):
        self.map_data = map_data
        self.profile = profile
        self.refresh()

    def refresh(self):
        md = self.map_data
        W, H = md['width'], md['height']
        grid = md['grid']
        self.G = G = grid_geometry(md)
        x0, y0, x1, y1 = G.bounds(W, H, 1)
        self.cx = (x0 + x1) / 2
        self.cy = (y0 + y1) / 2
        self.radius = max(1.0, math.hypot(x1 - x0 - 2, y1 - y0 - SQRT3) / 2 + 1)
        land = [c.get('elevation') for row in grid for c in row
                if c and c.get('elevation') is not None and c.get('terrain') not in ('OCEAN', 'VOID')]
        self.max_elev = max(land) if land else 0.0
        self.min_elev = min(land) if land else 0.0
        self.cells = []
        for r in range(H):
            for q in range(W):
                c = grid[r][q]
                if not c or c.get('terrain') == 'VOID':
                    continue
                x, y = G.center(q, r, 1)
                self.cells.append((q, r, x - self.cx, y - self.cy))

    def default_exaggeration(self):
        relief = max(50.0, self.max_elev - min(0.0, self.min_elev))
        # aim for the tallest relief to stand about a sixth of the map's radius high
        target = max(3.0, self.radius / 6.0)
        return max(0.3, min(8.0, round(target * METRES_PER_UNIT / relief, 1)))

    def _top(self, cell, visible):
        if not visible:
            return 0.0
        e = cell.get('elevation')
        if e is None or cell.get('terrain') == 'OCEAN':
            return 0.0
        return max(0.0, e)

    def build_ops(self, width, height, rot=30.0, tilt=45.0, exag=1.0, zoom=1.0, pan=(0, 0), opts=None):
        o = {'fog': None, 'color': 'terrain', 'rivers': True, 'markers': True, 'pois': False,
             'labels': False, 'grid': True, 'perspective': True, 'walls': True, 'selected': None,
             'shading': True}
        o.update(opts or {})
        md, profile = self.map_data, self.profile
        grid = md['grid']
        W, H = md['width'], md['height']
        fog = md.get('fog_of_war_enabled', True) if o['fog'] is None else o['fog']
        kz = exag / METRES_PER_UNIT

        a, t = math.radians(rot), math.radians(tilt)
        ca, sa, ct, st = math.cos(a), math.sin(a), math.cos(t), math.sin(t)
        # fit the model: full width at any rotation, height depends on the tilt
        zmax = max(0.5, self.max_elev * kz)
        scale = min(width / (2.05 * self.radius),
                    height / (2.0 * self.radius * st + zmax * ct + 1.0) * 0.95) * zoom
        ox, oy = width / 2 + pan[0], height / 2 + pan[1]
        D = 3.2 * self.radius + 8.0
        persp = o['perspective']

        def proj(x, y, z):
            xr = x * ca - y * sa
            yr = x * sa + y * ca
            vy = yr * st - z * ct
            vz = yr * ct + z * st
            f = D / (D - vz) if persp else 1.0
            return ox + scale * xr * f, oy + scale * vy * f

        tops = {}
        vis = {}
        for q, r, x, y in self.cells:
            cell = grid[r][q]
            v = render.is_visible(md, cell, fog)
            vis[(q, r)] = v
            tops[(q, r)] = self._top(cell, v) * kz
        base = min(0.0, min(tops.values()) if tops else 0.0) - 0.45

        # Far cells first (painter's algorithm on the rotated ground plane)
        order = sorted(self.cells, key=lambda c: c[2] * sa + c[3] * ca)
        G = self.G
        n_sides = G.SIDES
        corners_unit = G.unit_corners()
        ops = []
        river_color = profile.get('water', {}).get('river_color') or '#60a5fa'
        show_walls = o['walls'] and ct > 0.02
        sel = o['selected']

        for q, r, x, y in order:
            cell = grid[r][q]
            v = vis[(q, r)]
            z = tops[(q, r)]
            tid = cell.get('terrain')
            if not v:
                fill = render.FOG_COLOR
            elif o['color'] == 'height' and cell.get('elevation') is not None:
                fill = render.height_color(cell['elevation'], tid)
            else:
                fill = render.cell_fill(profile, cell)
                if tid == 'OCEAN' and cell.get('elevation') is not None:
                    fill = render.blend(fill, '#081436', min(0.5, -cell['elevation'] / 3200))
                elif o['shading'] and tid not in ('LAKE', 'OCEAN'):
                    s = render._shade(md, q, r, 1)
                    fill = render.blend(fill, '#ffffff' if s > 0 else '#000000', abs(s) * 0.8)
            corners = [(x + cx, y + cy) for cx, cy in corners_unit]

            if show_walls:
                nbr_at = {}
                for nq, nr in G.edge_neighbors(q, r):
                    nx, ny = G.center(nq, nr, 1)
                    nbr_at[G.edge_index(nx - self.cx - x, ny - self.cy - y)] = (nq, nr)
                for i in range(n_sides):
                    nang = G.edge_normal(i)
                    nx, ny = math.cos(nang), math.sin(nang)
                    nyr = nx * sa + ny * ca
                    if nyr <= 0.001:
                        continue   # faces away from the camera
                    nq, nr = nbr_at[i]
                    bottom = tops.get((nq, nr), base) if (0 <= nq < W and 0 <= nr < H) else base
                    if bottom >= z - 1e-6:
                        continue
                    (x1, y1), (x2, y2) = corners[i], corners[(i + 1) % n_sides]
                    nxr = nx * ca - ny * sa
                    light = 0.62 + 0.28 * (-nxr) - 0.1 * nyr
                    if tid == 'OCEAN' or (tid == 'LAKE' and bottom <= 0):
                        wall = SEA_WALL if tid == 'OCEAN' else render.blend(fill, SEA_WALL, 0.5)
                    else:
                        wall = render.blend(fill, WALL_EARTH, 0.4)
                    wall = render.blend(wall, '#000000', max(0.0, min(0.75, 1 - light)))
                    pts = [proj(x1, y1, z), proj(x2, y2, z), proj(x2, y2, bottom), proj(x1, y1, bottom)]
                    ops.append({'t': 'poly', 'pts': pts, 'fill': wall,
                                'outline': render.blend(wall, '#000000', 0.3) if o['grid'] else '',
                                'width': 1 if o['grid'] else 0})

            top_pts = [proj(px, py, z) for px, py in corners]
            outline = ''
            width = 0
            if sel == (q, r):
                outline, width = render.SELECT_COLOR, 3
            elif o['grid']:
                outline, width = render.blend(fill, '#000000', 0.35), 1
            ops.append({'t': 'poly', 'pts': top_pts, 'fill': fill, 'outline': outline, 'width': width,
                        'tag': f'h_{q}_{r}'})

            if not v:
                continue
            ctr = proj(x, y, z + 0.005)
            rv = cell.get('river')
            if rv and o['rivers']:
                w = max(1.2, scale * 0.05 * rv.get('strength', 1))
                to = rv.get('to')
                out = None
                if to:
                    tx, ty = G.center(to[0], to[1], 1)
                    out = proj((tx - self.cx + x) / 2, (ty - self.cy + y) / 2, z + 0.005)
                srcs = rv.get('from') or []
                if out and not srcs:
                    ops.append({'t': 'line', 'pts': [ctr, out], 'color': river_color, 'width': w * 0.8,
                                'smooth': False})
                for d in srcs:
                    dx, dy = G.center(d[0], d[1], 1)
                    inp = proj((dx - self.cx + x) / 2, (dy - self.cy + y) / 2, z + 0.005)
                    ops.append({'t': 'line', 'pts': [inp, ctr] + ([out] if out else []), 'color': river_color,
                                'width': w, 'smooth': bool(out)})
            if o['markers'] and (cell.get('settlement') or (cell.get('poi') and o['pois'])
                                 or (cell.get('poi') and any(i.get('kind') == 'landmark'
                                                             for i in cell['poi'].get('items', [])))):
                mx, my = proj(x, y, z + 0.25)
                px = max(9, int(scale * 0.7))
                if cell.get('settlement'):
                    s = cell['settlement']
                    ops.append({'t': 'text', 'x': mx, 'y': my, 'text': render.settlement_symbol(s), 'px': px,
                                'color': '#fde68a' if s.get('capital') else '#ffffff', 'shadow': '#111827',
                                'font': 'symbol'})
                    if o['labels']:
                        ops.append({'t': 'text', 'x': mx, 'y': my - px * 0.85, 'text': s.get('name', ''),
                                    'px': max(8, int(px * 0.5)), 'color': '#ffffff', 'shadow': '#111827',
                                    'font': 'label', 'bold': True})
                else:
                    p = cell['poi']
                    lm = any(i.get('kind') == 'landmark' for i in p.get('items', []))
                    ops.append({'t': 'text', 'x': mx, 'y': my, 'text': p.get('symbol') or '★',
                                'px': int(px * 0.8), 'color': '#fde68a' if lm else '#ffffff', 'shadow': '#111827',
                                'font': 'symbol'})
        return ops


class Terrain3DWindow:
    """A window that shows the current map as a rotatable, tiltable 3D model."""

    PRESETS = [(N_('Top-down'), 0, 90), (N_('Isometric'), 45, 35), (N_('Low angle'), 20, 18), (N_('From the south'), 0, 40)]

    def __init__(self, app):
        import customtkinter as ctk
        self.ctk = ctk
        self.app = app
        self.scene = Scene3D(app.map_data, app.profile)
        self.rot = tk.DoubleVar(value=30)
        self.tilt = tk.DoubleVar(value=42)
        self.exag = tk.DoubleVar(value=self.scene.default_exaggeration())
        self.zoom = 1.0
        self.pan = [0.0, 0.0]
        self.color_mode = tk.StringVar(value=_('Terrain'))
        self.opt = {k: tk.BooleanVar(value=v) for k, v in (
            ('rivers', True), ('markers', True), ('pois', False), ('labels', False), ('grid', True),
            ('perspective', True), ('fog', bool(app.map_data.get('fog_of_war_enabled', True))))}
        self.spinning = False
        self._pending = None
        self._fast = False
        self._drag = None

        win = self.win = ctk.CTkToplevel(app.root)
        win.title(_('3D View - {map_title}', map_title=app.map_title()))
        win.geometry("1180x800")
        win.protocol("WM_DELETE_WINDOW", self.close)

        panel = ctk.CTkScrollableFrame(win, width=250)
        panel.pack(side='left', fill='y', padx=(8, 4), pady=8)
        ctk.CTkLabel(panel, text=_('3D View'), font=("Arial", 18, "bold")).pack(pady=(4, 8))

        self.labels = {}
        self._slider(panel, _('Rotation'), self.rot, 0, 360, 360, lambda v: f"{v:.0f}°")
        self._slider(panel, _('Tilt'), self.tilt, 10, 90, 80, lambda v: f"{v:.0f}°")
        self._slider(panel, _('Height exaggeration'), self.exag, 0.2, 8, 78, lambda v: f"×{v:.1f}")

        ctk.CTkLabel(panel, text=_('Views'), font=("Arial", 12, "bold")).pack(anchor='w', padx=6, pady=(10, 2))
        grid_f = ctk.CTkFrame(panel, fg_color='transparent')
        grid_f.pack(fill='x', padx=4)
        for i, (name, rr, tt) in enumerate(self.PRESETS):
            ctk.CTkButton(grid_f, text=_(name), width=112, height=28,
                          command=lambda rr=rr, tt=tt: self.set_view(rr, tt)).grid(row=i // 2, column=i % 2,
                                                                                  padx=2, pady=2)
        rowb = ctk.CTkFrame(panel, fg_color='transparent')
        rowb.pack(fill='x', padx=4, pady=(4, 0))
        ctk.CTkButton(rowb, text="⟲ 45°", width=72, command=lambda: self.nudge(-45, 0)).pack(side='left', padx=2)
        ctk.CTkButton(rowb, text="45° ⟳", width=72, command=lambda: self.nudge(45, 0)).pack(side='left', padx=2)
        self.spin_btn = ctk.CTkButton(rowb, text=_('▶ Spin'), width=80, fg_color="#0e7490", hover_color="#155e75",
                                      command=self.toggle_spin)
        self.spin_btn.pack(side='left', padx=2)
        ctk.CTkButton(panel, text=_('Reset view'), command=self.reset_view, fg_color="#6b7280",
                      hover_color="#4b5563").pack(fill='x', padx=6, pady=6)

        ctk.CTkLabel(panel, text=_('Colour'), font=("Arial", 12, "bold")).pack(anchor='w', padx=6, pady=(8, 2))
        ctk.CTkSegmentedButton(panel, values=[_('Terrain'), _('Height')], variable=self.color_mode,
                               command=lambda _v: self.request()).pack(fill='x', padx=6)

        ctk.CTkLabel(panel, text=_('Show'), font=("Arial", 12, "bold")).pack(anchor='w', padx=6, pady=(10, 2))
        cell = self.app.cell_word() if hasattr(self.app, 'cell_word') else 'hex'
        for key, text in (('rivers', _('Rivers')), ('markers', _('Settlements & landmarks')), ('pois', _('All POIs')),
                          ('labels', _('Settlement names')), ('grid', _('{title} outlines', title=_(cell.title()))),
                          ('perspective', _('Perspective')), ('fog', _('Respect fog of war'))):
            ctk.CTkCheckBox(panel, text=text, variable=self.opt[key], command=self.request).pack(
                anchor='w', padx=10, pady=3)

        ctk.CTkButton(panel, text=_('📷 Save Image'), fg_color="green", hover_color="dark green",
                      command=self.save_image).pack(fill='x', padx=6, pady=(12, 4))
        ctk.CTkLabel(panel, text=_('Drag: rotate & tilt\nRight-drag: pan\nWheel: zoom\nClick a {cell}: select it\nArrow keys: rotate / tilt', cell=_(cell)),
                     font=("Arial", 10), justify='left').pack(anchor='w', padx=8, pady=(8, 4))

        self.canvas = tk.Canvas(win, bg='#111827', highlightthickness=0)
        self.canvas.pack(side='left', fill='both', expand=True, padx=(4, 8), pady=8)
        c = self.canvas
        c.bind('<Configure>', lambda e: self.request())
        c.bind('<ButtonPress-1>', self.on_press)
        c.bind('<B1-Motion>', self.on_drag)
        c.bind('<ButtonRelease-1>', self.on_release)
        for b in ('<ButtonPress-3>', '<ButtonPress-2>'):
            c.bind(b, self.on_pan_press)
        for b in ('<B3-Motion>', '<B2-Motion>'):
            c.bind(b, self.on_pan_drag)
        for b in ('<ButtonRelease-3>', '<ButtonRelease-2>'):
            c.bind(b, lambda e: self.end_fast())
        c.bind('<MouseWheel>', lambda e: self.zoom_by(1.1 if e.delta > 0 else 1 / 1.1))
        c.bind('<Button-4>', lambda e: self.zoom_by(1.1))
        c.bind('<Button-5>', lambda e: self.zoom_by(1 / 1.1))
        win.bind('<Left>', lambda e: self.nudge(-5, 0))
        win.bind('<Right>', lambda e: self.nudge(5, 0))
        win.bind('<Up>', lambda e: self.nudge(0, 3))
        win.bind('<Down>', lambda e: self.nudge(0, -3))
        win.bind('<plus>', lambda e: self.zoom_by(1.1))
        win.bind('<minus>', lambda e: self.zoom_by(1 / 1.1))
        win.after(120, win.focus_force)
        self.request()

    def retarget(self, reset_exaggeration=True):
        """Show the app's current map (after Regenerate or a water edit) keeping the camera."""
        self.scene = Scene3D(self.app.map_data, self.app.profile)
        if reset_exaggeration:
            self.exag.set(self.scene.default_exaggeration())
        self.update_labels()
        self.win.title(_('3D View - {map_title}', map_title=self.app.map_title()))
        self.request()

    # ------------------------------------------------------------ controls
    def _slider(self, parent, title, var, lo, hi, steps, fmt):
        ctk = self.ctk
        head = ctk.CTkFrame(parent, fg_color='transparent')
        head.pack(fill='x', padx=6, pady=(8, 0))
        ctk.CTkLabel(head, text=title, font=("Arial", 12, "bold")).pack(side='left')
        lab = ctk.CTkLabel(head, text=fmt(var.get()), font=("Arial", 12))
        lab.pack(side='right')
        self.labels[title] = (lab, fmt, var)

        def moved(_v):
            lab.configure(text=fmt(var.get()))
            self._fast = True
            self.request()
            self.schedule_full()

        ctk.CTkSlider(parent, from_=lo, to=hi, number_of_steps=steps, variable=var, command=moved).pack(
            fill='x', padx=6, pady=(2, 0))

    def update_labels(self):
        for lab, fmt, var in self.labels.values():
            lab.configure(text=fmt(var.get()))

    def set_view(self, rot, tilt):
        self.rot.set(rot % 360)
        self.tilt.set(max(10, min(90, tilt)))
        self.update_labels()
        self.request()

    def nudge(self, drot, dtilt):
        self.set_view(self.rot.get() + drot, self.tilt.get() + dtilt)

    def reset_view(self):
        self.zoom = 1.0
        self.pan = [0.0, 0.0]
        self.exag.set(self.scene.default_exaggeration())
        self.set_view(30, 42)

    def zoom_by(self, f):
        self.zoom = max(0.3, min(8.0, self.zoom * f))
        self._fast = True
        self.request()
        self.schedule_full()

    def toggle_spin(self):
        self.spinning = not self.spinning
        self.spin_btn.configure(text=_('■ Stop') if self.spinning else _('▶ Spin'))
        if self.spinning:
            self._spin()
        else:
            self.end_fast()

    def _spin(self):
        if not self.spinning or not self.win.winfo_exists():
            return
        self._fast = True
        self.rot.set((self.rot.get() + 1.5) % 360)
        self.update_labels()
        self.render()
        self.win.after(40, self._spin)

    # --------------------------------------------------------------- mouse
    def on_press(self, e):
        self._drag = (e.x, e.y, self.rot.get(), self.tilt.get(), False)

    def on_drag(self, e):
        if not self._drag:
            return
        x0, y0, r0, t0, moved = self._drag
        if not moved and abs(e.x - x0) + abs(e.y - y0) < 4:
            return
        self._drag = (x0, y0, r0, t0, True)
        self._fast = True
        self.rot.set((r0 - (e.x - x0) * 0.4) % 360)
        self.tilt.set(max(10, min(90, t0 + (e.y - y0) * 0.3)))
        self.update_labels()
        self.request()

    def on_release(self, e):
        if self._drag and not self._drag[4]:
            self.select_at(e.x, e.y)
        self._drag = None
        self.end_fast()

    def on_pan_press(self, e):
        self._pan_start = (e.x, e.y, self.pan[0], self.pan[1])

    def on_pan_drag(self, e):
        x0, y0, p0, p1 = self._pan_start
        self.pan = [p0 + e.x - x0, p1 + e.y - y0]
        self._fast = True
        self.request()

    def select_at(self, x, y):
        for item in reversed(self.canvas.find_overlapping(x - 1, y - 1, x + 1, y + 1)):
            for tag in self.canvas.gettags(item):
                if tag.startswith('h_'):
                    _, q, r = tag.split('_')
                    q, r = int(q), int(r)
                    self.app.selected_hex = (q, r)
                    try:
                        self.app.update_info_panel(q, r, self.app.map_data['grid'][r][q])
                        self.app.draw_selection()
                    except (tk.TclError, AttributeError):
                        pass
                    self.request()
                    return

    # ------------------------------------------------------------- drawing
    def end_fast(self):
        self._fast = False
        self.request()

    def schedule_full(self):
        if getattr(self, '_full_job', None):
            self.win.after_cancel(self._full_job)
        self._full_job = self.win.after(250, self.end_fast)

    def request(self):
        if self._pending is None and self.win.winfo_exists():
            self._pending = self.win.after_idle(self.render)

    def current_opts(self):
        o = {k: v.get() for k, v in self.opt.items()}
        o['color'] = 'height' if self.color_mode.get() == _('Height') else 'terrain'
        o['selected'] = self.app.selected_hex
        big = len(self.scene.cells) > 900
        if self._fast and big:
            o['walls'] = False
            o['markers'] = False
            o['grid'] = False
        return o

    def render(self):
        self._pending = None
        if not self.win.winfo_exists():
            return
        c = self.canvas
        w, h = max(100, c.winfo_width()), max(100, c.winfo_height())
        ops = self.scene.build_ops(w, h, self.rot.get(), self.tilt.get(), self.exag.get(), self.zoom,
                                   self.pan, self.current_opts())
        c.delete('all')
        draw_ops_canvas(c, ops, self.app_fonts())

    def app_fonts(self):
        import hex_map_generator as hm
        return hm.SYMBOL_FONT, hm.LABEL_FONT

    def save_image(self):
        try:
            from PIL import Image
        except ImportError:
            messagebox.showerror(_('Save Image'), _('Pillow is needed to save images: pip install pillow'), parent=self.win)
            return
        import foundry_export
        path = filedialog.asksaveasfilename(parent=self.win, defaultextension='.png',
                                            filetypes=[(_('PNG image'), '*.png')], initialfile='hex-map-3d.png')
        if not path:
            return
        w, h = max(800, self.canvas.winfo_width()), max(600, self.canvas.winfo_height())
        ss = 2
        opts = self.current_opts()
        opts.update({'walls': True, 'markers': self.opt['markers'].get(), 'grid': self.opt['grid'].get()})
        ops = self.scene.build_ops(w * ss, h * ss, self.rot.get(), self.tilt.get(), self.exag.get(), self.zoom,
                                   (self.pan[0] * ss, self.pan[1] * ss), opts)
        img = Image.new('RGB', (w * ss, h * ss), '#111827')
        foundry_export.paint_ops(img, ops, ss)
        img.resize((w, h), Image.LANCZOS).save(path)
        messagebox.showinfo(_('Save Image'), _('3D view saved.'), parent=self.win)

    def close(self):
        self.spinning = False
        if getattr(self.app, 'view3d', None) is self:
            self.app.view3d = None
        self.win.destroy()


def draw_ops_canvas(canvas, ops, fonts):
    symbol_font, label_font = fonts
    for op in ops:
        if op['t'] == 'poly':
            pts = [v for p in op['pts'] for v in p]
            kw = {'tags': op['tag']} if op.get('tag') else {}
            canvas.create_polygon(pts, fill=op['fill'], outline=op['outline'] or '', width=op['width'], **kw)
        elif op['t'] == 'line':
            pts = [v for p in op['pts'] for v in p]
            canvas.create_line(pts, fill=op['color'], width=op['width'], smooth=op.get('smooth', False),
                               capstyle='round', joinstyle='round')
        elif op['t'] == 'text':
            family = symbol_font if op.get('font') == 'symbol' else label_font
            size = -max(6, int(op['px']))
            font = (family, size, 'bold') if op.get('bold') else (family, size)
            if op.get('shadow'):
                d = max(1, int(op['px'] * 0.06))
                canvas.create_text(op['x'] + d, op['y'] + d, text=op['text'], font=font, fill=op['shadow'])
            canvas.create_text(op['x'], op['y'], text=op['text'], font=font, fill=op['color'])

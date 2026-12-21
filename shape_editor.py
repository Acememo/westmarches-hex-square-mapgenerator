"""
Map shape from an image.

Load any map picture (an island, a desert, a kingdom), let the app find the
area you click on, touch it up freehand, then divide it into hexes at the
scale you choose. The result is a mask of hexes that the generator fills with
terrain; hexes outside the shape become open sea or are left out of the map.

ShapeModel holds the image processing (Pillow only, no Tk) so it can be
tested on its own; ShapeEditorWindow is the CustomTkinter window around it.
"""

import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from i18n import _
from map_generation import grid_geometry

SQRT3 = math.sqrt(3)
WORK_SIDE = 720          # the image is processed at this size (longest side)
MAX_HEXES_SIDE = 100     # largest map the editor will produce in either direction


class ShapeModel:
    """The selection mask over a working copy of the picture."""

    def __init__(self, image, source=''):
        self.source = source
        self.src_size = image.size
        img = image.convert('RGB')
        scale = min(1.0, WORK_SIDE / max(img.size))
        self.scale = scale
        self.work = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                               Image.LANCZOS) if scale < 1 else img.copy()
        # a lightly blurred copy for colour matching, so map texture (trees, dots) matters less
        self.soft = self.work.filter(ImageFilter.MedianFilter(5))
        self.mask = Image.new('L', self.work.size, 0)
        self.undo_stack = []

    @classmethod
    def open(cls, path):
        return cls(Image.open(path), os.path.basename(path))

    # ------------------------------------------------------------- helpers
    def push_undo(self):
        self.undo_stack.append(self.mask.copy())
        del self.undo_stack[:-40]

    def undo(self):
        if self.undo_stack:
            self.mask = self.undo_stack.pop()
            return True
        return False

    def _combine(self, sel, action):
        if action == 'replace':
            self.mask = sel
        elif action == 'add':
            self.mask = ImageChops.lighter(self.mask, sel)
        else:
            self.mask = ImageChops.subtract(self.mask, sel)

    @staticmethod
    def _component(binary, x, y):
        """The connected region of a 0/255 mask that contains (x, y)."""
        if binary.getpixel((x, y)) == 0:
            return Image.new('L', binary.size, 0)
        work = binary.copy()
        ImageDraw.floodfill(work, (x, y), 128)
        return work.point(lambda v: 255 if v == 128 else 0)

    def water_mask(self):
        """Pixels that look like water: blue/teal hues with some saturation."""
        h, s, v = self.soft.convert('HSV').split()
        hue = h.point(lambda t: 255 if 118 <= t <= 190 else 0)      # ~165-270 degrees
        sat = s.point(lambda t: 255 if t >= 34 else 0)
        val = v.point(lambda t: 255 if t >= 45 else 0)
        return ImageChops.multiply(ImageChops.multiply(hue, sat), val)

    # ----------------------------------------------------------- selection
    def select(self, x, y, method='colour', tolerance=45, contiguous=True, action='replace', skip_border=True):
        """Select from a click at work-image pixel (x, y).

        skip_border leaves out a thin strip around the picture edge, where map frames,
        margins and compass roses would otherwise join unrelated areas together."""
        x = max(0, min(self.work.width - 1, int(x)))
        y = max(0, min(self.work.height - 1, int(y)))
        if method == 'land':
            binary = ImageChops.invert(self.water_mask())
        elif method == 'water':
            binary = self.water_mask()
        else:
            seed = self.soft.getpixel((x, y))
            diff = ImageChops.difference(self.soft, Image.new('RGB', self.soft.size, seed))
            r, g, b = diff.split()
            total = ImageChops.add(ImageChops.add(r, g), b)          # clipped at 255
            binary = total.point(lambda t: 255 if t <= tolerance else 0)
        # clean single-pixel speckle so a contiguous fill does not leak or stall
        binary = binary.filter(ImageFilter.MedianFilter(3))
        if skip_border:
            w, h = binary.size
            m = max(2, int(round(min(w, h) * 0.02)))
            ImageDraw.Draw(binary).rectangle([0, 0, w - 1, h - 1], outline=0, width=m)
        sel = self._component(binary, x, y) if contiguous else binary
        self.push_undo()
        self._combine(sel, action)

    def select_all(self):
        self.push_undo()
        self.mask = Image.new('L', self.work.size, 255)

    def clear(self):
        self.push_undo()
        self.mask = Image.new('L', self.work.size, 0)

    def invert(self):
        self.push_undo()
        self.mask = ImageChops.invert(self.mask)

    def fill_holes(self):
        """Fill gaps fully enclosed by the selection (labels, dots, lakes, peaks)."""
        self.push_undo()
        w, h = self.mask.size
        pad = Image.new('L', (w + 2, h + 2), 0)
        pad.paste(self.mask.point(lambda v: 255 if v >= 128 else 0), (1, 1))
        ImageDraw.floodfill(pad, (0, 0), 64)
        outside = pad.crop((1, 1, w + 1, h + 1)).point(lambda v: 255 if v == 64 else 0)
        self.mask = ImageChops.invert(outside)

    def smooth(self, size=7):
        self.push_undo()
        self.mask = self.mask.filter(ImageFilter.GaussianBlur(size / 3)).point(lambda v: 255 if v >= 128 else 0)

    def grow(self, size=5):
        self.push_undo()
        self.mask = self.mask.filter(ImageFilter.MaxFilter(size))

    def shrink(self, size=5):
        self.push_undo()
        self.mask = self.mask.filter(ImageFilter.MinFilter(size))

    def brush(self, points, radius, add=True):
        d = ImageDraw.Draw(self.mask)
        fill = 255 if add else 0
        prev = None
        for x, y in points:
            d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=fill)
            if prev:
                d.line([prev, (x, y)], fill=fill, width=int(radius * 2))
            prev = (x, y)

    def lasso(self, points, add=True):
        if len(points) < 3:
            return
        self.push_undo()
        ImageDraw.Draw(self.mask).polygon(points, fill=255 if add else 0)

    def has_selection(self):
        return self.mask.getbbox() is not None

    # --------------------------------------------------------------- hexes
    def hex_size_for(self, scale_mode='across', hexes_across=30, image_miles=None, miles_per_hex=6.0,
                     grid_type='hex'):
        """Cell `size` in work pixels for the chosen scale (hex radius; a square is sqrt(3)*size wide)."""
        box = self.mask.getbbox()
        if not box:
            return None
        if scale_mode == 'miles' and image_miles and miles_per_hex:
            miles_per_src_px = float(image_miles) / self.src_size[0]
            miles_per_work_px = miles_per_src_px / self.scale
            across_px = float(miles_per_hex) / miles_per_work_px      # flat-to-flat distance
            return across_px / SQRT3
        w = box[2] - box[0]
        n = max(2, int(hexes_across))
        if grid_type == 'square':
            return w / n / SQRT3
        return w / (1.5 * n + 0.5)

    def hexes(self, size, coverage=0.5, grid_type='hex'):
        """Divide the selection into flat-topped hexes (odd columns shifted down) or squares.

        Returns dict(width, height, rows, count, cells=[(q, r, cx, cy)], size, origin)."""
        box = self.mask.getbbox()
        if not box or not size or size <= 0:
            return None
        if grid_type == 'square':
            return self._squares(box, size, coverage)
        x0, y0, x1, y1 = box
        h = SQRT3 * size
        cols = int(math.ceil((x1 - x0 - 0.5 * size) / (1.5 * size))) + 1
        rows_n = int(math.ceil((y1 - y0) / h)) + 1
        if cols > MAX_HEXES_SIDE * 2 or rows_n > MAX_HEXES_SIDE * 2:
            return {'too_big': True, 'width': cols, 'height': rows_n}
        px = self.mask.load()
        mw, mh = self.mask.size
        samples = [(0, 0)] + [(0.62 * math.cos(a), 0.62 * math.sin(a))
                              for a in [k * math.pi / 3 for k in range(6)]] + \
                  [(0.3 * math.cos(a + 0.5), 0.3 * math.sin(a + 0.5)) for a in [k * math.pi / 3 for k in range(6)]]
        ox, oy = x0 + size, y0 + h / 2
        on = set()
        for q in range(cols):
            for r in range(rows_n):
                cx = ox + 1.5 * size * q
                cy = oy + h * (r + 0.5 * (q & 1)) - h / 2
                hit = 0
                for sx, sy in samples:
                    xx, yy = int(cx + sx * size), int(cy + sy * size)
                    if 0 <= xx < mw and 0 <= yy < mh and px[xx, yy] >= 128:
                        hit += 1
                if hit / len(samples) >= coverage:
                    on.add((q, r))
        if not on:
            return None
        # trim empty borders; leading columns only in pairs to keep the odd-column offset
        qmin = min(q for q, _v in on)
        qmin -= qmin % 2
        rmin = min(r for _k, r in on)
        qmax = max(q for q, _v in on)
        rmax = max(r for _k, r in on)
        width, height = qmax - qmin + 1, rmax - rmin + 1
        rows = [''.join('1' if (q + qmin, r + rmin) in on else '0' for q in range(width)) for r in range(height)]
        cells = []
        for (q, r) in on:
            cells.append((q - qmin, r - rmin, ox + 1.5 * size * q, oy + h * (r + 0.5 * (q & 1)) - h / 2))
        return {'width': width, 'height': height, 'rows': rows, 'count': len(on), 'cells': cells,
                'size': size, 'too_big': width > MAX_HEXES_SIDE or height > MAX_HEXES_SIDE}

    def _squares(self, box, size, coverage):
        x0, y0, x1, y1 = box
        side = SQRT3 * size
        cols = int(math.ceil((x1 - x0) / side))
        rows_n = int(math.ceil((y1 - y0) / side))
        if cols > MAX_HEXES_SIDE * 2 or rows_n > MAX_HEXES_SIDE * 2:
            return {'too_big': True, 'width': cols, 'height': rows_n}
        px = self.mask.load()
        mw, mh = self.mask.size
        offs = (-0.375, -0.125, 0.125, 0.375)
        samples = [(a, b) for a in offs for b in offs]
        ox, oy = x0 + side / 2, y0 + side / 2
        on = set()
        for q in range(cols):
            for r in range(rows_n):
                cx, cy = ox + side * q, oy + side * r
                hit = 0
                for sx, sy in samples:
                    xx, yy = int(cx + sx * side), int(cy + sy * side)
                    if 0 <= xx < mw and 0 <= yy < mh and px[xx, yy] >= 128:
                        hit += 1
                if hit / len(samples) >= coverage:
                    on.add((q, r))
        if not on:
            return None
        qmin = min(q for q, _v in on)
        rmin = min(r for _k, r in on)
        width = max(q for q, _v in on) - qmin + 1
        height = max(r for _k, r in on) - rmin + 1
        rows = [''.join('1' if (q + qmin, r + rmin) in on else '0' for q in range(width)) for r in range(height)]
        cells = [(q - qmin, r - rmin, ox + side * q, oy + side * r) for (q, r) in on]
        return {'width': width, 'height': height, 'rows': rows, 'count': len(on), 'cells': cells,
                'size': size, 'too_big': width > MAX_HEXES_SIDE or height > MAX_HEXES_SIDE}

    def divide(self, state, grid_type='hex'):
        """Re-run the division with the scale settings saved in a ShapeEditorWindow state."""
        def num(v):
            try:
                v = float(str(v).strip())
                return v if v > 0 else None
            except (TypeError, ValueError):
                return None
        size = self.hex_size_for(state.get('scale_mode', 'across'), state.get('hexes_across', 30),
                                 num(state.get('image_miles')), num(state.get('miles_per_hex')), grid_type)
        return self.hexes(size, state.get('coverage', 50) / 100.0, grid_type) if size else None

    def preview_image(self):
        """The picture with the selection tinted and everything else dimmed."""
        base = self.work
        tinted = Image.blend(base, Image.new('RGB', base.size, (34, 211, 238)), 0.28)
        dim = Image.blend(base, Image.new('RGB', base.size, (17, 24, 39)), 0.55)
        return Image.composite(tinted, dim, self.mask.point(lambda v: 255 if v >= 128 else 0))


class ShapeEditorWindow:
    """Pick an area on a map picture, edit it freehand and turn it into hexes."""

    def __init__(self, app, on_done, state=None, grid_type='hex'):
        import customtkinter as ctk
        self.grid_type = grid_type if grid_type in ('hex', 'square') else 'hex'
        self.cell = 'square' if self.grid_type == 'square' else 'hex'
        self.cells_word = 'squares' if self.grid_type == 'square' else 'hexes'
        self.ctk = ctk
        self.app = app
        self.on_done = on_done
        self.model = None
        self.tk_img = None
        self.view = (1.0, 0, 0)          # display scale, x offset, y offset
        self._stroke = []
        self._preview_job = None
        self._overlay_job = None
        self.hexinfo = None

        st = state or {}
        self.tool = tk.StringVar(value=_('Select area'))
        self.method = tk.StringVar(value={'land': _('Land (not water)'), 'water': _('Water'),
                                          'colour': _('Colour match')}.get(st.get('method_key'), _('Land (not water)')))
        self.tolerance = tk.IntVar(value=st.get('tolerance', 45))
        self.contiguous = tk.BooleanVar(value=st.get('contiguous', True))
        self.skip_border = tk.BooleanVar(value=st.get('skip_border', True))
        self.action = tk.StringVar(value=_('Replace'))
        self.brush = tk.IntVar(value=st.get('brush', 14))
        self.scale_mode = tk.StringVar(value=st.get('scale_mode', 'across'))
        self.hexes_across = tk.IntVar(value=st.get('hexes_across', 30))
        self.image_miles = tk.StringVar(value=st.get('image_miles', ''))
        self.miles_per_hex = tk.StringVar(value=st.get('miles_per_hex', '6'))
        self.coverage = tk.IntVar(value=st.get('coverage', 50))
        self.outside = tk.StringVar(value=st.get('outside', 'sea'))
        self.show_grid = tk.BooleanVar(value=True)

        win = self.win = ctk.CTkToplevel(app.root)
        win.title(_('Map Shape from Image'))
        win.geometry("1240x820")
        win.transient(app.root)

        panel = ctk.CTkScrollableFrame(win, width=290)
        panel.pack(side='left', fill='y', padx=(8, 4), pady=8)
        ctk.CTkLabel(panel, text=_('Map Shape from Image'), font=("Arial", 17, "bold")).pack(pady=(4, 6))
        ctk.CTkButton(panel, text=_('📂 Open Image…'), command=self.open_image).pack(fill='x', padx=6, pady=4)
        self.file_label = ctk.CTkLabel(panel, text=_('No image loaded'), font=("Arial", 10), wraplength=260)
        self.file_label.pack(padx=6)

        self._head(panel, _('1. Select the area'))
        ctk.CTkLabel(panel, text=_('Click the area on the picture.'), font=("Arial", 10)).pack(anchor='w', padx=8)
        ctk.CTkOptionMenu(panel, values=[_('Land (not water)'), _('Colour match'), _('Water')], variable=self.method).pack(
            fill='x', padx=6, pady=3)
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=6)
        ctk.CTkLabel(row, text=_('Colour tolerance'), font=("Arial", 10)).pack(side='left')
        self.tol_label = ctk.CTkLabel(row, text=str(self.tolerance.get()), font=("Arial", 10))
        self.tol_label.pack(side='right')
        ctk.CTkSlider(panel, from_=10, to=250, variable=self.tolerance,
                      command=lambda v: self.tol_label.configure(text=str(int(float(v))))).pack(fill='x', padx=6)
        ctk.CTkCheckBox(panel, text=_('Connected area only'), variable=self.contiguous).pack(anchor='w', padx=8, pady=3)
        ctk.CTkCheckBox(panel, text=_("Skip the picture's border/frame"), variable=self.skip_border).pack(
            anchor='w', padx=8, pady=3)
        ctk.CTkSegmentedButton(panel, values=[_('Replace'), _('Add'), _('Subtract')], variable=self.action).pack(
            fill='x', padx=6, pady=3)

        self._head(panel, _('2. Edit freehand'))
        ctk.CTkSegmentedButton(panel, values=[_('Select area'), _('Brush'), _('Lasso')], variable=self.tool).pack(
            fill='x', padx=6, pady=3)
        ctk.CTkLabel(panel, text=_('Brush/Lasso add with Add or Replace, erase with Subtract\n(or hold the right mouse button to erase).'),
                     font=("Arial", 10), justify='left', wraplength=270).pack(anchor='w', padx=8)
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=6)
        ctk.CTkLabel(row, text=_('Brush size'), font=("Arial", 10)).pack(side='left')
        ctk.CTkSlider(panel, from_=2, to=60, variable=self.brush).pack(fill='x', padx=6)
        grid_b = ctk.CTkFrame(panel, fg_color='transparent')
        grid_b.pack(fill='x', padx=4, pady=4)
        for i, (text, cmd) in enumerate([(_('Fill holes'), self.do(lambda m: m.fill_holes())),
                                         (_('Smooth'), self.do(lambda m: m.smooth())),
                                         (_('Grow'), self.do(lambda m: m.grow())),
                                         (_('Shrink'), self.do(lambda m: m.shrink())),
                                         (_('Invert'), self.do(lambda m: m.invert())),
                                         (_('Select all'), self.do(lambda m: m.select_all())),
                                         (_('Clear'), self.do(lambda m: m.clear())),
                                         (_('↶ Undo'), self.do(lambda m: m.undo()))]):
            ctk.CTkButton(grid_b, text=text, width=130, height=28, command=cmd).grid(
                row=i // 2, column=i % 2, padx=2, pady=2)

        self._head(panel, _('3. Scale'))
        ctk.CTkRadioButton(panel, text=_('{title} across the area', title=_(self.cells_word.title())), variable=self.scale_mode, value='across',
                           command=self.schedule_preview).pack(anchor='w', padx=8, pady=2)
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=6)
        self.across_label = ctk.CTkLabel(row, text=str(self.hexes_across.get()), font=("Arial", 10), width=30)
        ctk.CTkSlider(row, from_=5, to=MAX_HEXES_SIDE, number_of_steps=MAX_HEXES_SIDE - 5,
                      variable=self.hexes_across, width=220,
                      command=lambda v: (self.across_label.configure(text=str(int(float(v)))),
                                         self.scale_mode.set('across'), self.schedule_preview())).pack(side='left')
        self.across_label.pack(side='left')
        self.hexes_across.trace_add('write', lambda *_e: self.across_label.configure(text=str(self.hexes_across.get())))
        self.tolerance.trace_add('write', lambda *_e: self.tol_label.configure(text=str(self.tolerance.get())))
        self.coverage.trace_add('write', lambda *_e: self.cov_label.configure(text=f"{self.coverage.get()}%"))
        ctk.CTkRadioButton(panel, text=_('Map distance'), variable=self.scale_mode, value='miles',
                           command=self.schedule_preview).pack(anchor='w', padx=8, pady=(6, 2))
        for label, var in ((_('Picture width (miles):'), self.image_miles), (_('Miles per {cell}:', cell=_(self.cell)), self.miles_per_hex)):
            row = ctk.CTkFrame(panel, fg_color='transparent')
            row.pack(fill='x', padx=6, pady=1)
            ctk.CTkLabel(row, text=label, font=("Arial", 10), width=170, anchor='w', justify='left', wraplength=166).pack(side='left')
            e = ctk.CTkEntry(row, textvariable=var, width=90)
            e.pack(side='left')
            e.bind('<KeyRelease>', lambda _e: (self.scale_mode.set('miles'), self.schedule_preview()))
        row = ctk.CTkFrame(panel, fg_color='transparent')
        row.pack(fill='x', padx=6, pady=(6, 0))
        ctk.CTkLabel(row, text=_('A {cell} is in if it is covered', cell=_(self.cell)), font=("Arial", 10)).pack(side='left')
        self.cov_label = ctk.CTkLabel(row, text=f"{self.coverage.get()}%", font=("Arial", 10))
        self.cov_label.pack(side='right')
        ctk.CTkSlider(panel, from_=10, to=90, variable=self.coverage,
                      command=lambda v: (self.cov_label.configure(text=f"{int(float(v))}%"),
                                         self.schedule_preview())).pack(fill='x', padx=6)
        ctk.CTkCheckBox(panel, text=_('Show {cell} preview', cell=_(self.cell)), variable=self.show_grid,
                        command=self.schedule_preview).pack(anchor='w', padx=8, pady=3)

        self._head(panel, _('4. Outside the shape'))
        ctk.CTkRadioButton(panel, text=_('Open sea (islands, coasts)'), variable=self.outside, value='sea').pack(
            anchor='w', padx=8, pady=2)
        ctk.CTkRadioButton(panel, text=_('Empty - not part of the map (regions)'), variable=self.outside,
                           value='void').pack(anchor='w', padx=8, pady=2)

        self.stats = ctk.CTkLabel(panel, text="", font=("Arial", 11, "bold"), wraplength=260, justify='left')
        self.stats.pack(anchor='w', padx=8, pady=(10, 4))
        ctk.CTkButton(panel, text=_('✔ Use This Shape'), fg_color="green", hover_color="dark green", height=38,
                      command=self.use_shape).pack(fill='x', padx=6, pady=(4, 4))
        ctk.CTkButton(panel, text=_('Cancel'), fg_color="#6b7280", hover_color="#4b5563",
                      command=self.win.destroy).pack(fill='x', padx=6, pady=(0, 8))

        self.canvas = tk.Canvas(win, bg='#111827', highlightthickness=0, cursor='crosshair')
        self.canvas.pack(side='left', fill='both', expand=True, padx=(4, 8), pady=8)
        c = self.canvas
        c.bind('<Configure>', lambda e: self.redraw())
        c.bind('<ButtonPress-1>', lambda e: self.press(e, erase=False))
        c.bind('<B1-Motion>', self.motion)
        c.bind('<ButtonRelease-1>', self.release)
        c.bind('<ButtonPress-3>', lambda e: self.press(e, erase=True))
        c.bind('<B3-Motion>', self.motion)
        c.bind('<ButtonRelease-3>', self.release)
        win.bind('<Control-z>', lambda e: self.do(lambda m: m.undo())())

        if st.get('model') is not None:
            self.model = st['model']
            self.file_label.configure(text=self.model.source or 'image')
        win.after(150, lambda: (win.focus_force(), self.redraw()))

    # ------------------------------------------------------------- widgets
    def _head(self, panel, text):
        self.ctk.CTkLabel(panel, text=text, font=("Arial", 13, "bold")).pack(anchor='w', padx=6, pady=(12, 2))

    def do(self, fn):
        def run():
            if self.model:
                fn(self.model)
                self.redraw()
        return run

    def open_image(self):
        path = filedialog.askopenfilename(parent=self.win, title=_('Open a map picture'),
                                          filetypes=[(_('Images'), '*.png *.jpg *.jpeg *.webp *.bmp *.gif'),
                                                     (_('All files'), '*.*')])
        if not path:
            return
        try:
            self.model = ShapeModel.open(path)
        except Exception as e:
            messagebox.showerror(_('Open Image'), _('Could not open that image:\n{e}', e=e), parent=self.win)
            return
        self.file_label.configure(text=_('{source}  ({value}×{value2} px)', source=self.model.source, value=self.model.src_size[0], value2=self.model.src_size[1]))
        self.redraw()

    # --------------------------------------------------------------- mouse
    def to_work(self, x, y):
        s, ox, oy = self.view
        return (x - ox) / s, (y - oy) / s

    def press(self, e, erase):
        if not self.model:
            return
        self._erase = erase
        x, y = self.to_work(e.x, e.y)
        tool = self.tool.get()
        if tool == _('Select area'):
            if erase:
                return
            method = {_('Land (not water)'): 'land', _('Water'): 'water'}.get(self.method.get(), 'colour')
            self.win.configure(cursor='watch')
            self.win.update_idletasks()
            try:
                self.model.select(x, y, method, self.tolerance.get(), self.contiguous.get(),
                                  self.action_key(), self.skip_border.get())
            finally:
                self.win.configure(cursor='')
            self.redraw()
        else:
            self.model.push_undo()
            self._stroke = [(x, y)]
            if tool == _('Brush'):
                self.model.brush(self._stroke, self.brush.get() / self.view[0] * 0.5, self.adding())
                self.schedule_overlay()

    def action_key(self):
        return {_('Add'): 'add', _('Subtract'): 'subtract'}.get(self.action.get(), 'replace')

    def adding(self):
        return not getattr(self, '_erase', False) and self.action_key() != 'subtract'

    def motion(self, e):
        if not self.model or self.tool.get() == _('Select area') or not self._stroke:
            return
        x, y = self.to_work(e.x, e.y)
        if self.tool.get() == _('Brush'):
            self.model.brush([self._stroke[-1], (x, y)], self.brush.get() / self.view[0] * 0.5, self.adding())
            self._stroke.append((x, y))
            self.schedule_overlay()
        else:
            s, ox, oy = self.view
            px, py = self._stroke[-1]
            self.canvas.create_line(px * s + ox, py * s + oy, e.x, e.y, fill='#fde047', width=2, tags='lasso')
            self._stroke.append((x, y))

    def release(self, e):
        if not self.model or not self._stroke:
            return
        if self.tool.get() == _('Lasso'):
            self.model.undo_stack.pop()          # lasso() pushes its own undo step
            self.model.lasso(self._stroke, self.adding())
        self._stroke = []
        self.redraw()

    # ------------------------------------------------------------- drawing
    def schedule_overlay(self):
        if self._overlay_job is None:
            self._overlay_job = self.win.after(30, self._draw_overlay_only)

    def _draw_overlay_only(self):
        self._overlay_job = None
        self._draw_image()

    def schedule_preview(self, *_a):
        if self._preview_job:
            self.win.after_cancel(self._preview_job)
        self._preview_job = self.win.after(150, self.redraw)

    def _draw_image(self):
        from PIL import ImageTk
        c = self.canvas
        cw, ch = max(100, c.winfo_width()), max(100, c.winfo_height())
        if not self.model:
            c.delete('all')
            c.create_text(cw / 2, ch / 2, fill='#9ca3af', font=("Arial", 14),
                          text=_('Open a map picture to begin.\n\nClick an island, desert or region to select it,\ntouch it up with the brush or lasso,\nthen pick the scale.'))
            return
        w, h = self.model.work.size
        s = min(cw / w, ch / h)
        ox, oy = (cw - w * s) / 2, (ch - h * s) / 2
        self.view = (s, ox, oy)
        img = self.model.preview_image().resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
        self.tk_img = ImageTk.PhotoImage(img)
        c.delete('img')
        c.create_image(ox, oy, image=self.tk_img, anchor='nw', tags='img')
        c.tag_lower('img')

    def redraw(self):
        self._preview_job = None
        c = self.canvas
        c.delete('all')
        self._draw_image()
        if not self.model:
            self.stats.configure(text="")
            return
        self.hexinfo = None
        if not self.model.has_selection():
            self.stats.configure(text=_('Nothing selected yet.'))
            return
        size = self.model.hex_size_for(self.scale_mode.get(), self.hexes_across.get(),
                                       self._float(self.image_miles.get()), self._float(self.miles_per_hex.get()),
                                       self.grid_type)
        info = self.model.hexes(size, self.coverage.get() / 100.0, self.grid_type) if size else None
        if not info:
            self.stats.configure(text=_('The selection is too small for this scale.'))
            return
        if info.get('too_big') and 'rows' not in info:
            self.stats.configure(text=_('Too many {cells_word} ({width}×{height}). Use a larger scale.', cells_word=_(self.cells_word), width=info['width'], height=info['height']))
            return
        self.hexinfo = info
        cw = self.cells_word
        warn = _('\nLarger than {MAX_HEXES_SIDE} {cw} on a side; use a larger scale.', MAX_HEXES_SIDE=MAX_HEXES_SIDE, cw=_(cw)) if info['too_big'] else ''
        miles = self._float(self.miles_per_hex.get()) or 6
        area = 1.0 if self.grid_type == 'square' else 0.866
        self.stats.configure(text=_('Map: {width} × {height} {cw}\n{count} {cw} in the shape (~{value:,.0f} sq mi at {miles:g} mi/{cell}){warn}', width=info['width'], height=info['height'], cw=_(cw), count=info['count'], value=info['count'] * miles * miles * area, miles=miles, cell=_(self.cell), warn=warn))
        if self.show_grid.get():
            s, ox, oy = self.view
            r = info['size'] * s
            for q, rr, cx, cy in info['cells']:
                x, y = cx * s + ox, cy * s + oy
                pts = [v for p in grid_geometry(self.grid_type).corners(x, y, r) for v in p]
                c.create_polygon(pts, fill='', outline='#fde047', width=1)

    @staticmethod
    def _float(text):
        try:
            v = float(str(text).strip())
            return v if v > 0 else None
        except ValueError:
            return None

    # ----------------------------------------------------------------- done
    def state(self):
        return {'model': self.model, 'method_key': {_('Land (not water)'): 'land', _('Water'): 'water'}.get(
                    self.method.get(), 'colour'), 'tolerance': self.tolerance.get(),
                'contiguous': self.contiguous.get(), 'skip_border': self.skip_border.get(), 'brush': self.brush.get(), 'scale_mode': self.scale_mode.get(),
                'hexes_across': self.hexes_across.get(), 'image_miles': self.image_miles.get(),
                'miles_per_hex': self.miles_per_hex.get(), 'coverage': self.coverage.get(),
                'outside': self.outside.get()}

    def use_shape(self):
        if not self.hexinfo:
            self.redraw()
        info = self.hexinfo
        if not info:
            messagebox.showwarning(_('Map Shape'), _('Select an area first.'), parent=self.win)
            return
        if info['too_big']:
            messagebox.showwarning(_('Map Shape'), _('The map would be {width}×{height} {cells_word}. Choose a larger scale (fewer {cells_word}).', width=info['width'], height=info['height'], cells_word=_(self.cells_word)),
                                   parent=self.win)
            return
        if info['count'] < 6:
            messagebox.showwarning(_('Map Shape'), _('The shape needs at least 6 {cells_word}.', cells_word=_(self.cells_word)), parent=self.win)
            return
        shape = {'rows': info['rows'], 'width': info['width'], 'height': info['height'], 'count': info['count'],
                 'outside': self.outside.get(), 'source': self.model.source, 'grid_type': self.grid_type,
                 'miles_per_hex': self._float(self.miles_per_hex.get()) if self.scale_mode.get() == 'miles' else None}
        self.on_done(shape, self.state())
        self.win.destroy()

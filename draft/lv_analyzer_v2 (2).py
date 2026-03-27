import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pdf2image import convert_from_path
from PIL import Image, ImageTk, ImageFilter, ImageDraw
import cv2
import numpy as np
import math
import os
from collections import Counter

# ────────────────────────────────────────────────
# THEME — "Grid Control" Dark Industrial
# ────────────────────────────────────────────────
POPPLER_PATH = r"C:\Users\dondo\Desktop\poppler-25.12.0\Library\bin"
MAX_FILES = 10

# Color palette
C = {
    "bg":         "#0A0C10",
    "bg2":        "#111318",
    "bg3":        "#181B22",
    "panel":      "#13161D",
    "border":     "#1E2330",
    "border2":    "#252B3B",
    "accent":     "#00D4FF",
    "accent2":    "#0099CC",
    "accent_dim": "#0A2A33",
    "green":      "#00FF88",
    "green_dim":  "#0A2A1A",
    "amber":      "#FFB800",
    "red":        "#FF3B3B",
    "purple":     "#9B6DFF",
    "text":       "#E8ECF4",
    "text2":      "#8A95A8",
    "text3":      "#4A5568",
    "white":      "#FFFFFF",
}

FONTS = {
    "mono_lg":    ("Courier New", 13, "bold"),
    "mono_md":    ("Courier New", 10),
    "mono_sm":    ("Courier New", 8),
    "ui_lg":      ("Segoe UI", 12, "bold"),
    "ui_md":      ("Segoe UI", 10),
    "ui_sm":      ("Segoe UI", 8),
    "ui_title":   ("Segoe UI", 16, "bold"),
    "label":      ("Segoe UI", 7, "bold"),
}

labels = ["IMP","LAP","HAP","SP","TP","T-OFF","SPAN","200PMT","100PMT",
          "50PMT","2WAY","3WAY","4WAY"]
color_values = ["#FF3B3B","#00D4FF","#00FF88","#FFB800","#FF6B35","#9B6DFF",
                "#FF69B4","#00FFFF","#A52A2A","#4B0082","#00FF7F","#FFD700","#DC143C"]
label_to_color = dict(zip(labels, color_values))

# ────────────────────────────────────────────────
# ROOT
# ────────────────────────────────────────────────
root = tk.Tk()
root.title("LV NETWORK ANALYSER  ·  ECG EDITION")
root.geometry("1500x960")
root.configure(bg=C["bg"])
root.minsize(1200, 700)

# State
selected_label  = tk.StringVar(value=labels[0])
brush_radius    = tk.DoubleVar(value=45.0)
zoom_factor     = tk.DoubleVar(value=1.0)
crop_mode       = tk.BooleanVar(value=False)
pan_mode        = tk.BooleanVar(value=False)
eraser_mode     = tk.BooleanVar(value=False)
voltage_mode    = tk.StringVar(value="")
status_text     = tk.StringVar(value="READY  ·  LOAD A FILE TO BEGIN")

pages       = []
drag_data   = {"mode": None, "x": 0, "y": 0}
selection_rect = None
sel_start      = None
space_pan_active = False

# ────────────────────────────────────────────────
# HELPERS
# ────────────────────────────────────────────────
def separator(parent, vertical=False, color=C["border2"], pad=0):
    if vertical:
        tk.Frame(parent, width=1, bg=color).pack(side="left", fill="y", padx=pad)
    else:
        tk.Frame(parent, height=1, bg=color).pack(fill="x", pady=pad)

def icon_btn(parent, text, cmd, bg=C["bg3"], fg=C["text"], hover=C["border2"],
             font=FONTS["ui_sm"], width=None, padx=10, pady=6, side="left", px=2):
    btn = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                    font=font, relief="flat", bd=0,
                    activebackground=hover, activeforeground=C["white"],
                    cursor="hand2", padx=padx, pady=pady)
    if width: btn.config(width=width)
    btn.pack(side=side, padx=px, pady=2)
    return btn

def pill_label(parent, text, fg=C["accent"], bg=C["accent_dim"], font=FONTS["label"]):
    tk.Label(parent, text=text, fg=fg, bg=bg, font=font,
             padx=6, pady=2).pack(side="left", padx=2)

# ════════════════════════════════════════════════
# LAYOUT SKELETON
# ════════════════════════════════════════════════
# Top title bar
title_bar = tk.Frame(root, bg=C["bg"], height=52)
title_bar.pack(fill="x", side="top")
title_bar.pack_propagate(False)
separator(title_bar, color=C["border"])

tk.Label(title_bar, text="⚡", bg=C["bg"], fg=C["amber"],
         font=("Segoe UI", 18)).pack(side="left", padx=(16,4), pady=4)
tk.Label(title_bar, text="LV NETWORK ANALYSER", bg=C["bg"], fg=C["text"],
         font=FONTS["mono_lg"]).pack(side="left")
tk.Label(title_bar, text=" · ECG EDITION", bg=C["bg"], fg=C["text3"],
         font=FONTS["mono_md"]).pack(side="left")

# Version badge
ver_frame = tk.Frame(title_bar, bg=C["accent_dim"])
ver_frame.pack(side="left", padx=12, pady=14)
tk.Label(ver_frame, text="v2.0", bg=C["accent_dim"], fg=C["accent"],
         font=FONTS["label"], padx=6, pady=2).pack()

# Status bar (right side of title)
tk.Label(title_bar, textvariable=status_text, bg=C["bg"], fg=C["text3"],
         font=FONTS["mono_sm"]).pack(side="right", padx=16)

separator(root, color=C["border"])

# Main 3-column layout
body = tk.Frame(root, bg=C["bg"])
body.pack(fill="both", expand=True)

# LEFT SIDEBAR
left_panel = tk.Frame(body, bg=C["panel"], width=220)
left_panel.pack(side="left", fill="y")
left_panel.pack_propagate(False)
separator(left_panel, vertical=True, color=C["border2"])

# CENTER CANVAS AREA
center_frame = tk.Frame(body, bg=C["bg"])
center_frame.pack(side="left", fill="both", expand=True)

# Toolbar strip
toolbar = tk.Frame(center_frame, bg=C["bg2"], height=44)
toolbar.pack(fill="x")
toolbar.pack_propagate(False)

# Canvas area
canvas_wrap = tk.Frame(center_frame, bg=C["bg"])
canvas_wrap.pack(fill="both", expand=True)

canvas = tk.Canvas(canvas_wrap, bg=C["bg3"], highlightthickness=0, cursor="crosshair")
canvas.pack(side="left", fill="both", expand=True)

v_scroll = tk.Scrollbar(canvas_wrap, orient="vertical", command=canvas.yview,
                         bg=C["bg2"], troughcolor=C["bg3"])
v_scroll.pack(side="right", fill="y")

h_scroll_frame = tk.Frame(center_frame, bg=C["bg2"])
h_scroll_frame.pack(fill="x")
h_scroll = tk.Scrollbar(h_scroll_frame, orient="horizontal", command=canvas.xview,
                          bg=C["bg2"], troughcolor=C["bg3"])
h_scroll.pack(fill="x", padx=2, pady=2)

canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

# RIGHT PANEL
right_panel = tk.Frame(body, bg=C["panel"], width=240)
right_panel.pack(side="right", fill="y")
right_panel.pack_propagate(False)

# Status bar at bottom
statusbar = tk.Frame(root, bg=C["bg2"], height=26)
statusbar.pack(fill="x", side="bottom")
statusbar.pack_propagate(False)
separator(statusbar, color=C["border"])
tk.Label(statusbar, text="● LIVE", bg=C["bg2"], fg=C["green"],
         font=FONTS["label"]).pack(side="left", padx=10)
zoom_status = tk.Label(statusbar, text="ZOOM 100%", bg=C["bg2"], fg=C["text3"],
                        font=FONTS["label"])
zoom_status.pack(side="left", padx=10)
mark_count_status = tk.Label(statusbar, text="MARKS: 0", bg=C["bg2"], fg=C["text3"],
                               font=FONTS["label"])
mark_count_status.pack(side="left", padx=10)
coord_label = tk.Label(statusbar, text="X: 0  Y: 0", bg=C["bg2"], fg=C["text3"],
                        font=FONTS["label"])
coord_label.pack(side="right", padx=10)

# ════════════════════════════════════════════════
# LEFT PANEL – TOOLS
# ════════════════════════════════════════════════
def section_header(parent, text):
    f = tk.Frame(parent, bg=C["panel"])
    f.pack(fill="x", padx=0, pady=(14,0))
    tk.Frame(f, height=1, bg=C["border2"]).pack(fill="x")
    tk.Label(f, text=text, bg=C["panel"], fg=C["text3"],
             font=FONTS["label"], padx=10, pady=4).pack(anchor="w")

section_header(left_panel, "FILE")

def lp_btn(text, cmd, fg=C["text"], bg=C["bg3"], hover=C["border2"]):
    f = tk.Frame(left_panel, bg=C["panel"])
    f.pack(fill="x", padx=8, pady=2)
    b = tk.Button(f, text=text, command=cmd, bg=bg, fg=fg,
                  font=FONTS["ui_sm"], relief="flat", bd=0,
                  activebackground=hover, activeforeground=C["white"],
                  cursor="hand2", anchor="w", padx=12, pady=7)
    b.pack(fill="x")
    return b

lp_btn("⊕  Load PDF / Image", lambda: load_file(), fg=C["accent"], bg=C["accent_dim"], hover=C["accent2"])
lp_btn("◈  Sharpen Image", sharpen_image if False else lambda: sharpen_image())
lp_btn("⟳  Reset View", lambda: [zoom_factor.set(1.0), redraw_canvas()])
lp_btn("✕  Clear Marks", lambda: [p.__setitem__('annotations', []) or None for p in pages] or redraw_canvas())

section_header(left_panel, "TOOLS")

def make_toggle_btn(text_off, text_on, var, fg_on, bg_on, cmd=None):
    f = tk.Frame(left_panel, bg=C["panel"])
    f.pack(fill="x", padx=8, pady=2)
    def toggle():
        var.set(not var.get())
        refresh()
        if cmd: cmd()
    def refresh():
        if var.get():
            b.config(text="● " + text_on, fg=fg_on, bg=bg_on)
        else:
            b.config(text="○ " + text_off, fg=C["text2"], bg=C["bg3"])
    b = tk.Button(f, text="○ " + text_off, command=toggle,
                  bg=C["bg3"], fg=C["text2"], font=FONTS["ui_sm"],
                  relief="flat", bd=0, cursor="hand2",
                  activebackground=C["border2"], anchor="w", padx=12, pady=7)
    b.pack(fill="x")
    return b

crop_toggle_btn  = make_toggle_btn("Crop Mode", "Crop ON",   crop_mode,   C["amber"],  "#332800")
pan_toggle_btn   = make_toggle_btn("Pan Mode",  "Pan ON",    pan_mode,    C["accent"], C["accent_dim"])
eraser_toggle_btn= make_toggle_btn("Eraser",    "Eraser ON", eraser_mode, C["red"],    "#330A0A")

section_header(left_panel, "VOLTAGE LAYER")

ht_var = tk.BooleanVar(value=False)
lv_var = tk.BooleanVar(value=False)

def set_ht():
    if voltage_mode.get() == "HT":
        voltage_mode.set("")
        ht_btn_lp.config(text="○  HT  High Tension", fg=C["text2"], bg=C["bg3"])
    else:
        voltage_mode.set("HT")
        ht_btn_lp.config(text="● HT  High Tension", fg=C["amber"], bg="#332800")
        lv_btn_lp.config(text="○  LV  Low Voltage",  fg=C["text2"],  bg=C["bg3"])

def set_lv():
    if voltage_mode.get() == "LV":
        voltage_mode.set("")
        lv_btn_lp.config(text="○  LV  Low Voltage", fg=C["text2"], bg=C["bg3"])
    else:
        voltage_mode.set("LV")
        lv_btn_lp.config(text="● LV  Low Voltage",  fg=C["accent"], bg=C["accent_dim"])
        ht_btn_lp.config(text="○  HT  High Tension", fg=C["text2"],  bg=C["bg3"])

f1 = tk.Frame(left_panel, bg=C["panel"]); f1.pack(fill="x", padx=8, pady=2)
ht_btn_lp = tk.Button(f1, text="○  HT  High Tension", command=set_ht,
                       bg=C["bg3"], fg=C["text2"], font=FONTS["ui_sm"],
                       relief="flat", bd=0, cursor="hand2",
                       activebackground="#332800", anchor="w", padx=12, pady=7)
ht_btn_lp.pack(fill="x")

f2 = tk.Frame(left_panel, bg=C["panel"]); f2.pack(fill="x", padx=8, pady=2)
lv_btn_lp = tk.Button(f2, text="○  LV  Low Voltage", command=set_lv,
                       bg=C["bg3"], fg=C["text2"], font=FONTS["ui_sm"],
                       relief="flat", bd=0, cursor="hand2",
                       activebackground=C["accent_dim"], anchor="w", padx=12, pady=7)
lv_btn_lp.pack(fill="x")

section_header(left_panel, "BRUSH SIZE")

brush_disp = tk.Label(left_panel, text="45 px", bg=C["panel"], fg=C["accent"],
                       font=FONTS["mono_lg"])
brush_disp.pack(pady=(6,2))

brush_bar_frame = tk.Frame(left_panel, bg=C["panel"])
brush_bar_frame.pack(fill="x", padx=12, pady=4)

style = ttk.Style()
style.theme_use('clam')
style.configure("Custom.Horizontal.TScale",
                background=C["panel"],
                troughcolor=C["bg3"],
                troughrelief="flat",
                sliderlength=16,
                sliderrelief="flat")

brush_slider = ttk.Scale(brush_bar_frame, from_=5, to=100,
                          orient="horizontal", variable=brush_radius,
                          style="Custom.Horizontal.TScale")
brush_slider.pack(fill="x")

def on_brush(*_):
    brush_disp.config(text=f"{int(brush_radius.get())} px")
brush_radius.trace_add("write", on_brush)

section_header(left_panel, "ZOOM")

zoom_disp = tk.Label(left_panel, text="100%", bg=C["panel"], fg=C["green"],
                      font=FONTS["mono_lg"])
zoom_disp.pack(pady=(6,4))

zoom_btn_row = tk.Frame(left_panel, bg=C["panel"])
zoom_btn_row.pack(padx=12)
for sym, delta in [("−", -1), ("+", +1)]:
    tk.Button(zoom_btn_row, text=sym,
              command=lambda d=delta: [zoom_factor.set(max(0.05, min(6.0, zoom_factor.get() * (1.25 if d>0 else 0.8)))), redraw_canvas()],
              bg=C["bg3"], fg=C["text"], font=("Segoe UI", 14, "bold"),
              relief="flat", bd=0, width=4, pady=6, cursor="hand2",
              activebackground=C["border2"]).pack(side="left", padx=4)

def on_zoom(*_):
    pct = int(zoom_factor.get() * 100)
    zoom_disp.config(text=f"{pct}%")
    zoom_status.config(text=f"ZOOM {pct}%")
zoom_factor.trace_add("write", on_zoom)

# Auto-count at bottom of left panel
tk.Frame(left_panel, bg=C["panel"]).pack(expand=True)  # spacer
separator(left_panel, color=C["border2"])
f_ac = tk.Frame(left_panel, bg=C["panel"]); f_ac.pack(fill="x", padx=8, pady=10)
tk.Button(f_ac, text="⚙  AUTO COUNT", command=lambda: auto_count_circles(),
          bg=C["green_dim"], fg=C["green"], font=FONTS["ui_sm"],
          relief="flat", bd=0, cursor="hand2", pady=9,
          activebackground="#00552C").pack(fill="x")

# ════════════════════════════════════════════════
# TOOLBAR
# ════════════════════════════════════════════════
separator(toolbar, color=C["border"])
tk.Label(toolbar, text="LABEL:", bg=C["bg2"], fg=C["text3"],
         font=FONTS["label"]).pack(side="left", padx=(10,4))

palette_scroll = tk.Frame(toolbar, bg=C["bg2"])
palette_scroll.pack(side="left", fill="y", expand=True)

palette_items = {}
def select_label(lbl):
    selected_label.set(lbl)
    for l, widgets in palette_items.items():
        active = (l == lbl)
        col = label_to_color.get(l, "#888")
        widgets["dot"].config(bg=col if active else C["bg3"],
                               highlightbackground=col if active else C["border"],
                               highlightthickness=2 if active else 1)
        widgets["text"].config(fg=C["white"] if active else C["text3"],
                                bg=C["border2"] if active else C["bg2"])

for lbl in labels:
    col = label_to_color.get(lbl, "#888")
    cell = tk.Frame(palette_scroll, bg=C["bg2"], cursor="hand2")
    cell.pack(side="left", padx=3, pady=4)
    dot = tk.Canvas(cell, width=18, height=18, bg=C["bg3"],
                    highlightthickness=1, highlightbackground=C["border"])
    dot.create_oval(3, 3, 15, 15, fill=col, outline="")
    dot.pack()
    txt = tk.Label(cell, text=lbl, bg=C["bg2"], fg=C["text3"],
                   font=FONTS["label"], width=5)
    txt.pack()
    palette_items[lbl] = {"dot": dot, "text": txt}
    cell.bind("<Button-1>", lambda e, l=lbl: select_label(l))
    dot.bind("<Button-1>",  lambda e, l=lbl: select_label(l))
    txt.bind("<Button-1>",  lambda e, l=lbl: select_label(l))

select_label(labels[0])

# ════════════════════════════════════════════════
# RIGHT PANEL – COUNTS
# ════════════════════════════════════════════════
separator(right_panel, vertical=True, color=C["border2"])

rp_title = tk.Frame(right_panel, bg=C["panel"])
rp_title.pack(fill="x", padx=10, pady=(14,6))
tk.Label(rp_title, text="MARK STATISTICS", bg=C["panel"], fg=C["text"],
         font=FONTS["mono_md"]).pack(anchor="w")

separator(right_panel, color=C["border2"])

count_text = tk.Text(right_panel, bg=C["panel"], fg=C["text"],
                      font=("Courier New", 9), relief="flat", bd=0,
                      state="disabled", wrap="word",
                      insertbackground=C["accent"],
                      selectbackground=C["border2"])
count_text.pack(fill="both", expand=True, padx=4, pady=4)

separator(right_panel, color=C["border2"])
show_btn = tk.Button(right_panel, text="⊞  SHOW FULL REPORT",
                     command=lambda: show_counts(),
                     bg=C["accent_dim"], fg=C["accent"],
                     font=FONTS["ui_sm"], relief="flat", bd=0,
                     cursor="hand2", pady=10,
                     activebackground=C["accent2"])
show_btn.pack(fill="x", padx=8, pady=8)

def refresh_count_panel():
    annotations = [ann for p in pages for ann in p['annotations']]
    total = len(annotations)
    mark_count_status.config(text=f"MARKS: {total}")
    by_label = Counter(ann[2] for ann in annotations)
    lines = [f"{'─'*28}\n", f"  TOTAL MARKS : {total:>4}\n", f"{'─'*28}\n\n"]
    ht = [a for a in annotations if a[4]=="HT"]
    lv = [a for a in annotations if a[4]=="LV"]
    if ht:
        lines.append(f"  ⚡ HT  ({len(ht)})\n")
        for l,c in Counter(a[2] for a in ht).items():
            lines.append(f"   {l:<8} {c:>4}\n")
        lines.append("\n")
    if lv:
        lines.append(f"  ⚡ LV  ({len(lv)})\n")
        for l,c in Counter(a[2] for a in lv).items():
            lines.append(f"   {l:<8} {c:>4}\n")
        lines.append("\n")
    lines.append("  ALL TYPES\n")
    for lbl in labels:
        cnt = by_label.get(lbl, 0)
        bar = "█" * min(12, cnt)
        lines.append(f"  {lbl:<8} {cnt:>3}  {bar}\n")
    count_text.config(state="normal")
    count_text.delete("1.0", "end")
    count_text.insert("1.0", "".join(lines))
    count_text.tag_configure("header", foreground=C["accent"])
    count_text.config(state="disabled")

# ════════════════════════════════════════════════
# CANVAS DRAWING
# ════════════════════════════════════════════════
def redraw_canvas():
    canvas.delete("all")
    z = zoom_factor.get()
    max_right = 800
    max_bottom = 800

    for p in pages:
        sw = int(p['width'] * z)
        sh = int(p['height'] * z)
        img = p['image'].resize((sw, sh), Image.Resampling.LANCZOS)
        p['tk_image'] = ImageTk.PhotoImage(img)

        px, py = p['x']*z, p['y']*z
        # subtle drop shadow
        canvas.create_rectangle(px+4, py+4, px+sw+4, py+sh+4,
                                  fill="#111318", outline="", stipple="gray25")
        # border glow
        canvas.create_rectangle(px-1, py-1, px+sw+1, py+sh+1,
                                  outline=C["border2"], width=1)
        canvas.create_image(px, py, anchor="nw", image=p['tk_image'])

        for ox, oy, lbl, r, vg in p['annotations']:
            x = (p['x'] + ox) * z
            y = (p['y'] + oy) * z
            col = label_to_color.get(lbl, "#888888")
            rz = max(4, r * z * 0.6)
            # glow ring
            canvas.create_oval(x-rz-2, y-rz-2, x+rz+2, y+rz+2,
                                fill="", outline=col, width=1)
            # filled dot
            canvas.create_oval(x-rz, y-rz, x+rz, y+rz,
                                fill=col, outline=C["white"], width=1)
            # label
            if z > 0.5:
                canvas.create_text(x, y-rz-6, text=lbl,
                                    fill=col, font=FONTS["label"])
        max_right  = max(max_right,  (p['x']+p['width'])*z + 400)
        max_bottom = max(max_bottom, (p['y']+p['height'])*z + 400)

    canvas.config(scrollregion=(0, 0, max_right, max_bottom))
    refresh_count_panel()

# ════════════════════════════════════════════════
# LOAD FILE
# ════════════════════════════════════════════════
def load_file():
    if len(pages) >= MAX_FILES:
        messagebox.showwarning("Limit", f"Max {MAX_FILES} files reached"); return
    path = filedialog.askopenfilename(
        filetypes=[("PDF / Images", "*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff")])
    if not path: return
    ext = os.path.splitext(path)[1].lower()
    try:
        im = None
        if ext == ".pdf":
            pl = convert_from_path(path, poppler_path=POPPLER_PATH, dpi=150,
                                   first_page=1, last_page=1)
            if pl: im = pl[0].convert("RGB")
        else:
            im = Image.open(path).convert("RGB")
        if im is None:
            messagebox.showerror("Error", "Could not load image"); return

        target = 2400
        w, h = im.size
        if max(w,h) > target*1.4 or max(w,h) < target*0.5:
            r = target / max(w,h)
            im = im.resize((int(w*r), int(h*r)), Image.Resampling.LANCZOS)

        if pages:
            mx = max(p['x']+p['width'] for p in pages)
            my = min(p['y'] for p in pages)
            nx, ny = mx+100, my
        else:
            nx, ny = 80, 80

        if nx > 4500:
            nx = 80
            ny = max(p['y']+p['height'] for p in pages) + 150

        pages.append({'image':im,'tk_image':None,'x':nx,'y':ny,
                      'width':im.width,'height':im.height,
                      'annotations':[],'history':[]})
        redraw_canvas()
        status_text.set(f"LOADED  ·  {os.path.basename(path)}")

        if len(pages) >= 3:
            approx_w = sum(p['width'] for p in pages)*1.15+300
            vis_w = canvas.winfo_width() or 1200
            new_z = max(0.45, vis_w/approx_w)
            zoom_factor.set(min(zoom_factor.get(), new_z))
            redraw_canvas()
    except Exception as e:
        messagebox.showerror("Error", str(e))

def sharpen_image():
    for p in pages: p['image'] = p['image'].filter(ImageFilter.SHARPEN)
    redraw_canvas()
    status_text.set("IMAGE SHARPENED")

def auto_count_circles():
    for p in pages:
        gray = cv2.cvtColor(np.array(p['image']), cv2.COLOR_RGB2GRAY)
        blur = cv2.GaussianBlur(gray, (9,9), 2)
        circles = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1, minDist=20,
                                   param1=50, param2=30, minRadius=4, maxRadius=50)
        if circles is not None:
            circles = np.uint16(np.around(circles))
            cx, cy = p['image'].width//2, p['image'].height//2
            p['annotations'] = []
            for c in circles[0,:]:
                x,y,r = int(c[0]),int(c[1]),int(c[2])
                dx,dy = x-cx, y-cy
                lbl = "IMP" if dx==0 and dy==0 else ("HAP" if abs(math.degrees(math.atan2(dy,dx)))>30 else "LAP")
                p['annotations'].append((x,y,lbl,r,None))
    redraw_canvas()
    total = sum(len(p['annotations']) for p in pages)
    status_text.set(f"AUTO COUNT COMPLETE  ·  {total} MARKS FOUND")

# ════════════════════════════════════════════════
# MOUSE EVENTS
# ════════════════════════════════════════════════
def place_or_erase(event):
    if crop_mode.get() or space_pan_active or pan_mode.get(): return
    cx = canvas.canvasx(event.x)
    cy = canvas.canvasy(event.y)
    z  = zoom_factor.get()
    for p in reversed(pages):
        pl = p['x']*z; pt = p['y']*z
        pr = pl+p['width']*z; pb = pt+p['height']*z
        if pl<=cx<=pr and pt<=cy<=pb:
            ox = (cx-pl)/z; oy = (cy-pt)/z
            if not (0<=ox<p['width'] and 0<=oy<p['height']): continue
            if eraser_mode.get():
                best, best_d = None, float('inf')
                hit = brush_radius.get()+14
                for i,(ax,ay,_,ar,_) in enumerate(p['annotations']):
                    d = math.hypot(ox-ax, oy-ay)
                    if d<hit+ar and d<best_d: best_d,best=d,i
                if best is not None:
                    del p['annotations'][best]
                    redraw_canvas()
            else:
                p['annotations'].append((ox,oy,selected_label.get(),brush_radius.get(),voltage_mode.get() or None))
                redraw_canvas()
            return

def start_pan(event): canvas.scan_mark(event.x, event.y)
def motion_pan(event): canvas.scan_dragto(event.x, event.y, gain=1)

def start_left(event):
    global selection_rect, sel_start
    if space_pan_active or pan_mode.get():
        start_pan(event); drag_data["mode"] = "pan"; return
    cx,cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
    if crop_mode.get():
        sel_start = (cx,cy)
        if selection_rect: canvas.delete(selection_rect)
        selection_rect = canvas.create_rectangle(cx,cy,cx,cy,
                                                   outline=C["amber"],width=2,dash=(6,3))
        drag_data["mode"] = "crop"; return
    place_or_erase(event)

def motion_left(event):
    cx,cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
    z = zoom_factor.get()
    coord_label.config(text=f"X: {int(cx/z)}  Y: {int(cy/z)}")
    if drag_data.get("mode")=="pan" or space_pan_active or pan_mode.get():
        motion_pan(event)
    elif drag_data.get("mode")=="crop" and selection_rect:
        canvas.coords(selection_rect, sel_start[0], sel_start[1], cx, cy)

def release_left(event):
    global selection_rect, sel_start
    if drag_data.get("mode")=="crop":
        cx,cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
        z = zoom_factor.get()
        x0,y0 = sel_start; x1,y1 = cx,cy
        if abs(x1-x0)>5 and abs(y1-y0)>5:
            minx,maxx = min(x0,x1),max(x0,x1)
            miny,maxy = min(y0,y1),max(y0,y1)
            for p in reversed(pages):
                px0,py0 = p['x']*z, p['y']*z
                px1,py1 = px0+p['width']*z, py0+p['height']*z
                if px1<minx or px0>maxx or py1<miny or py0>maxy: continue
                cx0=max(0,int((minx-px0)/z)); cy0=max(0,int((miny-py0)/z))
                cx1=min(p['width'],int((maxx-px0)/z)); cy1=min(p['height'],int((maxy-py0)/z))
                if cx1<=cx0 or cy1<=cy0: continue
                p['history'].append(p['image'].copy())
                p['image'] = p['image'].crop((cx0,cy0,cx1,cy1))
                p['width'],p['height'] = p['image'].size
                p['annotations'] = [(x-cx0,y-cy0,l,r,g) for x,y,l,r,g in p['annotations']
                                     if cx0<=x<=cx1 and cy0<=y<=cy1]
                p['x']+=cx0; p['y']+=cy0
                redraw_canvas(); break
        if selection_rect: canvas.delete(selection_rect)
        selection_rect=None; sel_start=None
    drag_data["mode"]=None

canvas.bind("<Button-1>",       start_left)
canvas.bind("<B1-Motion>",      motion_left)
canvas.bind("<ButtonRelease-1>",release_left)

def on_space_press(e):
    global space_pan_active
    space_pan_active = True; start_pan(e)

def on_space_release(e):
    global space_pan_active
    space_pan_active = False

root.bind("<KeyPress-space>",   on_space_press)
root.bind("<KeyRelease-space>", on_space_release)

canvas.bind("<MouseWheel>",       lambda e: canvas.yview_scroll(int(-1*(e.delta/120)),"units"))
canvas.bind("<Shift-MouseWheel>", lambda e: canvas.xview_scroll(int(-1*(e.delta/120)),"units"))

def on_right_press(event):
    cx,cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
    z = zoom_factor.get()
    for p in reversed(pages):
        px,py,pw,ph = p['x']*z, p['y']*z, p['width']*z, p['height']*z
        if px<=cx<=px+pw and py<=cy<=py+ph:
            pages.remove(p); pages.append(p)
            drag_data.update({"page":p,"mode":"move_page","x":cx-px,"y":cy-py})
            redraw_canvas(); return

def on_right_motion(event):
    if drag_data.get("mode")=="move_page" and drag_data.get("page"):
        cx,cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
        z = zoom_factor.get()
        p = drag_data["page"]
        p['x']=(cx-drag_data['x'])/z; p['y']=(cy-drag_data['y'])/z
        redraw_canvas()

def on_right_release(event):
    if drag_data.get("mode")=="move_page":
        drag_data['page']=None; drag_data['mode']=None

canvas.bind("<Button-3>",       on_right_press)
canvas.bind("<B3-Motion>",      on_right_motion)
canvas.bind("<ButtonRelease-3>",on_right_release)

# keyboard shortcuts
def on_key(e):
    c = e.char.lower()
    if c=='c': crop_mode.set(not crop_mode.get())
    if c=='e': eraser_mode.set(not eraser_mode.get())
    if c=='p': pan_mode.set(not pan_mode.get())

def undo_crop(event=None):
    for p in reversed(pages):
        if p.get('history'):
            p['image']=p['history'].pop()
            p['width'],p['height']=p['image'].size
            redraw_canvas(); return

root.bind("<Key>",      on_key)
root.bind("<Control-z>",undo_crop)

# ════════════════════════════════════════════════
# FULL REPORT DIALOG
# ════════════════════════════════════════════════
def show_counts():
    annotations = [ann for p in pages for ann in p['annotations']]
    if not annotations:
        messagebox.showinfo("Counts","No marks placed yet"); return
    total = len(annotations)
    by_label = Counter(ann[2] for ann in annotations)
    ht_m = [a for a in annotations if a[4]=="HT"]
    lv_m = [a for a in annotations if a[4]=="LV"]

    dialog = tk.Toplevel(root)
    dialog.title("MARK REPORT")
    dialog.geometry("620x700")
    dialog.configure(bg=C["bg"])
    dialog.transient(root)
    dialog.grab_set()

    hdr = tk.Frame(dialog, bg=C["bg2"])
    hdr.pack(fill="x")
    tk.Label(hdr, text="⚡  MARK STATISTICS REPORT", bg=C["bg2"], fg=C["accent"],
             font=FONTS["mono_lg"], pady=14).pack(side="left", padx=16)

    tf = tk.Frame(dialog, bg=C["bg"])
    tf.pack(fill="both", expand=True, padx=12, pady=12)

    txt = tk.Text(tf, font=("Courier New",11), bg=C["bg3"], fg=C["text"],
                  relief="flat", bd=0, wrap="word",
                  insertbackground=C["accent"], selectbackground=C["border2"])
    sb = tk.Scrollbar(tf, command=txt.yview, bg=C["bg2"], troughcolor=C["bg3"])
    sb.pack(side="right", fill="y")
    txt.configure(yscrollcommand=sb.set)
    txt.pack(side="left", fill="both", expand=True)

    lines = []
    lines.append(f"  TOTAL MARKS     {total:>6}\n")
    lines.append(f"  {'─'*36}\n\n")
    if ht_m:
        lines.append(f"  ⚡ HIGH TENSION   {len(ht_m):>4}  ({len(ht_m)/total*100:.1f}%)\n")
        for l,c in sorted(Counter(a[2] for a in ht_m).items()):
            bar = "█"*min(20,c)
            lines.append(f"     {l:<10} {c:>4}  {bar}\n")
        lines.append("\n")
    if lv_m:
        lines.append(f"  ⚡ LOW VOLTAGE    {len(lv_m):>4}  ({len(lv_m)/total*100:.1f}%)\n")
        for l,c in sorted(Counter(a[2] for a in lv_m).items()):
            bar = "█"*min(20,c)
            lines.append(f"     {l:<10} {c:>4}  {bar}\n")
        lines.append("\n")
    lines.append(f"  ALL TYPES\n  {'─'*36}\n")
    for lbl in labels:
        cnt = by_label.get(lbl,0)
        bar = "█"*min(24,cnt)
        lines.append(f"  {lbl:<10} {cnt:>5}  ({cnt/total*100:5.1f}%)  {bar}\n")

    txt.insert("1.0","".join(lines))
    txt.config(state="disabled")

    tk.Button(dialog, text="CLOSE", command=dialog.destroy,
              bg="#330A0A", fg=C["red"], font=FONTS["ui_sm"],
              relief="flat", bd=0, cursor="hand2", pady=10,
              activebackground="#551515").pack(fill="x", padx=12, pady=(0,12))

# ════════════════════════════════════════════════
# START
# ════════════════════════════════════════════════
redraw_canvas()
root.mainloop()

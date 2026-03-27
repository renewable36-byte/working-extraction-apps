import tkinter as tk
from tkinter import filedialog, messagebox
from pdf2image import convert_from_path
from PIL import Image, ImageTk, ImageFilter
import cv2
import numpy as np
import math
import os
from collections import Counter

# ────────────────────────────────────────────────
# CONFIG"
# ────────────────────────────────────────────────
POPPLER_PATH = r"C:\Users\dondo\Desktop\poppler-25.12.0\Library\bin"
MAX_FILES = 10
BG_COLOR = "#1e1e2f"

root = tk.Tk()
root.title("2D Multi-PDF / Image Counter - ECG Edition")
root.geometry("1400x950")
root.configure(bg=BG_COLOR)

# Globals
labels = ["IMP","LAP","HAP","SP","TP","T-OFF","SPAN","200PMT","100PMT",
          "50PMT","2WAY","3WAY","4WAY"]
color_values = ["#FF0000","#0000FF","#008000","#FFFF00","#FFA500","#800080",
                "#FF69B4","#00FFFF","#A52A2A","#4B0082","#00FF7F","#FFD700","#DC143C"]
label_to_color = dict(zip(labels, color_values))

selected_label = tk.StringVar(value=labels[0])
brush_radius = tk.DoubleVar(value=45.0)
zoom_factor = tk.DoubleVar(value=1.0)
crop_mode = tk.BooleanVar(value=False)
pan_mode = tk.BooleanVar(value=False)           # permanent pan toggle
eraser_mode = tk.BooleanVar(value=False)
voltage_mode = tk.StringVar(value="")           # "" = none, "HT", "LV"

pages = []
drag_data = {"mode": None, "x": 0, "y": 0}
selection_rect = None
sel_start = None
space_pan_active = False

# ────────────────────────────────────────────────
# LAYOUT
# ────────────────────────────────────────────────
main_content = tk.Frame(root, bg=BG_COLOR)
main_content.pack(fill="both", expand=True, padx=4, pady=4)

top_frame = tk.Frame(main_content, bg=BG_COLOR)
top_frame.pack(fill="x", pady=(4,2))

canvas_frame = tk.Frame(main_content, bg=BG_COLOR)
canvas_frame.pack(fill="both", expand=True, pady=(0,4))

canvas = tk.Canvas(canvas_frame, bg="#2e2e3f", highlightthickness=0)
canvas.pack(side="left", fill="both", expand=True)

v_scroll = tk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
v_scroll.pack(side="right", fill="y")

h_scroll = tk.Scrollbar(main_content, orient="horizontal", command=canvas.xview)
h_scroll.pack(side="bottom", fill="x")

canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

# ────────────────────────────────────────────────
# REDRAW
# ────────────────────────────────────────────────
def redraw_canvas():
    canvas.delete("all")
    z = zoom_factor.get()
    max_right = 800
    max_bottom = 800

    for p in pages:
        scaled_w = int(p['width'] * z)
        scaled_h = int(p['height'] * z)
        img = p['image'].resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
        p['tk_image'] = ImageTk.PhotoImage(img)
        canvas.create_image(p['x']*z, p['y']*z, anchor="nw", image=p['tk_image'])

        for ox, oy, lbl, r, vg in p['annotations']:
            x = (p['x'] + ox) * z
            y = (p['y'] + oy) * z
            col = label_to_color.get(lbl, "#888888")
            canvas.create_oval(x - r*z, y - r*z, x + r*z, y + r*z,
                               fill=col, outline=col)

        max_right = max(max_right, (p['x'] + p['width']) * z + 400)
        max_bottom = max(max_bottom, (p['y'] + p['height']) * z + 400)

    canvas.config(scrollregion=(0, 0, max_right, max_bottom))

# ────────────────────────────────────────────────
# LOAD FILE
# ────────────────────────────────────────────────
def load_file():
    if len(pages) >= MAX_FILES:
        messagebox.showwarning("Limit", f"Max {MAX_FILES} files")
        return

    path = filedialog.askopenfilename(filetypes=[("PDF / Images", "*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff")])
    if not path: return

    ext = os.path.splitext(path)[1].lower()

    try:
        im = None
        if ext == ".pdf":
            pages_list = convert_from_path(path, poppler_path=POPPLER_PATH, dpi=150, first_page=1, last_page=1)
            if pages_list:
                im = pages_list[0].convert("RGB")
        else:
            im = Image.open(path).convert("RGB")

        if im is None:
            messagebox.showerror("Error", "Could not load image")
            return

        # Normalize size
        target_long = 2400
        w, h = im.size
        if max(w, h) > target_long * 1.4 or max(w, h) < target_long * 0.5:
            ratio = target_long / max(w, h)
            im = im.resize((int(w * ratio), int(h * ratio)), Image.Resampling.LANCZOS)

        # Placement
        if pages:
            max_x = max(p['x'] + p['width'] for p in pages)
            max_y = max(p['y'] + p['height'] for p in pages)
            next_x = max_x + 100
            next_y = min(p['y'] for p in pages)
        else:
            next_x = 80
            next_y = 80

        if next_x > 4500:
            next_x = 80
            next_y = max_y + 150

        pages.append({
            'image': im,
            'tk_image': None,
            'x': next_x,
            'y': next_y,
            'width': im.width,
            'height': im.height,
            'annotations': [],
            'history': []
        })

        redraw_canvas()

        # Auto zoom adjustment
        if len(pages) >= 3:
            approx_w = sum(p['width'] for p in pages) * 1.15 + 300
            visible_w = canvas.winfo_width() or 1200
            new_z = max(0.45, visible_w / approx_w)
            zoom_factor.set(min(zoom_factor.get(), new_z))
            redraw_canvas()

    except Exception as e:
        messagebox.showerror("Error", str(e))

# ────────────────────────────────────────────────
# UTILITIES
# ────────────────────────────────────────────────
def sharpen_image():
    for p in pages:
        p['image'] = p['image'].filter(ImageFilter.SHARPEN)
    redraw_canvas()

def reset_view():
    zoom_factor.set(1.0)
    redraw_canvas()

def clear_marks():
    for p in pages:
        p['annotations'] = []
    redraw_canvas()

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
                dx, dy = x-cx, y-cy
                label = "IMP" if dx==0 and dy==0 else ("HAP" if abs(math.degrees(math.atan2(dy,dx)))>30 else "LAP")
                p['annotations'].append((x,y,label,r,None))
    redraw_canvas()
    messagebox.showinfo("Done","Auto counting complete")

# ────────────────────────────────────────────────
# DRAW / ERASE
# ────────────────────────────────────────────────
def place_or_erase(event):
    if crop_mode.get() or space_pan_active or pan_mode.get():
        return
    cx = canvas.canvasx(event.x)
    cy = canvas.canvasy(event.y)
    z = zoom_factor.get()
    for p in reversed(pages):
        page_left = p['x'] * z
        page_top = p['y'] * z
        page_right = page_left + p['width'] * z
        page_bottom = page_top + p['height'] * z
        if page_left <= cx <= page_right and page_top <= cy <= page_bottom:
            ox = (cx - page_left) / z
            oy = (cy - page_top) / z
            if not (0 <= ox < p['width'] and 0 <= oy < p['height']):
                continue
            if eraser_mode.get():
                closest = None
                min_dist = float('inf')
                hit_radius = brush_radius.get() + 14
                for i, (ax, ay, _, ar, _) in enumerate(p['annotations']):
                    dist = math.hypot(ox - ax, oy - ay)
                    if dist < hit_radius + ar and dist < min_dist:
                        min_dist = dist
                        closest = i
                if closest is not None:
                    del p['annotations'][closest]
                    redraw_canvas()
            else:
                label = selected_label.get()
                r = brush_radius.get()
                group = voltage_mode.get() or None
                p['annotations'].append((ox, oy, label, r, group))
                redraw_canvas()
            return

# ────────────────────────────────────────────────
# PANNING (Spacebar hold or Pan mode)
# ────────────────────────────────────────────────
def start_pan(event):
    canvas.scan_mark(event.x, event.y)

def motion_pan(event):
    canvas.scan_dragto(event.x, event.y, gain=1)

# ────────────────────────────────────────────────
# LEFT MOUSE / TOUCH EVENTS
# ────────────────────────────────────────────────
def start_left(event):
    global selection_rect, sel_start
    if space_pan_active or pan_mode.get():
        start_pan(event)
        drag_data["mode"] = "pan"
        return

    cx = canvas.canvasx(event.x)
    cy = canvas.canvasy(event.y)
    z = zoom_factor.get()

    if crop_mode.get():
        sel_start = (cx, cy)
        if selection_rect: canvas.delete(selection_rect)
        selection_rect = canvas.create_rectangle(cx, cy, cx, cy,
                                                 outline="#FF4081", width=2, dash=(5,3))
        drag_data["mode"] = "crop"
        return

    place_or_erase(event)

def motion_left(event):
    if drag_data.get("mode") == "pan" or space_pan_active or pan_mode.get():
        motion_pan(event)
    elif drag_data.get("mode") == "crop" and selection_rect:
        cx = canvas.canvasx(event.x)
        cy = canvas.canvasy(event.y)
        canvas.coords(selection_rect, sel_start[0], sel_start[1], cx, cy)

def release_left(event):
    global selection_rect, sel_start
    if drag_data.get("mode") == "crop":
        cx = canvas.canvasx(event.x)
        cy = canvas.canvasy(event.y)
        z = zoom_factor.get()
        x0, y0 = sel_start
        x1, y1 = cx, cy
        if abs(x1-x0) > 5 and abs(y1-y0) > 5:
            minx, maxx = min(x0,x1), max(x0,x1)
            miny, maxy = min(y0,y1), max(y0,y1)
            for p in reversed(pages):
                px0 = p["x"]*z
                py0 = p["y"]*z
                px1 = px0 + p["width"]*z
                py1 = py0 + p["height"]*z
                if px1 < minx or px0 > maxx or py1 < miny or py0 > maxy:
                    continue
                crop_x0 = max(0, int((minx - px0)/z))
                crop_y0 = max(0, int((miny - py0)/z))
                crop_x1 = min(p["width"], int((maxx - px0)/z))
                crop_y1 = min(p["height"], int((maxy - py0)/z))
                if crop_x1 <= crop_x0 or crop_y1 <= crop_y0: continue
                p['history'].append(p['image'].copy())
                p["image"] = p["image"].crop((crop_x0, crop_y0, crop_x1, crop_y1))
                p["width"], p["height"] = p["image"].size
                p["annotations"] = [(x-crop_x0, y-crop_y0, l, r, g)
                                    for x,y,l,r,g in p["annotations"]
                                    if crop_x0 <= x <= crop_x1 and crop_y0 <= y <= crop_y1]
                p["x"] += crop_x0   # FIXED: was / z before
                p["y"] += crop_y0
                redraw_canvas()
                break
        if selection_rect:
            canvas.delete(selection_rect)
        selection_rect = None
        sel_start = None
    drag_data["mode"] = None

canvas.bind("<Button-1>", start_left)
canvas.bind("<B1-Motion>", motion_left)
canvas.bind("<ButtonRelease-1>", release_left)

# ────────────────────────────────────────────────
# SPACEBAR TEMPORARY PAN (great for touch!)
# ────────────────────────────────────────────────
def on_space_press(event):
    global space_pan_active
    space_pan_active = True
    start_pan(event)

def on_space_release(event):
    global space_pan_active
    space_pan_active = False

root.bind("<KeyPress-space>", on_space_press)
root.bind("<KeyRelease-space>", on_space_release)

# ────────────────────────────────────────────────
# MOUSE WHEEL / TOUCHPAD SCROLL
# ────────────────────────────────────────────────
def on_mouse_wheel(event):
    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

def on_shift_wheel(event):
    canvas.xview_scroll(int(-1 * (event.delta / 120)), "units")

canvas.bind("<MouseWheel>", on_mouse_wheel)
canvas.bind("<Shift-MouseWheel>", on_shift_wheel)

# ────────────────────────────────────────────────
# RIGHT MOUSE – MOVE INDIVIDUAL PAGE
# ────────────────────────────────────────────────
def on_right_press(event):
    cx = canvas.canvasx(event.x)
    cy = canvas.canvasy(event.y)
    z = zoom_factor.get()
    for p in reversed(pages):
        px = p['x'] * z
        py = p['y'] * z
        pw = p['width'] * z
        ph = p['height'] * z
        if px <= cx <= px + pw and py <= cy <= py + ph:
            pages.remove(p)
            pages.append(p)  # bring to front
            drag_data.update({
                "page": p,
                "mode": "move_page",
                "x": cx - px,
                "y": cy - py
            })
            redraw_canvas()
            return

def on_right_motion(event):
    if drag_data.get("mode") == "move_page" and drag_data.get("page"):
        cx = canvas.canvasx(event.x)
        cy = canvas.canvasy(event.y)
        z = zoom_factor.get()
        p = drag_data["page"]
        p["x"] = (cx - drag_data["x"]) / z
        p["y"] = (cy - drag_data["y"]) / z
        redraw_canvas()

def on_right_release(event):
    if drag_data.get("mode") == "move_page":
        drag_data["page"] = None
        drag_data["mode"] = None

canvas.bind("<Button-3>", on_right_press)
canvas.bind("<B3-Motion>", on_right_motion)
canvas.bind("<ButtonRelease-3>", on_right_release)

# ────────────────────────────────────────────────
# TOOLBAR
# ────────────────────────────────────────────────
def make_btn(text, cmd, bg):
    tk.Button(top_frame, text=text, command=cmd, bg=bg, fg="white",
              font=("Segoe UI",9,"bold"), relief="flat", padx=8, pady=4)\
        .pack(side="left", padx=3)

make_btn("Load PDF/Image", load_file, "#1976D2")
make_btn("Sharpen", sharpen_image, "#673AB7")
make_btn("Reset View", reset_view, "#FF9800")
make_btn("Clear Marks", clear_marks, "#F44336")
make_btn("Auto Count", auto_count_circles, "#00BFA5")

def toggle_crop():
    crop_mode.set(not crop_mode.get())
    crop_btn.config(text="Crop ON" if crop_mode.get() else "Crop OFF",
                    bg="#E91E63" if crop_mode.get() else "#616161")

crop_btn = tk.Button(top_frame, text="Crop OFF", command=toggle_crop,
                     bg="#616161", fg="white", font=("Segoe UI",9,"bold"), relief="flat", padx=8, pady=4)
crop_btn.pack(side="left", padx=3)

def toggle_pan():
    pan_mode.set(not pan_mode.get())
    pan_btn.config(text="Pan ON" if pan_mode.get() else "Pan OFF",
                   bg="#2196F3" if pan_mode.get() else "#616161")

pan_btn = tk.Button(top_frame, text="Pan OFF", command=toggle_pan,
                    bg="#616161", fg="white", font=("Segoe UI",9,"bold"), relief="flat", padx=8, pady=4)
pan_btn.pack(side="left", padx=3)

def toggle_eraser():
    eraser_mode.set(not eraser_mode.get())
    eraser_btn.config(text="ERASER ON" if eraser_mode.get() else "ERASER OFF",
                      bg="#FF5722" if eraser_mode.get() else "#616161")

eraser_btn = tk.Button(top_frame, text="ERASER OFF", command=toggle_eraser,
                       bg="#616161", fg="white", font=("Segoe UI",9,"bold"), relief="flat", padx=8, pady=4)
eraser_btn.pack(side="left", padx=3)

# Voltage modes
def set_voltage_mode(mode):
    if voltage_mode.get() == mode:
        voltage_mode.set("")
    else:
        voltage_mode.set(mode)
    ht_btn.config(text="⚡ HT" if voltage_mode.get() == "HT" else "HT",
                  fg="#FFCA28" if voltage_mode.get() == "HT" else "white",
                  font=("Segoe UI", 10, "bold" if voltage_mode.get() == "HT" else "normal"),
                  relief="sunken" if voltage_mode.get() == "HT" else "raised")
    lv_btn.config(text="⚡ LV" if voltage_mode.get() == "LV" else "LV",
                  fg="#42A5F5" if voltage_mode.get() == "LV" else "white",
                  font=("Segoe UI", 10, "bold" if voltage_mode.get() == "LV" else "normal"),
                  relief="sunken" if voltage_mode.get() == "LV" else "raised")

ht_btn = tk.Button(top_frame, text="HT", command=lambda: set_voltage_mode("HT"),
                   bg="#424242", fg="white", font=("Segoe UI",10), relief="raised", padx=10, pady=4)
ht_btn.pack(side="left", padx=4)

lv_btn = tk.Button(top_frame, text="LV", command=lambda: set_voltage_mode("LV"),
                   bg="#424242", fg="white", font=("Segoe UI",10), relief="raised", padx=10, pady=4)
lv_btn.pack(side="left", padx=4)

# ────────────────────────────────────────────────
# CONTROLS – zoom, brush, palette
# ────────────────────────────────────────────────
controls_frame = tk.Frame(main_content, bg=BG_COLOR)
controls_frame.pack(fill="x", pady=4)

zoom_frame = tk.Frame(controls_frame, bg=BG_COLOR)
zoom_frame.pack(fill="x", pady=2)
tk.Label(zoom_frame, text="Zoom:", bg=BG_COLOR, fg="white").pack(side="left", padx=5)
zoom_label = tk.Label(zoom_frame, text="100%", bg=BG_COLOR, fg="white")
zoom_label.pack(side="left", padx=6)
tk.Button(zoom_frame, text="➖", command=lambda: [zoom_factor.set(max(0.05, zoom_factor.get()/1.25)), redraw_canvas()],
          bg="#424242", fg="white", width=3).pack(side="left", padx=2)
tk.Button(zoom_frame, text="➕", command=lambda: [zoom_factor.set(min(6.0, zoom_factor.get()*1.25)), redraw_canvas()],
          bg="#424242", fg="white", width=3).pack(side="left", padx=2)

def update_zoom_label(*_):
    zoom_label.config(text=f"{int(zoom_factor.get()*100)}%")
zoom_factor.trace_add("write", update_zoom_label)

brush_frame = tk.Frame(controls_frame, bg=BG_COLOR)
brush_frame.pack(fill="x", pady=2)
tk.Label(brush_frame, text="Brush radius:", bg=BG_COLOR, fg="white").pack(side="left", padx=5)
tk.Scale(brush_frame, from_=5, to=100, orient="horizontal", variable=brush_radius, length=220).pack(side="left", padx=5)
brush_val_label = tk.Label(brush_frame, text="45.0 px", bg=BG_COLOR, fg="#4CAF50",
                           font=("Segoe UI",10,"bold"), width=8)
brush_val_label.pack(side="left", padx=8)

def update_brush_label(*args):
    brush_val_label.config(text=f"{brush_radius.get():.1f} px")
brush_radius.trace_add("write", update_brush_label)

# Palette
palette_canvas = tk.Canvas(controls_frame, bg=BG_COLOR, height=80, highlightthickness=0)
palette_canvas.pack(fill="x", pady=4)
palette_scroll_frame = tk.Frame(palette_canvas, bg=BG_COLOR)
palette_canvas.create_window((0,0), window=palette_scroll_frame, anchor="nw")

def update_scrollregion(event=None):
    palette_canvas.config(scrollregion=palette_canvas.bbox("all"))
palette_scroll_frame.bind("<Configure>", update_scrollregion)

palette_items = {}
def select_label(lbl):
    selected_label.set(lbl)
    for l, (circ, lab) in palette_items.items():
        if l == lbl:
            circ.config(highlightthickness=4, highlightbackground="white")
            lab.config(fg="white", font=("Segoe UI",9,"bold"))
        else:
            circ.config(highlightthickness=1, highlightbackground="#555")
            lab.config(fg="#bbb", font=("Segoe UI",8))

for lbl in labels:
    col = label_to_color.get(lbl, "#888888")
    f = tk.Frame(palette_scroll_frame, bg=BG_COLOR)
    f.pack(side="left", padx=5, pady=6)
    circ = tk.Canvas(f, width=32, height=32, bg=BG_COLOR, highlightthickness=1, highlightbackground="#555")
    circ.create_oval(4,4,28,28, fill=col, outline="#222")
    circ.pack()
    lab = tk.Label(f, text=lbl, bg=BG_COLOR, fg="#bbb", font=("Segoe UI",8))
    lab.pack()
    circ.bind("<Button-1>", lambda e,l=lbl: select_label(l))
    lab.bind("<Button-1>", lambda e,l=lbl: select_label(l))
    palette_items[lbl] = (circ, lab)

select_label(labels[0])

# ────────────────────────────────────────────────
# SHOW COUNTS
# ────────────────────────────────────────────────
stats_btn = tk.Button(controls_frame, text="Show Counts", command=lambda: show_counts(),
                      bg="#4CAF50", fg="white", font=("Segoe UI",10,"bold"), relief="flat", padx=12, pady=8)
stats_btn.pack(pady=10)

def show_counts():
    if not pages:
        messagebox.showinfo("Counts", "No pages loaded")
        return
    annotations = [ann for p in pages for ann in p['annotations']]
    if not annotations:
        messagebox.showinfo("Counts", "No marks placed yet")
        return
    total = len(annotations)
    by_label = Counter(ann[2] for ann in annotations)
    ht_marks = [ann for ann in annotations if ann[4] == "HT"]
    lv_marks = [ann for ann in annotations if ann[4] == "LV"]
    ht_count = len(ht_marks)
    lv_count = len(lv_marks)
    ht_by_label = Counter(ann[2] for ann in ht_marks)
    lv_by_label = Counter(ann[2] for ann in lv_marks)
    lines = []
    lines.append(f"Total marks: {total}")
    lines.append("─" * 45)
    if ht_count > 0:
        lines.append(f"High Tension (HT): {ht_count} ({ht_count/total*100:4.1f}%)")
        for lbl, cnt in sorted(ht_by_label.items()):
            lines.append(f" {lbl:>6} : {cnt:3d}")
        lines.append("")
    if lv_count > 0:
        lines.append(f"Low Voltage (LV): {lv_count} ({lv_count/total*100:4.1f}%)")
        for lbl, cnt in sorted(lv_by_label.items()):
            lines.append(f" {lbl:>6} : {cnt:3d}")
        lines.append("")
    lines.append("All marks by type:")
    for lbl in sorted(by_label):
        cnt = by_label[lbl]
        lines.append(f"{lbl:>8} : {cnt:3d} ({cnt/total*100:5.1f}%)")
    text_content = "\n".join(lines)

    dialog = tk.Toplevel(root)
    dialog.title("Mark Counts")
    dialog.geometry("580x680")
    dialog.configure(bg=BG_COLOR)
    dialog.transient(root)
    dialog.grab_set()
    text_frame = tk.Frame(dialog, bg=BG_COLOR)
    text_frame.pack(fill="both", expand=True, padx=15, pady=15)
    text_widget = tk.Text(text_frame, wrap="word", font=("Consolas", 11),
                          bg="#2e2e3f", fg="#AED581", insertbackground="white")
    text_widget.pack(side="left", fill="both", expand=True)
    scrollbar = tk.Scrollbar(text_frame, command=text_widget.yview)
    scrollbar.pack(side="right", fill="y")
    text_widget.config(yscrollcommand=scrollbar.set)
    text_widget.insert("1.0", text_content)
    text_widget.config(state="disabled")
    tk.Button(dialog, text="Close", command=dialog.destroy,
              bg="#F44336", fg="white", font=("Segoe UI",10,"bold"),
              padx=20, pady=8).pack(pady=15)

# ────────────────────────────────────────────────
# SHORTCUTS
# ────────────────────────────────────────────────
def undo_crop(event=None):
    for p in reversed(pages):
        if p.get('history'):
            p['image'] = p['history'].pop()
            p['width'], p['height'] = p['image'].size
            redraw_canvas()
            messagebox.showinfo("Undo", "Crop undone")
            return
    messagebox.showinfo("Undo", "No crop to undo")

root.bind("<Control-z>", undo_crop)

def on_key(e):
    c = e.char.lower()
    if c == 'c': toggle_crop()
    if c == 'e': toggle_eraser()
    if c == 'p': toggle_pan()

root.bind("<Key>", on_key)

# ────────────────────────────────────────────────
# START
# ────────────────────────────────────────────────
redraw_canvas()
root.mainloop()
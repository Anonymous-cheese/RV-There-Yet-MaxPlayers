"""Colors and stretchable controls shared by the RV configuration window."""
import tkinter as tk
from tkinter import ttk

BACKGROUND = "#12191d"
FIELD = "#0b1115"
TEXT = "#f1f5f2"
MUTED = "#adbcc1"
ACCENT = "#c1f58b"
WARN = "#ffcb80"
CARD = "#1e2a2f"


def rounded_tile(root, fill, edge):
    size, radius = 21, 7
    image = tk.PhotoImage(master=root, width=size, height=size)
    image.put(BACKGROUND, to=(0, 0, size, size))
    for y in range(size):
        for x in range(size):
            dx = max(radius - x, x - (size - radius - 1), 0)
            dy = max(radius - y, y - (size - radius - 1), 0)
            distance = dx * dx + dy * dy
            if distance <= radius * radius:
                border = min(x, y, size - x - 1, size - y - 1) == 0 or distance > (radius - 1) ** 2
                image.put(edge if border else fill, (x, y))
    return image


def configure_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    root.option_add("*Font", "{Segoe UI} 10")
    images = []

    def image(fill, edge):
        result = rounded_tile(root, fill, edge)
        images.append(result)
        return result

    def box(name, normal, states=(), child=None):
        element = name + ".surface"
        style.element_create(element, "image", normal, *states, border=8, sticky="nsew")
        options = {"sticky": "nsew"}
        if child:
            options["children"] = [("Button.padding", {"sticky": "nsew", "children": [(child, {"sticky": ""})]})]
        style.layout(name, [(element, options)])

    normal = image("#28343b", "#3a494f")
    selected = image(ACCENT, ACCENT)
    focused = image("#28343b", "#deefdf")
    selected_focus = image(ACCENT, "#ffffff")
    disabled = image("#242d31", "#344047")
    for name, tile, fg in (("Secondary.TButton", normal, TEXT), ("Primary.TButton", selected, BACKGROUND)):
        box(name, tile, (("disabled", disabled), ("focus", selected_focus if fg == BACKGROUND else focused),
                         ("active", selected_focus if fg == BACKGROUND else focused)), "Button.label")
        style.configure(name, foreground=fg, padding=(15, 10), anchor="center", font=("Segoe UI", 10, "bold"))
        style.map(name, foreground=[("disabled", "#859399")])
    box("Count.TRadiobutton", image("#202b31", "#3c4a51"),
        (("selected", "focus", selected_focus), ("selected", selected), ("focus", focused), ("active", focused)), "Radiobutton.label")
    style.configure("Count.TRadiobutton", foreground=TEXT, padding=(4,10), anchor="center", font=("Segoe UI", 11, "bold"))
    style.map("Count.TRadiobutton", foreground=[("selected", BACKGROUND)])
    box("Card.TFrame", image(CARD, CARD))
    box("Field.TFrame", image(FIELD,"#303f46"))
    return images

"""The Wario Land 3 Adjuster: a window, opened from the Archipelago
Launcher, that changes cosmetic choices in a patch file (.apwl3) after
the seed has been generated: the music, Wario's colours and the
enemies' colours.

Every place a song plays (each level by day and by night, the bosses,
the fanfares, the transformations, golf, the overworld, the menus, the
scenes and the ending) is a row with the song it has,
a dropdown of the songs it can have - grouped by game - a button that
picks another at random and one that plays it (song_preview.py). Saving writes the choices back into the
patch; the next time the patch is opened the ROM is built with them.
Nothing about the items or the logic is touched.

A second tab has Wario's two colours, with a picture of him in them
drawn from the player's own ROM (wario_adjust.py).

A third tab lists the enemies and moving objects, each with its three
colours to change; a boss made of several parts is one entry
(enemy_adjust.py).

The work is done by music_adjust.py, wario_adjust.py and enemy_adjust.py;
this file is only the window.
"""
import os
import random
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from . import enemy_adjust as ea
from . import level_adjust as la
from . import music_adjust as ma
from . import overworld_adjust as oa
from . import song_preview
from . import wario_adjust as wa

PREVIEW_SECONDS = 20.0
WARIO_ZOOM = 7                 # screen pixels to one of Wario's
WARIO_BACK = "#7fb0e0"         # what is behind him in the picture
ENEMY_ZOOM = 4
MAP_ZOOM = 2
LEVEL_ZOOM = 2                 # and to one of a room's

TITLE = "Wario Land 3 Adjuster"
CHANGED = "#0a58ca"


class SongDropdown:
    """The list that opens under a row's dropdown: Wario Land 3's own song,
    then each game's name in bold with its songs below it. Typing in the
    box at the top narrows the list."""

    def __init__(self, app: "Adjuster", place, anchor: tk.Widget):
        self.app, self.place = app, place
        self.choices: dict = {}        # tree item -> choice
        top = self.top = tk.Toplevel(app.root)
        top.overrideredirect(True)
        top.configure(borderwidth=1, relief="solid")
        self.search = tk.StringVar()
        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=2, pady=2)
        self.play_button = ttk.Button(bar, text="Play", width=6, command=self.play)
        self.play_button.pack(side="right", padx=(4, 0))
        entry = self.entry = ttk.Entry(bar, textvariable=self.search)
        entry.pack(side="left", fill="x", expand=True)
        frame = ttk.Frame(top)
        frame.pack(fill="both", expand=True)
        tree = self.tree = ttk.Treeview(frame, show="tree", selectmode="browse", height=16)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        tree.column("#0", width=max(anchor.winfo_width() - 20, 340))
        tree.tag_configure("game", font=app.bold)
        self.fill()
        self.search.trace_add("write", lambda *a: self.fill())
        tree.bind("<ButtonRelease-1>", self.click)
        for widget in (entry, tree):
            widget.bind("<Return>", lambda e: self.pick(self.current()))
            widget.bind("<Escape>", lambda e: self.close())
        entry.bind("<Down>", lambda e: self.move(1))
        entry.bind("<Up>", lambda e: self.move(-1))
        top.bind("<FocusOut>", lambda e: top.after(1, self.check_focus))
        top.update_idletasks()
        x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height()
        height = top.winfo_reqheight()
        if y + height > top.winfo_screenheight() - 40:        # no room below: open upwards
            y = max(0, anchor.winfo_rooty() - height)
        top.geometry("+%d+%d" % (x, y))
        entry.focus_force()

    def fill(self):
        tree = self.tree
        tree.delete(*tree.get_children())
        self.choices = {}
        words = self.search.get().lower().split()
        current = self.app.plan.get(self.place)
        show = None
        if not words:
            item = tree.insert("", "end", text=ma.OWN)
            self.choices[item] = None
            if current is None:
                show = item
        game_now = None
        for choice in ma.candidates(self.place, self.app.games(), self.app.every_kind.get()):
            game, song = choice
            name = ma.song_name(game, song)
            title = ma.GAMES[game][0]
            if not all(word in (title + " " + name).lower() for word in words):
                continue
            if game != game_now:
                game_now = game
                tree.insert("", "end", text=title, tags=("game",))
            item = tree.insert("", "end", text="    " + name)
            self.choices[item] = choice
            if choice == current:
                show = item
        if show is None and words:
            show = next(iter(self.choices), None)
        if show is not None:
            tree.selection_set(show)
            tree.see(show)

    def current(self):
        picked = self.tree.selection()
        return picked[0] if picked else None

    def move(self, step: int):
        """the selection up or down a song, past the games' names"""
        items = [i for i in self.tree.get_children() if i in self.choices]
        if not items:
            return "break"
        now = self.current()
        at = items.index(now) + step if now in items else 0
        at = max(0, min(len(items) - 1, at))
        self.tree.selection_set(items[at])
        self.tree.see(items[at])
        return "break"

    def click(self, event):
        self.pick(self.tree.identify_row(event.y))

    def play(self):
        """hear the highlighted song without choosing it"""
        item = self.current()
        if item in self.choices:
            self.app.preview(self.place, self.choices[item], self.play_button)

    def pick(self, item):
        if item not in self.choices:      # a game's name, or nothing
            return
        choice = self.choices[item]
        self.close()
        self.app.assign(self.place, choice)

    def check_focus(self):
        try:
            focus = self.top.focus_get()
        except KeyError:
            focus = None
        if focus is None or not str(focus).startswith(str(self.top)):
            self.close()

    def close(self):
        if self.app.dropdown is self:
            self.app.dropdown = None
        if self.app.sound_button is self.play_button:
            self.app.stop_preview()
        try:
            self.top.destroy()
        except tk.TclError:
            pass


class BlacklistWindow:
    """The songs the Randomize buttons never pick: every song by game,
    with a mark on the ones that are out. A click on a song puts it out
    or back in. Kept between sessions (music_adjust.save_blacklist)."""
    IN, OUT = "      ", "  X   "

    def __init__(self, app: "Adjuster"):
        self.app = app
        self.songs: dict = {}          # tree item -> (game, song)
        top = self.top = tk.Toplevel(app.root)
        top.title("Blacklist: songs never picked at random")
        top.geometry("460x560")
        top.transient(app.root)
        ttk.Label(top, padding=(8, 8, 8, 2), wraplength=440, justify="left", text=
                  "Click a song to keep the Randomize buttons from ever picking it. "
                  "You can still choose it yourself from a dropdown.").pack(fill="x")
        row = ttk.Frame(top, padding=(8, 2))
        row.pack(fill="x")
        ttk.Label(row, text="Search").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *a: self.fill())
        ttk.Entry(row, textvariable=self.search).pack(side="left", fill="x", expand=True, padx=(6, 0))
        frame = ttk.Frame(top, padding=(8, 2))
        frame.pack(fill="both", expand=True)
        tree = self.tree = ttk.Treeview(frame, show="tree", selectmode="none")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        tree.tag_configure("game", font=app.bold)
        tree.tag_configure("out", foreground="#b02a37")
        tree.bind("<ButtonRelease-1>", self.click)
        bottom = ttk.Frame(top, padding=8)
        bottom.pack(fill="x")
        self.count = tk.StringVar()
        ttk.Label(bottom, textvariable=self.count).pack(side="left")
        ttk.Button(bottom, text="Close", command=self.close).pack(side="right")
        ttk.Button(bottom, text="Clear the blacklist", command=self.clear).pack(side="right", padx=6)
        top.protocol("WM_DELETE_WINDOW", self.close)
        self.fill()

    def fill(self):
        tree = self.tree
        tree.delete(*tree.get_children())
        self.songs = {}
        words = self.search.get().lower().split()
        game_now = None
        for choice in ma.all_songs():
            game, song = choice
            name, title = ma.song_name(game, song), ma.GAMES[game][0]
            if not all(word in (title + " " + name).lower() for word in words):
                continue
            if game != game_now:
                game_now = game
                tree.insert("", "end", text=title, tags=("game",))
            out = choice in self.app.banned
            item = tree.insert("", "end", text=(self.OUT if out else self.IN) + name, tags=("out",) if out else ())
            self.songs[item] = choice
        n = len(self.app.banned)
        self.count.set("%d song%s on the blacklist" % (n, "" if n == 1 else "s"))

    def click(self, event):
        self.toggle(self.tree.identify_row(event.y))

    def toggle(self, item):
        if item not in self.songs:
            return
        self.app.ban(self.songs[item], self.songs[item] not in self.app.banned)
        at = self.tree.yview()[0]
        self.fill()
        self.tree.yview_moveto(at)

    def clear(self):
        if self.app.banned and messagebox.askyesno(TITLE, "Take every song off the blacklist?", parent=self.top):
            self.app.banned.clear()
            self.app.store_blacklist()
            self.fill()

    def close(self):
        self.app.blacklist_window = None
        self.top.destroy()


class Adjuster:
    def __init__(self, root: tk.Tk, patch_path: str = ""):
        self.root = root
        self.path = ""
        self.files: dict = {}
        self.original: dict = {}       # the plan in the patch as opened
        self.plan: dict = {}           # the plan as changed here
        self.places = ma.places()
        self.roms = ma.rom_paths()
        self.rng = random.Random()
        self.dropdown = None           # the SongDropdown that is open
        self.blacklist_window = None
        self.banned = ma.load_blacklist()   # the songs Randomize never picks
        self.buttons: dict = {}        # place -> its dropdown button, Randomize and Play
        self.base = None               # the patch's ROM without seed data, for the preview
        self.sounds: dict = {}         # (place or None, choice) -> the WAV of a song heard before
        self.sound_job = 0             # counts the previews asked for: an older one gives up
        self.sound_button = None       # the Play button that says Stop now
        self.sound_end = None          # the timer that turns it back
        self.colours = {part: None for part in wa.PARTS}    # Wario's, as changed here
        self.colours_original = dict(self.colours)          # and as in the patch opened
        self.wario_widgets: dict = {}  # part -> its colour patch, text and buttons
        self.wario_image = None
        self.enemies: list = []        # the patch's enemies (enemy_adjust.survey): entries of one or more parts
        self.enemy_by_item: dict = {}  # row of the list -> entry
        self.enemy_custom: dict = {}   # enemy key -> the palette chosen here
        self.enemy_custom_original: dict = {}
        self.enemy_seed: dict = {}     # palette offset -> what the seed's own shuffle makes of it
        self.enemy_now = None          # the enemy on show
        self.enemy_thumbs: dict = {}   # entry name -> its small picture (kept alive here)
        self.enemy_image = None
        self.levels: list = []         # the patch's levels (level_adjust.survey)
        self.level_by_item: dict = {}  # row of the list -> level
        self.level_custom: dict = {}   # level index -> the tint chosen here
        self.level_custom_original: dict = {}
        self.level_seed: dict = {}     # room palette -> the tint of the seed's own shuffle
        self.level_now = None          # the level on show
        self.level_room = 0            # which of its rooms
        self.level_image = None
        self.level_draw = None         # the timer of a picture waiting to be drawn
        self.level_setting = False     # the sliders are being set from here, not moved
        self.map_custom: dict = {}     # side of the overworld map (0-3) -> the look chosen here
        self.map_custom_original: dict = {}
        self.map_seeded = None         # the overworld's palettes as the seed makes them
        self.map_now = None            # the side on show
        self.map_image = None
        self.map_draw = None
        try:
            self.wario_rom = wa.wario_rom()
        except Exception:              # no ROM set: the colours can be chosen, without the picture
            self.wario_rom = None
        self.bold = tkfont.nametofont("TkDefaultFont").copy()
        self.bold.configure(weight="bold")
        root.title(TITLE)
        try:                           # the window's picture; without it the window is as before
            import base64
            import pkgutil
            self.icon = tk.PhotoImage(data=base64.b64encode(pkgutil.get_data(__package__, "data/adjuster_icon.png")))
            root.iconphoto(True, self.icon)
        except Exception:
            self.icon = None
        root.geometry("1180x800")
        root.minsize(720, 420)
        style = ttk.Style(root)
        style.configure("Song.TMenubutton", anchor="w")
        style.configure("Changed.TMenubutton", anchor="w", foreground=CHANGED)
        self._build()
        if patch_path and os.path.isfile(patch_path):
            self.open(patch_path)

    def games(self) -> list:
        """the games a song can come from: the ones whose ROM is set"""
        return [g for g, p in self.roms.items() if p]

    # ------------------------------------------------------------ layout
    def _build(self):
        top = ttk.Frame(self.root, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        ttk.Button(top, text="Open patch...", command=self.ask_open).pack(side="left")
        self.path_text = tk.StringVar(value="No patch open. Open the .apwl3 file of your seed (made with %s or newer)." % ma.NEEDS)
        ttk.Label(top, textvariable=self.path_text).pack(side="left", padx=8)

        book = ttk.Notebook(self.root)
        book.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        music = ttk.Frame(book)
        book.add(music, text="  Music  ")
        wario = ttk.Frame(book, padding=16)
        book.add(wario, text="  Wario's Colors  ")
        enemies = ttk.Frame(book, padding=12)
        book.add(enemies, text="  Enemies  ")
        book.bind("<<NotebookTabChanged>>", lambda e: self.dropdown and self.dropdown.close())
        levels = ttk.Frame(book, padding=12)
        book.add(levels, text="  Levels  ")
        self._build_wario(wario)
        self._build_enemies(enemies)
        self._build_levels(levels)
        overworld = ttk.Frame(book, padding=12)
        book.add(overworld, text="  Map  ")
        self._build_map(overworld)

        have = [ma.GAMES[g][0] for g, p in self.roms.items() if p]
        lack = [ma.GAMES[g][0] for g, p in self.roms.items() if not p]
        text = "Songs can come from: " + (", ".join(have) if have else "no game")
        if lack:
            text += ".   No ROM found for: " + ", ".join(lack)
        ttk.Label(music, text=text, padding=(8, 6, 8, 4), wraplength=850, justify="left").pack(fill="x")

        tools = ttk.Frame(music, padding=(8, 0, 8, 4))
        tools.pack(fill="x")
        self.random_all = ttk.Button(tools, text="Randomize all", command=self.randomize_all, state="disabled")
        self.random_all.pack(side="left")
        self.undo_all = ttk.Button(tools, text="Undo all changes", command=self.revert_all, state="disabled")
        self.undo_all.pack(side="left", padx=6)
        ttk.Button(tools, text="Blacklist...", command=self.open_blacklist).pack(side="left")
        self.every_kind = tk.BooleanVar(value=False)
        ttk.Checkbutton(tools, text="List songs of every kind, not only the ones meant for each place",
                        variable=self.every_kind).pack(side="left", padx=6)
        limits = ttk.Frame(music, padding=(8, 0, 8, 4))
        limits.pack(fill="x")
        ttk.Label(limits, text="Randomize all:").pack(side="left")
        self.no_vanilla = tk.BooleanVar(value=False)
        ttk.Checkbutton(limits, text="No Vanilla Music (no place keeps its own song)",
                        variable=self.no_vanilla).pack(side="left", padx=6)
        self.no_wl3 = tk.BooleanVar(value=False)
        ttk.Checkbutton(limits, text="No WL3 Music (only other games' songs)",
                        variable=self.no_wl3).pack(side="left", padx=6)

        # the rows, in a frame that scrolls
        outer = ttk.Frame(music)
        outer.pack(fill="both", expand=True, padx=8, pady=4)
        canvas = self.canvas = tk.Canvas(outer, highlightthickness=0)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        rows = self.rows = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=rows, anchor="nw")
        rows.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        self.root.bind_all("<MouseWheel>", self.wheel)
        rows.columnconfigure(1, weight=1)
        line, group_now = 0, None
        for place, group, name in self.places:
            if group != group_now:
                group_now = group
                ttk.Label(rows, text=group, font=self.bold).grid(row=line, column=0, columnspan=4, sticky="w",
                                                                 pady=(10 if line else 0, 2))
                line += 1
            ttk.Label(rows, text=name).grid(row=line, column=0, sticky="w", padx=(12, 8), pady=1)
            button = ttk.Menubutton(rows, text="", style="Song.TMenubutton", state="disabled")
            button.grid(row=line, column=1, sticky="ew", pady=1)
            button.bind("<Button-1>", lambda e, place=place: self.open_dropdown(place))
            button.bind("<Button-3>", lambda e, place=place: self.row_menu(e, place))
            rnd = ttk.Button(rows, text="Randomize", width=10, state="disabled",
                             command=lambda place=place: self.randomize(place))
            rnd.grid(row=line, column=2, padx=(6, 0), pady=1)
            play = ttk.Button(rows, text="Play", width=6, state="disabled")
            play.configure(command=lambda place=place, play=play: self.preview(place, self.plan.get(place), play))
            play.grid(row=line, column=3, padx=(4, 4), pady=1)
            self.buttons[place] = (button, rnd, play)
            line += 1

        bottom = ttk.Frame(self.root, padding=8)
        bottom.pack(fill="x")
        self.save_button = ttk.Button(bottom, text="Save", command=self.save, state="disabled")
        self.save_button.pack(side="left")
        self.save_as_button = ttk.Button(bottom, text="Save as...", command=self.save_as, state="disabled")
        self.save_as_button.pack(side="left", padx=6)
        self.status = tk.StringVar()
        ttk.Label(bottom, textvariable=self.status).pack(side="left", padx=8)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_wario(self, tab):
        left = ttk.Frame(tab)
        left.pack(side="left", anchor="n")
        self.wario_canvas = tk.Canvas(left, width=(wa.WIDTH + 8) * WARIO_ZOOM, height=(wa.HEIGHT + 8) * WARIO_ZOOM,
                                      background=WARIO_BACK, highlightthickness=1, highlightbackground="#555555")
        self.wario_canvas.pack()
        if self.wario_rom is None:
            ttk.Label(left, wraplength=220, justify="left", text=
                      "No picture: your Wario Land 3 ROM was not found (host.yaml).").pack(pady=6)
        right = ttk.Frame(tab, padding=(20, 0, 0, 0))
        right.pack(side="left", anchor="n", fill="x", expand=True)
        ttk.Label(right, wraplength=520, justify="left", text=
                  "Wario is drawn in three colors: a light one, a dark one and his skin. "
                  "The light and the dark one can be changed. His transformations use the same "
                  "two colors.").grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 12))
        for line, part in enumerate(wa.PARTS, start=1):
            ttk.Label(right, text=wa.PART_NAMES[part], font=self.bold).grid(row=line * 2 - 1, column=0, columnspan=6,
                                                                            sticky="w", pady=(8, 2))
            patch = tk.Label(right, width=5, relief="solid", borderwidth=1)
            patch.grid(row=line * 2, column=0, sticky="w", padx=(12, 8))
            text = ttk.Label(right, width=18)
            text.grid(row=line * 2, column=1, sticky="w")
            buttons = [ttk.Button(right, text="Choose...", state="disabled",
                                  command=lambda part=part: self.choose_colour(part)),
                       ttk.Button(right, text="Randomize", state="disabled",
                                  command=lambda part=part: self.set_colour(part, wa.random_colour(part, self.rng))),
                       ttk.Button(right, text="The game's own", state="disabled",
                                  command=lambda part=part: self.set_colour(part, None))]
            for column, button in enumerate(buttons, start=2):
                button.grid(row=line * 2, column=column, padx=3)
            patch.bind("<Button-1>", lambda e, part=part: self.choose_colour(part))
            self.wario_widgets[part] = (patch, text, buttons)
        both = self.wario_both = ttk.Button(right, text="Randomize both", state="disabled", command=lambda: [
            self.set_colour(part, wa.random_colour(part, self.rng)) for part in wa.PARTS])
        both.grid(row=9, column=0, columnspan=3, sticky="w", pady=(18, 0), padx=(12, 0))
        self.show_wario()

    def choose_colour(self, part: str):
        if not self.path:
            return
        now = self.colours.get(part)
        # Tk's own colour dialog, asked for directly: the Archipelago install
        # leaves tkinter.colorchooser out
        options = ["-parent", self.root, "-title", wa.PART_NAMES[part]]
        if now:
            options += ["-initialcolor", wa.hex_text(now)]
        picked = str(self.root.tk.call("tk_chooseColor", *options))
        if picked:
            self.set_colour(part, wa.as_shown([c >> 8 for c in self.root.winfo_rgb(picked)]))

    def set_colour(self, part: str, colour):
        self.colours[part] = colour
        self.show_wario()
        self.note_changes()

    def show_wario(self):
        """the colour patches, and the picture of Wario in the colours chosen"""
        for part, (patch, text, _buttons) in self.wario_widgets.items():
            colour = self.colours.get(part)
            changed = colour != self.colours_original.get(part)
            if colour is None:
                shown = wa.from_gbc(self.wario_rom[wa.PARTS[part][0]:][:2]) if self.wario_rom else None
                patch.configure(background=wa.hex_text(shown) if shown else self.root.cget("background"))
                text.configure(text="The game's own", foreground=CHANGED if changed else "")
            else:
                patch.configure(background=wa.hex_text(colour))
                text.configure(text=wa.hex_text(colour), foreground=CHANGED if changed else "")
        if self.wario_rom is None:
            return
        rows = wa.picture(self.wario_rom, self.colours)
        image = tk.PhotoImage(width=wa.WIDTH, height=wa.HEIGHT)
        image.put(" ".join("{" + " ".join(wa.hex_text(c) if c else WARIO_BACK for c in row) + "}" for row in rows))
        self.wario_image = image.zoom(WARIO_ZOOM)      # kept: the canvas does not keep it alive
        self.wario_canvas.delete("all")
        self.wario_canvas.create_image(4 * WARIO_ZOOM, 4 * WARIO_ZOOM, image=self.wario_image, anchor="nw")

    # ------------------------------------------------------------ enemies
    def _build_enemies(self, tab):
        ttk.Style(self.root).configure("Enemy.Treeview", rowheight=40)
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Search").pack(side="left")
        self.enemy_search = tk.StringVar()
        self.enemy_search.trace_add("write", lambda *a: self.fill_enemies())
        ttk.Entry(row, textvariable=self.enemy_search).pack(side="left", fill="x", expand=True, padx=(6, 0))
        frame = ttk.Frame(left)
        frame.pack(fill="both", expand=True)
        tree = self.enemy_tree = ttk.Treeview(frame, show="tree", selectmode="browse", style="Enemy.Treeview")
        tree.column("#0", width=270)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("changed", foreground=CHANGED)
        tree.bind("<<TreeviewSelect>>", lambda e: self.show_enemy(self.enemy_by_item.get((tree.selection() or [None])[0])))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(6, 0))
        self.enemy_all = ttk.Button(row, text="Randomize all", state="disabled", command=self.randomize_enemies)
        self.enemy_all.pack(side="left")
        self.enemy_none = ttk.Button(row, text="All back to the seed's own", state="disabled",
                                     command=self.reset_enemies)
        self.enemy_none.pack(side="left", padx=6)

        right = ttk.Frame(tab, padding=(20, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        self.enemy_title = ttk.Label(right, font=self.bold, text="Open a patch to list its enemies.",
                                     wraplength=420, justify="left")
        self.enemy_title.pack(anchor="w")
        side = (ea._MAX_SIZE + 8) * ENEMY_ZOOM
        self.enemy_canvas = tk.Canvas(right, width=side, height=side, background=WARIO_BACK,
                                      highlightthickness=1, highlightbackground="#555555")
        self.enemy_canvas.pack(anchor="w", pady=8)
        # the colours: a row of three for each part, made when an enemy is shown
        self.enemy_grid = ttk.Frame(right)
        self.enemy_grid.pack(anchor="w")
        row = ttk.Frame(right)
        row.pack(anchor="w", pady=(12, 0))
        self.enemy_random = ttk.Button(row, text="Randomize", state="disabled", command=self.randomize_enemy)
        self.enemy_random.pack(side="left")
        self.enemy_own = ttk.Button(row, text="The seed's own", state="disabled",
                                    command=lambda: self.enemy_now and self.set_entry(self.enemy_now, None))
        self.enemy_own.pack(side="left", padx=6)
        self.enemy_note = ttk.Label(right, wraplength=420, justify="left")
        self.enemy_note.pack(anchor="w", pady=(12, 0))

    def load_enemies(self):
        """the list for the patch just opened"""
        before = self.enemy_now.name if self.enemy_now else None
        self.enemies, self.enemy_now, self.enemy_thumbs = [], None, {}
        self.enemy_custom, self.enemy_custom_original, self.enemy_seed = {}, {}, {}
        problem = ""
        try:
            if self.base is None:
                self.base = ma.base_rom(self.files)
            self.enemies = ea.survey(self.base)
            self.enemy_seed = ea.seed_palettes(self.files, self.base)
            self.enemy_custom = ea.read_custom(self.files, self.enemies)
            self.enemy_custom_original = dict(self.enemy_custom)
        except Exception as e:             # no Wario Land 3 ROM, or a patch of another version
            self.enemies, problem = [], str(e) or type(e).__name__
        state = "normal" if self.enemies else "disabled"
        for widget in (self.enemy_all, self.enemy_none, self.enemy_random, self.enemy_own):
            widget.configure(state=state)
        self.enemy_title.configure(text="Choose an enemy on the left." if self.enemies else
                                   "The enemies could not be listed: %s" % problem)
        self.enemy_canvas.delete("all")
        for widget in self.enemy_grid.winfo_children():
            widget.destroy()
        self.enemy_now = next((e for e in self.enemies if e.name == before), None)   # the one on show stays
        self.fill_enemies()
        self.show_enemy(self.enemy_now)

    def enemy_base(self, part) -> bytes:
        """a part's palette as the seed has it, without the player's own"""
        return self.enemy_seed.get(part.offsets[0], part.own)

    def enemy_palette(self, part) -> bytes:
        return self.enemy_custom.get(part.key) or self.enemy_base(part)

    def entry_changed(self, entry) -> bool:
        return any(self.enemy_custom.get(p.key) != self.enemy_custom_original.get(p.key) for p in entry.parts)

    def enemy_others(self) -> dict:
        """every palette that is not as in the ROM, for the pictures"""
        out = dict(self.enemy_seed)
        for entry in self.enemies:
            for part in entry.parts:
                if part.key in self.enemy_custom:
                    out.update({offset: self.enemy_custom[part.key] for offset in part.offsets})
        return out

    def enemy_rows(self, entry, others: dict) -> list:
        return ea.picture(self.base, entry, others)

    def enemy_thumb(self, entry, others: dict):
        rows = [row[:36] for row in self.enemy_rows(entry, others)[:36]]
        image = tk.PhotoImage(width=36, height=36)
        top, left = (36 - len(rows)) // 2, (36 - len(rows[0])) // 2
        for y, row in enumerate(rows):                 # only the pixels drawn: the rest stays see-through
            x = 0
            while x < len(row):
                if row[x] is None:
                    x += 1
                    continue
                end = x
                while end < len(row) and row[end] is not None:
                    end += 1
                image.put("{" + " ".join(wa.hex_text(c) for c in row[x:end]) + "}", to=(left + x, top + y))
                x = end
        self.enemy_thumbs[entry.name] = image
        return image

    def fill_enemies(self):
        tree = self.enemy_tree
        tree.delete(*tree.get_children())
        self.enemy_by_item = {}
        words = self.enemy_search.get().lower().split()
        others = self.enemy_others()
        for entry in self.enemies:
            if not all(word in entry.name.lower() for word in words):
                continue
            image = self.enemy_thumbs.get(entry.name) or self.enemy_thumb(entry, others)
            item = tree.insert("", "end", text="  " + entry.name, image=image,
                               tags=("changed",) if self.entry_changed(entry) else ())
            self.enemy_by_item[item] = entry
            if entry is self.enemy_now:
                tree.selection_set(item)

    def show_enemy(self, entry):
        """the right side: the enemy's picture and its colours, three a part"""
        if entry is None:
            return
        self.enemy_now = entry
        self.enemy_title.configure(text=entry.name)
        for widget in self.enemy_grid.winfo_children():
            widget.destroy()
        several = len(entry.parts) > 1
        for line, part in enumerate(entry.parts):
            ttk.Label(self.enemy_grid, text=("Part %d" % (line + 1)) if several else "Colors").grid(
                row=line, column=0, sticky="w", pady=2, padx=(0, 8))
            seeds = ea.colours_of(self.enemy_base(part))
            for i, colour in enumerate(ea.colours_of(self.enemy_palette(part))):
                if ea.outline(seeds[i]):               # the black outline: left as it is
                    continue
                patch = tk.Label(self.enemy_grid, width=5, relief="solid", borderwidth=1, cursor="hand2",
                                 background=wa.hex_text(colour))
                patch.grid(row=line, column=1 + 2 * i, padx=(0, 4))
                patch.bind("<Button-1>", lambda e, part=part, i=i: self.choose_enemy_colour(part, i))
                ttk.Label(self.enemy_grid, text=wa.hex_text(colour), width=8).grid(row=line, column=2 + 2 * i,
                                                                                    padx=(0, 10))
        ttk.Label(self.enemy_grid, text="Click a color to choose another.").grid(
            row=len(entry.parts), column=0, columnspan=7, sticky="w", pady=(4, 0))
        own = not any(p.key in self.enemy_custom for p in entry.parts)
        places = sum(len(p.offsets) for p in entry.parts)
        self.enemy_note.configure(text=("The seed's own colors. " if own else "Your colors. ") +
                                  "Kept in %d place%s in the game; all of them change together."
                                  % (places, "" if places == 1 else "s"))
        rows = self.enemy_rows(entry, self.enemy_others())
        image = tk.PhotoImage(width=len(rows[0]), height=len(rows))
        image.put(" ".join("{" + " ".join(wa.hex_text(c) if c else WARIO_BACK for c in row) + "}" for row in rows))
        self.enemy_image = image.zoom(ENEMY_ZOOM)      # kept: the canvas does not keep it alive
        self.enemy_canvas.delete("all")
        self.enemy_canvas.create_image(4 * ENEMY_ZOOM, 4 * ENEMY_ZOOM, image=self.enemy_image, anchor="nw")

    def set_entry(self, entry, palettes):
        """give the entry's parts these palettes (one each); None: the
        seed's own again"""
        for i, part in enumerate(entry.parts):
            palette = None if palettes is None else palettes[i]
            if palette is None or bytes(palette) == self.enemy_base(part):
                self.enemy_custom.pop(part.key, None)
            else:
                self.enemy_custom[part.key] = bytes(palette)
        others = self.enemy_others()
        for item, listed in self.enemy_by_item.items():
            if listed is entry:
                self.enemy_tree.item(item, image=self.enemy_thumb(listed, others),
                                     tags=("changed",) if self.entry_changed(listed) else ())
        if entry is self.enemy_now:
            self.show_enemy(entry)
        self.note_changes()

    def choose_enemy_colour(self, part, index: int):
        entry = self.enemy_now
        if entry is None:
            return
        palette = self.enemy_palette(part)
        picked = str(self.root.tk.call("tk_chooseColor", "-parent", self.root, "-title", entry.name,
                                       "-initialcolor", wa.hex_text(ea.colours_of(palette)[index])))
        if picked:
            colour = wa.as_shown([c >> 8 for c in self.root.winfo_rgb(picked)])
            self.set_entry(entry, [ea.with_colour(palette, index, colour) if p is part else self.enemy_palette(p)
                                   for p in entry.parts])

    def randomize_enemy(self):
        entry = self.enemy_now
        if entry is not None:
            self.set_entry(entry, ea.random_palettes([self.enemy_base(p) for p in entry.parts], self.rng))

    def randomize_enemies(self):
        for entry in self.enemies:
            new = ea.random_palettes([self.enemy_base(p) for p in entry.parts], self.rng)
            self.enemy_custom.update({part.key: palette for part, palette in zip(entry.parts, new)})
        self.redraw_enemies()

    def reset_enemies(self):
        self.enemy_custom = {}
        self.redraw_enemies()

    def redraw_enemies(self):
        self.enemy_thumbs = {}
        self.fill_enemies()
        self.show_enemy(self.enemy_now)
        self.note_changes()

    # ------------------------------------------------------------- levels
    def _build_levels(self, tab):
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y")
        frame = ttk.Frame(left)
        frame.pack(fill="both", expand=True)
        tree = self.level_tree = ttk.Treeview(frame, show="tree", selectmode="browse")
        tree.column("#0", width=230)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("changed", foreground=CHANGED)
        tree.bind("<<TreeviewSelect>>", lambda e: self.show_level(self.level_by_item.get((tree.selection() or [None])[0])))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(6, 0))
        self.level_all = ttk.Button(row, text="Randomize all", state="disabled", command=self.randomize_levels)
        self.level_all.pack(side="left")
        self.level_none = ttk.Button(row, text="All back", state="disabled", command=self.reset_levels)
        self.level_none.pack(side="left", padx=6)

        # the level's name over everything; then a row by day and a row at night, each
        # its picture with its tint beside it; the room buttons under the pictures
        right = ttk.Frame(tab, padding=(16, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        self.level_title = ttk.Label(right, font=self.bold, text="Open a patch to list its levels.")
        self.level_title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.level_canvases = []                       # by day, at night
        self.level_scales, self.level_values, self.level_buttons, self.level_heads = [], [], [], []
        for night, name in enumerate(("Daytime", "Nighttime")):
            canvas = tk.Canvas(right, width=la.VIEW_WIDTH * LEVEL_ZOOM, height=la.VIEW_HEIGHT * LEVEL_ZOOM,
                               background="#202020", highlightthickness=1, highlightbackground="#555555")
            canvas.grid(row=1 + night, column=0, sticky="nw", pady=(0, 10))
            self.level_canvases.append(canvas)
            side = ttk.Frame(right)
            side.grid(row=1 + night, column=1, sticky="nw", padx=(16, 0))
            box = ttk.LabelFrame(side, text=name, padding=8)
            box.pack(anchor="w")
            self.level_heads.append(box)
            scales, values = [], []
            for line, (label, low, high) in enumerate((("Hue", 0.0, 1.0), ("Saturation",) + la.SATURATION,
                                                       ("Brightness",) + la.BRIGHTNESS)):
                ttk.Label(box, text=label).grid(row=line, column=0, sticky="w", padx=(0, 10), pady=2)
                scale = ttk.Scale(box, from_=low, to=high, length=180, state="disabled",
                                  command=lambda _value, night=night: self.level_slid(bool(night)))
                scale.set(la.NO_TINT[line])
                scale.grid(row=line, column=1, pady=2)
                value = ttk.Label(box, width=6)
                value.grid(row=line, column=2, sticky="w", padx=(10, 0))
                scales.append(scale)
                values.append(value)
            row = ttk.Frame(box)
            row.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
            buttons = [ttk.Button(row, text="Randomize", state="disabled",
                                  command=lambda night=night: self.randomize_level(bool(night))),
                       ttk.Button(row, text="The seed's own", state="disabled",
                                  command=lambda night=night: self.level_now and self.set_level(self.level_now, bool(night), None))]
            if night:
                buttons.append(ttk.Button(row, text="Same as day", state="disabled", command=self.night_as_day))
            for button in buttons:
                button.pack(side="left", padx=(0, 6))
            self.level_scales.append(scales)
            self.level_values.append(values)
            self.level_buttons.append(buttons)
            if night:
                self.level_note = ttk.Label(side, wraplength=330, justify="left")
                self.level_note.pack(anchor="w", pady=(10, 0))
        row = ttk.Frame(right)
        row.grid(row=3, column=0, sticky="w")
        self.level_back = ttk.Button(row, text="<", width=3, state="disabled", command=lambda: self.step_room(-1))
        self.level_back.pack(side="left")
        self.level_next = ttk.Button(row, text=">", width=3, state="disabled", command=lambda: self.step_room(1))
        self.level_next.pack(side="left", padx=(4, 8))
        self.level_room_text = ttk.Label(row)
        self.level_room_text.pack(side="left")

    def load_levels(self):
        """the list for the patch just opened"""
        before = self.level_now.index if self.level_now else None
        self.levels, self.level_now = [], None
        self.level_custom, self.level_custom_original, self.level_seed = {}, {}, {}
        problem = ""
        try:
            if self.base is None:
                self.base = ma.base_rom(self.files)
            self.levels = la.survey(self.base)
            self.level_seed = la.seed_tints(self.files)
            self.level_custom = la.read_custom(self.files)
            self.level_custom_original = dict(self.level_custom)
        except Exception as e:             # no Wario Land 3 ROM, or a patch of another version
            self.levels, problem = [], str(e) or type(e).__name__
        state = "normal" if self.levels else "disabled"
        for widget in [self.level_all, self.level_none, self.level_back, self.level_next] + sum(
                self.level_scales + self.level_buttons, []):
            widget.configure(state=state)
        self.level_title.configure(text="Choose a level on the left." if self.levels else
                                   "The levels could not be listed: %s" % problem)
        for canvas in self.level_canvases:
            canvas.delete("all")
        self.level_now = next((lv for lv in self.levels if lv.index == before), None)   # the one on show stays
        self.fill_levels()
        self.show_level(self.level_now)

    def level_tint(self, level, night: bool) -> tuple:
        """the level's tint by day or at night: the player's, else the seed's, else none"""
        own = [n for n in level.by_time[night] if n not in level.shared] or level.palettes
        return self.level_custom.get((level.index, night)) or self.level_seed.get(own[0], la.NO_TINT)

    def level_changed(self, level) -> bool:
        return any(self.level_custom.get((level.index, night)) != self.level_custom_original.get((level.index, night))
                   for night in (False, True))

    def fill_levels(self):
        tree = self.level_tree
        tree.delete(*tree.get_children())
        self.level_by_item = {}
        for level in self.levels:
            item = tree.insert("", "end", text=level.name, tags=("changed",) if self.level_changed(level) else ())
            self.level_by_item[item] = level
            if level is self.level_now:
                tree.selection_set(item)

    def show_level(self, level):
        """the right side: a room of the level, and its tint on the sliders"""
        if level is None:
            return
        if level is not self.level_now:
            self.level_now, self.level_room = level, 0
        self.level_setting = True
        for night in (False, True):
            tint = self.level_tint(level, night)
            for scale, value in zip(self.level_scales[night], tint):
                scale.set(value)
            for label, text in zip(self.level_values[night], ("%d\u00b0" % round(tint[0] * 360),
                                                              "%d%%" % round(tint[1] * 100), "%d%%" % round(tint[2] * 100))):
                label.configure(text=text)
            # a level with no rooms of its own at night (The Temple) has no night tint
            for widget in self.level_scales[night] + self.level_buttons[night]:
                widget.configure(state="normal" if level.by_time[night] else "disabled")
        self.level_setting = False
        self.level_title.configure(text=level.name, foreground=CHANGED if self.level_changed(level) else "")
        note = ("Rooms that look the same at any hour go with the day. Enemies and Wario keep their own colors.")
        others = sorted({name for names in level.shared.values() for name in names})
        if others:
            note += ("\nA few of its rooms have the same colors as %s: those rooms take the tint of "
                     "whichever of the levels comes first in the list and has one." % " and ".join(others))
        self.level_note.configure(text=note)
        self.level_room_text.configure(text="Room %d of %d" % (self.level_room % len(level.places) + 1,
                                                               len(level.places)))
        if self.level_draw is None:                    # one picture, however fast the slider moves
            self.level_draw = self.root.after(15, self.draw_level)

    def draw_level(self):
        self.level_draw = None
        level = self.level_now
        if level is None or self.base is None:
            return
        tints = la.palette_tints(self.level_custom, self.levels, self.level_seed)
        self.level_image = []                          # kept: the canvases do not keep them alive
        for canvas, room in zip(self.level_canvases, level.places[self.level_room % len(level.places)]):
            canvas.delete("all")
            if room is None:
                canvas.create_text(la.VIEW_WIDTH * LEVEL_ZOOM // 2, la.VIEW_HEIGHT * LEVEL_ZOOM // 2, fill="#aaaaaa",
                                   text="This room is not in the level %s." % ("at night", "by day")[canvas is self.level_canvases[0]])
                continue
            shown = [wa.hex_text(c) for c in la.colours(la.tinted(self.base, room.palette, tints.get(room.palette)))]
            image = tk.PhotoImage(width=la.VIEW_WIDTH, height=la.VIEW_HEIGHT)
            image.put(" ".join("{" + " ".join(map(shown.__getitem__, row)) + "}" for row in la.view(self.base, room)))
            self.level_image.append(image.zoom(LEVEL_ZOOM))
            canvas.create_image(0, 0, image=self.level_image[-1], anchor="nw")

    def step_room(self, step: int):
        if self.level_now:
            self.level_room = (self.level_room + step) % len(self.level_now.places)
            self.show_level(self.level_now)

    def set_level(self, level, night: bool, tint):
        """tint None: back to the seed's own"""
        if tint is None:
            self.level_custom.pop((level.index, night), None)
        else:
            self.level_custom[(level.index, night)] = tuple(tint)
        for item, listed in self.level_by_item.items():
            if listed is level:
                self.level_tree.item(item, tags=("changed",) if self.level_changed(level) else ())
        if level is self.level_now:
            self.show_level(level)
        self.note_changes()

    def level_slid(self, night: bool):
        if self.level_setting or self.level_now is None:
            return
        self.set_level(self.level_now, night, tuple(round(float(scale.get()), 3) for scale in self.level_scales[night]))

    def randomize_level(self, night: bool):
        if self.level_now:
            self.set_level(self.level_now, night, tuple(round(v, 3) for v in la.random_tint(self.rng)))

    def night_as_day(self):
        if self.level_now:
            self.set_level(self.level_now, True, self.level_tint(self.level_now, False))

    def randomize_levels(self):
        for level in self.levels:
            for night in (False, True):
                if level.by_time[night]:
                    self.level_custom[(level.index, night)] = tuple(round(v, 3) for v in la.random_tint(self.rng))
        self.redraw_levels()

    def reset_levels(self):
        self.level_custom = {}
        self.redraw_levels()

    def redraw_levels(self):
        self.fill_levels()
        self.show_level(self.level_now)
        self.note_changes()

    # ---------------------------------------------------------------- map
    def _build_map(self, tab):
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y")
        tree = self.map_tree = ttk.Treeview(left, show="tree", selectmode="browse", height=4)
        tree.column("#0", width=150)
        tree.pack(anchor="n")
        tree.tag_configure("changed", foreground=CHANGED)
        tree.bind("<<TreeviewSelect>>", lambda e: tree.selection() and self.show_map(int(tree.selection()[0])))
        for side, name in enumerate(oa.SIDES):
            tree.insert("", "end", iid=str(side), text=name)
        self.map_all = ttk.Button(left, text="Randomize all", state="disabled", command=self.randomize_maps)
        self.map_all.pack(anchor="w", pady=(8, 0))
        self.map_none = ttk.Button(left, text="All back", state="disabled", command=self.reset_maps)
        self.map_none.pack(anchor="w", pady=(6, 0))

        right = ttk.Frame(tab, padding=(16, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        self.map_title = ttk.Label(right, font=self.bold, text="Open a patch to see its map.")
        self.map_title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.map_canvases = []                         # by day, at night
        for night, name in enumerate(("Daytime", "Nighttime")):
            box = ttk.Frame(right)
            box.grid(row=1 + night, column=0, sticky="nw", pady=(0, 8))
            ttk.Label(box, text=name).pack(anchor="w")
            canvas = tk.Canvas(box, width=oa.VIEW_WIDTH * MAP_ZOOM, height=oa.VIEW_HEIGHT * MAP_ZOOM,
                               background="#202020", highlightthickness=1, highlightbackground="#555555")
            canvas.pack(anchor="w")
            self.map_canvases.append(canvas)
        side = ttk.Frame(right)
        side.grid(row=1, column=1, rowspan=2, sticky="nw", padx=(16, 0), pady=(18, 0))
        row = ttk.Frame(side)
        row.pack(anchor="w")
        ttk.Label(row, text="Look").pack(side="left", padx=(0, 10))
        self.map_look = ttk.Combobox(row, state="disabled", width=18, values=[name for _look, name in oa.LOOKS])
        self.map_look.pack(side="left")
        self.map_look.bind("<<ComboboxSelected>>", lambda e: self.map_slid())
        box = ttk.LabelFrame(side, text="Tint over it", padding=8)
        box.pack(anchor="w", pady=(10, 0))
        self.map_scales, self.map_values = [], []
        for line, (label, low, high) in enumerate((("Hue", 0.0, 1.0), ("Saturation",) + la.SATURATION,
                                                   ("Brightness",) + la.BRIGHTNESS)):
            ttk.Label(box, text=label).grid(row=line, column=0, sticky="w", padx=(0, 10), pady=2)
            scale = ttk.Scale(box, from_=low, to=high, length=180, state="disabled",
                              command=lambda _value: self.map_slid())
            scale.set(la.NO_TINT[line])
            scale.grid(row=line, column=1, pady=2)
            value = ttk.Label(box, width=6)
            value.grid(row=line, column=2, sticky="w", padx=(10, 0))
            self.map_scales.append(scale)
            self.map_values.append(value)
        row = ttk.Frame(box)
        row.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.map_buttons = [ttk.Button(row, text="Randomize", state="disabled", command=self.randomize_map),
                            ttk.Button(row, text="No tint", state="disabled", command=self.untint_map)]
        for button in self.map_buttons:
            button.pack(side="left", padx=(0, 6))
        self.map_own = ttk.Button(side, text="The seed's own", state="disabled",
                                  command=lambda: self.map_now is not None and self.set_map(self.map_now, None))
        self.map_own.pack(anchor="w", pady=(10, 0))
        ttk.Label(side, wraplength=330, justify="left", text=
                  "One look for the side at every hour: day, sunset, dusk, night and dawn. The seasons are those "
                  "of the Overworld Palette Shuffle option. The level markers, the title menu and the "
                  "treasure screens keep the seed's colors.").pack(anchor="w", pady=(12, 0))

    def load_maps(self):
        """the map of the patch just opened"""
        self.map_custom, self.map_custom_original, self.map_seeded = {}, {}, None
        problem = ""
        try:
            if self.base is None:
                self.base = ma.base_rom(self.files)
            self.map_seeded = oa.Seeded(oa.seeded_palettes(self.files, self.base))
            oa.view(self.base, 0)
            self.map_custom = oa.read_custom(self.files)
            self.map_custom_original = dict(self.map_custom)
        except Exception as e:             # no Wario Land 3 ROM, or a patch of another version
            self.map_seeded, problem = None, str(e) or type(e).__name__
        ready = self.map_seeded is not None
        for widget in [self.map_all, self.map_none, self.map_own] + self.map_scales + self.map_buttons:
            widget.configure(state="normal" if ready else "disabled")
        self.map_look.configure(state="readonly" if ready else "disabled")
        self.map_title.configure(text="Choose a side of the map on the left." if ready else
                                 "The map could not be drawn: %s" % problem)
        for canvas in self.map_canvases:
            canvas.delete("all")
        self.redraw_maps()

    def map_choice(self, side: int) -> tuple:
        return self.map_custom.get(side, oa.NO_CHOICE)

    def map_changed(self, side: int) -> bool:
        return self.map_custom.get(side) != self.map_custom_original.get(side)

    def show_map(self, side):
        """the right side: the map side by day and at night, and its look"""
        if side is None or self.map_seeded is None:
            return
        self.map_now = side
        look, *tint = self.map_choice(side)
        self.level_setting = True
        self.map_look.set(dict(oa.LOOKS).get(look, look))
        for scale, value in zip(self.map_scales, tint):
            scale.set(value)
        self.level_setting = False
        for label, text in zip(self.map_values, ("%d\u00b0" % round(tint[0] * 360), "%d%%" % round(tint[1] * 100),
                                                 "%d%%" % round(tint[2] * 100))):
            label.configure(text=text)
        self.map_title.configure(text="The %s side" % oa.SIDES[side],
                                 foreground=CHANGED if self.map_changed(side) else "")
        if self.map_draw is None:                      # one picture, however fast the slider moves
            self.map_draw = self.root.after(15, self.draw_map)

    def draw_map(self):
        self.map_draw = None
        side = self.map_now
        if side is None or self.map_seeded is None:
            return
        block = oa.side_blocks(self.map_seeded, self.base, side, self.map_choice(side))[oa.block_offset(side)]
        rows = oa.view(self.base, side)
        self.map_image = []                            # kept: the canvases do not keep them alive
        for canvas, hour in zip(self.map_canvases, (oa.DAY, oa.NIGHT)):
            shown = [wa.hex_text(c) for c in oa.colours(block, hour)]
            image = tk.PhotoImage(width=oa.VIEW_WIDTH, height=oa.VIEW_HEIGHT)
            image.put(" ".join("{" + " ".join(map(shown.__getitem__, row)) + "}" for row in rows))
            self.map_image.append(image.zoom(MAP_ZOOM))
            canvas.delete("all")
            canvas.create_image(0, 0, image=self.map_image[-1], anchor="nw")

    def set_map(self, side: int, choice):
        """choice None, or one that changes nothing: back to the seed's own"""
        if choice is None or tuple(choice) == oa.NO_CHOICE:
            self.map_custom.pop(side, None)
        else:
            self.map_custom[side] = tuple(choice)
        self.map_tree.item(str(side), tags=("changed",) if self.map_changed(side) else ())
        if side == self.map_now:
            self.show_map(side)
        self.note_changes()

    def map_slid(self):
        """the look or a slider was changed by hand"""
        if self.level_setting or self.map_now is None:
            return
        look = next((key for key, name in oa.LOOKS if name == self.map_look.get()), "seed")
        self.set_map(self.map_now, (look,) + tuple(round(float(scale.get()), 3) for scale in self.map_scales))

    def randomize_map(self):
        if self.map_now is not None:
            self.set_map(self.map_now, oa.random_choice(self.map_choice(self.map_now)[0], self.rng))

    def untint_map(self):
        if self.map_now is not None:
            self.set_map(self.map_now, (self.map_choice(self.map_now)[0],) + oa.NO_CHOICE[1:])

    def randomize_maps(self):
        for side in range(len(oa.SIDES)):
            self.map_custom[side] = oa.random_choice(self.map_choice(side)[0], self.rng)
        self.redraw_maps()

    def reset_maps(self):
        self.map_custom = {}
        self.redraw_maps()

    def redraw_maps(self):
        for side in range(len(oa.SIDES)):
            self.map_tree.item(str(side), tags=("changed",) if self.map_changed(side) else ())
        self.show_map(self.map_now)
        self.note_changes()

    def wheel(self, event):
        """the mouse wheel scrolls the rows, unless it is over an open dropdown"""
        if self.dropdown is not None and str(event.widget).startswith(str(self.dropdown.top)):
            return
        if str(event.widget).startswith(str(self.enemy_tree)):
            return                                     # the enemy list scrolls itself
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    # ------------------------------------------------------------- patch
    def ask_open(self):
        if not self.confirm_discard():
            return
        path = filedialog.askopenfilename(title="Open a Wario Land 3 patch",
                                          filetypes=[("Wario Land 3 patch", "*.apwl3"), ("All files", "*.*")])
        if path:
            self.open(path)

    def open(self, path: str):
        try:
            files = ma.read_patch(path)
            plan = ma.read_plan(files)
            colours = wa.read_colours(files)
        except Exception as e:                      # not a patch, or one this cannot read
            messagebox.showerror(TITLE, "This file could not be read as a patch:\n%s" % e)
            return
        if ma.too_old(files):
            messagebox.showerror(TITLE, "This patch was made with an older version of the Wario Land 3 "
                                        "apworld.\n\nThe Adjuster only works with patches generated with "
                                        "%s or newer. Generate the seed again with the current apworld "
                                        "to use it." % ma.NEEDS)
            return
        self.stop_preview()
        if files.get("base_patch.bsdiff4") != self.files.get("base_patch.bsdiff4"):
            self.base, self.sounds = None, {}
        self.path, self.files = path, files
        self.original, self.plan = dict(plan), dict(plan)
        self.colours_original, self.colours = dict(colours), dict(colours)
        self.path_text.set(path)
        for widget in (self.save_button, self.save_as_button, self.random_all, self.undo_all):
            widget.configure(state="normal")
        for widgets in self.buttons.values():
            for widget in widgets:
                widget.configure(state="normal")
        for _patch, _text, buttons in self.wario_widgets.values():
            for button in buttons + [self.wario_both]:
                button.configure(state="normal")
        self.show_wario()
        self.load_enemies()
        self.load_levels()
        self.load_maps()
        self.refresh()

    def changed(self) -> list:
        return [place for place, _g, _n in self.places if self.plan.get(place) != self.original.get(place)]

    def unsaved(self) -> int:
        """how many things differ from the patch as opened"""
        enemies = sum(self.entry_changed(entry) for entry in self.enemies)
        enemies += sum(self.level_changed(level) for level in self.levels)
        enemies += sum(self.map_changed(side) for side in range(len(oa.SIDES)))
        return len(self.changed()) + sum(self.colours[p] != self.colours_original[p] for p in wa.PARTS) + enemies

    def note_changes(self):
        n = self.unsaved()
        self.status.set("%d change%s, not saved yet." % (n, "" if n == 1 else "s") if n else "")

    def confirm_discard(self) -> bool:
        if not self.path or not self.unsaved():
            return True
        return messagebox.askyesno(TITLE, "Your changes are not saved. Discard them?")

    def close(self):
        if self.confirm_discard():
            self.sound_job += 1
            song_preview.forget()
            self.root.destroy()

    def save(self, out_path: str = None):
        if not self.path:
            return
        try:
            changed = ma.write_plan(self.plan, self.files)
            if self.colours != self.colours_original:
                changed.update(wa.write_colours(self.colours, self.files))
            if self.enemy_custom != self.enemy_custom_original:
                changed.update(ea.write_custom(self.enemy_custom, self.enemies, self.files))
            if self.level_custom != self.level_custom_original:
                # after the enemies': both are in the palette file
                both = dict(self.files, **changed)
                changed.update(la.write_custom(self.level_custom, self.levels, both))
            if self.map_custom != self.map_custom_original:
                changed.update(oa.write_custom(self.map_custom, dict(self.files, **changed)))
            written = ma.save_patch(self.path, self.files, changed, out_path)
        except Exception as e:
            messagebox.showerror(TITLE, "The patch could not be saved:\n%s" % e)
            return
        self.open(written)
        self.status.set("Saved. Open the patch again to build the ROM with these choices.")

    def save_as(self):
        if not self.path:
            return
        out = filedialog.asksaveasfilename(title="Save the patch as", defaultextension=".apwl3",
                                           initialdir=os.path.dirname(self.path),
                                           initialfile=os.path.basename(self.path),
                                           filetypes=[("Wario Land 3 patch", "*.apwl3")])
        if out:
            self.save(out)

    # --------------------------------------------------------------- rows
    def refresh(self, places=None):
        for place in (self.buttons if places is None else places):
            button = self.buttons[place][0]
            choice = self.plan.get(place)
            changed = choice != self.original.get(place)
            button.configure(text=ma.choice_text(choice),
                             style="Changed.TMenubutton" if changed else "Song.TMenubutton")
        self.note_changes()

    def open_dropdown(self, place):
        if not self.path:
            return "break"
        if self.dropdown is not None:
            same = self.dropdown.place == place
            self.dropdown.close()
            if same:
                return "break"
        self.dropdown = SongDropdown(self, place, self.buttons[place][0])
        return "break"

    # ------------------------------------------------------------ preview
    def preview(self, place, choice, button):
        """Play what the place would play with this choice; the button says
        Stop meanwhile. A second press, or another song's Play, stops it.
        The song is made in the background (a few seconds the first time)."""
        again = self.sound_button is button
        self.stop_preview()
        if again or not self.path:
            return
        # a game's song sounds the same wherever it plays; the game's own depends on the place
        key = (None, choice) if choice is not None else (place, None)
        job = self.sound_job
        self.sound_button = button
        button.configure(text="Stop")
        if key in self.sounds:
            self.start_sound(job, self.sounds[key], choice)
            return
        self.status.set("Getting \"%s\" ready..." % ma.choice_text(choice))
        result = {}

        def work():
            try:
                if self.base is None:
                    self.base = ma.base_rom(self.files)
                rom, sound_id = ma.preview_rom(self.base, place, choice)
                result["wav"] = song_preview.render(rom, sound_id, PREVIEW_SECONDS,
                                                    stop=lambda: self.sound_job != job)
            except Exception as e:
                result["error"] = str(e) or type(e).__name__
            result["done"] = True

        def wait():
            if self.sound_job != job:
                return
            if not result.get("done"):
                self.root.after(80, wait)
            elif result.get("wav"):
                if len(self.sounds) >= 40:
                    self.sounds.pop(next(iter(self.sounds)))
                self.sounds[key] = result["wav"]
                self.start_sound(job, result["wav"], choice)
            else:
                self.stop_preview()
                self.status.set("That song could not be played: %s" % result.get("error", "nothing came out"))
        threading.Thread(target=work, daemon=True).start()
        self.root.after(80, wait)

    def start_sound(self, job: int, wav: bytes, choice):
        try:
            song_preview.play(wav)
        except Exception as e:
            self.stop_preview()
            self.status.set("No sound could be played: %s" % e)
            return
        self.status.set("Playing \"%s\"" % ma.choice_text(choice))
        seconds = (len(wav) - 44) / 2 / 22050
        self.sound_end = self.root.after(int(seconds * 1000) + 200,
                                         lambda: self.sound_job == job and self.stop_preview())

    def stop_preview(self):
        self.sound_job += 1
        song_preview.stop()
        if self.sound_end is not None:
            self.root.after_cancel(self.sound_end)
            self.sound_end = None
        button, self.sound_button = self.sound_button, None
        if button is not None:
            try:
                button.configure(text="Play")
            except tk.TclError:              # its dropdown is gone
                pass
            if self.status.get().startswith(("Playing", "Getting")):
                self.note_changes()

    def assign(self, place, choice):
        if choice is None:
            self.plan.pop(place, None)
        else:
            self.plan[place] = choice
        self.refresh([place])

    def random_song(self, place, strict: bool = False):
        """A random song for the place, not the one it has. With "No WL3
        Music" on: never one of Wario Land 3's. strict ("Randomize all" with
        a box ticked): if no game has a song meant for this kind of place,
        one of another kind that still fits it."""
        games = [game for game in self.games() if game != "wl3" or not self.no_wl3.get()]
        choice = ma.random_choice(place, games, self.plan, self.rng, self.banned)
        if choice is None and strict:
            choice = ma.random_choice(place, games, self.plan, self.rng, self.banned, every_kind=True)
        return choice

    def randomize(self, place):
        choice = self.random_song(place)
        if choice is None:
            self.status.set("There is no other song for that place (the blacklist leaves none).")
            return
        self.assign(place, choice)

    def randomize_all(self):
        """Every place gets a random song. No box ticked: its own song is
        one of the songs it can get. "No Vanilla Music": never its own.
        "No WL3 Music": never any of Wario Land 3's."""
        if not self.path:
            return
        no_wl3 = self.no_wl3.get()
        strict = no_wl3 or self.no_vanilla.get()
        games = [game for game in self.games() if game != "wl3" or not no_wl3]
        places = [place for place, _g, _n in self.places]
        self.rng.shuffle(places)
        for place in places:
            if not strict:
                count = len(ma.candidates(place, games))
                if not self.rng.randrange(count + 1):      # its own song, as likely as any other
                    self.plan.pop(place, None)
                    continue
            choice = self.random_song(place, strict)
            if choice is not None:
                self.plan[place] = choice
        self.refresh()
        if strict:
            names = {place: name for place, _g, name in self.places}
            left = [names[place] for place in names
                    if place not in self.plan or (no_wl3 and self.plan[place][0] == "wl3")]
            if no_wl3 and not [game for game in games if game != "wl3"]:
                self.status.set("No other game's ROM was found: there are only Wario Land 3's songs.")
            elif left:
                self.status.set("No song fits: " + ", ".join(left) + ".")

    # ---------------------------------------------------------- blacklist
    def open_blacklist(self):
        if self.blacklist_window is not None:
            self.blacklist_window.top.lift()
            return
        self.blacklist_window = BlacklistWindow(self)

    def store_blacklist(self):
        try:
            ma.save_blacklist(self.banned)
        except OSError as e:
            self.status.set("The blacklist could not be saved: %s" % e)

    def ban(self, choice, out: bool):
        """put a song on the blacklist, or take it off"""
        if out:
            self.banned.add(choice)
        else:
            self.banned.discard(choice)
        self.store_blacklist()
        if self.blacklist_window is not None:
            self.blacklist_window.fill()

    def row_menu(self, event, place):
        """right click on a row's dropdown: its song on or off the blacklist"""
        choice = self.plan.get(place)
        if not self.path or choice is None:
            return
        menu = tk.Menu(self.root, tearoff=0)
        name = ma.song_name(*choice)
        if choice in self.banned:
            menu.add_command(label="Let Randomize pick \"%s\" again" % name,
                             command=lambda: self.ban(choice, False))
        else:
            menu.add_command(label="Never pick \"%s\" at random (blacklist)" % name,
                             command=lambda: self.ban(choice, True))
            menu.add_command(label="Blacklist it and pick another here",
                             command=lambda: (self.ban(choice, True), self.randomize(place)))
        menu.tk_popup(event.x_root, event.y_root)

    def revert_all(self):
        self.plan = dict(self.original)
        self.colours = dict(self.colours_original)
        self.show_wario()
        self.enemy_custom = dict(self.enemy_custom_original)
        self.redraw_enemies()
        self.level_custom = dict(self.level_custom_original)
        self.redraw_levels()
        self.map_custom = dict(self.map_custom_original)
        self.redraw_maps()
        self.refresh()


def main(*args):
    root = tk.Tk()
    Adjuster(root, args[0] if args else "")
    root.mainloop()


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:])

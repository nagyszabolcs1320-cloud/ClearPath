import json
import threading
import time
from datetime import datetime

import flet as ft

from storage import Store

PRESETS = {
    "nofap": ("Porn / NoFap", "VISIBILITY_OFF"),
    "smoking": ("Smoking", "SMOKING_ROOMS"),
    "vaping": ("Vaping", "CLOUD"),
    "alcohol": ("Alcohol", "LOCAL_BAR"),
    "drugs": ("Drugs", "BLOCK"),
    "gambling": ("Gambling", "CASINO"),
    "social": ("Social media", "PHONE_ANDROID"),
    "gaming": ("Gaming", "SPORTS_ESPORTS"),
    "sugar": ("Sugar", "CAKE"),
    "caffeine": ("Caffeine", "COFFEE"),
    "shopping": ("Impulse shopping", "SHOPPING_BAG"),
    "custom": ("Custom habit", "ADD_CIRCLE_OUTLINE"),
}
APP_VERSION = "1.0.0"
MILESTONES = [1, 3, 7, 14, 30, 60, 90, 180, 365]
TIPS = [
    "Urges rise, peak, and fade. Ride the wave for 10 minutes.",
    "Change your location. Leave the room or go outside.",
    "Move your body: walk, push-ups, stretch.",
    "Drink water and eat something.",
    "Text or call someone you trust.",
]

# name: (accent, solid card color, muted text)
THEMES = {
    "Teal": ("#4DB6AC", "#101616", "#A7B8B5"),
    "Ocean": ("#64B5F6", "#0E1522", "#A4B0C4"),
    "Violet": ("#B388FF", "#16111F", "#B5ADC5"),
    "Crimson": ("#FF5370", "#1C0B10", "#C4A8AF"),
    "Amber": ("#FFB74D", "#1C1408", "#C4B8A4"),
    "Forest": ("#81C784", "#0E1A10", "#A6BCA8"),
    "Mono": ("#E0E0E0", "#141414", "#B0B0B0"),
}

# name: (base color, three glow colors). "Accent" is built from the theme color.
WALLPAPERS = {
    "Aurora": ("#04070E", ["#2BD9B0", "#8B5CF6", "#3B82F6"]),
    "Midnight": ("#05060F", ["#3B4CCA", "#7C3AED", "#0EA5E9"]),
    "Sunset": ("#0D0508", ["#FF6B6B", "#FFA94D", "#C026D3"]),
    "Ocean": ("#020A12", ["#06B6D4", "#3B82F6", "#14B8A6"]),
    "Graphite": ("#000000", ["#4A4A4F", "#2E2E33", "#5A5A60"]),
    "Accent": ("#050608", None),
}

DEFAULTS = {
    "theme": "Teal",
    "wallpaper": "Aurora",
    "glass": "0.5",
    "glass_cards": "1",
    "labels": "1",
    "shrink": "1",
    "transition": "Slide",
    "start_tab": "0",
    "timer_min": "10",
    "breath_s": "4",
    "show_hm": "1",
    "greeting": "1",
    "discreet": "0",
}

WHITE = ft.Colors.WHITE
BLACK = ft.Colors.BLACK


def icon_for(preset):
    name = PRESETS.get(preset, PRESETS["custom"])[1]
    return getattr(ft.Icons, name, ft.Icons.CIRCLE)


def split(seconds):
    s = int(max(seconds, 0))
    return s // 86400, s % 86400 // 3600, s % 3600 // 60


def milestone_progress(days):
    """Return (previous milestone, next milestone or None, fraction toward next)."""
    prev = max([0] + [m for m in MILESTONES if m <= days])
    nxt = next((m for m in MILESTONES if m > days), None)
    if nxt is None:
        return prev, None, 1.0
    return prev, nxt, (days - prev) / (nxt - prev)


def mix(a, b, t):
    """Blend two #RRGGBB colors. t=0 gives a, t=1 gives b."""
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def main(page: ft.Page):
    page.title = "ClearPath"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0

    store = Store()

    def load_cfg():
        cfg = {k: store.get_setting(k, v) for k, v in DEFAULTS.items()}
        if cfg["theme"] not in THEMES:
            cfg["theme"] = DEFAULTS["theme"]
        if cfg["wallpaper"] not in WALLPAPERS:
            cfg["wallpaper"] = DEFAULTS["wallpaper"]
        return cfg

    state = {
        "cfg": load_cfg(),
        "tab": 0,
        "craving_tracker": None,
        "run": object(),
        "picker": None,
        "busy": False,
        "compact": False,
        "drag": None,
        "last_px": 0,
    }
    try:
        state["tab"] = clamp(int(state["cfg"]["start_tab"]), 0, 2)
    except ValueError:
        state["tab"] = 0

    def cfg(key):
        return state["cfg"][key]

    def cfg_bool(key):
        return cfg(key) == "1"

    def cfg_float(key):
        try:
            return float(cfg(key))
        except ValueError:
            return float(DEFAULTS[key])

    def cfg_int(key):
        try:
            return int(float(cfg(key)))
        except ValueError:
            return int(float(DEFAULTS[key]))

    def set_cfg(key, value):
        state["cfg"][key] = str(value)
        store.set_setting(key, value)

    body = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=14,
        scroll_interval=60,
    )

    # ---------- look: theme, wallpaper, glass ----------
    def T():
        accent, card_bg, muted = THEMES[cfg("theme")]
        base, _ = WALLPAPERS[cfg("wallpaper")]
        return {"accent": accent, "card": card_bg, "muted": muted, "base": base}

    def glows():
        base, colors = WALLPAPERS[cfg("wallpaper")]
        if colors is None:
            a = T()["accent"]
            colors = [a, mix(a, "#7C3AED", 0.5), mix(a, "#06B6D4", 0.5)]
        return base, colors

    def tint():
        base, colors = glows()
        return mix(base, colors[0], 0.22)

    def glass_fill(strength=None):
        g = cfg_float("glass") if strength is None else strength
        tn = tint()
        top = ft.Colors.with_opacity(0.10 + 0.55 * g, mix("#FFFFFF", tn, 0.20 + 0.70 * g))
        bot = ft.Colors.with_opacity(0.04 + 0.55 * g, mix("#FFFFFF", tn, 0.55 + 0.45 * g))
        return ft.LinearGradient(
            begin=ft.alignment.top_left,
            end=ft.alignment.bottom_right,
            colors=[top, bot],
        )

    def glass_blur():
        s = 12 + 22 * cfg_float("glass")
        return ft.Blur(s, s, ft.BlurTileMode.MIRROR)

    def glass_border():
        return ft.border.all(1, ft.Colors.with_opacity(0.22, WHITE))

    def build_wallpaper():
        base, colors = glows()
        spots = [
            dict(left=-140, top=-100, size=460, c=colors[0], a=0.50),
            dict(right=-170, top=240, size=440, c=colors[1], a=0.42),
            dict(left=-110, bottom=-130, size=460, c=colors[2], a=0.40),
        ]
        layers = [ft.Container(bgcolor=base, left=0, right=0, top=0, bottom=0)]
        for s in spots:
            kw = {k: v for k, v in s.items() if k in ("left", "right", "top", "bottom")}
            layers.append(
                ft.Container(
                    width=s["size"],
                    height=s["size"],
                    gradient=ft.RadialGradient(
                        center=ft.alignment.center,
                        radius=0.5,
                        colors=[
                            ft.Colors.with_opacity(s["a"], s["c"]),
                            ft.Colors.with_opacity(0.0, s["c"]),
                        ],
                    ),
                    **kw,
                )
            )
        return layers

    wallpaper = ft.Stack(build_wallpaper(), left=0, right=0, top=0, bottom=0)

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    def snack(msg):
        page.open(ft.SnackBar(ft.Text(msg)))

    def card(content, border=None, pad=18, radius=26):
        th = T()
        if cfg_bool("glass_cards"):
            return ft.Container(
                content=content,
                gradient=glass_fill(),
                blur=glass_blur(),
                border=border or glass_border(),
                border_radius=radius,
                padding=pad,
            )
        return ft.Container(
            content=content,
            bgcolor=th["card"],
            border=border or ft.border.all(1, ft.Colors.with_opacity(0.35, th["accent"])),
            border_radius=radius,
            padding=pad,
        )

    def title(text, trailing=None):
        row = [ft.Text(text, size=28, weight=ft.FontWeight.W_600, expand=True)]
        if trailing:
            row.append(trailing)
        return ft.Row(row)

    def confirm(heading, text, on_yes, yes_label="Confirm"):
        dlg = ft.AlertDialog(modal=True, title=ft.Text(heading), content=ft.Text(text))

        def yes(e):
            page.close(dlg)
            on_yes()

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda e: page.close(dlg)),
            ft.TextButton(yes_label, on_click=yes),
        ]
        page.open(dlg)

    def habit_name(t, idx):
        return f"Habit {idx + 1}" if cfg_bool("discreet") else t["name"]

    def habit_icon(t):
        return ft.Icons.LOCK_OUTLINE if cfg_bool("discreet") else icon_for(t["preset"])

    # ---------- trackers (home) ----------
    def slip_dialog(tid):
        note = ft.TextField(label="What happened? (optional)", multiline=True)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Start again"),
            content=ft.Column(
                [
                    ft.Text(
                        "A slip is data, not failure. Your best streak is kept and your counter restarts."
                    ),
                    note,
                ],
                tight=True,
            ),
        )

        def ok(e):
            store.relapse(tid, note.value or "")
            page.close(dlg)
            render()

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda e: page.close(dlg)),
            ft.TextButton("Reset counter", on_click=ok),
        ]
        page.open(dlg)

    def go_craving(tid):
        state["craving_tracker"] = tid
        change_tab(1)

    def tracker_card(t, idx):
        th = T()
        tid = t["id"]
        secs = time.time() - t["started"]
        d, h, m = split(secs)
        _, nxt, frac = milestone_progress(secs / 86400)
        best_d = split(max(t["best"], secs))[0]
        ring = ft.Stack(
            [
                ft.ProgressRing(
                    value=min(frac, 1.0),
                    width=112,
                    height=112,
                    stroke_width=9,
                    color=th["accent"],
                    bgcolor=ft.Colors.with_opacity(0.18, WHITE),
                ),
                ft.Container(
                    ft.Column(
                        [
                            ft.Text(str(d), size=34, weight=ft.FontWeight.W_700),
                            ft.Text("days", size=12, color=th["muted"]),
                        ],
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    width=112,
                    height=112,
                    alignment=ft.alignment.center,
                ),
            ],
            width=112,
            height=112,
        )
        goal = f"Next goal: {nxt} days" if nxt else "All milestones reached"
        lines = []
        if cfg_bool("show_hm"):
            lines.append(ft.Text(f"{d}d {h}h {m}m", size=15))
        lines.append(ft.Text(f"{goal}  ·  best {best_d}d", size=12, color=th["muted"]))
        info = ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(habit_icon(t), color=th["accent"], size=22),
                        ft.Text(
                            habit_name(t, idx), size=18, weight=ft.FontWeight.W_600, expand=True
                        ),
                        ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            icon_size=20,
                            tooltip="Delete tracker",
                            on_click=lambda e, i=tid: confirm(
                                "Delete tracker",
                                "This removes the tracker and its history.",
                                lambda: (store.delete_tracker(i), render()),
                                "Delete",
                            ),
                        ),
                    ],
                    spacing=8,
                )
            ]
            + lines,
            spacing=4,
            expand=True,
        )
        return card(
            ft.Column(
                [
                    ft.Row([ring, info], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Row(
                        [
                            ft.FilledTonalButton(
                                "Craving",
                                icon=ft.Icons.FAVORITE_BORDER,
                                on_click=lambda e, i=tid: go_craving(i),
                                expand=True,
                            ),
                            ft.TextButton("I slipped", on_click=lambda e, i=tid: slip_dialog(i)),
                        ]
                    ),
                ],
                spacing=12,
            )
        )

    def add_dialog(e=None):
        preset = ft.Dropdown(
            label="What are you quitting?",
            value="nofap",
            options=[ft.dropdown.Option(key=k, text=v[0]) for k, v in PRESETS.items()],
        )
        custom = ft.TextField(label="Name your habit", visible=False)
        ago = ft.TextField(
            label="Days already clean", value="0", keyboard_type=ft.KeyboardType.NUMBER
        )

        def on_preset(ev):
            custom.visible = preset.value == "custom"
            custom.update()

        preset.on_change = on_preset
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("New tracker"),
            content=ft.Column([preset, custom, ago], tight=True, width=320),
        )

        def save(ev):
            name = (custom.value or "").strip() or PRESETS[preset.value][0]
            try:
                days = max(0, int(ago.value or 0))
            except ValueError:
                days = 0
            store.add_tracker(name, preset.value, time.time() - days * 86400)
            page.close(dlg)
            render()

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda ev: page.close(dlg)),
            ft.TextButton("Start", on_click=save),
        ]
        page.open(dlg)

    def trackers_view():
        th = T()
        ts = store.trackers()
        out = [
            title(
                "Your trackers",
                ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=add_dialog),
            )
        ]
        if cfg_bool("greeting"):
            hour = datetime.now().hour
            greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
            out.append(ft.Text(greet + ". One day at a time.", color=th["muted"]))
        if ts:
            longest = max(split(time.time() - t["started"])[0] for t in ts)
            out.append(
                ft.Row(
                    [
                        card(
                            ft.Column(
                                [
                                    ft.Text(str(len(ts)), size=26, weight=ft.FontWeight.W_700),
                                    ft.Text("tracking", size=12, color=th["muted"]),
                                ],
                                spacing=0,
                            ),
                            pad=14,
                        ),
                        card(
                            ft.Column(
                                [
                                    ft.Text(f"{longest}d", size=26, weight=ft.FontWeight.W_700),
                                    ft.Text("longest streak now", size=12, color=th["muted"]),
                                ],
                                spacing=0,
                            ),
                            pad=14,
                        ),
                    ],
                    spacing=12,
                )
            )
        else:
            out.append(
                card(
                    ft.Column(
                        [
                            ft.Text("Start your first tracker", size=18, weight=ft.FontWeight.W_600),
                            ft.Text(
                                "Pick any habit you want to quit. You can track several at once.",
                                color=th["muted"],
                            ),
                        ]
                    )
                )
            )
        out += [tracker_card(t, i) for i, t in enumerate(ts)]
        return out

    # ---------- craving ----------
    def craving_view():
        th = T()
        ts = store.trackers()
        if not ts:
            return [title("Craving help"), ft.Text("Add a tracker first.", color=th["muted"])]
        ids = [t["id"] for t in ts]
        if state["craving_tracker"] not in ids:
            state["craving_tracker"] = ids[0]
        token = state["run"]
        total = cfg_int("timer_min") * 60
        pace = max(2, cfg_int("breath_s"))

        picker = ft.Dropdown(
            label="Which habit?",
            value=str(state["craving_tracker"]),
            options=[
                ft.dropdown.Option(key=str(t["id"]), text=habit_name(t, i))
                for i, t in enumerate(ts)
            ],
            on_change=lambda e: state.update(craving_tracker=int(e.control.value)),
        )
        intensity = ft.Slider(min=1, max=10, divisions=9, value=5, label="{value}")
        orb = ft.Container(
            width=140,
            height=140,
            border_radius=70,
            gradient=glass_fill(0.3),
            border=ft.border.all(2, th["accent"]),
            scale=0.7,
            animate_scale=ft.Animation(pace * 1000, ft.AnimationCurve.EASE_IN_OUT),
        )
        breath = ft.Text("Breathe in…", size=20, text_align=ft.TextAlign.CENTER)
        clock = ft.Text(f"{total // 60}:00", size=44, weight=ft.FontWeight.W_600)
        timer = {"on": False}
        label_idle = f"Start {total // 60} minute wait"
        start_btn = ft.FilledTonalButton(label_idle)

        def breathe():
            big = False
            while state["run"] is token:
                big = not big
                orb.scale = 1.0 if big else 0.7
                breath.value = "Breathe in…" if big else "Breathe out…"
                safe_update()
                time.sleep(pace)

        def toggle_timer(e):
            if timer["on"]:
                timer["on"] = False
                return
            timer["on"] = True
            start_btn.text = "Stop"
            safe_update()

            def loop():
                left = total
                while left > 0 and timer["on"] and state["run"] is token:
                    time.sleep(1)
                    left -= 1
                    clock.value = f"{left // 60}:{left % 60:02d}"
                    safe_update()
                done = left <= 0
                timer["on"] = False
                clock.value = "0:00" if done else f"{total // 60}:00"
                start_btn.text = "Well done. Start again" if done else label_idle
                safe_update()

            threading.Thread(target=loop, daemon=True).start()

        start_btn.on_click = toggle_timer

        def resisted(e):
            store.log_craving(state["craving_tracker"], int(intensity.value), True)
            snack("Logged. That one passed.")

        def slipped(e):
            store.log_craving(state["craving_tracker"], int(intensity.value), False)
            slip_dialog(state["craving_tracker"])

        threading.Thread(target=breathe, daemon=True).start()

        return [
            title("Craving help"),
            picker,
            ft.Text("How strong is it right now?", color=th["muted"]),
            intensity,
            ft.Container(orb, alignment=ft.alignment.center, padding=10),
            ft.Container(breath, alignment=ft.alignment.center),
            card(
                ft.Column(
                    [ft.Text("Wait it out", color=th["muted"]), clock, start_btn],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            ),
            card(
                ft.Column(
                    [ft.Text("Try this", weight=ft.FontWeight.W_600)]
                    + [ft.Text("•  " + t, color=th["muted"]) for t in TIPS]
                )
            ),
            card(
                ft.Text(
                    "In danger, or thinking about harming yourself? Call your local emergency number "
                    "now (112 in the EU, 911 in the US). Quitting some substances, such as alcohol, "
                    "can be medically dangerous. Talk to a doctor before stopping suddenly.",
                    size=12,
                    color=th["muted"],
                ),
                border=ft.border.all(1, ft.Colors.RED_400),
            ),
            ft.Row(
                [
                    ft.FilledButton("I resisted it", icon=ft.Icons.CHECK, on_click=resisted, expand=True),
                    ft.OutlinedButton("I slipped", on_click=slipped, expand=True),
                ]
            ),
        ]

    # ---------- progress ----------
    def progress_view():
        th = T()
        ts = store.trackers()
        out = [title("Progress")]
        if not ts:
            return out + [ft.Text("No trackers yet.", color=th["muted"])]
        for idx, t in enumerate(ts):
            secs = time.time() - t["started"]
            _, nxt, frac = milestone_progress(secs / 86400)
            days = secs / 86400
            label = (
                f"Next milestone: {nxt} days ({int(nxt - days) + 1} to go)"
                if nxt
                else "All milestones reached"
            )
            counts = store.cravings_by_day(t["id"], 7)
            top = max(counts) or 1
            bars = ft.Row(
                [
                    ft.Container(
                        width=24,
                        height=6 + int(44 * c / top),
                        bgcolor=th["accent"] if c else ft.Colors.with_opacity(0.2, WHITE),
                        border_radius=6,
                    )
                    for c in counts
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.END,
                height=52,
            )
            out.append(
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(habit_icon(t), color=th["accent"]),
                                    ft.Text(habit_name(t, idx), size=17, weight=ft.FontWeight.W_600),
                                ]
                            ),
                            ft.Text(label, color=th["muted"], size=13),
                            ft.ProgressBar(
                                value=min(frac, 1.0),
                                color=th["accent"],
                                bgcolor=ft.Colors.with_opacity(0.18, WHITE),
                                bar_height=8,
                            ),
                            ft.Text(
                                f"Best {split(max(t['best'], secs))[0]}d  ·  resets {store.relapse_count(t['id'])}"
                                f"  ·  cravings resisted {store.resisted_count(t['id'])}",
                                size=13,
                            ),
                            ft.Text("Cravings resisted, last 7 days", size=12, color=th["muted"]),
                            bars,
                        ],
                        spacing=10,
                    )
                )
            )
        return out

    # ---------- backup ----------
    def refresh_all():
        wallpaper.controls = build_wallpaper()
        apply_theme()
        restyle_bar()
        render()

    def do_restore(text):
        try:
            data = json.loads(text)
            store.import_data(data)
        except Exception:
            snack("That backup couldn't be read. Your data wasn't changed.")
            return
        state["cfg"] = load_cfg()
        state["craving_tracker"] = None
        refresh_all()
        snack("Backup restored.")

    def on_picker(e: ft.FilePickerResultEvent):
        mode = state["picker"]
        state["picker"] = None
        if mode == "export":
            payload = state.get("export_bytes")
            if e.path and payload:
                try:
                    with open(e.path, "wb") as f:
                        f.write(payload)
                except Exception:
                    pass
            if e.path or state.get("export_native"):
                snack("Backup exported. Check your chosen location.")
            else:
                snack("Export cancelled.")
        elif mode == "import" and e.files:
            try:
                with open(e.files[0].path, "r", encoding="utf-8") as f:
                    text = f.read()
            except Exception:
                snack("Couldn't open that file. Try Restore from text instead.")
                return
            confirm(
                "Restore backup",
                "This replaces everything in the app with the backup.",
                lambda: do_restore(text),
                "Restore",
            )

    picker = ft.FilePicker(on_result=on_picker)
    page.overlay.append(picker)

    def backup_text():
        return json.dumps(store.export_data(), indent=2)

    def export_file(e):
        payload = backup_text().encode("utf-8")
        state["picker"] = "export"
        state["export_bytes"] = payload
        name = "clearpath-backup-" + datetime.now().strftime("%Y%m%d") + ".json"
        try:
            picker.save_file(
                dialog_title="Save backup (pick Google Drive to store it there)",
                file_name=name,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["json"],
                src_bytes=payload,
            )
            state["export_native"] = True
        except TypeError:
            state["export_native"] = False
            picker.save_file(
                dialog_title="Save backup",
                file_name=name,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["json"],
            )

    def import_file(e):
        state["picker"] = "import"
        picker.pick_files(
            dialog_title="Choose a ClearPath backup",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["json"],
        )

    def copy_backup(e):
        page.set_clipboard(backup_text())
        snack("Backup text copied. Paste it somewhere safe.")

    def restore_text_dialog(e):
        field = ft.TextField(label="Paste backup text", multiline=True, min_lines=4, max_lines=8)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Restore from text"),
            content=ft.Column([field], tight=True, width=320),
        )

        def go(ev):
            text = field.value or ""
            page.close(dlg)
            confirm(
                "Restore backup",
                "This replaces everything in the app with the backup.",
                lambda: do_restore(text),
                "Restore",
            )

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda ev: page.close(dlg)),
            ft.TextButton("Restore", on_click=go),
        ]
        page.open(dlg)

    # ---------- settings ----------
    def apply_theme():
        th = T()
        page.bgcolor = th["base"]
        page.theme = ft.Theme(color_scheme_seed=th["accent"])

    def pick(key, value, after=None):
        set_cfg(key, value)
        (after or render)()

    def appearance_changed():
        refresh_all()

    def bar_changed():
        restyle_bar()
        render()

    def divider():
        return ft.Divider(height=1, color=ft.Colors.with_opacity(0.12, WHITE))

    def group(heading, rows):
        th = T()
        inner = []
        for i, r in enumerate(rows):
            if i:
                inner.append(divider())
            inner.append(r)
        return ft.Column(
            [
                ft.Text(heading.upper(), size=12, color=th["muted"], weight=ft.FontWeight.W_600),
                card(ft.Column(inner, spacing=10), pad=16),
            ],
            spacing=6,
        )

    def label_block(label, sub=None):
        th = T()
        parts = [ft.Text(label, size=15)]
        if sub:
            parts.append(ft.Text(sub, size=12, color=th["muted"]))
        return ft.Column(parts, spacing=2, expand=True)

    def switch_row(label, key, sub=None, after=None):
        th = T()

        def on_change(e):
            pick(key, "1" if e.control.value else "0", after)

        return ft.Row(
            [
                label_block(label, sub),
                ft.Switch(value=cfg_bool(key), active_color=th["accent"], on_change=on_change),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def seg_row(label, key, options, sub=None, after=None):
        th = T()
        chips = []
        for val, text in options:
            sel = str(val) == str(cfg(key))
            chips.append(
                ft.Container(
                    ft.Text(
                        text,
                        size=13,
                        weight=ft.FontWeight.W_600 if sel else ft.FontWeight.W_400,
                        color=BLACK if sel else WHITE,
                    ),
                    padding=ft.padding.symmetric(horizontal=14, vertical=8),
                    border_radius=18,
                    bgcolor=th["accent"] if sel else ft.Colors.with_opacity(0.12, WHITE),
                    on_click=lambda e, v=val: pick(key, v, after),
                )
            )
        return ft.Column(
            [label_block(label, sub), ft.Row(chips, wrap=True, spacing=8, run_spacing=8)],
            spacing=8,
        )

    def glass_slider_row():
        th = T()

        def on_change(e):
            state["cfg"]["glass"] = str(round(e.control.value, 2))
            restyle_bar()
            safe_update()

        def on_end(e):
            set_cfg("glass", round(e.control.value, 2))
            render()

        return ft.Column(
            [
                label_block("Liquid Glass", "Drag to change how clear or tinted the glass looks"),
                ft.Slider(
                    min=0,
                    max=1,
                    divisions=20,
                    value=cfg_float("glass"),
                    active_color=th["accent"],
                    on_change=on_change,
                    on_change_end=on_end,
                ),
                ft.Row(
                    [
                        ft.Text("More clear", size=11, color=th["muted"]),
                        ft.Text("Default", size=11, color=th["muted"]),
                        ft.Text("More tinted", size=11, color=th["muted"]),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ],
            spacing=4,
        )

    def wallpaper_row():
        th = T()
        chips = []
        for name, (base, colors) in WALLPAPERS.items():
            cols = colors or [th["accent"], mix(th["accent"], "#7C3AED", 0.5), mix(th["accent"], "#06B6D4", 0.5)]
            sel = name == cfg("wallpaper")
            chips.append(
                ft.Column(
                    [
                        ft.Container(
                            width=58,
                            height=58,
                            border_radius=18,
                            gradient=ft.LinearGradient(
                                begin=ft.alignment.top_left,
                                end=ft.alignment.bottom_right,
                                colors=[mix(base, cols[0], 0.7), mix(base, cols[1], 0.55), mix(base, cols[2], 0.5)],
                            ),
                            border=ft.border.all(3, WHITE if sel else ft.Colors.with_opacity(0.15, WHITE)),
                            on_click=lambda e, n=name: pick("wallpaper", n, appearance_changed),
                        ),
                        ft.Text(name, size=11, color=th["muted"]),
                    ],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return ft.Column(
            [label_block("Wallpaper", "The glass blurs whatever is behind it"), ft.Row(chips, wrap=True, spacing=12, run_spacing=10)],
            spacing=10,
        )

    def accent_row():
        th = T()
        sw = []
        for name, (accent, _, _) in THEMES.items():
            sel = name == cfg("theme")
            sw.append(
                ft.Column(
                    [
                        ft.Container(
                            ft.Icon(ft.Icons.CHECK, color=BLACK, size=22) if sel else None,
                            width=48,
                            height=48,
                            border_radius=24,
                            bgcolor=accent,
                            alignment=ft.alignment.center,
                            border=ft.border.all(3, WHITE if sel else ft.Colors.TRANSPARENT),
                            on_click=lambda e, n=name: pick("theme", n, appearance_changed),
                        ),
                        ft.Text(name, size=11, color=th["muted"]),
                    ],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return ft.Column(
            [label_block("Accent color"), ft.Row(sw, wrap=True, spacing=12, run_spacing=10)],
            spacing=10,
        )

    def reset_dialog(e):
        confirm(
            "Reset all data",
            "This deletes every tracker, streak, and craving log on this device. "
            "Your settings are kept. Export a backup first if you might want it back.",
            lambda: (store.reset_data(), state.update(craving_tracker=None), render(), snack("All data deleted.")),
            "Delete everything",
        )

    def settings_view():
        th = T()
        return [
            title("Settings"),
            group(
                "Appearance",
                [
                    glass_slider_row(),
                    switch_row("Glass cards", "glass_cards", "Turn off for solid cards", after=bar_changed),
                    wallpaper_row(),
                    accent_row(),
                ],
            ),
            group(
                "Tab bar",
                [
                    switch_row("Show labels", "labels", after=bar_changed),
                    switch_row("Shrink on scroll", "shrink", "Collapses the bar while you scroll down", after=bar_changed),
                    seg_row("Page transition", "transition", [("Slide", "Slide"), ("Fade", "Fade"), ("None", "None")]),
                    seg_row("Open app on", "start_tab", [("0", "Trackers"), ("1", "Craving"), ("2", "Progress")]),
                ],
            ),
            group(
                "Tracking and cravings",
                [
                    seg_row("Craving timer", "timer_min", [("5", "5 min"), ("10", "10 min"), ("15", "15 min"), ("20", "20 min")]),
                    seg_row("Breathing pace", "breath_s", [("3", "3 s"), ("4", "4 s"), ("5", "5 s"), ("6", "6 s")], "Seconds per breath in or out"),
                    switch_row("Show hours and minutes", "show_hm", "On tracker cards"),
                    switch_row("Greeting", "greeting"),
                ],
            ),
            group(
                "Privacy",
                [
                    switch_row(
                        "Discreet mode",
                        "discreet",
                        "Shows Habit 1, Habit 2 and a lock icon instead of habit names",
                    ),
                ],
            ),
            group(
                "Backup",
                [
                    ft.Column(
                        [
                            ft.Text(
                                "Export saves one file with all your trackers and history. "
                                "Choose Google Drive in the save dialog to keep it there.",
                                color=th["muted"],
                                size=13,
                            ),
                            ft.FilledButton("Export backup", icon=ft.Icons.UPLOAD_FILE, on_click=export_file),
                            ft.OutlinedButton("Restore from file", icon=ft.Icons.DOWNLOAD, on_click=import_file),
                        ],
                        spacing=10,
                    ),
                    ft.Column(
                        [
                            ft.Text("If the file dialogs don't work on your device:", size=12, color=th["muted"]),
                            ft.Row(
                                [
                                    ft.TextButton("Copy backup text", on_click=copy_backup),
                                    ft.TextButton("Restore from text", on_click=restore_text_dialog),
                                ],
                                wrap=True,
                            ),
                        ],
                        spacing=4,
                    ),
                ],
            ),
            group(
                "Data",
                [
                    ft.TextButton(
                        "Reset all data",
                        icon=ft.Icons.DELETE_FOREVER_OUTLINED,
                        style=ft.ButtonStyle(color=ft.Colors.RED_300),
                        on_click=reset_dialog,
                    )
                ],
            ),
            group(
                "About",
                [
                    ft.Column(
                        [
                            ft.Text(f"ClearPath {APP_VERSION}", size=15),
                            ft.Text(
                                "Your data lives only on this device. A backup file contains your habits "
                                "and notes in plain text, so store it somewhere private.",
                                color=th["muted"],
                                size=12,
                            ),
                        ],
                        spacing=4,
                    )
                ],
            ),
        ]

    # ---------- shell: glass tab bar with lens, shrink on scroll, page transitions ----------
    views = [trackers_view, craving_view, progress_view, settings_view]
    TABS = [
        ("Trackers", ft.Icons.TIMER_OUTLINED),
        ("Craving", ft.Icons.FAVORITE_BORDER),
        ("Progress", ft.Icons.BAR_CHART),
        ("Settings", ft.Icons.SETTINGS_OUTLINED),
    ]
    N = len(TABS)
    PAD = 6
    lock = threading.Lock()
    spring = ft.Animation(420, ft.AnimationCurve.EASE_OUT_BACK)
    quick = ft.Animation(70, ft.AnimationCurve.LINEAR)

    def dims():
        compact = state["compact"] and cfg_bool("shrink")
        labels = cfg_bool("labels") and not compact
        bar_h = 66 if labels else 54
        inner = bar_h - 2 * PAD
        base_w = max(280, min((page.width or 380) - 32, 420))
        bar_w = base_w * (0.74 if compact else 1.0)
        return compact, labels, bar_h, inner, bar_w, (bar_w - 2 * PAD) / N

    def render():
        body.controls = views[state["tab"]]()
        safe_update()

    icons, labels_, items = [], [], []
    for idx, (label, icon) in enumerate(TABS):
        ic = ft.Icon(icon, size=24)
        lb = ft.Text(label, size=11)
        icons.append(ic)
        labels_.append(lb)
        items.append(
            ft.Container(
                ft.Column(
                    [ic, lb],
                    spacing=2,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                alignment=ft.alignment.center,
                on_click=lambda e, i=idx: change_tab(i),
            )
        )

    lens = ft.Container(
        top=PAD,
        scale=1.0,
        animate_position=spring,
        animate_scale=ft.Animation(220, ft.AnimationCurve.EASE_OUT_BACK),
        animate=ft.Animation(300, ft.AnimationCurve.EASE_OUT),
    )
    items_row = ft.Row(items, spacing=0, left=PAD, top=PAD)
    bar_stack = ft.Stack([lens, items_row])
    glass = ft.Container(
        bar_stack,
        animate=ft.Animation(300, ft.AnimationCurve.EASE_OUT),
        shadow=ft.BoxShadow(
            blur_radius=32,
            color=ft.Colors.with_opacity(0.45, BLACK),
            offset=ft.Offset(0, 10),
        ),
    )

    def restyle_bar():
        th = T()
        compact, labels, bar_h, inner, bar_w, item_w = dims()
        sel = state["drag"] if state["drag"] is not None else state["tab"]
        glass.width = bar_w
        glass.height = bar_h
        glass.border_radius = bar_h / 2
        glass.gradient = glass_fill()
        glass.blur = glass_blur()
        glass.border = glass_border()
        bar_stack.width = bar_w
        bar_stack.height = bar_h
        bar_wrap.height = bar_h
        lens.width = item_w
        lens.height = inner
        lens.border_radius = inner / 2
        lens.gradient = ft.LinearGradient(
            begin=ft.alignment.top_center,
            end=ft.alignment.bottom_center,
            colors=[
                ft.Colors.with_opacity(0.34, WHITE),
                ft.Colors.with_opacity(0.10, th["accent"]),
            ],
        )
        lens.border = ft.border.all(1, ft.Colors.with_opacity(0.5, WHITE))
        if state["drag"] is None:
            lens.left = PAD + state["tab"] * item_w
        for i, it in enumerate(items):
            it.width = item_w
            it.height = inner
            it.border_radius = inner / 2
            on = i == sel
            icons[i].color = th["accent"] if on else th["muted"]
            icons[i].size = 22 if not labels else 24
            labels_[i].visible = labels
            labels_[i].color = th["accent"] if on else th["muted"]
            labels_[i].weight = ft.FontWeight.W_600 if on else ft.FontWeight.W_400

    def swap(i):
        body.controls = views[i]()
        try:
            body.scroll_to(offset=0, duration=0)
        except Exception:
            pass

    fast_out = ft.Animation(170, ft.AnimationCurve.EASE_IN_CUBIC)
    slide_in = ft.Animation(280, ft.AnimationCurve.EASE_OUT_CUBIC)

    content = ft.Container(
        body,
        left=0,
        right=0,
        top=0,
        bottom=0,
        offset=ft.Offset(0, 0),
        opacity=1,
        padding=ft.padding.only(left=18, right=18, top=18, bottom=66 + 40),
    )

    def change_tab(i):
        if i == state["tab"] or not lock.acquire(blocking=False):
            return
        try:
            state["busy"] = True
            direction = 1 if i > state["tab"] else -1
            state["tab"] = i
            state["run"] = object()
            state["compact"] = False
            state["last_px"] = 0
            restyle_bar()
            mode = cfg("transition")
            if mode == "None":
                swap(i)
                safe_update()
                return
            content.animate_opacity = fast_out
            content.opacity = 0
            if mode == "Slide":
                content.animate_offset = fast_out
                content.offset = ft.Offset(-direction, 0)
            safe_update()
            time.sleep(0.19)
            content.animate_offset = None
            content.animate_opacity = None
            content.offset = ft.Offset(direction if mode == "Slide" else 0, 0)
            swap(i)
            safe_update()
            time.sleep(0.05)
            content.animate_offset = slide_in
            content.animate_opacity = slide_in
            content.offset = ft.Offset(0, 0)
            content.opacity = 1
            safe_update()
        finally:
            state["busy"] = False
            lock.release()

    # drag across the bar: the lens follows your finger, and the tab changes on release
    def drag_update(e):
        try:
            x = e.local_x
        except Exception:
            return
        _, _, _, _, bar_w, item_w = dims()
        idx = clamp(int((x - PAD) // item_w), 0, N - 1)
        state["drag"] = idx
        lens.animate_position = quick
        lens.scale = 1.12
        lens.left = clamp(x - item_w / 2, PAD, PAD + (N - 1) * item_w)
        restyle_bar()
        safe_update()

    def drag_end(e):
        idx = state["drag"]
        state["drag"] = None
        lens.animate_position = spring
        lens.scale = 1.0
        if idx is None:
            return
        if idx == state["tab"]:
            restyle_bar()
            safe_update()
        else:
            change_tab(idx)

    def on_scroll(e):
        if not cfg_bool("shrink") or state["busy"]:
            return
        try:
            px = e.pixels
        except Exception:
            return
        delta = px - state["last_px"]
        state["last_px"] = px
        if not state["compact"] and delta > 8 and px > 60:
            state["compact"] = True
        elif state["compact"] and (delta < -8 or px < 30):
            state["compact"] = False
        else:
            return
        restyle_bar()
        safe_update()

    body.on_scroll = on_scroll

    def on_resize(e=None):
        restyle_bar()
        safe_update()

    page.on_resized = on_resize
    page.on_resize = on_resize

    bar_wrap = ft.Container(
        ft.GestureDetector(
            content=glass,
            on_horizontal_drag_update=drag_update,
            on_horizontal_drag_end=drag_end,
            drag_interval=16,
        ),
        left=0,
        right=0,
        bottom=14,
        alignment=ft.alignment.center,
    )

    apply_theme()
    restyle_bar()
    page.add(
        ft.Stack(
            [
                wallpaper,
                ft.Container(
                    ft.SafeArea(ft.Stack([content, bar_wrap], expand=True), expand=True),
                    left=0,
                    right=0,
                    top=0,
                    bottom=0,
                ),
            ],
            expand=True,
        )
    )

    def ticker():
        while True:
            time.sleep(30)
            if state["tab"] == 0 and not state["busy"] and state["drag"] is None:
                body.controls = trackers_view()
                safe_update()

    threading.Thread(target=ticker, daemon=True).start()
    render()


if __name__ == "__main__":
    ft.app(target=main)

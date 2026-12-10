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
MILESTONES = [1, 3, 7, 14, 30, 60, 90, 180, 365]
TIPS = [
    "Urges rise, peak, and fade. Ride the wave for 10 minutes.",
    "Change your location. Leave the room or go outside.",
    "Move your body: walk, push-ups, stretch.",
    "Drink water and eat something.",
    "Text or call someone you trust.",
]

# name: (accent, page background, card background, muted text)
THEMES = {
    "Teal": ("#4DB6AC", "#000000", "#101616", "#8FA3A0"),
    "Ocean": ("#64B5F6", "#03060D", "#0E1522", "#8E9BB0"),
    "Violet": ("#B388FF", "#06040D", "#16111F", "#9D95AD"),
    "Crimson": ("#FF5370", "#0A0204", "#1C0B10", "#B09098"),
    "Amber": ("#FFB74D", "#090602", "#1C1408", "#B0A28E"),
    "Forest": ("#81C784", "#020A03", "#0E1A10", "#90A892"),
    "Mono": ("#E0E0E0", "#000000", "#141414", "#9A9A9A"),
}
DEFAULT_THEME = "Teal"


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


def main(page: ft.Page):
    page.title = "ClearPath"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0

    store = Store()
    saved = store.get_setting("theme", DEFAULT_THEME)
    state = {
        "tab": 0,
        "craving_tracker": None,
        "run": object(),
        "theme": saved if saved in THEMES else DEFAULT_THEME,
        "picker": None,
    }
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14)

    def T():
        accent, bg, card_bg, muted = THEMES[state["theme"]]
        return {"accent": accent, "bg": bg, "card": card_bg, "muted": muted}

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    def snack(msg):
        page.open(ft.SnackBar(ft.Text(msg)))

    def card(content, border=None, pad=18):
        t = T()
        return ft.Container(
            content=content,
            bgcolor=t["card"],
            border=ft.border.all(1, border or ft.Colors.with_opacity(0.35, t["accent"])),
            border_radius=22,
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
        nav.selected_index = 1
        show(1)

    def tracker_card(t):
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
                    bgcolor=ft.Colors.with_opacity(0.15, th["accent"]),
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
        info = ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(icon_for(t["preset"]), color=th["accent"], size=22),
                        ft.Text(t["name"], size=18, weight=ft.FontWeight.W_600, expand=True),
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
                ),
                ft.Text(f"{d}d {h}h {m}m", size=15),
                ft.Text(f"{goal}  ·  best {best_d}d", size=12, color=th["muted"]),
            ],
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
        hour = datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        out = [
            title(
                "Your trackers",
                ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=add_dialog),
            ),
            ft.Text(greet + ". One day at a time.", color=th["muted"]),
        ]
        if ts:
            longest = max(split(time.time() - t["started"])[0] for t in ts)
            out.append(
                ft.Row(
                    [
                        card(
                            ft.Column(
                                [ft.Text(str(len(ts)), size=26, weight=ft.FontWeight.W_700),
                                 ft.Text("tracking", size=12, color=th["muted"])],
                                spacing=0,
                            ),
                            pad=14,
                        ),
                        card(
                            ft.Column(
                                [ft.Text(f"{longest}d", size=26, weight=ft.FontWeight.W_700),
                                 ft.Text("longest streak now", size=12, color=th["muted"])],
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
        out += [tracker_card(t) for t in ts]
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

        picker = ft.Dropdown(
            label="Which habit?",
            value=str(state["craving_tracker"]),
            options=[ft.dropdown.Option(key=str(t["id"]), text=t["name"]) for t in ts],
            on_change=lambda e: state.update(craving_tracker=int(e.control.value)),
        )
        intensity = ft.Slider(min=1, max=10, divisions=9, value=5, label="{value}")
        orb = ft.Container(
            width=140,
            height=140,
            border_radius=70,
            bgcolor=ft.Colors.with_opacity(0.25, th["accent"]),
            border=ft.border.all(2, th["accent"]),
            scale=0.7,
            animate_scale=ft.Animation(4000, ft.AnimationCurve.EASE_IN_OUT),
        )
        breath = ft.Text("Breathe in…", size=20, text_align=ft.TextAlign.CENTER)
        clock = ft.Text("10:00", size=44, weight=ft.FontWeight.W_600)
        timer = {"on": False}
        start_btn = ft.FilledTonalButton("Start 10 minute wait")

        def breathe():
            big = False
            while state["run"] is token:
                big = not big
                orb.scale = 1.0 if big else 0.7
                breath.value = "Breathe in…" if big else "Breathe out…"
                safe_update()
                time.sleep(4)

        def toggle_timer(e):
            if timer["on"]:
                timer["on"] = False
                return
            timer["on"] = True
            start_btn.text = "Stop"
            safe_update()

            def loop():
                left = 600
                while left > 0 and timer["on"] and state["run"] is token:
                    time.sleep(1)
                    left -= 1
                    clock.value = f"{left // 60}:{left % 60:02d}"
                    safe_update()
                done = left <= 0
                timer["on"] = False
                clock.value = "0:00" if done else "10:00"
                start_btn.text = "Well done. Start again" if done else "Start 10 minute wait"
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
        for t in ts:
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
                        bgcolor=th["accent"] if c else ft.Colors.with_opacity(0.2, th["accent"]),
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
                                    ft.Icon(icon_for(t["preset"]), color=th["accent"]),
                                    ft.Text(t["name"], size=17, weight=ft.FontWeight.W_600),
                                ]
                            ),
                            ft.Text(label, color=th["muted"], size=13),
                            ft.ProgressBar(
                                value=min(frac, 1.0),
                                color=th["accent"],
                                bgcolor=ft.Colors.with_opacity(0.15, th["accent"]),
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

    # ---------- support ----------
    def contact_dialog(e=None):
        name = ft.TextField(label="Name")
        phone = ft.TextField(label="Phone", keyboard_type=ft.KeyboardType.PHONE)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Add a contact"),
            content=ft.Column([name, phone], tight=True, width=320),
        )

        def save(ev):
            if not (name.value or "").strip() or not (phone.value or "").strip():
                return
            store.add_contact(name.value.strip(), phone.value.strip())
            page.close(dlg)
            render()

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda ev: page.close(dlg)),
            ft.TextButton("Save", on_click=save),
        ]
        page.open(dlg)

    def support_view():
        th = T()
        out = [
            title("Support", ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=contact_dialog))
        ]
        contacts = store.contacts()
        for c in contacts:
            out.append(
                card(
                    ft.Row(
                        [
                            ft.Column(
                                [ft.Text(c["name"], size=16), ft.Text(c["phone"], color=th["muted"])],
                                expand=True,
                                spacing=2,
                            ),
                            ft.IconButton(
                                ft.Icons.PHONE,
                                tooltip="Call",
                                on_click=lambda e, p=c["phone"]: page.launch_url(f"tel:{p}"),
                            ),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                tooltip="Remove",
                                on_click=lambda e, i=c["id"]: (store.delete_contact(i), render()),
                            ),
                        ]
                    )
                )
            )
        if not contacts:
            out.append(ft.Text("Add people you can call when a craving hits.", color=th["muted"]))
        out.append(
            card(
                ft.Text(
                    "In danger, or thinking about harming yourself? Call your local emergency number "
                    "now (112 in the EU, 911 in the US). Quitting some substances, such as alcohol, "
                    "can be medically dangerous. Talk to a doctor before stopping suddenly."
                ),
                border=ft.Colors.RED_400,
            )
        )
        return out

    # ---------- settings: themes and backup ----------
    def apply_theme():
        th = T()
        page.bgcolor = th["bg"]
        page.theme = ft.Theme(color_scheme_seed=th["accent"])
        nav.bgcolor = th["card"]
        nav.indicator_color = ft.Colors.with_opacity(0.25, th["accent"])

    def set_theme(name):
        state["theme"] = name
        store.set_setting("theme", name)
        apply_theme()
        render()

    def do_restore(text):
        try:
            data = json.loads(text)
            store.import_data(data)
        except Exception:
            snack("That backup couldn't be read. Your data wasn't changed.")
            return
        saved_theme = store.get_setting("theme", DEFAULT_THEME)
        state["theme"] = saved_theme if saved_theme in THEMES else DEFAULT_THEME
        state["craving_tracker"] = None
        apply_theme()
        render()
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

    def settings_view():
        th = T()
        swatches = []
        for name, (accent, _, _, _) in THEMES.items():
            selected = name == state["theme"]
            swatches.append(
                ft.Column(
                    [
                        ft.Container(
                            ft.Icon(ft.Icons.CHECK, color=ft.Colors.BLACK, size=22) if selected else None,
                            width=52,
                            height=52,
                            border_radius=26,
                            bgcolor=accent,
                            alignment=ft.alignment.center,
                            border=ft.border.all(3, ft.Colors.WHITE if selected else ft.Colors.TRANSPARENT),
                            on_click=lambda e, n=name: set_theme(n),
                        ),
                        ft.Text(name, size=12, color=th["muted"]),
                    ],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return [
            title("Settings"),
            card(
                ft.Column(
                    [
                        ft.Text("Theme", size=18, weight=ft.FontWeight.W_600),
                        ft.Row(swatches, wrap=True, spacing=14, run_spacing=12),
                    ],
                    spacing=12,
                )
            ),
            card(
                ft.Column(
                    [
                        ft.Text("Backup", size=18, weight=ft.FontWeight.W_600),
                        ft.Text(
                            "Export saves one file with all your trackers and history. "
                            "Choose Google Drive in the save dialog to keep it there.",
                            color=th["muted"],
                            size=13,
                        ),
                        ft.FilledButton("Export backup", icon=ft.Icons.UPLOAD_FILE, on_click=export_file),
                        ft.OutlinedButton("Restore from file", icon=ft.Icons.DOWNLOAD, on_click=import_file),
                        ft.Divider(height=8),
                        ft.Text("If the file dialogs don't work on your device:", size=12, color=th["muted"]),
                        ft.Row(
                            [
                                ft.TextButton("Copy backup text", on_click=copy_backup),
                                ft.TextButton("Restore from text", on_click=restore_text_dialog),
                            ],
                            wrap=True,
                        ),
                    ],
                    spacing=10,
                )
            ),
            card(
                ft.Text(
                    "Your data lives only on this device. A backup file contains your habits and "
                    "notes in plain text, so store it somewhere private.",
                    color=th["muted"],
                    size=13,
                )
            ),
        ]

    # ---------- shell ----------
    views = [trackers_view, craving_view, progress_view, support_view, settings_view]

    def show(i):
        state["tab"] = i
        state["run"] = object()
        body.controls = views[i]()
        safe_update()

    def render():
        show(state["tab"])

    nav = ft.NavigationBar(
        selected_index=0,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.TIMER_OUTLINED, label="Trackers"),
            ft.NavigationBarDestination(icon=ft.Icons.FAVORITE_BORDER, label="Craving"),
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Progress"),
            ft.NavigationBarDestination(icon=ft.Icons.PEOPLE_OUTLINE, label="Support"),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS_OUTLINED, label="Settings"),
        ],
        on_change=lambda e: show(e.control.selected_index),
    )
    page.navigation_bar = nav
    apply_theme()
    page.add(ft.SafeArea(ft.Container(body, padding=18, expand=True), expand=True))

    def ticker():
        while True:
            time.sleep(30)
            if state["tab"] == 0:
                body.controls = trackers_view()
                safe_update()

    threading.Thread(target=ticker, daemon=True).start()
    render()


if __name__ == "__main__":
    ft.app(target=main)

import threading
import time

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
ACCENT = ft.Colors.TEAL_300
CARD = ft.Colors.GREY_900


def icon_for(preset):
    name = PRESETS.get(preset, PRESETS["custom"])[1]
    return getattr(ft.Icons, name, ft.Icons.CIRCLE)


def split(seconds):
    s = int(max(seconds, 0))
    return s // 86400, s % 86400 // 3600, s % 3600 // 60


def main(page: ft.Page):
    page.title = "ClearPath"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = ft.Colors.BLACK
    page.padding = 0

    store = Store()
    state = {"tab": 0, "craving_tracker": None, "run": object()}
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12)

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    def snack(msg):
        page.open(ft.SnackBar(ft.Text(msg)))

    def card(content, border=ft.Colors.TEAL_700):
        return ft.Container(
            content=content,
            bgcolor=CARD,
            border=ft.border.all(1, border),
            border_radius=16,
            padding=16,
        )

    def confirm(title, text, on_yes, yes_label="Confirm"):
        dlg = ft.AlertDialog(modal=True, title=ft.Text(title), content=ft.Text(text))

        def yes(e):
            page.close(dlg)
            on_yes()

        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda e: page.close(dlg)),
            ft.TextButton(yes_label, on_click=yes),
        ]
        page.open(dlg)

    # ---------- trackers ----------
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
        secs = time.time() - t["started"]
        d, h, m = split(secs)
        best_d = split(max(t["best"], secs))[0]
        tid = t["id"]
        return card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(icon_for(t["preset"]), color=ACCENT),
                            ft.Text(t["name"], size=18, weight=ft.FontWeight.W_500, expand=True),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                tooltip="Delete tracker",
                                on_click=lambda e, i=tid: confirm(
                                    "Delete tracker",
                                    "This removes the tracker and its history.",
                                    lambda: (store.delete_tracker(i), render()),
                                    "Delete",
                                ),
                            ),
                        ]
                    ),
                    ft.Row(
                        [ft.Text(str(d), size=52, weight=ft.FontWeight.W_500), ft.Text("days", size=16)],
                        vertical_alignment=ft.CrossAxisAlignment.END,
                    ),
                    ft.Text(f"{d}d {h}h {m}m  ·  best {best_d}d", color=ft.Colors.GREY_400),
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "Craving", icon=ft.Icons.FAVORITE_BORDER,
                                on_click=lambda e, i=tid: go_craving(i),
                            ),
                            ft.TextButton("I slipped", on_click=lambda e, i=tid: slip_dialog(i)),
                        ]
                    ),
                ],
                spacing=8,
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
        ts = store.trackers()
        out = [
            ft.Row(
                [
                    ft.Text("Your trackers", size=24, weight=ft.FontWeight.W_500, expand=True),
                    ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=add_dialog),
                ]
            )
        ]
        if not ts:
            out.append(
                card(
                    ft.Column(
                        [
                            ft.Text("Start your first tracker", size=18),
                            ft.Text(
                                "Pick any habit you want to quit. You can track several at once.",
                                color=ft.Colors.GREY_400,
                            ),
                        ]
                    )
                )
            )
        out += [tracker_card(t) for t in ts]
        return out

    # ---------- craving ----------
    def craving_view():
        ts = store.trackers()
        if not ts:
            return [ft.Text("Add a tracker first.", size=18)]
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
            width=130, height=130, border_radius=65, bgcolor=ft.Colors.TEAL_900,
            scale=0.7, animate_scale=ft.Animation(4000, ft.AnimationCurve.EASE_IN_OUT),
        )
        breath = ft.Text("Breathe in…", size=20, text_align=ft.TextAlign.CENTER)
        clock = ft.Text("10:00", size=40, weight=ft.FontWeight.W_500)
        timer = {"on": False}
        start_btn = ft.ElevatedButton("Start 10 minute wait")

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
            ft.Text("Craving help", size=24, weight=ft.FontWeight.W_500),
            picker,
            ft.Text("How strong is it right now?"),
            intensity,
            ft.Container(orb, alignment=ft.alignment.center, padding=8),
            ft.Container(breath, alignment=ft.alignment.center),
            card(
                ft.Column(
                    [
                        ft.Text("Wait it out", color=ft.Colors.GREY_400),
                        clock,
                        start_btn,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            ),
            card(ft.Column([ft.Text("Try this", weight=ft.FontWeight.W_500)] + [ft.Text("•  " + t) for t in TIPS])),
            ft.Row(
                [
                    ft.FilledButton("I resisted it", icon=ft.Icons.CHECK, on_click=resisted, expand=True),
                    ft.OutlinedButton("I slipped", on_click=slipped, expand=True),
                ]
            ),
        ]

    # ---------- progress ----------
    def progress_view():
        ts = store.trackers()
        out = [ft.Text("Progress", size=24, weight=ft.FontWeight.W_500)]
        if not ts:
            return out + [ft.Text("No trackers yet.", color=ft.Colors.GREY_400)]
        for t in ts:
            secs = time.time() - t["started"]
            days = secs / 86400
            nxt = next((m for m in MILESTONES if m > days), None)
            if nxt:
                label = f"Next milestone: {nxt} days ({int(nxt - days) + 1} to go)"
                val = days / nxt
            else:
                label, val = "All milestones reached", 1.0
            counts = store.cravings_by_day(t["id"], 7)
            top = max(counts) or 1
            bars = ft.Row(
                [
                    ft.Container(
                        width=22, height=6 + int(44 * c / top), bgcolor=ACCENT, border_radius=4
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
                            ft.Row([ft.Icon(icon_for(t["preset"]), color=ACCENT), ft.Text(t["name"], size=17)]),
                            ft.Text(label, color=ft.Colors.GREY_400),
                            ft.ProgressBar(value=min(val, 1.0), color=ACCENT, bgcolor=ft.Colors.GREY_800),
                            ft.Text(
                                f"Best {split(max(t['best'], secs))[0]}d  ·  resets {store.relapse_count(t['id'])}"
                                f"  ·  cravings resisted {store.resisted_count(t['id'])}",
                                size=13,
                            ),
                            ft.Text("Cravings resisted, last 7 days", size=12, color=ft.Colors.GREY_400),
                            bars,
                        ],
                        spacing=8,
                    )
                )
            )
        return out

    # ---------- support ----------
    def contact_dialog(e=None):
        name = ft.TextField(label="Name")
        phone = ft.TextField(label="Phone", keyboard_type=ft.KeyboardType.PHONE)
        dlg = ft.AlertDialog(
            modal=True, title=ft.Text("Add a contact"),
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
        out = [
            ft.Row(
                [
                    ft.Text("Support", size=24, weight=ft.FontWeight.W_500, expand=True),
                    ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=contact_dialog),
                ]
            )
        ]
        for c in store.contacts():
            out.append(
                card(
                    ft.Row(
                        [
                            ft.Column(
                                [ft.Text(c["name"], size=16), ft.Text(c["phone"], color=ft.Colors.GREY_400)],
                                expand=True, spacing=2,
                            ),
                            ft.IconButton(
                                ft.Icons.PHONE, tooltip="Call",
                                on_click=lambda e, p=c["phone"]: page.launch_url(f"tel:{p}"),
                            ),
                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE, tooltip="Remove",
                                on_click=lambda e, i=c["id"]: (store.delete_contact(i), render()),
                            ),
                        ]
                    )
                )
            )
        if not store.contacts():
            out.append(ft.Text("Add people you can call when a craving hits.", color=ft.Colors.GREY_400))
        out.append(
            card(
                ft.Text(
                    "In danger, or thinking about harming yourself? Call your local emergency number "
                    "now (112 in the EU, 911 in the US). Quitting some substances, such as alcohol, "
                    "can be medically dangerous. Talk to a doctor before stopping suddenly.",
                ),
                border=ft.Colors.RED_400,
            )
        )
        return out

    # ---------- shell ----------
    views = [trackers_view, craving_view, progress_view, support_view]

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
            ft.NavigationBarDestination(icon=ft.Icons.TIMER, label="Trackers"),
            ft.NavigationBarDestination(icon=ft.Icons.FAVORITE_BORDER, label="Craving"),
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Progress"),
            ft.NavigationBarDestination(icon=ft.Icons.PEOPLE_OUTLINE, label="Support"),
        ],
        on_change=lambda e: show(e.control.selected_index),
    )
    page.navigation_bar = nav
    page.add(ft.SafeArea(ft.Container(body, padding=16, expand=True), expand=True))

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

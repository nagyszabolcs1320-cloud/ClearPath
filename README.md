# ClearPath

Multi-habit streak tracker for Android, built with Python and Flet. Track porn/NoFap, smoking, vaping, alcohol, drugs, gambling, social media, gaming, sugar, caffeine, shopping, or any custom habit, each with its own streak.

All data stays on the device in a local SQLite file. No account, no cloud.

## Run on a computer

    pip install -r requirements.txt
    flet run main.py

## Build an Android APK

    pip install -r requirements.txt
    flet build apk

(Needs the Flutter SDK and Android toolchain, or a CI runner that has them, such as GitHub Actions.)

## Files

- `main.py`: UI (trackers, craving help, progress, support, settings)
- `storage.py`: SQLite storage, backup export and restore
- `assets/icon.png`: app icon
- `.github/workflows/build.yml`: builds the APK on GitHub

## Notes

- Flet is pinned to 0.28.3 because its API changes between releases.
- Not medical advice. Some substances, alcohol included, can be dangerous to stop suddenly.

## Version 2

- Home screen redesign with progress rings
- Seven color themes (Settings tab)
- Backup: export to a file (choose Google Drive in the save dialog) and restore from file or text

## Version 1.0.0

- Liquid Glass look: frosted translucent cards and tab bar over a wallpaper, with a More clear / More tinted slider
- Tab bar: glass lens that slides to the tab you tap or drag to, shrinks while you scroll, optional labels
- Page transitions: slide, fade, or none
- More settings: wallpaper, accent color, glass cards, tab bar options, start tab, craving timer length, breathing pace, discreet mode, greeting, hours and minutes, reset all data

## Releasing the APK

1. Open the **Actions** tab, choose **Build APK and publish release**, and tap **Run workflow**.
2. Enter a version such as `1.0.0` and start it. (Pushing a tag like `v1.0.0` does the same.)
3. When it finishes, the APK is on the repo's **Releases** page under **Assets**.

Each phone type gets its own APK. Most modern phones want the `arm64-v8a` file.
The release text comes from the matching section in `CHANGELOG.md`.

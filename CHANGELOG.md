# Changelog

All notable changes to ClearPath, in far more detail than anyone asked for.
Format loosely follows Keep a Changelog. Versions before 1.0.0 were private
builds and are listed here for the record.

## [1.0.0] - 2027-01-01

First public release. Everything below the "Added" heading is new or changed
since the last private build (0.3.0).

### Added

- Liquid Glass look across the whole app: frosted, translucent cards and tab
  bar with a soft highlight gradient, a thin light border, and backdrop blur.
- Liquid Glass slider in Settings, from More clear to More tinted, with the
  tab bar updating live while you drag it.
- Wallpapers for the glass to sit on: Aurora, Midnight, Sunset, Ocean,
  Graphite, and Accent (built from your accent color).
- Glass cards switch, so you can go back to solid cards.
- Tab bar lens: a glass pill that slides to the selected tab with a small
  bounce, and that you can press and drag across the bar. The tab changes when
  you let go.
- Shrink on scroll: the tab bar collapses to a compact icon capsule while you
  scroll down and expands when you scroll up or return to the top.
- Tab bar labels switch.
- Page transitions: Slide, Fade, or None. Pages also jump back to the top when
  you change tab.
- "Open app on" setting (Trackers, Craving, or Progress).
- Craving timer length setting: 5, 10, 15, or 20 minutes.
- Breathing pace setting: 3, 4, 5, or 6 seconds per breath in or out.
- "Show hours and minutes" switch for tracker cards.
- Greeting switch for the Trackers page.
- Discreet mode: shows Habit 1, Habit 2 and a lock icon instead of habit names
  on tracker cards, progress cards, and the craving habit picker.
- Reset all data, behind a confirmation. Settings are kept.
- Settings reorganized into grouped sections: Appearance, Tab bar, Tracking and
  cravings, Privacy, Backup, Data, About.
- About section shows the app version.
- GitHub release workflow: builds the APK, names each file
  `ClearPath-<version>-<abi>.apk`, and attaches them to a GitHub Release as
  downloadable assets. Release notes are taken from this file.
- This changelog.

### Changed

- The app version is now 1.0.0. Earlier builds were numbered v1 to v4 in chat
  and are 0.1.0 to 0.4.0 in this log; the v4 build became 1.0.0.
- Accent themes now tint the glass, progress rings, buttons, and switches.
- Theme colors were brightened slightly so secondary text stays readable on
  glass.
- The craving orb uses the glass material instead of a flat fill.
- The GitHub workflow is now triggered by a manual run or a `v*` tag instead of
  every push to `main`.

### Notes

- The glass effect is blur plus translucent gradients. Flet cannot reproduce
  Apple's real-time refraction.
- The tab bar behavior follows the documented iOS 26 design (floating glass
  bar, shrink on scroll) plus the iOS 27 Liquid Glass slider idea. It does not
  copy any unpublished iOS animation.

## [0.3.0] - 2026-12-10 (private build, "v3")

### Added

- Floating glass tab bar with a sliding selection pill.
- Slide animation when changing pages, with direction following tab order.

### Removed

- Support page. The emergency-number notice moved to the bottom of the Craving
  page. Contacts already saved stay in the data and in backups but are no
  longer shown.

### Changed

- Navigation bar replaced with a custom bar that floats over the content.

## [0.2.0] - 2026-12-10 (private build, "v2")

### Added

- Home screen redesign: progress rings toward the next milestone, a summary
  row (habits tracked, longest current streak), and a time-of-day greeting.
- Seven accent themes: Teal, Ocean, Violet, Crimson, Amber, Forest, Mono. The
  choice is saved.
- Settings tab.
- Backup: export everything to a JSON file (choose Google Drive in the save
  dialog to store it there) and restore from a file. Restore is all or
  nothing, so a bad file changes nothing.
- Copy backup text and Restore from text, as a fallback when file dialogs
  misbehave.
- App icon: a winding teal path leading to a bright circle on black.
- Settings table in local storage.

### Changed

- Cards became rounder with softer accent borders; type became bolder.
- Google sign-in was considered and dropped in favor of file export, because it
  needs your own Google Cloud keys and Flet's login is unreliable inside an
  Android APK.

## [0.1.0] - 2026-12-09 (private build, "v1")

### Added

- Multi-habit streak tracker in the style of NoFap-type apps, with twelve
  presets (porn, smoking, vaping, alcohol, drugs, gambling, social media,
  gaming, sugar, caffeine, impulse shopping) and a custom habit.
- Separate streak per habit, with an optional "days already clean" start.
- "I slipped" flow: the counter restarts, the best streak is kept, and an
  optional note is stored. Wording is never shaming.
- Craving help: intensity slider, breathing orb, 10 minute wait timer, quick
  tips, and "I resisted it" logging.
- Progress page: next milestone bar (1, 3, 7, 14, 30, 60, 90, 180, 365 days),
  best streak, reset count, cravings resisted, and a 7 day chart.
- Support page with tap-to-call contacts and an emergency notice, including a
  warning that stopping alcohol or some drugs suddenly can be dangerous.
- Local-only SQLite storage. No account, no cloud.
- GitHub Actions workflow for building the APK from a phone.

## Privacy

- All data stays on the device in a local SQLite file.
- ClearPath's own code makes no network requests and has no analytics.
- A backup file contains your habits and notes in plain text. Store it
  somewhere private.

## Known limitations

- No light theme.
- No PIN or biometric lock yet.
- No reminders or notifications yet.
- The backup save dialog can behave differently across Android versions. Use
  Copy backup text if it does not work.
- Builds from GitHub may be signed with a different debug key each time, so
  installing over an older build can fail. Export a backup, uninstall, then
  install the new build and restore.
- ClearPath is not medical advice and is not a substitute for professional
  help. Some substances, alcohol included, can be dangerous to stop suddenly.

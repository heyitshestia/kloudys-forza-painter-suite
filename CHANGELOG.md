# Kloudy's FH6 Painter Changelog

## 3.2.21

- Can't download something from Community? KFPS will tell you why right above the Download button. If Community is still busy, the button will wait until it's ready instead of ignoring your click.
- Still having trouble? Hit Report a problem and include technical details. I'll be able to see what happened on your last download attempt now.

## 3.2.20

- Getting "FH6 source unavailable"? If KFPS can tell you're on Steam or Xbox but can't read the exact game version, it'll try the latest calibration for your store instead.
- If that doesn't match, KFPS will try the usual local recovery before giving up. This works for both live imports and exports.

## 3.2.19

- FH6 updated? You shouldn't have to do the six steps every time. KFPS will check if the previous calibration still works for your Steam or Xbox version first.
- If it still works, just carry on importing or exporting. If it doesn't, you can recalibrate and share the fix with everyone on your version.
- Windows blocking the check? KFPS will tell you now instead of making it look like the calibration is out of date.

## 3.2.18

- Getting a "username or password is incorrect" error when importing into FH6? KFPS was tripping over drives it couldn't access, even if your saves were somewhere else. It'll skip those drives now.
- If the FH6 live check loses connection, KFPS will try the check once more on its own. It won't import your vinyl twice.
- Still getting "FH6 approval unavailable"? You'll get a clearer reason now. Send me a problem report with technical details so I can see what went wrong.

## 3.2.17

- Community should load quicker now. Switch tabs and come back and you'll be right where you left off, filters and all.
- Want to see what's popular lately? Head to Browse and pick Trending or Rising creators. Featured also tells you why a vinyl's there.
- You can now search by @creator and #tag at the same time. Click a tag to add it to your search, click it again to remove it.
- Creator profiles show their most downloaded vinyl, total downloads and followers. You can sort their uploads by downloads too.
- Got the description, category or tags wrong? Go to My uploads and hit Edit upload. No need to delete the vinyl and upload it again.

## 3.2.16

- Looking for a car? "S660 Honda" now works just as well as "Honda S660" in My Cars. You can also search by livery name.
- Fixed Garage still offering to open a car you'd just filtered out. Clear the search and your selection comes back, unless you've picked something else.
- In My Cars and Studio's car picker, hit Ctrl+F to search and Enter to select a result. You can use the arrow keys to move around, too.
- You can start typing as soon as you hit Choose car in Studio. The search box stays put, and typing "S" won't switch you to Scale anymore.

## 3.2.15

- Just exported a vinyl? Hit View in Game exports and KFPS takes you straight to it, even if an old search was hiding it.
- You can now use Ctrl+F in Outputs, move between vinyls with the arrow keys and hit Enter to preview one. Searching for "n" won't find every single .json anymore either.
- Fixed a few cases where Outputs had one vinyl highlighted but was still trying to use another one. The buttons stay put when you select more than one, too.
- Live game now shows how many layers are in your file separately from the count you enter for the open group in game.

## 3.2.14

- Typed in 715 layers and came back to 3000? Outputs now remembers your layer count, game, store and transfer settings until you close KFPS.
- If the layer count looks wrong, KFPS tells you before it tries to import or export. The log shows the count it used and where your export went.
- Fixed search eating spaces while you type. Add JSON also won't hide the vinyl you just added behind an old search or folder anymore.

## 3.2.13

- FH6 updated again? When you use Live game, KFPS now checks if someone's already calibrated your version. Steam and Xbox PC are kept separate.
- If you're the first, you can help everyone on that version out with six quick checks. Use a spare 3000-circle template, not your actual design. The first scan takes the longest. KFPS shares the result, not your artwork.
- Someone else on it already? You can wait for them or use Game saves instead.
- If you get stuck, close the calibration window and send me a report with technical details. I can see which step went wrong now.

## 3.2.12

- FH5 imports work a lot more like FH6 now. Pick your vinyl in Outputs, hit Send to game, then Game saves, FH5 and your store. No more digging through save files.
- You'll need one vinyl of your own saved in FH5 that you haven't shared. KFPS finds it, backs up your save and adds a new vinyl. It won't replace the one you made.
- Your old JSONs still work. Fixed an issue where some of them wouldn't get a thumbnail and the import would fail.
- FH5 can stay open. Just let it finish saving and syncing first. Steam and Xbox are still marked as tests, so check My Vinyl Groups afterwards.

## 3.2.11

- Pick a vinyl in Outputs and hit Send to game. You'll see what you're importing and where it's going. Pick Game saves or Live game from there.
- Outputs sometimes highlighted the wrong tab and left some thumbnails blank. Fixed that. New folder and Paste are easier to get to now too.
- You can see your saved projects at a glance in the Editor tab. Recent shows the last eight you worked on. Hit Resume to get back to your canvas or check for unsaved work.
- Fixed Settings getting cut off and a few buttons playing hide and seek on smaller screens.
- KFPS used to say you were up to date before it even checked. It actually waits for an answer now. If the updater can't start, it'll tell you why.

## 3.2.10

- Switching back and forth between KFPS, the Editor and Livery Studio should feel a lot smoother now.
- Some tabs took a hot minute to open the first time. Outputs, Garage and Community should pop up quicker now.
- Fixed that annoying hitch when going back to My Cars. It'll also take you back to the car you had selected.

## 3.2.9

- Garage distinguishes a saved preview, an editable project and a verified installable package. Use **Export Selected** for a saved livery or **Choose package** when Studio needs an eligible same-car template. Installing creates a new design rather than replacing an existing one.
- Studio can export compatible artwork without resetting the fitted build in the open project. When a fitted surface changes how artwork projects, Studio identifies the affected section or layers instead of silently moving them. Fitted parts are not installed on the car, and this is not a custom paint-material exporter.
- Garage and Studio check for the exact car model in available sources. Equivalent copies do not need a prompt; different valid models can be selected explicitly. Remembered choices are checked again when the source changes.
- Added an opt-in [colour-boundary pen and variable-width tracer](tools/generator_research/TRACER.md), with offline export and an exact-budget comparison against Genesis. The default generator is unchanged.

## 3.2.8

- Export a supported full-car Studio design as a single `.kfpslivery` package using an owned same-car template. Garage checks the package and destination account before installing it as a separate private FH6 design. Close FH6 for installation, then select the new entry under My Designs and choose Load Design.
- Improved how Studio handles section artwork, nested groups and masks during export. Previewing a design does not guarantee that it can be exported. Body kits must still be fitted in game; this workflow does not install custom paint materials.
- Improved package and project handoffs, saved-project recovery, and how Studio closes its background process. Added clearer information about fitted parts and preview limitations.
- Added a guided Studio tour and an illustrated, searchable offline manual accessible directly from Garage and Studio. Expanded installation confirmations, diagnostics and regression coverage.

## 3.2.7

- Fixed the Vinyl Editor repeatedly offering to recover unsaved work in Chrome mode after a successful project save. Both desktop modes now resume the previous session automatically while retaining recovery backups.
- Recovery messages now distinguish verified saved sessions, unsaved work and unconfirmed save status. Failed recovery keeps its backup and shows a retryable error instead of silently closing the dialog.
- Fixed a delayed recovery check overwriting a newer Save As destination. Subsequent saves keep the correct project target, and stale recovery prompts no longer reopen over newer work or after dismissal.
- Expanded saved-session, restart, save-timeout, retry and recovery regression coverage, including English, Korean and Japanese recovery messages.

## 3.2.6

- Fixed missing or incomplete Racing Icons in the Vinyl Editor. This corrects their display without changing shape IDs, saved artwork or exported geometry.
- Hardened project loading and recovery so malformed artwork cannot replace the current document, selection or undo history. Invalid geometry is rejected before the live document changes.
- Incomplete or interrupted save scans now preserve the last complete exported library. Added bounded handling of malformed compressed save data.
- Fixed thumbnail completion races that could overwrite newer library information. Community image loading now limits concurrent work, ignores stale results and pauses demand from hidden views.
- Improved Community expiry refreshes and local Editor preview access checks, with matching browser, desktop and background-preview support.
- Fixed Garage tab-switching lifecycle problems and comparison-removal dialog sizing. Inactive Garage content is released without leaving pending car tiles attached to a destroyed view; cancelling comparison removal preserves linked projects.
- Expanded regression coverage for project preservation, private previews, Community refreshes, save scanning, thumbnail races and Garage navigation.

## 3.2.5

- Fixed Report a problem rejecting its own saved log package when Editor diagnostics contain certain counters or long decimal values. Recreate an affected report after updating; existing saved packages are left untouched.
- Fixed manually entered KFPS versions disappearing from support posts when private technical details are excluded. Private logs remain excluded when that option is unchecked.
- Added a specific message for saved reports that fail validation, separate from page-loading or display failures. Expanded native-window, privacy and retry regression coverage.

## 3.2.4

- Improved Report a problem recovery when its window cannot start, the page fails to load, or the report display stops. Retry, Saved reports and browser recovery remain available, with clearer failure messages and startup diagnostics.
- Fixed incomplete report drafts, consent choices and matching log attachments being lost during reload, restart or replacement. Opening a newly prepared report now asks whether to resume the saved draft or replace it.
- Fixed sign-in readiness and sign-out timing problems. Failed local saves no longer allow sending or sign-in navigation to discard the recovery state; signing out still ends the session while preserving unsaved text in the open window.
- Hardened report receipts, duplicate-send protection, interrupted storage, delivery retries and private/public attachment handling. Confirmed reports retain their support-post link after refresh.
- Improved diagnostic privacy filtering, bounded log collection and package validation, without silently cutting permitted long log lines.
- Fixed report recovery controls in the 2049 and Redline layouts, including a visible Report label for Redline when software rendering hides its icon.

## 3.2.3

- Fixed the Update button doing nothing in the combined KFPS window. The confirmation now opens inside KFPS and correctly hands off to the updater when confirmed.
- If your Update button is already unresponsive, close KFPS and run `KFPS-Updater.exe` once to install this fix. No reinstall is needed.

## 3.2.2

- Fixed old or inaccessible car-preview caches making every 3D preview unavailable. Garage and Community previews can now rebuild the affected car without getting blocked by another cached model.
- Reopening a recovered car reuses its repaired preview. Your liveries, projects and game saves stay untouched.
- Cache cleanup leaves unknown or inaccessible files alone and reports what was preserved. Improved access-error messages and recovery logging.

## 3.2.1

### Meet Garage

- Liveries is now Garage, with My Cars, Saved Liveries and Packages in one place. Your existing libraries, saved locations and workspace tabs carry over.
- My Cars finds local FH6 accounts automatically. Choose an account on the first visit; KFPS remembers it and keeps a dropdown for switching. Local gamertags appear when they can be matched reliably, with account identifiers as the fallback.
- Browse the installed car catalogue without choosing an account, including cars you do not own. Square stock thumbnails are back, with separate entries for each owned copy instead of merging different builds together.
- Search and sort by manufacturer, or put owned cars and cars with liveries first. All cars, Is owned, Has livery and Duplicate models filters are remembered across restarts.
- Has livery means you have a saved livery or local package for that model. It does not mean a design is currently applied, that you own the car, or that you created the artwork.
- The catalogue checks for changes when you return to Garage. Refresh also rechecks it, so newly installed cars and updated names or thumbnails can appear without clearing everything. Models come from your selected game installation.
- Saved Liveries, Packages and normal transfers still work without selecting a Garage account. Choose File remains available for a manually selected local save.

### Your Car, Your Current Build

- Open an owned copy in 3D Preview or Studio with its current fitted body parts: body kit, chassis/cage, front bumper, hood, rear bumper, rear wing and side skirts.
- Both views use the same body selection. Fixed stock parts now work too, including the NISMO GT-R LM case where Preview previously reported an unavailable body.
- Unowned catalogue cars can open in either view with stock bodywork. Opening a car alone starts without artwork; Open Artwork in Studio adds compatible local artwork to the selected owned copy's current body.
- Show Applied Livery finds an exact local match when one is available. It does not guess from filenames or silently substitute another design.
- Studio's part choices now use manufacturer and product names from the installed catalogue where available. Generic parts keep generic names; unresolved entries keep their IDs rather than an invented brand.
- Unsupported or conflicting fitted parts produce an error instead of quietly showing a different build. Body selections survive project save and reopen. This does not add wheel or tyre fitting.

### Comparisons And Project Links

- Compare saved part IDs between owned copies, or save a named comparison to revisit later.
- Link a same-car Studio project to a saved comparison, check whether it is still available, open its folder, or open it directly in Studio.
- Managed project links follow valid saved revisions. Opening a linked project preserves its groups, placements, body choices and authoring data, without automatically overwriting the original.
- Removing a comparison removes only that note and its link, not the project file. Automatic Garage change history is not enabled for current native snapshots; named comparisons are available now.

### Studio, Easier To Work In

- Replaced the long stack of hidden settings with Placement, Design, Car, View and Project tabs. Controls keep their existing behavior, and commands reveal the relevant section when needed.
- Right-click a vinyl source to delete it from the project. Used sources ask for confirmation, locked placements block deletion, and Undo restores the source and its placements. Your original vinyl file is untouched.
- Added Highlight section beneath Frame section in Surface inspection. Toggle the selected paint section without moving the camera or changing your artwork.
- Added English, Korean and Japanese text for the new Studio controls.

### Opening, Loading And Closing

- Package launches prepare the requested car before starting its scene, avoiding the long first-car flash and redundant work. Exact-car lookups no longer need to walk the entire car catalogue.
- Fixed supported extracted packages opening on the right car but without visible vinyls. Artwork preparation respects the available preview budget; a temporary quality fallback does not change your saved preference or exported shapes.
- Hardened package, project and Garage handoffs against changed files, wrong cars, stale requests and cancelled launches. Save/discard/cancel still protects the document already open in Studio.
- Closing KFPS now stops the Studio backend it owns after document checks finish. Independent Studio windows and Chrome sessions retain their separate lifetime; cancelling a close keeps the document and backend running.
- Improved recovery from old or unavailable Studio sessions, and kept launch failures retryable instead of leaving the workspace stuck.
- Garage restores its local index and reuses unchanged results. Account reading and catalogue work run in the background on entry or refresh, not as an idle scan. Parts and stock thumbnails are cached, with bounded thumbnail storage and no bulk 3D rendering.
- Extended diagnostics for Garage discovery, cache reuse, fitted-build preparation, handoff status and backend shutdown. These new records use counts and error categories, not account names, save contents or artwork.

### Download And Compatibility

- New KFPS-3.2.1-bundled.zip and a separate KFPS-Updater-1.0.5.exe download. KFPS, Editor and Studio launchers are all included. Garage works from the normal installation without a separate setup step.
- Save your work and close KFPS, Editor and Studio before updating, including separate Chrome windows connected to Studio. Existing projects, artwork, shortcuts, themes and account choices are preserved.
- Garage's owned-car features currently support FH6. The other games keep their existing import/export workflows; this update does not include an FM8 import fix.
- Studio full-design export remains experimental. A package that previews successfully is not necessarily editable: raster decals and some unsupported authorship metadata remain restricted. Wheel rendering and coverage of every car/body-kit combination are still incomplete.

## 3.2.0

### One Workspace

- KFPS, the Vinyl Editor and Livery Studio now share one window. Open a tool when you need it, switch tabs, and come back to the same document, selection and undo history.
- The separate Editor and Studio executables are staying. Your Chrome preferences still work too; Chrome opens separately rather than inside the KFPS window.
- Place on car sends your Editor artwork to Studio. Editing a placement's source opens a separate Source tab, so it does not replace the vinyl you were already working on.
- Source edits now show where they are going and whether changes have been returned. Studio notices returned artwork, but you still decide when and where to apply it.
- Closing tabs or the whole workspace checks for unsaved work. Cancelling leaves your documents open. Duplicate native Studio windows cannot take ownership of the same session.

### Less Waiting, Less Background Work

- Removed the fixed five-second wait from normal KFPS startup and moved loading behind the window. Xbox and PS2 keep their themed intros.
- Editor and Studio load on demand. Inactive tabs pause rendering and gradually release disposable drawing caches, while keeping your artwork and history.
- Preview and Studio reuse verified prepared-car files on disk. Returning to a car or reopening a livery avoids repeating work when its inputs have not changed.
- Reduced repeated work during first-time car preparation, and reuse valid saved preview atlases. New cars still need conversion; loading time depends on the car and your machine.

### Outputs And Liveries

- Replaced the four Outputs folder tiles with compact Generated, Editor exports, Game exports and Library tabs.
- Each category remembers its folder, search, sorting, scroll position and selection. Background scans and imports no longer move you away from what you were browsing.
- Edit vinyl, Place on car, Export to game and Show file now use consistent actions. Narrow windows can switch between the gallery and transfer controls without losing their place.
- Cleaned up the Liveries browser with separate in-game saves and packages, search, car filters, sorting and clearer details for the selected entry.
- Added Open in Studio below Open 3D Preview for livery packages. It opens the package's editable artwork without changing the original file. In-game save entries remain preview/export inputs.
- Native Studio can prepare the package's car after checking unsaved work. In Chrome, select the matching car first. Package opening does not import body paint or materials.

### Finding Things And Picking Up Again

- Added command search for the current tool and common KFPS settings, with your configured shortcuts and explanations for unavailable actions.
- Added a background-task view for ongoing work, results and supported stop/retry actions. Completing a task does not interrupt your current page.
- Added optional Reopen previous workspace in Settings. It starts off disabled, loads saved tools when selected, and leaves unsaved work to the existing Recovery interface.
- Existing projects, themes, custom shortcuts and folder locations carry over. Exporting artwork no longer gets mistaken for saving the editable project.

### Themes And Polish

- Added Redline: a new free theme with its own category navigation, bold red selections, a dedicated Create layout and separate Library and System sections.
- Brought every theme into the connected workspace, including the newer Apex Vector and 2049 layouts. Reduced Motion and inactive-window behavior remain respected.
- Improved Night City text readability while keeping its font, and fixed the missing icon on Open in Studio.
- Extended local diagnostics for startup, tab ownership, handoffs, cache reuse and recovery. Reports can identify the relevant component versions without including artwork or project names in the new lifecycle records.

### Download And Compatibility

- A new KFPS-3.2.0-bundled.zip is available, alongside the normal signed updater. All three application launchers are included.
- Save your work and close KFPS, Editor and Studio before updating, including separate Chrome windows connected to Studio.
- Studio's full-design export remains experimental. This update does not change the supported games, native mask behavior or existing game-write checks.

## 3.1.126

### 2049

- Added 2049, a new free theme built around an analog instrument display: worn glass, phosphor lines, pale green selections and a moving scan band.
- Gave it its own full-width layout, bottom navigation and a Create workspace with separate source and output views. The existing generator options, queue, checkpoints and stop controls are all still there.
- Background motion pauses when KFPS is inactive or minimized, and respects Reduced Motion and Ambient background motion. Artwork stays unfiltered so you can judge its actual colours.
- Fixed the live status ticker continuing to animate in an inactive window, and improved selected Help labels' contrast.
- Existing themes, settings, projects and editor workflows stay intact. Available through the normal updater; no new bundled download for this update.

## 3.1.125

### Apex Vector Reworked

- Gave Apex Vector a proper racing-menu makeover: clean white surfaces, bold red selections, sharper symbols and quieter controls.
- Added a main menu with Create, Library and System sections. Pick a destination, then use the home button to return. Mouse and keyboard navigation both work, and the normal window controls stay available.
- Added drifting geometric scenery and short menu transitions. Background motion stops outside the menu and while the window is inactive or minimized; Reduced Motion keeps everything still.
- Kept the existing workspace tools, settings and project files intact. Night Blossom and the other themes are unchanged.
- Available through the normal updater; no new bundled download for this update.

## 3.1.124

### Studio Paintable Surfaces

- Fixed missing paintable side panels and rear fins on cars such as the Porsche 917 LH FE. Studio now follows the car's native paint masks instead of restricting panels based on names like "trunk" or "wing".
- Geometry, UV mapping and saved projects are unchanged. Existing car caches refresh automatically when the car is reopened after restarting Studio.
- Available through the normal updater; no new bundled download for this update.

## 3.1.123

### Bring Your FH3 Vinyls Along

- FH3 now has a batch save scan in Outputs. Choose FH3 and click Scan FH3 Saves to bring your supported owned vinyl groups into Library, with nested groups, loose shapes, colours and transforms intact.
- The scan finds FH3's AppData save folder automatically, regardless of where the game is installed. Save folder also handles copied saves in one go; Extract file is an optional fallback, not something you need to repeat for every vinyl.
- Rescanning reuses unchanged entries and leaves your edited Library copies alone. Damaged or protected entries are reported without stopping the rest of the scan.
- FH3 is export-only: no import back, live-memory access or changes to game saves. Full-car liveries and masks are not included in this route. FH4, FH5, FH6 and FM8 keep their existing workflows.
- Available through the normal updater; no new bundled download for this update.

## 3.1.122

### Livery Preview Detail

- Added Standard and High vinyl resolution choices to the 3D previews in both Liveries and Community. Standard is the old High; the new High doubles the width and height for sharper artwork up close.
- Existing settings start at Standard, keeping the previous High detail without suddenly quadrupling the pixel count. Memory safeguards stay in place, and the preview tells you when it uses a lower resolution.
- Fixed cars with square paint masks ignoring the higher-resolution setting. Placement, UV mapping, saved liveries and Studio's separate preview modes are unchanged.

### Community Livery Uploads

- Large existing livery files now get their oversized layer JSON compacted automatically for upload. This removes formatting only: every layer, group, image and native data file is kept, and your original file is never changed. No re-export needed.
- Files that still exceed Community's limits now explain which unpacked member is too large. Server limits have not been raised.
- Available through the normal updater; no new bundled download for this update.

## 3.1.121

### Original Xbox Startup

- The Original Xbox theme now opens with a custom reactor intro and the original startup sound, ending on a KFPS wordmark. Your output library loads while it plays, then you're straight into the menu. No extra splash screen.
- Added a saved Mute intro sound option in Settings while the Xbox theme is active. Escape, Enter or Space skips the intro; Reduced Motion skips it automatically.
- Minimizing pauses the picture and sound together. Restoring resumes them, and the normal window controls stay available. Missing or unplayable video won't block you from opening KFPS.
- The PS2 intro, other themes, editors and project files are unchanged. Available through the normal updater; no new bundled download for this update.

## 3.1.120

### Vinyl Editor

- The Layers list now stays put when you lock, unlock, hide or show a group, including collapsed and nested groups.
- Fixed a small jump at the bottom of the list when selection details refresh. Both fixes apply to the native and Chrome editors, including floating Layers panels.

## 3.1.119

### NieR Automata Theme

- Added NieR Automata as a free theme in KFPS, the Vinyl Editor and Livery Studio. Warm neutral panels, charcoal controls, fine grid lines and sharp geometric details bring a little Automata into the workspace.
- KFPS now has a matching main menu with Workspace, Library and System sections. Diagonal lines and triangular panels reveal the window, with short transitions as you move between pages. Normal dragging and window controls remain available.
- The editors keep their familiar layouts and tools, with matching menus, dialogs and selections. Artwork, saved colour swatches and the car preview are not tinted by the theme.
- Existing custom themes, shortcuts, projects, graphics settings and import/export behaviour are unchanged. Reduced Motion disables the decorative transitions, and changing themes restores the usual navigation.
- Checked native and Chrome editor workflows, large layer lists, theme saving and reopening, scaled layouts and Studio rendering. Available through the normal updater; no new bundled download for this update.

## 3.1.118

### Original PS2 Theme

- Added Original PS2 as a free theme in KFPS, the Vinyl Editor and Livery Studio. Blue clock lights, a simple home menu and a memory-card-style Browser bring back the feel of the original dashboard.
- KFPS opens with a custom startup animation and the original startup sound while your output library loads in the background. It goes straight to the menu when ready. Escape, Enter or Space skips the intro, and Settings has a saved mute option while the PS2 theme is active.
- Choose Browser to open a section or System Configuration for Settings. MENU returns home, and Escape goes back. The intro and menu stay free of extra footer buttons; normal window controls still work.
- The editors keep their working layouts, shortcuts and tools. Existing custom themes, projects, graphics settings and import/export behavior are unchanged.
- Reduced Motion skips the intro and disables decorative animation. Minimizing pauses the intro and its sound together; restoring resumes them. Missing or unplayable media will not block startup.
- Available through the normal updater; no new bundled download for this update.

## 3.1.117

### Original Xbox Theme

- Added Original Xbox as a free theme in KFPS, the Vinyl Editor and Livery Studio. Green glass, an animated core, moving wireframe backgrounds and matching controls bring a little of the old dashboard back.
- In KFPS, the main menu becomes your home screen. Pick a section, then use MENU to return. Back or Escape takes you to the section you were using. Window dragging, minimize, maximize and close remain available from the menu.
- The editors keep their usual working layouts, shortcuts and tools, with matching colours and quieter interface animations. Existing projects, custom themes and graphics settings are unchanged.
- Ambient motion pauses while the window is inactive, hidden or minimized. The existing motion settings and browser reduced-motion preference still apply.
- Choose another theme whenever you want the normal navigation back. Available through the normal updater; no new bundled download for this update.

## 3.1.116

### Community Labels And Studio Imports

- Handmade and Toolmade labels are back on Community thumbnails, including creator profiles. They follow your theme and stay clear of timed-release badges and claim checkboxes.
- Fixed generated vinyls failing to open in 3D Livery Studio. Generated rectangles and ellipses now import as native shapes, keeping their colours, masks, layer order and groups. Existing native vinyls and your original files are unchanged.
- Added checks for larger generated files, undo/redo, saving and reopening projects, and section exports. No graphics-setting changes are needed.
- Available through the normal updater; no new bundled download for this update.

## 3.1.115

### Community Sign-In Reminder

- The Community sign-in button now gently pulses in your theme's accent color when you're signed out, making it easier to notice when you need to reconnect.
- The reminder stops while you're signing in and once you're connected. Reduced motion uses a steady highlight instead. Your account, uploads, favorites and settings are unchanged.
- Available through the normal updater; no new bundled download for this update.

## 3.1.114

### Studio Masks

- Masks in Studio now cut through earlier vinyls on the same side and reveal the car paint, just like the in-game editor. Putting a masked vinyl over another vinyl no longer leaves the earlier artwork showing through its hole.
- Section exports keep masks and placement groups, including overlapping masked vinyls. Masks stay native shapes, with no baked images or reduced resolution.
- Mask-only vinyls can still be selected and moved. All three preview quality settings remain available, with the extra mask images included in memory limits and cleanup.
- Added mask support to experimental complete-car export. That exporter stays experimental until its new mask output passes an in-game round trip. Masked vinyls still need 100% placement opacity for export.
- Checked overlapping cutouts, gradients, later paint, all eleven sections and 3,000-shape cases. No graphics-setting changes are needed, and existing projects remain compatible.
- Available through the normal updater; no new bundled download for this update.

## 3.1.113

### Keep Your Groups Together

- Finished editor JSON exports now keep nested groups. Offline transfers for FH4, FH5, FH6 and FM8 retain that structure, and extracting owned game vinyls brings the groups back into the editor. Existing flat files still work. Live-memory transfers are unchanged and remain flat.
- Fixed the native framing that caused FH6 to reject grouped Studio section exports. The corrected sections were checked in-game on four cars for alignment and ungrouping, and an editor-made nested vinyl completed its FH6 round trip. Game-saved groups can come back with generic names and without an outer placement wrapper.
- Studio section exports keep each placed vinyl together and check the file before export. This does not unlock the separate experimental full-car authoring exporter.
- Right-click a JSON in Outputs and choose **Open in Editor**. It uses your normal native or Chrome setting, asks before replacing unsaved work, and leaves the original file alone.
- Added **Steam (Test)** offline import destinations for FH4/FH5 and **FH5 WGS Import (Test)** for Microsoft Store/Xbox saves. These add new vinyls with verified backups, not replacements. Their game-library and cloud-sync acceptance still needs in-game testing; the warnings and Test labels stay visible.
- Hardened offline validation, cancellation and rollback. Exports check nested membership as well as shape order, colours, masks and placement. Imports stop on changed saves or unrecognized formats and retain recovery information when rollback cannot safely finish.
- Fixed PGS scans when you select an account, save slot, ContainersRoot or individual LayerGroup folder. Overlapping roots no longer duplicate results. Recognized FH4 save folders avoid the generic scan cutoff, and FM8 remembers its native UGC location correctly.
- Updated the editor's grouping guidance in English, Korean and Japanese. Available through the normal updater; no new bundled download for this update.

## 3.1.112

### Studio Vinyl Preview Quality

- Added a vinyl preview quality switch to Studio: Fast, Balanced and Sharp. Use Fast for lighter previews or Sharp for a closer look at the details. Balanced keeps the previous resolution.
- Your choice is remembered between sessions and shared by the normal Studio window and Chrome. The controls are available in English, Korean and Japanese.
- This only changes the preview. Vinyl shapes, placement, UV alignment and saved/exported files stay unchanged. Unsupported settings are checked before allocating larger textures, and a failed switch keeps the previous preview usable.
- Improved preview cleanup when switching quality, removing vinyls and closing Studio. Checked both hosts with up to 3,000 shapes, repeated switches, undo/redo and saving/reopening projects while monitoring GPU use.
- Available through the normal updater; no new bundled download for this update. Studio's experimental game-save export is unchanged.

## 3.1.111

### Detached Layers Panel Fix

- Fixed the right-hand editor panels going blank when you detach Layers, move it to the left, or collapse it. Properties and the other tabs stay usable in both the normal editor and Chrome.
- Checked dragging, resizing, reattaching, smaller windows, themes, undo/redo and saving/reopening projects. Your saved layouts and artwork stay unchanged; no workspace reset needed.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.110

### Saved Color Palette Fix

- Fixed saved colors looking transparent or checkered unless selected. All saved slots now show their colors in both the normal editor and Chrome.
- Your saved palette, opacity values, shortcuts and themes stay unchanged. No graphics-setting changes needed.
- Checked five themes, smaller windows, keyboard shortcuts and saving/reloading the palette.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.109

### Livery Preview Recovery

- Fixed saved-livery 3D previews failing with a missing-file error when KFPS sits inside a long folder path. Preview caches and temporary filenames now use shorter paths, with long-path handling where needed.
- Previously affected liveries can be opened again without re-exporting them. If a preview still needs rebuilding, select it and use Clear Cache once; KFPS will reopen the selected preview automatically.
- Fixed the first High-quality preview failing after a fresh scan or cache clear, and stopped delayed cleanup from reopening a livery after you've switched away from it.
- Your game saves, exported liveries and rendering quality stay unchanged. No need to move KFPS or change Windows settings for this fix.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.108

### Editor Tour Fix

- Fixed the tour card getting stuck behind the highlighted canvas. The full card and its buttons now stay visible in both the normal editor and Chrome.
- Checked all twelve tour steps, four themes, smaller windows and resizing. No changes to artwork rendering or saved projects.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.107

### Smoother Shape Editing

- Fixed the severe lag when editing Community 4 shape 9. Moving, resizing and recolouring it should feel much more responsive now.
- The same fix also covers Community 4 shapes 10 and 39, plus affected font characters.
- No simplified shapes or reduced resolution. Your artwork, saved files and graphics settings stay unchanged.
- Tested in both the normal editor and Chrome, including masks, undo/redo and saving and reopening projects.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.106

### Livery 3D Preview Fix

- Fixed Open 3D View closing KFPS outright when using a theme with a translucent preview background.
- Fixed larger car previews getting stuck behind the loading screen after the car had already rendered.
- Checked repeated opening and closing, resizing, all nine bundled themes, and recovery after a failed preview. Your liveries and graphics settings are unchanged.
- Available through the normal updater; no new bundled download for this fix.

## 3.1.105

### A New Workspace, Livery Studio, And Free Tools

This one's a big one. I've rebuilt the editor workspace, brought Livery Studio into KFPS, and removed the paywall from the local tools. The goal is simple: less fighting the interface, more time making things.

### The Vinyl Editor

- A cleaner layout with more room for your canvas and easier access to layers, colours, transforms and the tools you already use.
- Drag tabs between the left and right sides, float panels inside the editor, resize them, or tuck them away. You see the actual panel while dragging, in both the normal editor and Chrome.
- Panel positions are remembered. Lock them to avoid accidental moves, use Focus Canvas for extra space, or Reset Workspace to bring everything back.
- Clearer layer rows, selection states and overlap selection. The doubled-up tooltips are gone.
- Work on dense projects includes rendering and interaction improvements, without replacing the existing artwork renderer or changing the OpenGL/Direct3D 11 options.
- Your existing projects, custom themes, shortcuts, palettes and favourites carry over. The theme editor still uses the same theme format.
- Japanese joins English and Korean. Your language choice is remembered without discarding an open design.

### Livery Studio Preview

You can now start building and inspecting a livery outside the game. Open Studio from the Liveries page, the vinyl editor's File menu, or its own launcher next to KFPS.

- Browse the car catalogue from your local FH6 installation and preview available bodies, bumpers, hoods, skirts, spoilers and other parts.
- Add vinyl JSONs and move, scale, rotate or skew them directly on the car, with precise controls beside the preview.
- Click and drag the whole vinyl, including gaps between its shapes. No more hunting for a tiny painted dot just to move a design.
- Select multiple placements, group, lock, hide, reorder, duplicate, align and distribute them. Snapping and an overlap picker help with fiddly placements.
- Link opposite-side artwork, choose mirrored artwork or readable lettering, and adjust the alignment yourself.
- Change colours in a selection or across the design. Open a source vinyl in the 2D editor and bring your edits back to one placement or every use of that source.
- Save named projects, variants and checkpoints in per-car folders under `imgs/livery-projects`. Add Vinyl opens your KFPS artwork library.
- Undo/Redo, recovery copies and save checks help protect your work. Closing the main KFPS window does not require you to close Studio or the editor.
- Studio has its own Native/Chrome setting, separate from the vinyl editor. Chrome must already be installed; it is not bundled.
- The existing livery viewer now shares Studio's rendering backend while staying read-only.

**Studio is still a Preview, and I want to be clear about its limits.** Layout saving and vinyl/section JSON exports are the normal ways to keep your work. The separate native-livery Export Experiment is for isolated testing, does not install anything into the game, and has not passed full in-game load, resave and export-back checks.

Car parts, materials, UV wrapping and paintable surfaces still need more comparisons against the game. Some part combinations can leave gaps or overlap, some materials use fallbacks, and wheels can be placeholders. The surface overlays show the data we have, not a guarantee that the game lets you paint every highlighted area.

The current fallback limits are 3,000 shapes for Top/Left/Right and 1,000 for Front/Back/Spoiler and each window section. They are **not verified per-car limits**. Please check your chosen car in-game before relying on them. Changing parts in the preview does not change your car's upgrades or tuning.

### The Tools Are Free

- Bulk live import/export and the previously paid local save-library tools no longer require a supporter key.
- Ownership checks, backups and protections against incomplete or invalid imports stay in place. Free access does not unlock someone else's protected artwork.
- Existing valid keys still unlock the four supporter-exclusive themes. PC binding, duplicate-device checks and online activation checks are no longer required for those themes.
- New key sales and delivery have been retired. Ko-fi support is optional and is not a purchase of a new key or Verified status.

### Community: Supporter Becomes Verified

- The former Supporter area becomes Verified. To earn access, connect GitHub to KFPS Community for **14 full days** and publish **10 distinct Handmade vinyls of your own**. Both requirements apply.
- Toolmade artwork, liveries, duplicates and revisions do not count towards the ten. Scheduled artwork counts once it becomes available.
- Already earned upload credit survives ordinary deletion or timed expiry. Fraudulent contributions can still be removed by moderation.
- Qualifying existing key holders receive permanent Verified access after their key is recognized once. Removing the key later does not remove that account's grant.
- Your existing GitHub sign-in stays in place. Browsing and thumbnails remain visible, while restricted downloads still require access.

### Other Fixes And Updates

- FM8 offline creation includes stronger donor-header and identity checks, fresh entry identities and generated thumbnails. Existing entries are not overwritten. Creating files successfully still does not guarantee that the game will display them.
- The updater now manages the standalone Studio launcher and preserves Studio projects, recoveries and preferences. Older updaters update themselves first when needed.
- Report a Problem includes more useful editor and Studio diagnostics to help me investigate failures. Reports still require you to send them, and the structured diagnostics exclude your artwork, keys and typed content.
- An optional activity counter helps me estimate how many installations are being used. It is enabled by default and can be switched off in Settings. It does not record your artwork or keystrokes, and its totals are estimates of installations, not a count of individual people.

### What I'm Working On Next

I'll keep refining Studio's car coverage, surface rules and native livery output, alongside editor fixes based on your reports. Missing parts, incorrect wrapping, saves that do not reopen properly, and performance problems are especially useful things to report. Tell me the car, what you were doing, and include a report when possible.

Thank you to everyone who has supported KFPS so far. Keeping the tools free is a choice I want to stick with. If you enjoy using them, supporting my work through the Ko-fi link in KFPS genuinely helps me keep going. Previous key buyers will also get their own named section in the credits in an upcoming update.

Now go make something worth showing off. Crash out.

## 3.1.104

### Editor and Report Window Fixes
- The editor and Report a Problem reviewer can now remain open together in either launch order. Shared application leases retain the updater's exclusive protection and separate single-instance ownership.
- Report startup errors distinguish a busy installation from damaged files, preserve saved reports, and release locks before displaying an error.
- The layer toolbar no longer shrinks into a tiny scrollbar that clips wrapped buttons. Short panels scroll without hiding parts of their controls.
- Verified native and Chrome hosts, both window launch/close orders, English/Korean layouts, 100-200% simulated scaling, dense 3,000-layer editing and updater exclusion.
- Available through the signed updater; no new bundled release.

## 3.1.103

### Editor Workflow Improvements
- Added configurable shortcuts for all 16 saved colours (1-8 and Ctrl+1-8 by default) and reference-image visibility (Space). Typing, IME input, dialogs and guide-tool panning retain priority.
- Double-click an individual canvas shape to reveal and highlight its layer, opening collapsed parent groups and the layer panel as needed. Double-clicking a layer still centres its shape.
- Copying individual shapes no longer carries partial parent groups into pasted artwork. Complete selected groups retain their hierarchy with independent identities.
- Grouping one complete group with loose shapes now adds those shapes to that group. A group-actions menu provides Add to Group and explicit New Group, while dropping into a group header adds membership without changing geometry or canvas depth.
- Shortcut settings reject protected Windows/browser/navigation keys and duplicate bindings, preserve valid older custom shortcuts, and show English/Korean feedback when saved bindings need attention.
- Includes native and Chrome editor coverage for 3,000-layer workflows, repeated edits, exact undo/redo, save failures, recovery, restart and compact layouts.
- Available through the signed updater; no new bundled release.

## 3.1.102

### Reference Image Size Lock
- Added a padlock beside the editor reference image's Size % controls. Locking disables both the slider and number field without changing the current size; opacity and Move Reference remain available.
- The lock is retained in editable projects and recovery copies. Older projects and newly replaced reference images start unlocked; failed replacements keep the existing reference and lock.
- Includes English/Korean labels and background validation in both the native and Chrome editor hosts, with 1,400 shapes, saved-project reopening, recovery, four themes and three window widths.
- Available through the signed updater; no new bundled release.

## 3.1.101

### Optional Google Chrome Editor
- Added Settings > Maintenance > Use Google Chrome for editor. The KFPS editor button and KFPS Editor.exe use the same saved setting after the editor is closed and reopened. The ordinary editor remains the default.
- Chrome uses a separate KFPS profile, not personal browser tabs or extensions. Existing projects, saved assets, preferences, autosaves and Save/Discard/Cancel behavior remain in place. Opening another launcher reuses the existing editor instead of creating a second writer.
- Settings detects installed Google Chrome and offers an Install Google Chrome button when it is missing. That button opens Google's official setup page; KFPS does not silently install, bundle Chrome, change the default browser or fall back to Edge.
- Keeps the previous Auto/OpenGL/Direct3D 11 choice for returning to the ordinary editor. This optional host is a compatibility alternative, not a guarantee against every GPU or driver fault.
- Fixed unnecessary large allocations while scanning project files, retaining the existing size ceiling, cancellation and malformed-file handling.
- Updated the Worker development/test toolchain's sharp and source-map-js patch versions to clear dependency security audits. No live Worker behavior or deployment is changed.
- Verified all nine themes at two window sizes, both launcher paths, 3,000-shape editing with a large embedded reference, exact save/reopen and undo/redo, interruption recovery and owned-browser cleanup.
- Available through the signed updater and a new bundled release. The separate production updater remains version 1.0.4.

## 3.1.100

### Find Individual Shapes From The Layer List
- Double-click an individual shape row in the editor's layer list to center it on the canvas and highlight the selection, without changing the current zoom.
- Group rows do not recenter, even if a group has only one shape. Individual shapes inside groups can still be centered. Visibility, locks, shape transforms and undo history are preserved.
- Control buttons, modified clicks and layer drags do not trigger centering. Existing single-click selection, group selection and drag reordering are unchanged.
- Verified dense 3,000-shape navigation, filtered and virtualized rows, nested groups, hidden/locked/transformed shapes, gesture boundaries, save/export roundtrips and editor regressions.
- Available through the signed updater; no new bundled release.

## 3.1.99

### Shared Editor Graphics Selection
- Added Auto, OpenGL and Direct3D 11 under Settings > Maintenance > Editor graphics. The standalone editor and the editor opened from KFPS read the same saved choice after closing and reopening the editor.
- Auto preserves OpenGL except for the confirmed faulty AMD board and exact driver combination. Detection reads current Windows device properties at each launch, so a driver update cannot inherit a cached match. Unknown or multiple adapters retain the existing default; manual choices take precedence.
- Keeps Fabric, project formats, saving, Chromium acceleration and the main KFPS renderer unchanged. This is not a blanket graphics change for AMD users.
- Verified all nine themes at two window sizes, both editor launch paths, 3,000-shape projects, motion, saving and clean shutdown. Physical retesting on the affected AMD system remains outstanding.
- Available through the signed updater and a new bundled release with the managed editor runtime.

## 3.1.98

### Reliable FH6 Game Folder Linking
- Fixed unrelated ZIPs beside the game executable causing the livery inspector to link an empty car index. Steam and Xbox installations now prefer their actual media/Cars directory and verify readable car identifiers.
- Old empty or wrong-directory indexes rebuild automatically. Invalid or unreadable car folders now report a linking error instead of success with zero cars.
- Verified manual selection, automatic discovery, cache recovery, multiple save folders and duplicate handling with 183 regression tests. Both local Steam and Xbox installations indexed all 671 available cars through the background worker.
- Save scanning, ownership restrictions, artwork and game files are unchanged. This does not change which liveries the ownership filter displays.
- Available through the updater; no new bundled release.

## 3.1.97

### Manual Editor Autosave Recovery
- Added Open Project > Recent Autosaves so retained recovery copies can be opened without the startup recovery prompt.
- Shows the current and previous available checkpoints with project names, save times and layer counts. The tab only lists, selects and opens copies; it has no copy, delete or add-to-project actions.
- Keeps existing autosave timing, rotation, retention and startup recovery unchanged. Unsaved-work confirmation, exact-checkpoint selection and discarded-copy protection remain in place.
- Includes English and Korean text and verified recovery with 2,400 shapes, groups, guides and a reference image, plus 3,000-shape autosave regression coverage.
- Available through the updater; no new bundled release.

## 3.1.96

### Broader FH6 Livery Ownership Validation
- Fixed another false Preview only warning caused by ordinary numeric data in short and inline group transforms resembling protected-vinyl markers.
- Ownership checks now use parsed record boundaries across supported transform formats. Genuine protected groups, unowned liveries and incomplete artwork remain restricted.
- Saved scan and preview verdicts refresh automatically; source artwork and the package format are unchanged.
- Verified 80 distinct real livery payloads, eight successful exports and reopenings, 52 unchanged section images, and 227 regression tests.
- Available through the updater; no new bundled release.

## 3.1.95

### Correct FH6 Livery Export Ownership Checks
- Fixed some owned FH6 liveries being incorrectly marked Preview only because ordinary group scale values resembled protected-content markers.
- The ownership scan now skips numeric fields inside validated extended transforms while continuing to detect genuine protected groups after them. Unowned and incomplete liveries remain blocked.
- Cached livery scan and local-preview results refresh automatically when rebuilt, without changing saved artwork.
- Verified export and reopening of a 3,188-placement livery, unchanged source bytes and rendered sections, protected-content rejection, and cache refresh regression coverage.
- Available through the updater; no new bundled release.

## 3.1.94

### Supporter Artwork Discovery and Larger Thumbnails
- Added a Supporters tab visible to everyone, with English and Korean labels.
- Published, currently available supporter artwork now shows its compact thumbnail without a supporter key, whether Featured or not. Full-size previews and downloads remain protected; non-supporters still get the Ko-Fi action instead of Download.
- Wide Community galleries now show at most six larger thumbnails per row. Smaller windows keep fewer columns, and artwork stays proportional and uncropped.
- Verified anonymous, member, supporter and expired-key access, scheduled availability, native interactions and all nine themes. Existing sign-ins, personal settings and artwork files are unchanged.
- Available through the updater; no new bundled release.

## 3.1.93

### Reliable Community Search
- Fixed Community search losing or restoring characters while background results and thumbnails update.
- Search now preserves the text and cursor you are editing, waits 300 ms after typing stops, and searches immediately on Enter without a duplicate request.
- Korean text composition is not searched before it is committed. Backspace, selection replacement, undo, paste and intentional search resets retain normal behavior.
- Added native input regression coverage for both Community adapters and all nine themes, including delayed out-of-order responses. Account access, artwork and Cloudflare services are unchanged.
- Available through the updater; no new bundled release.

## 3.1.92

### Easier Community Livery Browsing and Uploads
- Added a Livery tab between Timed Releases and Favorites for quickly browsing full-car designs.
- New livery uploads use the package's in-game thumbnail as their cover and first image. Additional photos no longer replace it.
- Upload a livery without adding photos, or attach up to three additional PNG, JPEG or WebP images. The enlarged viewer shows the cover first, followed by your photos.
- Existing uploads keep their current covers without showing the same first photo twice. Older KFPS clients remain compatible; account, supporter and timed-release checks are unchanged.
- Updated English and Korean upload labels. Packages without an embedded preview need to be re-exported with their game thumbnail.
- Verified real-package upload/download workflows, optional-photo limits, image order and all nine themes. Available through the updater; no new bundled release.

## 3.1.91

### More Reliable FH6 Livery Imports
- Importing a shared full-car livery no longer requires an existing personal full-car livery. KFPS verifies the active save account and can use a saved vinyl or an owned working design to confirm the creator name.
- Each import creates a fresh local saved-livery header with the recipient's identity and a new design ID. Source working-design or online metadata is not copied into the new header.
- FH6 can remain open. There is no close-the-game requirement for adding a livery. If the save or selected account changes during installation, KFPS stops safely and asks you to retry.
- Improved checks for explicit save selections, Steam and Xbox save locations, stale account information, Unicode names, repeated imports, cancellation, and rollback. Existing artwork and protected-design checks remain in place.
- Verified with 145 targeted regression tests, a real 2,559-shape livery imported twice into an isolated save copy, and an 8,793-shape synthetic livery. Existing save files and decoded artwork remained unchanged. These are save-file checks; the affected user's package still needs an in-game retry.
- Includes the Community gallery, livery sharing, and timed-release improvements from 3.1.90 in the bundled download.

## 3.1.90

### A New Community Gallery
- Community now opens directly inside KFPS with a clearer artwork grid, search and filters, larger image previews, and theme-matched text and controls.
- Open a creator's name to see their profile and scroll through their artwork. Favorites, follows, ignored creators, tags, revisions and your uploads remain available.
- Added upvotes and downvotes, including changing or clearing your vote. Download and Favorite have equally sized, clearly labeled buttons.
- Existing GitHub sign-ins and supporter verification are reused. Normal downloads remain available to signed-in members; supporter-only artwork still requires a verified key, with a Ko-Fi link when locked.

### Livery Sharing and Timed Releases
- Share supported FH6 full-livery packages with one to three PNG, JPEG or WebP photos. Open a photo to access a large interactive 3D preview using your locally installed FH6 car assets.
- Closing the 3D preview stops its workers and removes its temporary files. Car assets are not included in community downloads.
- Schedule an artwork's start and end time in your local time. Active releases appear in normal browsing and the dedicated Timed Releases tab.
- Timed thumbnails have a clock badge: red before opening and green while available. Hover to see the release window, including in creator profiles and the larger preview.
- Downloads stop at expiry; private files are then deleted by the scheduled cleanup job. Previously downloaded copies are unaffected.
- Artwork files remain in private storage behind the existing account and supporter checks. This update adds no private messaging or new paid tier.

### Validation
- Tested live synthetic uploads, 3,000-shape vinyls, a 1,200-shape livery, photos, downloads, voting, revisions, scheduling and repeated 3D shutdowns. Test artwork is removed after qualification.
- Existing app, Worker and updater compatibility checks remain part of publication. Full-livery sharing currently supports the existing FH6 package format, not new cross-game import support.

## 3.1.89

### More Reliable Generation Filenames
- Generated folders and files now use shorter names, preventing long image names from growing into filenames that Windows cannot save. This includes generation logs, checkpoints, previews, reports and finished vinyl files.
- Original image names remain recorded in the report. Your source images are not renamed or moved, and KFPS stays together in its existing folder.
- Repeated runs keep separate output folders. Existing results remain available, and older checkpoints can still be recovered.
- Checked long names, Korean names, repeated runs, previews and recovery. The naming change does not alter the generated vinyl data.
- This change addresses generated filenames, not every possible Windows path or installation problem.

## 3.1.88

### Consistent Editor Graphics
- Opening KFPS Editor.exe directly now uses the same graphics settings as opening the editor from KFPS. This addresses visual corruption and poor responsiveness reported when using the standalone editor.
- The affected user confirmed the test fix resolved their issue and improved responsiveness. Both launch paths were also checked with 2,950 shapes, a reference image, rotation, dragging, zooming, undo, recovery saves and project reopening.
- Editor startup logs now record the selected graphics policy to help diagnose future rendering issues. Project files, settings, the report window and the browser-engine version are unchanged.

## 3.1.87

### More Reliable FH6 Offline Vinyl Imports
- Fixed imported vinyls sometimes showing KFPS or an incorrect creator name. Imports now verify your current save account and use your own gamertag from a vinyl saved by that account.
- Each new import gets its own vinyl ID, current creation date and correct shape count instead of copying another vinyl's save details. This addresses reused metadata that could prevent imported vinyls from appearing or loading correctly.
- Improved save-folder selection for Steam and Xbox/Microsoft Store. If the active account is unclear, KFPS asks you to choose instead of guessing. If your gamertag cannot be verified, save one small vinyl in FH6 first and retry.
- Added verification before and after writing the new vinyl. A missing preview no longer copies an unrelated thumbnail or prevents the full vinyl data from being imported.
- Normal Offline Import works with FH6 open or closed. Reopen the in-game vinyl library after importing, or restart FH6 if it has not refreshed. Replacing an existing save-folder vinyl still requires FH6 to be closed.
- Confirmed in-game imports and correct gamertags on both Steam and Xbox. Previously affected vinyls need to be reimported from their JSON; existing entries are not automatically changed. This update does not change full-car livery imports, live-memory transfers or other games.

## 3.1.86

### Readable Community Descriptions
- Long artwork descriptions now wrap correctly in the Community details panel and enlarged preview. Tags and other details move down naturally instead of overlapping or disappearing off-screen.
- Small windows can scroll to reach the full artwork details and controls.
- Checked long English and Korean descriptions, paragraphs and unbroken text across multiple window sizes and themes.

## 3.1.85

### FM8 Conversion And Shape Consistency
- Fixed FM8 save decoding where nested groups could receive the wrong position, size, rotation or skew. Improved mask handling at group boundaries and when exporting the last shape.
- Shape conversion now consistently uses the actual shape ID before descriptive names or older metadata. This prevents stale labels from changing a shape during cross-game conversion.
- Added clearer diagnostics for incomplete groups and unrecognized save records instead of relying on the shape count alone.

### Correct Lettering And Previews
- Fixed invisible font bounds being drawn as filled geometry in the editor and JSON previews. Letters keep their original alignment and selection bounds.
- Corrected per-font letter and symbol assignments, including font-specific punctuation. Updated shape names, the named-font import registry, and English/Korean font labels together.
- Previews now preserve partially transparent mesh details and masks more accurately.

### Compatibility And Testing
- Added automated coverage for all 1,400 catalog slots across FH4, FH5, FH6 and FM8 conversion paths, all 880 font slots, and transformed designs up to 3,000 shapes. Managed-editor save, reopen and export workflows were also checked.
- These are local conversion and editor checks; native FM8/FH6 import and export-back confirmation remains a separate community test. This update does not add offline import support for FH4 or FH5.
- If a previous export already contains incorrect shapes or group positions, export it again from the original game save after updating. Updating KFPS cannot reliably repair data already lost in an older JSON.

## 3.1.84

### Resize Shapes From Their Center
- Added a remembered Resize from center option in the editor's Transform panel. Corner and side handles can now resize a shape, group or selection without moving its center, making it easier to keep shapes aligned.
- Hold Alt to temporarily reverse the setting. Ctrl still snaps to guides and the grid; Shift with a corner handle still skews. Centered snapping no longer shifts the shape's center.
- Fixed stray mouse-hover events moving a resize handle. Updated the English and Korean controls and corrected the resizing instructions in Help.

### Remember Wheel Visibility
- Added a Wheels checkbox to the 3D livery viewer. Hide the wheels once and subsequently opened cars also appear without them, including after restarting KFPS. Turn the checkbox back on to restore them.
- This only changes the preview. Your livery files and game import/export data are unchanged.

### Easier Community Tags
- Added a searchable, scrollable tag bank when uploading, replacing an upload or editing its tags. Choose a suggested tag, or type your own and press Enter.
- Selected tags appear above the search field with an X to remove each one. Custom and Korean tags are supported; duplicate tags are ignored.
- Keep up to 10 tags, with up to 24 characters per tag. Invalid entries show a clear message before submission, and unfinished text is checked when you press Upload or Save.

## 3.1.83

### More Helpful Problem Reports
- Report a Problem now gathers more troubleshooting information automatically, whichever KFPS page you report from. This includes editor startup and desktop logs, previous app sessions, worker logs and this installation's update history, including older log locations.
- Reports include the editor's latest recorded state, startup and lock-file checks, available memory and disk space, and selected program-file checks. This helps investigate an editor that will not open or a failed update without repeatedly asking you to find more logs.
- Main-app messages are saved through a bounded background writer. Reports also include recent messages still waiting to appear or be written, when available.
- Added a private collection checklist showing missing, unreadable or oversized logs. Logs from different KFPS sections share the attachment allowance more fairly.
- Updated the English and Korean reporting explanations. When technical details are enabled, compressed diagnostics go to the private support channel; screenshots you choose to attach remain public.

### Privacy And Limits
- Opening a report does not upload anything. You still review it and press Send report. Artwork, project files, recovery saves, game saves, browser profiles and credentials are not automatically attached.
- Existing size and retention limits remain. Reports capture available logs when opened; events that were never saved cannot be recovered. A particular project or image may still be needed to reproduce an artwork-specific issue.

## 3.1.82

### More Reliable Editor Startup
- Fixed leftover startup files preventing the editor from opening after an earlier instance has closed or crashed. Temporary file locks are retried automatically.
- Improved launching from both KFPS and KFPS Editor.exe. An existing editor is brought forward, including when minimized, instead of opening a duplicate. Dialogs that need attention are brought forward too.
- Repeated or simultaneous launch attempts reuse one editor. A launch is no longer reported as successful just because an old startup file exists.
- Failed startup releases its locks before showing an error, so leaving the error message open does not block another attempt. Failed editor pages can be reopened without resetting saved projects or settings.

### Clearer Errors And Diagnostics
- Added clearer English and Korean messages for locked folders, access problems and an editor or updater that has not responded.
- Added startup and window-activation details to the existing editor logs. The startup error report can still be created when the log file cannot be written.
- Projects, recovery data, favorites and settings stay in place. A running but unresponsive editor is not forcibly closed, to protect unsaved work.
- Windows may prevent focus changes after you interact with another application. In that case, the editor requests taskbar attention instead.

## 3.1.81

### Combine Editor Projects
- Open the project list, select a saved project and choose Add to Current Project to bring its shapes into your current canvas without replacing your work.
- Added shapes arrive inside one group named after the source project, with their original groups preserved inside it. Position, rotation, size, skew, colors, transparency, masks, names, visibility and locks are retained.
- Each addition is an independent copy. Changing or deleting the original project does not affect the added shapes, including after saving and reopening your combined project.
- Your current project's reference image, guides, view and save location stay unchanged. The source project's reference image and guides are not added.
- The combined project can contain up to 3,000 shapes. Additions that would exceed the limit are rejected without changing your work, and a successful addition can be undone in one step.

### Groups And Reliability
- Nested groups survive saving, reopening, recovery, and supported copying and Assets workflows. Fixed parent-group actions targeting the wrong group after filtering or renaming the layer list.
- Cancelled or failed additions leave no partially added shapes behind. Updated English and Korean controls, messages and project-list layouts.
- Game-exported JSON remains flat and does not contain editor groups. Share editor project files to preserve groups, and use an updated editor: older versions can lose the new nested structure when saving.

## 3.1.80

### Discord Sign-In Fix
- Fixed valid sign-in requests being rejected when your computer's clock differs from the reporting server. The sign-in countdown no longer depends on your computer showing exactly the same time.
- Added clearer messages for expired or declined requests, connection problems, temporary service errors and too many attempts. Your report text and prepared logs stay in place when you retry.
- Report-window logs now record the sign-in steps and specific failure codes, making problems easier to trace. Approval links, approval codes, cookies, tokens and account details are not written to these diagnostic entries.
- Updated English and Korean messages and the privacy explanation. The default-browser link and copyable backup link remain available while sign-in is pending.

## 3.1.79

### Reporting Language and Privacy
- Report a Problem now opens in Korean when your Windows display language is Korean. A language menu lets you choose English, Korean or your system language and remembers your choice.
- Translated the full report window, including screenshots, log explanations, privacy information, login help, errors and delivery messages. Switching languages keeps your text and attachments in place.
- Added an expanded privacy notice explaining what is collected, what is filtered out, who can see each part, how long copies remain, and how to contact us about privacy or deletion.

### More Reliable Reports
- Improved opening Discord sign-in in your normal Windows default browser. If it does not open, the report window keeps an Open in default browser link and a backup link you can copy.
- Logs are collected automatically from supported KFPS sections, including a current-session diagnostic record. The report window no longer asks you to find them manually.
- When Include technical details is checked, compressed logs must be attached. If preparation or upload fails, reporting shows an error instead of silently sending only a summary. You can still uncheck the option to send without private technical details or logs.
- Improved failed-login and report retry messages. Drafts and prepared logs remain available through sign-in and reopening the report window.

### Notes
- Nothing is submitted just by opening the report window or signing in. Press Send report when you are ready.
- Screenshots you attach are public; technical details and logs go to the private support channel. Existing log size and retention safeguards remain, and known omissions are shown.
- Older reports without compressed logs must be prepared again in KFPS, or sent with private technical details turned off.

## 3.1.78

### Editor Update
- All supported downloads now include the same verified editor engine. The advanced download without Python is retired.
- The editor has its own source package, with clearer boundaries for drawing, input, undo, saving, recovery and diagnostics. Existing projects, favorites, assets and settings stay in their current locations.
- Reduced repeated work during shape picking, transformations, reference-image navigation and background recovery saving.
- Large projects prepare drawing caches in smaller steps, reducing interruptions after opening. Large image decoding and some whole-project operations can still cause pauses.
- Reduced shape-library memory use by loading previews as needed and reusing them while browsing.

### Editing Fixes
- Fixed translucent shapes disappearing while moving shapes or navigating the canvas.
- Improved selecting and transforming mirrored, rotated and grouped shapes without unexpected movement.
- Improved transform-handle picking, selection overlays, layer selection and numeric input behavior.
- Hardened save/reopen, undo/redo, replacement operations and recovery against stale or interrupted work.
- Saved projects and recovery retain the existing 150 MiB total limit and 100 MiB embedded-reference allowance; this update does not raise those limits.

### Updates and Reporting
- The standalone editor now checks for KFPS updates even when the main app is closed. Click the red UPDATE indicator to stop its blinking for that version.
- Added a one-time editor update notice in English and Korean, with required acknowledgment and a support link.
- Report a Problem can attach complete retained editor, generator, transfer, upscaler, background-removal and livery-worker logs privately. Limits or unreadable files are shown as omissions.
- Reports now open in their own KFPS window with the supported log package loaded automatically, without choosing files by hand. Edited report text survives reopening the window for up to 24 hours.
- Discord authorization opens in your Windows default browser so an existing login can be reused. The report stays open in KFPS and signs in after you authorize it. Nothing is sent until you press Send.
- Fixed rapid editor actions losing diagnostic events before they reached the local log. Requests retry without duplicating accepted batches, and normal close gives pending events time to finish.
- Optional screenshots are clearly labelled public and appear in the public support post. Technical logs remain private and can be excluded before sending.
- Updated English and Korean reporting text and improved compatibility with reports from older versions.
- Fixed a main-app shutdown crash reproduced after switching through themes and pages.

### Notes
- No report is sent automatically. Review the report and any screenshots before sending.
- Recovery is additional protection, not a replacement for saving your project. A crash before the latest recovery write completes can still lose recent edits.
- Very large references, dense work and low available memory can still cause pauses. Hardware-specific black-canvas reports have not been reproduced on this test machine.

## 3.1.77

### Smoother Editor Interaction
- Reduced pauses when selecting, rotating, moving and zooming around shapes with a reference image loaded, including large vinyls with 3,000 layers.
- Improved picking of small or narrow shapes' resize handles, where overlapping handles could select the wrong action.
- Fixed framing selected shapes inside groups when using the Fit controls.
- Editor restarts now load fresh program files instead of reusing old cached code. Saved projects, recovery data, favorites and preferences are preserved.
- Improved the fallback to the normal canvas if accelerated preview rendering fails. The reported black-canvas issue has not been reliably reproduced, so this is additional protection, not a claim that every cause is resolved.

### Easier Guide Drawing
- Place a guide with two clicks or by dragging. You can zoom and pan while positioning its endpoint without losing the starting point.
- Hold Shift for 45-degree steps. Middle/right dragging or Space lets you pan while drawing.
- Improved selecting angled guides, cancelling unfinished lines, touch drawing, and returning keyboard focus to the canvas after changing guide settings.

### Saving and Troubleshooting
- Fixed saving a project containing only a reference image leaving it marked as unsaved.
- Switching the reference image above or below the artwork now marks the project as changed and schedules recovery saving.
- Added a Performance panel with recent frame timings, layer/reference information, recovery-save status and local logging health.
- Added bounded background diagnostic logs for editor actions, rendering failures, recovery acknowledgments and native-window events.
- Report a Problem can now include recent editor and relevant worker log excerpts. You can review the technical details or exclude them before sending; reports are not sent automatically.
- Updated English and Korean editor text for the new guide controls and diagnostics.

### Verification and Limits
- Tested immediate rotation-to-movement and zoom-to-movement sequences with 1,000, 2,000 and 3,000 visible layers, plus repeated group editing, undo/redo, save/reopen and rendering-failure checks.
- A 21-minute dense editing run did not reproduce the reported half-second gesture freeze. This does not guarantee pause-free operation on every computer: very large references, complex work and background operations can still cause interruptions.
- The rotation snap ring is unchanged in this update.

## 3.1.76

### New Free Theme
- Added RX-93 Psycho-Frame, a detailed mechanical theme inspired by the Nu Gundam. Available to everyone in Settings, with no supporter key required.
- Custom metal and ceramic buttons, armored panels, yellow piping, subtle moving details, and a matching KFPS wordmark.
- Raised the window controls above the bright armor edge so they remain easy to see at desktop and compact window sizes.
- Respects reduced-motion and ambient-motion settings, and pauses its decorative motion when the window is inactive or minimized.

### Theme Improvements
- Added reusable support for custom buttons, panels, sidebars, and title bars without changing how the app's controls work.
- Custom-themed buttons no longer build unused older decorations in the background.
- Checked theme selection, saved preferences, navigation, keyboard controls, and window buttons. Existing themes retain their default layouts.

## 3.1.75

### Larger Images and Language Updates
- PNG/JPG reference images can now be up to about 79 MB per file (just under 75 MiB). Storing the image inside your project requires extra space, which is covered by the new 100 MiB reference allowance.
- Projects can now hold up to 150 MiB of saved data, including layers, groups, guides, and your reference image.
- Your original reference image is preserved without silently reducing its resolution.
- Updated English and Korean messages to explain saving, recovery, errors, and keyboard shortcuts more clearly.

### Smoother Editing
- Reduced interruptions caused by background saving and checking your artwork.
- Recovery saves no longer repeatedly copy an unchanged reference image.
- Reduced reference-image memory use and fixed old image data unnecessarily remaining in memory after reopening projects.
- Improved performance when working with large numbers of layers.
- Improved pixel-art processing and reduced freezing during large text-generation operations.

### Safer Saving and Recovery
- Recovery saves are scheduled approximately half a second after you stop making changes, or within two seconds while you continue editing.
- Improved automatic restoration of your last completed recovery save after closing the editor or experiencing a crash, including your layers, groups, guides, reference image, and project name.
- Keeps a previous recovery copy in case the newest copy is damaged.
- Improved handling of failed saves, retries, and closing the editor before saving finishes.
- Changes made while a project is saving remain marked as unsaved.
- Starting a new canvas or opening another project is no longer overridden by an older loading or recovery operation.
- If a saved reference cannot be displayed, its original image data is preserved.

### Editor Fixes
- Improved reliability when opening projects, starting new canvases, undoing changes, replacing shapes, and generating artwork.
- Failed text or pixel-art replacements now preserve the previous artwork.
- Improved adding, copying, pasting, and inserting saved assets near the 3,000-layer limit.
- Fixed removed or replaced reference images unexpectedly reappearing.
- Fixed fully transparent layers losing their transparency when loading or changing colors.
- Fixed using the keyboard to favorite a shape also adding it to the canvas.
- Fixed temporary theme previews overwriting your saved theme.
- Changes to guides, the grid, and snapping are now correctly saved, recovered, and included in undo history.
- Improved keyboard shortcut setup for Korean input and the Space key. New shortcuts cannot accidentally reuse an existing shortcut.
- Fixed cases where an old dialog or loading state could interfere with your next action.

### Testing and Notes
- Repeated saving, reopening, crash-recovery, and file-size-limit tests.
- Completed a 21-minute stress test with 3,000 layers, 48 MP reference images, and 17,794 edits. Every checked project and recovery save preserved the artwork exactly, without reproducing the reported exponential memory increase.
- Larger images need more memory and take longer to open. Very large images and complex operations can still cause pauses. Recovery is additional protection, not a replacement for saving your project: a crash before the latest recovery save finishes can still lose recent changes.

## 3.1.74
- Hardened editor startup from KFPS and the standalone launcher. Startup now waits for the editor to become ready, reports failures, and avoids starting redundant processes when an existing window is busy.
- Fixed Reopen Editor sometimes changing only the URL fragment instead of reloading the page. Retrying a failed editor now starts a fresh page without deleting saved projects, settings or recovery files.
- Added bounded waits for project/resource/reference loading and backgrounded editor work. Reference-image installation errors now finish with an error instead of leaving a project load pending indefinitely.
- Open Editor on the generator page now activates the existing window without requesting a new canvas, and shows startup progress or errors on that page.
- Hardened startup against unavailable browser storage and made Korean editor error logging independent of Windows console encoding.
- Increased the embedded-reference budget to 50 MiB and total project/recovery budget to 100 MiB. Very large references still require more memory and can produce longer save/recovery pauses.
- Added native startup, failed-page retry, renderer-crash recovery, cold-launch, saved-project and storage regression coverage. Hardware-specific black-screen reports still need reporter logs to confirm their exact cause.

## 3.1.73
- Reduced editor interaction stalls by removing redundant hidden-canvas drawing, repeated mask-stack copies and unchanged mask-coordinate updates. Dense projects still have CPU-bound operations; this is not a guarantee of stutter-free editing.
- Reduced unnecessary layer-list rebuilding, nudge-history serialization and thumbnail work. Rapidly changing JSON browser sources now keeps the newest request authoritative.
- Removed the 16-megapixel reference-image cap. Original-resolution color sampling and project data are preserved, with GPU preview sizing adapted to the device. The existing 20 MiB stored-reference and 25 MiB project safeguards remain.
- Changed the editor's top-left heading to K-FPS for Korean localization only. The English heading remains KFPS Vinyl Editor.
- Added large-reference save/recovery, preview caching and interaction regressions, alongside native editor, shape, history, localization and sustained-session verification.

## 3.1.72
- Added English and Korean editor localization, selected from a compact dropdown at the lower left. The first selection follows Windows display language; saved choices apply when the editor is reopened without discarding the current workspace.
- Added a one-time arrow notice explaining the language switch. It requires acknowledgment, remembers confirmation across restarts, and remains retryable if settings cannot be saved.
- Added a reusable asset library for shapes and editor groups, with thumbnails, search, insertion, renaming, deletion and portable asset import/export. Assets are stored independently of generated, exported and library JSON files.
- Added optional overlap cycling and a selection menu for stacked layers, arithmetic expressions in numeric fields, and draggable numeric labels with consistent undo behavior.
- Reduced repeated shape serialization when recording selected-object edits. Large projects can still pause during expensive operations; this is not a complete performance fix.
- Added shared English/Korean catalogs and automated localization checks while preserving artwork names, shape identities, editor groups and flat game-export formats.

## 3.1.71
- Added a searchable livery grid displaying original FH6 save thumbnails, with search by livery name, car model and car ID.
- **3D preview is now optional.** Browse, select and export liveries without opening the 3D viewer.
- **Preview omissions do not remove artwork from the transfer.** FH6 full-livery packages preserve the original game-saved artwork instead of rebuilding it from the renderer. Details missing from the preview remain preserved for supported same-car exports and imports.
- Fixed Export Selected automatically opening the 3D viewer. Export now refreshes Saved packages while preserving your selection and current view.
- Added missing or damaged thumbnail placeholders and thumbnail refresh when rescanning or reopening the catalog.
- Added on-demand thumbnail loading for large collections and improved compact-window layouts.
- Existing ownership, completeness and exact-car checks still apply. Unsupported or incomplete transfers remain blocked rather than silently exporting partial artwork.

## 3.1.70
- Hardened updater 1.0.4 against locked Windows files: check existing destinations before installation and briefly retry transient locks. Persistent locks stop the update with a close-and-retry message.
- Fixed rollback unnecessarily replacing unchanged files, reporting completion after failed restoration, and discarding recovery information on the next run. Incomplete rollback remains retryable; retained backups from older failed rollbacks are rechecked.
- Added native Windows lock, interruption and rollback regression tests, plus an installed-location signed handoff test with locked-file failure and retry coverage.
- Includes the independent editor, persistent favorites, Enter-to-save fixes, project-sharing acknowledgment and matte Blackout / Whiteout themes from 3.1.69.

## 3.1.69
- Added an independent KFPS Editor window and launcher beside KFPS.exe. Start it directly or from KFPS, and keep editing after closing the main app without changing the existing Fabric editor or project/export formats.
- Moved editor preferences, including favorite shapes, into persistent app-folder storage so they survive editor restarts and local port changes. Favorites stored only in an old external browser profile are not automatically migrated.
- Added matte Blackout and Whiteout themes with contrasting text and controls. Theme adjustment now starts with six primary colors, a starting-theme selector, Reset colors and a contrast indicator; all previous color options remain under More colors.
- Fixed Enter confirming naming dialogs without saving, custom layer names being lost on project reload, and canvas shortcuts modifying artwork behind open dialogs. Added bounded save requests and retry checks.
- Added a one-time acknowledgment explaining that projects preserve editor groups, while exported import JSONs must remain flat. Project sharing, recovery, native close choices and settings persistence have additional regression coverage.
- Updated the signed bootstrap updater to 1.0.3 to install and repair the independent editor launcher. Updates wait until the editor is closed to protect open work.
- The desktop host is not a Fabric rewrite or a guarantee of higher frame rates. Very dense projects can still pause during expensive operations.

## 3.1.68
- Improved dense native-shape editor rendering and reduced duplicated geometry memory while preserving Fabric, shape identities and export data.
- Released discarded image and GPU resources more reliably and added recovery from GPU-preview context loss.
- Made recovery more frequent, with a 500 ms idle delay and a two-second continuous-edit scheduling deadline, including held nudges, Undo, Redo and history navigation.
- Fixed Save completing against an older revision incorrectly marking newer edits as saved or clearing their recovery. Added ordered recovery writes, retries, restart protection and clearer storage status.
- Kept newer browser recovery available while app-folder storage is slow, and added timeouts and legacy recovery compatibility checks.
- Added reference-image size limits and project-size preflight checks; oversized reference replacements preserve the existing image.
- Fixed native-font digit generation across all 11 fonts. Heavy 3,000-layer projects can still pause, especially on slower CPUs; further performance work remains.

## 3.1.67
- Added a one-time Korean-language message for DCInside users, shown only when the Windows display language is Korean. Regional formats, keyboard layouts and location do not trigger it.
- Clarified how to gather feedback and use Report a Problem, including public issue descriptions and optional private technical details. The notice remembers dismissal and waits behind existing welcome messages.

## 3.1.66
- Fixed FM8 community vinyls importing or exporting as different shapes by correcting the shared shape-identity mapping used by live transfers and offline Library processing.
- Library rescans regenerate affected exported JSONs from their original saved sources without changing the game saves. Previously exported standalone JSONs are not rewritten automatically; re-export them from the intended in-game design.
- Added regression coverage for all 1,400 library shapes, with and without resource metadata, while preserving non-community identities, artwork fields and existing ownership checks.

## 3.1.65
- Added a one-time introduction to the local Background Remover, with a direct Open Background Remover button, privacy information, and a first-use AI download note.
- The new notice waits behind earlier welcome notices, remembers dismissal across restarts and settings resets, and does not automatically download models or process images.
- Tightened release packaging so dependency validation cannot reintroduce Python cache files, with a final check for forbidden runtime and personal state before creating the bundle.

## 3.1.64
- Replaced the external background-removal link with a built-in local tool featuring Anime (soft edges), Illustration (refined), and Logo / flat colour modes. Images stay on your computer.
- Added zoom, comparison and mask views, erase/restore brushes, a connected-colour eraser, undo/redo, and correction sessions that can be resumed after restarting KFPS.
- Added transparent PNG saving and Use as source controls while preserving original files and existing transparency by default.
- Added near-empty-result warnings, detailed error reports, cancellation, verified engine repair, and bounded processing with process-tree memory protection. AI modes download their required files on first use; logo mode needs no additional download.
- Added nine Mini Kloudy splash images alongside the existing artwork. Each launch randomly selects one of the ten images, keeping the animated rings and safely skipping missing or damaged artwork.
- Complex backgrounds may still need touch-ups. Refined illustration mode is optional because it can remove delicate details.

## 3.1.63
- Added a Join the server button beside the announcement bar on every page, opening the KFPS Support server in your default browser.
- Added a one-time community welcome popup pointing to the new button, with an invitation to get help, report issues, and share your work.
- Included a separate Vinyl Contest reminder with the createinsane submission tag, 30 September deadline, and prizes; the reminder expires after the deadline.

## 3.1.62
- Replaced the external upscaler link with a native 2x/4x upscaler for photos, anime, and text, including previews, transparent-image support, cancellation, and save/use-as-source controls.
- Added verified first-use engine downloads, bounded processing, and per-run diagnostics without requiring Node.js or CUDA.
- Added a one-time welcome notice pointing to Report a problem and introducing the new upscaler; dismissal persists across restarts.
- Updated Mini Kloudy's splash artwork while preserving the circular layout and animated rings.

## 3.1.61
- Added Report a problem beneath Credits, with automatically prepared diagnostic context and review in the system default browser.
- Added Discord sign-in and support reporting with public issue posts, optional private technical details, and a permanent support-server invitation.
- Preserved local reports and drafts on failures, prevented duplicate submissions, and added automated privacy, delivery, and interface checks.

## 3.1.60
- Added Standard and High livery preview quality, with sharper native-vector textures and faster reuse of validated car and texture caches.
- Improved car-switch loading transitions, reduced repeated rendering and material allocations, and added bounded memory usage, cancellation, and graphics-failure diagnostics.
- Fixed valid received livery packages being rejected by minor preview-render differences between installations while preserving source, ownership, and integrity validation.
- Made Saved packages Add failures visible beside the package list and retained duplicate-add protection.

## 3.1.59
- Fixed skewed-shape side resizing changing edge directions and Shift-corner drags jumping or resetting existing skew.
- Fixed selection outlines remaining after layer reordering, deletion, and project reloads.
- Fixed Undo during an active drag reapplying the cancelled move, resize, or skew when the mouse was released.

## 3.1.58
- Replaced the rectangular startup message with a circular Mini Kloudy splash using a white, pink, and purple palette sampled from the supplied artwork.
- Added opposing animated progress and accent rings that run only while the startup splash is visible.

## 3.1.57
- Reworked FH6 full-livery decoding and rendering for nested and mirrored groups, masks, windows, side-specific projection, and multiple source format generations.
- Added deterministic chassis projection fitting, stricter renderer resource cleanup, and revised caches for stable repeated car switching.
- Hardened exact-car package qualification so incomplete or foreign-owned source data remains blocked while valid owned liveries retain complete export diagnostics.
- Made update availability follow the signed stable channel and added gated publication of an installable update after each validated version bump.

## 3.1.56
- Added live updater status for signed-channel checks, manifest verification, file inventory scans, downloads, backups, installation, and final verification.
- Kept interactive updater failures open with the failed phase, reason, log path, and report path visible in the terminal.
- Preserved non-interactive `--no-pause` behavior for automation and made successful in-app updates close only after KFPS relaunches.

## 3.1.55
- Changed the startup splash headline to provide an obvious in-app update test marker.

## 3.1.54
- Fixed Recommended bundle preparation leaving OpenCV package metadata installed while shared `cv2` files were missing.
- Reinstall locked dependencies after runtime sanitization and reject incomplete wheel files before packaging.
- Added isolated native dependency API checks so local user packages cannot hide a broken bundled runtime.

## 3.1.53
- Version-only update to validate in-app updating from 3.1.52 installations.

## 3.1.52
- Moved the installed updater's self-handoff into KFPS's preserved runtime folder so temporary-file cleanup cannot remove the running updater mid-sync.
- Verified the full non-Git bundle update path preserves packaged Python and runtime output while cleaning up the handoff afterward.

## 3.1.51
- Fixed native launcher updates failing on Windows installations whose localized certificate utility output did not match the updater's English-only hash parser.
- Replaced text-parsed launcher verification with locale-independent SHA-256 hashing of the actual file bytes.
- Added source and installed launcher hash diagnostics plus backward-update and rollback regression coverage.

## 3.1.50
- Added retroactive mask-layer detection and cached mask counts for existing JSONs across every Outputs source.
- Added clear MASKS indicators to output tiles, Community upload selection, and Community artwork details without exposing invisible mask geometry in previews.
- Kept Ignore Creator visible on other users' profiles while signed out by routing through account connection, while preserving the self-ignore guard.

## 3.1.49
- Fixed subsequent FH6 transfers failing when another open group used a compatible root-vtable variant not covered by the first locally recovered profile.
- Expanded verified local profiles by merging compatible vtable variants and allocator-window hints after one bounded, exact-revalidated recovery pass.
- Preserved terminal ownership refusals, process-change protection, and fail-closed handling for unrelated authoritative locator failures.

## 3.1.48
- Fixed local FH6 compatibility recovery on Steam layouts whose active livery allocator sits outside all known and cached windows.
- Bounded cold-start discovery to writable livery arenas, then required exact profile, group-tree, process, and ownership revalidation before use or persistence.
- Added cold-cache regression coverage for allocator discovery, recovered-window handoff, ownership refusal, and process changes.

## 3.1.47
- Added local-only FH6 compatibility recovery when no shared profile matches, with allocator-bounded discovery and exact revalidation before use.
- Persisted verified recovered profiles separately for immediate reuse without modifying or publishing the shared profile registry.
- Added a one-shot diagnostic launch mode and fail-closed coverage for process changes, ownership refusals, recovery timeouts, and profile persistence.

## 3.1.46
- Fixed Community profile shortcuts opening the wrong personal catalog tabs.
- Added account-level creator ignoring, with ignored artwork hidden from Community catalogs and a profile manager for restoring users.
- Added migration-safe Community deployment backups and end-to-end coverage for ignore and unignore behavior.

## 3.1.45
- Allowed creators to choose Everyone or Supporters when restoring their own previously removed Community artwork.
- Kept audience immutable on active revisions and retained supporter verification when restoring supporter-only access.
- Preserved artwork identity, classification, revision history, and cross-account duplicate protection during restores.

## 3.1.44
- Added disposable end-to-end Community validation for authentication, browsing, uploads, downloads, classifications, supporter access, version synchronization, deletion, resubmission, and invalid-file quarantine.
- Added isolated staging and production deployment tooling with sanitized diagnostics, rollback records, compatibility checks, and automated CI coverage without adding Node.js as an application runtime requirement.
- Fixed Community supporter-access refresh ordering and hardened recommended-bundle Python dependency validation.

## 3.1.43
- Auto-detected the single supported running game for live import and export instead of requiring a live game selector.
- Blocked live transfers when no supported game or multiple game processes are running, and revalidated the detected process before memory access.
- Kept game selection scoped to offline save scanning and import workflows.

## 3.1.42
- Consolidated FH4, FH5, FH6, and FM8 live vinyl location behind one versioned, deterministic engine with exact process, layer, and ownership validation.
- Improved allocator-window reuse and fail-closed handling for grouped, nested, and foreign vinyls across supported games.
- Added privacy-scrubbed, dated live-memory diagnostics with a self-rebuilding index and stable latest-report shortcuts by game and operation.
- Standardized live-transfer run folders by target game and operation, including collision-safe names for repeated attempts within the same second.

## 3.1.41
- Fixed FM8 offline save scans skipping vinyl groups imported through earlier Forza titles.
- Recovered the older FM8 shape-record format without changing current FM8 or Horizon decoding.
- Preserved strict ownership checks so downloaded or unverifiable vinyls remain excluded from offline exports.

## 3.1.40
- Fixed large nested FH6 exports failing during the exporter's second hierarchy verification after the fast locator had already validated them.
- Limited group metadata reads to the fields KFPS actually uses, avoiding false failures when valid group objects sit near memory boundaries.

## 3.1.39
- Fixed owned FH6 nested, transformed, and mirrored child groups being rejected as unverifiable during live export.
- Preserved fail-closed ownership checks by separating only verified structural flags from owned and restricted states.
- Prevented valid exact-RTTI matches from falling through to a redundant full-memory recovery scan for these groups.

## 3.1.38
- Centralized FH4, FH5, FH6, and FM8 capabilities, store variants, save discovery, ownership policy, locator selection, and shape compatibility behind tested game adapters.
- Fixed FM8 offline discovery across Microsoft Store and Steam save layouts while retaining strict local ownership filtering.
- Hardened FH6 exact-RTTI recovery so one changing memory page no longer discards an entire allocator block, while keeping relevant unreadable pages fail-closed and recording precise locator rejection diagnostics.

## 3.1.37
- Isolated full-livery scanning, indexing, rendering preparation, package handling, and save installation from the main KFPS process.
- Added dedicated full-livery cache, catalog, recovery, diagnostics, cancellation, timeout, and memory-safety boundaries.
- Added lifecycle and release-qualification safeguards so the experimental livery workspace can be tested across more hardware and installation layouts without being treated as stable prematurely.

## 3.1.36
- Added ownership-aware FM8 offline save scans and live grouped-vinyl transfers, blocking foreign content while preserving owned nested groups.
- Removed FM8 creator-name setup; offline scans and import templates now rely directly on verified local ownership state.
- Added fast FM8 live-group location, recursive flattening, cross-game shape normalization, and fail-closed transfer validation.

## 3.1.35
- Fixed offline imports turning color channel value `1` into `255`, which caused isolated shapes to appear bright red, green, blue, cyan, magenta, or white.
- Preserved byte-based RGBA colors exactly while retaining support for explicitly normalized floating-point colors.
- Added regression coverage for the shared offline vinyl encoder used by supported local-save targets.

## 3.1.34
- Fixed FH6 live imports into grouped 3000-layer templates by locating the actual writable leaf table instead of the parent group table.
- Added complete template validation, pre-write backups, write verification, and automatic rollback so failed imports stop without leaving partial edits.
- Improved exact live-group validation while preserving recursive exports for grouped vinyls at any supported layer count.

## 3.1.33
- Fixed every Outputs right-click file action, including copy, cut, paste, move, rename, folder creation, and confirmed deletion.
- Kept initialized app tabs loaded for faster return navigation while suspending the hidden 3D livery viewer.
- Stabilized right-click selection state and added full interface-level file-operation regression coverage.

## 3.1.32
- Allowed owned, foreign-free FH6 liveries to export even when referenced raster artwork cannot be resolved for the local preview.
- Preserved unresolved references and the exact FH6 source inside packages while clearly tracking preview completeness.
- Replaced the misleading unsupported-target state on private local livery previews without weakening ownership checks.

## 3.1.31
- Reworked FH6 livery stream decoding to preserve nested group transforms, child order, masks, native gradients, built-in decals, and section placement across complex liveries.
- Fixed missing, reordered, incorrectly tinted, and falsely masked artwork in full-livery previews, including valid off-canvas gradient clipping and unavailable built-in decal handling.
- Invalidated stale livery preview caches and expanded corpus-based regression coverage while keeping unowned liveries hidden and export ownership checks fail-closed.

## 3.1.30
- Reworked FH6 full-livery mesh classification and section routing to recover missing doors, fenders, hoods, trunks, bumpers, wings, mirrors, side skirts, and exterior-window artwork across more car models.
- Added a constrained section-aware projection path for verified livery surfaces without exact UV3 coordinates, while improving left/right isolation, stable framing, and wheel-based vehicle grounding.
- Fixed zero-padded built-in decal lookup, transparent native-gradient handling, and incomplete local-preview reporting without weakening strict package exports.
- Validated every unique nonempty livery available in the development corpus across 46 cars while keeping unowned liveries hidden and existing ownership protections intact.

## 3.1.29
- Fixed completed, checkpointed, and safely stopped generations not appearing in Outputs until a manual refresh or restart.
- Kept editor exports, editor projects, and replaced JSON metadata synchronized with the desktop app immediately after saving.
- Hardened generator log forwarding so Windows console encoding cannot interrupt output handling.

## 3.1.28
- Reworked application startup and shutdown ownership so background workers, timers, subprocesses, and queued work stop cleanly without leaving KFPS processes behind.
- Unified supported vinyl JSON detection, shape resources, foreign-schema conversion, preview rendering, editor loading, and Community validation behind one tested shape contract.
- Hardened the local editor and game-memory boundaries with per-session editor authentication, safer Fabric operations, read-only probes by default, and deterministic process-handle cleanup.
- Split Outputs indexing, metadata, Community catalog parsing, development tooling, and right-click menus into focused components while preserving the existing user workflows.
- Rebuilt update and release safeguards around exact Git commits, complete backups, rollback verification, tracked-file-only archives, manifests, hashes, and automated Windows quality checks.
- Added an explicit graphics-backend policy and expanded compatibility, lifecycle, updater, release, schema, editor, and Outputs regression coverage.

## 3.1.27
- Made Outputs right-click Copy place selected JSON files on both the KFPS clipboard and the native Windows clipboard for direct pasting into File Explorer.

## 3.1.26
- Added a session-only WIP warning to the Full Livery Workshop so its unfinished preview status is clear before the page can be used.

## 3.1.25
- Fixed FH6 livery transform records being misread as unsupported native vinyl shapes, which prevented affected cars from opening in the 3D preview.
- Tightened livery shape validation and invalidated stale full-livery preview caches so corrected artwork is rebuilt automatically.

## 3.1.24
- Fixed runaway RAM usage on affected AMD systems by unloading stale full-livery viewers immediately, rendering only on interaction, and releasing the complete WebGL context between cars.
- Prevented repeated car clicks from restarting active preview work and added hard cancellation, process-tree cleanup, and memory limits to local chassis conversion.
- Reduced uncached chassis preparation to one deterministic stock configuration and streamed converter output to avoid loading mutually exclusive body-part variants or duplicate model data into memory.

## 3.1.23
- Rebuilt FH6 full-livery model preparation around each car's complete authored scene, preserving transformed chassis and window geometry while exposing complete locally available body-part variants.
- Reworked livery mapping to use exact FH6 livery coordinates and independent section masks only, eliminating inaccurate guessed projection on curved, asymmetric, and window geometry.
- Improved native-gradient and raster-decal rendering, invalidated stale livery caches, and hardened package and converter validation across the installed FH6 car catalog.

## 3.1.22
- Fixed GPU memory growth in the full-livery 3D viewer by releasing WebGL textures, materials, geometry, animation work, and rendering contexts when previews close or change.
- Stopped hidden livery previews from rendering and eliminated unnecessary per-frame canvas resizing, with particular benefit for affected AMD GPUs.

## 3.1.21
- Fixed the close button. Hope you're happy Lance.

## 3.1.20
- Replaced broad FH6 layer-count searches with exact RTTI type matching inside the verified livery allocator, reducing normal grouped-vinyl location to a small, deterministic memory scan.
- Added allocator-window discovery and persistent profile caching without reusing stale group pointers; every export still rediscovers and validates the complete currently open hierarchy and ownership state.
- Made complete exact-RTTI no-match results terminal so KFPS no longer launches noisy multi-gigabyte fallback scans after authoritative coverage, with expanded diagnostics and regression tests.

## 3.1.19
- Restored near-instant FH6 RTTI exports by searching the normal editor allocation range before broader balanced memory coverage.
- Moved the verified FH6 RTTI graph fallback ahead of the noisy count scan while retaining the established FH4 and FH5 locator order.
- Expanded successful locator diagnostics and verified an 82-layer nested export in 1.59 seconds with ownership protection intact.

## 3.1.18
- Fixed FH6 live exports timing out after scanning small memory allocations while leaving the largest active heap regions untouched.
- Balanced large and small memory-region coverage across the fast and fallback locators without weakening strict layer validation or ownership protection.
- Added the current FH6 3.420.696.0 RTTI profile to the packaged offline registry and expanded failed-session diagnostics with profile and scan-coverage details.

## 3.1.17
- Fixed intermittent FH6 live exports failing to locate the currently open vinyl even when the current RTTI profile was available.
- Improved live-group scan coverage and prioritization so valid editor data is found before stale memory lookalikes on different PC memory layouts.
- Hardened fallback validation against incomplete vectors, duplicate layer references, and partially decoded candidates while retaining fail-closed export safety and grouped-vinyl handling.
- Added persistent diagnostics for failed fast-location attempts to make future compatibility reports actionable.

## 3.1.16
- Added the public FH6 Full Livery Workshop for scanning local saves, previewing complete vinyl placement liveries on their exact car model, and managing shareable livery packages without requiring a supporter key.
- Added portable local car-mesh preparation, deterministic section rendering, cached 3D previews, and an included standalone converter so a recipient can prepare supported FH6 cars from their own installation.
- Added same-car package import and export with semantic source verification, automatic package revision migration, and fail-closed ownership protection for liveries containing content that cannot be shared.
- Hardened package paths, integrity validation, render completeness, cancellation, stale-cache recovery, updater preservation, and uncached-to-cached startup behavior.

## 3.1.15
- Fixed live FH5 exports incorrectly refusing owned grouped vinyls that use mirrored nested groups, while retaining fail-closed ownership checks for restricted or unknown content.
- Revalidated recursive flattening against a real 223-layer, 39-group FH5 vinyl and kept the corrected interpretation scoped to FH5 so FH4 and FH6 policy behavior remains unchanged.

## 3.1.14
- Added fixed final-build FH5 live-export locator support for both Steam and Microsoft Store/Xbox installations, independent of the FH6 RTTI updater.
- Added a faster direct FH5 group scan with verified recursive flattening, while retaining the existing count and graph locators as compatibility fallbacks.
- Extended fail-closed ownership verification to FH5 so an export is refused whenever KFPS cannot verify the complete live vinyl hierarchy; some owned grouped vinyls may be conservatively refused until broader live FH5 validation is complete.

## 3.1.13
- Extended fail-closed live-export ownership verification to FH4 after confirming that FH4 uses the same group ownership state as FH6.
- Rechecked FH4 ownership immediately before and after reading every layer, and made ownership refusals terminal so fallback locators and stale validation reports cannot bypass the decision.

## 3.1.12
- Made the downloaded Community Library visible in Outputs and the Community upload browser for every user while keeping supporter-only downloads and offline save tools locked behind supporter access.
- Fixed Community downloads becoming inaccessible after navigating away; Library files now remain reachable through parent navigation and after restarting KFPS, while rejected downloads leave the browser and filesystem unchanged.
- Replaced the bundled black-and-white KFPS Community logo with the sanitized 181-shape portable version for faster previews and more efficient imports across supported games.
- Hardened rapid Outputs file operations against transient Windows indexer locks and made delayed index-cache saves exit cleanly during shutdown.

## 3.1.11
- Added Outputs sorting by newest date, natural alphabetical name, fewest shapes, and most shapes while keeping folders first and selections stable.
- Added a right-click Move to folder submenu for one or many selected JSONs, covering every available output category and nested managed folder without overwriting filename collisions.
- Kept cached thumbnails attached to moved JSONs and retained responsive bulk moves for large output libraries.

## 3.1.10
- Fixed newly rendered thumbnails appearing in the Outputs browser only after changing folders; Generated, Editor, Game Export, and Library tiles now update immediately without rebuilding the folder view.

## 3.1.9
- Added fail-closed FH6 live-export ownership verification across the complete loaded group hierarchy, preventing content not owned by the current profile from being exported.
- Added authorized recursive flattening for owned grouped vinyls with parent-transform composition, exact layer-count validation, and no partial exports.
- Rechecked ownership and hierarchy identity after every live read, and made ownership refusals terminal so fallback scanners cannot bypass the decision.

## 3.1.8
- Added FH4 Microsoft Store/Xbox offline vinyl-library scanning and additive JSON import with full account-slot backups, concurrent-save protection, atomic index updates, and rollback verification.
- Preserved FH4-specific raw shape identities when returning exported vinyls to FH4 while retaining canonical cross-game normalization for FH5 and FH6.
- Updated Outputs, logging, Help, and supporter information for the complete FH4 offline workflow and its game-closed safety requirements.

## 3.1.7
- Added normalized FH4 online live import and export with the same cross-game JSON shape identities used by FH5, FH6, and FM8.
- Added a dedicated non-supporter Support tab with clearer one-time-purchase benefits, complete offline library workflow details, and automatic hiding after a supporter key activates.
- Removed the repeating top-right supporter advertisement so the Support tab is the single unobtrusive place for supporter information.

## 3.1.6
- Added append-only, content-aware backups of the complete `imgs` folder with a remembered destination and background progress.
- Made large Outputs libraries substantially more responsive when browsing folders and selecting, cutting, or moving hundreds of JSONs.
- Preserved cached thumbnails when JSONs are moved or copied so file management no longer triggers unnecessary preview regeneration.

## 3.1.5
- Rebuilt Outputs as a source-scoped file browser with back, forward, parent-folder, nested-folder jump, search, folder creation, renaming, copying, moving, pasting, and permanent deletion.
- Added File Explorer-style selection for JSONs and folders: single-click selection, Ctrl toggles, Shift ranges, Ctrl+A, keyboard file operations, and selection-aware right-click actions.
- Kept generated, editor, game-export, and Library storage boundaries protected while allowing folders and JSONs to share the same visible name safely.

## 3.1.4
- Fixed the calibrated FH6 live group locator rejecting valid modern shape IDs and translucent layers after it had already found the correct RTTI group.
- Replaced oversized fallback memory scans with exact active-vector validation while retaining count, table, pointer, transform, and mask safety checks.

## 3.1.3
- Rebuilt the Editor page as a searchable project manager with asynchronous previews, clear service status, direct blank-canvas and JSON workflows, and first-run tutorial controls.
- Reorganized the manual editor around a complete tool rail, persistent Layers and Inspector workspace, precise selection and arrangement commands, visible history, recovery, reference images, guides, masks, text, pixel art, and export checks.
- Separated editable projects, temporary recovery, and portable JSON exports with atomic writes, duplicate-name protection, unsaved-work confirmation, serialized preview rendering, and safer local editor endpoints.
- Expanded the in-editor tutorial, Help topics, user manual, editor manual, and automated coverage for project handling, local service security, responsive layout, and editor interaction contracts.

## 3.1.2
- Added a dedicated eight-slot Featured gallery before Browse in the Community Hub, with curated artwork removed from ordinary discovery views while remaining available in personal views.
- Made featured supporter thumbnails visible to everyone with a clear supporter badge and a friendly Ko-fi prompt for locked downloads, while retaining verified access for full previews and JSON files.
- Added live Featured slot tracking and an enforced eight-artwork limit to the moderation panel, plus scope-aware catalog caching so the complete gallery restores immediately on later launches.

## 3.1.1
- Fixed local Forza mask decoding so terminal and nested mask markers render correctly without hiding ordinary colored shapes.
- Made Regenerate Local Thumbnails replace every managed preview across Generated, Editor, Game Export, and Library sources, retain those replacements after restart, and invalidate caches by renderer content instead of file timestamps.
- Fixed the 300-layer editor GPU handoff so source overlays keep their orientation, saved project layer IDs cannot collide during duplication, and rapid duplicate, undo, and redo commands execute in order without losing layers.

## 3.1.0
- Upgraded the manual vinyl editor for responsive work at the full 3,000-layer FH6 limit with indexed canvas state, bounded parallel resource loading, reusable caches, and a virtualized searchable layer browser.
- Added a transient GPU interaction renderer for smooth pan, zoom, transforms, masks, and source overlays while retaining the exact Fabric render after each interaction settles.
- Reworked editor history and autosave around shared unchanged layers, differential object restoration, deferred writes, stable editor IDs, and faster bulk selection, replacement, grouping, and layer-order operations.
- Enforced the 3,000-layer maximum across imports and creation tools, completed all 40 upper-letter resource slots, preserved editable project metadata, and kept exported FH6 JSON free of editor-only fields.
- Added repeatable 3,000-layer performance, project/export compatibility, mask, fallback-renderer, autosave, history, interaction, responsive-layout, and layer-order regression coverage.
- Prevented Git-checkout updates from deleting ignored local state such as worker dependencies, Wrangler databases, `.dev.vars` secrets, local virtual environments, previews, or rollback files, and made file verification independent of the optional `Get-FileHash` PowerShell command.

## 3.0.100
- Replaced the rate-limited GitHub API update check with cache-busted raw version checks, visible connection status, five-minute polling, and patch notes refreshed directly from GitHub.
- Made forced local thumbnail regeneration survive app restarts by preferring the newest valid managed or adjacent preview while preserving newer personal PNG overrides.

## 3.0.99
- Allowed Community Library downloads to use live online import while keeping scanned game-save library items protected as already present in the game.

## 3.0.98
- Replaced the manual UI scale multiplier with native Windows DPI scaling, a freely resizable frameless window, compact responsive layouts down to 960x600, and saved normal/maximized window geometry.
- Made Regenerate Local Thumbnails force-render every browser-visible local JSON without the normal background item or time limits, replace KFPS-managed previews, preserve personal adjacent PNGs, and report partial failures accurately.
- Saved the latest validated FH6 RTTI registry during normal app startup so live importing can reuse it offline without replacing the last good cache after a failed network refresh.

## 3.0.97
- Connected live FH6 locator updates to the Cloudflare registry used by trusted calibrators, while retaining GitHub and every existing cached, packaged, built-in, and live-search fallback.
- Made registry-source changes refresh immediately so an older GitHub cache cannot delay a newly calibrated game build after updating KFPS.

## 3.0.96
- Added a yellow MASKS identifier to Community artwork tiles, derived from validated shape data so existing and future masked vinyls are labeled automatically.
- Added Regenerate Local Thumbnails to Settings, which safely clears the dedicated runtime thumbnail cache, reindexes every local output source, and rebuilds previews in a low-priority worker without changing artwork or JSON files.

## 3.0.95
- Rendered Forza mask layers as ordered cutouts in Outputs, Community uploads, and editor-browser thumbnails while preserving detail layers placed above each mask.
- Kept mask-free preview rendering byte-for-byte compatible with the previous renderer and added focused coverage for legacy mask flags, transparent output, checkerboards, artwork bounds, and layer order.
- Versioned Community preview and thumbnail URLs by their verified hashes so regenerated server assets replace stale cached images immediately.

## 3.0.94
- Added the public Night City 2077 theme for supporters and non-supporters, with original angular controls, packaged Rajdhani typography, saturated red/cyan signals, layered depth, scrolling glyph rails, restrained glitches, and custom page transitions.
- Added theme-owned popup, field, navigation, scrollbar, tooltip, and interaction treatments with clipped glow and readable 105% text while preserving reduced-motion, ambient-motion, and effects preferences.
- Refined every page and Community subtab around a consistent technical hierarchy: major groups use restrained route rails, previews and readouts are enclosed, repeated content stays lightweight, and the live-status channel remains clear of background telemetry.

## 3.0.93
- Added the public Apex Vector theme for supporters and non-supporters, with a flat high-contrast race-control interface, original technical assets, packaged IBM Plex fonts, restrained idle telemetry, and custom page transitions.
- Expanded the modular theme contract with optional theme fonts, isolated foreground telemetry, live semantic navigation colors, and clipped custom control treatments while preserving existing theme behavior.
- Showed the Ko-fi supporter promo throughout public themes when no key is installed, displayed the correct dynamic thank-you or support message, and kept Windows 94 and Overdrive 200X supporter-only.

## 3.0.92
- Added neutral checkerboard backdrops to Outputs and Community thumbnails, upload previews, detail views, and inspectors so transparent white or black vinyls remain visible in every theme.
- Kept preview rendering lightweight with one cached tiled texture while leaving stored preview images unchanged.

## 3.0.91
- Kept the live-status ticker aligned identically across Create and every Community subtab, and added a saved setting to show or hide it.
- Preserved manual generator overrides, reduced motion, ambient motion, and glass-effects choices across theme changes and app restarts instead of allowing theme selection to overwrite them.
- Made available updates blink the complete version pill between its neutral theme styling and a clear red alert treatment across every theme.

## 3.0.90
- Added the supporter-only Windows 94 theme with authentic square controls, classic four-color depth, recessed work areas, pixel-era typography, and Windows-style interaction states.
- Added dedicated classic treatments for the app shell, navigation, fields, previews, lists, dialogs, focus outlines, scrollbars, and title-bar controls while preserving other themes.
- Made the Reduce nonessential motion, Ambient background motion, and Glass shadows and effects settings start unchecked in Windows 94 without changing other themes' defaults.

## 3.0.89
- Added the public Command Prompt theme for supporters and non-supporters, with a square monochrome console interface and an optional theme-only green text mode.
- Restored clear Handmade and Toolmade classification colors and reliable black text on white selected controls throughout Community.
- Changed the fresh-install UI scale default to 105% while preserving each existing user's saved scale and theme preferences.

## 3.0.88
- Added the supporter-only Overdrive 200X theme with custom military-science-fiction hardware, animated perimeter lighting, micro-LED feedback, and theme-specific transitions.
- Expanded the modular theme system with isolated backdrop, foreground, control, icon, link, scrollbar, and page-transition treatments while preserving every existing theme.
- Refined shared QML controls and interaction states for consistent clipping, rounded surfaces, scrolling, hover feedback, reduced-motion behavior, and responsive layouts.

## 3.0.87
- Fixed FH5 Microsoft Store library scans by detecting direct and compressed C_group data inside opaque WGS save files instead of relying on filenames.
- Removed the 180-vinyl save-library scan ceiling and preserved valid cached vinyls that were not part of a later partial scan.

## 3.0.86
- Colored Handmade labels pastel pink and Toolmade labels baby blue throughout Community browsing, details, filters, and uploads.
- Preserved clear selected-filter styling and tuned the classification colors for readable contrast across all themes.

## 3.0.85
- Made Community artwork-grid scrolling as responsive as the Help tab for mouse wheels and touchpads.
- Made selected Community upload classification and audience choices clearly visible across every standard and supporter theme.

## 3.0.84
- Split Community upload classification and audience into independent choices, allowing one selection from each group.
- Cleared stale descriptions, tags, and confirmation state when preparing a different JSON while preserving metadata during revisions.

## 3.0.83
- Fixed release updates incorrectly failing after installing the valid native launcher introduced in 3.0.74.
- Updated launcher verification to recognize the current packaged executable used by both bundled and no-Python releases.

## 3.0.82
- Added a Supporters catalog and supporter-only upload audience to Community, while keeping the tab visible with a clear supporter-key offer for everyone.
- Added short-lived signed Community entitlements so supporter keys and activation receipts remain isolated from the Community service.
- Added owner controls for resetting a key's Community-account binding and immediate access removal when local supporter status becomes inactive.
- Synchronized the Community upload-version floor against the official repository VERSION, including scheduled checks and safe refreshes prompted by newer clients without trusting uploader-provided versions.

## 3.0.81
- Added mandatory Handmade or Toolmade classification for new Community uploads, with dedicated browse filters and classification-aware search.
- Added classification labels to artwork tiles and details while preserving Browse as the complete catalog view.
- Added tag editing for creators under Profile > My uploads while keeping classifications fixed after publication.
- Added client-version reporting so outdated KFPS builds can be blocked from submitting Community uploads.

## 3.0.80
- Fixed KFPS primitive ellipse previews so generated and Community JSON artwork renders at the intended size instead of as separated half-size shapes.
- Kept rectangle primitives and Forza type-code shape previews unchanged, with focused regression coverage for both rendering paths.

## 3.0.79
- Fixed Community uploads for very wide or tall vinyls by centering generated thumbnails on transparent square canvases that meet the server's preview limits.

## 3.0.78
- Added the Community Library for browsing, searching, sorting, inspecting, favoriting, following, uploading, and downloading shared vinyl JSONs directly in KFPS.
- Added GitHub Device Flow sign-in, endpoint-isolated Windows-protected sessions, permanent double-confirmed Community usernames, and restored server-side profiles across fresh KFPS installations.
- Added a tiled local upload browser and manual JSON picker with local preview rendering, schema/game detection, FD6 background conversion, server-side sanitization, duplicate checks, and immediate publication after validation.
- Required an account for both uploads and downloads, verified downloaded JSONs and checksums before saving them to the local Library, and added private reports plus post-publication moderation support.
- Added full-size artwork inspection, creator profiles, compatibility warnings, revision publishing, and clear use-at-your-own-risk guidance without claiming that Community content meets current game enforcement rules.
- Updated the bundled Pillow, pip, and setuptools runtime components to security-audited patched versions.

## 3.0.77
- Restored the previous production Galatea Genesis generator after V5 reduced visual fidelity on real artwork.

## 3.0.76
- Upgraded Galatea Genesis to V5 with qualified color-foundation and layer-order fidelity refinements, while retaining the V4-compatible workflow and exact fallback when a refinement is not beneficial.
- Restored an Open Output Folder shortcut for the shared generated, editor, game-export, and library folders.
- Kept Open Output Folder and Online Export from Game pinned on-screen at compact window sizes, with scrollable setup controls and clipping regression coverage.

## 3.0.75
- Changed the base theme's bottom-left sidebar note to "Consider supporting the project" while preserving supporter thank-you signatures and the Credits button.
- Replaced the rotating lights around the no-key supporter notice with fixed, slow-blinking lights that remain still in reduced-motion and screenshot modes.

## 3.0.74
- Made the advanced no-Python release launch through a validated system-installed 64-bit Python 3.12 when no packaged runtime is present.
- Kept bundled Python as the first choice, added the `KFPS_PYTHON` custom-path override, and rejected wrong-version or dependency-incomplete runtimes with clear recovery instructions.
- Activated the full-window wrong-download guard before normal app startup, including for source archives where a Python folder was added manually.
- Added repeatable launcher and release-layout regression tests covering bundled, system, custom, missing-dependency, source-blocked, and emergency-bypass paths.

## 3.0.73
- Added plain-language hover help to every interactive native app control and custom click target.
- Reworked all 22 Help topics for first-time users, including complete FH6 template setup and clear online/offline workflow guidance.
- Simplified unclear action labels across Create, Outputs, Editor, Reports, Settings, and Update.
- Kept the supporter badge, version pill, and announcement banner aligned consistently across tabs and fixed wrapped Update notes.

## 3.0.72
- Hardened generation saving so every completed V2 checkpoint writes a verified, atomic final JSON and matching preview image.
- Kept checkpoint finalization running if the app window closes or Genesis exits unexpectedly, preserving every usable completed checkpoint.
- Updated live previews every 100 shapes, including reliable same-file refreshes in the Create and Generate pages.
- Changed Force Stop to end the active Genesis search first and safely finalize completed checkpoints before abandoning the run.

## 3.0.71
- Prefilled manual generator override fields with the selected preset's normal values and added a clear label above every field.
- Kept displayed override defaults synchronized with automatic and manual preset changes while retaining seed 0 as normal randomized behavior.
- Restored generated vinyl previews to each run's previews folder, including migration from existing thumbnail-cache previews when available.

## 3.0.70
- Added automatic FH6 locator-profile updates through a validated shared RTTI.dat registry, while retaining cached, packaged, built-in, and slower fallback paths.
- Added the distributable six-step calibrator workflow for trusted maintainers to publish new game-build profiles through their own authenticated GitHub accounts.
- Added strict six-scan, privacy, bounds, cache, and live-memory checks so invalid or unavailable profile updates are ignored without blocking live import or export.

## 3.0.69
- Upgraded the bundled Galatea Genesis generator to V3 while retaining its existing command, JSON, checkpoint, preview, and resume compatibility.
- Added final-visible color reoptimization so overlapping shapes preserve more local contrast, shading, and fine detail.
- Improved verified quality and generation speed at normal 1,000-2,000 shape workloads, with conservative full-corpus shape-count savings.

## 3.0.68
- Replaced the bundled Galatea Genesis generator with the fully compatible Genesis V2 engine.
- Improved detail and edge retention at normal 1,000-2,000 shape workloads while reaching comparable quality with fewer shapes.
- Added export-quantized scoring, multiscale residual search, adaptive source handling, and safer transparent-edge behavior without changing the KFPS generation workflow.

## 3.0.67
- Improved supporter access recovery after registration changes.
- Restored supporter access now returns automatically on the next connected launch.

## 3.0.66
- Improved supporter access reliability across restarts and temporary service interruptions.
- Hardened supporter checks against malformed or unavailable service responses.
- Added owner-side maintenance tools for resolving registration issues.

## 3.0.65
- Added automatic one-device supporter access while keeping public KFPS features available during service problems.
- Added secure local supporter access for reliable offline use.
- Added device-transfer recovery, clearer in-app guidance, and broader Windows compatibility coverage.
- Added automated Ko-fi purchase synchronization to the separate local supporter-management tool.

## 3.0.64
- Added startup output indexing with a short loading splash so large JSON libraries are cached before the Outputs page opens.
- Moved missing JSON thumbnail rendering into a separate worker process and merged newly rendered previews into the open Outputs grid.
- Prioritized thumbnail warming for the currently selected output source, including Library, and added visible thumbnail warm status text.

## 3.0.63
- Queued existing JSON thumbnail URLs one at a time too, preventing generated, exported, and library source switches from loading every cached thumbnail at once.
- Reworked the Update tab into a wide side-by-side layout with update controls beside patch notes.

## 3.0.62
- Deferred missing JSON thumbnail rendering into a throttled background queue so large output folders stay responsive at startup.
- Moved patch notes from Settings into the Update tab, keeping Settings focused on local folders and maintenance shortcuts.

## 3.0.61
- Moved generator seed controls behind Manual generator overrides so normal runs keep the default seed behavior.
- Added hover help for generation options, including guidance that KFPS chooses most options automatically and that 2x Mode is the normal-user option for slower, deeper matching.

## 3.0.60
- Extended the centered supporter badge, version pill, and live status banner alignment from Create/Generate to the other app tabs.
- Reserved the right-side page title area so header banners and pills stay clear across wider tab layouts.

## 3.0.59
- Added an in-app Credits page from the sidebar footer with detailed community, ForzaLiveryStudio, upstream project, and license acknowledgements.
- Reduced the live scrolling status banner by 5 px on each side to tighten its header alignment.

## 3.0.58
- Added background FD6 JSON detection for manual imports.
- Converted FD6 ellipse and rectangle shape JSONs into KFPS type-code JSONs without modifying the original file.
- Manual FD6 imports now appear in Exported with KFPS metadata and shape counts.

## 3.0.57
- Improved Fabric editor responsiveness for large vinyl projects by moving pan, zoom, and transform previews onto the GPU hybrid path sooner.
- Kept layer visibility and selection state intact during GPU preview, then restored the normal Fabric render after interaction settles.
- Prewarmed large-project GPU preview meshes after import/restore to reduce first-interaction stalls.

## 3.0.56
- Centered the supporter badge, version pill, and live status banner over the main Create/Generate panels.
- Made the live status banner scroll continuously with a tighter repeat gap.
- Added a Browse outputs search field that filters vinyls by name within the selected output source.

## 3.0.55
- Improved Fabric editor rendering for transparent Community Vinyls 1, 2, and 3.
- Made selected-shape outlines thinner and steadier across zoom levels.
- Added an experimental GPU preview path for large editor projects to make pan, zoom, and selected-layer movement smoother.

## 3.0.54
- Restored FM8 as a save-library target now that offline imports use the separate FM8 local-save writer.
- Fixed FM8 offline save-library decoding for grouped vinyls so group transforms keep their intended positions.
- FM8 save-library rows now use local header names and show shape counts.

## 3.0.53
- Added a live scrolling status banner backed by a remote announcement feed.
- The banner can be clicked to pause or resume scrolling.

## 3.0.52
- Reworked the Outputs browser into a JSON-first thumbnail grid.
- Generated outputs now stay grouped by generation run, newest first, with checkpoints ordered from low to high layer count.
- Added FH5 offline save-library scanning and a first-scan warning for large vinyl libraries.

## 3.0.51
- Kept FH6 offline save-folder import visible while temporarily hiding FM8 from the game target dropdown.
- Prepared the offline save-library path for FH5 scanner work.

## 3.0.50
- Improved native window restore behavior and text sharpness.

## 3.0.49
- Improved offline FH6 imports for generated JSONs and transparent save thumbnails.

## 3.0.48
- Added supporter-gated offline FH6 save-folder library scanning and one-button offline JSON import.
- Offline imports create a fresh FH6 LayerGroup folder with a transparent thumbnail.
- Clarified online probe import/export labels and kept offline import greyed out for FH5/FM8 until tested.

## 3.0.47
- Added another Forza Motorsport process name for detection.

## 3.0.46
- Improved update tab clarity.

## 3.0.45
- Improved update page and update relaunch behavior.

## 3.0.44
- General preview and editor compatibility fixes.

## 3.0.43
- General UI cleanup.

## 3.0.42
- Restored the Tools tab with source preparation shortcuts.

## 3.0.41
- General bug fixes and settings stability improvements.

## 3.0.40
- General bug fixes and stability improvements.

## 3.0.39
- General bug fixes and import/export stability improvements.

## 3.0.38
- General bug fixes and importer/exporter compatibility updates.

## 3.0.37
- General bug fixes and UI polish.

## 3.0.36
- General bug fixes and UI polish.

## 3.0.35
- General bug fixes and UI polish.

## 3.0.34
- General bug fixes and UI polish.

## 3.0.33
- Improved Create preview refresh and live generation log behavior.
- Cleaned stale app files and documentation references.

## 3.0.32
- Removed stale development docs and unused theme references.

## 3.0.31
- Improved native theme handling and UI polish.
- Improved output selection and scrolling behavior.

## 3.0.30
- General bug fixes and UI polish.

## 3.0.29
- Reworked the native QML app around a creator-first, no-scroll workflow layout.
- Added the new Create page and consolidated output browsing into the Outputs workflow.
- Kept legacy navigation routes working for existing shortcuts and update flows.

## 3.0.28
- Fixed the editor eyedropper so source overlays placed above vinyl layers are sampled before the layers beneath them.

## 3.0.27
- Changed the shipped KFPS executable into a small launcher for the loose QML app files.
- Hardened updater replacement with SHA256 verification so old and new `KFPS.exe` files cannot be confused.
- Kept the native launcher repair payload inside the app folder for future updater self-repair.
- Removed the in-app bundle check panel from Settings.
- Removed the obsolete PyInstaller single-file packaging path.

## 3.0.26
- Reworked the native Help tab into a searchable guide with categories, step-by-step workflows, warnings, related topics, and a support checklist.
- Added a dedicated FH6 3000 plain white circle template guide for importing.
- Expanded troubleshooting for release-vs-source downloads, expected folder layout, bundled Python, dependencies, and update/runtime issues.
- Increased Help tab text size and panel contrast for better readability.

## 3.0.25
- Added an updater safety guard so the updater refuses to run outside a real KFPS app folder.

## 3.0.24
- Fixed updater bootstrap quoting so manually downloaded GitHub raw updater batches can hand off to a CRLF-normalized updater.

## 3.0.23
- Fixed updater bootstrap so GitHub raw batch files are normalized to Windows CRLF before execution.

## 3.0.22
- Hardened updater verification so every Git-tracked program file is hash-checked and repaired after update copy.
- Kept generated/runtime/user data preserved while verifying the native KFPS executable one folder above the app root.
- Changed the native update button to fetch a fresh updater script before launching updates.
- Fixed updater batch formatting for more reliable Windows command processing.

## 3.0.21
- Fixed updater self-replacement by running updates from a temporary handoff copy before mirroring program files.

## 3.0.20
- Hardened the updater to mirror program files from GitHub, preserve generated/runtime data, verify critical copied files, verify the native launcher hash, and fail loudly if retired app files remain.

## 3.0.19
- Fixed bundled QML helper bridges resolving backend scripts from PyInstaller temp folders during generation and import/export.

## 3.0.18
- Fixed native updater marker repair so an already-current root KFPS executable does not trigger an unnecessary binary payload download.

## 3.0.17
- Changed the in-app updater to launch the GitHub batch updater directly and close KFPS.
- Removed the in-app updater's immediate auto-relaunch path to avoid transient PyInstaller `_MEI` Python DLL load failures after updates.

## 3.0.16
- Restored multi-image generation queue support in the native Generate tab.
- Restored double-click custom target layer entry with automatic checkpoint suggestions.
- Fixed JSON browser previews so generated checkpoints use the selected checkpoint preview while editor exports use the editor-specific preview path.

## 3.0.15
- Fixed updater binary checks so normal updates do not redownload the QML executable when it is already installed.
- Existing installs with a leftover WPF root executable still repair automatically by reusing the 3.0.14 binary asset.

## 3.0.14
- Fixed Git-checkout/native test installs so updating also installs the QML root executable, not only the app files.
- Kept WPF-to-QML release migration behavior unchanged.

## 3.0.13
- Migrated the shipped app shell from the native WPF prototype to the QML KFPS desktop app.
- Hardened the updater so existing WPF installs can migrate cleanly in one update.
- Removed retired WPF app files from the repo layout and release package.
- Split executable updates into a binary-only updater asset while keeping full bundled releases for fresh installs.

## 3.0.12
- Cleaned the native WPF theme bundle down to Night Blossom and Blackout.
- Fixed clipped native text fields in Help, Reports, Settings, and custom layer prompts.
- Removed extra inner borders from the Help search and report title fields.
- Ships the KFPS logo JSON in every JSON browser source and refreshes those copies on app launch.

## 3.0.11
- Reworked the native Night Blossom shell with the dedicated animated blossom backdrop.
- Added dashboard card hover motion and denser ambient petals.
- Fixed the JSON tab layer-count field so the value is not clipped.

## 3.0.10
- Fixed the native FM8 export option so it maps to the backend Forza Motorsport profile.

## 3.0.9
- Changed the dashboard bottom panel into a changelog view while keeping runtime logs on other tabs.
- Fixed the top version text position so status updates no longer move it around.
- Adjusted the dashboard changelog textbox spacing so text is not clipped at the top or bottom.

## 3.0.8
- Fixed generated final JSONs carrying an extra background/canvas layer, so checkpoint layer counts now match the selected target.
- Added the KFPS logo JSON to the shipped exported JSON folder.

## 3.0.7
- Set Night Blossom as the only exposed native theme and default theme.
- Fixed native WPF theme resource updates so frozen brushes and gradients do not trigger UI warnings.
- Kept the native app as a single-file bundle without loose WPF runtime DLLs.

## 3.0.6
- Added the first native WPF resource dictionary for Sakura Glass theme materials.
- Added reusable procedural texture resources and a subtle Sakura texture overlay.
- Added resource-backed animated button hover/press visuals for future texture and animation work.

## 3.0.5
- Restored the FH6 1000-layer group/table locator support script that was unintentionally left out of the native 3.x tree.

## 3.0.4
- Limited the native theme dropdown to Sakura Glass while keeping the other theme definitions available in code.
- Moved update controls into a dedicated Update tab with current/latest version display.
- Update availability now changes header text color and blinks the Update tab button instead of using a colored header pill.

## 3.0.3
- Fixed the Generate preview panel so starting a new run immediately takes over from older JSON/export previews.
- Live generation preview polling now refreshes when the generator reports preview progress.

## 3.0.2
- Switched the native version indicator to GitHub's contents API so checks do not get stale raw-cache results.

## 3.0.1
- Added a centered native version indicator that checks GitHub main every minute.
- The version indicator turns red and blinks when a newer version is available.

## 3.0.0
- Replaced the old PySide launcher/app shell with the native KFPS desktop app.
- Added native self-update handoff so KFPS closes before replacing the root executable.
- Cleaned the packaged app layout and removed retired 2.x UI files from the shipped tree.
- Kept generator, editor, importer, exporter, and bundled backend tools wired through the native interface.

## 2.0.64
- Updated the FH6 fast locator profile from the latest calibration pass.
- Fixed calibrated locator fallback so stale game-build profiles no longer block normal fallback scanning.

## 2.0.62
- Added a dedicated Fabric editor Text tab for generating editable vinyl text from real Forza font shapes.
- Moved text generation out of Guides and kept it focused on the supported in-game Forza fonts for now.

## 2.0.61
- Adjusted Fabric editor transform handles so they sit farther from small shapes and rotate with the selected shape.
- Improved editor rendering for large vector shapes and expanded gradient-preview detection to more gradient/shadow shape types.

## 2.0.60
- The Fabric editor now opens with the system default browser instead of preferring Microsoft Edge when Edge is installed.

## 2.0.59
- Fixed updater path handling for Windows usernames and folders with apostrophes.

## 2.0.58
- bongocat

## 2.0.57
- Added a Settings option for app UI scale to help users with unusual Windows display scaling.
- The scale setting is saved locally and applies after restarting KFPS.

## 2.0.56
- Added experimental Forza Motorsport export detection.
- FM exports now convert Motorsport shape resources into FH6-compatible JSONs for editor preview and FH6 import.
- Kept FH5 and FH6 import/export behavior separate from the FM conversion path.

## 2.0.55
- Reworked the Fabric editor layout into a cleaner Krita-style workspace with a dominant canvas and one larger right-side dock.
- Added an interactive editor tour that switches tools/tabs and explains the main workflow from import through export.
- Made the editor launch in a dedicated fullscreen/maximized browser app window when Edge or Chrome is available.

## 2.0.54
- Added a pixel-art auto-fill tool to the Fabric editor that detects the source pixel grid and builds square vinyl rectangles from it.
- Pixel-art conversion now keeps exact visible source colors, skips transparent cells, and merges only identical-color blocks horizontally or vertically.
- Removed the earlier pixel-art resolution presets in favor of source-faithful grid detection.

## 2.0.53
- Added generator seed controls with randomize, fixed, increment, and decrement modes.
- Fixed source-aware preset selection not refreshing after choosing a different image.
- Fixed the import tab sometimes showing a newer finalized JSON while still importing a previously selected JSON.

## 2.0.52
- Tuned the Galatea Genesis shaded character preset for cleaner fine detail on detailed anime/digital-art sources.
- Raised the shaded character working resolution after harness testing on multiple character images.
- Kept the generator executable unchanged; this update only adjusts the shipped preset/version metadata.

## 2.0.51
- Updated Galatea Genesis with layer-count-aware late mutation scaling.
- Tuned shaded character generation for faster high-layer detail runs.
- Kept flat/livery generation on the fuller search profile for better solid color adhesion.
- Updated bundled generator preset descriptions for Galatea Genesis.

## 2.0.50
- Replaced the bundled V7 generator with Kloudy's Galatea Genesis.
- Updated generation, release packaging, and updater process handling for the new generator executable name.

## 2.0.49
- Added a Fabric editor theme adjuster that can save custom file-backed editor themes.
- Improved multi-shape/group flipping so selections flip as one object instead of flipping each layer independently.
- Improved duplicated selection precision to avoid rounded scale drift.

## 2.0.48
- Added an Open Folder shortcut to the Fabric editor project browser for bulk project-file imports.
- Fabric editor project saves now preserve source overlay image data and exact overlay placement when an overlay was used.

## 2.0.47
- Improved Fabric editor shape selection accuracy for small edge-cleanup details.
- Reduced Fabric editor canvas lag while panning, zooming, and editing high-layer vinyls.

## 2.0.46
- Improved Fabric editor JSON export confirmation and internal project save/load handling.

## 2.0.45
- Added the Arc Reactor Red app theme with matte red panels and metallic gold controls.

## 2.0.44
- Added visible FH6 shape word labels under each Fabric editor shape-library tile for easier shape-code debugging.

## 2.0.43
- Improved Fabric editor grid snap feedback so the highlighted snap edge matches the actual snapped edge or corner.

## 2.0.42
- Fixed finalized checkpoint preview PNGs so every requested Finalize at Layers checkpoint gets a saved preview.

## 2.0.41
- Fixed the Generate tab preview being replaced by an unrelated Import JSON preview after generation finishes.
- Fixed collapsed Fabric editor groups expanding unexpectedly after undo/redo or editor state rebuilds.

## 2.0.40
- Made Fabric editor theme selection persist across editor restarts.
- Added app-folder temp recovery for unsaved Fabric editor work after an unexpected editor/server shutdown.

## 2.0.39
- Improved Fabric editor grid performance while panning and zooming the canvas.

## 2.0.38
- Fixed Dashboard shortcut buttons for Generate, Open Editor, and Import.

## 2.0.37
- Fixed Fabric editor flip actions becoming unreliable after larger multi-layer selections.
- Reduced redundant editor redraws while moving, snapping, rotating, and updating selection outlines.

## 2.0.36
- Improved JSON organization so generated, handmade, and editor/exported JSONs are browsed from separate import sources.
- Copied successful game exports into the editor JSON folder so they can be selected from the Import JSON browser.
- Fixed editor JSON exports not immediately appearing in the editor browser after saving.
- Improved browser layer counts for editor/exported JSONs.

## 2.0.33
- Restored the stable 2.0.27 editor baseline while keeping the current generator preset updates.
- Kept the updated raw FH6 import/export locator backend without experimental editor shape-resource caching.
- Removed the WIP seed/resource editor path from the shipped build.

## 2.0.27

- Changed Fabric editor corner dragging so normal corner drag scales shapes globally by default.
- Changed Fabric editor Shift+corner drag to skew shapes instead of scaling them.
- Reworked single-shape selection visuals so unselected shapes stay flat and selected shapes use an internal clipped rim instead of an outside halo.
- Reduced high-zoom manipulation UI clutter while keeping large invisible hit areas for easier grabbing.

## 2.0.26

- Added Ctrl-click layer-list multi-select in the Fabric editor so individual non-contiguous layers can be selected together.
- Fixed multi-selected layers moving unpredictably by normalizing Fabric selections before rebuilding them.
- Fixed drifting or stale editor hit boxes by syncing Fabric canvas geometry after layout changes, imports, shape creation, duplication, replacement, and transforms.
- Improved selected-shape highlighting so it uses a boundary-only outer edge outline without internal mesh geometry or flashing filled interiors.

## 2.0.25

- Improved Fabric editor selected-shape outlines so zoomed-in borders sit outside the vinyl shape instead of covering the shape edge.

## 2.0.24

- Fixed Fabric editor layer-list Shift-click range selection after scrolling or pointer-drag handling.
- Improved layer-list selection anchoring so contiguous ranges remain selected reliably.

## 2.0.23

- Improved Fabric editor responsiveness and selection behavior for dense vinyls.
- Added source-overlay move controls so reference images can be adjusted without grabbing vinyl layers.
- Improved guide handling so guide changes participate more reliably in undo/redo.

## 2.0.22

- Improved Fabric editor transform handles with more usable Figma-style corner, side, and rotate controls.
- Improved Fabric editor drag and pan performance by removing expensive selected-shape shadows and avoiding inactive snap overlay work.
- Added layered SVG overlay controls for flipping through reference, guide, and color layers.
- Removed internal development notes from the public package.

## 2.0.21

- Fixed shared JSON preview transforms for exported vinyls with negative scale and skew.
- Improved grouped export flattening so unresolved child groups are not exported as blank drawable shapes.

## 2.0.20

- Relaxed grouped vinyl export validation to reduce false refusals and improved parent negative-scale handling during grouped export flattening.

## 2.0.19

- Improved Fabric editor mask handling, layer editing, shortcuts, and small-shape transform controls.

## 2.0.18

- Improved diagnostic log privacy for import/export troubleshooting.

## 2.0.17

- Improved grouped and nested FH6 export flattening so parent group scale, rotation, skew, and negative scale are applied to child layers instead of only parent position.
- Improved fast export validation so current game exports can use the fast locator report without requiring the old fallback probe report.

## 2.0.16

- Added a basic FH5/FH6 target switch for import/export testing.
- Added a small FH5 compatibility notice in the importer and exporter.
- Improved shared JSON preview handling for generated, handmade, editor, and exported JSONs.
- Improved Fabric editor JSON browser and editor startup behavior.

## 2.0.10

- Fixed the native Windows launcher opening the launcher window behind other windows.
- Verified launcher setup buttons still run the Python setup and dependency setup batch files correctly.

## 2.0.9

- Rebuilt the Windows launcher as a smaller native launcher.
- Improved updater handling when the launcher executable is still running or locked.
- Added release checks to prevent packaging the old launcher format again.

## 2.0.8

- Fixed Fabric editor transform behavior for mirrored shapes, side resizing, corner skewing, and light-theme selection visibility.
- Improved editor JSON round-trip handling for negative scale values.

## 2.0.7

- Improved FH6 import/export memory locating from grouped, ungrouped, and nested-group dump analysis.
- Unified the app importer around one JSON import flow for generated finals, editor exports, hand-edited JSONs, and game exports.
- Made the Import JSON page fit the default app window without an outer page scroll; only the checkpoint list scrolls.
- Added a compact read-only FH6 research dumper for collecting locator diagnostics.

## 2.0.2

- Fixed Fabric editor live overlay color adoption for newly added, moved, nudged, and manually edited shapes.

## 2.0.1

- Fixed Fabric editor primitive import/export mapping so FH6 JSONs keep normal primitive shapes instead of resolving some codes to the wrong border-style resources.

## 2.0.0

- Reworked the main app shell into a wider workflow layout with a left-side navigation rail and dashboard.
- Added a local-only Bug Reports page that builds redaction-friendly reports for preview, copy, or local save without automatic upload.
- Added Eurocorp, Elite, CryNet, UNATCO, New Eden, Red Phosphorous, Blackout Violet, Blue Terminal 90s, and Matrix Green themes.
- Added BIOS-style Blue Terminal visuals, Matrix Green animated falling-code visuals, and terminal-safe monospace sizing.
- Added an optional Blue Terminal 90s dial-up sound loop while generation is running.
- Moved generator Pro Settings for manual resolution/random/mutated sample overrides into Settings while keeping layer count and finalize checkpoints in the Generate page.

## 1.10.80

- Corrected Fabric editor primitive names against the actual bundled primitive thumbnails instead of the old FH5-derived order.

## 1.10.79

- Restored verified primitive display names in the Fabric editor, so basic shapes such as Square and Circle are named normally again.

## 1.10.78

- Fixed Fabric editor full-library shape placement so chosen shapes keep their exact family/resource slot instead of reverse-mapping colliding FH6 words back to primitives.
- Fabric editor exports now preserve `resource_family`, `resource_index`, and `shape_name` metadata for reliable editor round-trips.

## 1.10.77

- Changed Fabric editor non-font shape labels to verified FH6 family/slot/word labels instead of guessed FH5-derived names.
- Font pages still show FH6 font glyph labels from the dumped font registry.

## 1.10.76

- Updated the Fabric editor color controls with an 8-slot saved-color picker, shape/source eyedropper toggle, and protected undo floor for loaded designs.
- Fixed Fabric editor shape-library slot mapping so FH6 shape words follow the calibrated slot order instead of one-by-one FH5-style increments.
- Filled missing FH6 font labels from the dumped font registry, including lower-case A slots.

## 1.10.75

- Fixed late-generation stalls where the generator kept retrying after the detail gate was mostly satisfied while the visible layer timer still looked fast.
- Generator logs now show accepted-layer wall time and retry count, making slow late layers visible instead of hidden.
- Presets now use bounded no-improvement retry counts and less aggressive late weak-shape gating.
- Added a permanent app-folder verification check to the bundled generator executable.

## 1.10.74

- Updated the V7 presets from prototype quality testing.
- Flat Colors now uses stronger edge-detail sampling with guarded rectangle use.
- Shaded Character Art now uses stricter late weak-shape gating and finer late-detail sampling.
- Smooth Gradients now uses a lower sample count with tuned soft-detail weighting for similar quality at better speed.

## 1.10.73

- Updated the GitHub updater to stop stale Kloudy's Painter generator/editor/app subprocesses automatically before syncing.
- The updater now logs which known process IDs it stopped and only fails if Windows refuses to terminate one.

## 1.10.72

- Replaced the Editor tab launcher with the bundled Fabric FH6 editor.
- Added the Fabric editor shape library with searchable shape names, explicit favorite buttons, remembered shape color, viewport-centered shape placement, and live overlay color sampling.
- Removed the editor canvas guide frame from the default view for cleaner manual placement.

## 1.10.68

- Promoted the tested prototype generator to `KloudysGeneratorV7.exe`.
- Updated the shipped presets for V7 raw-first output: sharper shaded-character defaults, lower rectangle pressure on faces/gradients, and legacy Edge Repair disabled by default.
- Updated the app, release packager, and updater cleanup rules to use V7 and retire old V6 generator binaries during updates.
- Added generator V7 notes so future tuning work stays documented instead of living only in test folders.

## 1.10.67

- Fixed FH6 imports reusing stale auto-locate session data after a previous import/save/reopen cycle.
- Normal FH6 imports now force a fresh template scan before every write.
- Added a final live group count/vector safety check inside the importer so stale tables abort before any layer is written.

## 1.10.66

- Hardened FH6 template locating by rejecting stale layer tables whose group vector metadata does not match the active editor template.
- Handmade import now requires a fresh saved/reopened plain white circle template before writing, preventing second-import writes into already-trimmed groups.
- Renamed the bundled V6 generator executable to `KloudysGeneratorV6.exe` and made the updater remove the old filename.
- Converted in-app `?` help buttons to hover tooltips.
- Added generator V6 follow-up notes for future tuning work.

## 1.10.65

- Added the bundled Forza Vinyl Studio editor as an `Editor` tab launcher.
- Shipped the editor as a self-contained Windows runtime so users do not need to install .NET separately.
- Added Forza Vinyl Studio credits and license notices.
- Replaced the old standalone Luma Band Pass tab with the editor launcher.
- Made the footer Ko-fi support button wider and marked it as optional.

## 1.10.64

- Updated the bundled generator to `KloudysGeneratorV6.exe`.
- Reworked the stock presets to `Shaded Character Art`, `Flat Colors`, and `Smooth Gradients`.
- Presets now keep their own resolution/sample settings by default; Pro settings are the only manual override.
- Added adaptive late-layer workload controls to the shipped preset files.

## 1.10.63

- Finalization now preserves the requested layer budget when covered-layer cleanup has no excess layers to remove.
- Flat opaque/luma runs now stabilize large single-color regions to reduce milky color variation in broad fields.

## 1.10.62

- Launcher version and changelog checks now prefer GitHub contents/raw API responses, with raw file URLs as fallback.
- This avoids stale raw-CDN version text immediately after pushes.

## 1.10.61

- Launcher GitHub checks now read from `refs/heads/main` so version and changelog checks avoid stale raw `main` aliases.

## 1.10.60

- GitHub version and changelog checks now use cache-busted raw URLs so the launcher sees fresh `main` updates more reliably.

## 1.10.59

- Launcher changelog now loads update notes from GitHub `main` instead of reading local updater log files.
- The launcher keeps the live action log small at the bottom while the larger upper pane shows these GitHub update notes.
- If GitHub cannot be reached, the launcher falls back to the bundled local `CHANGELOG.md`.

## 1.10.58

- Added a slim Ko-fi support button to the bottom footer of the main app.
- The Ko-fi button opens the support page in the default browser and stays outside all workflow tabs.
- Restored the shipped generator binary to the tracked main version after local engine testing.

## 1.10.57

- Improved transparent fringe cleanup before generation so bad background-removal pixels have less impact on edges and source matching.
- Kept the generator/output workflow compatible with existing presets and finalized JSON browsing.

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

UI = Path(__file__).resolve().parents[1]
QML = UI / "qml"


class QmlRefinementTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (QML / relative).read_text(encoding="utf-8")

    def test_buttons_use_symmetric_center_slots_and_crisp_fixed_size_text(self):
        for name in ("PrimaryButton.qml", "GhostButton.qml"):
            text = self.read(f"components/{name}")
            self.assertIn("reserveSideSlots", text)
            self.assertIn("anchors.horizontalCenter: parent.horizontalCenter", text)
            self.assertIn("property bool crispText: true", text)
            self.assertIn("fontSizeMode: root.crispText ? Text.FixedSize : Text.HorizontalFit", text)
            self.assertIn("renderType: root.crispText ? Text.CurveRendering", text)
            self.assertIn("elide: Text.ElideRight", text)
            self.assertIn("buttonLabel.implicitWidth", text)
            self.assertIn("minimumPixelSize", text)
            self.assertIn("Layout.minimumHeight", text)

    def test_checkable_ghost_buttons_show_selected_state_in_every_theme(self):
        ghost = self.read("components/GhostButton.qml")
        self.assertIn("root.selected ||", ghost)
        self.assertIn("root.checkable && root.checked", ghost)
        self.assertIn("root.checkedState ? Theme.navActiveTop", ghost)
        self.assertIn("root.checkedState ? Theme.navActiveMiddle", ghost)
        self.assertIn("root.checkedState ? Theme.navActiveBottom", ghost)
        self.assertIn("root.checkedState ? Theme.primaryHot", ghost)

    def test_fields_center_content_vertically(self):
        text_field = self.read("components/KfpsTextField.qml")
        text_area = self.read("components/KfpsTextArea.qml")
        combo = self.read("components/KfpsComboBox.qml")
        self.assertIn("verticalAlignment: TextInput.AlignVCenter", text_field)
        self.assertIn("verticalAlignment: Text.AlignVCenter", combo)
        self.assertIn("Layout.minimumHeight", text_field)
        self.assertIn("Layout.minimumHeight", combo)
        self.assertIn("Theme.technicalTypographyEnabled", text_field)
        self.assertIn("Theme.technicalTypographyEnabled", text_area)
        self.assertIn("Font.DemiBold", text_field)
        self.assertIn("Font.DemiBold", text_area)

    def test_responsive_breakpoints_use_logical_units(self):
        theme = self.read("Kfps/Theme/Theme.qml")
        main = self.read("Main.qml")
        create = self.read("pages/CreatePage.qml")
        self.assertIn("function logical", theme)
        self.assertIn("Theme.logical(width)", main)
        self.assertIn("Theme.logical(height)", main)
        self.assertIn("Theme.logical(width)", create)
        self.assertIn("Theme.logical(height)", create)

    def test_short_sidebar_keeps_current_route_visible(self):
        sidebar = self.read("shell/Sidebar.qml")
        self.assertIn("currentIndex: root.pageIndex(appController.currentPage)", sidebar)
        self.assertIn("positionViewAtIndex(currentIndex, ListView.Contain)", sidebar)

    def test_sidebar_support_message_preserves_credits(self):
        sidebar = self.read("shell/Sidebar.qml")
        self.assertIn('"Consider supporting the project"', sidebar)
        self.assertIn('text: "Credits"', sidebar)
        self.assertIn("Theme.supporterSignatureText", sidebar)
        self.assertNotIn("Folders and maintenance are in Settings.", sidebar)

    def test_optional_support_page_remains_available_after_unlock(self):
        main = self.read("Main.qml")
        host = self.read("components/CachedPageHost.qml")
        sidebar = self.read("shell/Sidebar.qml")
        support = self.read("pages/SupportPage.qml")
        controller = (UI / "src" / "kfps_ui" / "app_controller.py").read_text(encoding="utf-8")

        self.assertFalse((QML / "shell" / "SupporterPromoToast.qml").exists())
        self.assertNotIn("SupporterPromoToast", main)
        self.assertNotIn("supporterPromo", main)
        self.assertIn('support: supportLoader', host)
        self.assertIn('source: "../pages/SupportPage.qml"', host)
        self.assertIn('"support": "Support KFPS"', controller)
        self.assertIn('if (page === "support") return "heart"', self.read("shell/HeaderControls.qml"))
        self.assertNotIn('if (!supporterService.unlocked)', sidebar)
        self.assertIn('{ page: "liveries", label: "Garage", icon: "monitor" }', sidebar)
        self.assertNotIn('supporterService.unlocked || demoMode', sidebar)
        self.assertIn('{ page: "support", label: "Support", icon: "heart" }', sidebar)
        self.assertNotIn('supporterService.unlocked && appController.currentPage === "support"', main)
        self.assertNotIn('supporterService.startActivation()', main)
        self.assertIn('value: supporterService.unlocked || themePreviewUnlocked', main)
        self.assertIn('objectName: "SupportPage"', support)
        self.assertNotIn('appController.navigate("create")', support)

    def test_support_page_separates_optional_donations_from_paid_themes(self):
        support = self.read("pages/SupportPage.qml")
        self.assertNotIn('"https://ko-fi.com/s/2d1507698d"', support)
        self.assertIn('"https://ko-fi.com/O7O020EQNQ"', support)
        self.assertIn('onClicked: desktop.openUrl(root.donationUrl)', support)
        self.assertNotIn('root.themeKeyUrl', support)
        for phrase in (
            "Donations are optional",
            "Free local tools",
            "Supporter themes",
            "Windows 94",
            "without PC binding or online activation",
            "including full library transfers",
        ):
            self.assertIn(phrase, support)
        self.assertNotIn("Supporter Community", support)
        self.assertNotIn("unlocking full offline library tools", support)

    def test_outputs_library_and_offline_controls_do_not_require_a_key(self):
        outputs = self.read("pages/JsonPage.qml")
        self.assertIn('model: ["Generated", "Editor exports", "Game exports", "Library"]', outputs)
        self.assertIn('objectName: "OutputCategoryTabs"', outputs)
        self.assertNotIn('objectName: "OutputSource"', outputs)
        self.assertIn('objectName: "OfflineLibraryControls"', outputs)
        self.assertIn('objectName: "ScanOfflineLibrary"', outputs)
        self.assertNotIn("supporterService.unlocked", outputs)
        self.assertIn('cgroupLibraryService.supportsOperation(offlineGame.currentText, "offline_import")', outputs)

    def test_settings_promotes_themes_not_paid_transfers(self):
        settings = self.read("pages/SettingsPage.qml")
        self.assertIn('text: "Supporter themes"', settings)
        self.assertIn("All local tools are free.", settings)
        self.assertIn('text: "Remove Key"', settings)
        self.assertNotIn('Release Device', settings)
        self.assertNotIn('supporterService.repairActivation()', settings)
        self.assertNotIn("One-click FH6 save-library exports", settings)
        self.assertIn('onClicked: desktop.openUrl("https://ko-fi.com/O7O020EQNQ")', settings)
        self.assertNotIn('https://ko-fi.com/s/2d1507698d', settings)

    def test_legacy_dashboard_page_is_retired(self):
        self.assertFalse((QML / "pages" / "DashboardPage.qml").exists())
        controller = (UI / "src" / "kfps_ui" / "app_controller.py").read_text(encoding="utf-8")
        host = self.read("components/CachedPageHost.qml")
        self.assertIn('"dashboard": "create"', controller)
        self.assertIn('source: "../pages/CreatePage.qml"', host)

    def test_native_scaling_has_no_manual_scene_multiplier(self):
        theme = self.read("Kfps/Theme/Theme.qml")
        main = self.read("Main.qml")
        settings = self.read("pages/SettingsPage.qml")
        self.assertIn("return Math.round(value)", theme)
        self.assertIn("return value", theme)
        self.assertNotIn("viewportScale", theme)
        self.assertNotIn("uiScale", theme)
        self.assertNotIn("viewportFitScale", main)
        self.assertNotIn("UI scale", settings)

    def test_outputs_header_exposes_append_only_imgs_backup(self):
        outputs = self.read("pages/JsonPage.qml")
        self.assertIn('text: backupService.running ? "Backing up..." : root.redlineInterface ? "Backup" : "Backup imgs"', outputs)
        self.assertIn("onClicked: backupService.backupImgs()", outputs)
        self.assertIn("Existing backups are never deleted.", outputs)

    def test_outputs_copy_action_also_targets_the_windows_clipboard(self):
        outputs = self.read("pages/JsonPage.qml") + self.read(
            "components/OutputExplorerContextMenus.qml"
        )
        service = (UI / "src" / "kfps_ui" / "json_service.py").read_text(encoding="utf-8")
        self.assertIn("to both KFPS and the Windows clipboard", outputs)
        self.assertIn("def _publish_system_clipboard(self, paths):", service)
        self.assertIn("clipboard.setMimeData(mime)", service)
        self.assertIn("QUrl.fromLocalFile", service)

    def test_liveries_opens_without_wip_gate_but_keeps_install_confirmation(self):
        main = self.read("Main.qml")
        livery = self.read("pages/LiveryPage.qml")

        self.assertNotIn("liveryWipNoticeAcknowledged", main)
        self.assertNotIn("onWipNoticeAccepted", main)
        self.assertNotIn("wipPreviewOverlay", livery)
        self.assertNotIn("wipNoticeAcknowledged", livery)
        self.assertNotIn('text: "WIP"', livery)
        details = self.read("components/LiveryPreviewDetails.qml")
        self.assertIn("onInstallRequested: fullLiveryService.prepareInstallSelectedPackage()", livery)
        self.assertRegex(livery, r"function onInstallConfirmationReady\(\)\s*\{\s*"
                         r"if \(root\.pageActive && fullLiveryService\.installConfirmationCurrent\)\s*"
                         r"installConfirm\.open\(\)")
        self.assertIn("onClicked: root.installRequested()", details)
        self.assertIn('title: "Install this FH6 livery?"', livery)
        self.assertIn("onAccepted: fullLiveryService.installSelectedPackage()", livery)

    def test_livery_experimental_label_does_not_block_the_library(self):
        livery = self.read("pages/LiveryPage.qml")
        self.assertNotIn('objectName: "liveryWipPreviewOverlay"', livery)
        self.assertIn('text: "Experimental"', livery)
        self.assertIn('objectName: "liveryLibraryTabs"', livery)
        self.assertIn('objectName: "liveryCarFilter"', livery)
        self.assertIn('objectName: "liveryAvailabilityFilter"', livery)
        self.assertIn('objectName: "liverySortOrder"', livery)

    def test_outputs_uses_game_adapter_capabilities(self):
        outputs = self.read("pages/JsonPage.qml")
        self.assertIn("model: cgroupLibraryService.gameTargets", outputs)
        self.assertIn('Label { text: "Offline game" }', outputs)
        self.assertIn("cgroupLibraryService.offlineImportLabel(offlineGame.currentText,", outputs)
        self.assertIn('objectName: "OfflineLibraryStore"', outputs)
        self.assertIn('model: ["Microsoft Store / Xbox", "Steam (Test)"]', outputs)
        self.assertIn('cgroupLibraryService.supportsOperation(offlineGame.currentText, "offline_import")', outputs)
        self.assertIn("text: cgroupLibraryService.capabilitySummary", outputs)
        self.assertIn('objectName: "LiveImport"', outputs)
        self.assertIn("transferService.importJson(jsonService.selectedPath", outputs)
        self.assertNotIn("transferService.importJson(offlineGame.currentText", outputs)
        self.assertNotIn("game.currentText", outputs)
        self.assertIn("transferService.exportJson(root.transferLayers)", outputs)
        self.assertNotIn("parseInt(layerCount.text)", outputs)

    def test_frameless_window_uses_native_resize_zones(self):
        main = self.read("Main.qml")
        frame = self.read("shell/WindowResizeFrame.qml")
        title_bar = self.read("shell/AppTitleBar.qml")
        self.assertIn("WindowResizeFrame", main)
        for edge in ("Qt.TopEdge", "Qt.BottomEdge", "Qt.LeftEdge", "Qt.RightEdge"):
            self.assertIn(edge, frame)
        self.assertIn("startSystemResize", frame)
        self.assertIn("startSystemMove", title_bar)

    def test_title_bar_close_icon_uses_theme_independent_geometry(self):
        title_bar = self.read("shell/AppTitleBar.qml")
        self.assertIn('model: ["min", "max", "close"]', title_bar)
        self.assertIn("model: [-45, 45]", title_bar)
        self.assertIn("width: Theme.px(14)", title_bar)
        self.assertIn("height: Theme.px(14)", title_bar)
        self.assertNotIn('text: "×"', title_bar)

    def test_interactables_have_no_artificial_white_top_strip(self):
        files = [
            "components/PrimaryButton.qml",
            "components/GhostButton.qml",
            "components/NavButton.qml",
            "components/KfpsTextField.qml",
            "components/KfpsComboBox.qml",
            "components/GlassPanel.qml",
        ]
        forbidden = ("#aaffffff", "#38ffffff", "#b7ffffff", "#26ffffff", "#2effffff", "#46ffffff")
        for relative in files:
            content = self.read(relative).lower()
            for token in forbidden:
                self.assertNotIn(token, content, f"{relative} still contains top-strip token {token}")

    def test_interactables_expose_runtime_audit_names(self):
        for relative in (
            "components/PrimaryButton.qml",
            "components/GhostButton.qml",
            "components/NavButton.qml",
            "components/KfpsTextField.qml",
            "components/KfpsTextArea.qml",
            "components/KfpsComboBox.qml",
            "components/KfpsCheckBox.qml",
            "components/KfpsSwitch.qml",
            "components/KfpsSlider.qml",
            "components/KfpsLinkText.qml",
        ):
            self.assertIn("objectName:", self.read(relative), relative)

        for relative in (
            "components/HoverCard.qml",
            "components/QuickActionRow.qml",
            "components/RecentJsonRow.qml",
            "shell/AnnouncementTicker.qml",
            "shell/AppTitleBar.qml",
            "pages/HelpPage.qml",
            "pages/SupportPage.qml",
            "pages/JsonPage.qml",
            "pages/CommunityPage.qml",
        ):
            self.assertIn("objectName:", self.read(relative), relative)

    def test_reusable_interactables_expose_hover_help(self):
        for relative in (
            "components/PrimaryButton.qml",
            "components/GhostButton.qml",
            "components/NavButton.qml",
            "components/KfpsTextField.qml",
            "components/KfpsTextArea.qml",
            "components/KfpsComboBox.qml",
            "components/KfpsCheckBox.qml",
            "components/KfpsSwitch.qml",
            "components/KfpsSlider.qml",
            "components/HoverCard.qml",
            "components/QuickActionRow.qml",
            "components/RecentJsonRow.qml",
            "components/KfpsLinkText.qml",
        ):
            content = self.read(relative)
            self.assertIn("toolTipText", content, relative)
            self.assertIn("KfpsToolTip {", content, relative)

        tooltip = self.read("components/KfpsToolTip.qml")
        self.assertIn("maximumTextWidth", tooltip)
        self.assertIn("wrapMode: Text.Wrap", tooltip)
        self.assertIn("color: Theme.surfaceRaised", tooltip)

    def test_link_text_uses_padding_for_a_readable_click_target(self):
        link = self.read("components/KfpsLinkText.qml")
        self.assertIn("topPadding: Theme.px(7)", link)
        self.assertIn("bottomPadding: Theme.px(7)", link)
        self.assertNotIn("implicitHeight:", link)

    def test_every_reusable_control_instance_has_specific_hover_help(self):
        control_pattern = re.compile(
            r"^\s*(PrimaryButton|GhostButton|NavButton|KfpsTextField|KfpsTextArea|"
            r"KfpsComboBox|KfpsCheckBox|KfpsSwitch|KfpsSlider|QuickActionRow|"
            r"RecentJsonRow|KfpsLinkText|WorkflowCard)\s*\{"
        )
        missing: list[str] = []
        for pattern in ("pages/*.qml", "shell/*.qml", "components/*ModelSource.qml"):
            for path in sorted(QML.glob(pattern)):
                lines = path.read_text(encoding="utf-8").splitlines()
                for index, first_line in enumerate(lines):
                    match = control_pattern.match(first_line)
                    if not match:
                        continue
                    depth = 0
                    has_tooltip = "toolTipText" in first_line
                    for line in lines[index:]:
                        if depth == 1 and re.match(r"^\s*toolTipText\s*:", line):
                            has_tooltip = True
                        depth += line.count("{") - line.count("}")
                        if depth <= 0:
                            break
                    if not has_tooltip:
                        missing.append(f"{path.relative_to(QML)}:{index + 1} {match.group(1)}")
        self.assertEqual([], missing, "Controls without specific hover help:\n" + "\n".join(missing))

    def test_custom_click_targets_explain_their_actions(self):
        required = {
            "pages/HelpPage.qml": ("text: categoryButton.summary", "text: topicButton.summary"),
            "pages/JsonPage.qml": (
                "Click to select. Double-click for details. Use Shift or Ctrl for multiple items; right-click for actions.",
                "Select this FM8 creator profile for private offline-library filtering.",
            ),
            "shell/AnnouncementTicker.qml": ("Click to resume", "Click to pause"),
            "shell/AppTitleBar.qml": ("Minimize KFPS.", "Maximize the KFPS window.", "Close KFPS."),
            "pages/SupportPage.qml": (
                "Open the official KFPS donation page on Ko-fi.",
                "Open Settings to add, replace, or remove an existing theme key.",
            ),
            "SourceDownloadBlocker.qml": ("property string toolTipText", "Open the official KFPS latest-release page"),
        }
        for relative, phrases in required.items():
            content = self.read(relative)
            for phrase in phrases:
                self.assertIn(phrase, content, f"{relative} is missing hover help: {phrase}")

    def test_help_is_written_for_a_first_time_user(self):
        payload = json.loads((UI / "help" / "topics.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(payload["version"], 2)
        self.assertEqual(9, len(payload["categories"]))
        self.assertEqual(26, len(payload["topics"]))

        topics = {topic["key"]: topic for topic in payload["topics"]}
        self.assertEqual(len(topics), len(payload["topics"]))
        for key in (
            "first-run", "fh6-template", "import-fh6", "json-browser",
            "community-browse", "community-publish", "full-livery-packages", "support-checklist",
        ):
            self.assertIn(key, topics)

        all_keys = set(topics)
        for topic in topics.values():
            self.assertTrue(topic.get("summary"), topic["key"])
            self.assertTrue(topic.get("steps"), topic["key"])
            self.assertTrue(topic.get("sections"), topic["key"])
            self.assertTrue(set(topic.get("related", [])) <= all_keys, topic["key"])

        template_help = json.dumps(topics["fh6-template"]).lower()
        for phrase in ("fh4", "vinyl group editor", "3000", "white circle", "save", "reopen", "ungroup", "exact count"):
            self.assertIn(phrase, template_help)

        export_help = json.dumps(topics["export-games"]).lower()
        self.assertNotIn("tokens truncated", export_help)
        self.assertIn("fh4 supports online live transfer, local save-library scanning, and offline import", export_help)

        first_run_help = json.dumps(topics["first-run"]).lower()
        self.assertIn("online means", first_run_help)
        self.assertIn("offline means", first_run_help)

    def test_unclear_action_labels_are_retired(self):
        page_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted((QML / "pages").glob("*.qml"))
        )
        for old_label in (
            "Generate Final Vinyl",
            "Graceful Stop",
            "Force Stop",
            "Launch Empty Editor",
            "Online Import Selected JSON",
            "Online Export Current Group",
            "Browse JSON",
            "Copy support checklist",
            "Run updater from GitHub",
            "Import Unlock",
            "Open Ko-fi Unlock",
        ):
            self.assertNotIn(old_label, page_text)

    def test_generate_default_options_do_not_depend_on_scroll_position(self):
        generate = self.read("pages/GeneratePage.qml")
        self.assertIn('text: "Automatic Detail Heatmap"', generate)
        self.assertIn('text: "Luma Prep"', generate)
        self.assertIn('text: "Edge Repair"', generate)
        self.assertIn('text: "2x Mode"', generate)
        self.assertIn("columns: 2", generate)

    def test_file_actions_stay_with_gallery_and_transfers_stay_pinned(self):
        outputs = self.read("pages/JsonPage.qml")
        scroll_end = outputs.index('objectName: "LiveImport"')
        self.assertIn("id: importSetupScroll", outputs[:scroll_end])
        gallery = outputs.index("id: browseOutputsCard")
        for action in ("desktop.openJsonFolders()", "jsonService.browseManual()", "jsonService.refresh()"):
            self.assertIn("onClicked: " + action, outputs[gallery:])
        self.assertIn('objectName: "ImportOfflineLibrary"', outputs[outputs.index("id: importSetupScroll"):scroll_end])
        self.assertIn('objectName: "LiveExport"', outputs[scroll_end:gallery])
        self.assertIn('"Exporting..." : "Export to file"', outputs[scroll_end:gallery])
        self.assertIn('objectName: "ViewGameExport"', outputs[outputs.index("id: importSetupScroll"):scroll_end])
        self.assertIn("onClicked: transferService.exportJson", outputs[scroll_end:])

    def test_outputs_use_explorer_style_selection_and_confirmed_mixed_deletion(self):
        outputs = self.read("pages/JsonPage.qml")
        service = (UI / "src" / "kfps_ui" / "json_service.py").read_text(encoding="utf-8")
        self.assertNotIn("jsonService.selectionMode", outputs)
        self.assertNotIn("jsonService.setSelectionMode", outputs)
        self.assertIn("jsonService.selectExplorerEntry(", outputs)
        self.assertIn("id: outputBackgroundMouse", outputs)
        self.assertIn("z: -1", outputs)
        self.assertIn("required property bool selected", outputs)
        self.assertIn("readonly property bool selectedInExplorer: fileCard.selected", outputs)
        self.assertIn("Qt.ControlModifier", outputs)
        self.assertIn("Qt.ShiftModifier", outputs)
        self.assertIn("jsonService.selectAllExplorerEntries()", outputs)
        self.assertIn("id: deleteSelectedEntriesDialog", outputs)
        self.assertIn("onAccepted: jsonService.deleteSelectedEntries()", outputs)
        self.assertIn("jsonService.copySelection()", outputs)
        self.assertIn("jsonService.cutSelection()", outputs)
        self.assertNotIn("deleteOutputsResultDialog", outputs)
        self.assertNotIn("onDeletionFinished", outputs)
        self.assertIn("def deleteSelectedEntries(self):", service)
        self.assertIn("def _delete_output_entries(self, values):", service)
        self.assertIn("def _operation_selection(self):", service)

    def test_outputs_use_a_source_scoped_file_explorer_without_changing_community_browsing(self):
        page = self.read("pages/JsonPage.qml")
        menus = self.read("components/OutputExplorerContextMenus.qml")
        outputs = page + menus
        community = self.read("pages/CommunityPage.qml")
        combo = self.read("components/KfpsComboBox.qml")
        service = (UI / "src" / "kfps_ui" / "json_service.py").read_text(encoding="utf-8")
        index = (UI / "src" / "kfps_ui" / "json_index.py").read_text(encoding="utf-8")
        self.assertIn("model: jsonService.explorerModel", outputs)
        self.assertIn("required property bool usesMasks", outputs)
        self.assertIn("required property int maskCount", outputs)
        self.assertIn('objectName: "OutputMasksBadge:" + fileCard.displayName', outputs)
        self.assertIn('text: "MASKS"', outputs)
        self.assertIn("model: jsonService.folderModel", outputs)
        self.assertIn('objectName: "OutputFolderJump"', outputs)
        self.assertIn("jsonService.goBack()", outputs)
        self.assertIn("jsonService.goForward()", outputs)
        self.assertIn("jsonService.goUp()", outputs)
        self.assertIn("OutputExplorerContextMenus", page)
        self.assertIn("id: contextMenu", menus)
        self.assertIn("id: deleteSelectedEntriesDialog", outputs)
        self.assertIn("onAccepted: jsonService.deleteSelectedEntries()", outputs)
        self.assertIn('property bool contextIsSource: false', menus)
        self.assertIn('contextIsSource = String(entryKind || "") === "source"', menus)
        for action in ('? "Cut "', '? "Copy "', 'text: "Rename folder"', 'text: "Rename JSON"', '? "Delete "'):
            self.assertIn(action, outputs)
        self.assertIn('text: root.contextIsFolder ? "New folder inside" : "New folder"', menus)
        self.assertIn('visible: root.contextIsFolder && !root.contextIsSource', menus)
        self.assertIn('enabled: jsonService.currentFolder.length > 0', outputs)
        self.assertNotIn("setLibraryFolderVisible", outputs)
        self.assertNotIn("jsonService.sourceIndex === 3", outputs)
        self.assertNotIn("jsonService.sourceIndex === 3", community)
        self.assertIn('model: ["Generated finals", "Editor exports", "Game exports", "Library"]', community)
        self.assertIn("jsonService.pasteIntoFolder(destination)", outputs)
        self.assertIn('objectName: "OutputSort"', outputs)
        self.assertIn('jsonService.setSortMode(modes[currentIndex])', outputs)
        self.assertIn('id: moveFolderMenu', menus)
        self.assertIn('parent: Overlay.overlay', menus)
        self.assertIn('contextMenu.parent.mapFromItem(root, sceneX, sceneY)', menus)
        self.assertIn('moveFolderMenu.parent.mapFromItem(', menus)
        self.assertIn("jsonService.prepareExplorerContextSelection(contextIndex)", page)
        self.assertIn("property int contextSelectionCount: 0", menus)
        self.assertIn("property int contextClipboardCount: 0", menus)
        self.assertIn("enabled: root.contextCanPaste", menus)
        self.assertIn("def prepareExplorerContextSelection(self, index):", service)
        self.assertIn('model: root.moveFolderModel', menus)
        self.assertIn('signal copyRequested()', menus)
        self.assertIn('onCopyRequested: jsonService.copySelection()', page)
        self.assertIn('root.moveRequested(destinationRow.path)', menus)
        self.assertIn('jsonService.moveSelectedJsonsToFolder(destination)', page)
        self.assertIn('def moveSelectedJsonsToFolder(self, value):', service)
        self.assertIn("model: jsonService.fileModel", community)
        self.assertIn("def pasteIntoFolder(self, value):", service)
        self.assertIn("def renameEntry(self, value, requested_name):", service)
        self.assertIn("def deleteEntry(self, value):", service)
        self.assertIn('OUTPUT_FOLDER_MARKER = ".kfps-output-folder"', index)
        self.assertIn("self._is_accessible_managed_folder(path, source)", service)
        self.assertIn("required property int index", combo)
        self.assertIn("required property var model", combo)
        self.assertIn("delegateRoot.model[role]", combo)
        self.assertIn("return root.textAt(delegateRoot.index)", combo)

    def test_shell_lazily_retains_pages_after_their_first_visit(self):
        main = self.read("Main.qml")
        host = self.read("components/CachedPageHost.qml")
        livery = self.read("pages/LiveryPage.qml")
        self.assertIn("CachedPageHost {", main)
        self.assertIn("currentPage: appController.currentPage", main)
        self.assertNotIn('source: "pages/" + ({', main)
        self.assertIn("return selected || loader.item !== null", host)
        self.assertIn('visible: root.currentPage === "outputs"', host)
        self.assertIn('visible: root.currentPage === "liveries"', host)
        self.assertIn('visible: root.currentPage === "community"', host)
        self.assertIn("asynchronous: true", host)
        self.assertIn('property: "pageActive"', host)
        self.assertIn("value: liveriesLoader.visible", host)
        self.assertIn("property bool pageActive: true", livery)
        self.assertIn("active: root.pageActive && !root.showGallery && root.viewerSessionUrl.length > 0", livery)

    def test_create_manual_overrides_are_prefilled_from_the_selected_preset(self):
        create = self.read("pages/CreatePage.qml")
        self.assertIn("function syncManualOverrideDefaults", create)
        self.assertIn("generationService.manualOverrideDefaults", create)
        self.assertIn("root.syncManualOverrideDefaults(true)", create)
        for label in ("Max resolution", "Random samples", "Mutated samples", "Seed"):
            self.assertIn(f'text: "{label}"', create)

    def test_create_and_settings_stack_into_scrollable_cards(self):
        create = self.read("pages/CreatePage.qml")
        settings = self.read("pages/SettingsPage.qml")
        self.assertIn("id: pageScroll", create)
        self.assertIn("height: root.threeColumns ? pageScroll.availableHeight : implicitHeight", create)
        self.assertIn("Layout.fillHeight: root.threeColumns", create)
        self.assertIn("id: pageScroll", settings)
        # Wide settings must not compress cards below their controls' natural height.
        self.assertIn("height: root.wide ? Math.max(pageScroll.availableHeight, implicitHeight) : implicitHeight", settings)
        self.assertIn("contentWidth: availableWidth", settings)
        self.assertIn("ScrollBar.horizontal.policy: ScrollBar.AlwaysOff", settings)
        for content in ("interfaceContent", "foldersContent", "maintenanceContent"):
            self.assertIn(f"Layout.minimumHeight: {content}.implicitHeight + padding * 2", settings)
        self.assertIn("Layout.fillHeight: root.wide", settings)

    def test_generation_previews_reload_overwritten_milestones(self):
        for page in ("pages/CreatePage.qml", "pages/GeneratePage.qml"):
            text = self.read(page)
            self.assertIn("generationService.previewRevision", text)
            self.assertIn("kfpsPreview=", text)

    def test_header_pills_stay_on_create_reference_geometry(self):
        main = self.read("Main.qml")
        self.assertIn("id: createHeaderReference", main)
        self.assertIn("id: createReferenceSource", main)
        self.assertIn("id: createReferencePreview", main)
        self.assertIn("workspace.createHeaderSourceCenterX", main)
        self.assertIn("workspace.createHeaderPreviewCenterX", main)
        self.assertNotIn("x: workspace.pageHeaderAlignmentAvailable", main)

    def test_update_patch_notes_expand_for_wrapped_lines(self):
        update = self.read("pages/UpdatePage.qml")
        self.assertIn("patchNoteContent.implicitHeight", update)
        self.assertIn("visible: details.length > 0", update)
        self.assertIn("Layout.preferredWidth: Math.max(Theme.px(68), implicitWidth)", update)
        self.assertIn("wrapMode: Text.NoWrap", update)
        self.assertIn("wrapMode: Text.WordWrap", update)
        self.assertNotIn("maximumLineCount: 2", update)

    def test_positive_geometry_literals_are_scaled(self):
        offenders: list[str] = []
        geometry = re.compile(
            r"^\s*(?:width|height|implicitWidth|implicitHeight|leftPadding|rightPadding|"
            r"topPadding|bottomPadding|spacing|radius|font\.pixelSize|iconSize)\s*:\s*"
            r"([1-9][0-9]*(?:\.[0-9]+)?)\s*$"
        )
        for folder in (QML / "components", QML / "shell", QML / "pages"):
            for path in sorted(folder.glob("*.qml")):
                for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                    if geometry.match(line):
                        offenders.append(f"{path.relative_to(QML)}:{number}: {line.strip()}")
        self.assertEqual([], offenders, "Unscaled positive geometry literals:\n" + "\n".join(offenders))


if __name__ == "__main__":
    unittest.main()

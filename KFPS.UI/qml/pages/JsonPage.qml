pragma ComponentBehavior: Bound

import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Dialogs 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0
import "../components"

Item {
    id: root
    objectName: "OutputsPage"
    anchors.fill: parent
    clip: true

    readonly property bool redlineInterface: Theme.chromeMetric("redlineInterface", 0) > 0
    property bool wide: Theme.logical(width) >= (redlineInterface ? 800 : 1120)
    property bool compactHeight: Theme.logical(height) < 720
    property bool showTransferSetup: false
    property bool liveTransfer: false
    property bool transferReady: false
    readonly property int transferLayers: /^[0-9]{1,4}$/.test(layerCount.text.trim()) ? Number(layerCount.text.trim()) : 0
    readonly property bool validLayers: transferLayers >= 1 && transferLayers <= 3000
    readonly property bool preflight: liveTransfer && !!transferService.preflightState
    readonly property bool transferBusy: transferService.running || cgroupLibraryService.running
    readonly property bool singleVinyl: jsonService.selectedPath.length > 0 && jsonService.explorerSelectionCount <= 1
    readonly property bool canImportSave: cgroupLibraryService.supportsOperation(offlineGame.currentText, "offline_import")
    readonly property bool readOnlySave: !liveTransfer && !canImportSave
    readonly property string destination: liveTransfer
        ? "Running game (auto-detect)"
        : offlineGame.currentText + (offlineDestination.visible ? " / " + offlineStore.currentText : "")
            + (canImportSave ? " saves" : " / read only")

    function useGameSaves() {
        if (transferService.preflightState) {
            if (transferService.preflightState === "missing") transferService.declineCalibration()
            else transferService.cancelPreflight()
            const fh6 = offlineGame.find("FH6")
            if (fh6 >= 0) offlineGame.currentIndex = fh6
        }
        liveTransfer = false
    }

    function reviewTransfer() {
        showTransferSetup = true
        importSetupScroll.contentItem.contentY = 0
        if (liveTransfer) layerCount.forceActiveFocus()
        else offlineGame.forceActiveFocus()
    }
    function rememberTransfer() {
        if (!transferReady) return
        transferService.rememberOutputDraft({
            layers: layerCount.text, clearExtra: clearUnused.checked,
            game: offlineGame.currentText, store: offlineStore.currentIndex,
            live: liveTransfer, setup: showTransferSetup
        })
    }

    onLiveTransferChanged: {
        importSetupScroll.contentItem.contentY = 0
        rememberTransfer()
    }
    onShowTransferSetupChanged: rememberTransfer()
    property int fm8CreatorConfirmStep: 1
    property string fm8PendingCreator: ""
    property string fm8PendingCreatorDisplay: ""
    property string fm8PendingCreatorDetail: ""
    property string infoCardName: ""
    property string infoCardDetail: ""
    property string infoCardFolder: ""
    property string infoCardPath: ""
    property string infoCardPreview: ""
    property string outputNameDialogMode: ""
    property string outputNameDialogTarget: ""
    property string outputNameDialogParent: ""
    property string artworkContextPath: ""
    property string artworkContextName: ""
    property string artworkContextNavigation: ""
    property var artworkContextState: ({})
    property bool outputStudioStatusVisible: false
    Component.onCompleted: {
        jsonService.setNavigationConsumer("outputs")
        const draft = transferService.outputDraft()
        layerCount.text = draft.layers ?? "3000"
        clearUnused.checked = draft.clearExtra ?? true
        const gameIndex = offlineGame.find(draft.game ?? "")
        if (gameIndex >= 0) offlineGame.currentIndex = gameIndex
        offlineStore.currentIndex = draft.store === 1 ? 1 : 0
        liveTransfer = !!draft.live || !!transferService.preflightState
        showTransferSetup = !!draft.setup || !!transferService.preflightState
        transferReady = true
    }
    onVisibleChanged: {
        if (visible) {
            jsonService.setNavigationConsumer("outputs")
            if (transferReady) files.restoreNavigation()
        }
    }
    readonly property bool headerAlignmentAvailable: root.wide
                                                     && importSetupCard.width > 0
                                                     && browseOutputsCard.width > 0
    readonly property real headerSourceCenterX: importSetupCard.x + importSetupCard.width / 2
    readonly property real headerPreviewCenterX: browseOutputsCard.x + browseOutputsCard.width / 2
    readonly property real headerBannerLeftX: importSetupCard.x
    readonly property real headerBannerRightX: browseOutputsCard.x + browseOutputsCard.width

    function openOutputContextMenu(path, name, isFolder, entryKind, sceneX, sceneY, contextState) {
        outputEditorStatusVisible = false
        if (path && !isFolder && entryKind === "json") {
            artworkContextPath = path
            artworkContextName = name
            artworkContextNavigation = jsonService.navigationKey
            artworkContextState = contextState
            var point = artworkContextMenu.parent.mapFromItem(root, sceneX, sceneY)
            artworkContextMenu.x = Math.max(0, Math.min(point.x, artworkContextMenu.parent.width - artworkContextMenu.width))
            artworkContextMenu.y = Math.max(0, Math.min(point.y, artworkContextMenu.parent.height - artworkContextMenu.height))
            artworkContextMenu.open()
            return
        }
        outputContextMenus.openFor(
                    path, name, isFolder, entryKind, sceneX, sceneY,
                    contextState.selectionCount, contextState.canMove,
                    contextState.clipboardCount, contextState.canPaste)
    }

    function artworkActionReason(action, state) {
        if (state.reason) return state.reason
        if (action === "edit" && editorService.launching) return "The vinyl editor is starting."
        if (action === "place" && editorService.studioLaunching) return "Livery Studio is starting."
        if (action === "export") {
            if (state.exportReason) return state.exportReason
            if (transferService.preflightState) return "Finish or cancel the pending live transfer first."
            if (transferService.running || cgroupLibraryService.running) return "A game transfer is already running."
        }
        return ""
    }

    function studioThemeContext() {
        function color(value) {
            return "rgba(" + Math.round(value.r * 255) + "," + Math.round(value.g * 255)
                    + "," + Math.round(value.b * 255) + "," + value.a.toFixed(4) + ")"
        }
        const variables = {
            "--bg": Theme.backgroundA, "--shell": Theme.backgroundB,
            "--panel": Theme.surface, "--panel2": Theme.surfaceRaised, "--panel3": Theme.fieldSurface,
            "--text": Theme.text, "--muted": Theme.muted, "--soft": Theme.subtle,
            "--line": Theme.border, "--line2": Theme.borderStrong,
            "--accent": Theme.primary, "--accent2": Theme.signalSecondary,
            "--good": Theme.success, "--warn": Theme.warning, "--danger": Theme.danger,
            "--canvas-bg": Theme.previewSurfaceSoft, "--fabric-canvas-bg": Theme.previewSurface,
            "--editor-grid-line": Theme.borderSoft, "--editor-grid-axis": Theme.borderStrong,
            "--editor-guide-line": Theme.signalSecondary, "--editor-guide-selected": Theme.primaryBright,
            "--editor-guide-draft": Theme.primary, "--editor-notch-line": Theme.borderStrong,
            "--editor-notch-muted": Theme.muted, "--editor-notch-active": Theme.primaryBright,
            "--editor-selection-border": Theme.primary, "--editor-shape-outline": Theme.text,
            "--editor-selection-corner": Theme.primaryBright, "--editor-selection-corner-stroke": Theme.surfaceStrong,
            "--editor-skew-corner": Theme.warning, "--shape-tile-bg": Theme.fieldSurface,
            "--dialog-bg": Theme.surfaceStrong, "--dialog-header": Theme.surfaceRaised
        }
        Object.keys(variables).forEach(key => variables[key] = color(variables[key]))
        const fonts = []
        if (Theme.classicMode && Theme.classicFontFamily !== "Microsoft Sans Serif" && Theme.classicFontFamily !== "sans-serif")
            fonts.push({family: Theme.classicFontFamily, asset: "fonts/windows94/W95FA.otf"})
        else if (!Theme.terminalMode && Theme.loadedUiFontFamily.length && Theme.uiFontFile.length)
            fonts.push({family: Theme.loadedUiFontFamily, asset: Theme.uiFontFile})
        return {name: Theme.activeThemeName, variables: variables, fontFamily: Theme.fontFamily, fontAssets: fonts}
    }

    function triggerArtworkAction(action, path, count) {
        if (["edit", "place", "export", "show"].indexOf(action) < 0) return
        var state = jsonService.artworkActionState(path, count)
        if (artworkActionReason(action, state)) return
        artworkContextMenu.close()
        jsonInfoPopup.close()
        outputEditorStatusVisible = action === "edit"
        outputStudioStatusVisible = action === "place"
        if (action === "edit") editorService.launchJson(state.path)
        else if (action === "place") editorService.launchJsonInLiveryStudio(state.path, studioThemeContext())
        else if (action === "show") desktop.revealOutputFile(state.path)
        else if (action === "export") {
            jsonService.selectPath(state.path)
            root.reviewTransfer()
        }
    }

    component ArtworkActionButton: GhostButton {
        required property int index
        required property var actionOwner
        readonly property string actionKey: ["edit", "place", "export", "show"][index]
        objectName: actionOwner.namePrefix + ":" + actionKey
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1
        minimumWidth: 0
        dense: true
        text: ["Edit vinyl", "Place on car", "Send to game", "Show file"][index]
        iconName: ["editor", "transfer", "transfer", "folder"][index]
        readonly property string reason: root.artworkActionReason(actionKey, actionOwner.availability)
        enabled: reason.length === 0
        labelColor: enabled ? Theme.text : Theme.subtle
        toolTipText: reason || ["Edit this vinyl without changing the original file.",
            "Send this vinyl to Livery Studio for placement on a car.",
            "Review the selected vinyl and choose a game save or the running game.",
            "Select this JSON in File Explorer."][index]
        onClicked: root.triggerArtworkAction(actionKey, actionOwner.path, actionOwner.selectionCount)
    }

    component ArtworkActions: ColumnLayout {
        id: actions
        property string path: ""
        property int selectionCount: 0
        property string namePrefix: "OutputAction"
        readonly property real minimumCellWidth: Math.max(editAction.implicitWidth, placeAction.implicitWidth,
                                                         exportAction.implicitWidth, showAction.implicitWidth)
        property int columns: width < minimumCellWidth * 4 + Theme.px(18) ? 2 : 4
        property var availability: {
            jsonService.explorerSelectionRevision
            return jsonService.artworkActionState(path, selectionCount)
        }
        spacing: Theme.px(4)
        GridLayout {
            Layout.fillWidth: true
            columns: actions.columns
            columnSpacing: Theme.px(6)
            rowSpacing: Theme.px(4)
            ArtworkActionButton { id: editAction; index: 0; actionOwner: actions }
            ArtworkActionButton { id: placeAction; index: 1; actionOwner: actions }
            ArtworkActionButton { id: exportAction; index: 2; actionOwner: actions }
            ArtworkActionButton { id: showAction; index: 3; actionOwner: actions }
        }
        Text {
            objectName: actions.namePrefix + "Explanation"
            Layout.fillWidth: true
            Layout.minimumHeight: actions.namePrefix === "OutputAction" ? Theme.px(14) : 0
            text: (actions.selectionCount > 1 ? actions.selectionCount + " items selected. " : "")
                  + (actions.availability.reason || actions.availability.exportReason
                  || (editorService.launching ? "The vinyl editor is starting."
                      : editorService.studioLaunching ? "Livery Studio is starting."
                      : transferService.preflightState ? "Live transfer pending."
                      : transferService.running || cgroupLibraryService.running ? "A game transfer is already running." : ""))
            visible: text.length > 0 || actions.namePrefix === "OutputAction"
            textFormat: Text.PlainText
            color: Theme.muted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.px(10)
            wrapMode: Text.Wrap
        }
    }

    Shortcut {
        sequences: [StandardKey.Find]
        enabled: root.visible && outputSearch.visible && outputSearch.enabled
                 && !jsonInfoPopup.opened && !outputNameDialog.opened && !artworkContextMenu.opened
                 && !outputContextMenus.opened
        onActivated: {
            outputSearch.forceActiveFocus()
            outputSearch.selectAll()
        }
    }

    function openOutputNameDialog(mode, target, parentPath, currentName) {
        root.outputNameDialogMode = mode
        root.outputNameDialogTarget = String(target || "")
        root.outputNameDialogParent = String(parentPath || jsonService.currentFolder)
        jsonService.clearManagementStatus()
        outputNameInput.text = mode === "new-folder" ? "" : String(currentName || "")
        outputNameDialog.open()
        Qt.callLater(function() {
            outputNameInput.forceActiveFocus()
            outputNameInput.selectAll()
        })
    }

    function submitOutputName() {
        var succeeded = false
        if (root.outputNameDialogMode === "new-folder")
            succeeded = jsonService.createFolderIn(root.outputNameDialogParent, outputNameInput.text)
        else
            succeeded = jsonService.renameEntry(root.outputNameDialogTarget, outputNameInput.text)
        if (succeeded)
            outputNameDialog.close()
    }

    Connections {
        target: cgroupLibraryService
        function onFm8CreatorPromptRequested() {
            root.fm8CreatorConfirmStep = 1
            root.fm8PendingCreator = ""
            root.fm8PendingCreatorDisplay = ""
            root.fm8PendingCreatorDetail = ""
            fm8CreatorDialog.open()
        }
    }

    GridLayout {
        anchors.fill: parent
        layoutDirection: root.redlineInterface ? Qt.RightToLeft : Qt.LeftToRight
        columns: root.wide ? 3 : 1
        columnSpacing: Theme.px(12)
        rowSpacing: Theme.px(12)

        GhostButton {
            objectName: "OutputTransferToggle"
            visible: !root.wide
            Layout.alignment: Qt.AlignLeft
            text: root.showTransferSetup ? "Back to vinyls" : "Import / Export"
            iconName: root.showTransferSetup ? "chevron-left" : "transfer"
            dense: true
            toolTipText: root.showTransferSetup ? "Return to the output gallery." : "Open online and offline transfer controls."
            onClicked: { if (root.showTransferSetup) root.showTransferSetup = false; else root.reviewTransfer() }
        }

        HoverCard {
            id: importSetupCard
            visible: root.wide || root.showTransferSetup
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: root.wide ? Theme.px(360) : -1
            Layout.minimumWidth: root.wide ? Theme.px(root.redlineInterface ? 280 : 330) : 0
            Layout.maximumWidth: root.redlineInterface && root.wide ? Theme.px(360) : Number.POSITIVE_INFINITY
            padding: Theme.px(root.compactHeight ? 14 : 16)
            strong: true

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.px(root.compactHeight ? 7 : 9)

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.px(10)

                    Icon {
                        name: "json"
                        iconSize: Theme.px(31)
                        glow: true
                        Layout.alignment: Qt.AlignVCenter
                    }

                    SectionHeading {
                        objectName: "TransferHeading"
                        Layout.fillWidth: true
                        title: root.readOnlySave ? "Saved vinyls"
                               : root.showTransferSetup && root.singleVinyl ? "Send to game" : "Import / Export"
                        subtitle: root.readOnlySave ? "Scan saved vinyls or open a file."
                                  : root.liveTransfer ? "Uses the open vinyl group in the running game." : "Read or add vinyls in your local saves."
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.px(4)
                    enabled: !root.transferBusy || !!transferService.preflightState
                    GhostButton {
                        objectName: "TransferModeSaves"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        dense: true
                        selected: !root.liveTransfer
                        text: "Game saves"
                        toolTipText: "Browse local saves or import a vinyl to a supported save."
                        onClicked: root.useGameSaves()
                    }
                    GhostButton {
                        objectName: "TransferModeLive"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        dense: true
                        selected: root.liveTransfer
                        text: "Live game"
                        toolTipText: "Import or export through the running game's vinyl editor."
                        onClicked: root.liveTransfer = true
                    }
                }

                RowLayout {
                    objectName: "TransferReview"
                    Layout.fillWidth: true
                    spacing: Theme.px(9)
                    Image {
                        visible: !root.readOnlySave && root.singleVinyl && source.toString().length > 0
                        Layout.preferredWidth: Theme.px(root.showTransferSetup && !root.compactHeight ? 94 : 44)
                        Layout.preferredHeight: Layout.preferredWidth
                        source: jsonService.previewUrl
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Theme.px(2)
                        Text {
                            Layout.fillWidth: true
                            objectName: "TransferVinyl"
                            visible: !root.readOnlySave
                            text: root.singleVinyl ? jsonService.selectedName : "Select one vinyl to import"
                            HoverHandler { id: transferPathHover }
                            KfpsToolTip {
                                visible: root.singleVinyl && transferPathHover.hovered
                                text: jsonService.selectedPath
                            }
                            maximumLineCount: 2
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.px(14)
                            font.weight: Font.DemiBold
                            color: Theme.text
                            elide: Text.ElideMiddle
                        }
                        Text {
                            Layout.fillWidth: true
                            objectName: "TransferDestination"
                            text: root.liveTransfer && root.singleVinyl && Number(jsonService.selectedLayers) > 0
                                  ? jsonService.selectedLayers + (jsonService.selectedLayers === "1" ? " layer" : " layers") + " in file / " + root.destination
                                  : root.destination
                            textFormat: Text.PlainText
                            color: Theme.primaryBright
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.px(12)
                            wrapMode: Text.Wrap
                        }
                    }
                }

                ScrollView {
                    id: importSetupScroll
                    visible: !root.preflight
                    objectName: "OfflineImportSetupScroll"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    ColumnLayout {
                        width: importSetupScroll.availableWidth
                        spacing: Theme.px(root.compactHeight ? 7 : 9)

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: Theme.px(3)

                            visible: root.liveTransfer
                            Label {
                                Layout.fillWidth: true
                                text: root.validLayers ? "Layers in the open game group" : "Enter a layer count from 1 to 3000"
                                color: root.validLayers ? Theme.text : Theme.warning
                                wrapMode: Text.Wrap
                            }
                            KfpsTextField {
                                id: layerCount
                                enabled: !transferService.running
                                Layout.fillWidth: true
                                dense: root.compactHeight
                                onTextEdited: root.rememberTransfer()
                                placeholderText: "Layer count"
                                inputMethodHints: Qt.ImhDigitsOnly
                                toolTipText: "Online import: use the open template's exact layer count (3000 for the standard template), not the JSON shape count. Online export: enter the actual shape-layer count of the open artwork, not its group count."
                            }
                        }

                        GlassPanel {
                            objectName: "OfflineLibraryControls"
                            visible: !root.liveTransfer
                            Layout.fillWidth: true
                            Layout.preferredHeight: saveActions.implicitHeight + Theme.px(20)
                            soft: true
                            border.color: cgroupLibraryService.running ? Theme.warning : Theme.borderSoft

                            ColumnLayout {
                                id: saveActions
                                anchors.fill: parent
                                anchors.margins: Theme.px(10)
                                spacing: Theme.px(6)

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Theme.px(8)

                                    Label { text: "Offline game" }
                                    KfpsComboBox {
                                        id: offlineGame
                                        objectName: "OfflineLibraryGame"
                                        enabled: !root.transferBusy
                                        Layout.fillWidth: true
                                        dense: root.compactHeight
                                        model: cgroupLibraryService.gameTargets
                                        onActivated: root.rememberTransfer()
                                        toolTipText: "Choose the game whose local saves you want to scan. FH3 supports export to KFPS only."
                                    }
                                }

                                RowLayout {
                                    id: offlineDestination
                                    visible: offlineGame.currentText === "FH4" || offlineGame.currentText === "FH5"
                                    Layout.fillWidth: true
                                    spacing: Theme.px(8)

                                    Label { text: "Import to" }
                                    KfpsComboBox {
                                        id: offlineStore
                                        objectName: "OfflineLibraryStore"
                                        enabled: !root.transferBusy
                                        Layout.fillWidth: true
                                        dense: root.compactHeight
                                        model: ["Microsoft Store / Xbox", "Steam (Test)"]
                                        onActivated: root.rememberTransfer()
                                        toolTipText: "Choose the save format for importing. Scanning still checks both stores."
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Theme.px(8)

                                    Text {
                                        Layout.fillWidth: true
                                        text: "Save library"
                                        color: Theme.primaryBright
                                        font.family: Theme.fontFamily
                                        font.pixelSize: Theme.px(12.4)
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }

                                    Text {
                                        Layout.maximumWidth: Theme.px(130)
                                        text: cgroupLibraryService.running ? "Working..." : cgroupLibraryService.status
                                        color: cgroupLibraryService.running ? Theme.warning : Theme.muted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: Theme.px(9.4)
                                        elide: Text.ElideRight
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    visible: cgroupLibraryService.status !== "Ready"
                                    text: cgroupLibraryService.summary
                                    color: Theme.muted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(9.4)
                                    wrapMode: Text.Wrap
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Theme.px(8)

                                    PrimaryButton {
                                        objectName: "ScanOfflineLibrary"
                                        Layout.fillWidth: true
                                        minimumWidth: 0
                                        text: cgroupLibraryService.running ? "Working..." : "Scan " + offlineGame.currentText + " Saves"
                                        iconName: "folder"
                                        dense: root.compactHeight
                                        toolTipText: "Find all supported vinyl groups in the selected game's local saves and add them to Library in one scan."
                                        enabled: !cgroupLibraryService.running
                                        onClicked: cgroupLibraryService.scanSaves(offlineGame.currentText)
                                    }

                                    GhostButton {
                                        Layout.preferredWidth: Theme.px(116)
                                        minimumWidth: 0
                                        text: "Folder"
                                        iconName: "folder"
                                        dense: root.compactHeight
                                        toolTipText: "Open KFPS's scanned game-library folder in File Explorer."
                                        onClicked: desktop.openFolder(cgroupLibraryService.libraryFolder)
                                    }
                                }

                                RowLayout {
                                    visible: offlineGame.currentText === "FH3"
                                    Layout.fillWidth: true
                                    spacing: Theme.px(8)
                                    GhostButton {
                                        objectName: "BrowseFh3Saves"
                                        Layout.fillWidth: true
                                        minimumWidth: 0
                                        text: "Save folder"
                                        iconName: "folder"
                                        dense: root.compactHeight
                                        enabled: !cgroupLibraryService.running
                                        toolTipText: "Read FH3 vinyls from a WGS save folder or an extracted copy. The folder is remembered after a successful scan; saves are never changed."
                                        onClicked: cgroupLibraryService.browseFh3Saves()
                                    }
                                    GhostButton {
                                        objectName: "ExtractFh3File"
                                        Layout.fillWidth: true
                                        minimumWidth: 0
                                        text: "Extract file"
                                        iconName: "folder"
                                        dense: root.compactHeight
                                        enabled: !cgroupLibraryService.running
                                        toolTipText: "Choose an already extracted FH3 C_group file. Keep its matching header alongside it."
                                        onClicked: cgroupLibraryService.extractFh3File()
                                    }
                                }
                            }
                        }

                        KfpsCheckBox {
                            id: clearUnused
                            visible: root.liveTransfer
                            enabled: !transferService.running
                            Layout.fillWidth: true
                            text: "Clear Extra Template Layers"
                            onToggled: root.rememberTransfer()
                            dense: true
                            toolTipText: "After online import, hide placeholder layers that were not replaced by JSON shapes. Leave this on for normal use."
                        }

                        Text {
                            visible: !root.liveTransfer && root.canImportSave
                            Layout.fillWidth: true
                            text: visible ? cgroupLibraryService.offlineImportHelp(offlineGame.currentText, offlineStore.currentIndex === 1 && offlineDestination.visible ? "steam" : "wgs") : ""
                            textFormat: Text.PlainText
                            color: Theme.muted
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.px(12)
                            wrapMode: Text.Wrap
                        }

                        Text {
                            visible: root.liveTransfer
                            Layout.fillWidth: true
                            text: cgroupLibraryService.capabilitySummary
                            color: Theme.muted
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.px(12)
                            wrapMode: Text.Wrap
                        }

                        GlassPanel {
                            Layout.fillWidth: true
                            visible: root.liveTransfer
                            Layout.preferredHeight: Theme.px(root.compactHeight ? 126 : 166)
                            soft: true

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Theme.px(11)
                        spacing: Theme.px(7)

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.px(8)

                            Text {
                                Layout.fillWidth: true
                                text: "Live import/export log"
                                color: Theme.primaryBright
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.px(12.6)
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }

                            Text {
                                Layout.maximumWidth: Theme.px(130)
                                text: transferService.status
                                color: transferService.running ? Theme.warning : Theme.muted
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.px(9.4)
                                elide: Text.ElideRight
                            }
                        }

                        Flickable {
                            id: transferLiveLogScroll
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            boundsBehavior: Flickable.StopAtBounds
                            contentWidth: width
                            contentHeight: Math.max(height, transferLiveLogText.height)

                            function pinToBottom() {
                                contentY = Math.max(0, contentHeight - height)
                            }

                            Timer {
                                id: transferLiveLogPinTimer
                                interval: 0
                                repeat: false
                                onTriggered: transferLiveLogScroll.pinToBottom()
                            }

                            TextEdit {
                                id: transferLiveLogText
                                width: transferLiveLogScroll.width
                                height: Math.max(contentHeight + Theme.px(10), transferLiveLogScroll.height)
                                text: transferService.liveLog
                                readOnly: true
                                selectByMouse: true
                                persistentSelection: true
                                wrapMode: TextEdit.Wrap
                                textFormat: TextEdit.PlainText
                                color: Theme.muted
                                selectedTextColor: Theme.primaryText
                                selectionColor: Theme.primary
                                font.family: Theme.monoFamily
                                font.pixelSize: Theme.px(10.3)

                                onTextChanged: transferLiveLogPinTimer.restart()
                            }

                            ScrollBar.vertical: KfpsScrollBar { policy: ScrollBar.AsNeeded }
                        }
                        }
                    }
                }
                }

                Rectangle {
                    visible: root.preflight
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: Theme.borderSoft
                }
                Text {
                    objectName: "CalibrationStatus"
                    visible: root.preflight
                    Layout.fillWidth: true
                    text: transferService.status
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    color: Theme.primaryBright
                    font.family: Theme.fontFamily
                    font.weight: Font.DemiBold
                    font.pixelSize: Theme.textSize(18)
                }
                Text {
                    objectName: "CalibrationExplanation"
                    visible: root.preflight
                    Layout.fillWidth: true
                    text: transferService.calibrationOpen ? "Follow the steps in the FH6 Locator Calibrator window."
                          : transferService.preflightDetail || ""
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    lineHeight: 1.2
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.textSize(15)
                }

                PrimaryButton {
                    objectName: "CalibrationAction"
                    visible: root.preflight && transferService.preflightState === "missing"
                    Layout.fillWidth: true
                    minimumWidth: 0
                    text: "Calibrate and share"
                    toolTipText: "Start six guided checks and automatically share the calibration for this game version."
                    onClicked: transferService.calibrationHandoff()
                }

                RowLayout {
                    visible: root.preflight
                    Layout.fillWidth: true
                    spacing: Theme.px(6)

                    GhostButton {
                        objectName: "CalibrationWait"
                        visible: transferService.preflightState === "missing"
                        Layout.fillWidth: true
                        minimumWidth: 0
                        dense: true
                        text: "Wait"
                        toolTipText: "Resume this transfer only after approval and an unchanged game and input."
                        onClicked: transferService.waitForApproval()
                    }
                    GhostButton {
                        objectName: "CalibrationDecline"
                        visible: transferService.preflightState === "missing"
                        Layout.fillWidth: true
                        minimumWidth: 0
                        dense: true
                        text: "Cancel"
                        toolTipText: "Cancel this transfer without starting calibration or sharing anything."
                        onClicked: transferService.declineCalibration()
                    }
                    GhostButton {
                        objectName: "CalibrationRetry"
                        visible: !transferService.calibrationOpen && ["retry", "resume_choice"].includes(transferService.preflightState)
                        Layout.fillWidth: true
                        minimumWidth: 0
                        dense: true
                        text: transferService.preflightState === "resume_choice" ? "Resume transfer" : "Retry"
                        toolTipText: "Recheck the original build and transfer inputs."
                        onClicked: transferService.retryPreflight()
                    }
                    GhostButton {
                        Layout.fillWidth: true
                        minimumWidth: 0
                        dense: true
                        objectName: "CalibrationCancel"
                        text: transferService.preflightState === "missing" ? "Use Game saves" : "Cancel"
                        toolTipText: "Cancel the pending live transfer. No offline operation starts automatically."
                        onClicked: {
                            if (transferService.preflightState === "missing") root.useGameSaves()
                            else transferService.cancelPreflight()
                        }
                    }
                }

                Item {
                    visible: root.preflight
                    Layout.fillHeight: true
                }

                PrimaryButton {
                    objectName: "ImportOfflineLibrary"
                    visible: !root.liveTransfer && root.canImportSave
                    Layout.fillWidth: true
                    minimumWidth: 0
                    text: cgroupLibraryService.running
                          ? "Working..."
                          : cgroupLibraryService.offlineImportLabel(offlineGame.currentText, offlineDestination.visible && offlineStore.currentIndex === 1 ? "steam" : "wgs")
                    iconName: "transfer"
                    dense: root.compactHeight
                    toolTipText: cgroupLibraryService.offlineImportHelp(offlineGame.currentText, offlineDestination.visible && offlineStore.currentIndex === 1 ? "steam" : "wgs")
                    enabled: !cgroupLibraryService.running
                             && root.canImportSave
                             && root.singleVinyl && !transferService.running
                    onClicked: cgroupLibraryService.createLayerGroupFromSelectedJson(jsonService.selectedPath, offlineGame.currentText, offlineDestination.visible && offlineStore.currentIndex === 1 ? "steam" : "wgs")
                }

                GhostButton {
                    objectName: "ViewGameExport"
                    Layout.fillWidth: true
                    minimumWidth: 0
                    visible: root.liveTransfer && !transferService.running && !!transferService.lastOutput
                    enabled: !root.transferBusy
                    text: "View in Game exports"
                    iconName: "folder"
                    dense: true
                    toolTipText: "Select the exported vinyl in Outputs."
                    onClicked: {
                        if (transferService.viewExport()) {
                            root.showTransferSetup = false
                            files.forceActiveFocus()
                        }
                    }
                }

                PrimaryButton {
                    visible: root.liveTransfer && !transferService.preflightState
                    Layout.fillWidth: true
                    objectName: "LiveImport"
                    text: transferService.activeOperation === "import" ? "Importing..."
                          : jsonService.selectedIsGameLibraryItem ? "Already in Library" : "Import to game"
                    iconName: "transfer"
                    toolTipText: jsonService.selectedIsGameLibraryItem
                                 ? "Library items already came from game save files and cannot be imported through live memory from this view."
                                 : "Auto-detect the running supported game and replace the open template layers with the selected JSON."
                    enabled: !root.transferBusy && root.validLayers && root.singleVinyl && !jsonService.selectedIsGameLibraryItem
                    onClicked: transferService.importJson(jsonService.selectedPath, root.transferLayers, clearUnused.checked)
                }

                GhostButton {
                    Layout.fillWidth: true
                    minimumWidth: 0
                    objectName: "LiveExport"
                    visible: root.liveTransfer && !transferService.preflightState
                    text: transferService.activeOperation === "export" ? "Exporting..." : "Export to file"
                    iconName: "transfer"
                    dense: root.compactHeight
                    toolTipText: "Auto-detect the running supported game, read its open vinyl group, and save it as a KFPS JSON."
                    enabled: !root.transferBusy && root.validLayers
                    onClicked: transferService.exportJson(root.transferLayers)
                }
            }
        }

        HoverCard {
            id: browseOutputsCard
            visible: root.wide || !root.showTransferSetup
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.columnSpan: root.wide ? 2 : 1
            Layout.minimumWidth: root.wide ? Theme.px(root.redlineInterface ? 420 : 720) : 0
            padding: Theme.px(root.compactHeight ? 14 : 16)
            strong: true

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.px(root.compactHeight ? 8 : 10)

                GridLayout {
                    Layout.fillWidth: true
                    columnSpacing: Theme.px(8)
                    rowSpacing: Theme.px(6)
                    columns: width >= Theme.px(590) ? 4 : 2

                    GhostButton {
                        Layout.fillWidth: true
                        minimumWidth: 0
                        text: "Add JSON"
                        iconName: "folder"
                        dense: true
                        toolTipText: "Add a copy to Game exports without changing the original file."
                        onClicked: jsonService.browseManual()
                    }

                    GhostButton {
                        Layout.fillWidth: true
                        minimumWidth: 0
                        text: "Refresh"
                        iconName: "refresh"
                        dense: true
                        toolTipText: "Scan the selected output source again and update the list."
                        onClicked: jsonService.refresh()
                    }

                    GhostButton {
                        Layout.fillWidth: true
                        minimumWidth: 0
                        text: "Output folder"
                        iconName: "folder"
                        dense: true
                        toolTipText: "Open the main output folder containing generated vinyls, editor exports, and game exports."
                        onClicked: desktop.openJsonFolders()
                    }

                    GhostButton {
                        id: backupImagesButton
                        Layout.fillWidth: true
                        Layout.preferredWidth: Math.max(Theme.px(132),
                            Math.ceil(Math.max(backupLabelMetrics.advanceWidth, backupBusyMetrics.advanceWidth))
                            + (reserveSideSlots ? (sideSlotWidth + sideGap) * 2 : 0)
                            + leftPadding + rightPadding)
                        minimumWidth: Layout.preferredWidth
                        dense: true
                        iconName: "folder"
                        text: backupService.running ? "Backing up..." : root.redlineInterface ? "Backup" : "Backup imgs"
                        enabled: !backupService.running
                        toolTipText: backupService.status
                                     + (backupService.destination.length > 0
                                        ? "\nDestination: " + backupService.destination
                                        : "\nChoose a destination once; KFPS will remember it.")
                                     + "\nEach run adds a complete snapshot. Existing backups are never deleted."
                        onClicked: backupService.backupImgs()

                        TextMetrics {
                            id: backupLabelMetrics
                            text: "Backup imgs"
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.typeSize(backupImagesButton.textPixelSize)
                            font.weight: Font.DemiBold
                        }
                        TextMetrics {
                            id: backupBusyMetrics
                            text: "Backing up..."
                            font: backupLabelMetrics.font
                        }
                    }
                }

                TabBar {
                    id: outputCategories
                    objectName: "OutputCategoryTabs"
                    Layout.fillWidth: true
                    implicitWidth: 0
                    Layout.preferredHeight: Theme.px(40)
                    spacing: 0
                    currentIndex: jsonService.sourceIndex
                    background: Rectangle { color: Theme.backgroundA }
                    // Inserting the last TabButton can advance Qt's selection after countChanged.
                    function syncSource() {
                        if (count > jsonService.sourceIndex && currentIndex !== jsonService.sourceIndex)
                            setCurrentIndex(jsonService.sourceIndex)
                    }
                    Component.onCompleted: Qt.callLater(syncSource)
                    onCountChanged: Qt.callLater(syncSource)
                    Connections {
                        target: jsonService
                        function onChanged() {
                            if (outputCategories.currentIndex !== jsonService.sourceIndex)
                                outputCategories.currentIndex = jsonService.sourceIndex
                        }
                    }

                    Repeater {
                        id: outputCategoryButtons
                        model: ["Generated", "Editor exports", "Game exports", "Library"]
                        delegate: TabButton {
                            id: categoryTab
                            required property int index
                            required property string modelData
                            objectName: "OutputCategoryTab:" + index
                            width: outputCategories.width / 4
                            height: outputCategories.height
                            padding: Theme.px(10)
                            text: modelData
                            hoverEnabled: true
                            focusPolicy: Qt.StrongFocus
                            onClicked: {
                                outputCategories.setCurrentIndex(index)
                                if (jsonService.sourceIndex !== index) {
                                    jsonService.setSource(index)
                                }
                            }
                            contentItem: Text {
                                text: categoryTab.text
                                textFormat: Text.PlainText
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.px(12)
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            background: Rectangle {
                                color: categoryTab.hovered ? Theme.surfaceRaised : Theme.surface
                                border.color: categoryTab.activeFocus || categoryTab.hovered ? Theme.primary : Theme.border
                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom
                                    height: Theme.px(3)
                                    visible: categoryTab.checked
                                    color: Theme.primary
                                }
                            }
                            KfpsToolTip {
                                visible: categoryTab.hovered
                                text: ["Browse generated vinyls.", "Browse vinyls saved by the Vinyl Editor.",
                                       "Browse vinyls exported from a running game.",
                                       "Browse scanned saves and downloaded community vinyls."][categoryTab.index]
                            }
                            Keys.onPressed: event => {
                                var next = index
                                if (event.key === Qt.Key_Left) next = (index + 3) % 4
                                else if (event.key === Qt.Key_Right) next = (index + 1) % 4
                                else if (event.key === Qt.Key_Home) next = 0
                                else if (event.key === Qt.Key_End) next = 3
                                else return
                                var tab = outputCategoryButtons.itemAt(next)
                                tab.forceActiveFocus()
                                tab.clicked()
                                event.accepted = true
                            }
                        }
                    }
                }

                GlassPanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    soft: true
                    border.color: jsonService.selectedPath.length > 0 ? Theme.borderStrong : Theme.borderSoft

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Theme.px(10)
                        spacing: Theme.px(8)

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Theme.px(8)

                                Text {
                                    Layout.fillWidth: true
                                    text: "Files and folders"
                                    color: Theme.primaryBright
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(12.2)
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }

                                Text {
                                    Layout.maximumWidth: Theme.px(420)
                                    text: root.outputEditorStatusVisible
                                          ? (editorService.lastError || editorService.status)
                                          : root.outputStudioStatusVisible ? editorService.studioStatus
                                          : jsonService.managementStatus.length > 0
                                          ? jsonService.managementStatus
                                          : jsonService.thumbnailStatus || (jsonService.indexing ? jsonService.indexStatus : "")
                                    color: Theme.muted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(9.6)
                                    elide: Text.ElideMiddle
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Theme.px(6)

                                GhostButton {
                                    id: explorerBackButton
                                    minimumWidth: Theme.px(40)
                                    Layout.preferredWidth: Theme.px(40)
                                    dense: true
                                    text: ""
                                    enabled: jsonService.canGoBack
                                    toolTipText: "Return to the previous output folder."
                                    onClicked: jsonService.goBack()
                                    contentItem: Item {
                                        implicitWidth: Theme.px(14)
                                        implicitHeight: Theme.px(14)
                                        Icon {
                                            anchors.centerIn: parent
                                            name: "chevron-left"
                                            iconSize: Theme.px(14)
                                            colorize: false
                                            iconOpacity: explorerBackButton.enabled ? 0.96 : 0.34
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            visible: !Theme.iconGlyphsVisible
                                            text: "<"
                                            color: explorerBackButton.enabled ? Theme.text : Theme.muted
                                            opacity: explorerBackButton.enabled ? 1.0 : 0.48
                                            font.family: Theme.monoFamily
                                            font.pixelSize: Theme.px(12)
                                            font.weight: Font.Bold
                                        }
                                    }
                                }

                                GhostButton {
                                    id: explorerForwardButton
                                    minimumWidth: Theme.px(40)
                                    Layout.preferredWidth: Theme.px(40)
                                    dense: true
                                    text: ""
                                    enabled: jsonService.canGoForward
                                    toolTipText: "Go forward to the folder you left."
                                    onClicked: jsonService.goForward()
                                    contentItem: Item {
                                        implicitWidth: Theme.px(14)
                                        implicitHeight: Theme.px(14)
                                        Icon {
                                            anchors.centerIn: parent
                                            name: "chevron-right"
                                            iconSize: Theme.px(14)
                                            colorize: false
                                            iconOpacity: explorerForwardButton.enabled ? 0.96 : 0.34
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            visible: !Theme.iconGlyphsVisible
                                            text: ">"
                                            color: explorerForwardButton.enabled ? Theme.text : Theme.muted
                                            opacity: explorerForwardButton.enabled ? 1.0 : 0.48
                                            font.family: Theme.monoFamily
                                            font.pixelSize: Theme.px(12)
                                            font.weight: Font.Bold
                                        }
                                    }
                                }

                                GhostButton {
                                    id: explorerUpButton
                                    minimumWidth: Theme.px(40)
                                    Layout.preferredWidth: Theme.px(40)
                                    dense: true
                                    text: ""
                                    enabled: jsonService.canGoUp
                                    toolTipText: "Open the parent folder without leaving the selected output source."
                                    onClicked: jsonService.goUp()
                                    contentItem: Item {
                                        implicitWidth: Theme.px(14)
                                        implicitHeight: Theme.px(14)
                                        Icon {
                                            anchors.centerIn: parent
                                            name: "arrow-up"
                                            iconSize: Theme.px(14)
                                            colorize: false
                                            iconOpacity: explorerUpButton.enabled ? 0.96 : 0.34
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            visible: !Theme.iconGlyphsVisible
                                            text: "^"
                                            color: explorerUpButton.enabled ? Theme.text : Theme.muted
                                            opacity: explorerUpButton.enabled ? 1.0 : 0.48
                                            font.family: Theme.monoFamily
                                            font.pixelSize: Theme.px(12)
                                            font.weight: Font.Bold
                                        }
                                    }
                                }

                                KfpsComboBox {
                                    id: explorerFolderPicker
                                    objectName: "OutputFolderJump"
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: Theme.px(130)
                                    dense: true
                                    model: jsonService.folderModel
                                    textRole: "displayName"
                                    currentIndex: jsonService.currentFolderIndex
                                    toolTipText: "Jump to a folder inside the selected category."
                                    onActivated: {
                                        var folder = jsonService.folderModel.get(currentIndex)
                                        jsonService.jumpToFolder(String(folder.path || ""))
                                    }
                                }

                                GhostButton {
                                    objectName: "OutputNewFolder"
                                    dense: true
                                    text: "New folder"
                                    iconName: "folder"
                                    enabled: jsonService.currentFolder.length > 0
                                    toolTipText: "Create a folder in the current location."
                                    onClicked: root.openOutputNameDialog("new-folder", "", jsonService.currentFolder, "")
                                }

                                GhostButton {
                                    objectName: "OutputPaste"
                                    visible: jsonService.clipboardCount > 0
                                    dense: true
                                    text: "Paste"
                                    enabled: jsonService.currentFolder.length > 0
                                    toolTipText: "Paste the copied or cut items into this folder."
                                    onClicked: jsonService.pasteIntoCurrentFolder()
                                }

                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Theme.px(8)

                                KfpsTextField {
                                    id: outputSearch
                                    objectName: "OutputSearch"
                                    Layout.fillWidth: true
                                    dense: true
                                    enabled: jsonService.currentFolder.length > 0
                                    placeholderText: "Search this category"
                                    toolTipText: "Filter this category by vinyl name."
                                    rightPadding: Theme.px(36)
                                    function resetSearch() {
                                        clear()
                                        jsonService.clearSearch()
                                        forceActiveFocus()
                                    }
                                    function focusResult() {
                                        if (files.count === 0) return
                                        const index = jsonService.selectedExplorerIndex()
                                        files.choose(index >= 0 ? index : 0, false)
                                    }
                                    onAccepted: focusResult()
                                    Keys.onDownPressed: focusResult()
                                    Keys.onEscapePressed: {
                                        if (text.length) resetSearch()
                                        else files.forceActiveFocus()
                                    }
                                    GhostButton {
                                        objectName: "ClearOutputSearch"
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        visible: outputSearch.text.length > 0
                                        width: Theme.px(30)
                                        height: parent.height
                                        minimumWidth: 0
                                        leftPadding: 0
                                        rightPadding: 0
                                        dense: true
                                        text: "\u00d7"
                                        Accessible.name: "Clear search"
                                        toolTipText: "Clear search"
                                        onClicked: outputSearch.resetSearch()
                                    }
                                    Component.onCompleted: text = jsonService.searchQuery
                                    onTextEdited: {
                                        jsonService.setSearchQuery(text)
                                    }
                                    Connections {
                                        target: jsonService
                                        function onChanged() {
                                            if (outputSearch.text !== jsonService.searchQuery
                                                    && !(outputSearch.activeFocus && outputSearch.text.trim() === jsonService.searchQuery))
                                                outputSearch.text = jsonService.searchQuery
                                        }
                                    }
                                }

                                KfpsComboBox {
                                    id: outputSort
                                    objectName: "OutputSort"
                                    Layout.preferredWidth: Theme.px(178)
                                    Layout.minimumWidth: Theme.px(150)
                                    dense: true
                                    enabled: jsonService.currentFolder.length > 0
                                    model: ["Date made", "Alphabetical", "Least shapes", "Most shapes"]
                                    currentIndex: jsonService.sortMode === "name-asc" ? 1
                                                  : (jsonService.sortMode === "shapes-asc" ? 2
                                                     : (jsonService.sortMode === "shapes-desc" ? 3 : 0))
                                    toolTipText: "Choose how JSONs are ordered. Folders always stay together before JSON files."
                                    onActivated: {
                                        var modes = ["date-desc", "name-asc", "shapes-asc", "shapes-desc"]
                                        jsonService.setSortMode(modes[currentIndex])
                                    }
                                    Connections {
                                        target: jsonService
                                        function onChanged() {
                                            outputSort.currentIndex = ["date-desc", "name-asc", "shapes-asc", "shapes-desc"].indexOf(jsonService.sortMode)
                                        }
                                    }
                                }

                                Text {
                                    Layout.preferredWidth: Theme.px(138)
                                    Layout.minimumWidth: Theme.px(74)
                                    Layout.maximumWidth: Theme.px(138)
                                    text: jsonService.explorerSummary.replace(/•/g, "/")
                                    color: Theme.subtle
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(11)
                                    horizontalAlignment: Text.AlignRight
                                    elide: Text.ElideRight
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true

                                GridView {
                                    id: files
                                    objectName: "OutputFiles"
                                    anchors.fill: parent
                                    clip: true
                                    model: jsonService.explorerModel
                                    boundsBehavior: Flickable.StopAtBounds
                                    maximumFlickVelocity: 100000
                                    flickDeceleration: 12000
                                    focus: true
                                    property int columns: Math.max(1, Math.floor(width / Theme.px(root.compactHeight ? 148 : 180)))
                                    cellWidth: Math.max(Theme.px(138), width / columns)
                                    cellHeight: Theme.px(root.compactHeight ? 158 : 186)
                                    keyNavigationEnabled: false
                                    function choose(index, extend) {
                                        if (index < 0 || index >= count) return
                                        forceActiveFocus()
                                        currentIndex = index
                                        jsonService.selectExplorerEntry(index, false, extend)
                                        positionViewAtIndex(index, GridView.Contain)
                                    }
                                    function openEntry(index) {
                                        if (index < 0 || index >= count) return
                                        const entry = model.get(index)
                                        if (!entry.path) return
                                        if (entry.isFolder) {
                                            jsonService.openExplorerFolder(entry.path)
                                            return
                                        }
                                        jsonService.selectExplorerEntry(index, false, false)
                                        root.infoCardName = entry.displayName
                                        root.infoCardDetail = entry.detailText.replace(/•/g, "/")
                                        root.infoCardFolder = entry.folder
                                        root.infoCardPath = entry.path
                                        root.infoCardPreview = entry.previewUrl
                                        jsonInfoPopup.open()
                                    }
                                    property bool restoringNavigation: true
                                    property string scrollNavigationKey: ""
                                    function restoreNavigation() {
                                        restoringNavigation = true
                                        cancelFlick()
                                        Qt.callLater(applyNavigation)
                                    }
                                    function applyNavigation() {
                                        forceLayout()
                                        scrollNavigationKey = jsonService.navigationKey
                                        contentY = originY + Math.max(0, Math.min(jsonService.explorerScrollY,
                                                                               contentHeight - height))
                                        restoringNavigation = false
                                        if (root.visible && jsonService.navigationConsumer === "outputs") {
                                            const index = jsonService.takeOutputReveal()
                                            if (index >= 0) {
                                                root.showTransferSetup = false
                                                positionViewAtIndex(index, GridView.Contain)
                                            }
                                        }
                                        visiblePreviews.restart()
                                    }
                                    // Wait for scrolling to settle. Request only missing visible tiles,
                                    // leaving the existing bounded queue and disk cache in charge.
                                    Timer {
                                        id: visiblePreviews
                                        interval: 240
                                        onTriggered: {
                                            if (!files.visible || files.moving || jsonService.thumbnailActive
                                                    || jsonService.navigationConsumer !== "outputs") return
                                            const first = Math.max(0, Math.floor((files.contentY - files.originY) / files.cellHeight))
                                            const end = Math.min(files.count, (first + Math.ceil(files.height / files.cellHeight) + 1) * files.columns)
                                            for (let i = first * files.columns; i < end; i++) {
                                                const tile = files.itemAtIndex(i)
                                                if (tile && !tile.isFolder && !tile.previewUrl)
                                                    jsonService.requestPreview(tile.path)
                                            }
                                        }
                                    }
                                    onVisibleChanged: if (visible) visiblePreviews.restart()
                                    onMovementEnded: visiblePreviews.restart()
                                    Component.onCompleted: restoreNavigation()
                                    onHeightChanged: restoreNavigation()
                                    onWidthChanged: restoreNavigation()
                                    onContentYChanged: {
                                        if (!moving && visible) visiblePreviews.restart()
                                        if (!restoringNavigation && visible && jsonService.navigationConsumer === "outputs")
                                            jsonService.setExplorerScroll(scrollNavigationKey, contentY - originY)
                                    }
                                    Connections {
                                        target: jsonService
                                        function onExplorerAboutToReset() { files.restoringNavigation = true; files.cancelFlick() }
                                        function onOutputRevealRequested() { files.restoreNavigation() }
                                    }
                                    Connections {
                                        target: jsonService.explorerModel
                                        function onModelReset() { files.restoreNavigation() }
                                    }

                                    Keys.onPressed: event => {
                                        if (event.key === Qt.Key_C && (event.modifiers & Qt.ControlModifier)) {
                                            jsonService.copySelection()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_X && (event.modifiers & Qt.ControlModifier)) {
                                            jsonService.cutSelection()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_V && (event.modifiers & Qt.ControlModifier)) {
                                            jsonService.pasteIntoCurrentFolder()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_Left && (event.modifiers & Qt.AltModifier)) {
                                            jsonService.goBack()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_Right && (event.modifiers & Qt.AltModifier)) {
                                            jsonService.goForward()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_A && (event.modifiers & Qt.ControlModifier)) {
                                            jsonService.selectAllExplorerEntries()
                                            event.accepted = true
                                        } else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                                                   && jsonService.explorerSelectionCount <= 1) {
                                            openEntry(jsonService.selectedExplorerIndex())
                                            event.accepted = true
                                        } else if (count && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))
                                                   && [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down,
                                                       Qt.Key_Home, Qt.Key_End].includes(event.key)) {
                                            const from = jsonService.explorerSelectionCount > 1 ? currentIndex : jsonService.selectedExplorerIndex()
                                            const step = event.key === Qt.Key_Left ? -1 : event.key === Qt.Key_Right ? 1
                                                       : event.key === Qt.Key_Up ? -columns : columns
                                            const next = event.key === Qt.Key_End ? count - 1
                                                       : event.key === Qt.Key_Home || from < 0 ? 0
                                                       : Math.max(0, Math.min(count - 1, from + step))
                                            choose(next, !!(event.modifiers & Qt.ShiftModifier) && from >= 0)
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_Delete && jsonService.fileOperationSelectionCount > 0) {
                                            deleteSelectedEntriesDialog.open()
                                            event.accepted = true
                                        } else if (event.key === Qt.Key_Escape) {
                                            if (jsonService.searchQuery) outputSearch.resetSearch()
                                            else {
                                                jsonService.clearExplorerSelection()
                                                jsonService.clearSelection()
                                            }
                                            event.accepted = true
                                        }
                                    }

                                    delegate: Rectangle {
                                        id: fileCard
                                        required property string displayName
                                        required property string path
                                        required property int layers
                                        required property bool usesMasks
                                        required property int maskCount
                                        required property string modifiedLabel
                                        required property string previewUrl
                                        required property string detailText
                                        required property string folder
                                        required property string entryKind
                                        required property bool isFolder
                                        required property bool selected
                                        required property int index
                                        readonly property bool hovered: cardHover.hovered
                                        readonly property bool pressed: cardMouse.pressed
                                        readonly property bool selectedInExplorer: fileCard.selected
                                        readonly property bool activeTile: fileCard.selectedInExplorer
                                                                           || (jsonService.explorerSelectionCount === 0
                                                                               && !fileCard.isFolder
                                                                               && jsonService.selectedPath === fileCard.path)

                                        objectName: (fileCard.isFolder ? "OutputFolderTile:" : "JsonTile:") + fileCard.displayName

                                        width: files.cellWidth - Theme.px(8)
                                        height: files.cellHeight - Theme.px(8)
                                        radius: Theme.framedRadius(Theme.px(16))
                                        color: Theme.classicMode && fileCard.activeTile
                                               ? Theme.primary
                                               : (fileCard.activeTile
                                               ? (cardHover.hovered ? Theme.primaryDeep : Theme.primarySoft)
                                               : (cardHover.hovered ? Theme.helpTopicHover : Theme.panelGradientTop(false, false)))
                                        border.width: Theme.classicMode
                                                      ? 0
                                                      : (Theme.customFrameExclusive
                                                      ? 0
                                                      : Math.max(1, Theme.px(fileCard.activeTile ? 2 : 1)))
                                        border.color: fileCard.activeTile ? Theme.primaryBright : Theme.borderSoft
                                        antialiasing: true
                                        scale: Theme.classicMode ? 1.0 : (cardMouse.pressed ? 0.985 : 1.0)
                                        Behavior on scale { enabled: !Theme.reducedMotion; NumberAnimation { duration: 75; easing.type: Easing.OutCubic } }
                                        Behavior on color { enabled: !Theme.reducedMotion; ColorAnimation { duration: 110 } }

                                        Column {
                                            anchors.fill: parent
                                            anchors.margins: Theme.px(8)
                                            spacing: Theme.px(6)

                                            Rectangle {
                                                width: parent.width
                                                height: Math.max(Theme.px(72), fileCard.height - Theme.px(root.compactHeight ? 70 : 78))
                                                radius: Theme.corner(Theme.px(12))
                                                color: Theme.previewSurface
                                                border.width: Math.max(1, Theme.px(1))
                                                border.color: Theme.border
                                                clip: true

                                                ClassicBevel {
                                                    anchors.fill: parent
                                                    sunken: true
                                                    z: 20
                                                }

                                                ArtworkPreviewBackdrop {
                                                    anchors.fill: parent
                                                    anchors.margins: Theme.px(5)
                                                    visible: !fileCard.isFolder && String(fileCard.previewUrl || "").length > 0
                                                }

                                                Image {
                                                    anchors.fill: parent
                                                    anchors.margins: Theme.px(5)
                                                    visible: !fileCard.isFolder
                                                    id: tilePreview
                                                    source: fileCard.previewUrl
                                                    fillMode: Image.PreserveAspectFit
                                                    asynchronous: true
                                                    smooth: true
                                                    mipmap: false
                                                }

                                                EmptyState {
                                                    visible: !fileCard.isFolder && (!fileCard.previewUrl || tilePreview.status === Image.Error)
                                                    anchors.centerIn: parent
                                                    iconName: "json"
                                                    title: ""
                                                    message: jsonService.thumbnailActive ? "Loading..." : "No preview"
                                                }

                                                Item {
                                                    visible: fileCard.isFolder
                                                    anchors.fill: parent
                                                    anchors.margins: Theme.px(8)

                                                    Icon {
                                                        anchors.centerIn: parent
                                                        anchors.verticalCenterOffset: -Theme.px(7)
                                                        visible: Theme.iconGlyphsVisible && !Theme.angularControlsEnabled
                                                        name: "folder"
                                                        iconSize: Theme.px(root.compactHeight ? 48 : 58)
                                                        colorize: false
                                                        glow: fileCard.hovered
                                                        glowColor: Theme.primary
                                                    }

                                                    Text {
                                                        anchors.centerIn: parent
                                                        anchors.verticalCenterOffset: -Theme.px(7)
                                                        visible: !Theme.iconGlyphsVisible || Theme.angularControlsEnabled
                                                        text: "[DIR]"
                                                        color: fileCard.hovered ? Theme.primaryBright : Theme.text
                                                        font.family: Theme.monoFamily
                                                        font.pixelSize: Theme.px(15)
                                                        font.weight: Font.Bold
                                                    }

                                                    Text {
                                                        anchors.left: parent.left
                                                        anchors.right: parent.right
                                                        anchors.bottom: parent.bottom
                                                        text: "Open folder"
                                                        color: Theme.muted
                                                        font.family: Theme.fontFamily
                                                        font.pixelSize: Theme.px(8.8)
                                                        horizontalAlignment: Text.AlignHCenter
                                                        elide: Text.ElideRight
                                                    }
                                                }

                                                Rectangle {
                                                    visible: !fileCard.isFolder && fileCard.usesMasks
                                                    objectName: "OutputMasksBadge:" + fileCard.displayName
                                                    anchors.left: parent.left
                                                    anchors.bottom: parent.bottom
                                                    anchors.margins: Theme.px(6)
                                                    width: outputMasksText.implicitWidth + Theme.px(14)
                                                    height: Theme.px(22)
                                                    radius: Theme.corner(Theme.px(5))
                                                    color: "#d0181818"
                                                    border.width: Math.max(1, Theme.px(1))
                                                    border.color: "#ffd84a"
                                                    z: 25

                                                    Text {
                                                        id: outputMasksText
                                                        anchors.centerIn: parent
                                                        text: "MASKS"
                                                        color: "#ffd84a"
                                                        font.family: Theme.fontFamily
                                                        font.pixelSize: Theme.px(8.6)
                                                        font.weight: Font.Bold
                                                    }
                                                }
                                            }

                                            Text {
                                                width: parent.width
                                                text: fileCard.displayName
                                                color: Theme.classicMode && fileCard.activeTile ? Theme.primaryText : Theme.text
                                                font.family: Theme.fontFamily
                                                font.pixelSize: Theme.px(10.4)
                                                font.weight: Font.DemiBold
                                                elide: Text.ElideMiddle
                                                maximumLineCount: 1
                                            }

                                            Text {
                                                width: parent.width
                                                text: fileCard.detailText.replace(/•/g, "/")
                                                color: Theme.classicMode && fileCard.activeTile ? Theme.primaryText : Theme.subtle
                                                font.family: Theme.fontFamily
                                                font.pixelSize: Theme.px(9.2)
                                                elide: Text.ElideRight
                                            }
                                        }

                                        ClassicBevel {
                                            anchors.fill: parent
                                            pressed: cardMouse.pressed || fileCard.activeTile
                                            z: 30
                                        }

                                        HoverHandler {
                                            id: cardHover
                                            cursorShape: Qt.PointingHandCursor
                                        }

                                        KfpsToolTip {
                                            visible: cardHover.hovered
                                            text: fileCard.isFolder
                                                  ? "Click to select. Double-click to open. Use Shift or Ctrl for multiple items; right-click for actions."
                                                  : "Click to select. Double-click for details. Use Shift or Ctrl for multiple items; right-click for actions."
                                                    + (fileCard.usesMasks
                                                       ? " Contains " + fileCard.maskCount + " mask layer"
                                                         + (fileCard.maskCount === 1 ? "." : "s.")
                                                       : "")
                                        }

                                        MouseArea {
                                            id: cardMouse
                                            anchors.fill: parent
                                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                                            onClicked: mouse => {
                                                mouse.accepted = true
                                                files.forceActiveFocus()
                                                if (mouse.button === Qt.RightButton) {
                                                    var contextPoint = fileCard.mapToItem(root, mouse.x, mouse.y)
                                                    var contextPath = fileCard.path
                                                    var contextName = fileCard.displayName
                                                    var contextIsFolder = fileCard.isFolder
                                                    var contextEntryKind = fileCard.entryKind
                                                    var contextIndex = fileCard.index
                                                    Qt.callLater(function() {
                                                        var contextSelection = jsonService.prepareExplorerContextSelection(contextIndex)
                                                        root.openOutputContextMenu(
                                                                    contextPath,
                                                                    contextName,
                                                                    contextIsFolder,
                                                                    contextEntryKind,
                                                                    contextPoint.x,
                                                                    contextPoint.y,
                                                                    contextSelection)
                                                    })
                                                } else {
                                                    files.currentIndex = fileCard.index
                                                    jsonService.selectExplorerEntry(
                                                        fileCard.index,
                                                        (mouse.modifiers & Qt.ControlModifier) !== 0,
                                                        (mouse.modifiers & Qt.ShiftModifier) !== 0)
                                                }
                                            }
                                            onDoubleClicked: mouse => {
                                                mouse.accepted = true
                                                if (mouse.button === Qt.LeftButton)
                                                    files.openEntry(fileCard.index)
                                            }
                                        }
                                    }

                                    MouseArea {
                                        id: outputBackgroundMouse
                                        anchors.fill: parent
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        z: -1
                                        onClicked: mouse => {
                                            if (outputContextMenus.opened || artworkContextMenu.opened)
                                                return
                                            if (jsonService.currentFolder.length === 0)
                                                return
                                            jsonService.clearExplorerSelection()
                                            jsonService.clearSelection()
                                            if (mouse.button === Qt.RightButton) {
                                                var contextPoint = outputBackgroundMouse.mapToItem(root, mouse.x, mouse.y)
                                                var contextState = jsonService.prepareExplorerContextSelection(-1)
                                                root.openOutputContextMenu("", "", false, "", contextPoint.x, contextPoint.y, contextState)
                                            }
                                        }
                                    }

                                    WheelHandler {
                                        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                                        target: null
                                        onWheel: event => {
                                            var delta = event.pixelDelta.y
                                            if (delta === 0)
                                                delta = (event.angleDelta.y / 120.0) * Theme.px(96)
                                            if (delta === 0)
                                                return
                                            files.contentY = Math.max(0, Math.min(files.contentY - delta, Math.max(0, files.contentHeight - files.height)))
                                            event.accepted = true
                                        }
                                    }

                                    ScrollBar.vertical: KfpsScrollBar { policy: ScrollBar.AsNeeded }
                                }

                                EmptyState {
                                    visible: files.count === 0
                                    anchors.centerIn: parent
                                    iconName: jsonService.searchQuery.length > 0 ? "json" : "folder"
                                    title: jsonService.currentSourceIndexing ? "Indexing outputs" : (jsonService.searchQuery.length > 0 ? "No matching vinyls" : "Empty folder")
                                    message: jsonService.currentSourceIndexing
                                             ? "Scanning this source in the background. Cached results will appear automatically."
                                             : (jsonService.searchQuery.length > 0
                                             ? "Try a shorter name or clear the search."
                                             : "Add JSON puts a copy in Game exports.")
                                }
                            }

                            ArtworkActions {
                                Layout.fillWidth: true
                                path: jsonService.selectedPath
                                selectionCount: jsonService.explorerSelectionCount || (jsonService.selectedPath ? 1 : 0)
                            }

                            GlassPanel {
                                Layout.fillWidth: true
                                Layout.preferredHeight: Theme.px(80)
                                visible: !root.compactHeight && !root.wide
                                soft: true

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: Theme.px(9)
                                    spacing: Theme.px(3)

                                    Text {
                                        Layout.fillWidth: true
                                        text: jsonService.explorerSelectionCount > 1
                                              ? jsonService.explorerSelectionCount + " items selected"
                                              : (jsonService.explorerSelectionCount === 1
                                                 ? "Selected: " + jsonService.explorerSelectionName
                                                 : (jsonService.selectedName === "—"
                                                 ? "Folder: " + jsonService.currentFolderDisplay
                                                 : "Selected: " + jsonService.selectedName))
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: Theme.px(10.6)
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideMiddle
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        text: jsonService.explorerSelectionCount > 1
                                              ? "Right-click any selected item to copy, cut, or delete the complete selection."
                                              : (jsonService.explorerSelectionCount === 1 && jsonService.selectedName === "—"
                                                 ? "Double-click the selected folder to open it. Right-click for folder actions."
                                                 : (jsonService.selectedName === "—"
                                                 ? jsonService.currentFolder
                                                 : "Layers: " + jsonService.selectedLayers + "  /  Folder: " + jsonService.selectedFolder))
                                        color: Theme.subtle
                                        font.family: Theme.monoFamily
                                        font.pixelSize: Theme.px(9.0)
                                        elide: Text.ElideMiddle
                                    }
                                }
                            }
                        }
                    }
                }
        }
    }

    property bool outputEditorStatusVisible: false

    OutputExplorerContextMenus {
        id: outputContextMenus
        anchors.fill: parent
        moveFolderModel: jsonService.moveFolderModel
        currentFolderPath: jsonService.currentFolder
        onOpenEditorRequested: function(path) {
            root.triggerArtworkAction("edit", path, jsonService.explorerSelectionCount)
        }
        onOpenFolderRequested: function(path) {
            jsonService.openExplorerFolder(path)
        }
        onCutRequested: jsonService.cutSelection()
        onCopyRequested: jsonService.copySelection()
        onPasteRequested: function(destination) {
            jsonService.pasteIntoFolder(destination)
        }
        onMoveRequested: function(destination) {
            jsonService.moveSelectedJsonsToFolder(destination)
        }
        onNameActionRequested: function(mode, target, parentPath, currentName) {
            root.openOutputNameDialog(mode, target, parentPath, currentName)
        }
        onDeleteRequested: deleteSelectedEntriesDialog.open()
    }
    Popup {
        id: artworkContextMenu
        objectName: "OutputArtworkContextMenu"
        parent: Overlay.overlay
        width: Math.min(root.width, Theme.px(350))
        height: artworkContextColumn.implicitHeight + topPadding + bottomPadding
        padding: Theme.px(10)
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: KfpsPopupSurface { cornerRadius: Theme.px(6) }
        contentItem: ColumnLayout {
            id: artworkContextColumn
            ArtworkActions {
                Layout.fillWidth: true
                path: root.artworkContextPath
                selectionCount: root.artworkContextState.selectionCount || 0
                namePrefix: "OutputContextAction"
                columns: 2
            }
            GhostButton {
                Layout.fillWidth: true
                text: "File actions"
                iconName: "folder"
                dense: true
                toolTipText: "Open copy, move, rename and delete actions for this selection."
                onClicked: {
                    artworkContextMenu.close()
                    var point = root.mapFromItem(artworkContextMenu.parent, artworkContextMenu.x, artworkContextMenu.y)
                    var state = root.artworkContextState
                    outputContextMenus.openFor(root.artworkContextPath, root.artworkContextName, false, "json",
                                               point.x, point.y, state.selectionCount, state.canMove,
                                               state.clipboardCount, state.canPaste)
                }
            }
        }
        Connections {
            target: jsonService
            function onChanged() {
                if (root.artworkContextNavigation !== jsonService.navigationKey)
                    artworkContextMenu.close()
            }
        }
    }
    Popup {
        id: outputNameDialog
        objectName: "OutputNameDialog"
        modal: true
        focus: true
        dim: true
        closePolicy: Popup.CloseOnEscape
        width: Math.min(root.width - Theme.px(40), Theme.px(460))
        height: Theme.px(250)
        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)
        padding: Theme.px(16)
        z: 90

        background: KfpsPopupSurface {
            surfaceColor: Theme.surfaceRaised
            outlineColor: Theme.borderStrong
            cornerRadius: Theme.px(8)
        }

        contentItem: ColumnLayout {
            spacing: Theme.px(10)

            SectionHeading {
                Layout.fillWidth: true
                title: root.outputNameDialogMode === "new-folder"
                       ? "Create folder"
                       : (root.outputNameDialogMode === "rename-folder" ? "Rename folder" : "Rename JSON")
                subtitle: root.outputNameDialogMode === "new-folder"
                          ? "The folder will be created inside the chosen Outputs location."
                          : "Only the item name changes; its contents stay intact."
            }

            Label {
                text: root.outputNameDialogMode === "new-folder" ? "Folder name" : "New name"
            }

            KfpsTextField {
                id: outputNameInput
                Layout.fillWidth: true
                maximumLength: 180
                placeholderText: root.outputNameDialogMode === "rename-json" ? "Vinyl name.json" : "Folder name"
                toolTipText: "Use a Windows-compatible name without slashes, colons, a trailing period, or reserved device names."
                onAccepted: root.submitOutputName()
            }

            Text {
                Layout.fillWidth: true
                text: jsonService.managementStatus
                color: Theme.warning
                font.family: Theme.fontFamily
                font.pixelSize: Theme.px(9.4)
                wrapMode: Text.Wrap
                visible: outputNameDialog.opened && jsonService.managementStatus.length > 0
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true

                GhostButton {
                    text: "Cancel"
                    toolTipText: "Close this window without creating or renaming anything."
                    onClicked: outputNameDialog.close()
                }

                Item { Layout.fillWidth: true }

                PrimaryButton {
                    text: root.outputNameDialogMode === "new-folder" ? "Create" : "Rename"
                    iconName: root.outputNameDialogMode === "new-folder" ? "folder" : "editor"
                    enabled: outputNameInput.text.trim().length > 0
                    toolTipText: root.outputNameDialogMode === "new-folder"
                                 ? "Create the folder with the entered name."
                                 : "Apply the entered name to this item."
                    onClicked: root.submitOutputName()
                }
            }
        }
    }

    MessageDialog {
        id: deleteSelectedEntriesDialog
        objectName: "OutputDeleteDialog"
        title: jsonService.fileOperationSelectionCount === 1 ? "Delete selected item?" : "Delete selected items?"
        text: "Permanently delete " + jsonService.fileOperationSelectionCount
              + (jsonService.fileOperationSelectionCount === 1 ? " selected item" : " selected items")
              + "? Folders and everything inside them will be removed. This cannot be undone."
        buttons: MessageDialog.Ok | MessageDialog.Cancel
        onAccepted: jsonService.deleteSelectedEntries()
    }

    Popup {
        id: jsonInfoPopup
        objectName: "OutputInfoPopup"
        property string navigationKey: ""
        onAboutToShow: navigationKey = jsonService.navigationKey
        Connections {
            target: jsonService
            function onChanged() {
                if (jsonInfoPopup.navigationKey !== jsonService.navigationKey)
                    jsonInfoPopup.close()
            }
        }
        modal: true
        focus: true
        dim: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        width: Math.min(root.width - Theme.px(34), Theme.px(1040))
        height: Math.min(root.height - Theme.px(34), Theme.px(800))
        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)
        padding: Theme.px(18)

        background: KfpsPopupSurface {
            surfaceColor: Theme.surfaceRaised
            outlineColor: Theme.borderStrong
            cornerRadius: Theme.px(24)
        }

        contentItem: ColumnLayout {
            spacing: Theme.px(12)

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.px(10)

                SectionHeading {
                    Layout.fillWidth: true
                    title: root.infoCardName || "Vinyl JSON"
                    subtitle: root.infoCardDetail || "Preview and file information."
                }

                GhostButton {
                    Layout.preferredWidth: Theme.px(110)
                    text: "Close"
                    toolTipText: "Close the vinyl preview and return to Outputs."
                    onClicked: jsonInfoPopup.close()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: Theme.px(120)
                radius: Theme.corner(Theme.px(18))
                color: Theme.angularControlsEnabled ? "transparent" : Theme.previewSurface
                border.width: Theme.angularControlsEnabled ? 0 : Math.max(1, Theme.px(1))
                border.color: Theme.borderStrong
                clip: true

                AngularControlFrame {
                    anchors.fill: parent
                    fillColor: Theme.previewSurface
                    borderColor: Theme.borderStrong
                    accentColor: Theme.signalSecondary
                    panelFrame: true
                    enclosedPanel: true
                }

                ClassicBevel {
                    anchors.fill: parent
                    sunken: true
                    z: 20
                }

                ArtworkPreviewBackdrop {
                    anchors.fill: parent
                    anchors.margins: Theme.px(16)
                    visible: root.infoCardPreview.length > 0
                }

                Image {
                    anchors.fill: parent
                    anchors.margins: Theme.px(16)
                    source: root.infoCardPreview
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    smooth: true
                    mipmap: false
                }

                EmptyState {
                    visible: !root.infoCardPreview
                    anchors.centerIn: parent
                    iconName: "json"
                    title: "No preview"
                    message: "The JSON can still be imported, but no thumbnail was available."
                }
            }

            ArtworkActions {
                Layout.fillWidth: true
                path: root.infoCardPath
                selectionCount: 1
                namePrefix: "OutputInfoAction"
            }

            GlassPanel {
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.px(66)
                soft: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.px(11)
                    spacing: Theme.px(4)

                    Text {
                        Layout.fillWidth: true
                        text: "Folder: " + root.infoCardFolder
                        color: Theme.subtle
                        font.family: Theme.monoFamily
                        font.pixelSize: Theme.px(9.4)
                        elide: Text.ElideMiddle
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "JSON: " + root.infoCardPath
                        color: Theme.subtle
                        font.family: Theme.monoFamily
                        font.pixelSize: Theme.px(9.4)
                        elide: Text.ElideMiddle
                    }
                }
            }
        }
    }

    Popup {
        id: fm8CreatorDialog
        modal: true
        focus: true
        dim: true
        closePolicy: Popup.NoAutoClose
        width: Math.min(root.width - Theme.px(48), Theme.px(860))
        height: Math.min(root.height - Theme.px(48), Theme.px(620))
        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)
        padding: Theme.px(18)

        background: KfpsPopupSurface {
            surfaceColor: Theme.surfaceRaised
            outlineColor: Theme.borderStrong
            cornerRadius: Theme.px(24)
        }

        contentItem: ColumnLayout {
            spacing: Theme.px(14)

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.px(12)

                Icon {
                    name: "folder"
                    iconSize: Theme.px(34)
                    glow: true
                    Layout.alignment: Qt.AlignVCenter
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Theme.px(2)

                    Text {
                        Layout.fillWidth: true
                        text: root.fm8CreatorConfirmStep === 1 ? "Choose Your FM8 Profile" : "Confirm This Is You"
                        color: Theme.primaryBright
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.px(20)
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true
                        text: cgroupLibraryService.creatorPromptSummary
                        color: Theme.muted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.px(11.5)
                        wrapMode: Text.Wrap
                        maximumLineCount: 3
                        elide: Text.ElideRight
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: Math.max(1, Theme.px(1))
                color: Theme.borderSoft
                opacity: 0.9
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.px(10)
                    visible: root.fm8CreatorConfirmStep === 1

                    Text {
                        Layout.fillWidth: true
                        text: "Pick the creator name that belongs to your local FM8 profile. KFPS will use it privately to hide downloaded/community vinyls from the offline library."
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.px(12.4)
                        wrapMode: Text.Wrap
                    }

                    ListView {
                        id: fm8CreatorList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: Theme.px(8)
                        model: cgroupLibraryService.creatorCandidateModel

                        delegate: Rectangle {
                            id: creatorRow
                            objectName: "Fm8CreatorRow:" + creatorRow.displayName
                            required property string creator
                            required property string displayName
                            required property string detailText
                            required property int score
                            required property bool recommended
                            readonly property bool hovered: creatorHover.hovered
                            readonly property bool pressed: creatorTap.pressed

                            width: fm8CreatorList.width
                            height: Theme.px(76)
                            radius: Theme.corner(Theme.px(16))
                            color: root.fm8PendingCreator === creator ? Theme.primarySoft : (creatorHover.hovered ? Theme.hover : Theme.panelGradientTop(false, false))
                            border.width: Math.max(1, Theme.px(root.fm8PendingCreator === creator ? 2 : 1))
                            border.color: root.fm8PendingCreator === creator ? Theme.primaryBright : (recommended ? Theme.warning : Theme.borderSoft)
                            antialiasing: true

                            Column {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.leftMargin: Theme.px(14)
                                anchors.rightMargin: Theme.px(14)
                                spacing: Theme.px(4)

                                Text {
                                    width: parent.width
                                    text: displayName
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(13.8)
                                    font.weight: Font.Bold
                                    elide: Text.ElideRight
                                }

                                Text {
                                    width: parent.width
                                    text: detailText
                                    color: Theme.muted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(10.6)
                                    elide: Text.ElideRight
                                }
                            }

                            HoverHandler {
                                id: creatorHover
                                cursorShape: Qt.PointingHandCursor
                            }

                            KfpsToolTip {
                                visible: creatorHover.hovered
                                text: "Select this FM8 creator profile for private offline-library filtering."
                            }

                            TapHandler {
                                id: creatorTap
                                onTapped: event => {
                                    event.accepted = true
                                    root.fm8PendingCreator = creatorRow.creator
                                    root.fm8PendingCreatorDisplay = creatorRow.displayName
                                    root.fm8PendingCreatorDetail = creatorRow.detailText
                                }
                            }
                        }

                        ScrollBar.vertical: KfpsScrollBar { policy: ScrollBar.AsNeeded }
                    }
                }

                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.px(16)
                    visible: root.fm8CreatorConfirmStep === 2

                    GlassPanel {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Theme.px(190)
                        soft: true
                        border.color: Theme.warning

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Theme.px(18)
                            spacing: Theme.px(10)

                            Text {
                                Layout.fillWidth: true
                                text: root.fm8PendingCreator
                                color: Theme.primaryBright
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.px(22)
                                font.weight: Font.Bold
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                            }

                            Text {
                                Layout.fillWidth: true
                                text: root.fm8PendingCreatorDetail
                                color: Theme.muted
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.px(12)
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Please check this twice. After confirmation, KFPS stores only a private hash and will not show this profile name again. If this is wrong, the offline library may hide your own vinyls or include the wrong cached files."
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.px(13)
                        wrapMode: Text.Wrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    Item { Layout.fillHeight: true }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.px(10)

                GhostButton {
                    Layout.preferredWidth: Theme.px(132)
                    text: root.fm8CreatorConfirmStep === 1 ? "Cancel" : "Back"
                    toolTipText: root.fm8CreatorConfirmStep === 1
                                 ? "Cancel this scan without choosing a profile."
                                 : "Return to the FM8 profile list."
                    onClicked: {
                        if (root.fm8CreatorConfirmStep === 1) {
                            cgroupLibraryService.cancelFm8CreatorPrompt()
                            fm8CreatorDialog.close()
                        } else {
                            root.fm8CreatorConfirmStep = 1
                        }
                    }
                }

                Item { Layout.fillWidth: true }

                PrimaryButton {
                    Layout.preferredWidth: Theme.px(root.fm8CreatorConfirmStep === 1 ? 180 : 260)
                    text: root.fm8CreatorConfirmStep === 1 ? "Continue" : "Confirm My Profile"
                    iconName: "check"
                    toolTipText: root.fm8CreatorConfirmStep === 1
                                 ? "Review the selected profile before saving it."
                                 : "Confirm the selected creator is your local FM8 profile."
                    enabled: root.fm8PendingCreator.length > 0
                    onClicked: {
                        if (root.fm8CreatorConfirmStep === 1) {
                            root.fm8CreatorConfirmStep = 2
                        } else if (cgroupLibraryService.confirmFm8Creator(root.fm8PendingCreator)) {
                            fm8CreatorDialog.close()
                        }
                    }
                }
            }
        }
    }
}

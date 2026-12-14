import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0
import "../components"

Item {
    id: root
    anchors.fill: parent
    clip: true

    property string tutorialNotice: ""
    property bool wide: Theme.logical(width) >= 802
    property bool compactHeight: Theme.logical(height) < 720
    readonly property bool headerAlignmentAvailable: root.wide
                                                     && actionCard.width > 0
                                                     && selectedProjectCard.width > 0
    readonly property real headerSourceCenterX: actionCard.x + actionCard.width / 2
    readonly property real headerPreviewCenterX: selectedProjectCard.x + selectedProjectCard.width / 2
    readonly property real headerBannerLeftX: actionCard.x
    readonly property real headerBannerRightX: selectedProjectCard.x + selectedProjectCard.width

    ScrollView {
        id: editorScroll
        anchors.fill: parent
        clip: true
        contentWidth: availableWidth
        contentHeight: editorLayout.height
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        GridLayout {
            id: editorLayout
            width: editorScroll.availableWidth
            // Use the viewport, not implicit sizes from the nested, wrapping layouts.
            readonly property real paneHeight: Theme.px(root.compactHeight ? 520 : 640)
            height: Math.max(root.height, !root.wide && selectedProjectCard.visible
                             ? paneHeight * 2 + rowSpacing : paneHeight)
            columns: root.wide ? 2 : 1
            columnSpacing: Theme.px(12)
            rowSpacing: Theme.px(12)

            HoverCard {
                id: actionCard
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: root.wide ? Theme.px(610) : -1
                Layout.minimumWidth: root.wide ? Theme.px(410) : 0
                Layout.minimumHeight: editorLayout.paneHeight
                padding: Theme.px(root.compactHeight ? 13 : 16)
                strong: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.px(root.compactHeight ? 7 : 10)

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.px(10)

                        Icon {
                            name: "editor"
                            iconSize: Theme.px(30)
                            glow: true
                            Layout.alignment: Qt.AlignVCenter
                        }

                        SectionHeading {
                            Layout.fillWidth: true
                            title: "Vinyl Editor"
                            subtitle: "Resume to check for unsaved work."
                        }

                        GhostButton {
                            objectName: "ResumeEditor"
                            dense: true
                            text: "Resume"
                            enabled: !editorService.launching
                            toolTipText: "Return to the open canvas. On startup the editor checks for unsaved work."
                            onClicked: editorService.activate()
                        }

                        GhostButton {
                            dense: true
                            minimumWidth: Theme.px(82)
                            text: "Folder"
                            iconName: "folder"
                            toolTipText: "Open the editor projects folder."
                            onClicked: editorService.openProjects()
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: width < Theme.px(690) ? 2 : 4
                        columnSpacing: Theme.px(6)
                        rowSpacing: Theme.px(6)

                        PrimaryButton {
                            Layout.fillWidth: true
                            dense: root.compactHeight
                            text: editorService.launching ? "Starting..." : "New Canvas"
                            iconName: "editor"
                            enabled: !editorService.launching
                            toolTipText: "Open a blank vinyl canvas. The same local editor service is reused on later launches."
                            onClicked: editorService.launch()
                        }

                        GhostButton {
                            Layout.fillWidth: true
                            dense: root.compactHeight
                            text: "Import JSON"
                            iconName: "json"
                            enabled: !editorService.launching
                            toolTipText: "Open the editor directly to its JSON browser."
                            onClicked: editorService.launchJsonBrowser()
                        }

                        GhostButton {
                            Layout.fillWidth: true
                            dense: root.compactHeight
                            text: "Refresh"
                            iconName: "refresh"
                            toolTipText: "Scan the saved editor projects folder again."
                            onClicked: editorService.refresh()
                        }

                        GhostButton {
                            Layout.fillWidth: true
                            dense: root.compactHeight
                            text: "Tutorial"
                            iconName: "help"
                            toolTipText: "Reset the first-run editor tutorial, then show it on the next launch."
                            onClicked: {
                                editorService.resetTutorial()
                                root.tutorialNotice = editorService.status
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: editorService.lastError || (editorService.launching ? editorService.status
                              : root.tutorialNotice === editorService.status ? root.tutorialNotice : "")
                        textFormat: Text.PlainText
                        color: editorService.lastError ? Theme.danger : Theme.muted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.px(12)
                        wrapMode: Text.Wrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.px(8)

                        KfpsTextField {
                            id: projectSearch
                            Layout.fillWidth: true
                            dense: root.compactHeight
                            placeholderText: "Search saved projects"
                            toolTipText: "Filter projects by project name or shape count."
                            text: editorService.searchText
                            onTextChanged: editorService.searchText = text
                        }

                        GhostButton {
                            objectName: "RecentProjects"
                            dense: true
                            text: "Recent"
                            selected: editorService.recentOnly
                            toolTipText: selected ? "Show all saved projects." : "Show the eight most recently modified projects."
                            onClicked: editorService.recentOnly = !editorService.recentOnly
                        }

                        Text {
                            text: projects.count
                                  + (projectSearch.text.length > 0 || editorService.recentOnly ? " shown" : " saved")
                            color: Theme.subtle
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.px(9.6)
                            Layout.alignment: Qt.AlignVCenter
                        }
                    }

                    FastListView {
                        id: projects
                        objectName: "SavedEditorProjects"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: Theme.px(root.compactHeight ? 152 : 192)
                        clip: true
                        model: editorService.projectModel
                        spacing: Theme.px(3)

                        Timer {
                            id: thumbnailDelay
                            interval: 180
                            onTriggered: {
                                if (!projects.visible || projects.moving || !projects.count) return
                                const first = projects.indexAt(1, projects.contentY + Theme.px(4))
                                editorService.previewVisibleProjects(Math.max(0, first), Math.ceil(projects.height / Theme.px(root.compactHeight ? 35 : 48)) + 1)
                            }
                        }
                        onVisibleChanged: if (visible) thumbnailDelay.restart()
                        onContentYChanged: thumbnailDelay.restart()
                        onMovementEnded: thumbnailDelay.restart()
                        onCountChanged: thumbnailDelay.restart()
                        onHeightChanged: thumbnailDelay.restart()
                        Connections {
                            target: editorService
                            function onPreviewCompleted() { if (projects.visible) thumbnailDelay.restart() }
                            function onChanged() { if (projects.visible) thumbnailDelay.restart() }
                        }

                        delegate: Item {
                            required property string previewUrl
                            required property string name
                            required property string path
                            required property string modifiedLabel
                            required property string shapeLabel
                            required property int index
                            width: projects.width
                            height: projectRow.implicitHeight

                            Rectangle {
                                anchors.fill: parent
                                visible: path === editorService.selectedPath
                                radius: Theme.framedRadius(Theme.px(6))
                                color: Theme.rowSelectedSurface
                                border.width: Math.max(1, Theme.px(1))
                                border.color: Theme.primary
                            }

                            QuickActionRow {
                                id: projectRow
                                anchors.left: parent.left
                                anchors.right: parent.right
                                dense: root.compactHeight
                                iconName: "editor"
                                thumbnailUrl: previewUrl
                                title: name
                                subtitle: shapeLabel + "  /  " + modifiedLabel
                                toolTipText: "Select " + name + ". Double-clicking opens it immediately."
                                onClicked: editorService.select(index)

                                TapHandler {
                                    acceptedButtons: Qt.LeftButton
                                    onDoubleTapped: {
                                        editorService.select(index)
                                        editorService.launchSelected()
                                    }
                                }
                            }
                        }

                        ScrollBar.vertical: KfpsScrollBar { policy: ScrollBar.AsNeeded }

                        EmptyState {
                            anchors.centerIn: parent
                            visible: projects.count === 0
                            iconName: "editor"
                            title: projectSearch.text.length > 0 ? "No matching projects" : "No saved projects"
                            message: projectSearch.text.length > 0
                                     ? "Clear the search or try another project name."
                                     : "Start a blank canvas or import a JSON, then save it as a project."
                        }
                    }
                }
            }

            HoverCard {
                id: selectedProjectCard
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: root.wide ? Theme.px(800) : -1
                Layout.minimumWidth: root.wide ? Theme.px(362) : 0
                Layout.minimumHeight: editorLayout.paneHeight
                visible: root.wide || !!editorService.selectedPath
                padding: Theme.px(root.compactHeight ? 13 : 16)
                strong: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.px(root.compactHeight ? 7 : 10)

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.px(8)

                        SectionHeading {
                            Layout.fillWidth: true
                            title: editorService.selectedName === "—" ? "Project Preview" : editorService.selectedName
                            subtitle: editorService.selectedPath ? "Modified " + editorService.selectedModified : ""
                        }

                        GhostButton {
                            visible: editorService.selectedPath.length > 0
                            dense: true
                            minimumWidth: Theme.px(72)
                            text: "Clear"
                            iconName: ""
                            toolTipText: "Clear the selected project."
                            onClicked: editorService.clearSelection()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: Theme.px(root.compactHeight ? 172 : 240)
                        radius: Theme.corner(Theme.px(12))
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

                        ArtworkPreviewBackdrop {
                            visible: !!editorService.previewUrl
                            anchors.fill: parent
                            anchors.margins: Theme.px(2)
                        }

                        Image {
                            anchors.fill: parent
                            anchors.margins: Theme.px(14)
                            source: editorService.previewUrl
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            smooth: true
                            mipmap: true
                        }

                        EmptyState {
                            visible: !editorService.previewUrl
                            anchors.centerIn: parent
                            iconName: "editor"
                            title: editorService.previewLoading
                                   ? "Rendering preview..."
                                   : (editorService.selectedPath.length > 0
                                      ? "Preview unavailable"
                                      : "Nothing selected")
                            message: editorService.previewLoading
                                     ? "The project stays selectable while its thumbnail is prepared."
                                     : (editorService.selectedPath.length > 0
                                        ? "The project can still be opened and edited normally."
                                        : "Select a project to preview it here.")
                        }
                    }

                    GlassPanel {
                        Layout.fillWidth: true
                        visible: !!editorService.selectedPath
                        Layout.preferredHeight: detailsRow.implicitHeight + Theme.px(22)
                        soft: true

                        RowLayout {
                            id: detailsRow
                            anchors.fill: parent
                            anchors.margins: Theme.px(11)
                            spacing: Theme.px(12)

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: Theme.px(2)

                                Text {
                                    Layout.fillWidth: true
                                    text: editorService.selectedShapes + (editorService.selectedShapes === "1" ? " editable shape" : " editable shapes")
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(11)
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: editorService.selectedPath
                                    textFormat: Text.PlainText
                                    color: Theme.subtle
                                    font.family: Theme.fontFamily
                                    font.pixelSize: Theme.px(10.5)
                                    elide: Text.ElideMiddle
                                    HoverHandler { id: locationHover }
                                    KfpsToolTip {
                                        visible: locationHover.hovered
                                        text: editorService.selectedPath
                                    }
                                }
                            }

                            PrimaryButton {
                                visible: !!editorService.selectedPath
                            minimumWidth: Theme.px(136)
                                text: editorService.launching ? "Opening..." : "Open Project"
                                iconName: "editor"
                                toolTipText: "Open the selected editable project in the editor window."
                                enabled: editorService.selectedPath.length > 0 && !editorService.launching
                                onClicked: editorService.launchSelected()
                            }
                        }
                    }
                }
            }
        }
    }
}

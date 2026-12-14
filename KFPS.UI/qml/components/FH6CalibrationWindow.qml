import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Layouts 6.7
import QtQuick.Window 6.7
import Kfps.Theme 1.0

Window {
    id: wizard
    objectName: "FH6CalibrationWindow"
    title: "KFPS FH6 Locator Calibrator"
    width: Theme.px(940)
    height: Math.max(minimumHeight, Math.min(Theme.px(720), Screen.desktopAvailableHeight - Theme.px(48)))
    minimumWidth: Theme.px(820)
    minimumHeight: Theme.px(650)
    visible: true
    modality: Qt.NonModal
    color: "#0d0d12"
    onClosing: function(event) {
        event.accepted = false
        Qt.callLater(function() { transferService.closeCalibration() })
    }

    readonly property string phase: transferService.preflightState
    readonly property int step: transferService.calibrationStep
    readonly property var counts: transferService.calibrationCounts
    readonly property int layers: step ? counts[step - 1] : 0
    readonly property bool done: phase === "resume_choice"
    readonly property bool failed: phase === "calibration_failed"
    readonly property bool adminRequired: phase === "admin_required"
    readonly property bool checking: phase === "validating"
    readonly property bool finishing: phase === "uploading"
    readonly property bool ready: phase === "step"
    readonly property bool rejected: transferService.calibrationRetry
    readonly property color accent: "#f05288"
    readonly property color muted: "#b9acbb"
    readonly property color panel: "#17151d"
    readonly property color secondary: "#211b29"
    readonly property color line: "#3f3049"
    readonly property color ink: "#f7f2f7"
    readonly property color success: "#65d5a3"
    readonly property bool compact: height < Theme.px(680) || width < Theme.px(870)

    component Copy: Text {
        Layout.fillWidth: true
        renderType: Text.NativeRendering
        font.family: "Segoe UI"
        font.pixelSize: Theme.px(14)
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        color: wizard.ink
    }
    component Heading: Copy {
        font.pixelSize: Theme.px(15)
        font.weight: Font.DemiBold
    }
    component Action: Button {
        id: action
        property bool primary: false
        property bool quiet: false
        horizontalPadding: Theme.px(15)
        implicitHeight: Theme.px(primary ? 46 : 34)
        hoverEnabled: true
        background: Rectangle {
            color: action.primary ? (action.hovered && action.enabled ? "#ff6b9c" : wizard.accent)
                 : action.hovered && action.enabled ? wizard.line : action.quiet ? wizard.color : wizard.secondary
            opacity: action.enabled ? 1 : 0.55
            border.width: Theme.px(action.visualFocus ? 2 : 0)
            border.color: wizard.ink
        }
        contentItem: Text {
            text: action.text
            color: !action.enabled || action.quiet ? wizard.muted : "white"
            renderType: Text.NativeRendering
            font.family: "Segoe UI"
            font.pixelSize: Theme.px(action.primary ? 15 : 13)
            font.weight: action.primary ? Font.DemiBold : Font.Normal
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: Theme.px(28)
        anchors.rightMargin: Theme.px(28)
        anchors.topMargin: Theme.px(wizard.compact ? 14 : 22)
        anchors.bottomMargin: Theme.px(18)
        spacing: Theme.px(wizard.compact ? 12 : 18)
        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.px(8)
            RowLayout {
                Layout.fillWidth: true
                Heading { text: wizard.title; font.pixelSize: Theme.px(29) }
                Rectangle {
                    color: "#9f2f59"
                    implicitHeight: Theme.px(27)
                    implicitWidth: Theme.px(94)
                    Text {
                        anchors.centerIn: parent
                        text: "READ-ONLY"
                        renderType: Text.NativeRendering
                        font.family: "Segoe UI"
                        font.pixelSize: Theme.px(12)
                        font.weight: Font.DemiBold
                        color: "white"
                    }
                }
            }
            Copy {
                color: wizard.muted
                text: "Six guided checks keep KFPS live import and export compatible after an FH6 update. This tool never writes to the game."
            }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: statusBand.implicitHeight + Theme.px(26)
            color: wizard.panel
            border.color: wizard.line
            ColumnLayout {
                id: statusBand
                anchors.fill: parent
                anchors.margins: Theme.px(13)
                anchors.leftMargin: Theme.px(18)
                spacing: Theme.px(3)
                Heading {
                    objectName: "WizardStatus"
                    text: wizard.done ? "Finished successfully" : wizard.ready && !wizard.rejected
                          ? transferService.preflightDetail : transferService.status
                }
                Copy {
                    font.pixelSize: Theme.px(12)
                    color: wizard.muted
                    text: wizard.adminRequired ? "Windows denied access to FH6. No transfer started."
                          : wizard.done ? "The helper can now be closed." : wizard.failed ? transferService.preflightDetail
                          : "Automatic publication: only the verified profile and game build are shared. Your artwork stays private."
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.px(5)
            Repeater {
                model: wizard.counts
                delegate: Rectangle {
                    required property int index
                    required property int modelData
                    readonly property bool passed: index + 1 < wizard.step || wizard.finishing || (wizard.done && wizard.step === 6)
                    readonly property bool current: !passed && index + 1 === wizard.step
                    Layout.fillWidth: true
                    Layout.preferredWidth: Theme.px(1)
                    implicitHeight: Theme.px(54)
                    color: passed ? wizard.success : current ? wizard.accent : wizard.secondary
                    border.color: passed ? wizard.success : wizard.line
                    Column {
                        anchors.centerIn: parent
                        spacing: Theme.px(2)
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: index + 1
                            renderType: Text.NativeRendering
                            font.family: "Segoe UI"
                            font.pixelSize: Theme.px(12)
                            font.weight: Font.DemiBold
                            color: passed ? wizard.color : current ? "white" : wizard.muted
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: modelData
                            renderType: Text.NativeRendering
                            font.family: "Consolas"
                            font.pixelSize: Theme.px(14)
                            font.bold: true
                            color: passed ? wizard.color : current ? "white" : wizard.ink
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.px(16)
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: Theme.px(510)
                Layout.minimumWidth: Theme.px(390)
                Layout.fillHeight: true
                color: wizard.panel
                border.color: wizard.line
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.px(wizard.compact ? 14 : 20)
                    spacing: Theme.px(wizard.compact ? 6 : 9)
                    Heading {
                        color: wizard.accent
                        text: wizard.adminRequired ? "Windows permissions" : wizard.done ? "Calibration complete" : wizard.failed ? "Calibration stopped"
                              : wizard.finishing ? "All six scans verified" : wizard.step ? "Step " + wizard.step + " of 6" : "Setup check"
                    }
                    Heading {
                        objectName: "WizardCount"
                        font.pixelSize: Theme.px(wizard.compact ? 34 : 40)
                        text: wizard.adminRequired ? "Access required" : wizard.done ? "Published" : wizard.failed ? "Review" : wizard.finishing ? "Finishing"
                              : wizard.step ? wizard.layers + " layers" : "FH6"
                    }
                    Heading {
                        font.pixelSize: Theme.px(16)
                        text: wizard.adminRequired ? "Run just the calibrator as administrator? Windows may show a User Account Control (UAC) prompt for Python."
                              : wizard.done || wizard.failed ? transferService.preflightDetail
                              : wizard.finishing ? "Creating the privacy-safe profile and checking publication..."
                              : wizard.checking ? "Keep the layer count unchanged until this check finishes."
                              : wizard.rejected ? "Check that FH6 shows exactly " + wizard.layers + " layers."
                              : !wizard.step ? "Keep FH6 open on the vinyl editor."
                              : wizard.step === 1 ? "Open the flat, ungrouped 3000-circle template."
                              : "Delete three layers so FH6 shows exactly " + wizard.layers + "."
                    }
                    Copy {
                        objectName: "WizardDetail"
                        color: wizard.rejected ? "#ffc36a" : wizard.muted
                        text: wizard.adminRequired ? "KFPS stays open. You can also close this window and use Game saves."
                              : wizard.done ? "Close this window to return to KFPS." : wizard.failed ? "No live transfer has started."
                              : wizard.rejected ? transferService.preflightDetail
                              : wizard.checking && wizard.step === 1 ? "The first scan finds your template. The next five checks reuse it."
                              : wizard.checking ? "Checking the same template. Stay in the FH6 editor."
                              : wizard.finishing ? "The detailed evidence stays on this PC."
                              : wizard.step === 1 ? "Check that FH6 shows 3000 layers. This first scan takes the longest."
                              : wizard.step ? "Stay on the same template. Do not group it, load another vinyl, or leave the editor."
                              : "The wizard will detect the game automatically."
                    }
                    Action {
                        objectName: "WizardScan"
                        Layout.fillWidth: true
                        Layout.topMargin: Theme.px(6)
                        primary: true
                        enabled: wizard.ready || wizard.adminRequired
                        text: wizard.adminRequired ? "Run calibrator as administrator"
                              : wizard.done ? "Calibration complete" : wizard.failed ? "Calibration stopped"
                              : wizard.finishing ? "Finishing..." : wizard.checking ? "Scanning..."
                              : wizard.ready ? "Scan " + wizard.layers + " layers" : "Checking setup..."
                        onClicked: {
                            if (wizard.adminRequired) transferService.requestAdminCalibration()
                            else transferService.confirmCalibrationStep()
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: Theme.px(4)
                        color: wizard.secondary
                        clip: true
                        Rectangle {
                            id: bar
                            width: parent.width * 0.3
                            height: parent.height
                            color: wizard.accent
                            visible: wizard.checking || wizard.finishing || wizard.phase === "preparing" || wizard.phase === "handoff_check"
                            NumberAnimation on x {
                                running: bar.visible
                                from: -bar.width
                                to: bar.parent.width
                                duration: 1100
                                loops: Animation.Infinite
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                }
            }
            ColumnLayout {
                Layout.minimumWidth: Theme.px(wizard.compact ? 265 : 310)
                Layout.maximumWidth: Layout.minimumWidth
                Layout.fillHeight: true
                spacing: Theme.px(8)
                Heading { text: "Activity" }
                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: Theme.px(1)
                    Layout.preferredHeight: Theme.px(1)
                    contentWidth: availableWidth
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    TextArea {
                        objectName: "WizardActivity"
                        text: transferService.liveLog
                        readOnly: true
                        textFormat: TextEdit.PlainText
                        wrapMode: TextEdit.Wrap
                        padding: Theme.px(10)
                        renderType: Text.NativeRendering
                        font.family: "Consolas"
                        font.pixelSize: Theme.px(12)
                        color: "#d9ceda"
                        background: Rectangle { color: "#09090d" }
                        onTextChanged: cursorPosition = length
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.px(8)
            Action {
                objectName: "WizardResults"
                text: "Open results folder"
                visible: transferService.calibrationResultsReady
                enabled: transferService.calibrationResultsReady
                onClicked: transferService.openCalibrationResults()
            }
            Action {
                objectName: "WizardRestart"
                text: "Start over"
                visible: !wizard.adminRequired
                enabled: wizard.ready || wizard.failed
                onClicked: transferService.restartCalibration()
            }
            Item { Layout.fillWidth: true }
            Action {
                objectName: "WizardClose"
                text: "Close"
                quiet: true
                onClicked: wizard.close()
            }
        }
    }
}

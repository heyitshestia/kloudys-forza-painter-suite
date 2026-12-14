import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0

Popup {
    id: popup
    required property var service
    required property bool pageActive
    readonly property var decision: service.packageModelDecision || ({})
    readonly property bool choosing: decision.state === "choice"
    readonly property var info: (decision.details || ({}))[(decision.choices || [])[source.currentIndex - 1]] || ({})
    readonly property bool needed: pageActive && (choosing || decision.state === "missing")
    onNeededChanged: {
        if (needed) open()
        else close()
    }
    onClosed: if (needed) service.cancelPackageModel()
    anchors.centerIn: parent
    width: Math.min(parent.width - Theme.px(16), Theme.px(380))
    padding: Theme.px(12)
    modal: true
    focus: true
    background: KfpsPopupSurface { surfaceColor: Theme.surfaceRaised }
    contentItem: ColumnLayout {
        spacing: Theme.px(8)
        Text {
            Layout.fillWidth: true
            text: popup.choosing ? "Choose a model source" : "Exact car model missing"
            color: Theme.text
            font.family: Theme.fontFamily
            wrapMode: Text.Wrap
            font.bold: true
        }
        Text {
            Layout.fillWidth: true
            text: popup.choosing ? "Select the local archive for this car." : popup.decision.message || ""
            textFormat: Text.PlainText
            color: Theme.muted
            font.family: Theme.fontFamily
            wrapMode: Text.Wrap
        }
        KfpsComboBox {
            id: source
            toolTipText: "Choose an installation to see its model path before continuing."
            visible: popup.choosing
            Layout.fillWidth: true
            model: ["Choose an archive"].concat((popup.decision.choices || []).map(key => {
                const info = popup.decision.details[key]
                return info ? info.game + " | " + info.year + " | " + key : key
            }))
            labelTextFormat: Text.PlainText
            onModelChanged: currentIndex = 0
        }
        KfpsCheckBox {
            id: remember
            visible: popup.choosing
            text: "Remember for this car"
            toolTipText: "Reuse this source when the same model is available for this car."
            checked: true
        }
        Text {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            visible: popup.choosing && !!popup.info.path
            text: visible ? popup.info.game + " | " + popup.info.year + "\n" + popup.info.path : ""
            textFormat: Text.PlainText
            wrapMode: Text.WrapAnywhere
            color: Theme.muted
            font.family: Theme.fontFamily
        }
        GhostButton {
            Layout.fillWidth: true
            visible: popup.choosing
            text: "Use selected source"
            toolTipText: "Continue with this installation's car model."
            iconName: "source-check"
            enabled: source.currentIndex > 0 && !popup.service.running
            onClicked: popup.service.choosePackageModel(popup.decision.choices[source.currentIndex - 1], remember.checked)
        }
        GhostButton {
            Layout.fillWidth: true
            visible: !popup.choosing
            text: "Link FH6 folder"
            toolTipText: "Choose a local FH6 folder containing the package's exact car model."
            iconName: "folder"
            onClicked: { popup.service.cancelPackageModel(); popup.service.chooseGameFolder() }
        }
        GhostButton {
            Layout.fillWidth: true
            text: "Cancel"
            iconName: "chevron-left"
            toolTipText: "Close without changing the model source for this package."
            onClicked: popup.service.cancelPackageModel()
        }
    }
}

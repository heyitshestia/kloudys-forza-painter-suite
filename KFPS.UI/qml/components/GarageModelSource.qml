import QtQuick 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0

ColumnLayout {
    id: root
    required property var service
    property bool launchBusy: false
    readonly property var choices: service.modelChoices || []
    readonly property var info: (service.modelChoiceDetails || ({}))[choices[picker.currentIndex - 1]] || ({})
    spacing: Theme.px(4)
    enabled: !service.busy && !launchBusy

    GhostButton {
        Layout.fillWidth: true
        visible: root.choices.length === 0
        text: "Review model source"
        toolTipText: "Review which FH6 installation supplies the model for this car."
        iconName: "folder"
        onClicked: root.service.reviewModelSource()
    }
    KfpsComboBox {
        id: picker
        objectName: "garageModelSourcePicker"
        toolTipText: "Choose an installation to see its model path before continuing."
        Layout.fillWidth: true
        visible: root.choices.length > 0
        model: ["Choose a model archive"].concat(root.choices.map(key => {
            const info = root.service.modelChoiceDetails[key]
            return info ? info.game + " | " + info.year + " | " + key : key
        }))
        labelTextFormat: Text.PlainText
        onModelChanged: currentIndex = 0
    }
    KfpsCheckBox {
        id: remember
        visible: picker.visible
        text: "Remember for this car"
        toolTipText: "Reuse this source when the same model is available for this car."
        checked: true
    }
    Text {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        visible: picker.visible && !!root.info.path
        text: visible ? root.info.game + " | " + root.info.year + "\n" + root.info.path : ""
        textFormat: Text.PlainText
        wrapMode: Text.WrapAnywhere
        color: Theme.muted
        font.family: Theme.fontFamily
    }
    GhostButton {
        Layout.fillWidth: true
        visible: picker.visible
        enabled: picker.currentIndex > 0
        text: "Use selected source"
        toolTipText: "Continue with this installation's car model."
        iconName: "source-check"
        onClicked: root.service.chooseModelSource(root.choices[picker.currentIndex - 1], remember.checked)
    }
    GhostButton {
        Layout.fillWidth: true
        visible: picker.visible
        text: "Cancel"
        iconName: "chevron-left"
        toolTipText: "Keep the current model source and return to My Cars."
        onClicked: root.service.cancelModelChoice()
    }
}

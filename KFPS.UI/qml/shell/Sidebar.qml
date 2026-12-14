import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0
import "../components"

Item {
    id: root

    property bool compact: false
    property real railWidth: Theme.px(compact ? Metrics.compactSidebar : Metrics.wideSidebar)
    property bool denseNavigation: Theme.logical(height) < 760
    readonly property bool dashboardNavigation: Theme.chromeMetric("dashboardNavigation", 0) > 0
    property bool dashboardWorkspaceEntered: false
    property bool dashboardVisible: false
    readonly property Item reportTarget: reportIssueButton
    readonly property var navItems: {
        var items = [
            { page: "create", label: "Create", icon: "generate" },
            { page: "outputs", label: "Outputs", icon: "json" },
            { page: "liveries", label: "Garage", icon: "monitor" },
            { page: "community", label: "Community", icon: "heart" },
            { page: "editor", label: "Editor", icon: "editor" },
            { page: "tools", label: "Tools", icon: "tools" },
            { page: "support", label: "Support", icon: "heart" },
            { page: "help", label: "Help", icon: "help" },
            { page: "update", label: "Update", icon: "update" },
            { page: "settings", label: "Settings", icon: "settings" }
        ]
        return items
    }
    signal route(string page)
    signal creditsRequested()
    property int logoTapCount: 0
    property bool insaneActive: false

    function primaryPage(page) {
        if (page === "outputs" || page === "json" || page === "library")
            return "outputs"
        if (page === "community")
            return "community"
        if (page === "liveries")
            return "liveries"
        if (page === "editor")
            return "editor"
        if (page === "tools" || page === "images" || page === "upscaler" || page === "background-remover")
            return "tools"
        if (page === "support")
            return "support"
        if (page === "help" || page === "learn")
            return "help"
        if (page === "update")
            return "update"
        if (page === "settings" || page === "reports")
            return "settings"
        if (page === "credits")
            return "credits"
        return "create"
    }

    function pageIndex(page) {
        var primary = primaryPage(page)
        for (let index = 0; index < navItems.length; ++index) {
            if (navItems[index].page === primary)
                return index
        }
        return 0
    }

    function registerLogoTap() {
        if (!Theme.supporterTheme)
            return
        logoTapReset.restart()
        logoTapCount += 1
        if (logoTapCount >= 10) {
            logoTapCount = 0
            insaneActive = true
            insaneTimer.restart()
        }
    }

    width: railWidth
    clip: true

    GlassPanel {
        visible: Theme.sidebarSurfaceComponentFile.length === 0
        anchors.fill: parent
        radius: Theme.corner(0)
        strong: true
        panelOpacity: 0.97
        border.width: 0
    }

    ThemeSurface {
        anchors.fill: parent
        componentFile: Theme.sidebarSurfaceComponentFile
        surfaceOwner: root
        ownerProperty: "sidebar"
    }

    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: Math.max(1, Theme.px(1))
        color: Theme.border
        opacity: 0.58
    }

    Image {
        visible: Theme.backdropBranchesVisible
        source: visible && Theme.backdropBranchBottomFile.length > 0
                ? assetRoot + "/" + Theme.backdropBranchBottomFile
                : ""
        width: root.width * (root.compact ? 2.6 : 1.95)
        height: root.height * 0.37
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.leftMargin: -width * 0.28
        anchors.bottomMargin: Theme.px(28)
        fillMode: Image.PreserveAspectFit
        opacity: root.compact ? Theme.sidebarCompactBranchOpacity : Theme.sidebarBranchOpacity
        smooth: true
        mipmap: true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: Theme.px(Theme.classicMode ? 8 : 10)
        anchors.rightMargin: Theme.px(Theme.classicMode ? 8 : 10)
        anchors.topMargin: Theme.px(Theme.classicMode ? 5 : 8)
        anchors.bottomMargin: Theme.px(Theme.classicMode ? 8 : 10)
        spacing: Theme.px(Theme.classicMode ? 2 : 4)

        Item {
            id: logoArea
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.sidebarHeaderComponentFile.length > 0
                                   ? Theme.px(Theme.chromeMetric(root.compact || root.denseNavigation ? "compactSidebarHeaderHeight" : "sidebarHeaderHeight", root.compact ? 80 : (root.denseNavigation ? 102 : 128)))
                                   : Theme.px(Theme.classicMode
                                             ? (root.compact ? 62 : 78)
                                             : (Theme.terminalMode
                                             ? (root.compact ? 54 : 64)
                                             : (root.denseNavigation ? (root.compact ? 74 : 82) : (root.compact ? 93 : 102))))
            Layout.minimumHeight: Layout.preferredHeight

            Row {
                id: wideLogoContent
                visible: !root.compact && !Theme.terminalMode && Theme.sidebarHeaderComponentFile.length === 0
                anchors.centerIn: parent
                spacing: Theme.px(10)
                opacity: root.insaneActive ? 0 : 1
                y: root.insaneActive ? Theme.px(8) : 0
                Behavior on opacity { enabled: !Theme.reducedMotion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Behavior on y { enabled: !Theme.reducedMotion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                Rectangle {
                    width: Theme.px(root.denseNavigation ? 48 : 56)
                    height: width
                    radius: Theme.corner(width / 2)
                    color: Theme.angularControlsEnabled ? "transparent" : Theme.logoCapsuleSurface
                    border.width: Theme.angularControlsEnabled ? 0 : Math.max(1, Theme.px(1))
                    border.color: Theme.borderStrong

                    AngularControlFrame {
                        anchors.fill: parent
                        fillColor: Theme.logoCapsuleSurface
                        borderColor: Theme.borderStrong
                        accentColor: Theme.signalSecondary
                        selected: true
                        panelFrame: true
                        cutOverride: Theme.px(10)
                        notchOverride: Theme.px(5)
                    }

                    ThemedLogo {
                        anchors.fill: parent
                        anchors.margins: Theme.px(3)
                        showDial: Theme.logoDialFile.length > 0
                        logoMargin: Theme.px(3)
                    }

                    ClassicBevel { anchors.fill: parent }
                }

                Item {
                    anchors.verticalCenter: parent.verticalCenter
                    width: brandText.implicitWidth
                    height: parent.height

                    Text {
                        id: brandText
                        anchors.centerIn: parent
                        text: "KFPS"
                        color: Theme.classicMode ? Theme.primary : Theme.primaryBright
                        font.family: Theme.displayFamily
                        font.pixelSize: Theme.px(root.denseNavigation ? 21 : 25)
                        font.weight: Font.DemiBold
                        font.letterSpacing: 0
                    }
                }
            }

            Column {
                id: compactLogoContent
                visible: root.compact && !Theme.terminalMode && Theme.sidebarHeaderComponentFile.length === 0
                anchors.centerIn: parent
                spacing: Theme.px(3)
                opacity: root.insaneActive ? 0 : 1
                y: root.insaneActive ? Theme.px(8) : 0
                Behavior on opacity { enabled: !Theme.reducedMotion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Behavior on y { enabled: !Theme.reducedMotion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                Rectangle {
                    width: Theme.px(root.denseNavigation ? 42 : 50)
                    height: width
                    radius: Theme.corner(width / 2)
                    color: Theme.angularControlsEnabled ? "transparent" : Theme.logoCapsuleSurface
                    border.width: Theme.angularControlsEnabled ? 0 : Math.max(1, Theme.px(1))
                    border.color: Theme.borderStrong

                    AngularControlFrame {
                        anchors.fill: parent
                        fillColor: Theme.logoCapsuleSurface
                        borderColor: Theme.borderStrong
                        accentColor: Theme.signalSecondary
                        selected: true
                        panelFrame: true
                        cutOverride: Theme.px(9)
                        notchOverride: Theme.px(4)
                    }

                    ThemedLogo {
                        anchors.fill: parent
                        anchors.margins: Theme.px(3)
                        showDial: Theme.logoDialFile.length > 0
                        logoMargin: Theme.px(3)
                    }

                    ClassicBevel { anchors.fill: parent }
                }

                Text {
                    width: parent.width
                    text: "KFPS"
                    color: Theme.classicMode ? Theme.primary : Theme.primaryBright
                    font.family: Theme.displayFamily
                    font.pixelSize: Theme.px(root.denseNavigation ? 12.5 : 14)
                    font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter
                    anchors.horizontalCenter: parent.horizontalCenter
                }
            }

            Text {
                visible: Theme.supporterTheme
                anchors.centerIn: parent
                width: parent.width - Theme.px(10)
                text: "CREATE INSANE"
                color: Theme.primaryBright
                opacity: root.insaneActive ? 1 : 0
                scale: root.insaneActive ? 1.0 : 0.72
                font.family: Theme.displayFamily
                font.pixelSize: Theme.px(root.compact ? 11.5 : 16)
                font.weight: Font.Black
                font.letterSpacing: 0
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.NoWrap
                elide: Text.ElideRight
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: Theme.px(root.compact ? 8.5 : 11.5)
                Behavior on opacity { enabled: !Theme.reducedMotion; NumberAnimation { duration: 210; easing.type: Easing.OutCubic } }
                Behavior on scale { enabled: !Theme.reducedMotion; NumberAnimation { duration: 210; easing.type: Easing.OutBack } }
            }

            Column {
                visible: Theme.terminalMode
                anchors.centerIn: parent
                width: parent.width - Theme.px(8)
                spacing: Theme.px(3)

                Text {
                    width: parent.width
                    text: root.compact ? "KFPS>" : "C:\\KFPS>"
                    color: Theme.text
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.px(root.compact ? 11 : 17)
                    font.weight: Font.Bold
                    horizontalAlignment: Text.AlignHCenter
                }

                Text {
                    width: parent.width
                    text: "READY"
                    color: Theme.subtle
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.px(root.compact ? 8 : 9.5)
                    horizontalAlignment: Text.AlignHCenter
                }
            }

            ThemeSurface {
                anchors.fill: parent
                componentFile: Theme.sidebarHeaderComponentFile
                surfaceOwner: root
                ownerProperty: "sidebar"
            }

            TapHandler {
                acceptedButtons: Qt.LeftButton
                enabled: Theme.supporterTheme
                onTapped: root.registerLogoTap()
            }

            HoverHandler { id: logoHover }
            KfpsToolTip {
                visible: logoHover.hovered
                text: Theme.terminalMode ? "KFPS command prompt." : "KFPS logo."
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(1, Theme.px(1))
            color: Theme.border
            opacity: 0.55
        }

        ListView {
            id: navList
            objectName: "SidebarNavigationList"
            visible: !root.dashboardNavigation
            enabled: visible
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: root.navItems
            currentIndex: root.pageIndex(appController.currentPage)
            spacing: Theme.terminalMode ? 0 : Theme.px(Theme.classicMode ? 2 : 4)
            boundsBehavior: Flickable.StopAtBounds
            keyNavigationEnabled: true

            delegate: NavButton {
                required property var modelData
                width: ListView.view.width
                height: Math.min(implicitHeight, Math.max(Theme.px(compact ? 38 : 34),
                    Math.floor((navList.height - navList.spacing * (navList.count - 1)) / Math.max(1, navList.count))))
                text: modelData.label
                iconName: modelData.icon
                compact: root.compact
                dense: root.denseNavigation
                active: root.primaryPage(appController.currentPage) === modelData.page
                toolTipText: "Open " + modelData.label + "."
                onClicked: root.route(modelData.page)
            }

            ScrollBar.vertical: KfpsScrollBar {
                policy: navList.contentHeight > navList.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
            }

            onCurrentIndexChanged: Qt.callLater(function () {
                if (currentIndex >= 0)
                    positionViewAtIndex(currentIndex, ListView.Contain)
            })

            Component.onCompleted: Qt.callLater(function () {
                if (currentIndex >= 0)
                    positionViewAtIndex(currentIndex, ListView.Contain)
            })
        }

        Item {
            visible: root.dashboardNavigation
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        GlassPanel {
            Layout.fillWidth: true
            Layout.preferredHeight: footerContent.implicitHeight + Theme.px(root.compact ? 12 : 22)
            Layout.minimumHeight: Layout.preferredHeight
            soft: true

            Column {
                id: footerContent
                anchors.fill: parent
                anchors.margins: Theme.px(root.compact ? 6 : 11)
                spacing: Theme.px(6)

                Text {
                    visible: !root.compact
                    width: parent.width
                    text: Theme.supporterSignatureVisible
                          ? Theme.supporterSignatureText
                          : (supporterService.unlocked
                             ? "Thank you for supporting the project"
                             : "Consider supporting the project")
                    color: Theme.classicMode ? Theme.text : Theme.primaryBright
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.px(Theme.supporterSignatureVisible ? 11.2 : 10.2)
                    font.weight: Theme.supporterSignatureVisible ? Font.DemiBold : Font.DemiBold
                    font.italic: Theme.supporterSignatureVisible
                    fontSizeMode: Text.FixedSize
                    minimumPixelSize: Theme.px(8.2)
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    lineHeight: 0.94
                    lineHeightMode: Text.ProportionalHeight
                    elide: Text.ElideNone
                }

                Text {
                    visible: !root.compact && Theme.supporterSignatureVisible
                    width: parent.width
                    text: Theme.activeThemeName
                    color: Theme.subtle
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.px(10.2)
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }

                GhostButton {
                    objectName: "SidebarCreditsButton"
                    visible: !root.dashboardNavigation
                    anchors.horizontalCenter: parent.horizontalCenter
                    dense: true
                    text: "Credits"
                    iconName: root.compact ? "" : "heart"
                    accentText: appController.currentPage === "credits"
                    minimumWidth: Math.min(parent.width, Theme.px(root.compact ? 78 : 88))
                    maximumTextWidth: Theme.px(root.compact ? 58 : 64)
                    textPixelSize: Theme.px(9.6)
                    toolTipText: "Open the full credits and acknowledgements page."
                    onClicked: root.creditsRequested()
                }

                SupportReportButton {
                    id: reportIssueButton
                    width: parent.width
                    compact: root.compact
                }
            }
        }
    }

    Timer {
        id: logoTapReset
        interval: 1600
        repeat: false
        onTriggered: root.logoTapCount = 0
    }

    Timer {
        id: insaneTimer
        interval: 5000
        repeat: false
        onTriggered: root.insaneActive = false
    }
}

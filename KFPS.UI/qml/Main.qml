import QtQuick 6.7
import QtQuick.Controls 6.7
import QtQuick.Layouts 6.7
import Kfps.Theme 1.0
import "shell"
import "components"

ApplicationWindow {
    id: window

    width: Metrics.launchWidth
    height: Metrics.launchHeight
    minimumWidth: Metrics.minWidth
    minimumHeight: Metrics.minHeight
    visible: false
    readonly property bool pageLoading: visible && visibility !== Window.Minimized && pageLoader.visible
                                        && (pageLoader.currentLoader.status === Loader.Loading
                                            || (pageLoader.currentPage === "liveries" && !!pageLoader.item
                                                && pageLoader.item.garageLoading))
    color: Theme.backgroundA
    readonly property bool instrumentInterface: Theme.chromeMetric("instrumentInterface", 0) > 0
    readonly property Item supportReportTarget: instrumentConsole.item ? instrumentConsole.item.reportTarget : sidebar.reportTarget
    readonly property bool dashboardNavigationVisible: Theme.chromeMetric("dashboardNavigation", 0) > 0 && sidebar.dashboardVisible
    title: dashboardNavigationVisible ? "KFPS - Main Menu" : appController.windowTitle
    flags: Qt.Window | Qt.FramelessWindowHint
    readonly property bool inWorkspace: typeof workspaceHosted !== "undefined" && workspaceHosted
    readonly property var workspaceColors: ({background: Theme.backgroundA.toString(), surface: Theme.surface.toString(),
        text: Theme.text.toString(), border: Theme.border.toString(), accent: Theme.primary.toString(),
        accentText: Theme.primaryText.toString(), font: Theme.fontFamily, fontSize: Theme.textSize(13)})
    Loader {
        id: calibrationWindow
        active: !!transferService.calibrationOpen
        source: "components/FH6CalibrationWindow.qml"
        onStatusChanged: {
            if (status === Loader.Error) transferService.cancelPreflight()
        }
    }

    property string pendingSetting: ""
    function focusPendingSetting() {
        if (pendingSetting && appController.currentPage === "settings" && pageLoader.item
                && typeof pageLoader.item.focusSetting === "function") {
            pageLoader.item.focusSetting(pendingSetting)
            pendingSetting = ""
        }
    }
    Connections {
        target: typeof workspaceTools !== "undefined" ? workspaceTools : null
        function onSettingRequested(key) {
            window.pendingSetting = key
            Qt.callLater(window.focusPendingSetting)
        }
    }

    FontLoader {
        id: windows94Font
        source: "../assets/fonts/windows94/W95FA.otf"
    }

    FontLoader {
        id: themeUiFont
        source: Theme.uiFontFile.length > 0 ? "../assets/" + Theme.uiFontFile : ""
    }

    FontLoader {
        id: themeDisplayFont
        source: Theme.displayFontFile.length > 0 ? "../assets/" + Theme.displayFontFile : ""
    }

    FontLoader {
        id: themeMonoFont
        source: Theme.monoFontFile.length > 0 ? "../assets/" + Theme.monoFontFile : ""
    }

    ActivityStartup {
        service: activityService
        ready: window.visible && window.visibility !== Window.Minimized && !screenshotMode
    }

    onActiveChanged: {
        if (active) {
            supporterService.refresh()
        }
    }

    readonly property bool communityReviewPage: ((typeof communityPreviewMode !== "undefined" && communityPreviewMode)
                                               || (typeof communityGalleryMode !== "undefined" && communityGalleryMode)) && appController.currentPage === "community"
    property bool compactSidebar: Theme.logical(width) < 1240
    property bool shortWindow: Theme.logical(height) < 760
    property bool compactHeader: Theme.logical(width) < 1280
    property real sidebarWidth: Theme.px(Theme.chromeMetric(compactSidebar ? "compactSidebar" : "wideSidebar", compactSidebar ? Metrics.compactSidebar : Metrics.wideSidebar))
    property real headerHeight: Theme.px(communityReviewPage ? 40 : (shortWindow ? Metrics.compactHeaderHeight : Metrics.headerHeight))
    property real consoleExpandedHeight: Theme.px(shortWindow ? Metrics.compactConsoleHeight : Metrics.consoleHeight)
    property real consoleHeight: settings.consoleCollapsed
                                 ? Theme.px(Metrics.consoleCollapsedHeight)
                                 : consoleExpandedHeight
    property Item glassBackdropSource: backdropLayer
    property bool updateAutoOpened: false

    Binding { target: Theme; property: "reducedMotion"; value: settings.reducedMotion }
    Binding { target: Theme; property: "ambientMotion"; value: settings.ambientMotion }
    Binding { target: Theme; property: "glassEffects"; value: settings.glassEffects }
    Binding { target: Theme; property: "terminalGreenText"; value: settings.terminalGreenText }
    Binding {
        target: Theme
        property: "classicFontFamily"
        value: windows94Font.status === FontLoader.Ready
               ? windows94Font.name
               : (Qt.platform.os === "windows" ? "Microsoft Sans Serif" : "sans-serif")
    }
    Binding {
        target: Theme
        property: "loadedUiFontFamily"
        value: themeUiFont.status === FontLoader.Ready ? themeUiFont.name : ""
    }
    Binding {
        target: Theme
        property: "loadedDisplayFontFamily"
        value: themeDisplayFont.status === FontLoader.Ready ? themeDisplayFont.name : ""
    }
    Binding {
        target: Theme
        property: "loadedMonoFontFamily"
        value: themeMonoFont.status === FontLoader.Ready ? themeMonoFont.name : ""
    }
    Binding { target: Theme; property: "themeName"; value: settings.theme }
    Binding { target: Theme; property: "supporterUnlocked"; value: supporterService.unlocked || themePreviewUnlocked }

    Connections {
        target: versionService
        function onChanged() {
            if (versionService.updateAvailable && !window.updateAutoOpened) {
                window.updateAutoOpened = true
                appController.navigate("update")
            } else if (!versionService.updateAvailable) {
                window.updateAutoOpened = false
            }
        }
    }

    ThemedBackdrop {
        id: backdropLayer
        anchors.fill: parent
    }

    ThemedForeground {
        anchors.fill: parent
        z: 180
    }

    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.width: Math.max(1, Theme.px(1))
        border.color: Theme.appBorder
        z: 200
    }

    ClassicBevel {
        anchors.fill: parent
        z: 201
    }

    Column {
        anchors.fill: parent
        anchors.leftMargin: Theme.px(Theme.chromeMetric(window.shortWindow || window.compactSidebar ? "compactLeftInset" : "leftInset", 0))
        anchors.rightMargin: Theme.px(Theme.chromeMetric(window.shortWindow || window.compactSidebar ? "compactRightInset" : "rightInset", 0))
        anchors.bottomMargin: Theme.px(Theme.chromeMetric(window.shortWindow || window.compactSidebar ? "compactBottomInset" : "bottomInset", 0))
        spacing: 0

        AppTitleBar {
            id: titleBar
            width: parent.width
            window: window
            z: 50
            visible: !window.inWorkspace
            height: window.inWorkspace ? 0 : Theme.px(Theme.chromeMetric(window.shortWindow || window.compactSidebar ? "compactTitleHeight" : "titleHeight", Theme.classicMode ? 30 : Metrics.titleHeight))
        }

        Item {
            objectName: "ApplicationBody"
            width: parent.width
            height: parent.height - titleBar.height

            Sidebar {
                id: sidebar
                visible: !dashboardVisible && !window.instrumentInterface
                enabled: visible
                compact: window.compactSidebar || Theme.chromeMetric("dashboardNavigation", 0) > 0
                railWidth: window.sidebarWidth
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                onRoute: page => { dashboardWorkspaceEntered = true; appController.navigate(page) }
                onCreditsRequested: { dashboardWorkspaceEntered = true; appController.navigate("credits") }
                z: 10
            }

            Item {
                id: workspace
                objectName: "ApplicationWorkspace"
                visible: !sidebar.dashboardVisible
                enabled: visible
                anchors.left: window.instrumentInterface ? parent.left : sidebar.right
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom

                Rectangle {
                    anchors.fill: parent
                    color: Theme.classicMode ? Theme.surface : "transparent"
                    z: -1
                }
                property real controlsTopMargin: announcementTicker.visible || joinServerButton.visible
                                                 ? Theme.px(window.shortWindow ? 42 : 54)
                                                 : Theme.px(window.shortWindow ? 10 : 16)
                readonly property bool pageHeaderAlignmentAvailable: Boolean(pageLoader.item && pageLoader.item.headerAlignmentAvailable)
                readonly property real headerSafeMargin: Theme.px(14)
                readonly property real headerRightReserve: headerControls.visible
                                                           ? headerControls.width + Theme.px(30)
                                                           : 0
                readonly property real headerRightLimit: Math.max(
                    headerSafeMargin,
                    width - headerRightReserve - headerSafeMargin
                )
                // Use the centered Update-card width as one shell-level status
                // geometry. Page and subtab layouts cannot resize the ticker.
                readonly property real headerReferenceWidth: Math.min(
                    Theme.px(1180),
                    Math.max(Theme.px(320), pageLoader.width - Theme.px(40))
                )
                readonly property real headerReferenceX: workspaceLayout.x
                                                         + pageLoader.x
                                                         + (pageLoader.width - headerReferenceWidth) / 2
                readonly property real headerReferenceAvailableWidth: Math.max(
                    Theme.px(1),
                    Math.min(headerReferenceWidth, headerRightLimit - headerReferenceX)
                )
                readonly property real headerBannerWidth: Math.max(
                    Theme.px(window.compactHeader ? 420 : 540),
                    headerReferenceAvailableWidth
                )
                readonly property real headerBannerX: Theme.clamp(
                    headerReferenceX,
                    Theme.px(12),
                    Math.max(Theme.px(12), width - headerBannerWidth - Theme.px(12))
                )
                readonly property bool createHeaderAlignmentAvailable: Theme.logical(pageLoader.width) >= 1180
                                                                       && createReferenceSource.width > 0
                                                                       && createReferencePreview.width > 0
                readonly property real createHeaderSourceCenterX: createHeaderReference.x
                                                                  + createReferenceSource.x
                                                                  + createReferenceSource.width / 2
                readonly property real createHeaderPreviewCenterX: createHeaderReference.x
                                                                   + createReferencePreview.x
                                                                   + createReferencePreview.width / 2

                function pageHeaderX(name, fallback) {
                    if (!pageHeaderAlignmentAvailable)
                        return fallback
                    var item = pageLoader.item
                    if (!item || item[name] === undefined)
                        return fallback
                    var value = Number(item[name])
                    if (!isFinite(value))
                        return fallback
                    return workspaceLayout.x + pageLoader.x + value
                }

                function centeredHeaderX(centerX, itemWidth) {
                    return Theme.clamp(centerX - itemWidth / 2,
                                       headerSafeMargin,
                                       Math.max(headerSafeMargin, width - headerRightReserve - itemWidth - headerSafeMargin))
                }

                // Keep header pills on the same three-column geometry as Create,
                // independent of whichever page is currently loaded.
                GridLayout {
                    id: createHeaderReference
                    x: workspaceLayout.x + pageLoader.x
                    y: -height
                    width: pageLoader.width
                    height: 1
                    columns: 3
                    columnSpacing: Theme.px(12)
                    rowSpacing: 0
                    enabled: false

                    Item {
                        id: createReferenceSource
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: Theme.px(390)
                        Layout.minimumWidth: Theme.px(350)
                    }

                    Item {
                        id: createReferencePreview
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: Theme.px(610)
                        Layout.minimumWidth: Theme.px(460)
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: Theme.px(380)
                        Layout.minimumWidth: Theme.px(330)
                    }
                }

                GhostButton {
                    id: joinServerButton
                    visible: !window.instrumentInterface
                    objectName: "JoinSupportServer"
                    text: "Join the server"
                    iconName: "heart"
                    dense: true
                    height: announcementTicker.height
                    textPixelSize: Theme.px(window.compactHeader ? 9.4 : 10.2)
                    anchors.top: parent.top
                    anchors.topMargin: Theme.px(window.shortWindow ? 7 : 9)
                    x: window.communityReviewPage ? workspaceLayout.x : workspace.headerBannerX + Theme.px(5)
                    z: 24
                    toolTipText: "Join the KFPS Support Discord server."
                    onClicked: reportService.openDiscord()
                }

                AnnouncementTicker {
                    id: announcementTicker
                    compact: window.communityReviewPage || window.compactHeader
                    visible: settings.liveStatusVisible && !window.instrumentInterface
                    anchors.top: parent.top
                    anchors.topMargin: Theme.px(window.shortWindow ? 7 : 9)
                    x: joinServerButton.x + joinServerButton.width + Theme.px(8)
                    width: Math.max(Theme.px(1), window.communityReviewPage
                                   ? parent.width - x - Theme.px(14)
                                   : workspace.headerBannerWidth - joinServerButton.width - Theme.px(18))
                    z: 24
                }

                HeaderControls {
                    id: headerControls
                    visible: !window.communityReviewPage && !window.instrumentInterface
                    compact: window.compactHeader
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.topMargin: Theme.px(window.shortWindow ? 10 : 16)
                    anchors.rightMargin: Theme.px(16)
                    z: 20
                }

                VersionPill {
                    id: versionPill
                    visible: !window.communityReviewPage && !window.instrumentInterface
                    compact: window.compactHeader
                    anchors.top: parent.top
                    anchors.topMargin: workspace.controlsTopMargin
                    x: workspace.createHeaderAlignmentAvailable
                       ? workspace.centeredHeaderX(workspace.createHeaderPreviewCenterX, width)
                       : Math.max(Theme.px(14), (window.width - width) / 2 - workspace.x)
                    z: 20
                }

                SupporterPill {
                    visible: supporterService.unlocked && !window.communityReviewPage && !window.instrumentInterface
                    compact: window.compactHeader
                    anchors.top: parent.top
                    anchors.topMargin: workspace.controlsTopMargin + Theme.px(2)
                    x: workspace.createHeaderAlignmentAvailable
                       ? workspace.centeredHeaderX(workspace.createHeaderSourceCenterX, width)
                       : Math.max(
                             Theme.px(14),
                             Math.min(
                                 versionPill.x - width - Theme.px(14),
                                 Math.max(Theme.px(14), (versionPill.x - width) / 2)
                             )
                         )
                    z: 20
                }

                ColumnLayout {
                    id: workspaceLayout
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: Theme.terminalMode ? 0 : Theme.px(Theme.chromeMetric("workspaceLeftInset", 12))
                    anchors.rightMargin: Theme.terminalMode ? 0 : Theme.px(Theme.chromeMetric("workspaceRightInset", 14))
                    anchors.topMargin: window.instrumentInterface ? Theme.px(Theme.chromeMetric("workspaceTopInset", window.shortWindow ? 70 : 86)) : window.headerHeight
                    anchors.bottomMargin: Theme.terminalMode ? 0 : Theme.px(Theme.chromeMetric("workspaceBottomInset", 11))
                    spacing: Theme.terminalMode ? 0 : Theme.px(10)

                    CachedPageHost {
                        id: pageLoader
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: Theme.px(100)
                        clip: true
                        currentPage: appController.currentPage
                        transform: Translate {
                            x: pageTransition.contentOffsetX
                            y: pageTransition.contentOffsetY
                        }

                        onPageLoaded: function(page, item) {
                            Qt.callLater(window.focusPendingSetting)
                            if (page === currentPage && pageTransition.replayOnContentReady && !pageTransition.suppressed)
                                pageTransition.play()
                        }

                        onCurrentPageChanged: {
                            // Never obscure a ready page. A rapid sequence gets one
                            // themed transition, not a new animation for every click.
                            if (Theme.reducedMotion || !Theme.pageTransitionComponentFile)
                                return
                            pageTransition.suppressed = navigationQuiet.running
                            navigationQuiet.restart()
                            if (!pageTransition.suppressed)
                                pageTransition.play()
                        }

                        Timer {
                            id: navigationQuiet
                            interval: 300
                        }
                    }

                    BottomPanel {
                        id: bottom
                        visible: appController.showBottomPanel
                        Layout.fillWidth: true
                        Layout.preferredHeight: visible ? window.consoleHeight : 0
                        Layout.minimumHeight: visible ? window.consoleHeight : 0
                        mode: appController.bottomMode
                        collapsed: settings.consoleCollapsed
                        onToggle: settings.consoleCollapsed = !settings.consoleCollapsed
                    }
                }

                ThemedPageTransition {
                    id: pageTransition
                    anchors.fill: parent
                    z: 140
                }
            }

            Loader {
                id: instrumentConsole
                anchors.fill: parent
                active: window.instrumentInterface
                source: Theme.workspaceConsoleComponentFile
                z: 30
            }
        }
    }

    WindowResizeFrame {
        anchors.fill: parent
        window: window
        z: 1000
    }

    FeatureWelcomeOverlay {
        id: featureWelcome
        targetItem: window.supportReportTarget
        onUpscalerRequested: appController.navigate("upscaler")
    }

    SupportReportRecovery { targetItem: window.supportReportTarget }

    CommunityWelcomeOverlay {
        id: communityWelcome
        targetItem: instrumentConsole.item ? instrumentConsole.item.joinTarget : joinServerButton
        onJoinRequested: reportService.openDiscord()
    }

    BackgroundRemoverWelcomeOverlay {
        id: backgroundRemoverWelcome
        onOpenRequested: appController.navigate("background-remover")
    }

    DcinsideKoreanWelcomeOverlay {
        id: dcinsideKoreanWelcome
    }

    ReleaseAnnouncement {
        id: releaseAnnouncement
        service: releaseAnnouncementService
        ready: window.visible && window.visibility !== Window.Minimized && !screenshotMode
        blocked: featureWelcome.visible || communityWelcome.visible
                 || backgroundRemoverWelcome.visible || dcinsideKoreanWelcome.visible
    }

    Timer {
        interval: 700
        running: window.visible && !screenshotMode && !releaseAnnouncement.visible && !settings.supportUpscalerNoticeAcknowledged
        repeat: false
        onTriggered: featureWelcome.open()
    }

    Timer {
        interval: 700
        running: window.visible && !screenshotMode && !releaseAnnouncement.visible
                 && settings.supportUpscalerNoticeAcknowledged && !featureWelcome.visible
                 && !settings.communityJoinNoticeAcknowledged && !communityWelcome.visible
        repeat: false
        onTriggered: communityWelcome.open()
    }

    Timer {
        id: backgroundRemoverNoticeTimer
        interval: 700
        running: window.visible && !screenshotMode && !releaseAnnouncement.visible
                 && settings.supportUpscalerNoticeAcknowledged && !featureWelcome.visible
                 && settings.communityJoinNoticeAcknowledged && !communityWelcome.visible
                 && !settings.backgroundRemoverNoticeAcknowledged && !backgroundRemoverWelcome.visible
        repeat: false
        onTriggered: backgroundRemoverWelcome.open()
    }

    Timer {
        interval: 700
        running: window.visible && !screenshotMode && !releaseAnnouncement.visible && settings.koreanDisplayLanguage
                 && settings.supportUpscalerNoticeAcknowledged && !featureWelcome.visible
                 && settings.communityJoinNoticeAcknowledged && !communityWelcome.visible
                 && settings.backgroundRemoverNoticeAcknowledged && !backgroundRemoverWelcome.visible
                 && !settings.dcinsideKoreanNoticeAcknowledged && !dcinsideKoreanWelcome.visible
        repeat: false
        onTriggered: dcinsideKoreanWelcome.open()
    }
}

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Kfps.Theme 1.0
import "../components" as C

Item {
    id: root
    objectName: "CommunityPreviewPage"
    anchors.fill: parent
    clip: true
    readonly property bool liveMode: typeof communityGalleryMode !== "undefined" && communityGalleryMode
    readonly property var features: liveMode && preview.features ? preview.features : ({})
    readonly property bool discovery: preview.scope === "Browse" && !!features.discovery
    readonly property string language: preview.language
    function ui(en, ko) { return root.language === "ko" ? ko : en }
    function openCreator(name) { preview.viewCreator(name); creatorDialog.open() }
    function openArtworkImage() { imageDialog.photoIndex = 0; imageDialog.open() }
    function syncViewActive(active) {
        if (root.liveMode && typeof preview !== "undefined" && preview
                && typeof preview.setViewActive === "function")
            preview.setViewActive(active)
    }
    Component.onCompleted: syncViewActive(visible)

        ColumnLayout {
            anchors.fill: parent; spacing: Theme.px(6)
            RowLayout {
                Layout.fillWidth: true; spacing: Theme.px(8)
                PreviewText { text: root.ui("Community", "커뮤니티"); textSize: Theme.px(18); textWeight: Font.DemiBold; Layout.rightMargin: Theme.px(8) }
                C.KfpsTextField {
                    id: search
                    objectName: "CommunitySearch"
                    maximumLength: 100
                    font.pixelSize: Math.round(Theme.px(14))
                    renderType: TextInput.CurveRendering
                    dense: true
                    implicitHeight: Math.round(Theme.px(36))
                    Layout.fillWidth: true
                    placeholderText: root.features.structured_search ? root.ui("Search artwork, #tags and @creators", "작품, #태그 및 @작성자 검색") : root.ui("Search artwork, tags or creators", "작품, 태그, 작성자 검색")

                    // Keep the editable draft independent of unrelated service notifications.
                    readonly property string appliedQuery: preview.filters.search
                    property bool ready: false
                    function resetQuery(value) {
                        searchTimer.stop()
                        if (text !== value || inputMethodComposing) {
                            if (activeFocus && inputMethodComposing) Qt.inputMethod.reset()
                            text = value
                        }
                    }
                    function submitQuery() {
                        searchTimer.stop()
                        if (!inputMethodComposing && text !== appliedQuery)
                            preview.filter("search", text)
                    }
                    onAppliedQueryChanged: if (ready) resetQuery(appliedQuery)
                    Component.onCompleted: { ready = true; resetQuery(appliedQuery) }
                    onTextEdited: if (!inputMethodComposing) searchTimer.restart()
                    onInputMethodComposingChanged: {
                        if (inputMethodComposing) searchTimer.stop()
                        else if (text !== appliedQuery) searchTimer.restart()
                    }
                    onAccepted: submitQuery()
                    Connections {
                        target: preview
                        function onSearchReset(value) { search.resetQuery(value) }
                    }
                }
                Timer { id: searchTimer; interval: 300; onTriggered: search.submitQuery() }
                PreviewPrimaryButton { objectName: "OpenUpload"; dense: true; text: root.ui("Upload artwork", "작품 업로드"); iconName: "arrow-up"; enabled: preview.authenticated && preview.policyReady; onClicked: { uploadDialog.revision = false; uploadDialog.open() } }
                PreviewButton { objectName: "OwnProfile"; Layout.maximumWidth: Theme.px(170); text: preview.username ? "@" + preview.username : root.ui("Profile", "프로필"); enabled: preview.authenticated; onClicked: root.openCreator(preview.username) }
                PreviewButton {
                    objectName: "CommunityAccount"
                    visible: root.liveMode
                    text: communityService.authenticated ? root.ui("Account", "계정") : root.ui("Sign in with GitHub", "GitHub로 로그인")
                    onClicked: accountDialog.open()
                    C.AttentionPulse {
                        objectName: "CommunitySignInAttention"
                        active: root.liveMode && !communityService.authenticated
                                && !communityService.authenticationInProgress && !accountDialog.visible
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.divider }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
                ColumnLayout {
                    Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.fillHeight: true; Layout.rightMargin: Theme.px(10); spacing: Theme.px(6)
                    Flow {
                        Layout.fillWidth: true; spacing: Theme.px(4)
                        Repeater {
                            model: [{key:"Featured", label:root.ui("Featured", "추천 작품")}, {key:"Browse",label:root.ui("Browse", "둘러보기")}, {key:"Timed Releases",label:root.ui("Timed Releases", "기간 한정")}, {key:"Livery",label:root.ui("Livery", "리버리")}, {key:"Supporters",label:preview.policyMode === "verified_v1" ? root.ui("Verified", "Verified 전용") : root.ui("Supporters", "서포터 전용")}, {key:"Favorites",label:root.ui("Favorites", "즐겨찾기")}, {key:"Following",label:root.ui("Following", "팔로잉")}]
                            delegate: PreviewButton { required property var modelData; objectName: "Scope:" + modelData.key; text: modelData.label; selected: preview.scope === modelData.key; enabled: ["Featured", "Browse", "Timed Releases", "Livery", "Supporters"].indexOf(modelData.key) >= 0 || preview.authenticated; onClicked: preview.filter("scope", modelData.key) }
                        }
                        PreviewButton { objectName: "Scope:My uploads"; text: root.ui("My uploads", "내 업로드"); selected: preview.scope === "My uploads"; enabled: preview.authenticated; onClicked: preview.filter("scope", "My uploads") }
                        PreviewButton { objectName: "ClearCreator"; visible: !!preview.filters.creator; text: "@" + preview.filters.creator + " [x]"; hint: root.ui("Show all creators", "모든 작성자 보기"); onClicked: preview.filter("creator", "") }
                        PreviewButton { iconName: "refresh"; hint: root.ui("Refresh", "새로고침"); onClicked: preview.refresh() }
                        PreviewButton {
                            objectName: "ClearFilters"
                            readonly property var f: preview.filters
                            visible: root.liveMode && (!!f.search || !!f.creator || f.game !== "All" || f.category !== "All" ||
                                f.classification !== "All" || (f.kind !== "All" && preview.scope !== "Livery") ||
                                (f.supporters && preview.scope !== "Supporters"))
                            text: root.ui("Clear filters", "필터 초기화")
                            onClicked: preview.clearFilters()
                        }
                        C.KfpsCheckBox { id: supporterFilter; font.pixelSize: Math.round(Theme.px(12)); dense: true; crispText: true; text: preview.policyMode === "verified_v1" ? root.ui("Verified only", "Verified 전용") : root.ui("Supporters only", "서포터 전용"); checked: preview.filters.supporters; onToggled: preview.filterSupporters(checked) }
                        PreviewText { text: (root.liveMode ? preview.totalCount : preview.rows.length) + root.ui(" artworks", "개 작품"); height: supporterFilter.height; verticalAlignment: Text.AlignVCenter; textSize: Theme.px(11); color: Theme.muted }
                    }
                    CommunityAccess { visible: preview.scope === "My uploads" || !preview.policyReady; Layout.fillWidth: true; accessService: preview; ui: root.ui }
                    Flow {
                        visible: preview.scope === "My uploads" && preview.claimsEnabled
                        Layout.fillWidth: true; spacing: Theme.px(6)
                        C.KfpsCheckBox { objectName: "OwnClaimsView"; dense: true; text: root.ui("Original vinyl claims (including past uploads)", "원본 비닐 확인 (이전 업로드 포함)"); checked: preview.claimsView; onToggled: preview.setClaimsView(checked) }
                        PreviewButton { objectName: "ReviewClaims"; text: root.ui("Review claims", "확인 요청 검토") + " (" + preview.claimSelection.length + "/10)"; enabled: preview.claimSelection.length > 0 || preview.claimResults.length > 0; onClicked: claimsDialog.open() }
                    }
                    Flow {
                        visible: root.discovery
                        Layout.fillWidth: true; spacing: Theme.px(4)
                        PreviewButton {
                            objectName: "RecentlyUploaded"; text: root.ui("Recently uploaded", "최신 업로드")
                            selected: preview.filters.sort === "Newest"; onClicked: preview.filter("sort", "Newest")
                        }
                        PreviewButton {
                            objectName: "Trending"; text: root.ui("Trending", "인기 급상승")
                            hint: root.ui("Most downloaded in the last 14 complete days", "지난 14일간 다운로드가 가장 많은 작품")
                            selected: preview.filters.sort === "Trending"; onClicked: preview.filter("sort", "Trending")
                        }
                        PreviewButton {
                            objectName: "RisingCreators"; text: root.ui("Rising creators", "떠오르는 작성자")
                            hint: root.ui("One pick per creator gaining downloads over the previous 14 days", "이전 14일보다 다운로드가 증가한 작성자별 대표 작품")
                            selected: preview.filters.sort === "Rising creators"; onClicked: preview.filter("sort", "Rising creators")
                        }
                    }
                    GridLayout {
                        objectName: "GalleryFilters"
                        Layout.preferredWidth: gallery.columns * gallery.cellWidth - Theme.px(10)
                        Layout.minimumWidth: Layout.preferredWidth
                        Layout.maximumWidth: Layout.preferredWidth
                        columns: gallery.columns; columnSpacing: Theme.px(10); rowSpacing: Theme.px(6)
                        uniformCellWidths: true
                        PreviewComboBox { objectName: "KindFilter"; dense: true; Layout.fillWidth: true; model: [root.ui("All artwork", "모든 작품"), root.ui("Vinyls", "비닐"), root.ui("Liveries", "리버리")]; currentIndex: ["All", "vinyl", "livery"].indexOf(preview.filters.kind); onActivated: preview.filter("kind", ["All", "vinyl", "livery"][currentIndex]) }
                        PreviewComboBox { dense: true; Layout.fillWidth: true; model: [root.ui("All games", "모든 게임"), "FH4", "FH5", "FH6", "FM8"]; currentIndex: ["All", "FH4", "FH5", "FH6", "FM8"].indexOf(preview.filters.game); onActivated: preview.filter("game", currentIndex === 0 ? "All" : currentText) }
                        PreviewComboBox { dense: true; Layout.fillWidth: true; property var keys: ["All", "Characters", "Logos", "Motorsport", "Patterns", "Original Artwork", "Gaming", "Abstract", "Humor", "Other"]; model: [root.ui("All categories", "모든 분류"), root.ui("Characters", "캐릭터"), root.ui("Logos", "로고"), root.ui("Motorsport", "모터스포츠"), root.ui("Patterns", "패턴"), root.ui("Original Artwork", "창작 작품"), root.ui("Gaming", "게임"), root.ui("Abstract", "추상"), root.ui("Humor", "유머"), root.ui("Other", "기타")]; currentIndex: keys.indexOf(preview.filters.category); onActivated: preview.filter("category", keys[currentIndex]) }
                        PreviewComboBox {
                            objectName: "GallerySort"; dense: true; Layout.fillWidth: true
                            visible: !root.liveMode || preview.scope !== "Featured"
                            property var keys: ["Newest", "Top rated", "Most downloaded", "Name"]
                            model: [root.ui("Newest", "최신순"), root.ui("Top rated", "평점순"), root.ui("Most downloaded", "다운로드순"), root.ui("Name", "이름순")]
                            currentIndex: keys.indexOf(preview.filters.sort)
                            displayText: root.discovery && currentIndex <= 0 ? root.ui("Other sorting", "기타 정렬") : currentText
                            onActivated: preview.filter("sort", keys[currentIndex])
                        }
                        PreviewComboBox { Layout.fillWidth: true; dense: true; model: [root.ui("All methods", "모든 제작 방식"), root.ui("Handmade", "수작업"), root.ui("Toolmade", "도구 제작")]; currentIndex: ["All", "handmade", "toolmade"].indexOf(preview.filters.classification); onActivated: preview.filter("classification", ["All", "handmade", "toolmade"][currentIndex]) }
                    }
                    Item {
                        id: galleryFrame
                        Layout.fillWidth: true; Layout.fillHeight: true
                        GridView {
                            id: gallery; objectName: "CommunityGallery"
                            anchors.fill: parent
                            anchors.rightMargin: galleryScroll.width + 8
                            clip: true
                            readonly property int columns: Math.max(1, Math.min(6, Math.floor(width / Theme.px(200))))
                            cellWidth: Math.floor(width / columns)
                            cellHeight: Math.round((cellWidth - Theme.px(10)) * 0.62 + Theme.px(88))
                            model: preview.artworkModel
                            cacheBuffer: cellHeight * 2
                            function restore(offset) {
                                forceLayout()
                                contentY = originY + Math.max(0, Math.min(offset, contentHeight - height))
                            }
                            Component.onCompleted: if (root.liveMode) Qt.callLater(restore, preview.scrollOffset)
                            Connections {
                                target: preview
                                ignoreUnknownSignals: true
                                function onRestoreScroll(offset) { Qt.callLater(gallery.restore, offset) }
                            }
                            onContentYChanged: {
                                if (!root.liveMode || !visible) return
                                preview.rememberScroll(contentY - originY)
                                if (contentY + height >= contentHeight - 3 * cellHeight) preview.loadMore()
                            }
                            onCountChanged: if (root.liveMode && visible) Qt.callLater(fetchAhead)
                            function fetchAhead() {
                                if (visible && count && contentHeight < height * 2) preview.loadMore()
                            }
                            ScrollBar.vertical: C.KfpsScrollBar {
                                id: galleryScroll; objectName: "GalleryScrollBar"
                                parent: galleryFrame
                                anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                            }
                            delegate: PreviewArtwork {
                                width: gallery.cellWidth - Theme.px(10); height: gallery.cellHeight - Theme.px(12)
                                selected: preview.selected.id === artwork.id
                                ui: root.ui
                                claimMode: preview.claimsView && preview.scope === "My uploads"
                                claimSelected: preview.claimSelection.indexOf(artwork.id) >= 0
                                claimEnabled: !preview.claimsBusy && (claimSelected || preview.claimSelection.length < 10)
                                onClaimToggled: preview.toggleClaim(artwork.id)
                                onChosen: preview.select(artwork.id)
                                onImageRequested: { preview.select(artwork.id); root.openArtworkImage() }
                                onCreatorRequested: function(creator) { root.openCreator(creator) }
                            }
                            PreviewText { anchors.centerIn: parent; visible: gallery.count === 0; text: root.liveMode && preview.loadingCatalog ? root.ui("Loading artwork...", "작품 불러오는 중...") : root.ui("No matching artwork", "조건에 맞는 작품이 없습니다"); color: Theme.muted }
                        }
                    }
                }
                Rectangle { Layout.fillHeight: true; width: 1; color: Theme.divider }
                PreviewInspector {
                    Layout.preferredWidth: Theme.px(Theme.logical(root.width) >= 1250 ? 320 : 260); Layout.minimumWidth: Layout.preferredWidth; Layout.maximumWidth: Layout.preferredWidth; Layout.fillHeight: true; Layout.leftMargin: Theme.px(10)
                    ui: root.ui
                    onInspectImage: function(index) { imageDialog.photoIndex = index; imageDialog.open() }
                    onReportRequested: { reason.text = ""; reportDialog.open() }
                    onRemovalRequested: removeDialog.open()
                    onCreatorRequested: function(creator) { root.openCreator(creator) }
                    onTagsRequested: tagsDialog.edit(preview.selected)
                    onRevisionRequested: { uploadDialog.revision = true; uploadDialog.open() }
                    onClaimsRequested: claimsDialog.open()
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.divider }
            RowLayout {
                Layout.fillWidth: true; spacing: Theme.px(6)
                PreviewButton { objectName: "BackToKfps"; text: root.ui("Back", "돌아가기"); onClicked: appController.navigate("create") }
                PreviewText { visible: !root.liveMode; text: root.ui("LOCAL TEST", "로컬 테스트"); color: Theme.warning; textSize: Theme.px(11) }
                PreviewComboBox { visible: !root.liveMode; objectName: "TestAccount"; Layout.preferredWidth: Theme.px(112); model: ["Visitor", "Member", "Supporter", "Creator"]; currentIndex: root.liveMode ? 0 : model.indexOf(preview.account); onActivated: preview.setAccount(currentText) }
                PreviewText { text: preview.status || (root.liveMode ? "" : root.ui("Local test data only", "로컬 테스트 데이터만 사용")); color: preview.hasError ? Theme.danger : Theme.muted; textSize: 12; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight }
                PreviewButton { iconName: "folder"; hint: root.ui("Downloads", "다운로드"); onClicked: preview.openDownloads() }
                PreviewButton { text: preview.language === "ko" ? "English" : "한국어"; onClicked: preview.setLanguage(preview.language === "ko" ? "en" : "ko") }
                PreviewButton { visible: !root.liveMode; objectName: "AdvanceTime"; text: "+1h"; hint: root.ui("Advance test clock one hour", "테스트 시간을 한 시간 앞으로 이동"); onClicked: preview.advanceClock(3600) }
            }
        }
    PreviewUpload { id: uploadDialog; objectName: "UploadDialog"; parent: Overlay.overlay; ui: root.ui }
    CommunityAccount { id: accountDialog; objectName: "CommunityAccountDialog"; parent: Overlay.overlay; ui: root.ui }
    CommunityClaims { id: claimsDialog; objectName: "CommunityClaimsDialog"; parent: Overlay.overlay; accessService: preview; ui: root.ui }
    PreviewProfile {
        id: creatorDialog; objectName: "CreatorProfileDialog"; parent: Overlay.overlay; ui: root.ui
        onEditRequested: { bio.text = preview.profile.bio; website.text = preview.profile.website; profileDialog.open() }
        onImageRequested: function(ident) { if (preview.inspectCreatorArtwork(ident)) root.openArtworkImage() }
    }
    PreviewMedia { id: imageDialog; objectName: "MediaDialog"; parent: Overlay.overlay; ui: root.ui }
    PreviewLiveryViewer { id: renderDialog; objectName: "LiveryRenderDialog"; parent: Overlay.overlay; ui: root.ui }
    Connections {
        target: preview
        function onRenderOpened() { imageDialog.close(); renderDialog.open() }
        function onRenderClosed() { renderDialog.close() }
    }
    onVisibleChanged: {
        root.syncViewActive(visible)
        if (!visible) { imageDialog.close(); renderDialog.close(); preview.closeRender() }
        else if (root.liveMode) preview.refreshAccess()
    }
    Component.onDestruction: { root.syncViewActive(false); preview.closeRender() }
    PreviewDialog {
        id: reportDialog; parent: Overlay.overlay; anchors.centerIn: parent; modal: true; width: 520
        title: root.ui("Report artwork", "작품 신고"); standardButtons: Dialog.Cancel | Dialog.Ok
        contentItem: C.KfpsTextArea { font.pixelSize: Math.round(Theme.px(14)); renderType: TextEdit.CurveRendering; id: reason; implicitHeight: 160; wrapMode: TextEdit.Wrap; placeholderText: root.ui("Reason and useful details", "신고 사유와 참고할 내용") }
        onAccepted: preview.report(reason.text)
    }
    PreviewDialog {
        id: removeDialog; parent: Overlay.overlay; anchors.centerIn: parent; modal: true; width: 420
        title: root.ui("Remove this upload?", "업로드를 삭제할까요?"); standardButtons: Dialog.Cancel | Dialog.Ok
        contentItem: PreviewText { text: root.liveMode ? root.ui("This removes your artwork from Community. Your original file is unchanged.", "커뮤니티에서 작품이 삭제됩니다. 원본 파일은 변경되지 않습니다.") : root.ui("This removes the local catalog listing. Your original file is unchanged.", "로컬 목록에서 작품이 삭제됩니다. 원본 파일은 변경되지 않습니다."); height: 65 }
        onAccepted: preview.moderate("remove")
    }
    PreviewDialog {
        id: tagsDialog; objectName: "EditUploadDialog"; parent: Overlay.overlay; anchors.centerIn: parent; modal: true
        width: Math.min(Theme.px(600), parent.width - Theme.px(40))
        height: Math.min(body.implicitHeight + header.height + topPadding + bottomPadding + Theme.px(14), parent.height - Theme.px(32))
        property var original: ({})
        property bool details: false
        property bool attempted: false
        title: details ? root.ui("Edit upload", "업로드 정보 수정") : root.ui("Edit tags", "태그 수정")
        function edit(item) {
            original = item
            attempted = false
            details = !!root.features.editable_metadata && !!item.updatedAt
            editDescription.text = item.description || ""
            editCategory.currentIndex = editCategory.model.indexOf(item.category)
            editTags.reset((item.tags || []).join(", "))
            open()
        }
        Connections {
            target: preview; ignoreUnknownSignals: true
            function onMetadataSaved(ident) { if (ident === tagsDialog.original.id) tagsDialog.close() }
        }
        contentItem: ScrollView {
            id: editScroll; clip: true; contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                id: body; width: editScroll.availableWidth; spacing: Theme.px(8)
                PreviewText { text: tagsDialog.original.title || ""; textWeight: Font.DemiBold; Layout.fillWidth: true }
                PreviewText { visible: tagsDialog.details; text: root.ui("Description", "설명") }
                ScrollView {
                    visible: tagsDialog.details; clip: true
                    Layout.fillWidth: true; Layout.preferredHeight: Theme.px(100)
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    C.KfpsTextArea {
                        id: editDescription; objectName: "EditDescription"
                        font.pixelSize: Math.round(Theme.px(14)); wrapMode: TextEdit.Wrap
                    }
                }
                RowLayout {
                    visible: tagsDialog.details; Layout.fillWidth: true
                    PreviewText { text: root.ui("Category", "분류") }
                    PreviewComboBox {
                        id: editCategory; objectName: "EditCategory"; Layout.fillWidth: true
                        model: ["Original Artwork", "Characters", "Logos", "Motorsport", "Patterns", "Gaming", "Abstract", "Humor", "Other"]
                    }
                    PreviewText { text: editDescription.length + " / 800"; color: editDescription.length > 800 ? Theme.danger : Theme.muted }
                }
                PreviewText { text: root.ui("Tags", "태그") }
                C.CommunityTagPicker { id: editTags; objectName: "EditTags"; tagService: preview; Layout.fillWidth: true }
                PreviewText { visible: tagsDialog.attempted && !!preview.metadataError; text: preview.metadataError || ""; Layout.fillWidth: true; color: Theme.danger }
                RowLayout {
                    Layout.fillWidth: true
                    Item { Layout.fillWidth: true }
                    PreviewButton { objectName: "CancelEdit"; text: root.ui("Cancel", "취소"); onClicked: tagsDialog.close() }
                    PreviewPrimaryButton {
                        objectName: "SaveEdit"; text: root.ui("Save", "저장")
                        enabled: !preview.busy && (!tagsDialog.details || (editCategory.currentIndex >= 0 && editDescription.length <= 800))
                        onClicked: {
                            if (!editTags.commitPending()) return
                            tagsDialog.attempted = true
                            if (tagsDialog.details)
                                preview.updateDetails(tagsDialog.original.id, tagsDialog.original.updatedAt, editTags.text, editCategory.currentText, editDescription.text)
                            else if (preview.selected.id === tagsDialog.original.id) preview.updateTags(editTags.text)
                        }
                    }
                }
            }
        }
    }
    PreviewDialog {
        id: profileDialog; parent: Overlay.overlay; anchors.centerIn: parent; modal: true; width: 550
        title: root.ui("Profile", "프로필"); standardButtons: Dialog.Cancel | Dialog.Save
        contentItem: ColumnLayout {
            PreviewText { text: "@" + preview.username; textSize: 22 }
            C.KfpsTextArea { font.pixelSize: Math.round(Theme.px(14)); renderType: TextEdit.CurveRendering; id: bio; Layout.fillWidth: true; Layout.preferredHeight: 130; wrapMode: TextEdit.Wrap; placeholderText: root.ui("A little about you", "자기소개") }
            C.KfpsTextField { font.pixelSize: Math.round(Theme.px(14)); renderType: TextInput.CurveRendering; id: website; Layout.fillWidth: true; placeholderText: "https://" }
            PreviewText { text: root.ui("Ignored creators", "숨긴 작성자"); visible: preview.ignoredCreators.length > 0 }
            Repeater { model: preview.ignoredCreators; delegate: PreviewButton { required property string modelData; text: root.ui("Unignore @", "숨기기 해제 @") + modelData; onClicked: preview.unignore(modelData) } }
        }
        onAccepted: preview.saveProfile(bio.text, website.text)
    }
}

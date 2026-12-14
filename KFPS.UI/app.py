from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

UI_ROOT = Path(__file__).resolve().parent
SRC = UI_ROOT / "src"
ROOT = UI_ROOT.parent
for item in (str(SRC), str(ROOT)):
    if item not in sys.path:
        sys.path.insert(0, item)

if __name__ == "__main__":
    from kfps_ui.entrypoint import launch_workspace, uses_workspace

    if uses_workspace(sys.argv[1:]):
        raise SystemExit(launch_workspace(UI_ROOT))

# Background removal already requires NumPy. Load it before PySide's import
# hook so Qt does not inspect the numerical modules for Qt feature usage.
import numpy

from PySide6.QtCore import QCoreApplication, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QGuiApplication, QIcon, QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWebEngineQuick import QtWebEngineQuick
from PySide6.QtWidgets import QApplication

from kfps_ui.app_controller import AppController
from kfps_ui.app_paths import AppPaths
from kfps_ui.backup_service import BackupService
from kfps_ui.announcement_service import AnnouncementService
from kfps_ui.release_announcement_service import ReleaseAnnouncementService
from kfps_ui.activity_service import ActivityService
from kfps_ui.changelog_service import ChangelogService
from kfps_ui.cgroup_library_service import CGroupLibraryService
from kfps_ui.community_service import CommunityService
from kfps_ui.desktop_service import DesktopService
from kfps_ui.development_harness import install_development_harness
from kfps_ui.editor_service import EditorService
from kfps_ui.full_livery_service import FullLiveryService
from kfps_ui.garage_service import GarageService
from kfps_ui.generation_service import GenerationService
from kfps_ui.help_service import HelpService
from kfps_ui.json_service import JsonService
from kfps_ui.log_service import LogService
from kfps_ui.preview_service import PreviewService
from kfps_ui.qml_lifecycle import PageLoadTimer, dispose_qml_application, exec_qml_application
from kfps_ui.report_service import ReportService
from kfps_ui.renderer_policy import apply_renderer_policy, select_renderer_policy
from kfps_ui.runtime_service import RuntimeService
from kfps_ui.settings_service import SettingsService
from kfps_ui.source_download_guard import SourceDownloadGuardStatus, evaluate_source_download_guard
from kfps_ui.source_image_service import SourceImageService
from kfps_ui.startup_sequence_service import StartupSequenceService
from kfps_ui.supporter_service import SupporterService
from kfps_ui.theme_catalog import (
    DEFAULT_THEME,
    KNOWN_THEME_NAMES,
    is_supporter_theme,
    normalize_theme,
)
from kfps_ui.transfer_service import TransferService
from kfps_ui.update_service import UpdateService
from kfps_ui.upscale_service import UpscaleService
from kfps_ui.background_remove_service import BackgroundRemoveService
from kfps_ui.version_service import VersionService
from kfps_ui.window_geometry import ScreenRect, calculate_window_placement


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--legacy-ui", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--screenshot")
    parser.add_argument("--layout-report")
    parser.add_argument("--layout-report-dir")
    parser.add_argument("--screenshot-dir")
    parser.add_argument("--interaction-capture-dir", help=argparse.SUPPRESS)
    parser.add_argument("--output-menu-capture", help=argparse.SUPPRESS)
    parser.add_argument("--output-actions-report", help=argparse.SUPPRESS)
    parser.add_argument("--navigation-timing-report", help=argparse.SUPPRESS)
    parser.add_argument("--motion-capture-dir", help=argparse.SUPPRESS)
    parser.add_argument("--motion-preview", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--page", default="create")
    parser.add_argument("--community-preview", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--community-preview-state", default="review", help=argparse.SUPPRESS)
    parser.add_argument("--community-preview-test", nargs="?", const="workflows", choices=("workflows", "themes", "gallery"), help=argparse.SUPPRESS)
    parser.add_argument("--community-preview-background", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--community-preview-minimized", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--community-tab", choices=("browse", "upload", "profile"), help=argparse.SUPPRESS)
    parser.add_argument(
        "--community-scope",
        choices=("featured", "browse", "handmade", "toolmade", "supporters", "favorites", "following", "mine"),
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--community-overlay", choices=("login", "inspector", "supporter-unlock"), help=argparse.SUPPRESS)
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--theme-preview", choices=sorted(KNOWN_THEME_NAMES), help=argparse.SUPPRESS)
    parser.add_argument("--terminal-green-text", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--allow-unsupported-python", action="store_true")
    parser.add_argument("--allow-source-download", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--skip-startup-index", action="store_true")
    parser.add_argument("--skip-startup-thumbnails", action="store_true")
    parser.add_argument("--startup-preview", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-app-root", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-ui-root", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-runtime-root", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-cache-file", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-max-seconds", type=float, default=0.0, help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-max-items", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-preferred-source", help=argparse.SUPPRESS)
    parser.add_argument("--thumbnail-worker-regenerate", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-worker-request", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-worker-result", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-worker-parent-pid", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-inspector", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-inspector-config", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-inspector-ready", help=argparse.SUPPRESS)
    parser.add_argument("--full-livery-inspector-stop", help=argparse.SUPPRESS)
    return parser.parse_args()


def run_source_download_blocker(
    app: QApplication,
    paths: AppPaths,
    status: SourceDownloadGuardStatus,
    args,
    app_icon: QIcon,
) -> int:
    engine = QQmlApplicationEngine()
    ctx = engine.rootContext()
    ctx.setContextProperty("assetRoot", QUrl.fromLocalFile(str(paths.asset_root.resolve())).toString())
    ctx.setContextProperty(
        "screenshotMode",
        bool(args.screenshot or args.screenshot_dir or args.interaction_capture_dir
             or args.output_menu_capture or args.output_actions_report
             or args.navigation_timing_report),
    )
    ctx.setContextProperty("sourceDownloadUrl", status.latest_release_url)
    ctx.setContextProperty("sourceDownloadReason", status.reason)
    ctx.setContextProperty("sourceDownloadDetails", status.details)
    ctx.setContextProperty("sourceDownloadOverrideHint", status.override_hint)

    qml = paths.qml_root / "SourceDownloadBlocker.qml"
    engine.addImportPath(str(paths.qml_root))
    engine.load(QUrl.fromLocalFile(str(qml)))
    if not engine.rootObjects():
        return 2

    window = engine.rootObjects()[0]
    if not app_icon.isNull() and hasattr(window, "setIcon"):
        window.setIcon(app_icon)
    window.setWidth(max(980, int(args.width or 1180)))
    window.setHeight(max(620, int(args.height or 720)))

    screenshot_target = None
    if args.screenshot:
        screenshot_target = Path(args.screenshot)
    elif args.screenshot_dir:
        screenshot_target = Path(args.screenshot_dir) / "wrong-download.png"
    if screenshot_target:
        screenshot_target.parent.mkdir(parents=True, exist_ok=True)

        def capture_blocker():
            try:
                image = window.grabWindow() if hasattr(window, "grabWindow") else app.primaryScreen().grabWindow(int(window.winId()))
                image.save(str(screenshot_target))
            finally:
                QTimer.singleShot(50, app.quit)

        def settle_blocker_capture():
            if hasattr(window, "grabWindow"):
                window.grabWindow()
            QTimer.singleShot(350, capture_blocker)

        QTimer.singleShot(5000, settle_blocker_capture)
    return exec_qml_application(app, engine)


def main(*, workspace_runtime=None):
    from kfps_ui.workspace_diagnostics import operation, record
    startup_diagnostic = operation()
    args = parse_args()
    if args.community_preview_test:
        args.community_preview = args.demo = True
    gallery_test = args.community_preview_test == "gallery"
    if gallery_test and os.environ.get("KFPS_COMMUNITY_API_URL") != "http://127.0.0.1:8793/v1":
        raise SystemExit("Gallery qualification requires the isolated local Worker on port 8793.")
    if args.community_preview:
        if not (ROOT / ".git").exists():
            raise SystemExit("The local Community preview is available only in a source checkout.")
        name = args.community_preview_state
        if len(name) > 64 or not name.replace("-", "").replace("_", "").isalnum():
            raise SystemExit("Invalid local Community state name.")
    if args.theme_preview and not args.demo:
        raise SystemExit("--theme-preview is available only with --demo.")
    if args.thumbnail_worker:
        from kfps_ui.json_thumbnail_worker import main as thumbnail_worker_main
        worker_args = [
            "--app-root",
            str(args.thumbnail_worker_app_root or ""),
            "--ui-root",
            str(args.thumbnail_worker_ui_root or ""),
            "--runtime-root",
            str(args.thumbnail_worker_runtime_root or ""),
            "--max-seconds",
            str(args.thumbnail_worker_max_seconds or 0.0),
        ]
        if args.thumbnail_worker_cache_file:
            worker_args.extend(["--cache-file", str(args.thumbnail_worker_cache_file)])
        if args.thumbnail_worker_max_items:
            worker_args.extend(["--max-items", str(args.thumbnail_worker_max_items)])
        if args.thumbnail_worker_preferred_source is not None:
            worker_args.extend(["--preferred-source", str(args.thumbnail_worker_preferred_source)])
        if args.thumbnail_worker_regenerate:
            worker_args.append("--regenerate")
        return thumbnail_worker_main(worker_args)
    if args.full_livery_worker:
        from kfps_ui.experimental.full_livery.worker_main import run_request

        if not args.full_livery_worker_request or not args.full_livery_worker_result:
            raise SystemExit("The isolated full-livery worker request is incomplete.")
        return run_request(
            args.full_livery_worker_request,
            args.full_livery_worker_result,
            args.full_livery_worker_parent_pid or os.getppid(),
        )
    if args.full_livery_inspector:
        from kfps_ui.experimental.full_livery.inspector_main import run as run_full_livery_inspector

        if not all((
            args.full_livery_inspector_config,
            args.full_livery_inspector_ready,
            args.full_livery_inspector_stop,
        )):
            raise SystemExit("The isolated full-livery inspector request is incomplete.")
        return run_full_livery_inspector(
            args.full_livery_inspector_config,
            args.full_livery_inspector_ready,
            args.full_livery_inspector_stop,
            args.full_livery_worker_parent_pid or os.getppid(),
        )
    if sys.version_info[:2] != (3, 12) and not args.allow_unsupported_python:
        raise SystemExit("KFPS requires 64-bit Python 3.12. Use the bundled runtime.")
    renderer_policy = select_renderer_policy(os.environ)
    apply_renderer_policy(renderer_policy, os.environ)
    QCoreApplication.setOrganizationName("Kloudy")
    QCoreApplication.setApplicationName("KFPS")
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    QQuickStyle.setStyle("Basic")
    QQuickWindow.setTextRenderType(QQuickWindow.CurveTextRendering)
    QtWebEngineQuick.initialize()
    app = QApplication(sys.argv[:1])
    app.setApplicationDisplayName("KFPS")

    paths = AppPaths.discover()
    community_preview = None
    if args.community_preview:
        if paths.app_root != ROOT:
            raise SystemExit("The local Community preview must use this source checkout.")
        from kfps_ui.community_preview_service import CommunityPreviewService, seed_catalog
        state = ROOT / "runtime" / "community-preview" / args.community_preview_state
        if not gallery_test:
            community_preview = CommunityPreviewService(ROOT, state)
            seed_catalog(community_preview.store, ROOT)
            community_preview.refresh()
        if args.community_preview_test:
            from dataclasses import replace
            paths = replace(paths, runtime_root=state / "shell")
    icon_path = paths.asset_root / "kfps-logo.png"
    app_icon = QIcon(str(icon_path)) if icon_path.is_file() else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    source_guard = evaluate_source_download_guard(paths.app_root, allow=args.allow_source_download)
    if source_guard.blocked:
        return run_source_download_blocker(app, paths, source_guard, args, app_icon)
    settings = SettingsService(paths.settings_file)
    if args.community_preview_test:
        settings._data.update(reducedMotion=True, ambientMotion=False,
                              supportUpscalerNoticeAcknowledged=True,
                              communityJoinNoticeAcknowledged=True,
                              dcinsideKoreanNotice202609Acknowledged=True)
    theme_preview = normalize_theme(args.theme_preview) if args.theme_preview else ""
    if theme_preview:
        settings._data["theme"] = theme_preview
    if args.terminal_green_text:
        settings._data["terminalGreenText"] = True
    if args.motion_capture_dir or args.motion_preview:
        settings._data["reducedMotion"] = False
        settings._data["ambientMotion"] = True
        settings._data["glassEffects"] = True
        settings._data["liveStatusVisible"] = True

    preview = PreviewService(paths)
    should_preindex = not args.skip_startup_index and not args.demo and os.environ.get("KFPS_SKIP_STARTUP_INDEX", "").strip() != "1"
    startup_theme = {"Original PS2": "ps2", "Original Xbox": "xbox"}.get(settings.theme)

    logs = LogService(runtime_root=paths.runtime_root)
    if renderer_policy.warning:
        logs.append(renderer_policy.warning, "warning")
    logs.append(
        f"QML renderer policy: {renderer_policy.name} ({renderer_policy.source})."
    )
    desktop = DesktopService(paths, logs)
    backup = BackupService(paths, settings, logs)
    version = VersionService(paths.app_root / "VERSION", demo=args.demo)
    logs.configure_diagnostics(version.localVersion, "unified" if workspace_runtime is not None else "standalone")
    baseline = getattr(workspace_runtime, "baseline", None)
    record(logs, "app.startup", "started", op=startup_diagnostic,
           verification_ms=baseline.get("verification_ms") if isinstance(baseline, dict) else None)
    announcements = AnnouncementService(demo=args.demo)
    release_announcement = ReleaseAnnouncementService(paths.app_root)
    activity = ActivityService(paths.app_root)
    runtime = RuntimeService(demo=args.demo)
    source = SourceImageService(paths, desktop, logs)
    upscaler = UpscaleService(paths, desktop, source, logs)
    background_remover = BackgroundRemoveService(paths, desktop, source, logs)
    jsons = JsonService(paths, preview, desktop, logs, demo=args.demo)
    startup_sequence = StartupSequenceService(
        paths, jsons, runtime, logs,
        enabled=bool(startup_theme) and not settings.reducedMotion and (
            args.startup_preview or (not args.demo and not args.screenshot and not args.screenshot_dir
                                    and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen")),
        refresh_registry=should_preindex,
        muted=os.environ.get("KFPS_STARTUP_MUTED", "") == "1",
        theme=startup_theme or "app",
    )
    def sync_startup_mute():
        startup_sequence.setMuted(settings.xboxStartupMuted if startup_theme == "xbox" else settings.ps2StartupMuted)
    sync_startup_mute()
    settings.changed.connect(sync_startup_mute)
    community = CommunityService(
        replace(paths, app_root=state / "sandbox") if gallery_test else paths,
        desktop, logs, jsons=jsons, app_version=version.localVersion,
        demo=False if gallery_test else args.demo or args.community_preview,
    )
    community_gallery = None
    if gallery_test or (not args.community_preview and not args.demo):
        from kfps_ui.community_gallery_service import CommunityGalleryService
        community_gallery = CommunityGalleryService(ROOT, community, settings)
    supporter = (SupporterService(state / "shell", endpoint="") if args.community_preview_test
                 else SupporterService(paths.app_root))
    community.supporterEntitlementRequested.connect(supporter.requestCommunityEntitlement)
    supporter.communityEntitlementReady.connect(community.applySupporterEntitlement)
    community.supporterRepairRequested.connect(supporter.repairActivation)
    def sync_community_supporter_state():
        community.setLocalSupporterState(supporter.activationState, supporter.keyValid, supporter.themeKeyId)
    supporter.changed.connect(sync_community_supporter_state)
    sync_community_supporter_state()
    def enforce_available_theme():
        if not theme_preview and is_supporter_theme(settings.theme) and not supporter.unlocked:
            settings.theme = DEFAULT_THEME

    enforce_available_theme()
    supporter.changed.connect(enforce_available_theme)
    cgroup_library = CGroupLibraryService(paths, preview, jsons, logs, supporter=supporter, demo=args.demo)
    full_livery = FullLiveryService(paths, logs, supporter=supporter, demo=args.demo)
    garage = GarageService(paths, logs, full_livery)
    if community_gallery is not None:
        community_gallery.liveryDownloaded.connect(full_livery.refreshPackages)
    generation = GenerationService(paths, logs)
    generation.generatedOutputsChanged.connect(jsons.refreshGeneratedOutputs)
    transfer = TransferService(paths, logs, jsons)
    editor = EditorService(paths, preview, desktop, logs)
    editor.editorOutputsChanged.connect(jsons.refreshEditorOutputs)
    help_service = HelpService()
    reports = ReportService(paths, logs, version, settings)
    updates = UpdateService(paths, logs)
    controller = AppController()
    from kfps_ui.workspace_tools import WorkspaceTools
    workspace_tools = WorkspaceTools(paths, controller, {
        "generation": generation, "transfer": transfer, "offline": cgroup_library,
        "liveries": full_livery, "editor": editor, "outputs": jsons,
        "upscaler": upscaler, "background": background_remover, "backup": backup,
    })
    reports.bind_support_context({
        "transfer": transfer, "generator": generation, "editor": editor,
        "liveries": full_livery, "offline": cgroup_library, "outputs": jsons,
        "garage": garage,
        "community": community, "updater": updates, "runtime": runtime,
        "upscaler": upscaler,
        "background_remover": background_remover,
    })
    changelog = ChangelogService(paths.app_root / "CHANGELOG.md", auto_refresh=not args.demo)

    workspace = workspace_controller = None
    shutdown_order = [
        startup_sequence, community_preview, community_gallery,
        upscaler, background_remover, reports, editor, transfer, generation,
        garage, full_livery, cgroup_library, community, supporter, jsons, runtime,
        backup, changelog, announcements, release_announcement, activity,
        version, logs,
    ]
    shutdown_started = False

    def shutdown_services():
        nonlocal shutdown_started
        if shutdown_started:
            return
        shutdown_started = True
        shutdown_diagnostic = operation()
        shutdown_failed = False
        record(logs, "app.shutdown", "started", op=shutdown_diagnostic)
        # Release every owner even if an earlier cleanup raises. Logs close last.
        for owner, method in ((workspace_tools, "close"),
                              (workspace_controller, "close"), (workspace, "shutdown")):
            if owner is None:
                continue
            try:
                if getattr(owner, method)() is False:
                    shutdown_failed = True
            except Exception as exc:
                shutdown_failed = True
                record(logs, "app.shutdown", "failed", op=shutdown_diagnostic, stage="workspace", error=exc)
                print(f"KFPS shutdown warning ({type(owner).__name__}): {exc}", file=sys.stderr)
        for service in shutdown_order:
            if service is logs:
                if workspace_controller is not None:
                    try:
                        if not workspace_controller.shutdown_studio_backends():
                            shutdown_failed = True
                    except Exception as exc:
                        shutdown_failed = True
                        record(logs, 'studio.backend', 'failed', stage='cleanup', error=exc)
                record(logs, "app.shutdown", "failed" if shutdown_failed else "completed", op=shutdown_diagnostic)
            close = getattr(service, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as exc:
                    shutdown_failed = True
                    record(logs, "app.shutdown", "failed", op=shutdown_diagnostic, stage="cleanup", error=exc)
                    print(f"KFPS shutdown warning ({type(service).__name__}): {exc}", file=sys.stderr)

    engine = QQmlApplicationEngine()
    engine.addImageProvider("theme-startup", startup_sequence.frame_provider)
    ctx = engine.rootContext()
    ctx.setContextProperty("workspaceHosted", workspace_runtime is not None)
    objects = {
        "appController": controller,
        "workspaceTools": workspace_tools,
        "settings": settings,
        "logs": logs,
        "versionService": version,
        "announcementService": announcements,
        "releaseAnnouncementService": release_announcement,
        "activityService": activity,
        "runtimeService": runtime,
        "startupSequenceService": startup_sequence,
        "desktop": desktop,
        "backupService": backup,
        "sourceService": source,
        "upscaleService": upscaler,
        "backgroundRemoveService": background_remover,
        "jsonService": jsons,
        "communityService": community,
        "cgroupLibraryService": cgroup_library,
        "fullLiveryService": full_livery,
        "garageService": garage,
        "generationService": generation,
        "transferService": transfer,
        "editorService": editor,
        "helpService": help_service,
        "reportService": reports,
        "updateService": updates,
        "supporterService": supporter,
        "changelogService": changelog,
    }
    for name, obj in objects.items():
        ctx.setContextProperty(name, obj)
    ctx.setContextProperty("assetRoot", QUrl.fromLocalFile(str(paths.asset_root.resolve())).toString())
    ctx.setContextProperty(
        "screenshotMode",
        bool(args.screenshot or args.screenshot_dir or args.interaction_capture_dir
             or args.output_menu_capture or args.output_actions_report
             or args.navigation_timing_report),
    )
    ctx.setContextProperty("demoMode", args.demo)
    ctx.setContextProperty("themePreviewUnlocked", bool(theme_preview))
    ctx.setContextProperty("communityPreviewMode", bool(args.community_preview))
    ctx.setContextProperty("communityGalleryMode", community_gallery is not None)
    if args.community_preview_test:
        ctx.setContextProperty("screenshotMode", True)
    ctx.setContextProperty("preview", community_preview or community_gallery)
    if community_preview is not None:
        engine.addImageProvider("community-preview", community_preview.images)
    if community_gallery is not None:
        engine.addImageProvider("community-gallery", community_gallery.images)

    # Select the initial page before its QML loaders are constructed.
    controller.navigate(args.page)
    qml = paths.qml_root / "Main.qml"
    engine.addImportPath(str(paths.qml_root))
    engine.load(QUrl.fromLocalFile(str(qml)))
    if not engine.rootObjects():
        record(logs, "app.startup", "failed", op=startup_diagnostic, stage="qml")
        dispose_qml_application(engine, shutdown_services)
        return 2
    window = engine.rootObjects()[0]
    PageLoadTimer(window, engine)
    if not app_icon.isNull() and hasattr(window, "setIcon"):
        window.setIcon(app_icon)
    try:
        # Keep the scene graph alive while minimized so long-running import/export
        # jobs can finish without the restored UI rebuilding under log updates.
        window.setPersistentGraphics(renderer_policy.persistent_scene_graph)
        window.setPersistentSceneGraph(renderer_policy.persistent_scene_graph)
    except Exception:
        pass
    active_screen = QGuiApplication.screenAt(QCursor.pos()) or app.primaryScreen()
    ordered_screens = [active_screen] if active_screen is not None else []
    ordered_screens.extend(screen for screen in app.screens() if screen is not active_screen)
    screens = []
    for screen in ordered_screens:
        geometry = screen.availableGeometry()
        screens.append(ScreenRect(
            geometry.x(), geometry.y(), geometry.width(), geometry.height()
        ))
    placement = calculate_window_placement(
        screens,
        settings.window_geometry(),
        requested_width=args.width,
        requested_height=args.height,
    )
    window.setX(placement.x)
    window.setY(placement.y)
    window.setWidth(placement.width)
    window.setHeight(placement.height)

    persist_window_state = args.width is None and args.height is None and not args.demo
    normal_geometry = {
        "x": placement.x,
        "y": placement.y,
        "width": placement.width,
        "height": placement.height,
    }
    window_state = {"maximized": placement.maximized}

    def remember_normal_geometry(*_args):
        if window.visibility() != QWindow.Windowed:
            return
        normal_geometry.update({
            "x": int(window.x()),
            "y": int(window.y()),
            "width": int(window.width()),
            "height": int(window.height()),
        })

    def remember_window_state(visibility):
        if visibility == QWindow.Maximized:
            window_state["maximized"] = True
        elif visibility == QWindow.Windowed:
            window_state["maximized"] = False
            remember_normal_geometry()

    def save_window_state():
        settings.save_window_geometry(
            normal_geometry["x"],
            normal_geometry["y"],
            normal_geometry["width"],
            normal_geometry["height"],
            window_state["maximized"],
        )

    if persist_window_state and workspace_runtime is None:
        window.xChanged.connect(remember_normal_geometry)
        window.yChanged.connect(remember_normal_geometry)
        window.widthChanged.connect(remember_normal_geometry)
        window.heightChanged.connect(remember_normal_geometry)
        window.visibilityChanged.connect(remember_window_state)
        app.aboutToQuit.connect(save_window_state)

    if workspace_runtime is not None:
        from kfps_ui.workspace_host import WorkspaceWindow
        from kfps_ui.workspace_controller import WorkspaceController
        try:
            workspace = WorkspaceWindow(window, offscreen=os.environ.get("QT_QPA_PLATFORM") == "offscreen", log=logs)
            workspace_controller = WorkspaceController(workspace, paths, editor, workspace_runtime)
            workspace_controller.configure_session(settings, controller)
            workspace_tools.attach_session(workspace_controller.session)
            workspace.move(window.x(), window.y())
        except Exception as exc:
            record(logs, "app.startup", "failed", op=startup_diagnostic, stage="workspace", error=exc)
            dispose_qml_application(engine, shutdown_services)
            raise
        if persist_window_state:
            def remember_workspace_geometry():
                if workspace.isMinimized():
                    return
                window_state["maximized"] = workspace.isMaximized()
                if not workspace.isMaximized() and not workspace.isFullScreen():
                    normal_geometry.update(x=workspace.x(), y=workspace.y(),
                                           width=workspace.width(), height=workspace.height())
            workspace.geometryChanged.connect(remember_workspace_geometry)
            app.aboutToQuit.connect(save_window_state)
    shown_window = workspace or window
    workspace_tools.attach(window, workspace)
    if args.community_preview_background:
        window.setFlag(Qt.WindowDoesNotAcceptFocus, True)
        window.setFlag(Qt.WindowStaysOnBottomHint, True)
        if workspace is not None:
            workspace.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
            workspace.setWindowFlag(Qt.WindowStaysOnBottomHint, True)
            workspace.setAttribute(Qt.WA_ShowWithoutActivating, True)
    if args.community_preview_minimized:
        shown_window.showMinimized()
    elif placement.maximized and persist_window_state:
        shown_window.showMaximized()
    else:
        shown_window.show()
    record(logs, "app.startup", "ready", op=startup_diagnostic, stage="workspace" if workspace else "qml")
    if should_preindex or startup_theme:
        QTimer.singleShot(0, startup_sequence.beginLoading)
    development_harness = install_development_harness(
        app, window, controller, community, settings, jsons, args,
    )
    if args.community_preview_test:
        sys.path.insert(0, str(UI_ROOT / "tools"))
        from test_community_preview_native import run_checks, run_theme_checks, QML_ERRORS
        if gallery_test:
            from test_community_gallery_native import run_gallery_checks
            QTimer.singleShot(1500, lambda: run_gallery_checks(app, window, community_gallery, state, QML_ERRORS))
        else:
            check = run_theme_checks if args.community_preview_test == "themes" else run_checks
            QTimer.singleShot(1500, lambda: check(app, window, community_preview, state, QML_ERRORS))
    app.aboutToQuit.connect(shutdown_services)
    return exec_qml_application(app, engine, shutdown_services)


if __name__ == "__main__":
    raise SystemExit(main())

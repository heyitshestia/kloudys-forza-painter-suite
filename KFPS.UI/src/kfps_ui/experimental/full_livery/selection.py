"""Describe the next supported Garage action without reading assets or opening UI."""


def saved_action(metadata, *, selected, can_export):
    def result(state, message, action=""):
        return {"state": state, "message": message, "action": action}

    if not selected:
        return result("empty", "Select a saved FH6 livery.")
    if not metadata:
        return result("unscanned", "Scan Saves to check this livery before exporting.")
    if not can_export:
        return result("disabled", "Package export is unavailable in this build.")
    if metadata.get("exportable") is not True:
        return result("restricted", metadata.get("privacyDetail") or "This saved livery is not eligible for export.")
    car_id = metadata.get("carId")
    if type(car_id) is not int or car_id <= 0:
        return result("unknown-car", "Scan Saves to identify this livery's exact FH6 car.")
    return result("saved-preview", "This is a saved-livery preview. Export Selected creates a .kfpslivery "
                  "with the saved artwork and its paint data, not a Studio project or fitted parts.", "export")


def package_action(manifest, *, selected, can_install, decision, failure=""):
    def result(state, message, action=""):
        return {"state": state, "message": message, "action": action}

    if failure:
        return result("rejected", failure, "choose-package")
    if not selected:
        return result("empty", "Choose an FH6 livery package to check its artwork and car.", "choose-package")
    if not manifest:
        return result("unverified", "Open 3D Preview to verify this .kfpslivery for its FH6 car.", "preview")
    sharing = manifest.get("sharing") or {}
    if sharing.get("preview_only") is True:
        return result("private-preview", "This is a saved-livery preview, not an installable package. "
                      "Return to Saved Liveries and select the original to check export eligibility.")
    if sharing.get("exportable") is not True:
        return result("restricted", "This package is not eligible for sharing or installation.", "choose-package")
    if not any(isinstance(item, dict) and item.get("path") == "source/fh6/header"
               for item in (manifest.get("files") or [])):
        return result("missing-header", "The package has no FH6 design header. Choose a package with its original header.", "choose-package")
    if not decision.get("installable"):
        return result("incompatible", decision.get("reason") or "The package is incompatible with the selected target.", "choose-package")
    if not can_install:
        return result("disabled", "This build can preview packages, but cannot install them.")
    return result("installable", "Install adds a new FH6 design. It keeps the package artwork and its "
                  "base paint data, not Studio preview materials or fitted parts. Existing designs stay in place.", "install")

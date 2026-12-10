"""Read-only Studio bridge for livery preview preparation, not save operations."""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import sys
import time
import zipfile

import psutil
from tools.livery.model_discovery import installed_game_sources


def studio_package(app_root):
    root = Path(app_root).absolute()
    package = root / 'tools/livery-studio'
    boundary = root
    for path in (package, *package.parents):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Studio discovery cannot follow redirected paths.')
    if not package.exists():
        if root.name != 'repo':
            raise ValueError('Livery Studio is required for this preview. The installation is incomplete.')
        package, boundary = root.parent / 'livery', root.parent
        config = package / 'settings/local-launch.json'
        for path in (config, *config.parents):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Studio discovery cannot follow redirected paths.')
        with config.open('rb') as stream:
            body = stream.read(65537)
        value = json.loads(body) if len(body) <= 65536 else None
        if not isinstance(value, dict) or Path(value.get('kfpsRoot', '')).resolve() != root.resolve():
            raise ValueError('Studio is configured for a different KFPS installation.')
    for relative in ('src/kfps_livery_lab/readonly_prepare.py', 'src/kfps_livery_lab/readonly_server.py',
                     'src/web/livery-scene.js', 'src/web/readonly.html'):
        path = package / relative
        for item in (path, *path.parents):
            if item.is_symlink() or item.is_junction():
                raise ValueError('Studio discovery cannot follow redirected paths.')
            if item == boundary:
                break
        if not path.is_file():
            raise ValueError('The Studio read-only renderer is missing. Repair this KFPS installation.')
    return package.resolve()


def studio_module(app_root, module):
    if module not in ('readonly_prepare', 'readonly_server', 'readonly_cache'):
        raise ValueError('Unsupported Studio preview module.')
    package = studio_package(app_root)
    current = sys.modules.get('kfps_livery_lab')
    if current is not None and Path(current.__file__).resolve().parent != package / 'src/kfps_livery_lab':
        raise ValueError('Another Studio package is already loaded in this process.')
    source = str(package / 'src')
    if source not in sys.path:
        sys.path.insert(0, source)
    return importlib.import_module('kfps_livery_lab.' + module)


def _studio_game_source(app_root):
    """Only consider a local config for this installation; never start/discover a session."""
    try:
        config = studio_package(app_root) / 'settings/local-launch.json'
        if any(p.is_symlink() or p.is_junction() for p in (config, config.parent)):
            return ()
        with config.open('rb') as stream:
            data = stream.read(65537)
        value = json.loads(data) if len(data) <= 65536 else None
        if (not isinstance(value, dict) or not isinstance(value.get('gameRoot'), str)
                or not Path(value['gameRoot']).is_absolute()
                or Path(value.get('kfpsRoot', app_root)).resolve() != Path(app_root).resolve()):
            return ()
        return (('Studio game', value['gameRoot']),)
    except InterruptedError:
        raise
    except (OSError, ValueError, TypeError, RecursionError):
        return ()


def model_sources(app_root):
    return (*_studio_game_source(app_root), *installed_game_sources())


def _package_model(paths, payload, cancel):
    from tools.livery.model_discovery import ModelChoiceRequired, ModelMissing, preference_path, resolve_model
    game, ident = payload.get('game_folder', ''), payload.get('car_id')
    code = payload.get('expected_model_code') or ''
    selection = payload.get('model_selection')
    pref = preference_path(paths.vehicle_index, game, ident, code)
    try:
        asset = resolve_model(game, ident, model_code=code or None, fold=True,
                              other_games=model_sources(paths.app_root),
                              expected_hash=payload.get('expected_archive_sha256'),
                              cancel=cancel, preference=pref, review=payload.get('model_review') is True, selection=selection,
                              year=payload.get('model_year'))
    except ModelChoiceRequired as exc:
        return None, {'state': 'choice', 'choices': list(exc.models), 'revision': exc.revision, 'details': exc.details}
    except ModelMissing as exc:
        return None, {'state': 'missing', 'message': str(exc)}
    root = Path(asset.archive_path).parent
    if root.name.casefold() != 'cars' or root.parent.name.casefold() != 'media':
        return None, {'state': 'missing', 'message': 'Link an FH6 installation containing media/Cars.'}
    return asset, {'state': 'ready', 'game_root': str(root.parent.parent), 'car_id': asset.car_id,
                   'model_code': asset.model_code}


def resolve_package_studio_model(paths, payload, cancel):
    from ...garage_index import artwork_identity, artwork_fingerprint
    from tools.livery.package import MAX_PACKAGE_FILES, MAX_MANIFEST_BYTES, PACKAGE_FORMAT
    from tools.livery.model_archive import ordinary_zip, small_member
    package = Path(payload['package_path']).absolute()
    if (package.suffix.casefold() != '.kfpslivery' or not package.is_relative_to(paths.package_root.absolute())
            or not paths.package_root.resolve().is_relative_to(paths.app_root.resolve())):
        raise ValueError('Select a package from the local package library.')
    stamp = artwork_identity(package, 'package')
    signature = artwork_fingerprint(package, 'package', stamp, cancel)
    if payload.get('expected_package_hash') and signature != payload['expected_package_hash']:
        raise ValueError('The selected package changed. Select it again.')
    # Read identity hints only. Bound the ZIP directory before allocating it;
    # Studio still verifies the exact digest, full package and editable artwork.
    with ordinary_zip(package, MAX_PACKAGE_FILES) as archive:
        manifests = [info for info in archive.infolist() if info.filename == 'manifest.json']
        if len(manifests) != 1:
            raise ValueError('The package has no unique manifest.')
        manifest = json.loads(small_member(archive, manifests[0], MAX_MANIFEST_BYTES))
    if not isinstance(manifest, dict) or manifest.get('format') != PACKAGE_FORMAT or manifest.get('format_version') != 1:
        raise ValueError('Choose a supported FH6 livery package.')
    if artwork_identity(package, 'package') != stamp:
        raise ValueError('The package changed during model discovery. Select it again.')
    vehicle = manifest.get('vehicle') or {}
    ident = (manifest.get('livery') or {}).get('target_car_id')
    code = vehicle.get('model_code')
    if type(ident) is not int or ident != vehicle.get('car_id') or not isinstance(code, str) or not code:
        raise ValueError('Studio needs an exact package car identity. Use Preview or choose another package.')
    if ident != payload['car_id'] or code != payload['expected_model_code']:
        raise ValueError('The package identity changed. Refresh the package library and select it again.')
    asset, decision = _package_model(paths, {**payload, 'expected_archive_sha256': vehicle.get('archive_sha256'),
                                             'model_year': vehicle.get('year')}, cancel)
    if asset is not None:
        from tools.livery.model_discovery import archive_digest
        decision['archive_sha256'] = archive_digest(asset, cancel)
    return {'model_decision': decision, 'package_hash': signature}


def prepare_mesh(paths, payload, cancel_event, progress=None):
    from tools.livery.package import validate_livery_inspection_artifact, _decode_livery_contract
    from tools.livery.vehicle_assets import sha256_file
    from tools.cgroup.forza_source_decoder import unwrap_forza_container, inspect_clivery_privacy
    from .jobs import _preview_target

    started = time.perf_counter()
    package = Path(str(payload.get('package_path') or '')).resolve()
    manifest = validate_livery_inspection_artifact(package)
    car_id = int(payload.get('car_id') or 0)
    if car_id != manifest['livery']['target_car_id']:
        raise ValueError('The preview request does not match the package car.')
    if str(payload.get('package_id') or '') != str(manifest.get('package_id') or ''):
        raise ValueError('The preview request does not match the package identity.')
    if cancel_event.is_set():
        raise InterruptedError('Local preview preparation was cancelled.')
    game = str(payload.get('game_folder') or '')
    if progress:
        progress('Checking local car assets')
    asset, decision = _package_model(paths, payload, cancel_event)
    if asset is None:
        return {'model_decision': decision, 'package_id': manifest['package_id'], 'package_path': str(package)}
    warnings = []
    expected_model = str(payload.get('expected_model_code') or '')
    if expected_model and asset.model_code.casefold() != expected_model.casefold():
        warnings.append('The local model code differs from the package model.')
    expected_hash = str(payload.get('expected_archive_sha256') or '')
    if expected_hash and sha256_file(Path(asset.archive_path)) != expected_hash:
        warnings.append('The local car archive is a different game revision.')

    def local_layers():
        validate_livery_inspection_artifact(package)
        if package.suffix.casefold() == '.kfpspreview':
            source = Path(str(payload.get('source_path') or '')).resolve()
            expected, _ = _preview_target(paths, source, game)
            if expected.resolve() != package:
                raise ValueError('The local livery changed. Scan saves and reopen it before rendering High quality.')
            decoded = unwrap_forza_container(source)
            if not inspect_clivery_privacy(decoded)['source_owned']:
                raise ValueError('This preview does not grant access to another player\'s source layers.')
            return _decode_livery_contract(decoded)[0]['layers']
        with zipfile.ZipFile(package) as bundle:
            return json.loads(bundle.read('livery/layers.json'))['layers']

    owned = (manifest.get('sharing') or {}).get('local_unowned_preview') is not True
    can_rerender = owned and (package.suffix.casefold() == '.kfpslivery' or bool(payload.get('source_path')))
    quality = payload.get('quality_scale') if payload.get('quality_scale') in (2, 4) else 1
    available = psutil.virtual_memory().available
    if quality == 4 and available < 8 * 1024**3:
        quality = 2
        warnings.append('Standard vinyl resolution used because less than 8 GB of RAM was available.')
    if quality == 2 and available < 2 * 1024**3:
        quality = 1
        warnings.append('Saved original vinyl resolution used because less than 2 GB of RAM was available.')
    adapter = studio_module(paths.app_root, 'readonly_prepare')
    result = adapter.prepare_readonly(paths.app_root, Path(decision['game_root']), asset, package,
        quality_scale=quality, layer_provider=local_layers if can_rerender else None,
        cancel_event=cancel_event, progress=progress)
    warnings.extend(result.pop('quality_notes', []))
    return {**result, 'model_decision': decision, 'package_id': manifest['package_id'], 'package_path': str(package),
            'model_code': asset.model_code, 'revision_warning': '; '.join(warnings),
            'timings_seconds': {'complete': round(time.perf_counter() - started, 4)}}


def clear_studio_cache(app_root):
    try:
        module = studio_module(app_root, 'readonly_cache')
    except (FileNotFoundError, ValueError):
        # A missing optional installation must not prevent clearing legacy caches.
        return {'removed_files': 0, 'removed_bytes': 0}
    with module.installation_cache_lease(app_root, create=True):
        return module.prune_cache(app_root, clear=True)


def prepare_garage(paths, payload, cancel_event, progress=None):
    from ...garage_index import GarageModelMissing, validate_vehicle_identity, validate_body_snapshot, resolve_body_vehicle, read_json
    from tools.livery.vehicle_assets import sha256_file
    started = time.perf_counter()
    identity = validate_vehicle_identity(payload.get('identity'))
    stock = payload.get('stock', False)
    if type(stock) is not bool or (stock and 'garage_build' in payload):
        raise ValueError('Stock preview cannot include a fitted build.')
    snapshot = None if stock else validate_body_snapshot(payload.get('garage_build'))
    game = str(payload.get('game_folder') or '')
    try:
        asset = resolve_body_vehicle(game, paths.vehicle_index, identity['car_id'],
                                    model_code=identity['model_code'], cancel_event=cancel_event)
        if 'model_source' in payload:
            from tools.livery.model_discovery import source_proof
            if source_proof(asset, cancel_event) != payload['model_source']:
                raise GarageModelMissing('The selected model changed. Reopen this car and check its source.')
    except GarageModelMissing as exc:
        return {'model_decision': {'state': 'missing', 'message': str(exc)}, 'identity': identity,
                'garage_fingerprint': 'stock' if stock else snapshot['fingerprint']}
    adapter = studio_module(paths.app_root, 'readonly_prepare')
    if cancel_event.is_set():
        raise InterruptedError('Garage build preview cancelled')
    result = (adapter.prepare_stock(paths.app_root, Path(game), asset,
                                    cancel_event=cancel_event, progress=progress) if stock else
              adapter.prepare_garage(paths.app_root, Path(game), asset, snapshot,
                                     cancel_event=cancel_event, progress=progress))
    if cancel_event.is_set():
        raise InterruptedError('Garage build preview cancelled')
    descriptor = Path(result['readonly_descriptor'])
    if sha256_file(descriptor) != result.get('readonly_descriptor_sha256'):
        raise ValueError('The prepared Garage preview changed. Please reopen it.')
    manifest = read_json(descriptor).get('manifest', {})
    vehicle = manifest.get('vehicle') or {}
    if (vehicle.get('car_id') != identity['car_id'] or vehicle.get('model_code') != identity['model_code']
            or manifest.get('inspection_runtime', {}).get('garage_build') != snapshot):
        raise ValueError('The prepared Garage preview does not match the selected body build.')
    preview_id = manifest.get('package_id')
    if not isinstance(preview_id, str) or not 0 < len(preview_id) <= 200:
        raise ValueError('The prepared Garage preview identity is missing.')
    return {**result, 'identity': identity, 'garage_fingerprint': 'stock' if stock else snapshot['fingerprint'],
            'preview_id': preview_id, 'model_code': asset.model_code,
            'timings_seconds': {'complete': round(time.perf_counter() - started, 4)}}

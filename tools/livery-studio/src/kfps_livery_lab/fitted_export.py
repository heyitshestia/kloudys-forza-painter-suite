"""Section-level export evidence from the prepared scene, never from a client claim."""
import numpy as np

from tools.livery.portable_mesh_converter import _accessor_array, _glb_payloads, PortableMeshConverterError
from .garage_build import effective_options
from .mask_pixels import read_mask_pixels
from .model import ValidationError
from .prepare import within


def _selected_options(parts, options, fitment):
    families = {row["part_type"] for row in options}
    if not parts or len(parts) > 128 or set(parts) != families:
        mismatch = sorted(set(parts) ^ families)
        raise ValidationError("The fitted export needs an exact selection for each component: " + ", ".join(mismatch))
    parents = {}
    for row in fitment.get("parent_map", []):
        parent, body = row["parent_upgrade_id"], row["body_option_id"]
        if parent in parents and parents[parent] != body:
            raise ValidationError(f"Ambiguous body compatibility for parent {parent}.")
        parents[parent] = body
    for family, ident in parts.items():
        if ident is None:  # Explicitly no selected option, not a request for stock.
            continue
        rows = [r for r in options if r["part_type"] == family and r["id"] == ident]
        if type(ident) is not int or len(rows) != 1 or rows[0].get("supported") is not True:
            raise ValidationError(f"Unavailable fitted component: {family} (ID {ident}). No substitute was used.")
        row = rows[0]
        parent = row.get("car_body_id")
        if family != "CarBody" and parent is not None and parent > 0 and (
                parent in fitment.get("unresolved_parent_ids", []) or parent not in parents
                or parents[parent] != parts.get("CarBody")):
            raise ValidationError(f"Cannot verify {family} (ID {ident}) against the selected body.")
    stock = {}
    for family in sorted(families, key=lambda key: key != "CarBody"):
        rows = [r for r in options if r["part_type"] == family and r.get("stock") is True]
        if family != "CarBody":
            rows = [r for r in rows if r.get("car_body_id", -1) <= 0 or (
                r["car_body_id"] in parents and parents[r["car_body_id"]] == stock.get("CarBody")
                and r["car_body_id"] not in fitment.get("unresolved_parent_ids", []))]
        if (len(rows) != 1 or rows[0].get("supported") is not True or
                sum(r["part_type"] == family and r["id"] == rows[0]["id"] for r in options) != 1):
            raise ValidationError(f"No unique verified stock {family} for comparison with ID {parts[family]}.")
        stock[family] = rows[0]["id"]
    return stock


def _sample(page, uv, channel):
    height, width = page.shape[:2]
    coord = uv * [width, height] - .5
    left = np.floor(coord).astype(int)
    frac = coord - left
    x, y = np.clip(left, [0, 0], [width-1, height-1]).T
    xx, yy = np.clip(left+1, [0, 0], [width-1, height-1]).T
    dx, dy = frac.T
    return ((1-dx)*page[y, x, channel] + dx*page[y, xx, channel])*(1-dy) + (
        (1-dx)*page[yy, x, channel] + dx*page[yy, xx, channel])*dy


def _triangles(document, binary, primitive):
    attrs = primitive["attributes"]
    if "TEXCOORD_3" not in attrs:
        raise ValidationError("The prepared paintable surface has no direct UV3.")
    def array(key, value_type):
        return _accessor_array(document, binary, attrs[key], component_type=5126, value_type=value_type)
    uv, normals, positions = array("TEXCOORD_3", "VEC2"), array("NORMAL", "VEC3"), array("POSITION", "VEC3")
    idx = primitive["indices"]
    component = document["accessors"][idx]["componentType"]
    if (component not in (5123, 5125) or primitive.get("mode", 4) != 4 or len(uv) != len(normals)
            or len(uv) != len(positions) or not all(np.isfinite(v).all() for v in (uv, normals, positions))):
        raise ValidationError("Unsupported fitted surface geometry.")
    indices = _accessor_array(document, binary, idx, component_type=component, value_type="SCALAR").reshape(-1, 3)
    return uv, normals, positions, indices


def _mapped_slots(geometry, sections, scale, page):
    """Positive witnesses only: interior UVs on indexed, nondegenerate triangles.

    The converter bakes world coordinates. Use Studio's direct-UV facing, mask
    threshold and slot tie order, not a mesh name, world projection or stock UV.
    No witness is not proof of game incompatibility; refuse rather than guess.
    """
    uv, normals, positions, indices = geometry
    seen = set()
    for start in range(0, len(indices), 8192):
        tris = indices[start:start+8192]
        tri_uv = uv[tris]
        a, b = tri_uv[:, 1]-tri_uv[:, 0], tri_uv[:, 2]-tri_uv[:, 0]
        pos = positions[tris]
        valid = (np.abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]) > 0) & (
            np.linalg.norm(np.cross(pos[:, 1]-pos[:, 0], pos[:, 2]-pos[:, 0]), axis=1) > 0)
        coords = tri_uv.mean(axis=1)*scale
        valid &= ((coords >= 0) & (coords <= 1)).all(axis=1)
        if not valid.any():
            continue
        coords = coords[valid]
        normal = normals[tris[valid]].mean(axis=1)
        best = np.full(len(coords), 127.5)
        winners = np.full(len(coords), -1)
        for section in sections:
            slot = section["slot_index"]
            coverage = _sample(page(slot//4), coords, slot%4)
            better = (normal @ section["facing"] > 0) & (coverage > best)
            winners[better], best[better] = slot, coverage[better]
        seen.update(np.unique(winners))
    return seen


def _mask_tiles(channel):
    # Prefix sums over 8x8 tiles bound all potentially active texels. False
    # positives block export; silence must imply no possible bilinear hit.
    h, w = channel.shape
    padded = np.pad(channel > 127, ((0, -h % 8), (0, -w % 8)))
    tiles = padded.reshape(padded.shape[0]//8, 8, padded.shape[1]//8, 8).any(axis=(1, 3))
    return np.pad(tiles.cumsum(0).cumsum(1), ((1, 0), (1, 0)))


def _can_affect(geometry, scale, size, tiles):
    uv, _, _, indices = geometry
    uv = uv.astype(np.float64)*scale
    for start in range(0, len(indices), 8192):
        tri = uv[indices[start:start+8192]]
        low, high = tri.min(axis=1), tri.max(axis=1)
        inside = ((high >= 0) & (low <= 1)).all(axis=1)
        # Cover the full triangle bounding box plus the bilinear filter border;
        # do not use lack of vertex/centroid samples as evidence of disjointness.
        maximum = np.asarray(size)-1
        x, y = (np.clip(np.floor(np.clip(low[inside],0,1)*size-1), 0, maximum).astype(int)//8).T
        xx, yy = (np.clip(np.ceil(np.clip(high[inside],0,1)*size+1), 0, maximum).astype(int)//8+1).T
        if (tiles[yy, xx]-tiles[yy, x]-tiles[y, xx]+tiles[y, x]).any():
            return True
    return False


def _brief(items, limit):
    return ", ".join(items[:limit]) + (f" (+{len(items)-limit} more)" if len(items)>limit else "")


def verify_fitted_sections(prepared, assets, workspace, parts, used):
    def artwork(sections):
        return "; ".join(f"{name}: {_brief(used[name], 2)}" for name in sorted(sections))
    try:
        issues = _verify(prepared, assets, workspace, parts, used)
    except ValidationError as exc:
        raise ValidationError(f"{exc} Artwork to verify: {artwork(used)}.") from exc
    except (KeyError, TypeError, ValueError, IndexError, OSError, PortableMeshConverterError) as exc:
        raise ValidationError("Configured body/parts: cannot verify prepared geometry or native masks. "
                              f"Artwork to verify: {artwork(used)}.") from exc
    if issues:
        reasons = "; ".join(f"{name}: {_brief(sorted(issues[name]), 3)}" for name in sorted(issues))
        raise ValidationError(f"Cannot verify stock-compatible surfaces on {reasons}. Move or hide: {artwork(issues)}.")


def _verify(prepared, assets, workspace, parts, used):
    config = prepared["editor_config"]
    runtime = prepared["manifest"]["inspection_runtime"]
    document, binary = _glb_payloads(within(assets["api/local-mesh"][0], workspace))
    scene = document["scenes"][document.get("scene", 0)]
    fidelity = runtime.get("fidelity", {})
    options = effective_options(scene["extras"]["kfps_part_options"], fidelity.get("part_names"))
    stock = _selected_options(parts, options, fidelity.get("body_compatibility") or {})
    sections = sorted(config["sections"], key=lambda row: row["slot_index"])
    size = runtime["render_contract"]["mask_size"]
    pages = {}
    def page(index):
        if index not in pages:
            path = within(assets[f"api/local-render/mask/{index}"][0], workspace)
            pages[index] = np.frombuffer(read_mask_pixels(path, size), dtype=np.uint8, offset=8).reshape(size[1], size[0], 4)
        return pages[index]

    scale = np.asarray(config["uv_scale"], dtype=float)
    if scale.shape != (2,) or not np.isfinite(scale).all() or not (scale > 0).all():
        raise ValidationError("The prepared car has no valid native UV scale.")
    wing_override = parts.get("RearWing") != stock.get("RearWing")
    fitted_wing_surface = False
    tiles, affected, represented = {}, {}, set()
    missing = set(used)
    for node_id in scene["nodes"]:
        node = document["nodes"][node_id]
        if {"matrix", "scale", "rotation", "translation", "children"}.intersection(node):
            raise ValidationError("The prepared fitted scene does not have baked geometry.")
        mesh = document["meshes"][node["mesh"]]
        meta = mesh["extras"]
        family, members = meta["kfps_part_type"], meta["kfps_part_option_ids"]
        if not isinstance(members, list) or any(type(i) is not int for i in members) or (members and family not in stock):
            raise ValidationError("Unknown fitted mesh membership.")
        if mesh["primitives"]:
            represented.update((family, ident) for ident in members)
        on_stock = not members or stock[family] in members
        on_fit = not members or parts[family] in members
        if not (on_stock or on_fit):
            continue
        changed = on_stock != on_fit
        difference = f"{family} (stock {stock.get(family)}, fitted {parts.get(family)})"
        role = meta["kfps_role"]
        if role not in ("paint", "glass", "dark", "trim", "hidden"):
            raise ValidationError(f"Unknown surface role on {family}; cannot compare the fitted geometry.")
        if meta.get("kfps_static_render_purpose") in ("shadow-only", "wheel-motion-blur"):
            continue
        if changed and family == "RearWing" and "Spoiler" in used:
            affected.setdefault("Spoiler", set()).add(difference)
        if changed and meta.get("kfps_unpaintable_surface_role") in ("paint","glass"):
            domain = "body" if meta["kfps_unpaintable_surface_role"] == "paint" else "glass"
            for s in sections:
                if s["kind"] == domain and s["section"] in used:
                    affected.setdefault(s["section"], set()).add(difference + " has an unmapped surface")
        if role not in ("paint", "glass"):
            continue
        if (meta.get("kfps_livery_mapping") != "native-uv3-car-mask" or meta.get("kfps_projection_sides") != 0
                or type(meta.get("kfps_allowed_sides")) is not int or not 0 < meta["kfps_allowed_sides"] < 2048):
            raise ValidationError(f"No verified native mapping for the prepared {family} surface.")
        eligible = [row for row in sections if row["kind"] == ("body" if role == "paint" else "glass")
                    and meta["kfps_allowed_sides"] & (1 << row["slot_index"])]
        if on_fit and family=="RearWing" and parts.get(family) in members and any(s["section"]=="Spoiler" for s in eligible):
            fitted_wing_surface = True
        candidates = [s for s in eligible if s["section"] in used] if changed else [
            s for s in eligible if s["section"] in missing and (
            s["section"] != "Spoiler" or not wing_override or family == "RearWing" and parts["RearWing"] in members)]
        if not candidates:
            continue
        for primitive in mesh["primitives"]:
            geometry = _triangles(document, binary, primitive)
            if changed:
                for s in candidates:
                    slot, name = s["slot_index"], s["section"]
                    if slot not in tiles:
                        tiles[slot] = _mask_tiles(page(slot//4)[:, :, slot%4])
                    if _can_affect(geometry, scale, size, tiles[slot]):
                        affected.setdefault(name, set()).add(difference)
            else:
                seen = _mapped_slots(geometry, eligible, scale, page)
                missing.difference_update(s["section"] for s in candidates if s["slot_index"] in seen)
    for option in options:
        family, ident = option["part_type"], option["id"]
        if ident in (stock[family], parts[family]) and (family, ident) not in represented and option.get("empty") is not True:
            raise ValidationError(f"No geometry for {family} (ID {ident}); cannot compare stock and fitted artwork.")
    if "Spoiler" in used and wing_override and not fitted_wing_surface:
        wing = f"RearWing (stock {stock['RearWing']}, fitted {parts['RearWing']})"
        reasons = affected.setdefault("Spoiler", set())
        reasons.discard(wing)
        reasons.add(wing + " has no tagged paintable Spoiler surface")
    for name in missing:
        affected.setdefault(name, {"no verified direct native UV/mask mapping"})
    return affected

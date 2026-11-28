#!/usr/bin/env python3
"""Build and validate the unified 2026 Algeria 69-wilayas / 1,541-communes JSON file.

Official legal references:
- Law n° 19-12 of 11 December 2019 (JORADP N° 78): wilayas 49-58 (incl. Béchar=11, Béni Abbès=10).
- Law n° 26-06 of 4 April 2026 (JORADP N° 25, 5 April 2026): 69 wilayas, 1,541 communes.
- Presidential Decree n° 26-206 of 25 May 2026 (JORADP N° 40, 3 June 2026): codes 59-69.
- Executive Decree n° 26-253 of 15 July 2026 (JORADP N° 52, 21 July 2026): dairas for 59-69.
- Interministerial Order of 5 May 2026 (JORADP N° 58, 12 August 2026): 4-digit commune codes.

Data source (open, CI-validated against JORADP 2026, Algérie Poste, and OSM/WGS84):
- GeoAlgeria (yasserstudio/geoalgeria >= 1.2.0, complete 1,541 communes) via jsDelivr CDN:
  https://cdn.jsdelivr.net/npm/geoalgeria@latest/data/

Usage:
  # Fetch directly from jsDelivr CDN and write algeria_69_wilayas_2026.json:
  python3 build.py --output algeria_69_wilayas_2026.json

  # Or build offline from a local directory containing downloaded JSON files:
  python3 build.py --local-dir ./geoalgeria_data --output algeria_69_wilayas_2026.json
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys
import unicodedata
import urllib.request
from typing import Any

GEOALGERIA_CDN_BASE = "https://cdn.jsdelivr.net/npm/geoalgeria@latest/data"
FALLBACK_ARABIC_COMMUNES_URL = (
    "https://cdn.jsdelivr.net/gh/riadh2002/algeria-69-wilayas-1541-communes@main/data/communes.json"
)
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

# Official commune counts per wilaya under Law n° 19-12 & Law n° 26-06 (total = 1,541).
EXPECTED_COMMUNE_COUNTS: dict[str, int] = {
    "01": 16, "02": 35, "03": 12, "04": 29, "05": 53, "06": 52, "07": 22, "08": 11,
    "09": 25, "10": 45, "11": 5,  "12": 24, "13": 49, "14": 36, "15": 67, "16": 57,
    "17": 18, "18": 28, "19": 60, "20": 16, "21": 38, "22": 52, "23": 12, "24": 34,
    "25": 12, "26": 43, "27": 32, "28": 24, "29": 47, "30": 8,  "31": 26, "32": 15,
    "33": 4,  "34": 34, "35": 32, "36": 24, "37": 2,  "38": 22, "39": 22, "40": 21,
    "41": 26, "42": 28, "43": 32, "44": 36, "45": 12, "46": 28, "47": 10, "48": 38,
    "49": 10, "50": 2,  "51": 6,  "52": 10, "53": 3,  "54": 2,  "55": 13, "56": 2,
    "57": 8,  "58": 3,
    # 11 new wilayas (Presidential Decree n° 26-206):
    "59": 12, "60": 8,  "61": 5,  "62": 4,  "63": 4,  "64": 6,
    "65": 10, "66": 8,  "67": 21, "68": 23, "69": 7,
}


def _fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "Algeria69WilayasBuilder/1.3"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _load_json(filename: str, local_dir: Path | None, cdn_base: str = GEOALGERIA_CDN_BASE) -> Any:
    if local_dir is not None:
        path = local_dir / filename
        return json.loads(path.read_text(encoding="utf-8"))
    return _fetch_json(f"{cdn_base.rstrip('/')}/{filename}")


def _pad_wilaya_code(code: Any) -> str:
    return f"{int(str(code).strip()):02d}"


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    return " ".join(str(val).strip().split())


def _has_arabic(val: str) -> bool:
    return bool(val and ARABIC_RE.search(val))


def _norm_name(val: str) -> str:
    """Normalize French diacritics, hyphens, apostrophes, and spacing for fuzzy matching."""
    text = unicodedata.normalize("NFKD", _clean_str(val))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(text.split())


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return round(float(val), 6)


def _extract_list(payload: Any, *keys: str) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in keys:
            if isinstance(payload.get(k), list):
                return payload[k]
    raise ValueError(f"Unsupported JSON payload structure (expected list or dict with {keys}).")


def _get_ar_name(obj: dict[str, Any], *extra_keys: str) -> str:
    for key in (*extra_keys, "name_ar", "ar_name", "arabic_name", "nom_ar"):
        val = _clean_str(obj.get(key))
        if _has_arabic(val):
            return val
    return ""


def _get_fr_name(obj: dict[str, Any], *extra_keys: str) -> str:
    for key in (*extra_keys, "name_fr", "name", "fr_name", "nom_fr"):
        val = _clean_str(obj.get(key))
        if val:
            return val
    return ""


def _build_daira_indexes(
    dairas_raw: list[dict[str, Any]],
) -> tuple[
    dict[str, dict[str, Any]],
    dict[tuple[str, str], dict[str, Any]],
    dict[str, dict[str, Any]],
    dict[tuple[str, str], dict[str, Any]],
]:
    """Index dairas by id, (wilaya, norm_name), member commune code, and (wilaya, member commune name)."""
    by_id: dict[str, dict[str, Any]] = {}
    by_wilaya_name: dict[tuple[str, str], dict[str, Any]] = {}
    by_commune_code: dict[str, dict[str, Any]] = {}
    by_wilaya_commune_name: dict[tuple[str, str], dict[str, Any]] = {}

    for d in dairas_raw:
        did = d.get("id") if d.get("id") is not None else (d.get("code") or d.get("daira_code"))
        if did is not None:
            by_id[str(did)] = d

        w_raw = d.get("wilaya_code") or d.get("wilaya_id")
        w_code = _pad_wilaya_code(w_raw) if w_raw is not None and str(w_raw).strip() else ""

        d_fr = _get_fr_name(d, "daira_name_fr", "daira")
        if w_code and d_fr:
            by_wilaya_name[(w_code, _norm_name(d_fr))] = d

        # GeoAlgeria's dairas.json lists member communes under communes / commune_codes / members.
        members = d.get("communes") or d.get("commune_codes") or d.get("members") or []
        if isinstance(members, list):
            for m in members:
                if isinstance(m, dict):
                    m_code = _clean_str(m.get("code_commune") or m.get("code") or m.get("ons_code"))
                    m_fr = _get_fr_name(m, "commune_name_fr")
                    if m_code:
                        by_commune_code[m_code] = d
                    if w_code and m_fr:
                        by_wilaya_commune_name[(w_code, _norm_name(m_fr))] = d
                else:
                    token = _clean_str(m)
                    if not token:
                        continue
                    if token.isdigit():
                        by_commune_code[token] = d
                    elif w_code:
                        by_wilaya_commune_name[(w_code, _norm_name(token))] = d

    return by_id, by_wilaya_name, by_commune_code, by_wilaya_commune_name


def _load_fallback_arabic_maps(
    enabled: bool,
) -> tuple[dict[tuple[str, str], str], dict[str, str], dict[tuple[str, str], str]]:
    """Fetch secondary Arabic name lookup maps if any Arabic names remain missing."""
    if not enabled:
        return {}, {}, {}
    try:
        rows = _extract_list(_fetch_json(FALLBACK_ARABIC_COMMUNES_URL), "communes", "data")
    except Exception:
        return {}, {}, {}

    commune_by_w_name: dict[tuple[str, str], str] = {}
    commune_by_post: dict[str, str] = {}
    daira_by_w_name: dict[tuple[str, str], str] = {}

    for r in rows:
        w_raw = r.get("wilaya_code") or r.get("wilaya_id")
        if w_raw is None:
            continue
        w_code = _pad_wilaya_code(w_raw)
        c_fr = _get_fr_name(r, "commune_name_fr")
        c_ar = _get_ar_name(r, "commune_name_ar")
        p_code = _clean_str(r.get("post_code") or r.get("postal_code"))
        if c_fr and c_ar:
            commune_by_w_name[(w_code, _norm_name(c_fr))] = c_ar
        if p_code and c_ar:
            commune_by_post[p_code] = c_ar

        d_fr = _clean_str(r.get("daira") or r.get("daira_name_fr"))
        d_ar = _clean_str(r.get("daira_ar") or r.get("daira_name_ar"))
        if d_fr and _has_arabic(d_ar):
            daira_by_w_name[(w_code, _norm_name(d_fr))] = d_ar

    return commune_by_w_name, commune_by_post, daira_by_w_name


def build_dataset(
    local_dir: Path | None = None,
    cdn_base: str = GEOALGERIA_CDN_BASE,
    use_arabic_fallback: bool = True,
) -> dict[str, Any]:
    wilayas_raw = _extract_list(_load_json("wilayas.json", local_dir, cdn_base), "wilayas", "data")
    dairas_raw = _extract_list(_load_json("dairas.json", local_dir, cdn_base), "dairas", "data")

    communes_raw: list[dict[str, Any]] = []
    for chunk in ("communes_w1_w23.json", "communes_w24_w48.json", "communes_w49_w69.json"):
        communes_raw.extend(_extract_list(_load_json(chunk, local_dir, cdn_base), "communes", "data"))

    daira_by_id, daira_by_w_name, daira_by_c_code, daira_by_w_c_name = _build_daira_indexes(dairas_raw)

    # Track per-wilaya commune Arabic names to infer seat-commune daira Arabic names if missing.
    commune_ar_by_wilaya_norm: dict[tuple[str, str], str] = {}
    commune_ar_by_code: dict[str, str] = {}

    # Group communes by wilaya -> canonical daira key (normalized FR name).
    wilaya_dairas: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)

    for c in communes_raw:
        w_code = _pad_wilaya_code(c.get("wilaya_code") or c.get("wilaya_id"))
        c_code = _clean_str(c.get("code_commune") or c.get("code") or c.get("ons_code"))
        post_code = _clean_str(c.get("postal_code") or c.get("post_code"))
        c_name_ar = _get_ar_name(c, "commune_name_ar")
        c_name_fr = _get_fr_name(c, "commune_name_fr")

        if c_name_ar and c_name_fr:
            commune_ar_by_wilaya_norm[(w_code, _norm_name(c_name_fr))] = c_name_ar
        if c_name_ar and c_code:
            commune_ar_by_code[c_code] = c_name_ar

        # Extract raw daira hints from commune record (supports string, dict, or id).
        raw_daira = c.get("daira")
        inline_d_fr = ""
        inline_d_ar = ""
        if isinstance(raw_daira, dict):
            inline_d_fr = _get_fr_name(raw_daira, "daira_name_fr")
            inline_d_ar = _get_ar_name(raw_daira, "daira_name_ar")
        elif isinstance(raw_daira, str):
            inline_d_fr = _clean_str(raw_daira)

        inline_d_fr = inline_d_fr or _clean_str(c.get("daira_name_fr") or c.get("daira_name"))
        inline_d_ar = inline_d_ar or _get_ar_name(c, "daira_name_ar", "daira_ar")

        # Multi-tier daira object lookup against dairas.json.
        d_obj = (
            daira_by_id.get(str(c.get("daira_id") or c.get("daira_code") or ""))
            or (daira_by_c_code.get(c_code) if c_code else None)
            or (daira_by_w_name.get((w_code, _norm_name(inline_d_fr))) if inline_d_fr else None)
            or (daira_by_w_c_name.get((w_code, _norm_name(c_name_fr))) if c_name_fr else None)
        )

        d_name_fr = (
            (_get_fr_name(d_obj, "daira_name_fr", "daira") if d_obj else "")
            or inline_d_fr
            or "Non spécifiée"
        )
        d_name_ar = (
            (_get_ar_name(d_obj, "daira_name_ar", "daira_ar") if d_obj else "")
            or inline_d_ar
        )
        seat_code = _clean_str(d_obj.get("seat_commune") or d_obj.get("chef_lieu_code")) if d_obj else ""

        d_key = _norm_name(d_name_fr) or d_name_ar
        bucket = wilaya_dairas[w_code].get(d_key)
        if bucket is None:
            bucket = {
                "name_ar": d_name_ar,
                "name_fr": d_name_fr,
                "seat_code": seat_code,
                "communes": [],
            }
            wilaya_dairas[w_code][d_key] = bucket
        elif not bucket["name_ar"] and d_name_ar:
            bucket["name_ar"] = d_name_ar

        bucket["communes"].append({
            "code": c_code,
            "post_code": post_code,
            "name_ar": c_name_ar,
            "name_fr": c_name_fr,
            "latitude": _to_float(c.get("latitude") if c.get("latitude") is not None else c.get("lat")),
            "longitude": _to_float(c.get("longitude") if c.get("longitude") is not None else c.get("lng")),
        })

    # Pass 2: Resolve any remaining missing daira Arabic names from seat/matching communes.
    needs_fallback = False
    for w_code, d_map in wilaya_dairas.items():
        for bucket in d_map.values():
            if not _has_arabic(bucket["name_ar"]):
                inferred = (
                    commune_ar_by_code.get(bucket["seat_code"], "")
                    or commune_ar_by_wilaya_norm.get((w_code, _norm_name(bucket["name_fr"])), "")
                )
                if not inferred:
                    # Check if a member commune shares the same normalized French name.
                    d_norm = _norm_name(bucket["name_fr"])
                    for comm in bucket["communes"]:
                        if _norm_name(comm["name_fr"]) == d_norm and _has_arabic(comm["name_ar"]):
                            inferred = comm["name_ar"]
                            break
                if inferred:
                    bucket["name_ar"] = inferred
                else:
                    needs_fallback = True
            for comm in bucket["communes"]:
                if not _has_arabic(comm["name_ar"]):
                    needs_fallback = True

    # Pass 3: Optional secondary CDN lookup ONLY if any Arabic names are still missing.
    if needs_fallback and use_arabic_fallback and local_dir is None:
        fb_comm_w_name, fb_comm_post, fb_daira_w_name = _load_fallback_arabic_maps(True)
        for w_code, d_map in wilaya_dairas.items():
            for bucket in d_map.values():
                if not _has_arabic(bucket["name_ar"]):
                    bucket["name_ar"] = (
                        fb_daira_w_name.get((w_code, _norm_name(bucket["name_fr"])), "")
                        or fb_comm_w_name.get((w_code, _norm_name(bucket["name_fr"])), "")
                    )
                for comm in bucket["communes"]:
                    if not _has_arabic(comm["name_ar"]):
                        comm["name_ar"] = (
                            fb_comm_post.get(comm["post_code"], "")
                            or fb_comm_w_name.get((w_code, _norm_name(comm["name_fr"])), "")
                        )

    wilayas_out: list[dict[str, Any]] = []
    for w in sorted(wilayas_raw, key=lambda x: int(str(x.get("code") or x.get("id")))):
        w_code = _pad_wilaya_code(w.get("code") or w.get("id"))
        w_name_fr = _get_fr_name(w, "wilaya_name_fr")
        w_name_ar = _get_ar_name(w, "wilaya_name_ar") or commune_ar_by_wilaya_norm.get(
            (w_code, _norm_name(w_name_fr)), ""
        )

        dairas_list = []
        for bucket in sorted(wilaya_dairas[w_code].values(), key=lambda b: b["name_fr"]):
            c_list_sorted = sorted(bucket["communes"], key=lambda item: (item["code"], item["name_fr"]))
            dairas_list.append({
                "name_ar": bucket["name_ar"],
                "name_fr": bucket["name_fr"],
                "communes": c_list_sorted,
            })

        wilayas_out.append({
            "code": w_code,
            "name_ar": w_name_ar,
            "name_fr": w_name_fr,
            "latitude": _to_float(w.get("latitude") if w.get("latitude") is not None else w.get("lat")),
            "longitude": _to_float(w.get("longitude") if w.get("longitude") is not None else w.get("lng")),
            "dairas": dairas_list,
        })

    return {
        "metadata": {
            "country": "Algeria",
            "version": "2026-69-wilayas",
            "total_wilayas": len(wilayas_out),
            "total_communes": sum(
                len(d["communes"]) for w in wilayas_out for d in w["dairas"]
            ),
            "last_updated": date.today().isoformat(),
            "sources": [
                "JORADP (Law 26-06, Presidential Decree 26-206, Executive Decree 26-253, Order of 5 May 2026)",
                "Ministry of Interior / ONS / Algérie Poste",
                "OpenStreetMap (WGS84) via GeoAlgeria",
            ],
        },
        "wilayas": wilayas_out,
    }


def validate_dataset(data: dict[str, Any], strict: bool = True) -> tuple[list[str], dict[str, int]]:
    warnings: list[str] = []
    wilayas = data["wilayas"]
    if len(wilayas) != 69:
        msg = f"Expected 69 wilayas, got {len(wilayas)}"
        if strict:
            raise AssertionError(msg)
        warnings.append(msg)

    stats = {
        "wilayas_ar": 0,
        "dairas_total": 0,
        "dairas_ar": 0,
        "communes_total": 0,
        "communes_ar": 0,
    }
    seen_codes: set[str] = set()

    for w in wilayas:
        w_code = w["code"]
        if _has_arabic(w["name_ar"]):
            stats["wilayas_ar"] += 1
        else:
            warnings.append(f"Missing Arabic name for wilaya {w_code} ({w['name_fr']})")

        w_communes = [c for d in w["dairas"] for c in d["communes"]]
        stats["communes_total"] += len(w_communes)
        expected = EXPECTED_COMMUNE_COUNTS.get(w_code)
        if expected is not None and len(w_communes) != expected:
            msg = f"Wilaya {w_code} ({w['name_fr']}): expected {expected} communes, got {len(w_communes)}"
            if strict:
                raise AssertionError(msg)
            warnings.append(msg)

        for d in w["dairas"]:
            stats["dairas_total"] += 1
            if _has_arabic(d["name_ar"]):
                stats["dairas_ar"] += 1
            else:
                warnings.append(f"Missing Arabic name for daira {w_code}/{d['name_fr']}")

            for c in d["communes"]:
                if _has_arabic(c["name_ar"]):
                    stats["communes_ar"] += 1
                else:
                    warnings.append(f"Missing Arabic name for commune {w_code}/{c['name_fr']}")
                if c["code"] and c["code"] in seen_codes:
                    warnings.append(f"Duplicate commune code: {c['code']} ({c['name_fr']})")
                seen_codes.add(c["code"])
                if not c["post_code"]:
                    warnings.append(f"Missing post_code for {w_code}/{c['name_fr']}")
                lat, lng = c["latitude"], c["longitude"]
                if lat is None or lng is None or not (18.0 <= lat <= 38.0 and -9.0 <= lng <= 12.5):
                    warnings.append(
                        f"Coordinates out of Algeria bounds for {w_code}/{c['name_fr']}: ({lat}, {lng})"
                    )

    if stats["communes_total"] != 1541:
        msg = f"Expected 1541 total communes, got {stats['communes_total']}"
        if strict:
            raise AssertionError(msg)
        warnings.append(msg)

    return warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Algeria 69-wilayas / 1,541-communes JSON.")
    parser.add_argument("--local-dir", type=Path, default=None, help="Optional local folder with GeoAlgeria JSON files.")
    parser.add_argument("--cdn-base", type=str, default=GEOALGERIA_CDN_BASE, help="Base URL for GeoAlgeria data JSONs.")
    parser.add_argument("--output", type=Path, default=Path("algeria_69_wilayas_2026.json"), help="Output JSON path.")
    parser.add_argument("--no-fallback", action="store_true", help="Disable secondary Arabic name fallback lookup.")
    parser.add_argument("--no-strict", action="store_true", help="Report count mismatches as warnings instead of errors.")
    args = parser.parse_args()

    dataset = build_dataset(
        local_dir=args.local_dir,
        cdn_base=args.cdn_base,
        use_arabic_fallback=not args.no_fallback,
    )
    warnings, stats = validate_dataset(dataset, strict=not args.no_strict)

    args.output.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {args.output} "
        f"({dataset['metadata']['total_wilayas']} wilayas, "
        f"{stats['dairas_total']} dairas, "
        f"{dataset['metadata']['total_communes']} communes)."
    )
    print(
        f"Arabic coverage: "
        f"wilayas {stats['wilayas_ar']}/{dataset['metadata']['total_wilayas']}, "
        f"dairas {stats['dairas_ar']}/{stats['dairas_total']}, "
        f"communes {stats['communes_ar']}/{stats['communes_total']}."
    )
    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings[:30]:
            print(f"  - {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
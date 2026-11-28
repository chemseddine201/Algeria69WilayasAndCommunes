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
  python3 build_algeria_69_wilayas.py --output algeria_69_wilayas_2026.json

  # Or build offline from a local directory containing downloaded JSON files:
  python3 build_algeria_69_wilayas.py --local-dir ./geoalgeria_data --output algeria_69_wilayas_2026.json
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import sys
import urllib.request
from typing import Any

GEOALGERIA_CDN_BASE = "https://cdn.jsdelivr.net/npm/geoalgeria@latest/data"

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
    req = urllib.request.Request(url, headers={"User-Agent": "Algeria69WilayasBuilder/1.2"})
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


def build_dataset(local_dir: Path | None = None, cdn_base: str = GEOALGERIA_CDN_BASE) -> dict[str, Any]:
    wilayas_raw = _extract_list(_load_json("wilayas.json", local_dir, cdn_base), "wilayas", "data")
    dairas_raw = _extract_list(_load_json("dairas.json", local_dir, cdn_base), "dairas", "data")

    communes_raw: list[dict[str, Any]] = []
    for chunk in ("communes_w1_w23.json", "communes_w24_w48.json", "communes_w49_w69.json"):
        communes_raw.extend(_extract_list(_load_json(chunk, local_dir, cdn_base), "communes", "data"))

    # Index dairas by id/code for flexible joining.
    daira_by_id: dict[str, dict[str, Any]] = {}
    for d in dairas_raw:
        did = d.get("id") or d.get("code") or d.get("daira_code")
        if did is not None:
            daira_by_id[str(did)] = d

    # Group communes by wilaya -> daira.
    wilaya_dairas: dict[str, dict[tuple[str, str], list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for c in communes_raw:
        w_code = _pad_wilaya_code(c.get("wilaya_code") or c.get("wilaya_id"))
        d_obj = daira_by_id.get(str(c.get("daira_id") or c.get("daira_code") or ""))

        d_name_ar = _clean_str(
            c.get("daira_name_ar") or c.get("daira_ar") or (d_obj.get("name_ar") if d_obj else "")
        )
        d_name_fr = _clean_str(
            c.get("daira_name_fr") or c.get("daira") or (d_obj.get("name_fr") if d_obj else "")
        )
        if not d_name_fr and not d_name_ar:
            d_name_fr = "Non spécifiée"
            d_name_ar = "غير محددة"

        c_code = _clean_str(c.get("code_commune") or c.get("code") or c.get("ons_code"))
        post_code = _clean_str(c.get("postal_code") or c.get("post_code"))

        commune_entry = {
            "code": c_code,
            "post_code": post_code,
            "name_ar": _clean_str(c.get("name_ar") or c.get("commune_name_ar")),
            "name_fr": _clean_str(c.get("name_fr") or c.get("name") or c.get("commune_name_fr")),
            "latitude": _to_float(c.get("latitude") if c.get("latitude") is not None else c.get("lat")),
            "longitude": _to_float(c.get("longitude") if c.get("longitude") is not None else c.get("lng")),
        }
        wilaya_dairas[w_code][(d_name_ar, d_name_fr)].append(commune_entry)

    wilayas_out: list[dict[str, Any]] = []
    for w in sorted(wilayas_raw, key=lambda x: int(str(x.get("code") or x.get("id")))):
        w_code = _pad_wilaya_code(w.get("code") or w.get("id"))
        dairas_list = []
        for (d_ar, d_fr), c_list in sorted(
            wilaya_dairas[w_code].items(), key=lambda item: item[0][1]
        ):
            c_list_sorted = sorted(c_list, key=lambda item: (item["code"], item["name_fr"]))
            dairas_list.append({
                "name_ar": d_ar,
                "name_fr": d_fr,
                "communes": c_list_sorted,
            })

        wilayas_out.append({
            "code": w_code,
            "name_ar": _clean_str(w.get("name_ar")),
            "name_fr": _clean_str(w.get("name_fr") or w.get("name")),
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


def validate_dataset(data: dict[str, Any], strict: bool = True) -> list[str]:
    warnings: list[str] = []
    wilayas = data["wilayas"]
    if len(wilayas) != 69:
        msg = f"Expected 69 wilayas, got {len(wilayas)}"
        if strict:
            raise AssertionError(msg)
        warnings.append(msg)

    total_communes = 0
    seen_codes: set[str] = set()
    for w in wilayas:
        w_code = w["code"]
        w_communes = [c for d in w["dairas"] for c in d["communes"]]
        total_communes += len(w_communes)
        expected = EXPECTED_COMMUNE_COUNTS.get(w_code)
        if expected is not None and len(w_communes) != expected:
            msg = f"Wilaya {w_code} ({w['name_fr']}): expected {expected} communes, got {len(w_communes)}"
            if strict:
                raise AssertionError(msg)
            warnings.append(msg)

        for c in w_communes:
            if c["code"] and c["code"] in seen_codes:
                warnings.append(f"Duplicate commune code: {c['code']} ({c['name_fr']})")
            seen_codes.add(c["code"])
            if not c["post_code"]:
                warnings.append(f"Missing post_code for {w_code}/{c['name_fr']}")
            lat, lng = c["latitude"], c["longitude"]
            if lat is None or lng is None or not (18.0 <= lat <= 38.0 and -9.0 <= lng <= 12.5):
                warnings.append(f"Coordinates out of Algeria bounds for {w_code}/{c['name_fr']}: ({lat}, {lng})")

    if total_communes != 1541:
        msg = f"Expected 1541 total communes, got {total_communes}"
        if strict:
            raise AssertionError(msg)
        warnings.append(msg)

    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Algeria 69-wilayas / 1,541-communes JSON.")
    parser.add_argument("--local-dir", type=Path, default=None, help="Optional local folder with GeoAlgeria JSON files.")
    parser.add_argument("--cdn-base", type=str, default=GEOALGERIA_CDN_BASE, help="Base URL for GeoAlgeria data JSONs.")
    parser.add_argument("--output", type=Path, default=Path("algeria_69_wilayas_2026.json"), help="Output JSON path.")
    parser.add_argument("--no-strict", action="store_true", help="Report count mismatches as warnings instead of errors.")
    args = parser.parse_args()

    dataset = build_dataset(local_dir=args.local_dir, cdn_base=args.cdn_base)
    warnings = validate_dataset(dataset, strict=not args.no_strict)

    args.output.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} ({dataset['metadata']['total_wilayas']} wilayas, {dataset['metadata']['total_communes']} communes).")
    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings[:20]:
            print(f"  - {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
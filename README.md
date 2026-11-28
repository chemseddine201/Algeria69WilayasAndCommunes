# Algeria 69 Wilayas & 1,541 Communes (2026 Official Dataset)

A clean, unified, UTF-8 hierarchical JSON dataset of Algeria's complete administrative and geographic division (**69 wilayas**, all **daïras**, and **1,541 communes**), updated for the **2026 territorial reform** (**Law n° 26-06** and **Presidential Decree n° 26-206**).

Each record includes official bilingual names (Arabic and French), official commune codes, Algérie Poste postal codes, and WGS84 geographic coordinates (`latitude`, `longitude`), validated programmatically against official *Journal Officiel* (JORADP) commune counts.

## Repository Contents

| File | Description |
| :--- | :--- |
| `algeria_69_wilayas_2026.json` | Complete hierarchical dataset (`wilayas` -> `dairas` -> `communes`) in UTF-8 JSON. |
| `build.py` | Zero-dependency Python 3 script to rebuild and strictly validate the dataset from source. |
| `README.md` | Documentation, JSON schema, legal references, and developer notes. |

## JSON Schema

```json
{
  "metadata": {
    "country": "Algeria",
    "version": "2026-69-wilayas",
    "total_wilayas": 69,
    "total_communes": 1541,
    "last_updated": "2026-11-28",
    "sources": [
      "JORADP (Law 26-06, Presidential Decree 26-206, Executive Decree 26-253, Order of 5 May 2026)",
      "Ministry of Interior / ONS / Algérie Poste",
      "OpenStreetMap (WGS84) via GeoAlgeria"
    ]
  },
  "wilayas": [
    {
      "code": "59",
      "name_ar": "آفلو",
      "name_fr": "Aflou",
      "latitude": 34.1128,
      "longitude": 2.1022,
      "dairas": [
        {
          "name_ar": "آفلو",
          "name_fr": "Aflou",
          "communes": [
            {
              "code": "5901",
              "post_code": "03400",
              "name_ar": "آفلو",
              "name_fr": "Aflou",
              "latitude": 34.1128,
              "longitude": 2.1022
            }
          ]
        }
      ]
    }
  ]
}
```

## The 11 New Wilayas (2026 Reform: Codes 59–69)

Created under **Law n° 26-06 of 4 April 2026** and numbered by **Presidential Decree n° 26-206 of 25 May 2026**, comprising **40 daïras** and **108 communes** reassigned from 10 mother wilayas while keeping the national total at **1,541 communes**:

| Code | Name (AR) | Name (FR) | Mother Wilaya | Daïras | Communes |
| :--- | :--- | :--- | :--- | :---: | :---: |
| **59** | آفلو | Aflou | Laghouat (`03`) | 5 | 12 |
| **60** | بريكة | Barika | Batna (`05`) | 3 | 8 |
| **61** | القنطرة | El Kantara | Biskra (`07`) | 3 | 5 |
| **62** | بئر العاتر | Bir El Ater | Tébessa (`12`) | 2 | 4 |
| **63** | العريشة | El Aricha | Tlemcen (`13`) | 2 | 4 |
| **64** | قصر الشلالة | Ksar Chellala | Tiaret (`14`) | 2 | 6 |
| **65** | عين وسارة | Aïn Ouessara | Djelfa (`17`) | 4 | 10 |
| **66** | مسعد | Messaad | Djelfa (`17`) | 2 | 8 |
| **67** | قصر البخاري | Ksar El Boukhari | Médéa (`26`) | 6 | 21 |
| **68** | بوسعادة | Bou Saâda | M'Sila (`28`) | 8 | 23 |
| **69** | الأبيض سيدي الشيخ | El Abiodh Sidi Cheikh | El Bayadh (`32`) | 3 | 7 |

## Usage Examples

### Python

```python
import json

with open("algeria_69_wilayas_2026.json", encoding="utf-8") as f:
    data = json.load(f)

print(data["metadata"]["total_wilayas"], data["metadata"]["total_communes"])

# Find a wilaya by code
aflou = next(w for w in data["wilayas"] if w["code"] == "59")
print(aflou["name_ar"], aflou["name_fr"], len(aflou["dairas"]))
```

### JavaScript / TypeScript

```js
import data from "./algeria_69_wilayas_2026.json" with { type: "json" };

const wilaya = data.wilayas.find((w) => w.code === "59");
const communes = wilaya.dairas.flatMap((d) => d.communes);
console.log(wilaya.name_fr, communes.length);
```

### PHP

```php
<?php
$data = json_decode(file_get_contents('algeria_69_wilayas_2026.json'), true);
foreach ($data['wilayas'] as $wilaya) {
    echo "{$wilaya['code']} - {$wilaya['name_fr']} ({$wilaya['name_ar']})\n";
}
```

## Rebuilding & Validating the Dataset

Requires Python 3.10+ (standard library only, no external packages):

```bash
python3 build.py --output algeria_69_wilayas_2026.json
```

The script fetches the latest upstream records from [GeoAlgeria](https://github.com/yasserstudio/geoalgeria) via [jsDelivr CDN](https://cdn.jsdelivr.net/npm/geoalgeria@latest/data/), restructures them into the nested schema, and enforces strict checks:

* Exactly **69 wilayas** (`01`–`69`) and **1,541 communes**.
* Exact per-wilaya commune count matching **Law n° 19-12** and **Law n° 26-06**.
* Coordinate bounds validation within Algeria (WGS84) and duplicate commune-code detection.

To build offline from previously downloaded JSON files:

```bash
python3 build.py --local-dir ./geoalgeria_data --output algeria_69_wilayas_2026.json
```

## Important Developer Notes

* **Postal code prefixes do not match wilaya codes `59`–`69`:** Algérie Poste has not renumbered existing 5-digit postal codes after the 2026 reform. Communes in wilayas `59`–`69` retain their mother wilaya's 2-digit postal prefix (for example, Aflou in wilaya `59` uses a `03xxx` Laghouat prefix). Always join or validate using `wilaya.code`, never `post_code.slice(0, 2)`.
* **Béchar (`08`) & Béni Abbès (`52`):** Under Law n° 19-12, Béchar has **11 communes** and Béni Abbès has **10 communes** (total 21), matching the official *Journal Officiel* split.
* **Missing postal code edge case:** One commune (Larbaa, Batna `05`) has no citable Algérie Poste code in the upstream dataset and is left empty (`""`) rather than guessed.

## Official Legal References & Sources

* **Law n° 26-06 (4 April 2026)** — Territorial organization of the 69 wilayas and 1,541 communes: [JORADP N° 25 (FR)](https://www.joradp.dz/FTP/jo-francais/2026/F2026025.pdf) | [JORADP N° 25 (AR)](https://www.joradp.dz/FTP/jo-arabe/2026/A2026025.pdf)
* **Presidential Decree n° 26-206 (25 May 2026)** — Official codes (`59`–`69`), names, and chefs-lieux: [JORADP N° 40 (FR)](https://www.joradp.dz/FTP/jo-francais/2026/F2026040.pdf) | [JORADP N° 40 (AR)](https://www.joradp.dz/FTP/jo-arabe/2026/A2026040.pdf)
* **Executive Decree n° 26-253 (15 July 2026)** — Daïras of the 11 new wilayas: [JORADP N° 52 (FR)](https://www.joradp.dz/FTP/jo-francais/2026/F2026052.pdf?fbclid=IwZXh0bgNhZW0CMTAAYnJpZBExcDJ6dFl0ZFJkUzFJZDVQTXNydGMGYXBwX2lkEDIyMjAzOTE3ODgyMDA4OTIAAR5IgiVd2ZMEnx559vHup2cYAGNg59hJseqSX73eTtMf1bu2NP3Ekrxb_SCvRA_aem_403l5VQCbbUXEKkllP4Ndw)
* **Interministerial Order (5 May 2026)** — Official 4-digit commune codes (`5901`–`6907`): [JORADP N° 58 (FR)](https://www.joradp.dz/FTP/jo-francais/2026/F2026058.pdf)
* **Upstream Structured Data:** [GeoAlgeria (`yasserstudio/geoalgeria`)](https://github.com/yasserstudio/geoalgeria)

## License & Attribution

* **Build script (`build.py`):** Released under the MIT License.
* **Dataset (`algeria_69_wilayas_2026.json`):** Compiled from official Algerian *Journal Officiel* texts, Algérie Poste data, and [GeoAlgeria](https://github.com/yasserstudio/geoalgeria). Portions of the geographic coordinates derived from OpenStreetMap are © OpenStreetMap contributors and licensed under the **Open Database License (ODbL) 1.0**.

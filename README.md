# Control Crosswalk

Which NIST SP 800-53 Rev 5 controls sit behind each **CMMC Level 2** practice, and which **FedRAMP** baselines include them.
Built only from official NIST and FedRAMP files. One offline page plus plain CSV and JSON you can reuse.

**[Search it in your browser](https://djctwo.github.io/control-crosswalk/)**, or download `index.html` and open it offline.

![Control Crosswalk: CMMC Level 2 practices with their NIST 800-53 controls and FedRAMP Moderate coverage](docs/screenshot.png)

## What's in it
| File | One row per | Columns |
|---|---|---|
| `data/controls.csv` | 800-53 Rev 5 control or enhancement (1,014, withdrawn ones left out) | FedRAMP Low / Moderate / High / LI-SaaS, the 800-171 Rev 3 requirements that cite it, the CMMC L2 practices behind it |
| `data/cmmc-l2.csv` | CMMC Level 2 practice (110) | 800-171 Rev 2 requirement text, its Rev 3 requirement(s), the 800-53 controls, how many of those are in FedRAMP Moderate |
| `data/crosswalk.json` | everything above | for scripts |
| `index.html` | | the search page, data built in, no network access (a Content-Security-Policy blocks it) |

## How the links are made
1. **CMMC Level 2** practices are the 110 requirements of NIST SP 800-171 **Rev 2** (`AC.L2-3.1.1` = requirement 3.1.1).
2. Each Rev 2 requirement goes to **Rev 3** through NIST's own transition table (`sp800-171r2-to-r3-analysis.xlsx`, the "SP 800-171 R3 Identifier" column).
   Where Rev 3 withdrew the requirement, the Rev 3 catalog's own "incorporated into" / "addressed by" links are followed.
   Six practices end there: NIST withdrew them in Rev 3 without naming a successor, so they have no 800-53 link (3.5.6, 3.5.8, 3.5.9, 3.7.1, 3.13.2, 3.13.14).
3. Each Rev 3 requirement lists its **800-53 Rev 5 source controls** in NIST's Rev 3 OSCAL catalog. Those are the 800-53 links here.
   (Rev 2's own appendix mapped to 800-53 Rev 4, so it isn't used.)
4. **FedRAMP** Low, Moderate, High and LI-SaaS come from FedRAMP's Rev 5 baselines workbook. FedRAMP marked that workbook
   *legacy* on 23 June 2026 while it moves to its 2026 consolidated rules: check fedramp.gov before relying on it.

A crosswalk shows where requirements overlap. It is not a compliance determination: an assessor judges your implementation
against each framework's own text.

## Sources (in `sources/`, downloaded 2026-12-22)
- NIST SP 800-53 Rev 5 catalog (OSCAL JSON): github.com/usnistgov/oscal-content
- NIST SP 800-171 Rev 3 catalog (OSCAL JSON): github.com/usnistgov/oscal-content
- NIST SP 800-171 Rev 2 security requirements (CSV) and the Rev 2 → Rev 3 change analysis (XLSX): csrc.nist.gov
- FedRAMP Rev 5 security controls baseline workbook (XLSX, legacy): github.com/FedRAMP/docs-legacy

## Rebuild
`pip install openpyxl`, then `python scripts/build.py`. It reads `sources/` and rewrites `data/` and `index.html`.

## License
Code: Apache-2.0 (`LICENSE`), copyright Douglas Cleary. The source documents are US Government works.
The compiled data in `data/` is dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
CMMC is a program of the US Department of Defense; this project is not affiliated with DoD, NIST or FedRAMP.

---
name: jaxa-gportal
description: >-
  JAXA G-Portal Earth observation data: CSW catalogue search, resumable SFTP
  download, HDF5/NetCDF inspect/subset, and JAXA citation. Use when the user
  mentions G-Portal, GCOM-C/SGLI, GCOM-W/AMSR2, AMSR3, GSMaP, GPM, EarthCARE,
  ALOS, SST, ocean color, precipitation, soil moisture, or sftp.gportal.jaxa.jp.
---

# jaxa-gportal research skill

## Triggers

- JAXA G-Portal / `gportal.jaxa.jp` / `csw.gportal.jaxa.jp` / `sftp.gportal.jaxa.jp`
- Missions: GCOM-C, GCOM-W, AMSR2, AMSR3, GSMaP, GPM, EarthCARE, ALOS/ALOS-2
- Variables: SST, ocean color/Chl-a, wind, precip, soil moisture, SAR

## Hard rules

1. **Never** read, print, cat, or log `privatekey.key` contents.
2. **Never** commit the key, `.env`, or usernames.
3. Always **search → show count/size → dry-run → execute** (no blind bulk download).
4. Do not invent CSW endpoints; use ground truth in `references/ground-truth.md`.

## Workflow

```text
search (CSW) → review file count + est. size → download --dry-run
  → (optional) --execute SFTP → inspect / subset → cite
```

### 1. Credentials

1. Register: https://www.gportal.jaxa.jp/user/regist?mode=regist&lang=en  
2. After login, download the **SFTP private key** from the G-Portal account/user page.  
3. Install locally:

```bash
mkdir -p "$HOME/.config/jaxa-gportal"
chmod 600 "$HOME/.config/jaxa-gportal/privatekey.key"
# .env (gitignored): GPORTAL_USER=<account>
# optional: GPORTAL_KEY_PATH=$HOME/.config/jaxa-gportal/privatekey.key
# optional: GPORTAL_OUT_DIR=./downloads
```

- Accepts `GPORTAL_USER` or `GPORTAL_USERNAME`; `GPORTAL_KEY_PATH` or `GPORTAL_PRIVATE_KEY`.
- CLI overrides: `--username`, `--key`, `-o/--output`.
- New private key download **invalidates** the previous key.
- New account/key: allow **~1 hour** activation before SFTP.

### 2. Search

```bash
gportal search \
  --dataset sgli-sst-l2 \
  --preset sunda-strait \
  --start 2026-10-01T00:00:00 \
  --end 2026-10-03T23:59:59
```

Aliases: `gportal aliases`  
Cheat sheet: `references/datasets.md`

### 3. Dry-run / download

```bash
# Default is dry-run (no username required)
gportal download -d gsmap --preset indonesia \
  --start 2026-10-01T00:00:00 --end 2026-10-01T03:00:00 \
  --limit-files 2

# Only after reviewing size:
gportal download --from-json hits.json -o downloads --execute
```

Layout: `<output>/<datasetId>/<YYYY>/<MM>/…` (default output: `./downloads` or `GPORTAL_OUT_DIR`)  
Checks free space on the **output filesystem** before large pulls (~10 GiB headroom).

### 4. Inspect / subset / merge / cite

```bash
gportal inspect file.h5
gportal subset file.nc --preset banten --format nc --out slice.nc
gportal subset file.nc --preset banten --qa-var QA --qa-mask 0x1 --format nc --out clean.nc
gportal merge granules/ --out cube.nc --concat-dim time
gportal cite --block --dataset-id 10002002 --platform GCOM-C
```

Requires optional extra: `pip install "jaxa-gportal[sci]"`. NetCDF exports attach CF lat/lon + `EPSG:4326` metadata. `inspect` lists `qa_candidates`.

Verified aliases (CSW smoke): `alos2-scansar-wd1` → `27004010` (Open&Free ScanSAR); `earthcare-cpr-l1b` → `16001000`. See `references/datasets.md`.

## Endpoints (verified)

| Service | Value |
|---------|--------|
| CSW | `https://csw.gportal.jaxa.jp/csw?service=CSW&version=3.0.0&request=GetRecords` |
| Key params | `datasetId`, `startTime`, `endTime`, `bbox`, `count` (≤3000), `startIndex`, `outputFormat` |
| SFTP | `sftp.gportal.jaxa.jp:22` — path rewrite `standard/` → `/product/Standard/` |

## Troubleshooting

| Symptom | Action |
|---------|--------|
| Host key / ED25519 mismatch | Use OpenSSH `sftp` or `paramiko>=5.0`; accept updated host key carefully |
| Auth failed / Permission denied | Check `GPORTAL_USER`, key path/`chmod 600`, wait ~1h, or whether a new key was downloaded (old key dead) |
| CSW timeout | Narrow time window / bbox |
| Invalid bbox | lon∈[-180,180], lat∈[-90,90], min≤max |
| Disk full | Toolkit refuses when free space < needed + ~10 GiB |

## Repo map

- Package (import): `gportal/`
- Distribution / skill name: `jaxa-gportal`
- Ground truth: `references/ground-truth.md`
- Datasets: `references/datasets.md`
- Samples (reference only): `vendor/sample_shell_script_en/`

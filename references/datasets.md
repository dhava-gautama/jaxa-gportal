# Dataset cheat sheet (research → Dataset ID)

Grounded in the official Dataset ID list (2026-09), Manual Appendix 6-1 ranges, vendor CSW samples, and **live CSW** smoke checks. Prefer exact IDs below; use ranges only for broad discovery.

Full official list: https://img.gportal.jaxa.jp/upload/COMMON/G-Portal_datasetID_list.pdf  
(Alt): https://gportal.jaxa.jp/gpr/assets/mng_upload/COMMON/upload/G-Portal_datasetID_list.pdf

## Friendly aliases (toolkit)

| Alias | Default Dataset ID | Product | Format notes |
|-------|-------------------|---------|--------------|
| `sgli-sst-l2` / `gcom-c-sst` | `10002002` | GCOM-C/SGLI L2 SST | HDF5 |
| `sgli-sst-l3` | `10003026` | GCOM-C/SGLI L3 SST global (B) | HDF5 |
| `sgli-chla-l2` / `ocean-color` | `10002001` | GCOM-C/SGLI L2 IWPR (Chl-a etc.) | HDF5 |
| `sgli-chla-l3` | `10003020` | GCOM-C/SGLI L3 CHLA global (B) | HDF5 |
| `sgli-nwlr` | `10002000` | GCOM-C/SGLI L2 NWLR | HDF5 |
| `amsr2-sst-l2` / `gcom-w-sst` | `11002004` | GCOM-W1/AMSR2 L2 SST Low | HDF5 |
| `amsr2-sst-l3` | `11003006` | AMSR2 L3 SST 0.1° Daily | HDF5 |
| `amsr2-ssw` / `wind` | `11002005` | AMSR2 L2 Sea Surface Wind Low | HDF5 |
| `amsr2-smc` / `soil-moisture` | `11002008` | AMSR2 L2 Soil Moisture Low | HDF5 |
| `amsr2-prc` | `11002002` | AMSR2 L2 Precipitation Low | HDF5 |
| `gsmap` / `precip` | `14003000` | GSMaP hourly precipitation | HDF |
| `gsmap-monthly` | `14003004` | GSMaP monthly precipitation | HDF |
| `amsr3-sst` | `31002003` | GOSAT-GW/AMSR3 L2 SST | (AMSR3) |
| `amsr3-ssw` | `31002004` | AMSR3 L2 Sea Surface Wind | |
| `amsr3-smc` | `31002008` | AMSR3 L2 Soil Moisture | |
| `amsr3-prc` | `31002002` | AMSR3 L2 Precipitation | |
| `earthcare` | `16001000`–`16999999` | EarthCARE family (range search) | varies |
| `earthcare-cpr-l1b` | `16001000` | EarthCARE CPR L1B received power | |
| `earthcare-cpr-eco` | `16002000` | EarthCARE CPR Echo L2A | |
| `earthcare-cpr-cloud` | `16002001` | EarthCARE CPR Cloud L2A | |
| `earthcare-atlid-cla` | `16012000` | EarthCARE ATLID cloud/aerosol L2A | |
| `earthcare-msi-cloud` | `16022000` | EarthCARE MSI Cloud L2A | |
| `earthcare-ac-cloud` | `16042000` | CPR–ATLID synergy cloud L2B | |
| `earthcare-acm-cloud` | `16052000` | CPR–ATLID–MSI synergy cloud L2B | |
| `alos` | `26004000`–`26999999` | ALOS family (range) | SAR/optics |
| `alos-2` / `alos2` | `27004000`–`27999999` | ALOS-2 family (range) | SAR |
| `alos2-scansar` / `alos2-scansar-wd1` | `27004010` | ALOS-2 PALSAR-2 ScanSAR WD1 dual (HH/HV) | Open&Free* |
| `alos2-scansar-wd1-hh` | `27004009` | ScanSAR WD1 single HH | Open&Free* |
| `alos2-scansar-wd2` | `27004014` | ScanSAR WD2 dual (VH/VV) | Open&Free* |

\*See [ALOS-2 ScanSAR (live-verified)](#alos-2-scansar-open--free-live-verified) for Open&Free vs paid notes.

## Live-verified IDs (Milestone 2)

CSW smoke: narrow UTC window, `count≤5`, **dry-run only** (no bulk download). Verified = granules returned (`numberMatched`/`features` > 0).

### ALOS-2 ScanSAR (Open & Free) — live-verified

Official Open & Free set (G-Portal FAQ / EORC): **ALOS-2/PALSAR-2 ScanSAR L1.1 / L2.2** only. High-resolution StripMap / Spotlight are **paid** (RESTEC / PASCO). Product-level rows for ALOS-2 are **not** in the 2026-09 Dataset ID PDF text extract; IDs below come from live CSW + mode tags, with `27004001` also cited in the user manual / CSW howto as an example Dataset ID.

| Dataset ID | CSW `operationalMode` | Polarisation | Open&Free? | CSW smoke |
|------------|------------------------|--------------|------------|-----------|
| `27004009` | WD1 (ScanSAR) | HH | Yes (ScanSAR) | granules OK (e.g. 2024-01-06); `hasProduct=false` until production |
| `27004010` | WD1 (ScanSAR) | HH,HV | Yes (ScanSAR) | granules OK (e.g. 2024-01-01) |
| `27004012` | WD1 (ScanSAR) | HH,HV | Yes (ScanSAR) | granules OK (e.g. 2024-01-01) |
| `27004014` | WD2 (ScanSAR) | VH,VV | Yes (ScanSAR) | granules OK (e.g. 2024-01-01) |
| `27004001` | SM1 (StripMap) | HH | **Paid** (not ScanSAR) | granules OK; manual/CSW-howto example only |

Notes:

- Catalog hits often show empty `product.fileName` / `hasProduct=false`. Open&Free ScanSAR is searchable in CSW; downloadable granules typically require G-Portal **Open and Free production** (then SFTP). Do not treat empty linkage as a toolkit bug.
- Modes **SM\*** / **SPT** observed live are high-res catalog entries — searchable but **not** Open&Free downloadable for general users.

Copy-paste (dry-run only):

```bash
# Search Open&Free ScanSAR WD1 dual-pol (alias)
gportal search -d alos2-scansar-wd1 \
  --start 2024-01-01T00:00:00 --end 2024-01-01T23:59:59 \
  --count 5 --format table

# Same with numeric ID + AOI
gportal search -d 27004010 --bbox 100,-10,140,40 \
  --start 2024-01-01T00:00:00 --end 2024-01-07T23:59:59 \
  --count 10

# Dry-run download preview (no SFTP transfer)
gportal download -d 27004014 \
  --start 2024-01-01T00:00:00 --end 2024-01-01T23:59:59 \
  --count 5 --limit-files 2
```

### EarthCARE — live-verified

IDs and English names from the official Dataset ID PDF. Smoke windows below returned granules with SFTP paths and sizes.

| Dataset ID | Product (PDF) | Level | CSW smoke |
|------------|---------------|-------|-----------|
| `16001000` | CPR Received Power `[CPR_NOM_1B]` | L1B | OK 2024-06-12 (SFTP path present) |
| `16002000` | CPR Echo `[CPR_ECO_2A]` | L2A | OK 2024-06-12 |
| `16002001` | CPR Cloud `[CPR_CLP_2A]` | L2A | OK 2024-06-12 |
| `16012000` | ATLID Cloud and Aerosol | L2A | OK 2024-09-01 |
| `16022000` | MSI Cloud `[MSI_CLP_2A]` | L2A | OK 2024-09-01 |
| `16042000` | CPR–ATLID Synergy Cloud | L2B | OK 2024-09-01 |
| `16052000` | CPR–ATLID–MSI Synergy Cloud | L2B | OK 2024-09-01 |

Not verified live in this pass (empty for tried windows): `16011000` (ATLID backscatter L1), `16021000`/`16021001` (MSI radiance L1B/L1C), several other CPR L2A IDs — **do not treat as verified**.

```bash
gportal search -d earthcare-cpr-l1b \
  --start 2024-06-12T00:00:00 --end 2024-06-12T23:59:59 \
  --count 5

gportal download -d 16002001 \
  --start 2024-06-12T00:00:00 --end 2024-06-12T23:59:59 \
  --limit-files 1
```

## By research variable

### Sea surface temperature (SST)

| Mission / sensor | Level | Dataset ID | Resolution / notes |
|------------------|-------|------------|--------------------|
| GCOM-C / SGLI | L2 | `10002002` | Scene / tile product |
| GCOM-C / SGLI | L3 (B) | `10003026` | Global |
| GCOM-C / SGLI | L3 (M) | `10003027` | Global |
| GCOM-W1 / AMSR2 | L2 Low/High | `11002004` / `11002011` | Microwave SST |
| GCOM-W1 / AMSR2 | L3 0.1° Daily/Monthly | `11003006` / `11003007` | |
| GCOM-W1 / AMSR2 | L3 0.25° Daily/Monthly | `11003036` / `11003037` | |
| GOSAT-GW / AMSR3 | L2 / L3 | `31002003` / `31003014` | Successor microwave |

### Ocean color / chlorophyll

| Mission / sensor | Level | Dataset ID | Notes |
|------------------|-------|------------|-------|
| GCOM-C / SGLI | L2 IWPR | `10002001` | Chl-a and related |
| GCOM-C / SGLI | L2 NWLR | `10002000` | Normalized water-leaving radiance |
| GCOM-C / SGLI | L3 CHLA (B)/(M) | `10003020` / `10003021` | Global |

### Wind (sea surface wind speed)

| Mission / sensor | Level | Dataset ID |
|------------------|-------|------------|
| GCOM-W1 / AMSR2 | L2 Low/High | `11002005` / `11002012` |
| GCOM-W1 / AMSR2 | L3 0.1° Daily/Monthly | `11003008` / `11003009` |
| GOSAT-GW / AMSR3 | L2 / L3 | `31002004` / `31003015` |
| GOSAT-GW / AMSR3 | All-weather ASW L2/L3 | `31002005` / `31003016` |

### Precipitation

| Mission / sensor | Level | Dataset ID | Format |
|------------------|-------|------------|--------|
| GSMaP | Hourly | `14003000` (HDF) / `14003001` (TEXT) | |
| GSMaP | Monthly | `14003004` | HDF |
| GCOM-W1 / AMSR2 | L2 / L3 | `11002002`–`11002003`, `11003004`–`11003005`, … | |
| GPM / DPR | L2 / L3 | `12002000`–`12002002`, `12003000`+ | |
| GOSAT-GW / AMSR3 | L2 / L3 | `31002002` / `31003013` | |

### Soil moisture

| Mission / sensor | Level | Dataset ID |
|------------------|-------|------------|
| GCOM-W1 / AMSR2 | L2 Low/High | `11002008` / `11002015` |
| GCOM-W1 / AMSR2 | L3 0.1° / 0.25° | `11003014`–`11003015`, `11003044`–`11003045` |
| GOSAT-GW / AMSR3 | L2 / L3 | `31002008` / `31003019` |

### SAR / ALOS

| Family | Dataset ID | Notes |
|--------|------------|-------|
| ALOS | `26004000`–`26999999` | Manual Appendix 6-1 range |
| ALOS-2 ScanSAR (Open&Free) | `27004009`, `27004010`, `27004012`, `27004014` | Live WD1/WD2; see table above |
| ALOS-2 high-res (paid) | e.g. `27004001` (SM1) | Catalog searchable; distributors for download |
| JERS-1 SAR | `17020000`, `17022000` | L0 / processed |

### EarthCARE

Range `16001000`–`16999999` (manual). Concrete verified IDs: see [EarthCARE — live-verified](#earthcare--live-verified). PDF also lists ATLID/MSI L1 and further synergy IDs — verify with a narrow CSW search before documenting as live.

## Formats (typical)

- GCOM-C / GCOM-W / AMSR3 Level-2/3: **HDF5** (`.h5`)
- GSMaP: **HDF** / TEXT depending on Dataset ID
- EarthCARE: mission-specific (CSW reports sizes; often NetCDF-family on SFTP)
- Browse/quicklook URLs under `https://img.gportal.jaxa.jp/products/...` (not the SFTP payload)

## Path hint after CSW

GeoJSON `product.fileName` looks like:

```
product.gportal.jaxa.jp:/products/Standard/<SAT>/<SENSOR_PATH>/.../YYYY/MM/DD/<granule>.h5
```

SFTP get path (sample rewrite): `/product/Standard/...`

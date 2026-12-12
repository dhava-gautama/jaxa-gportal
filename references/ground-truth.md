# JAXA G-Portal — ground truth

Extracted from project sources. Do **not** invent endpoints; prefer these citations.

## Sources

Official JAXA PDFs are **not** shipped in this repository (copyright / size). Download them from JAXA when needed.

| Source | Path / URL |
|--------|------------|
| User registration (EN) | https://www.gportal.jaxa.jp/user/regist?mode=regist&lang=en |
| Portal home | https://www.gportal.jaxa.jp/ |
| Dataset ID list (official) | https://img.gportal.jaxa.jp/upload/COMMON/G-Portal_datasetID_list.pdf |
| Dataset ID list (alt) | https://gportal.jaxa.jp/gpr/assets/mng_upload/COMMON/upload/G-Portal_datasetID_list.pdf |
| User manual / CSW howto | Download from G-Portal documentation pages (not bundled) |
| Sample CSW script | `vendor/sample_shell_script_en/csw_for_jaxa_g-portal.sh` |
| Sample filelist script | `vendor/sample_shell_script_en/make_filelist.sh` |
| Sample SFTP script | `vendor/sample_shell_script_en/sftp_get.sh` |

## CSW (Catalogue Service for the Web)

### Endpoint

```
https://csw.gportal.jaxa.jp/csw
```

- Manual: Appendix 6-1 (OpenSearch HTTP-GET)
- Sample: `csw_for_jaxa_g-portal.sh` sets `BASE_URL="https://csw.gportal.jaxa.jp/csw"`

### OpenSearch HTTP-GET (preferred)

Base query:

```
?service=CSW&version=3.0.0&request=GetRecords
```

| Parameter | Role | Notes |
|-----------|------|--------|
| `outputFormat` | Result format | `application/json` (GeoJSON), `application/xml`, `text/html`, `application/atom+xml` |
| `outputSchema` | XML schema | Required for some XML outputs (ISO19115 / ebRIM / DublinCore) |
| `count` | Page size | Default 20, **max 3000** |
| `startIndex` | Pagination | Use `nextRecord` from response; stop when `nextRecord` is `0` |
| `datasetId` | Dataset ID | Integer; ranges with `+`, multiple with `,` |
| `startTime` / `endTime` | Observation window | `yyyy-mm-ddThh:mm:ss` (UTC; Z optional in examples) |
| `bbox` | AOI | `min_lon,min_lat,max_lon,max_lat` |
| `id` | Granule identifier | String |
| `sat` / `sen` | Satellite / sensor | e.g. `GCOM-C` / `SGLI` |
| … | See Table 1 in CSW howto / Appendix 6-1 | Full list in manuals |

Sample URL pattern (`csw_for_jaxa_g-portal.sh`):

```
${BASE_URL}?service=CSW&version=3.0.0&request=GetRecords&outputFormat=application/xml&count=${COUNT}&startIndex=${start_index}&startTime=${START_TIME}&endTime=${END_TIME}&datasetId=${DATASET_ID}&bbox=${BBOX}
```

### BBOX validation (from sample script)

- Exactly four numeric values: `min_lon,min_lat,max_lon,max_lat`
- Longitude ∈ [-180, 180], latitude ∈ [-90, 90]
- `min_lon ≤ max_lon`, `min_lat ≤ max_lat`

### Response (GeoJSON observed 2026-12)

- Top-level GeoJSON `FeatureCollection`
- Product download hint in `properties.product.fileName`, e.g.  
  `product.gportal.jaxa.jp:/products/Standard/<mission>/.../<file>.h5`
- Size in `properties.product.size` (bytes, string)
- Dataset ID in `properties.gpp.datasetId`

### XML linkage → SFTP path (`make_filelist.sh`)

From `FILE:DOWNLOAD` linkages:

1. Extract `'linkage':'…'`
2. Rewrite `standard/` → `/product/Standard/`
3. Prefix with `get ` for OpenSSH `sftp -b`

### Other CSW modes (manual Appendix 6)

HTTP-POST also supported: ebRIM (CSW 2.0.2), ISO 19115, CSW 3.0. This toolkit uses OpenSearch GET only.

## Dataset ID ranges (satellite unit)

From Manual Appendix 6-1:

| Satellite | Dataset ID range |
|-----------|------------------|
| GCOM-C | 10001000–10999999 |
| GCOM-W1 | 11001000–11999999 |
| GPM | 12001000–12999999 |
| GSMaP | 14003000–14999999 |
| TRMM | 15001000–15999999 |
| EarthCARE | 16001000–16999999 |
| JERS-1 | 17002000–17999999 |
| MOS-1 | 19000000–19999999 |
| MOS-1b | 20000000–20999999 |
| CIRC | 21001000–21999999 |
| ADEOS | 22001000–22999999 |
| ADEOS-II | 23001000–23999999 |
| AQUA | 25001000–25999999 |
| ALOS | 26004000–26999999 |
| ALOS-2 | 27004000–27999999 |
| SLATS | 30000000–30999999 |
| GOSAT-GW | 31001000–31999999 |

Product-level IDs: see Dataset ID list PDF and `references/datasets.md`.

## SFTP

From Manual §3.2.2 and `sftp_get.sh`:

| Item | Value |
|------|--------|
| Host | `sftp.gportal.jaxa.jp` |
| Port | `22` |
| Protocol | SFTP |
| Auth | Public-key; username = G-Portal account |
| Private key | Path to key corresponding to registered public key |

OpenSSH example (manual; note IdentityFile is the **private** key despite wording):

```
sftp -oPort=22 -oIdentityFile=[private key path] [account]@sftp.gportal.jaxa.jp
```

Sample script:

```
sftp -oPort=22 -oBatchMode=no -i "${PRIVATE_KEY}" -b "${BATCH_FILE}" "${USERNAME}@${SFTP_HOST}"
```

### Path layout

- Standard products (CSW → SFTP): `/product/Standard/...` (from `make_filelist.sh`)
- Processed / order delivery (email example in manual): `sftp.gportal.jaxa.jp:22/provide/YY/process/...`
- Directory diagram in manual §3.1.1 is image-only in the PDF; use CSW `fileName` + rewrite rules above.

### Key lifecycle (manual §3.2.1 + CSW howto)

- Register: https://www.gportal.jaxa.jp/user/regist?mode=regist&lang=en
- After login, download the SFTP private key from the account/user page; G-Portal registers the matching public key.
- `chmod 600` on the private key (CSW howto explicitly requires this).
- **Downloading a new private key invalidates the previous key pair.**
- New accounts / newly registered keys may need up to **~1 hour** before SFTP works (operational note for agents; confirm against support if stuck).

Host key: as of late 2026 the server presents **ED25519**; use OpenSSH `sftp` or `paramiko>=5.0`.

## Credit / citation

Manual §1.1 Data Policy:

- Free distribution products; no extra cost to JAXA.
- Usage governed by G-Portal **Terms of Use** and JAXA site policy: http://www.jaxa.jp/policy_j.html

Recommended credit text (toolkit default; always re-check Terms of Use):

> This study used products distributed by the Japan Aerospace Exploration Agency (JAXA) G-Portal. Data © JAXA. Please cite the specific satellite/sensor product and G-Portal as the distribution source.

Support: `z-gportal-support@ml.jaxa.jp`

## Credential hygiene

- Never commit `privatekey.key`, `.env`, usernames, or key material.
- Never print key contents into logs, docs, or chat.
- Username only via `GPORTAL_USER` or `GPORTAL_USERNAME` / `.env` (gitignored).
- Key path via `GPORTAL_KEY_PATH` or `GPORTAL_PRIVATE_KEY` (optional; defaults under `$HOME/.config/jaxa-gportal/` or checkout `privatekey.key`).
- Output dir via `GPORTAL_OUT_DIR` (optional; default `./downloads`).

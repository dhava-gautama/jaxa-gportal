# jaxa-gportal

Search, dry-run, and download [JAXA G-Portal](https://www.gportal.jaxa.jp/) products — plus light HDF5/NetCDF inspect/subset helpers and an agent skill.

```bash
pip install "git+https://github.com/dhava-gautama/jaxa-gportal.git"
pip install "jaxa-gportal[sci] @ git+https://github.com/dhava-gautama/jaxa-gportal.git"  # inspect/subset
```

Needs Python 3.10+ and OpenSSH `sftp`.

## Account + key

1. Register: https://www.gportal.jaxa.jp/user/regist?mode=regist&lang=en  
2. Log in → download your **SFTP private key** from the account page.  
3. Save it privately and lock permissions:

```bash
mkdir -p "$HOME/.config/jaxa-gportal"
chmod 600 "$HOME/.config/jaxa-gportal/privatekey.key"
cp .env.example .env   # set GPORTAL_USER=…
```

New keys can take ~1 hour to activate. Downloading a new key **invalidates** the old one. Never commit `.env` or the key.

## Quickstart

```bash
gportal aliases
gportal search -d sgli-sst-l2 --preset sunda-strait \
  --start 2026-10-01T00:00:00 --end 2026-10-02T23:59:59

gportal download -d sgli-sst-l2 --preset sunda-strait \
  --start 2026-10-01T00:00:00 --end 2026-10-02T23:59:59 --limit-files 1   # dry-run

gportal download --from-json hits.json -o downloads --execute --limit-files 1
gportal inspect path/to/file.h5
gportal cite --block --dataset-id 10002002 --platform GCOM-C
```

Always **search → check size → dry-run → execute**.

## More

| | |
|-|-|
| Dataset IDs / aliases | [`references/datasets.md`](references/datasets.md) |
| Endpoints / SFTP notes | [`references/ground-truth.md`](references/ground-truth.md) |
| Agent skill | [`skills/jaxa-gportal/SKILL.md`](skills/jaxa-gportal/SKILL.md) |
| License | MIT — product data © JAXA |

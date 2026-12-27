# Next session: start here (updated 2026-12-27)

## Before the session (Steve)
- [ ] Send the four data requests (DATA_REQUESTS.md; none logged as sent as of 2026-12-27; check the affiliation and fill in the [bracketed] parts, such as email and phone, first) and fill in the Tracking table.
- [ ] Decide the presentation date and audience (ROADMAP.md, phase 6).
- [ ] Empty `_to_delete/` in the project folder if you agree (66 MB: two superseded PMTiles archives, browser test screenshots, side files from s36). `Data/_to_delete/` is already empty.
- [ ] OrbStack running; dashboard up: `cd infra && docker compose --profile dashboard up -d`, then http://127.0.0.1:8080.

## Session plan
1. **Findings write-up** (ROADMAP phase 6.1): pick 4–6 results, draft text with numbers taken from the dashboard and its data downloads, add maps and charts.
2. **Demo script** (6.2) and a screen recording.
3. Figures: 1, 2 and 5 were refreshed on 2026-12-11 (FIGURES.md). Figures 3 and 4 still show the removed example action area: redo or drop them.
4. Hosting (6.4): **live at https://rightwhale.conklingeospatial.com/** (Oracle Cloud since 2026-12-07, behind Cloudflare since 2026-12-19; last deploy 2026-12-27, 3fabb16). To update after a change: commit, push, `infra/oci/deploy.sh` (`--dry-run` first; `--no-db` when the database has not changed; HOSTING_OCI.md section 8). Remaining: Cloudflare Cache Rule, restrict SSH, monitoring alarm, `pg_dump` backups to Object Storage.
5. Small items:
   - Source list row D29 still calls the Slow Zones "a dated snapshot"; correct it with the next run of s34 (DASHBOARD.md, "Slow Zones in effect now").
   - NOAA has added the 2026–27 season of speed-zone metrics (from November 2026); `rw.sh --steps s01c` gets it, followed by a database load.

## Health checks (run before a demo)
```
cd ~/Documents/ConklinGeospatial/Projects/GITHub/North_Atlantic_Right_Whale_Exposure_Explorer
Scripts/pipeline/rw.sh --verify            # whole pipeline, verification mode (~30 min; writes only to Data/_verify; exit 1 on a FAIL)
/bin/zsh Scripts/tests/run_area_checks.sh  # area engine + API tests (~5 min; also reloads the area catalog, s35; exit 1 on a FAIL)
```
Last full verification: 2026-12-27, 1,217 checks passed, none failed (`Data/_verify/full_verify_2026-12-27.log`; QA_LOG, 2026-12-27). Its result line says FAILED because s01c stopped at NOAA's new season; s01c is fixed and passes on its own.

## Where things are
| What | Where |
|---|---|
| Plan | Documents/ROADMAP.md (also in the claude.ai Project; that copy needs a sync after 2026-12-27) |
| Cloud-native formats (STAC, PMTiles, GeoParquet, COGs) | Documents/CLOUD_NATIVE_PLAN.md |
| Area analysis spec, method, checks | Documents/AREA_ANALYSIS.md |
| Dashboard | Documents/DASHBOARD.md; code in infra/api |
| Oracle Cloud server | Documents/HOSTING_OCI.md; rebuild scripts and `deploy.sh` in infra/oci/; `ssh ubuntu@129.159.176.123`; https://rightwhale.conklingeospatial.com/ |
| Database | Documents/DATABASE.md; sql/ |
| Data sources / gaps / requests | Documents/DATA_SOURCES.md, DATA_GAPS.md, DATA_REQUESTS.md |
| Problems found and fixed | Documents/QA_LOG.md |
| Daily logs | Documents/WORKLOG_<date>.md |
| Data versions | Scripts/pipeline/rw_config.py |
| Tests | Scripts/tests/ (README "Tests") |

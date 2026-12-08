# D-STAR reflector module names (research data)

Lists gathered on 2026-11-25 and 2026-11-26 to give D-STAR reflector modules friendly names. The loader
(`net_write.py`, in a release's `dm32-pc-tools.zip`, a network of kind `modules`) reads them as they are. Nothing in the firmware
is built from them.

| File | Rows | Columns (tab separated) | Source |
|---|---|---|---|
| `ref-modules.tsv` | 308 | reflector and module, use, location, a fourth field that is often empty | `http://apps.dstarinfo.com/reflectors.aspx` |
| `dcs-modules.tsv` | 3,213 (460 reflectors) | reflector and module, name | Each reflector's own dashboard (below) |
| `xrf-modules.tsv` | 3,023 (437 reflectors) | reflector and module, name | The same dashboards |
| `xlx-modules.tsv` | 3,163 (463 reflectors) | Reflector number and module, name | The same dashboards. The rows are labeled `XLX` whatever software the reflector runs: most run XLX, a few run its successor `urfd` (titled URF) or the older `xrfd`. For reference: a D-STAR gateway links an XLX reflector by its `DCS` or `XRF` name, so the loader does not read this file |
| `xlx-reflectors.tsv` | 918 | XLX reflector, country or place, the operator's comment | The reflector list page of one XLX dashboard (`index.php?show=reflectors`), which shows the network's shared list. 910 have a comment. One line for a whole reflector, where its modules have no names |

How the DCS, XRF and XLX rows were made:

- The addresses came from a hotspot's host files (`XLXHosts.txt`, `DExtra_Hosts.txt`, `DCS_Hosts.txt`, generated
  2026-11-24). 976 addresses were asked for the dashboard's module page, `index.php?show=modules`. A second pass
  gave the ones without a dashboard a longer wait and tried the other usual places (`/db/`, `/dashboard/`, `/xlx/`).
  511 were XLX, URF or XRF reflector dashboards, 466 of them with module names.
- A name is given to `XRFnnn` or `DCSnnn` only when the page's own title says it is reflector `nnn` (XLX, URF or XRF) and the host
  file has that XRF or DCS name at the same address.
- 107 DCS rows are from the DCS software's own page, `dcsNNN.xreflector.net/_monitor.html` (DCS001, 002, 006, 008,
  012, 017, 026).

Notes:

- **Reuse terms are not stated** by any of the sources. The names are what each operator shows publicly on a
  dashboard. Ask before these lists are shipped with anything.
- Names are as the operators wrote them, including placeholders such as "Guest", "TBD" and "Reserved". Nothing was
  filtered.
- About 465 addresses gave no dashboard, and 45 dashboards name no modules, so the lists are not complete.
- Three early DCS rows were repaired by hand: control characters removed from `DCS002A`, unreadable bytes removed
  from `DCS008A`, and `DCS017S` decoded to "São-Paulo".
- The lists go stale. Fetch them again before relying on a row.

## Refreshing the lists: `tools/reflectors.py`

`python3 tools/reflectors.py` gathers the lists again in one pass (about 15 minutes; also in a release's
`dm32-pc-tools.zip`): the hotspot host files (www.pistar.uk), the XLX network's registry (xlxapi.rlx.lu, http only),
dstarinfo's REF modules (http only) and each XLX, URF, DCS and XRF address's own dashboard. DVRef is not fetched (its
robots.txt turns automated agents away). It writes, into `research/reflectors/` (ignored by git), or `reflectors/` beside
the zip's tools:

| File | What it holds |
|---|---|
| `reflectors.json` | Every reflector: its kind, address, the XLX server behind a DCS, XRF or REF name (same number and address), software (xlxd, urfd, xrfd, dcs, dplus), description and country, the modes that reach it (by host list and address), modes its operator's comment claims, and per module its name and, where the dashboard or comment says, whether it is transcoded or for one mode only. Also the survey's counts |
| The five `.tsv` lists | In this folder's formats |
| `lists/dstar-ref.txt`, `dstar-dcs.txt`, `dstar-xrf.txt`, `dstar-all.txt` | Ready for a D-STAR network of kind `modules` (the editor's Directories, Import, or `net_write.py`): a module per line, default names (`Int.`, `Regional`) after the reflector's country, unused ones (`TBD`, `Reserved`) left out, `TC` after a transcoded module's name, modules for another mode only left out. Reflectors with a letter in their number are left out: the radio links three digits |
| `lists/xlx-dmr/xlxnnn-dmr.txt` | Each XLX reflector's modules through a hotspot's XLX network over DMR: `64000 + n;letter name` |

`--no-dashboards` reads the lists only; `--from-json FILE` writes the lists again from an earlier run, fetching nothing;
pages are cached in `cache/` so a second run asks nobody again. The survey of 2026-12-08: 899 of 988 addresses
answered, 725 dashboards name modules, one (a URF dashboard) says per module whether it is transcoded or for one mode;
of the DCS, XRF and REF names, all but 168 are XLX or URF servers.


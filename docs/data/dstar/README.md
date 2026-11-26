# D-STAR reflector module names (research data)

Lists gathered on 2026-11-25 and 2026-11-26 to give D-STAR reflector modules friendly names. The loader
(`build/current/tools/net_write.py`, a network of kind `modules`) reads them as they are. Nothing in the firmware
is built from them.

| File | Rows | Columns (tab separated) | Source |
|---|---|---|---|
| `ref-modules.tsv` | 308 | reflector and module, use, location, a fourth field that is often empty | `http://apps.dstarinfo.com/reflectors.aspx` |
| `dcs-modules.tsv` | 2,691 (393 reflectors) | reflector and module, name | Each reflector's own dashboard (below) |
| `xrf-modules.tsv` | 2,503 (372 reflectors) | reflector and module, name | The same dashboards |
| `xlx-modules.tsv` | 2,626 (393 reflectors) | XLX reflector and module, name | The same dashboards. For reference: a D-STAR gateway links an XLX reflector by its `DCS` or `XRF` name, so the loader does not read this file |

How the DCS, XRF and XLX rows were made:

- The addresses came from a hotspot's host files (`XLXHosts.txt`, `DExtra_Hosts.txt`, `DCS_Hosts.txt`, generated
  2026-11-24). 976 addresses were asked once each for the dashboard's module page, `index.php?show=modules`; 550
  answered; 430 were XLX dashboards, 395 of them with module names.
- A name is given to `XRFnnn` or `DCSnnn` only when the page's own title says it is XLX reflector `nnn` and the host
  file has that XRF or DCS name at the same address.
- 107 DCS rows are from the DCS software's own page, `dcsNNN.xreflector.net/_monitor.html` (DCS001, 002, 006, 008,
  012, 017, 026).

Notes:

- **Reuse terms are not stated** by any of the sources. The names are what each operator shows publicly on a
  dashboard. Ask before these lists are shipped with anything.
- Names are as the operators wrote them, including placeholders such as "Guest", "TBD" and "Reserved". Nothing was
  filtered.
- About 430 reflectors did not answer or name nothing, so the lists are far from complete.
- Three early DCS rows were repaired by hand: control characters removed from `DCS002A`, unreadable bytes removed
  from `DCS008A`, and `DCS017S` decoded to "São-Paulo".
- The lists go stale. Fetch them again before relying on a row.

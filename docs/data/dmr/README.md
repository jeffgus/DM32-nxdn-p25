# DMR talkgroup names (research data)

| File | Rows | Columns (`;` separated) | Source |
|---|---|---|---|
| `brandmeister-talkgroups.txt` | 1,850 | number, option (0 talkgroup, 1 reflector, 2 private call), name, description | `TGList_BM.txt` from `pistar.uk/downloads`, file dated 2026-11-25; its header names `api.brandmeister.network/v2/talkgroup` as the source |
| `TGList_TGIF.txt` | 3,320 | number, name (`,` separated, two `#` comment lines on top) | `TGList_TGIF.txt` from `pistar.uk/downloads`, fetched 2026-12-05; sorted by number and its HTML escapes (`&amp;`) decoded. No hotspot prefix: a prefix belongs to the repeater binding. 133 talkgroups have 7 digits, beyond what prefix digit + 6 digits can reach |

Notes:

- The file's comment header is taken off here; the rows are as downloaded.
- No reuse terms are stated in the file. Check before the list is shipped with anything.
- The loader (`net_write.py`, in a release's `dm32-pc-tools.zip`) reads it with the name in the third column. `tools/ui_live.py`
  loads it into the UI simulator's BrandMeister network.
- The list goes stale. Download it again before relying on a row.

The web codeplug editor carries both lists (packaged by `tools/package_cps.py`, with `lists.json`: date, source,
count): its Networks tab loads either with one click, adding the network when the codeplug has none with its tag.
`.github/workflows/talkgroups.yml` refreshes them monthly from Pi-Star with `tools/refresh_tglists.py` (names'
trailing spaces dropped, HTML escapes decoded; a list under half the size of the one it replaces is refused) and,
when one changed, commits it and starts a firmware build so the next release's editor has it.

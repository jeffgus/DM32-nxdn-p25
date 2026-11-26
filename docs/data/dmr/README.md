# DMR talkgroup names (research data)

| File | Rows | Columns (`;` separated) | Source |
|---|---|---|---|
| `brandmeister-talkgroups.txt` | 1,850 | number, option (0 talkgroup, 1 reflector, 2 private call), name, description | `TGList_BM.txt` from `pistar.uk/downloads`, file dated 2026-11-25; its header names `api.brandmeister.network/v2/talkgroup` as the source |

Notes:

- The file's comment header is taken off here; the rows are as downloaded.
- No reuse terms are stated in the file. Check before the list is shipped with anything.
- The loader (`build/current/tools/net_write.py`) reads it with the name in the third column. `tools/ui_live.py`
  loads it into the UI simulator's BrandMeister network.
- The list goes stale. Download it again before relying on a row.

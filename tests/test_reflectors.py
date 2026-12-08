# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""tools/reflectors.py offline: its readers on made-up pages and lists (no network), the claims it takes from an
operator's comment, the lists it writes for the codeplug editor. Run: python3 -m pytest tests/test_reflectors.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import reflectors as R  # noqa: E402

XLXAPI = """<?xml version="1.0"?>
<XLXAPI><answer><reflectorlist>
 <reflector><name>XLX950</name><lastip>192.0.2.5</lastip><dashboardurl>http://192.0.2.5/index.php</dashboardurl>
  <country>Qland</country><comment>Q Net | DStar <> DMR <> YSF | TC A-C</comment><lastcontact>1</lastcontact></reflector>
 <reflector><name>XLX95A</name><lastip>192.0.2.6</lastip><dashboardurl></dashboardurl>
  <country>Qland</country><comment>Module B Transcoder</comment><lastcontact>1</lastcontact></reflector>
</reflectorlist></answer></XLXAPI>"""

# A URF-style module table (transcoded rows, single-mode rows) and an XLX-style main page's module headers
URF_PAGE = """<html><head><title>URF950 reflector dashboard</title></head><body>
<table>
<tr><td>A</td><td>TC | Q Wide</td><td>TC: D-STAR / DMR / YSF</td><td>3</td><td>REF950AL</td><td>4001</td></tr>
<tr><td>H</td><td>DMR</td><td>Direct: DMR</td><td>0</td><td>REF950HL</td><td>4008</td></tr>
<tr><td>I</td><td>Q Star</td><td>Direct: D-STAR</td><td>0</td><td>REF950IL</td><td>4009</td></tr>
</table></body></html>"""
XLX_PAGE = """<html><head><title>XLX951 Reflector Dashboard</title></head><body>xlxd
<table><tr><th>Q Main<br />A</th><th>Guest<br />B</th></tr></table></body></html>"""
DSTARINFO = """<table><tr><td>Reflector</td><td>Usage</td></tr>
<tr><td>REF950C</td><td>Q Rag Chew</td><td>Q Town</td><td>Status</td><td>1 Gbps</td></tr>
<tr><td>REF950D</td><td>Status</td></tr></table>"""


def test_host_files_keep_their_own_kind():
    dcs = R.parse_hosts("# c\nDCS950\t192.0.2.5\nDCS95A\t192.0.2.6\nXLX950\t192.0.2.5\n", "DCS")
    assert dcs == {"DCS950": ("192.0.2.5", ""), "DCS95A": ("192.0.2.6", "")}   # (the XLX names belong to XLXHosts)
    xlx = R.parse_hosts("950;192.0.2.5;4004\n95A;192.0.2.6;4004\n", "XLX")
    assert set(xlx) == {"XLX950", "XLX95A"}


def test_xlx_registry_with_stray_angle_brackets():
    x = R.parse_xlxapi(XLXAPI)
    assert set(x) == {"XLX950", "XLX95A"} and "DStar <> DMR" in x["XLX950"]["comment"]


def test_comment_claims():
    assert R.comment_claims("Q Net | DStar <> DMR <> YSF | TC A-C") == (["dstar", "dmr", "ysf"], "ABC")
    assert R.comment_claims("Module B Transcoder DMR-DStar")[1] == "B"
    assert R.comment_claims("modules A and D transcoded")[1] == "AD"
    assert R.comment_claims("Hosted in Q Town")[1] == ""


def test_dashboards():
    u = R.read_dashboard(URF_PAGE)
    assert (u["software"], u["family"], u["number"]) == ("urfd", "URF", "950")
    assert u["modules"]["A"] == {"transcoded": True, "modes": ["dstar", "dmr", "ysf"], "name": "Q Wide"}
    assert u["modules"]["H"]["modes"] == ["dmr"] and u["modules"]["I"]["modes"] == ["dstar"]
    x = R.read_dashboard(XLX_PAGE)
    assert x["software"] == "xlxd" and x["modules"] == {"A": {"name": "Q Main"}, "B": {"name": "Guest"}}


def test_dstarinfo():
    d = R.parse_dstarinfo(DSTARINFO)
    assert d["REF950C"] == {"use": "Q Rag Chew", "location": "Q Town", "speed": "1 Gbps"} and d["REF950D"]["use"] == ""


def test_lists(tmp_path):
    rows = [
        {"name": "XRF950", "kind": "XRF", "number": "950", "reach": ["dstar", "dmr"], "country": "Qland",
         "modules": {"A": {"name": "Q Wide", "transcoded": True}, "B": {"name": "Regional"},
                     "C": {"name": "TBD"}, "H": {"name": "DMR", "modes": ["dmr"]}}},
        {"name": "XRF95A", "kind": "XRF", "number": "95A", "reach": ["dstar"], "modules": {"A": {"name": "Q Gone"}}},
        {"name": "XLX950", "kind": "XLX", "number": "950", "reach": ["dstar", "dmr"], "country": "Qland",
         "comment": "Q Net", "modules": {"A": {"name": "Q Wide", "transcoded": True}, "I": {"modes": ["dstar"]}}},
    ]
    R.write_lists(json.loads(json.dumps(rows)), tmp_path, before={})
    xrf = [ln for ln in (tmp_path / "dstar-xrf.txt").read_text().splitlines() if not ln.startswith("#")]
    # A transcoded; B's default name after the country; C unused and H for DMR only left out; XRF95A has no number
    assert xrf == ["XRF950A\tQ Wide TC", "XRF950B\tQland Regional"]
    dmr = [ln for ln in (tmp_path / "xlx-dmr" / "xlx950-dmr.txt").read_text().splitlines() if not ln.startswith("#")]
    assert dmr[0] == "64001;A Q Wide TC" and dmr[1] == "64002;B" and "64009;I" not in "\n".join(dmr)
    assert len(dmr) == 25   # I is for D-STAR only
    assert (tmp_path / "dstar-all.txt").read_text().count("XRF950") == 2


def test_names_fit_the_radio():
    r = {"country": "A Very Long Country Name Here"}
    assert R.short(r) == "A Very Long" and len(R.entry_name(r, {"name": "X" * 30, "transcoded": True})) == 24

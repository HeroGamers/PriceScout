import pytest

from sources import branches


def test_directory():
    row = {
        "Virksomhedstype": "Detail",
        "FVST_branchenummer": "DD.47.10.99",
        "Virksomhed": "Føtex City",
        "Adresse": "Østergade 2",
        "By": "Aarhus C",
        "Postnummer": "8000",
        "CVR": "ignored",
    }
    xml = (
        "<Root><Row>"
        + "".join(f"<{k}>{v}</{k}>" for k, v in row.items())
        + "</Row></Root>"
    ).encode()
    records = list(branches.read_xml([xml[:50], xml[50:]]))
    d = branches.directory(
        [
            *records,
            row,
            {**row, "Virksomhed": "REMA 1000"},
            {**row, "Virksomhed": "Føtex bager"},
            {**row, "Virksomhed": "Other"},
        ],
        "2026-12-27",
    )
    assert len(d["branches"]) == 2 and "CVR" not in str(d)
    for term in ("8000", "80", "Århus", "aarhus c"):
        result = branches.lookup(d, "2026-12-28", term, limit=1)
        assert result["total"] == 2 and result["stores"] == ["fotex", "rema1000"]
        assert len(result["items"]) == 1
    assert branches.lookup(d, "2026-12-27", "8000", "fotex")["total"] == 1
    assert not branches.lookup(d, "2027-03-01", "8000")["items"]
    with pytest.raises(ValueError):
        list(branches.read_xml([b"<!DOC", b"TYPE test><Root/>"]))

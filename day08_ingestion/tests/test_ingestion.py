from ingest import chunk, load_elements
from ingest.chunkers import fixed_size
from ingest.parse import Element

ELEMENTS = load_elements()


def test_parses_all_manuals_with_sections():
    assert {e.source for e in ELEMENTS} == {
        "aerovent_v300_ventilator.pdf", "flowsure_p20_infusion_pump.pdf", "vitalview_m8_patient_monitor.pdf"}
    vent_sections = {e.section for e in ELEMENTS if e.source.startswith("aerovent")}
    assert "3. Oxygen sensor calibration" in vent_sections
    assert all("Service Manual" not in e.section for e in ELEMENTS)  # title is not a section


def test_table_rows_keep_column_names():
    rows = [e for e in ELEMENTS if e.kind == "table" and "O2 supply fail" in e.text]
    assert rows and "First action: Switch to cylinder supply" in rows[0].text


def test_page_numbers_recorded():
    battery = [e for e in ELEMENTS if e.section == "5. Battery" and e.source.startswith("aerovent")]
    assert battery[0].page == 3  # sections 5+ start on page 3


def test_fixed_chunks_overlap():
    els = [Element("a.pdf", 1, "S", " ".join(f"w{i}" for i in range(100)), "text")]
    c = fixed_size(els, size=40, overlap=10)
    assert [x.n_words for x in c] == [40, 40, 40]
    assert c[0].text.split()[-10:] == c[1].text.split()[:10]


def test_heading_chunks_carry_context():
    chunks = chunk(ELEMENTS, "heading")
    c = next(c for c in chunks if c.section == "4. Door and latch")
    assert c.text.startswith("[flowsure p20 infusion pump | 4. Door and latch]")

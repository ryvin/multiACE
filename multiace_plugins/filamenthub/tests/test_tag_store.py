# License: GPL-3.0
import pytest
from filamenthub_plugin.tag_store import (load_tags, save_tags, with_code_hint,
                                          with_dismissal)


def test_roundtrip_and_no_mutation(tmp_path):
    p = str(tmp_path / "sub" / "tags.json")
    empty = load_tags(p)
    d = with_code_hint(with_dismissal(empty, 0, 1, "04AA"), "AHPLA-1", 7)
    assert empty == {"schema": 1, "dismissed": {}, "codes": {}}
    save_tags(p, d)
    assert load_tags(p)["dismissed"] == {"0_1": "04AA"}
    assert load_tags(p)["codes"] == {"AHPLA-1": [7]}
    assert with_code_hint(d, "AHPLA-1", 7)["codes"] == {"AHPLA-1": [7]}


@pytest.mark.parametrize("text", ["[]", '{"schema": 2, "dismissed": {"0_1": "X"}}', "{bad",
                                  '{"schema": 1, "dismissed": [], "codes": 3}'])
def test_bad_files_load_empty(tmp_path, text):
    p = tmp_path / "t.json"
    p.write_text(text)
    assert load_tags(str(p)) == {"schema": 1, "dismissed": {}, "codes": {}}

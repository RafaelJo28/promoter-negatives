from pathlib import Path

import pytest

from scripts.assemble_hg38 import assemble_parts


def test_assemble_parts_concatenates_and_refuses_to_overwrite(tmp_path: Path) -> None:
    first = tmp_path / "part00"
    second = tmp_path / "part01"
    output = tmp_path / "hg38.fa"
    first.write_bytes(b">chr1\nAC")
    second.write_bytes(b"GT\n")

    assemble_parts((first, second), output)

    assert output.read_bytes() == b">chr1\nACGT\n"
    with pytest.raises(FileExistsError):
        assemble_parts((first, second), output)


def test_assemble_parts_reports_missing_files(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="part00"):
        assemble_parts((tmp_path / "part00",), tmp_path / "hg38.fa")

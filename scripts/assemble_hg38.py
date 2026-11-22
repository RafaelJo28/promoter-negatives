"""Reassemble the Git LFS parts of the hg38 reference FASTA."""
import os
import shutil
import tempfile
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PARTS = (RAW / "hg38.fa.part00", RAW / "hg38.fa.part01")
OUTPUT = RAW / "hg38.fa"


def assemble_parts(parts: Sequence[Path], output: Path) -> None:
    if not parts:
        raise ValueError("At least one genome part is required.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")

    missing = [part for part in parts if not part.is_file()]
    if missing:
        names = ", ".join(str(part) for part in missing)
        raise FileNotFoundError(f"Missing genome part(s): {names}")

    handle, temporary_path = tempfile.mkstemp(
        prefix=f"{output.name}.",
        suffix=".tmp",
        dir=str(output.parent),
    )
    try:
        with os.fdopen(handle, "wb") as target:
            for part in parts:
                with part.open("rb") as source:
                    shutil.copyfileobj(source, target)
        os.replace(temporary_path, output)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


def main() -> None:
    assemble_parts(PARTS, OUTPUT)
    print(f"Reassembled hg38 FASTA at {OUTPUT}")


if __name__ == "__main__":
    main()

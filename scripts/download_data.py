"""Download CMS DE-SynPUF Sample 1 (2008-2010) into data/raw/.

Primary source is CMS. If cms.gov is unreachable (e.g. sandboxed networks) the
script falls back to a GitHub-hosted mirror of the same unmodified CSVs.
Note: the public CMS zips contain the same CSVs; the mirror lacks the carrier file,
which this project does not use.
"""
import io
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

FILES = [
    "DE1_0_2008_Beneficiary_Summary_File_Sample_1",
    "DE1_0_2009_Beneficiary_Summary_File_Sample_1",
    "DE1_0_2010_Beneficiary_Summary_File_Sample_1",
    "DE1_0_2008_to_2010_Inpatient_Claims_Sample_1",
    "DE1_0_2008_to_2010_Outpatient_Claims_Sample_1",
]
CMS = "https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/SynPUFs/Downloads/{}.zip"
MIRROR = "https://media.githubusercontent.com/media/urvagandhi/RWEsearch-Hackathon/main/data/{}.csv"


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as r:
        return r.read()


for name in FILES:
    out = RAW / f"{name}.csv"
    if out.exists():
        continue
    try:
        with zipfile.ZipFile(io.BytesIO(fetch(CMS.format(name)))) as z:
            out.write_bytes(z.read(f"{name}.csv"))
        print("CMS   ", name)
    except Exception as e:  # noqa: BLE001
        print(f"CMS failed ({e.__class__.__name__}); using mirror for {name}")
        out.write_bytes(fetch(MIRROR.format(name)))

import requests
import zipfile
from pathlib import Path

DOWNLOAD_DIR = Path("./data")
FILES = [
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cn26.zip",
        "save_as": "candidate_master.txt",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cm26.zip",
        "save_as": "committee_master26.txt",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/pas226.zip",
        "save_as": "comm26.txt",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/indiv26.zip",
        "save_as": "indiv26.txt",
    },
]


def download_file(url: str, save_path: Path):
    print(f"Downloading {url} ...")
    response = requests.get(url, stream=True)

    if response.status_code != 200:
        raise Exception(f"Download failed: {response.status_code}")

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    print(f"Downloaded → {save_path}")


def unzip_file(zip_path: Path, extract_to: Path):
    print(f"Unzipping {zip_path} ...")
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_to)
    print("Unzip complete.")


if __name__ == "__main__":
    for file_info in FILES:
        url = file_info["url"]
        save_as = DOWNLOAD_DIR / file_info["save_as"]
        rename_rules = file_info.get("rename_rules", {})

        if save_as.exists():
            print(f"{save_as} exists")
            continue
        # Step 1: Download file
        download_file(url, save_as)

        # Step 2: Unzip if ZIP file
        if save_as.suffix == ".zip":
            unzip_file(save_as, DOWNLOAD_DIR)

    print("All tasks finished")

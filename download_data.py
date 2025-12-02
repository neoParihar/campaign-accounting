import requests
import zipfile
from pathlib import Path
from tqdm import tqdm

DOWNLOAD_DIR = Path("./data")
FILES = [
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cn26.zip",
        "save_as": "candidate_master.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cm26.zip",
        "save_as": "committee_master26.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/pas226.zip",
        "save_as": "comm26.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/ccl26.zip",
        "save_as": "candcom.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/indiv26.zip",
        "save_as": "indiv26.zip",
    },
]


def download_file(url: str, dest_path: Path):
    chunk_size = 1024 * 1024
    with requests.get(url, stream=True) as response:
        response.raise_for_status()

        total_size = int(response.headers.get("content-length", 0))
        content_type = response.headers.get("content_type", "unknown")
        print(f"Content-Type: {content_type}")
        print(f"Content-Length: {total_size} bytes")

        with (
            open(dest_path, "wb") as f,
            tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                unit_divisor=1024,
                desc=f"Downloading {dest_path.name}",
            ) as bar,
        ):
            for chunk in response.iter_content(chunk_size=chunk_size):
                if not chunk:
                    continue
                f.write(chunk)
                bar.update(len(chunk))


def unzip_file(zip_path: Path, extract_to: Path):
    with zipfile.ZipFile(zip_path, "r") as z:
        names = z.namelist()
        print("Files in ZIP:", names)

        extract_to.mkdir(parents=True, exist_ok=True)
        z.extractall(extract_to)


if __name__ == "__main__":
    for file_info in FILES:
        url = file_info["url"]
        save_as = DOWNLOAD_DIR / file_info["save_as"]

        if save_as.exists():
            print(f"{save_as} exists")
            continue
        # Step 1: Download file
        download_file(url, save_as)

        # Step 2: Unzip if ZIP file
        if save_as.suffix == ".zip":
            unzip_file(save_as, DOWNLOAD_DIR)

    print("All tasks finished")

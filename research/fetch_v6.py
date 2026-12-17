"""Tải các bộ ảnh bệnh da công khai cho v6, thu nhỏ ngay khi tải (cạnh ngắn tối đa 512 px) và ghi bảng nhãn.

Mỗi bộ có giấy phép riêng (xem SOURCES.md trong thư mục đích): chỉ dùng nghiên cứu/học tập, ghi nguồn,
không tìm cách nhận dạng người trong ảnh, không đưa ảnh lên GitHub.

Chạy: python fetch_v6.py --out F:/Dowloads/Data-v6 [--only scin,isic,...]   (chạy lại thì tiếp tục phần còn thiếu)
"""

import argparse
import ast
import csv
import hashlib
import io
import json
import re
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from PIL import Image, ImageFile, ImageOps

Image.MAX_IMAGE_PIXELS = 120_000_000
ImageFile.LOAD_TRUNCATED_IMAGES = False
csv.field_size_limit(10**9)
AGENT = {"User-Agent": "research-client"}
PICTURE = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
SHORT_SIDE = 512


def get(url, headers=None, tries=7, timeout=90):
    error = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, **(headers or {})}), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 410):
                raise
            error = e
        except Exception as e:  # mạng hay bị ngắt giữa chừng: thử lại
            error = e
        time.sleep(min(20, 1.5 * 2**k))
    raise error


def get_json(url):
    return json.loads(get(url))


class RemoteFile(io.RawIOBase):
    """Tệp trên mạng đọc theo đoạn (HTTP Range), để lấy vài ảnh trong zip lớn mà không tải cả tệp."""

    BLOCK = 4 * 1024 * 1024

    def __init__(self, url, size):
        self.url, self.size, self.pos, self.blocks = url, size, 0, {}

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def _block(self, n):
        if n not in self.blocks:
            end = min(self.size, (n + 1) * self.BLOCK) - 1
            data = get(self.url, {"Range": f"bytes={n * self.BLOCK}-{end}"}, timeout=180)
            if len(data) != end - n * self.BLOCK + 1:
                raise OSError("Máy chủ không hỗ trợ tải theo đoạn")
            if len(self.blocks) > 6:
                self.blocks.pop(next(iter(self.blocks)))
            self.blocks[n] = data
        return self.blocks[n]

    def readinto(self, buffer):
        want = min(len(buffer), self.size - self.pos)
        if want <= 0:
            return 0
        n, start = divmod(self.pos, self.BLOCK)
        piece = self._block(n)[start : start + want]
        buffer[: len(piece)] = piece
        self.pos += len(piece)
        return len(piece)


class Store:
    FIELDS = ["source", "file", "label", "case", "extra", "width", "height"]

    def __init__(self, out, source):
        self.source, self.root = source, Path(out) / "images" / source
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = Path(out) / "index" / f"{source}.csv"
        self.index.parent.mkdir(parents=True, exist_ok=True)
        self.lock, self.saved, self.failed = threading.Lock(), 0, 0
        self.done = set()
        if self.index.exists():
            with self.index.open(encoding="utf-8") as f:
                self.done = {r["file"] for r in csv.DictReader(f)}
        else:
            self.index.write_text(",".join(self.FIELDS) + "\n", encoding="utf-8")

    def name(self, key):
        return hashlib.sha1(key.encode()).hexdigest()[:20] + ".jpg"

    def has(self, key):
        return self.name(key) in self.done

    def put(self, key, data, label, case="", extra=None):
        name = self.name(key)
        try:
            with Image.open(io.BytesIO(data)) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                width, height = im.size
                if min(im.size) > SHORT_SIDE:
                    k = SHORT_SIDE / min(im.size)
                    im = im.resize((round(width * k), round(height * k)), Image.LANCZOS)
                im.save(self.root / name, "JPEG", quality=92)
        except Exception as e:
            return self.fail(key, e)
        with self.lock:
            with self.index.open("a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([self.source, name, label, case, json.dumps(extra or {}, ensure_ascii=False), width, height])
            self.done.add(name)
            self.saved += 1
            if self.saved % 500 == 0:
                print(f"  {self.source}: +{self.saved} (tổng {len(self.done)})", flush=True)

    def fail(self, key, error):
        with self.lock:
            self.failed += 1
            if self.failed <= 5:
                print(f"  {self.source}: lỗi {key[-70:]}: {str(error)[:90]}", flush=True)


def fetch_many(store, jobs, workers):
    """jobs: (khóa, url hoặc danh sách url dự phòng, nhãn, ca, thông tin thêm)."""

    def one(job):
        key, url, label, case, extra = job
        if store.has(key):
            return
        data = None
        for address in [url] if isinstance(url, str) else url:
            try:
                data = get(address, tries=4, timeout=60)
                break
            except Exception as e:
                error = e
        if data is None:
            return store.fail(key, error)
        store.put(key, data, label, case, extra)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs))


def from_zip(store, url, size, pick):
    """pick(đường dẫn trong zip) -> (nhãn, ca, thêm) hoặc None."""
    remote = io.BufferedReader(RemoteFile(url, size), 1024 * 1024)
    with zipfile.ZipFile(remote) as z:
        for item in sorted(z.infolist(), key=lambda i: i.header_offset):
            path = item.filename
            if item.is_dir() or not path.lower().endswith(PICTURE) or "__MACOSX" in path:
                continue
            chosen = pick(path)
            if chosen and not store.has(path):
                for attempt in range(3):
                    try:
                        data = z.read(item)
                        break
                    except Exception as e:
                        data, error = None, e
                        time.sleep(3)
                store.put(path, data, *chosen) if data else store.fail(path, error)


def mendeley(dataset):
    return get_json(f"https://data.mendeley.com/public-api/datasets/{dataset}")["files"]


def zenodo(record):
    return {f["key"]: (f["links"]["self"], f["size"]) for f in get_json(f"https://zenodo.org/api/records/{record}")["files"]}


def parents(path):
    return [p.lower() for p in PurePosixPath(path).parts[:-1]]


def scin(store, labels):
    base = "https://storage.googleapis.com/dx-scin-public-data/"
    # Bản sao giống từng byte, tải nhanh hơn.
    mirror = "https://huggingface.co/datasets/HawkFranklin-Research/SCIN-Dermatology-Raw-Images/resolve/main/images/"
    with open(labels / "scin_cases.csv", encoding="utf-8") as f:
        cases = {r["case_id"]: r for r in csv.DictReader(f)}
    jobs = []
    with open(labels / "scin_labels.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            weights = ast.literal_eval(r["weighted_skin_condition_label"] or "{}")
            if not weights:
                continue
            case = cases[r["case_id"]]
            told = [k.split("symptoms_", 1)[1] for k, v in case.items()
                    if v == "YES" and k.startswith(("condition_symptoms_", "other_symptoms_"))]
            extra = {"weights": weights, "symptoms": told, "duration": case["condition_duration"],
                     "body": [k[11:] for k, v in case.items() if v == "YES" and k.startswith("body_parts_")],
                     "fitzpatrick": r["dermatologist_fitzpatrick_skin_type_label_1"]}
            for i in "123":
                if path := case[f"image_{i}_path"]:
                    jobs.append((path, [mirror + path.split("/")[-1], base + urllib.parse.quote(path)], max(weights, key=weights.get), r["case_id"],
                                 {**extra, "shot": case[f"image_{i}_shot_type"]}))
    fetch_many(store, jobs, 48)


def isic(store, labels):
    url = "https://api.isic-archive.com/api/v2/images/search/?" + urllib.parse.urlencode(
        {"query": 'image_type:"clinical: close-up"', "limit": 100})
    jobs = []
    while url:
        page = get_json(url)
        url = page.get("next")
        for r in page["results"]:
            c = r["metadata"]["clinical"]
            levels = [c.get(f"diagnosis_{i}") for i in range(1, 6)]
            label = next((x for x in reversed(levels) if x), "")
            jobs.append((r["isic_id"], r["files"]["full"]["url"], label, c.get("patient_id") or c.get("lesion_id") or r["isic_id"],
                         {"levels": levels, "lesion": c.get("lesion_id"), "by": r["attribution"], "license": r["copyright_license"]}))
    fetch_many(store, jobs, 48)


def dermacon(store, labels):
    with open(labels / "Skin_Metadata.tab", encoding="utf-8") as f:
        meta = {r["Image_name"].lower(): r for r in csv.DictReader(f, delimiter="\t")}
    files = get_json("https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/W7OUZM")
    for f in files["data"]["latestVersion"]["files"]:
        d = f["dataFile"]
        if not d["filename"].startswith("DATASET_"):
            continue
        # Dataverse không cho đọc từng đoạn qua chuyển hướng: tải cả zip rồi xóa.
        temp = store.root.parent / d["filename"]
        download(f"https://dataverse.harvard.edu/api/access/datafile/{d['id']}", temp, d["filesize"])
        with zipfile.ZipFile(temp) as z:
            for path in z.namelist():
                r = meta.get(PurePosixPath(path).name.lower())
                if r and not store.has(path):
                    store.put(path, z.read(path), r["Disease_label"], r["Subject_ID"],
                              {"sub": r["Sub_class"], "main": r["Main_class"], "body": r["Body_part"], "fitzpatrick": r["Fitzpatrick"], "quality": r["Quality"]})
        temp.unlink()


def download(url, path, size):
    """Tải tệp lớn, đứt thì tải tiếp từ chỗ dừng."""
    for k in range(200):
        have = path.stat().st_size if path.exists() else 0
        if have >= size:
            return
        try:
            request = urllib.request.Request(url, headers={**AGENT, "Range": f"bytes={have}-"})
            with urllib.request.urlopen(request, timeout=90) as r:
                if have and r.status != 206:
                    have = 0
                with path.open("ab" if have else "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
        except Exception as e:
            print(f"  {path.name}: đứt ở {path.stat().st_size / 1e6 if path.exists() else 0:.0f} MB ({str(e)[:50]}), tải tiếp", flush=True)
            time.sleep(min(30, 2 + k))
    raise OSError(f"Không tải xong {path.name}")


def bd(store, labels):
    url, size = next(iter(zenodo("20993472").values()))
    from_zip(store, url, size, lambda p: (parents(p)[-1], "", {}))


def healthy(store, labels):
    original = "e73b285a-def8-4670-a991-e3d675fc70ec"  # thư mục Original/not_infacted
    found = [f for f in mendeley("x4hgnjj5gv") if f.get("folder_id") == original]
    if not found:
        found = get_json(f"https://data.mendeley.com/public-api/datasets/x4hgnjj5gv/files?folder_id={original}&version=2")
    fetch_many(store, [(f["filename"], f["content_details"]["download_url"], "healthy skin", "", {}) for f in found
                       if f["filename"].lower().endswith(PICTURE)], 8)


def skindisnet(store, labels):
    f = next(x for x in mendeley("yj3md44hxg") if x["filename"] == "SkinDisNet_2.zip")
    d = f["content_details"]

    def pick(path):
        if any("augment" in p for p in parents(path)):
            return None
        return parents(path)[-1], "", {"name": PurePosixPath(path).name}

    from_zip(store, d["download_url"], d["size"], pick)


def viral(store, labels):
    d = mendeley("dfztdtfsxz")[0]["content_details"]
    from_zip(store, d["download_url"], d["size"], lambda p: (" ".join(parents(p)[-2:]), "", {"name": PurePosixPath(p).name}))


def mcsi(store, labels):
    url, size = zenodo("8360076")["MCSI.zip"]
    # images/normal_82.png: tên bệnh nằm trong tên tệp.
    from_zip(store, url, size, lambda p: (PurePosixPath(p).stem.rsplit("_", 1)[0], "", {}))


def scabies(store, labels):
    d = next(x for x in mendeley("mg6sb9b8x4") if x["filename"] == "SCAB_original.zip")["content_details"]
    from_zip(store, d["download_url"], d["size"], lambda p: (" ".join(parents(p)) or "scabies", "", {}))


def dermoped(store, labels):
    for name, (url, size) in zenodo("20829588").items():
        seen = {}

        def pick(path):
            place = parents(path)
            patient = next((p for p in place if p.startswith("patient")), None)
            if not patient or place[-1] != "crops":
                return None
            seen[patient] = seen.get(patient, 0) + 1
            # Mỗi bệnh nhân có hàng trăm mảnh cắt gần giống nhau: lấy tối đa 12.
            return (name[:-4].replace("_", " "), f"{name[:-4]}-{patient}", {}) if seen[patient] <= 12 else None

        from_zip(store, url, size, pick)


def f17k(store, labels):
    """Trang DermaAmin đã gỡ đường dẫn ảnh gốc, nên lấy bản đóng gói sẵn (cùng giấy phép CC BY-NC-SA 3.0).

    Chỉ dùng 11.394 ảnh thuộc bản đã làm sạch Fitzpatrick17k-C. Cần pyarrow (chạy bằng .venv-research).
    """
    import pyarrow.parquet as parquet

    base = "https://huggingface.co/datasets/Layered-Labs/Fitzpatrick17k/resolve/main/data/"
    for f in get_json("https://huggingface.co/api/datasets/Layered-Labs/Fitzpatrick17k/tree/main/data"):
        name = PurePosixPath(f["path"]).name
        temp = store.root.parent / name
        download(base + name, temp, f["size"])
        with parquet.ParquetFile(temp) as table:
            for batch in table.iter_batches(batch_size=64):
                for r in batch.to_pylist():
                    if r["in_fitzpatrick17k_c"] and not store.has(r["md5hash"]):
                        store.put(r["md5hash"], r["image"]["bytes"], r["label"], "",
                                  {"fitzpatrick": r["fitzpatrick_scale"], "qc": r["qc"] or ""})
        temp.unlink()


SOURCES = {f.__name__: f for f in (bd, viral, mcsi, scabies, healthy, skindisnet, isic, dermacon, scin, dermoped, f17k)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--labels", default=str(Path(__file__).resolve().parent / "cache" / "ext" / "labels"))
    parser.add_argument("--only", default=",".join(SOURCES))
    args = parser.parse_args()
    for name in args.only.split(","):
        store, start = Store(args.out, name), time.time()
        try:
            SOURCES[name](store, Path(args.labels))
            state = "XONG"
        except Exception as e:
            state = f"LỖI {type(e).__name__}: {str(e)[:160]}"
        print(f"{state} {name}: tổng {len(store.done)} ảnh, lần này +{store.saved}, hỏng {store.failed}, {time.time() - start:.0f}s", flush=True)

"""ONNX Runtime 공식 NuGet 패키지로 GitHub 배포본과 같은 구조의 aarch64 tgz를 만든다.

GitHub의 onnxruntime 1.18.1 배포 파일(onnxruntime-linux-aarch64-1.18.1.tgz)을 받을 수 없게 되어,
같은 버전의 Microsoft 공식 NuGet 패키지에서 Pi용 라이브러리와 헤더를 꺼내 같은 모양으로 묶는다.

    python make_ort_tarball.py microsoft.ml.onnxruntime.1.18.1.nupkg 출력폴더

결과 구조 (Dockerfile이 --strip-components=1로 푸는 모양):
    onnxruntime-linux-aarch64-1.18.1/include/*.h
    onnxruntime-linux-aarch64-1.18.1/lib/libonnxruntime.so.1.18.1   (실제 파일)
    onnxruntime-linux-aarch64-1.18.1/lib/libonnxruntime.so          (위 파일을 가리키는 링크)
"""

import io
import sys
import tarfile
import zipfile
from pathlib import Path

VERSION = "1.18.1"
TOP = f"onnxruntime-linux-aarch64-{VERSION}"


def add_bytes(tar, name, data, mode=0o644):
    info = tarfile.TarInfo(f"{TOP}/{name}")
    info.size = len(data)
    info.mode = mode
    tar.addfile(info, io.BytesIO(data))


def main():
    nupkg, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{TOP}.tgz"
    with zipfile.ZipFile(nupkg) as z, tarfile.open(out, "w:gz") as tar:
        for name in z.namelist():
            if name.startswith("build/native/include/") and name.endswith(".h"):
                add_bytes(tar, "include/" + Path(name).name, z.read(name))
        lib = z.read("runtimes/linux-arm64/native/libonnxruntime.so")
        add_bytes(tar, f"lib/libonnxruntime.so.{VERSION}", lib, 0o755)
        link = tarfile.TarInfo(f"{TOP}/lib/libonnxruntime.so")
        link.type = tarfile.SYMTYPE
        link.linkname = f"libonnxruntime.so.{VERSION}"
        tar.addfile(link)
    print(out)


if __name__ == "__main__":
    main()

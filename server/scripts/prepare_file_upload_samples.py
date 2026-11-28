"""Generate valid synthetic PDF fixtures and exact multipart slices locally."""

import argparse
from pathlib import Path


def sample_pdf(padding: int = 0) -> bytes:
    content = (
        b"BT /F1 12 Tf 50 750 Td (VMIS storage verification sample) Tj ET\n"
        + b" " * padding
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length "
        + str(len(content)).encode()
        + b" >>\nstream\n"
        + content
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    result = bytearray(b"%PDF-1.7\n")
    offsets = [0]
    for number, body in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(result)
    result.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        result.extend(f"{offset:010d} 00000 n \n".encode())
    result.extend(
        f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(result)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--part-size",
        type=int,
        default=8 * 1024**2,
        help="Match MULTIPART_PART_SIZE_BYTES",
    )
    args = parser.parse_args()
    if not 5 * 1024**2 <= args.part_size <= 64 * 1024**2:
        parser.error("Sample part size must be 5..64 MiB")
    destination = Path("tmp/files-samples")
    destination.mkdir(parents=True, exist_ok=True)
    small = sample_pdf()
    target = args.part_size + 1024**2
    padding = target - len(small)
    for _ in range(5):
        large = sample_pdf(padding)
        padding += target - len(large)
        if len(large) == target:
            break
    assert len(large) == target
    files = {
        "sample.pdf": small,
        "multipart.pdf": large,
        "part-1.bin": large[: args.part_size],
        "part-2.bin": large[args.part_size :],
    }
    for name, data in files.items():
        path = destination / name
        path.write_bytes(data)
        print(f"{path.resolve()}: {len(data)} bytes")
    print("Set single_size_bytes:", len(small))
    print("Set multipart_size_bytes:", len(large))


if __name__ == "__main__":
    main()

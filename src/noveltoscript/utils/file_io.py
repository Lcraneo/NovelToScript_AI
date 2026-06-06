"""
File I/O utilities with automatic encoding detection.

Novels can come in many encodings (UTF-8, GBK, Shift-JIS, Latin-1, etc.).
This module detects encoding and reads files safely.
"""

from __future__ import annotations

from pathlib import Path


def detect_encoding(file_path: Path, sample_size: int = 100_000) -> str:
    """Detect the text encoding of a file.

    Tries common encodings in order of likelihood, falling back to UTF-8.

    Args:
        file_path: Path to the file.
        sample_size: Number of bytes to read for detection.

    Returns:
        The detected encoding name (e.g., 'utf-8', 'gbk').
    """
    # Encoding detection order
    encodings = ["utf-8", "utf-8-sig", "gbk", "gb2312", "shift-jis", "latin-1", "cp1252"]

    raw = b""
    try:
        with open(file_path, "rb") as f:
            raw = f.read(sample_size)
    except OSError:
        return "utf-8"  # Can't read file, assume UTF-8

    # Check for BOM
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith(b"\xff\xfe"):
        return "utf-16-le"
    if raw.startswith(b"\xfe\xff"):
        return "utf-16-be"

    # Try each encoding
    for enc in encodings:
        try:
            raw.decode(enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue

    return "utf-8"  # Final fallback


def read_file(file_path: Path, encoding: str | None = None) -> str:
    """Read a text file with automatic encoding detection.

    Args:
        file_path: Path to the file.
        encoding: Force a specific encoding. If None, auto-detect.

    Returns:
        The file contents as a string.

    Raises:
        FileNotFoundError: If the file doesn't exist.
        UnicodeDecodeError: If the file can't be decoded with any encoding.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    if encoding is None:
        encoding = detect_encoding(path)

    with open(path, "r", encoding=encoding) as f:
        return f.read()


def write_file(
    file_path: Path,
    content: str,
    encoding: str = "utf-8",
    create_dirs: bool = True,
) -> Path:
    """Write text content to a file, creating parent directories if needed.

    Args:
        file_path: Path to write to.
        content: The text content to write.
        encoding: Output encoding (default: UTF-8).
        create_dirs: Whether to create parent directories.

    Returns:
        The path that was written to.
    """
    path = Path(file_path)
    if create_dirs:
        path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding=encoding) as f:
        f.write(content)

    return path

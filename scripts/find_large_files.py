"""Cari semua file yang di-track git dengan ukuran > 50 MB."""
import subprocess
import sys

# Dapatkan daftar semua file yang di-track git
result = subprocess.run(
    ["git", "ls-files"],
    capture_output=True, text=True, check=True
)
files = result.stdout.strip().split("\n")

large_files = []
for f in files:
    if not f:
        continue
    # Dapatkan ukuran file dari git object
    size_result = subprocess.run(
        ["git", "cat-file", "-s", f],
        capture_output=True, text=True
    )
    if size_result.returncode == 0 and size_result.stdout.strip():
        size = int(size_result.stdout.strip())
        if size > 52428800:  # 50 MB
            large_files.append((size, f))

# Urutkan dari terbesar
large_files.sort(reverse=True)

print(f"File yang terlalu besar (>50 MB): {len(large_files)}")
print()
for size, path in large_files:
    size_mb = size / (1024 * 1024)
    print(f"  {size_mb:8.2f} MB  {path}")

print()
print("Total ukuran file besar:")
total = sum(s for s, _ in large_files)
print(f"  {total / (1024 * 1024):.2f} MB")

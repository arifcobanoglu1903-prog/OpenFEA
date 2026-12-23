"""
OpenFEA PyInstaller Build & Standalone Distribution Orchestrator
Builds the offline Windows .exe application and verifies executable integrity.
"""

import os
import sys
import subprocess
import shutil

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_FILE = os.path.join(BASE_DIR, "packaging", "openfea.spec")
DIST_DIR = os.path.join(BASE_DIR, "dist")
BUILD_DIR = os.path.join(BASE_DIR, "build")


def build():
    print("======================================================================")
    print("                OPENFEA WINDOWS STANDALONE EXE DERLEME                ")
    print("======================================================================")
    print(f"Base Directory: {BASE_DIR}")
    print(f"Spec File:      {SPEC_FILE}")
    print(f"Dist Directory: {DIST_DIR}")

    # Run PyInstaller
    cmd = [
        sys.executable,
        "-m", "PyInstaller",
        "--clean",
        "-y",
        SPEC_FILE,
        f"--distpath={DIST_DIR}",
        f"--workpath={BUILD_DIR}",
    ]

    print("\nPyInstaller çalıştırılıyor...")
    result = subprocess.run(cmd, cwd=BASE_DIR)
    if result.returncode != 0:
        print(f"\n❌ Derleme başarısız oldu! (Çıkış kodu: {result.returncode})")
        return result.returncode

    exe_path = os.path.join(DIST_DIR, "OpenFEA", "OpenFEA.exe")
    if not os.path.exists(exe_path):
        print(f"\n❌ OpenFEA.exe bulunamadı: {exe_path}")
        return 1

    print("\n----------------------------------------------------------------------")
    print("✅ DERLEME BAŞARIYLA TAMAMLANDI!")
    print(f"Çıktı Konumu: {exe_path}")
    print(f"Toplam Klasör Boyutu: {get_dir_size_mb(os.path.dirname(exe_path)):.1f} MB")
    print("----------------------------------------------------------------------")
    return 0


def get_dir_size_mb(path: str) -> float:
    total_bytes = 0
    for root, dirs, files in os.walk(path):
        for f in files:
            fp = os.path.join(root, f)
            try:
                total_bytes += os.path.getsize(fp)
            except Exception:
                pass
    return total_bytes / (1024.0 * 1024.0)


if __name__ == "__main__":
    sys.exit(build())

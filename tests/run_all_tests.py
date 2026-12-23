"""
OpenFEA Complete Verification Test Suite Runner
Executes all unit tests and outputs analytical vs FEM comparison summary.
"""

import os
import sys
import unittest
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


def run_all_tests():
    print("======================================================================")
    print("           OPENFEA MÜHENDİSLİK DOĞRULAMA TEST PAKETİ                 ")
    print("======================================================================")
    t0 = time.time()

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_modules = [
        "tests.test_patch",
        "tests.test_tensile_bar",
        "tests.test_cantilever",
        "tests.test_equilibrium",
    ]

    for mod_name in test_modules:
        mod = __import__(mod_name, fromlist=["*"])
        suite.addTests(loader.loadTestsFromModule(mod))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    elapsed = time.time() - t0
    print("\n----------------------------------------------------------------------")
    print(f"Toplam Test Süresi: {elapsed:.3f} saniye")
    print(f"Koşulan Testler:   {result.testsRun}")
    print(f"Başarısız (Fail):  {len(result.failures)}")
    print(f"Hatalı (Error):    {len(result.errors)}")
    print("----------------------------------------------------------------------")

    if result.wasSuccessful():
        print(">>> TÜM DOĞRULAMA TESTLERİ BAŞARIYLA GEÇTİ (100% OK) <<<")
        return 0
    else:
        print(">>> BAZI TESTLER BAŞARISIZ OLDU! <<<")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())

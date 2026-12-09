# Zufallstests 6 aus 49 (Runde 1)

Bericht: https://claude.ai/artifact/C7tZLTtzwriTejwpGmo4u3

Reproduzieren (Python 3, numpy, scipy, pandas, matplotlib; ca. 80 s auf 4 Kernen):

    python3 zufallstests.py ../daten/lotto_6aus49_1955-2026.csv ergebnisse --sims 100000 --seed 20261209
    python3 grafiken.py ergebnisse

Daten: SHA-256 0be2a2135b81efd59133b2cfd07940b0776e08fc256d6c22d11fc4f528da3566.
Liest die CSV über backtest/lotto_backtest/data.py (gleiche Einlese-Logik wie der Backtest).
mc.npz (Simulationsrohdaten, groß) wird nicht mitgeliefert; es entsteht beim Lauf neu.

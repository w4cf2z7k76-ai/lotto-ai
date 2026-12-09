"""Grafiken für den Bericht. Aufruf: python3 grafiken.py <ausgabeordner der Analyse>"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path(sys.argv[1])
res = json.loads((out / "ergebnis.json").read_text())
per = pd.read_csv(out / "je_zahl.csv")
mc = np.load(out / "mc.npz")
n = res["n_ziehungen"]; P = 6 / 49; e = res["erwartung_je_zahl"]

BLUE, ORANGE, GRAY, TXT, TXT2 = "#257de0", "#f47230", "#c8c8c8", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT2,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#eeeeee",
                     "axes.axisbelow": True, "savefig.dpi": 150})
quelle = f"{n:,} Ziehungen {res['von'][:4]}–{res['bis'][:4]} · Grau: 95 %-Bereich aus {res['sims']:,} fairen Simulationen".replace(",", ".")

# 1 Häufigkeiten: Abweichung vom Erwartungswert je Zahl
fig, ax = plt.subplots(figsize=(10, 4))
x = per["zahl"]
ax.fill_between(x, per["mc_p025"] - e, per["mc_p975"] - e, step="mid", color=GRAY, alpha=.6, lw=0)
ax.bar(x, per["anzahl"] - e, width=.7, color=BLUE)
ax.axhline(0, color=TXT2, lw=1); ax.margins(y=.15)
for _, r in per.loc[(per["anzahl"] - e).abs().nlargest(3).index].iterrows():
    d = r["anzahl"] - e
    ax.annotate(f"{int(r['zahl'])}: {int(r['anzahl'])}×", (r["zahl"], d), xytext=(0, 4 if d > 0 else -12),
                textcoords="offset points", ha="center", fontsize=8, color=TXT)
ax.set_xlim(.3, 49.7); ax.set_xticks(range(1, 50, 2))
ax.set_xlabel("Zahl"); ax.set_ylabel(f"Treffer minus Erwartung ({e:.1f})".replace(".", ","))
ax.set_title("Häufigkeit je Zahl: Abweichung vom Erwartungswert", loc="left", color=TXT)
fig.text(.01, .01, quelle, fontsize=8, color=TXT2); fig.tight_layout(rect=(0, .04, 1, 1))
fig.savefig(out / "abb1_haeufigkeiten.png"); plt.close(fig)

# 2 Chi-Quadrat beobachtet vs. Simulation
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.hist(mc["chi2"], bins=80, color=GRAY, edgecolor="white", lw=.3)
ax.axvline(res["chi2"], color=ORANGE, lw=2)
ax.annotate(f"beobachtet: {res['chi2']:.1f}\nMC-p = {res['p_chi2_mc']:.3f}".replace(".", ","),
            (res["chi2"], ax.get_ylim()[1] * .85), xytext=(6, 0), textcoords="offset points", color=TXT, fontsize=9)
ax.set_xlabel("Chi-Quadrat-Statistik der 49 Häufigkeiten"); ax.set_ylabel("Simulationen")
ax.set_title("Globaler Chi-Quadrat-Test gegen faire Ziehungen", loc="left", color=TXT)
fig.text(.01, .01, f"Grau: Verteilung in {res['sims']:,} simulierten fairen Ziehungsreihen".replace(",", "."), fontsize=8, color=TXT2)
fig.tight_layout(rect=(0, .05, 1, 1)); fig.savefig(out / "abb2_chi2.png"); plt.close(fig)

# 3 Gap-Verteilung gepoolt vs. geometrisch
obs = mc["pooled_obs"]; sim = mc["pooled"] / res["sims"]
g = np.arange(1, len(obs) + 1)
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(g[:-1], sim[:-1], color=GRAY, lw=2, label="Erwartung (faire Simulation)")
ax.plot(g[-1:], sim[-1:], "_", color=GRAY, ms=18, mew=2)
ax.plot(g, obs, "o", color=BLUE, ms=6, label="beobachtet")
ax.set_xticks(g); ax.set_xticklabels([str(i) for i in g[:-1]] + [f">{len(g)-1}"])
ax.set_xlabel("Abstand zwischen zwei Treffern derselben Zahl (Ziehungen)"); ax.set_ylabel("Anzahl Abstände, alle Zahlen")
ax.set_title("Gap-Verteilung: beobachtet vs. fairer Zufall", loc="left", color=TXT)
ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(out / "abb3_gaps.png"); plt.close(fig)

# 4 Längster Gap je Zahl vs. Simulation
lo = np.percentile(mc["maxgap"], 2.5, axis=0); hi = np.percentile(mc["maxgap"], 97.5, axis=0)
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.fill_between(per["zahl"], lo, hi, step="mid", color=GRAY, alpha=.6, lw=0)
ax.plot(per["zahl"], per["laengster_gap"], "o", color=BLUE, ms=6)
r = per.loc[per["laengster_gap"].idxmax()]
ax.annotate(f"{int(r['zahl'])}: {int(r['laengster_gap'])} Ziehungen", (r["zahl"], r["laengster_gap"]),
            xytext=(6, 0), textcoords="offset points", fontsize=8, color=TXT, va="center")
ax.set_xlim(.3, 49.7); ax.set_xticks(range(1, 50, 2))
ax.set_xlabel("Zahl"); ax.set_ylabel("Längste Pause (Ziehungen)")
ax.set_title("Längste Pause je Zahl", loc="left", color=TXT)
fig.text(.01, .01, quelle, fontsize=8, color=TXT2); fig.tight_layout(rect=(0, .04, 1, 1))
fig.savefig(out / "abb4_laengste_pause.png"); plt.close(fig)
print("ok")

"""Prévoit le nombre de missions de la semaine suivante, par zone.

Démarche :
  1. Agréger les missions en comptes journaliers par zone.
  2. Comparer 3 méthodes par backtest glissant sur les 8 dernières semaines
     (chaque semaine est prédite en n'utilisant que les données antérieures) :
       - naïf saisonnier : même jour de la semaine précédente ;
       - moyenne des 4 derniers mêmes jours de la semaine ;
       - régression de Poisson par zone : jour de la semaine + tendance.
  3. Retenir la méthode qui se trompe le moins sur le total hebdomadaire par
     zone (c'est la question posée), vérifier que ses intervalles de
     prédiction sont fiables, puis prédire la semaine suivante.
  4. Répartir la prévision par créneau horaire pour aider au positionnement
     de la flotte.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "missions.csv"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

N_BACKTEST_WEEKS = 8
N_SIM = 5000
SEED = 7
JOURS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
CRENEAUX = ["00h-06h", "06h-12h", "12h-18h", "18h-24h"]


# ---------------------------------------------------------------- données
def load_daily_counts() -> pd.DataFrame:
    df = pd.read_csv(DATA, parse_dates=["date"])
    zones = sorted(df["zone"].unique())
    days = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    counts = (
        df.groupby(["date", "zone"]).size()
        .reindex(pd.MultiIndex.from_product([days, zones], names=["date", "zone"]),
                 fill_value=0)
        .rename("n").reset_index()
    )
    counts["dow"] = counts["date"].dt.dayofweek
    counts["t"] = (counts["date"] - days[0]).dt.days
    return counts


# ---------------------------------------------------------------- méthodes
# Chaque méthode renvoie une matrice de simulations (N_SIM x nb de lignes de
# `future`). La prévision ponctuelle est la moyenne des simulations ; les
# intervalles sont ses percentiles.

def sim_naive(train, future, rng):
    last_week = train[train["date"] > train["date"].max() - pd.Timedelta(days=7)]
    lookup = last_week.set_index(["zone", "dow"])["n"]
    mu = future.apply(lambda r: lookup[(r["zone"], r["dow"])], axis=1).to_numpy(float)
    return rng.poisson(np.maximum(mu, 0.1), size=(N_SIM, len(mu)))


def sim_mean4(train, future, rng):
    recent = train[train["date"] > train["date"].max() - pd.Timedelta(days=28)]
    lookup = recent.groupby(["zone", "dow"])["n"].mean()
    mu = future.apply(lambda r: lookup[(r["zone"], r["dow"])], axis=1).to_numpy(float)
    # La moyenne de 4 valeurs est elle-même incertaine (variance mu / 4),
    # on l'ajoute au bruit de Poisson du jour prédit.
    mu_draws = rng.normal(mu, np.sqrt(mu / 4), size=(N_SIM, len(mu)))
    return rng.poisson(np.maximum(mu_draws, 0.1))


def sim_poisson(train, future, rng):
    sims = np.zeros((N_SIM, len(future)))
    for zone in future["zone"].unique():
        idx = np.where(future["zone"].to_numpy() == zone)[0]
        model = smf.glm("n ~ C(dow) + t", data=train[train["zone"] == zone],
                        family=sm.families.Poisson()).fit()
        fut = future.iloc[idx]
        design = np.column_stack([
            np.ones(len(fut)),
            *[(fut["dow"] == d).to_numpy(float) for d in range(1, 7)],
            fut["t"].to_numpy(float),
        ])
        # Incertitude des coefficients + bruit de Poisson
        betas = rng.multivariate_normal(model.params.to_numpy(),
                                        model.cov_params().to_numpy(), N_SIM)
        sims[:, idx] = rng.poisson(np.exp(betas @ design.T))
    return sims


METHODES = {
    "Naïf saisonnier (S-1)": sim_naive,
    "Moyenne 4 semaines": sim_mean4,
    "Régression de Poisson": sim_poisson,
}


def weekly_by_zone(future, sims):
    """Somme les simulations journalières en totaux hebdomadaires par zone."""
    zones = sorted(future["zone"].unique())
    return {z: sims[:, (future["zone"] == z).to_numpy()].sum(axis=1) for z in zones}


# ---------------------------------------------------------------- backtest
def backtest(counts):
    rng = np.random.default_rng(SEED)
    last_day = counts["date"].max()
    rows = []
    for k in range(N_BACKTEST_WEEKS, 0, -1):
        cut = last_day - pd.Timedelta(days=7 * k)
        train = counts[counts["date"] <= cut]
        test = counts[(counts["date"] > cut) & (counts["date"] <= cut + pd.Timedelta(days=7))]
        test = test.reset_index(drop=True)
        for name, sim in METHODES.items():
            sims = sim(train, test, rng)
            pred = sims.mean(axis=0)
            week_sims = weekly_by_zone(test, sims)
            for zone, ws in week_sims.items():
                mask = (test["zone"] == zone).to_numpy()
                real = test.loc[mask, "n"].sum()
                lo, hi = np.percentile(ws, [10, 90])
                rows.append({
                    "methode": name,
                    "semaine_testee": (cut + pd.Timedelta(days=1)).date(),
                    "zone": zone,
                    "reel": real,
                    "prevu": round(ws.mean(), 1),
                    "erreur_hebdo_pct": 100 * abs(real - ws.mean()) / real,
                    "mae_journaliere": np.mean(np.abs(test.loc[mask, "n"] - pred[mask])),
                    "dans_ic80": lo <= real <= hi,
                })
    return pd.DataFrame(rows)


def summarize(bt):
    s = bt.groupby("methode").agg(
        erreur_hebdo_pct=("erreur_hebdo_pct", "mean"),
        mae_journaliere=("mae_journaliere", "mean"),
        couverture_ic80=("dans_ic80", "mean"),
    )
    s["couverture_ic80"] *= 100
    return s.loc[list(METHODES)].round(2)


# ---------------------------------------------------------------- prévision finale
def forecast_next_week(counts, method_name):
    rng = np.random.default_rng(SEED + 1)
    last_day = counts["date"].max()
    days = pd.date_range(last_day + pd.Timedelta(days=1), periods=7, freq="D")
    zones = sorted(counts["zone"].unique())
    future = pd.DataFrame([(d, z) for z in zones for d in days], columns=["date", "zone"])
    future["dow"] = future["date"].dt.dayofweek
    future["t"] = (future["date"] - counts["date"].min()).dt.days

    sims = METHODES[method_name](counts, future, rng)

    daily = future[["date", "zone"]].copy()
    daily["jour"] = daily["date"].dt.dayofweek.map(dict(enumerate(JOURS)))
    daily["prevision"] = sims.mean(axis=0).round(1)
    daily["ic80_bas"] = np.percentile(sims, 10, axis=0).astype(int)
    daily["ic80_haut"] = np.percentile(sims, 90, axis=0).astype(int)
    daily["date"] = daily["date"].dt.date
    daily = daily[["date", "jour", "zone", "prevision", "ic80_bas", "ic80_haut"]]

    week = weekly_by_zone(future, sims)
    week["TOTAL"] = sims.sum(axis=1)  # total simulé, pas une somme de bornes
    recent = counts[counts["date"] > last_day - pd.Timedelta(days=28)]
    weekly = pd.DataFrame([{
        "zone": z,
        "prevision_semaine": int(round(ws.mean())),
        "ic80_bas": int(np.percentile(ws, 10)),
        "ic80_haut": int(np.percentile(ws, 90)),
        "ic95_bas": int(np.percentile(ws, 2.5)),
        "ic95_haut": int(np.percentile(ws, 97.5)),
        "semaine_precedente": int(counts[(counts["date"] > last_day - pd.Timedelta(days=7))
                                         & ((counts["zone"] == z) | (z == "TOTAL"))]["n"].sum()),
    } for z, ws in week.items()])
    return daily, weekly


def hourly_split(weekly):
    """Répartit la prévision hebdo par créneau de 6 h selon le profil historique."""
    df = pd.read_csv(DATA)
    df["creneau"] = pd.cut(df["heure"].str[:2].astype(int), [0, 6, 12, 18, 24],
                           right=False, labels=CRENEAUX)
    share = pd.crosstab(df["zone"], df["creneau"], normalize="index")
    w = weekly.set_index("zone").loc[share.index, "prevision_semaine"]
    return (share.mul(w, axis=0) / 7).round(1)  # missions par jour et par créneau


# ---------------------------------------------------------------- graphiques
NAVY, ORANGE, GREY = "#1f3a63", "#e07a1f", "#9aa5b1"


def plot_forecast(counts, daily, weekly, method_name, path):
    zones = sorted(counts["zone"].unique())
    start_view = counts["date"].max() - pd.Timedelta(days=55)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, zone in zip(axes.flat, zones):
        h = counts[counts["zone"] == zone].set_index("date")["n"]
        ma = h.rolling(7).mean()
        h, ma = h[h.index >= start_view], ma[ma.index >= start_view]
        f = daily[daily["zone"] == zone].copy()
        f["date"] = pd.to_datetime(f["date"])
        ax.plot(h.index, h.values, color=GREY, lw=1, marker=".", ms=3,
                label="Missions réelles (jour)")
        ax.plot(ma.index, ma.values, color=NAVY, lw=2, label="Moyenne 7 derniers jours")
        ax.fill_between(f["date"], f["ic80_bas"], f["ic80_haut"], color=ORANGE,
                        alpha=0.25, label="Intervalle 80 %")
        ax.plot(f["date"], f["prevision"], color=ORANGE, lw=2, marker="o", ms=4,
                label="Prévision")
        ax.axvline(h.index.max() + pd.Timedelta(hours=12), color="grey", ls="--", lw=0.8)
        w = weekly.set_index("zone").loc[zone]
        ax.set_title(f"{zone} : {w['prevision_semaine']} missions prévues "
                     f"(80 % : {w['ic80_bas']} à {w['ic80_haut']})", fontsize=11)
        ax.set_ylabel("Missions / jour")
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=9, frameon=False)
    tot = weekly.set_index("zone").loc["TOTAL"]
    fig.suptitle(f"Prévision de la semaine du 30/11 au 06/12/2026 : {tot['prevision_semaine']} "
                 f"missions au total ({method_name.lower()})", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_backtest(summary, best, path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.4))
    colors = [NAVY if m == best else GREY for m in summary.index]
    for ax, col, title, unit in [
        (axes[0], "erreur_hebdo_pct", "Erreur moyenne sur le total hebdo par zone", "%"),
        (axes[1], "mae_journaliere", "Erreur absolue moyenne par jour et par zone", "missions"),
    ]:
        ax.barh(summary.index, summary[col], color=colors)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel(unit)
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.3)
        for p in ax.patches:
            ax.text(p.get_width(), p.get_y() + p.get_height() / 2,
                    f" {p.get_width():.1f}", va="center", fontsize=9)
    fig.suptitle(f"Backtest glissant sur les {N_BACKTEST_WEEKS} dernières semaines "
                 "(plus bas = meilleur)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_positioning(split, path):
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    im = ax.imshow(split.to_numpy(), cmap="Oranges", aspect="auto")
    ax.set_xticks(range(len(split.columns)), split.columns)
    ax.set_yticks(range(len(split.index)), split.index)
    vmax = split.to_numpy().max()
    for i in range(split.shape[0]):
        for j in range(split.shape[1]):
            v = split.iat[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center",
                    color="white" if v > vmax * 0.6 else "black")
    ax.set_title("Missions prévues par jour, par zone et par créneau", fontweight="bold")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    counts = load_daily_counts()

    bt = backtest(counts)
    bt.round(2).to_csv(OUT / "backtest_detail.csv", index=False)
    summary = summarize(bt)
    summary.to_csv(OUT / "backtest_resume.csv")
    best = summary["erreur_hebdo_pct"].idxmin()
    print(f"Backtest ({N_BACKTEST_WEEKS} semaines x 4 zones):\n{summary}\n")
    print(f"Méthode retenue : {best}\n")

    daily, weekly = forecast_next_week(counts, best)
    daily.to_csv(OUT / "prevision_journaliere.csv", index=False)
    weekly.to_csv(OUT / "prevision_semaine_par_zone.csv", index=False)
    print("Prévision de la semaine suivante:\n", weekly.to_string(index=False), "\n")

    split = hourly_split(weekly)
    split.to_csv(OUT / "prevision_par_creneau.csv")
    print("Par créneau (missions / jour):\n", split, "\n")

    plot_forecast(counts, daily, weekly, best, OUT / "prevision_par_zone.png")
    plot_backtest(summary, best, OUT / "backtest.png")
    plot_positioning(split, OUT / "positionnement_creneaux.png")
    print("Graphiques enregistrés dans", OUT)


if __name__ == "__main__":
    main()

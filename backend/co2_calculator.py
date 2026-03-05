# ─────────────────────────────────────────────────────────────
#  Green-IT · Score CO₂ et recommandations
# ─────────────────────────────────────────────────────────────
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List
import config as cfg


@dataclass
class CO2Score:
    grade: str              # A, B, C, D, E ou F
    color: str              # couleur hex associée
    label: str              # libellé humain
    co2_g_per_h: float
    recommendations: List[str]

    def to_dict(self) -> dict:
        return asdict(self)


def compute(co2_g_per_h: float, cpu_pct: float, ram_pct: float,
            disk_mbs: float, net_mbs: float) -> CO2Score:
    """Calcule le grade CO₂ et génère des recommandations contextuelles."""

    # ── Grade ────────────────────────────────────────────────
    grade = "F"
    for g, (lo, hi) in cfg.CO2_SCORE_THRESHOLDS.items():
        if lo <= co2_g_per_h < hi:
            grade = g
            break

    # ── Recommandations dynamiques ───────────────────────────
    recs: List[str] = []

    if cpu_pct > 85:
        recs.append("🔴 CPU surchargé (>{:.0f}%) — optimiser les processus en arrière-plan".format(cpu_pct))
    elif cpu_pct > 65:
        recs.append("🟡 CPU élevé (>{:.0f}%) — envisager un profil basse consommation".format(cpu_pct))

    if ram_pct > 85:
        recs.append("🔴 RAM saturée (>{:.0f}%) — libérer la mémoire ou augmenter la RAM".format(ram_pct))
    elif ram_pct > 70:
        recs.append("🟡 RAM élevée (>{:.0f}%) — vérifier les fuites mémoire".format(ram_pct))

    if disk_mbs > 150:
        recs.append("🔴 I/O disque intense ({:.1f} Mo/s) — optimiser les accès disque".format(disk_mbs))
    elif disk_mbs > 80:
        recs.append("🟡 I/O disque modéré ({:.1f} Mo/s) — envisager un SSD ou du cache".format(disk_mbs))

    if net_mbs > 50:
        recs.append("🔴 Trafic réseau important ({:.1f} Mo/s) — activer la compression".format(net_mbs))
    elif net_mbs > 20:
        recs.append("🟡 Réseau actif ({:.1f} Mo/s) — vérifier les requêtes inutiles".format(net_mbs))

    if grade in ("A", "B") and not recs:
        recs.append("✅ Excellente efficacité énergétique — continuez ainsi !")
        recs.append("💡 Pensez à planifier les tâches lourdes en heures creuses (nuit)")

    if grade in ("C", "D"):
        recs.append("💡 Activez les modes d'économie d'énergie du système d'exploitation")
        recs.append("💡 Arrêtez les services non utilisés pour réduire la charge de base")

    if grade in ("E", "F"):
        recs.append("🚨 Réduisez immédiatement la charge — empreinte carbone critique !")
        recs.append("💡 Utilisez de préférence du matériel plus récent et plus efficace")
        recs.append("💡 Envisagez le passage à une énergie renouvelable (hébergement vert)")

    return CO2Score(
        grade          = grade,
        color          = cfg.CO2_SCORE_COLORS[grade],
        label          = cfg.CO2_SCORE_LABELS[grade],
        co2_g_per_h    = round(co2_g_per_h, 3),
        recommendations = recs,
    )

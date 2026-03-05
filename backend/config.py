# ─────────────────────────────────────────────────────────────
#  Green-IT · Configuration globale
# ─────────────────────────────────────────────────────────────

# ---------- Facteur d'émission CO₂ (France) ------------------
# Source : RTE / ADEME 2023
CARBON_INTENSITY_G_KWH = 52.0          # gCO₂eq / kWh (France mix électrique)

# ---------- Modèle d'estimation puissance server --------------
CPU_TDP_WATTS        = 65.0            # Watt — TDP typique d'un CPU de PC (adapte selon ton CPU)
RAM_WATTS_PER_GB     = 0.375           # Watt par Go de RAM installée
DISK_IDLE_WATTS      = 6.0             # Watt — disque dur en veille
BASE_MOBO_WATTS      = 20.0            # Carte mère + alimentation statique
PUE                  = 1.4             # Power Usage Effectiveness (PC domestique ≈ 1.4)

# ---------- Seuils d'alerte ----------------------------------
ALERT_THRESHOLDS = {
    "cpu_pct":       {"warning": 70,  "critical": 90},
    "ram_pct":       {"warning": 75,  "critical": 90},
    "co2_g_per_h":   {"warning": 150, "critical": 300},
    "power_watts":   {"warning": 120, "critical": 200},
    "disk_mb_per_s": {"warning": 100, "critical": 200},
    "net_mb_per_s":  {"warning": 50,  "critical": 100},
}

# ---------- Score CO₂ (g/h) ----------------------------------
CO2_SCORE_THRESHOLDS = {
    "A": (0,   80),
    "B": (80,  150),
    "C": (150, 250),
    "D": (250, 400),
    "E": (400, 600),
    "F": (600, float("inf")),
}

CO2_SCORE_COLORS = {
    "A": "#22c55e",   # vert
    "B": "#84cc16",
    "C": "#eab308",   # jaune
    "D": "#f97316",   # orange
    "E": "#ef4444",   # rouge
    "F": "#7c3aed",   # violet critique
}

CO2_SCORE_LABELS = {
    "A": "Excellent — Très faible empreinte carbone",
    "B": "Bien — Consommation raisonnable",
    "C": "Moyen — Des améliorations sont possibles",
    "D": "Mauvais — Réduction nécessaire",
    "E": "Critique — Forte surconsommation",
    "F": "Alarmant — Empreinte carbone très élevée",
}

# ---------- Lighthouse audit ---------------------------------
LIGHTHOUSE_WEIGHT_FACTORS = {
    # Ces poids permettent d'estimer la part CO₂ d'une page web
    "performance": 0.40,
    "best_practices": 0.20,
    "accessibility": 0.10,
    "seo": 0.15,
    "pwa": 0.15,
}

# Octets → CO₂ : ~0.5g CO₂ / Mo transféré (source: Website Carbon)
CO2_G_PER_MB_TRANSFERRED = 0.5

# ---------- WebSocket config ----------------------------------
WS_PUSH_INTERVAL_SECONDS = 2           # fréquence de push aux clients
HISTORY_MAX_POINTS       = 60          # points gardés en mémoire (60 × 2s = 2 min)

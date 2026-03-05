# ─────────────────────────────────────────────────────────────
#  Green-IT · Moteur d'alertes
# ─────────────────────────────────────────────────────────────
from __future__ import annotations

import time
from dataclasses import dataclass, asdict, field
from typing import List
import config as cfg
from metrics_collector import SystemMetrics
from energy_estimator import EnergySnapshot


@dataclass
class Alert:
    id: str
    level: str           # "info" | "warning" | "critical"
    metric: str          # nom de la métrique concernée
    value: float
    threshold: float
    message: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


def _mk_alert(level: str, metric: str, value: float,
               threshold: float, msg: str) -> Alert:
    return Alert(
        id        = f"{metric}_{int(time.time()*1000)}",
        level     = level,
        metric    = metric,
        value     = round(value, 2),
        threshold = threshold,
        message   = msg,
        timestamp = time.time(),
    )


def generate_alerts(metrics: SystemMetrics, energy: EnergySnapshot) -> List[Alert]:
    """Retourne la liste des alertes actives pour ce snapshot."""
    alerts: List[Alert] = []
    t = cfg.ALERT_THRESHOLDS

    # ── CPU ──────────────────────────────────────────────────
    if metrics.cpu_pct >= t["cpu_pct"]["critical"]:
        alerts.append(_mk_alert("critical", "cpu_pct", metrics.cpu_pct,
            t["cpu_pct"]["critical"],
            f"🚨 CPU critique : {metrics.cpu_pct:.0f}% — risque de surchauffe et forte consommation"))
    elif metrics.cpu_pct >= t["cpu_pct"]["warning"]:
        alerts.append(_mk_alert("warning", "cpu_pct", metrics.cpu_pct,
            t["cpu_pct"]["warning"],
            f"⚠️ CPU élevé : {metrics.cpu_pct:.0f}% — surveiller les processus actifs"))

    # ── RAM ──────────────────────────────────────────────────
    if metrics.ram_pct >= t["ram_pct"]["critical"]:
        alerts.append(_mk_alert("critical", "ram_pct", metrics.ram_pct,
            t["ram_pct"]["critical"],
            f"🚨 RAM saturée : {metrics.ram_pct:.0f}% — risque de swap et lenteurs"))
    elif metrics.ram_pct >= t["ram_pct"]["warning"]:
        alerts.append(_mk_alert("warning", "ram_pct", metrics.ram_pct,
            t["ram_pct"]["warning"],
            f"⚠️ RAM élevée : {metrics.ram_pct:.0f}%"))

    # ── CO₂ ──────────────────────────────────────────────────
    if energy.co2_g_per_h >= t["co2_g_per_h"]["critical"]:
        alerts.append(_mk_alert("critical", "co2_g_per_h", energy.co2_g_per_h,
            t["co2_g_per_h"]["critical"],
            f"🚨 CO₂ critique : {energy.co2_g_per_h:.1f} g/h — empreinte carbone alarmante !"))
    elif energy.co2_g_per_h >= t["co2_g_per_h"]["warning"]:
        alerts.append(_mk_alert("warning", "co2_g_per_h", energy.co2_g_per_h,
            t["co2_g_per_h"]["warning"],
            f"⚠️ CO₂ élevé : {energy.co2_g_per_h:.1f} g/h"))

    # ── Puissance ──────────────────────────────────────────
    if energy.power_pue_w >= t["power_watts"]["critical"]:
        alerts.append(_mk_alert("critical", "power_watts", energy.power_pue_w,
            t["power_watts"]["critical"],
            f"🚨 Puissance critique : {energy.power_pue_w:.0f} W"))
    elif energy.power_pue_w >= t["power_watts"]["warning"]:
        alerts.append(_mk_alert("warning", "power_watts", energy.power_pue_w,
            t["power_watts"]["warning"],
            f"⚠️ Puissance élevée : {energy.power_pue_w:.0f} W"))

    # ── Disque ───────────────────────────────────────────────
    total_disk = metrics.disk_read_mbs + metrics.disk_write_mbs
    if total_disk >= t["disk_mb_per_s"]["critical"]:
        alerts.append(_mk_alert("critical", "disk_mb_per_s", total_disk,
            t["disk_mb_per_s"]["critical"],
            f"🚨 I/O disque critique : {total_disk:.1f} Mo/s"))
    elif total_disk >= t["disk_mb_per_s"]["warning"]:
        alerts.append(_mk_alert("warning", "disk_mb_per_s", total_disk,
            t["disk_mb_per_s"]["warning"],
            f"⚠️ I/O disque élevé : {total_disk:.1f} Mo/s"))

    # ── Réseau ───────────────────────────────────────────────
    total_net = metrics.net_sent_mbs + metrics.net_recv_mbs
    if total_net >= t["net_mb_per_s"]["critical"]:
        alerts.append(_mk_alert("critical", "net_mb_per_s", total_net,
            t["net_mb_per_s"]["critical"],
            f"🚨 Réseau critique : {total_net:.1f} Mo/s"))
    elif total_net >= t["net_mb_per_s"]["warning"]:
        alerts.append(_mk_alert("warning", "net_mb_per_s", total_net,
            t["net_mb_per_s"]["warning"],
            f"⚠️ Réseau actif : {total_net:.1f} Mo/s"))

    return alerts

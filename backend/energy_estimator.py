# ─────────────────────────────────────────────────────────────
#  Green-IT · Estimation consommation électrique
# ─────────────────────────────────────────────────────────────
from __future__ import annotations

from dataclasses import dataclass, asdict
from metrics_collector import SystemMetrics
import config as cfg


@dataclass
class EnergySnapshot:
    power_cpu_w: float      # Watts consommés par le CPU
    power_ram_w: float      # Watts consommés par la RAM
    power_disk_w: float     # Watts estimés pour les I/O disque
    power_net_w: float      # Watts estimés pour le réseau
    power_base_w: float     # Consommation de base (carte mère, etc.)
    power_total_w: float    # Total avant PUE
    power_pue_w: float      # Total avec PUE appliqué
    co2_g_per_h: float      # Émissions CO₂ en g/h

    # cumulatifs depuis démarrage (mis à jour en externe)
    energy_kwh_total: float = 0.0
    co2_g_total: float      = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


# Accumulateur interne
_kwh_accumulated: float = 0.0
_co2_accumulated: float = 0.0


def estimate(metrics: SystemMetrics, elapsed_s: float = 2.0) -> EnergySnapshot:
    """
    Convertit les métriques système en consommation électrique et CO₂.

    Modèle :
      P_cpu  = TDP × (cpu% / 100)
      P_ram  = ram_total_gb × 0.375 W/Go
      P_disk = activité I/O normalisée × 10 W max
      P_net  = activité réseau normalisée × 5 W max
      P_base = BASE_MOBO_WATTS
      P_tot  = (P_cpu + P_ram + P_disk + P_net + P_base) × PUE
      CO₂/h  = P_tot(kW) × carbon_intensity
    """
    global _kwh_accumulated, _co2_accumulated

    p_cpu  = cfg.CPU_TDP_WATTS * (metrics.cpu_pct / 100.0)
    p_ram  = metrics.ram_total_gb * cfg.RAM_WATTS_PER_GB
    p_disk = min((metrics.disk_read_mbs + metrics.disk_write_mbs) / 200.0, 1.0) * 10.0
    p_net  = min((metrics.net_sent_mbs + metrics.net_recv_mbs) / 100.0, 1.0) * 5.0
    p_base = cfg.BASE_MOBO_WATTS

    p_total   = p_cpu + p_ram + p_disk + p_net + p_base
    p_with_pue = p_total * cfg.PUE

    # CO₂ en g/h
    co2_per_h = (p_with_pue / 1000.0) * cfg.CARBON_INTENSITY_G_KWH

    # Accumulation énergétique (kWh = W × h)
    kwh_this_tick = (p_with_pue / 1000.0) * (elapsed_s / 3600.0)
    co2_this_tick = co2_per_h * (elapsed_s / 3600.0)

    _kwh_accumulated += kwh_this_tick
    _co2_accumulated += co2_this_tick

    return EnergySnapshot(
        power_cpu_w    = round(p_cpu, 2),
        power_ram_w    = round(p_ram, 2),
        power_disk_w   = round(p_disk, 2),
        power_net_w    = round(p_net, 2),
        power_base_w   = round(p_base, 2),
        power_total_w  = round(p_total, 2),
        power_pue_w    = round(p_with_pue, 2),
        co2_g_per_h    = round(co2_per_h, 3),
        energy_kwh_total = round(_kwh_accumulated, 6),
        co2_g_total      = round(_co2_accumulated, 4),
    )


def reset_accumulators():
    global _kwh_accumulated, _co2_accumulated
    _kwh_accumulated = 0.0
    _co2_accumulated = 0.0

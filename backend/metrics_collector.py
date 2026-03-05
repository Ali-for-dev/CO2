# ─────────────────────────────────────────────────────────────
#  Green-IT · Collecte des métriques système (psutil)
# ─────────────────────────────────────────────────────────────
from __future__ import annotations

import time
import psutil
from dataclasses import dataclass, asdict
from typing import Optional

# Snapshots précédents pour calculer les deltas I/O et réseau
_prev_disk:  Optional[psutil._common.sdiskio]   = None
_prev_net:   Optional[psutil._common.snetio]    = None
_prev_time:  float = 0.0


@dataclass
class SystemMetrics:
    timestamp: float          # epoch secondes

    # CPU
    cpu_pct: float            # % utilisation globale
    cpu_freq_mhz: float       # fréquence actuelle en MHz
    cpu_cores: int            # nombre de cœurs logiques

    # RAM
    ram_total_gb: float
    ram_used_gb: float
    ram_pct: float

    # Disk I/O (Mo/s depuis dernier appel)
    disk_read_mbs: float
    disk_write_mbs: float

    # Réseau (Mo/s depuis dernier appel)
    net_sent_mbs: float
    net_recv_mbs: float

    def to_dict(self) -> dict:
        return asdict(self)


def collect() -> SystemMetrics:
    """Collecte un snapshot des métriques système."""
    global _prev_disk, _prev_net, _prev_time

    now = time.time()
    delta = max(now - _prev_time, 0.001) if _prev_time else 1.0

    # ── CPU ──────────────────────────────────────────────────
    cpu_pct  = psutil.cpu_percent(interval=None)
    freq     = psutil.cpu_freq()
    cpu_freq = freq.current if freq else 0.0
    cpu_cores = psutil.cpu_count(logical=True) or 1

    # ── RAM ──────────────────────────────────────────────────
    vm = psutil.virtual_memory()
    ram_total = vm.total  / (1024 ** 3)
    ram_used  = vm.used   / (1024 ** 3)
    ram_pct   = vm.percent

    # ── Disk I/O ─────────────────────────────────────────────
    cur_disk = psutil.disk_io_counters()
    if cur_disk and _prev_disk:
        read_bytes  = max(cur_disk.read_bytes  - _prev_disk.read_bytes,  0)
        write_bytes = max(cur_disk.write_bytes - _prev_disk.write_bytes, 0)
        disk_read_mbs  = (read_bytes  / delta) / (1024 ** 2)
        disk_write_mbs = (write_bytes / delta) / (1024 ** 2)
    else:
        disk_read_mbs = disk_write_mbs = 0.0
    _prev_disk = cur_disk

    # ── Réseau ───────────────────────────────────────────────
    cur_net = psutil.net_io_counters()
    if cur_net and _prev_net:
        sent_bytes = max(cur_net.bytes_sent - _prev_net.bytes_sent, 0)
        recv_bytes = max(cur_net.bytes_recv - _prev_net.bytes_recv, 0)
        net_sent_mbs = (sent_bytes / delta) / (1024 ** 2)
        net_recv_mbs = (recv_bytes / delta) / (1024 ** 2)
    else:
        net_sent_mbs = net_recv_mbs = 0.0
    _prev_net  = cur_net
    _prev_time = now

    return SystemMetrics(
        timestamp      = now,
        cpu_pct        = round(cpu_pct, 2),
        cpu_freq_mhz   = round(cpu_freq, 1),
        cpu_cores      = cpu_cores,
        ram_total_gb   = round(ram_total, 2),
        ram_used_gb    = round(ram_used, 2),
        ram_pct        = round(ram_pct, 2),
        disk_read_mbs  = round(disk_read_mbs, 3),
        disk_write_mbs = round(disk_write_mbs, 3),
        net_sent_mbs   = round(net_sent_mbs, 4),
        net_recv_mbs   = round(net_recv_mbs, 4),
    )


# ── Warm-up : premier appel pour initialiser les deltas ───────
def warm_up():
    """À appeler une fois au démarrage pour éviter delta=0."""
    psutil.cpu_percent(interval=None)  # prime
    collect()
    time.sleep(0.5)
    collect()

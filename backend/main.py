# ─────────────────────────────────────────────────────────────
#  Green-IT · Serveur principal FastAPI
# ─────────────────────────────────────────────────────────────
from __future__ import annotations

import asyncio
import json
import sys
import time
import pathlib
from typing import List, Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import config as cfg
import metrics_collector as mc
import energy_estimator as ee
import co2_calculator as co2c
import alert_engine as ae

# ── Paths ─────────────────────────────────────────────────────
FRONTEND_DIR = pathlib.Path(__file__).parent.parent / "frontend"

# ── App ───────────────────────────────────────────────────────
app = FastAPI(
    title="Green-IT Dashboard API",
    description="Monitoring CO₂ & Énergie serveur — France 🇫🇷",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── WebSocket manager ─────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active.remove(ws)

    async def broadcast(self, data: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.remove(ws)


manager = ConnectionManager()


# ── Collecte + calcul ─────────────────────────────────────────
def _full_snapshot() -> Dict[str, Any]:
    metrics = mc.collect()
    energy  = ee.estimate(metrics, elapsed_s=cfg.WS_PUSH_INTERVAL_SECONDS)
    score   = co2c.compute(
        energy.co2_g_per_h,
        metrics.cpu_pct,
        metrics.ram_pct,
        metrics.disk_read_mbs + metrics.disk_write_mbs,
        metrics.net_sent_mbs + metrics.net_recv_mbs,
    )
    alerts  = ae.generate_alerts(metrics, energy)
    return {
        "metrics": metrics.to_dict(),
        "energy":  energy.to_dict(),
        "score":   score.to_dict(),
        "alerts":  [a.to_dict() for a in alerts],
    }


# ── Startup ───────────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    mc.warm_up()
    asyncio.create_task(_push_loop())


async def _push_loop():
    """Pousse les métriques aux clients WebSocket toutes les N secondes."""
    while True:
        await asyncio.sleep(cfg.WS_PUSH_INTERVAL_SECONDS)
        if manager.active:
            data = _full_snapshot()
            await manager.broadcast(data)


# ─────────────────────────────────────────────────────────────
#  REST Endpoints
# ─────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index), media_type="text/html")
    return {"message": "Green-IT API — visiter /docs pour la documentation"}


@app.get("/style.css")
async def serve_css():
    f = FRONTEND_DIR / "style.css"
    return FileResponse(str(f), media_type="text/css")


@app.get("/app.js")
async def serve_js():
    f = FRONTEND_DIR / "app.js"
    return FileResponse(str(f), media_type="application/javascript")


@app.get("/api/metrics", summary="Snapshot métriques système")
async def get_metrics():
    snapshot = _full_snapshot()
    return JSONResponse(content=snapshot)


@app.get("/api/score", summary="Score CO₂ courant")
async def get_score():
    snapshot = _full_snapshot()
    return JSONResponse(content=snapshot["score"])


# ─────────────────────────────────────────────────────────────
#  Audit Lighthouse (URL)
# ─────────────────────────────────────────────────────────────

@app.get("/api/lighthouse", summary="Audit Lighthouse d'une URL")
async def audit_lighthouse(url: str):
    """
    Runs Google Lighthouse on the given URL using the CLI
    and returns a summary with green metrics.
    Requires: npm install -g lighthouse
    """
    # Sur Windows, npm installe les CLIs avec l'extension .cmd
    lh_cmd = "lighthouse.cmd" if sys.platform == "win32" else "lighthouse"
    try:
        proc = await asyncio.create_subprocess_exec(
            lh_cmd, url,
            "--output=json",
            "--output-path=stdout",
            "--chrome-flags=--headless --no-sandbox --disable-dev-shm-usage",
            "--quiet",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=120
        )

        if proc.returncode != 0:
            raise HTTPException(
                status_code=502,
                detail=f"Lighthouse error: {stderr.decode()[:500]}"
            )

        report = json.loads(stdout.decode())
        return _parse_lighthouse_report(report, url)

    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Lighthouse timeout (>120s)")
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Lighthouse CLI non trouvé. Installez-le: npm install -g lighthouse"
        )


def _parse_lighthouse_report(report: dict, url: str) -> dict:
    """Extrait les métriques clés du rapport Lighthouse + estime CO₂."""
    cats = report.get("categories", {})

    scores = {
        "performance":     round((cats.get("performance",    {}).get("score", 0) or 0) * 100, 1),
        "accessibility":   round((cats.get("accessibility",  {}).get("score", 0) or 0) * 100, 1),
        "best_practices":  round((cats.get("best-practices", {}).get("score", 0) or 0) * 100, 1),
        "seo":             round((cats.get("seo",            {}).get("score", 0) or 0) * 100, 1),
        "pwa":             round((cats.get("pwa",            {}).get("score", 0) or 0) * 100, 1),
    }

    # Métriques de performance
    audits = report.get("audits", {})
    total_bytes = audits.get("total-byte-weight", {}).get("numericValue", 0) or 0
    total_mb    = total_bytes / (1024 * 1024)
    fcp_ms      = audits.get("first-contentful-paint", {}).get("numericValue", 0) or 0
    lcp_ms      = audits.get("largest-contentful-paint", {}).get("numericValue", 0) or 0
    cls         = audits.get("cumulative-layout-shift", {}).get("numericValue", 0) or 0
    tti_ms      = audits.get("interactive", {}).get("numericValue", 0) or 0

    # Estimation CO₂ par visite
    co2_per_visit_g = total_mb * cfg.CO2_G_PER_MB_TRANSFERRED
    co2_100k_g      = co2_per_visit_g * 100_000

    # Score énergétique global de la page
    perf_score = scores["performance"]
    if perf_score >= 90:
        page_grade, page_color = "A", "#22c55e"
        page_label = "Page très légère et écoénergétique ✅"
    elif perf_score >= 75:
        page_grade, page_color = "B", "#84cc16"
        page_label = "Bonne performance — quelques optimisations possibles"
    elif perf_score >= 60:
        page_grade, page_color = "C", "#eab308"
        page_label = "Performance moyenne — des améliorations sont nécessaires"
    elif perf_score >= 40:
        page_grade, page_color = "D", "#f97316"
        page_label = "Page lourde — empreinte carbone élevée"
    else:
        page_grade, page_color = "E", "#ef4444"
        page_label = "🚨 Page très lourde — impact CO₂ important"

    # Recommandations
    recs = []
    if scores["performance"] < 80:
        recs.append("Optimiser les images (compression WebP, lazy loading)")
    if total_mb > 2:
        recs.append(f"Réduire le poids total de la page ({total_mb:.1f} Mo → viser < 1 Mo)")
    if fcp_ms > 3000:
        recs.append(f"Améliorer le FCP ({fcp_ms/1000:.1f}s) — précharger les ressources critiques")
    if audits.get("uses-optimized-images", {}).get("score", 1) == 0:
        recs.append("Compresser davantage les images")
    if audits.get("render-blocking-resources", {}).get("score", 1) == 0:
        recs.append("Éliminer les ressources bloquant le rendu (JS/CSS critiques)")
    if audits.get("unused-javascript", {}).get("score", 1) == 0:
        recs.append("Supprimer le JavaScript inutilisé (tree-shaking)")
    if audits.get("uses-text-compression", {}).get("score", 1) == 0:
        recs.append("Activer la compression Gzip / Brotli sur le serveur")
    if not recs:
        recs.append("✅ Excellente page — très faible empreinte carbone !")

    return {
        "url":              url,
        "grade":            page_grade,
        "color":            page_color,
        "label":            page_label,
        "scores":           scores,
        "performance_metrics": {
            "fcp_ms":  round(fcp_ms),
            "lcp_ms":  round(lcp_ms),
            "cls":     round(cls, 3),
            "tti_ms":  round(tti_ms),
        },
        "weight": {
            "total_mb":         round(total_mb, 2),
            "co2_per_visit_g":  round(co2_per_visit_g, 4),
            "co2_100k_visits_g": round(co2_100k_g, 1),
        },
        "recommendations": recs,
    }


# ─────────────────────────────────────────────────────────────
#  WebSocket
# ─────────────────────────────────────────────────────────────

@app.websocket("/ws/metrics")
async def websocket_metrics(ws: WebSocket):
    await manager.connect(ws)
    try:
        # Envoyer un premier snapshot immédiatement
        await ws.send_json(_full_snapshot())
        while True:
            # Garder la connexion vivante
            await asyncio.sleep(30)
            await ws.send_json({"ping": True})
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)

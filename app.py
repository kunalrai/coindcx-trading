import logging
import logging.handlers
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse

from scheduler import lifespan

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.handlers.RotatingFileHandler(
            "app.log", maxBytes=5 * 1024 * 1024, backupCount=2, encoding="utf-8"
        ),
        logging.StreamHandler(),
    ],
)

# ── Route logger (log/routes.log, 5 MB auto-rotate) ───────────────────────────
_log_dir = Path("log")
_log_dir.mkdir(exist_ok=True)

_route_log = logging.getLogger("routes")
_route_log.propagate = False
_route_log.setLevel(logging.INFO)
_rh = logging.handlers.RotatingFileHandler(
    _log_dir / "routes.log", maxBytes=5 * 1024 * 1024, backupCount=1, encoding="utf-8"
)
_rh.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
_route_log.addHandler(_rh)

from api.auth import router as auth_router
from api.instruments import router as instruments_router
from api.pnl import router as pnl_router
from api.portfolio import router as portfolio_router
from api.positions import router as positions_router
from api.settings import router as settings_router
from api.transactions import router as transactions_router
from api.limit_orders import router as limit_orders_router
from api.trading import router as trading_router
from api.ws import router as ws_router
from api.ws_market import router as ws_market_router
from api.alerts import router as alerts_router
from api.routes.scheduler import router as scheduler_router

app = FastAPI(lifespan=lifespan)
templates = Jinja2Templates(directory="templates")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    _route_log.info(
        '%s %s %s %.1fms — "%s"',
        request.method,
        request.url.path,
        response.status_code,
        ms,
        request.headers.get("user-agent", ""),
    )
    return response


app.include_router(auth_router)
app.include_router(instruments_router)
app.include_router(pnl_router)
app.include_router(portfolio_router)
app.include_router(positions_router)
app.include_router(settings_router)
app.include_router(transactions_router)
app.include_router(limit_orders_router)
app.include_router(trading_router)
app.include_router(ws_router)
app.include_router(ws_market_router)
app.include_router(alerts_router)
app.include_router(scheduler_router)


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(request, "index.html")

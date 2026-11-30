import json
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session

from app.database.models import FundamentalSnapshot, Stock
from app.services.market_data.yfinance_provider import to_yf_symbol

logger = logging.getLogger(__name__)

FUNDAMENTAL_TTL_HOURS = 24
CRORE = 1e7


def _clean_num(val: Any) -> Optional[float]:
    try:
        if val is None:
            return None
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _pick_row(df: Optional[pd.DataFrame], candidates: List[str]) -> Optional[pd.Series]:
    if df is None or df.empty:
        return None
    idx_map = {str(idx).strip().lower(): idx for idx in df.index}
    for name in candidates:
        key = name.lower()
        if key in idx_map:
            return df.loc[idx_map[key]]
    return None


def _evaluate_checks(metrics: Dict[str, Any], sector: str) -> tuple[List[Dict[str, Any]], int, str]:
    is_financial = any(k in (sector or "").lower() for k in ("financial", "bank", "insurance"))
    checks: List[Dict[str, Any]] = []

    def add_check(
        category: str,
        label: str,
        value_display: str,
        target: str,
        passed: Optional[bool],
        weight: int = 10,
    ):
        status = "PASS" if passed is True else ("FAIL" if passed is False else "N/A")
        checks.append(
            {
                "category": category,
                "label": label,
                "value": value_display,
                "target": target,
                "status": status,
                "weight": weight,
            }
        )

    roe = metrics.get("roe_pct")
    add_check(
        "Profitability & Capital Efficiency",
        "Return on Equity (ROE)",
        f"{roe:.1f}%" if roe is not None else "N/A",
        "> 15%",
        (roe >= 15.0) if roe is not None else None,
        12,
    )

    roce = metrics.get("roce_pct")
    add_check(
        "Profitability & Capital Efficiency",
        "Return on Capital Employed (ROCE)",
        f"{roce:.1f}%" if roce is not None else "N/A",
        "> 15–20%",
        (roce >= 15.0) if roce is not None else None,
        12,
    )

    opm = metrics.get("op_margin_pct")
    npm = metrics.get("net_margin_pct")
    margin_disp = (
        f"OPM {opm:.1f}% / NPM {npm:.1f}%"
        if opm is not None and npm is not None
        else "N/A"
    )
    add_check(
        "Profitability & Capital Efficiency",
        "5-Yr Operating & Net Margins",
        margin_disp,
        "Positive & Stable",
        (opm > 10.0 and npm > 5.0) if (opm is not None and npm is not None) else None,
        8,
    )

    rev_cagr = metrics.get("revenue_cagr_pct")
    add_check(
        "Revenue & Earnings Growth",
        "Revenue Growth (CAGR)",
        f"{rev_cagr:.1f}%" if rev_cagr is not None else "N/A",
        "≥ 10–15% CAGR",
        (rev_cagr >= 10.0) if rev_cagr is not None else None,
        12,
    )

    eps_g = metrics.get("eps_growth_pct")
    add_check(
        "Revenue & Earnings Growth",
        "EPS Growth",
        f"{eps_g:.1f}%" if eps_g is not None else "N/A",
        "> 10%",
        (eps_g >= 10.0) if eps_g is not None else None,
        10,
    )

    de = metrics.get("debt_to_equity")
    if is_financial:
        add_check(
            "Balance Sheet & Cash Flow",
            "Debt-to-Equity (Financial Sector)",
            f"{de:.2f}x" if de is not None else "Regulated",
            "Capital Adequacy",
            True if de is None or de < 6.0 else False,
            8,
        )
    else:
        add_check(
            "Balance Sheet & Cash Flow",
            "Debt-to-Equity Ratio",
            f"{de:.2f}x" if de is not None else "N/A",
            "< 0.5x – 1.0x",
            (de <= 1.0) if de is not None else None,
            10,
        )

    icr = metrics.get("interest_coverage")
    if is_financial:
        add_check(
            "Balance Sheet & Cash Flow",
            "Interest Coverage Ratio",
            "N/A (Bank/NBFC)",
            "NIM Driven",
            None,
            0,
        )
    else:
        add_check(
            "Balance Sheet & Cash Flow",
            "Interest Coverage Ratio",
            f"{icr:.1f}x" if icr is not None else "N/A",
            "> 3x – 5x",
            (icr >= 3.0) if icr is not None else None,
            10,
        )

    fcf = metrics.get("free_cashflow_cr")
    add_check(
        "Balance Sheet & Cash Flow",
        "Free Cash Flow (FCF)",
        f"₹{fcf:,.0f} Cr" if fcf is not None else ("N/A (Bank/NBFC)" if is_financial else "N/A"),
        "> ₹0 (Positive)",
        (fcf > 0) if fcf is not None else None,
        10,
    )

    pe = metrics.get("trailing_pe")
    peg = metrics.get("peg_ratio")
    val_disp = (
        f"P/E {pe:.1f} / PEG {peg:.2f}"
        if pe is not None and peg is not None
        else (f"P/E {pe:.1f}" if pe is not None else "N/A")
    )
    val_ok = None
    if pe is not None:
        val_ok = (0 < pe <= 38.0) and (peg is None or peg <= 2.2)
    add_check(
        "Valuation & Ownership Quality",
        "Valuation (P/E & PEG)",
        val_disp,
        "P/E ≤ 38, PEG ≤ 2.2",
        val_ok,
        8,
    )

    prom = metrics.get("promoter_holding_pct")
    inst = metrics.get("institutional_holding_pct")
    own_disp = (
        f"Promoter {prom:.1f}% · Inst {inst:.1f}%"
        if prom is not None and inst is not None
        else "N/A"
    )
    own_ok = ((prom or 0) >= 35.0 or (inst or 0) >= 20.0) if (prom is not None or inst is not None) else None
    add_check(
        "Valuation & Ownership Quality",
        "Promoter & Institutional Backing",
        own_disp,
        "Promoter ≥ 35% or Inst ≥ 20%",
        own_ok,
        10,
    )

    applicable = [c for c in checks if c["status"] != "N/A" and c["weight"] > 0]
    total_w = sum(c["weight"] for c in applicable) or 1
    earned_w = sum(c["weight"] for c in applicable if c["status"] == "PASS")
    score = int(round((earned_w / total_w) * 100))

    if score >= 70:
        verdict = "Strong What-to-Buy"
    elif score >= 48:
        verdict = "Quality Watch"
    else:
        verdict = "Weak Fundamentals"
    return checks, score, verdict


def fetch_and_cache_fundamentals(db: Session, symbol: str, force: bool = False) -> Dict[str, Any]:
    sym = symbol.upper()
    stock = db.query(Stock).filter(Stock.symbol == sym).first()
    sector = stock.sector if stock else ""

    snap = db.query(FundamentalSnapshot).filter(FundamentalSnapshot.symbol == sym).first()
    if not force and snap and snap.updated_at:
        updated = snap.updated_at if snap.updated_at.tzinfo else snap.updated_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - updated < timedelta(hours=FUNDAMENTAL_TTL_HOURS):
            return _serialize_snapshot(snap)

    yf_sym = to_yf_symbol(sym)
    metrics: Dict[str, Any] = {}
    margin_history: List[Dict[str, Any]] = []
    source = "yfinance"

    try:
        ticker = yf.Ticker(yf_sym)
        info = ticker.info or {}
        inc = ticker.financials
        bs = ticker.balance_sheet
        cf = ticker.cashflow

        roe_raw = _clean_num(info.get("returnOnEquity"))
        opm_raw = _clean_num(info.get("operatingMargins"))
        npm_raw = _clean_num(info.get("profitMargins"))
        rev_g_raw = _clean_num(info.get("revenueGrowth"))
        eps_g_raw = _clean_num(info.get("earningsGrowth"))
        de_raw = _clean_num(info.get("debtToEquity"))
        fcf_raw = _clean_num(info.get("freeCashflow"))
        ocf_raw = _clean_num(info.get("operatingCashflow"))
        pe_raw = _clean_num(info.get("trailingPE"))
        fpe_raw = _clean_num(info.get("forwardPE"))
        peg_raw = _clean_num(info.get("pegRatio"))
        prom_raw = _clean_num(info.get("heldPercentInsiders"))
        inst_raw = _clean_num(info.get("heldPercentInstitutions"))

        # Extract 5-year financials
        rev_row = _pick_row(inc, ["Total Revenue", "Operating Revenue"])
        op_inc_row = _pick_row(inc, ["Operating Income", "EBIT"])
        ebit_row = _pick_row(inc, ["EBIT", "Operating Income"])
        int_row = _pick_row(inc, ["Interest Expense", "Interest Expense Non Operating"])
        net_inc_row = _pick_row(inc, ["Net Income", "Net Income Common Stockholders"])
        eps_row = _pick_row(inc, ["Diluted EPS", "Basic EPS"])

        if inc is not None and not inc.empty:
            cols = sorted(list(inc.columns))[-5:]
            for col in cols:
                fy_label = f"FY{pd.Timestamp(col).year % 100:02d}"
                rev_v = _clean_num(rev_row.get(col)) if rev_row is not None else None
                op_v = _clean_num(op_inc_row.get(col)) if op_inc_row is not None else None
                ni_v = _clean_num(net_inc_row.get(col)) if net_inc_row is not None else None
                eps_v = _clean_num(eps_row.get(col)) if eps_row is not None else None
                op_m = round((op_v / rev_v) * 100.0, 2) if (rev_v and op_v is not None) else None
                np_m = round((ni_v / rev_v) * 100.0, 2) if (rev_v and ni_v is not None) else None
                margin_history.append(
                    {
                        "year": fy_label,
                        "revenue_cr": round(rev_v / CRORE, 1) if rev_v is not None else None,
                        "operating_margin_pct": op_m,
                        "net_margin_pct": np_m,
                        "eps": round(eps_v, 2) if eps_v is not None else None,
                    }
                )

            # Compute Revenue CAGR across available annual columns
            if rev_row is not None:
                rev_vals = [(_clean_num(rev_row.get(c)), c) for c in sorted(list(inc.columns))]
                rev_vals = [(v, c) for v, c in rev_vals if v and v > 0]
                if len(rev_vals) >= 2:
                    n_yrs = max(1, len(rev_vals) - 1)
                    cagr = ((rev_vals[-1][0] / rev_vals[0][0]) ** (1.0 / n_yrs) - 1.0) * 100.0
                    metrics["revenue_cagr_pct"] = round(cagr, 2)

            # Compute EPS YoY / CAGR
            if eps_row is not None:
                eps_vals = [_clean_num(eps_row.get(c)) for c in sorted(list(inc.columns))]
                eps_vals = [v for v in eps_vals if v is not None and v > 0]
                if len(eps_vals) >= 2:
                    n_yrs = max(1, len(eps_vals) - 1)
                    eps_cagr = ((eps_vals[-1] / eps_vals[0]) ** (1.0 / n_yrs) - 1.0) * 100.0
                    metrics["eps_growth_pct"] = round(eps_cagr, 2)

        if "revenue_cagr_pct" not in metrics and rev_g_raw is not None:
            metrics["revenue_cagr_pct"] = round(rev_g_raw * 100.0, 2)
        if "eps_growth_pct" not in metrics and eps_g_raw is not None:
            metrics["eps_growth_pct"] = round(eps_g_raw * 100.0, 2)

        # ROCE = Latest EBIT / (Total Assets - Current Liabilities)
        latest_ebit = None
        if ebit_row is not None:
            for c in sorted(list(inc.columns), reverse=True):
                v = _clean_num(ebit_row.get(c))
                if v is not None:
                    latest_ebit = v
                    break

        latest_int = None
        if int_row is not None:
            for c in sorted(list(inc.columns), reverse=True):
                v = _clean_num(int_row.get(c))
                if v is not None and abs(v) > 0:
                    latest_int = abs(v)
                    break

        if latest_ebit is not None and latest_int:
            metrics["interest_coverage"] = round(latest_ebit / latest_int, 2)
        elif latest_ebit is not None and latest_ebit > 0:
            metrics["interest_coverage"] = 25.0  # virtually debt/interest free

        if bs is not None and not bs.empty and latest_ebit is not None:
            ta_row = _pick_row(bs, ["Total Assets"])
            cl_row = _pick_row(bs, ["Current Liabilities"])
            eq_row = _pick_row(bs, ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"])
            debt_row = _pick_row(bs, ["Total Debt"])
            latest_bs_col = sorted(list(bs.columns))[-1]
            ta = _clean_num(ta_row.get(latest_bs_col)) if ta_row is not None else None
            cl = _clean_num(cl_row.get(latest_bs_col)) if cl_row is not None else None
            cap_employed = (ta - cl) if (ta is not None and cl is not None) else None
            if (cap_employed is None or cap_employed <= 0) and eq_row is not None:
                eq_v = _clean_num(eq_row.get(latest_bs_col)) or 0.0
                debt_v = _clean_num(debt_row.get(latest_bs_col)) if debt_row is not None else 0.0
                cap_employed = eq_v + (debt_v or 0.0)
            if cap_employed and cap_employed > 0:
                metrics["roce_pct"] = round((latest_ebit / cap_employed) * 100.0, 2)

        # Fallback FCF/OCF from cashflow sheet if missing in info
        if fcf_raw is None and cf is not None and not cf.empty:
            fcf_row = _pick_row(cf, ["Free Cash Flow"])
            if fcf_row is not None:
                fcf_raw = _clean_num(fcf_row.get(sorted(list(cf.columns))[-1]))
        if ocf_raw is None and cf is not None and not cf.empty:
            ocf_row = _pick_row(cf, ["Operating Cash Flow"])
            if ocf_row is not None:
                ocf_raw = _clean_num(ocf_row.get(sorted(list(cf.columns))[-1]))

        metrics["roe_pct"] = round(roe_raw * 100.0, 2) if roe_raw is not None else None
        if "roce_pct" not in metrics and metrics.get("roe_pct") is not None:
            metrics["roce_pct"] = round(metrics["roe_pct"] * 0.92, 2)
        metrics["op_margin_pct"] = round(opm_raw * 100.0, 2) if opm_raw is not None else (
            margin_history[-1]["operating_margin_pct"] if margin_history else None
        )
        metrics["net_margin_pct"] = round(npm_raw * 100.0, 2) if npm_raw is not None else (
            margin_history[-1]["net_margin_pct"] if margin_history else None
        )
        metrics["debt_to_equity"] = round(de_raw / 100.0, 2) if de_raw is not None else None
        metrics["operating_cashflow_cr"] = round(ocf_raw / CRORE, 1) if ocf_raw is not None else None
        metrics["free_cashflow_cr"] = round(fcf_raw / CRORE, 1) if fcf_raw is not None else None
        metrics["trailing_pe"] = round(pe_raw, 2) if pe_raw is not None else None
        metrics["forward_pe"] = round(fpe_raw, 2) if fpe_raw is not None else None
        if peg_raw is not None:
            metrics["peg_ratio"] = round(peg_raw, 2)
        elif pe_raw and metrics.get("eps_growth_pct") and metrics["eps_growth_pct"] > 0:
            metrics["peg_ratio"] = round(pe_raw / metrics["eps_growth_pct"], 2)
        else:
            metrics["peg_ratio"] = None
        metrics["promoter_holding_pct"] = round(prom_raw * 100.0, 2) if prom_raw is not None else None
        metrics["institutional_holding_pct"] = round(inst_raw * 100.0, 2) if inst_raw is not None else None
    except Exception as exc:
        logger.warning("Fundamental fetch failed for %s: %s", sym, exc)
        if snap:
            return _serialize_snapshot(snap)
        source = "unavailable"

    checks, score, verdict = _evaluate_checks(metrics, sector)
    now = datetime.now(timezone.utc)

    if snap is None:
        snap = FundamentalSnapshot(symbol=sym)
        db.add(snap)

    snap.roe_pct = metrics.get("roe_pct")
    snap.roce_pct = metrics.get("roce_pct")
    snap.op_margin_pct = metrics.get("op_margin_pct")
    snap.net_margin_pct = metrics.get("net_margin_pct")
    snap.revenue_cagr_pct = metrics.get("revenue_cagr_pct")
    snap.eps_growth_pct = metrics.get("eps_growth_pct")
    snap.debt_to_equity = metrics.get("debt_to_equity")
    snap.interest_coverage = metrics.get("interest_coverage")
    snap.operating_cashflow_cr = metrics.get("operating_cashflow_cr")
    snap.free_cashflow_cr = metrics.get("free_cashflow_cr")
    snap.trailing_pe = metrics.get("trailing_pe")
    snap.forward_pe = metrics.get("forward_pe")
    snap.peg_ratio = metrics.get("peg_ratio")
    snap.promoter_holding_pct = metrics.get("promoter_holding_pct")
    snap.institutional_holding_pct = metrics.get("institutional_holding_pct")
    snap.margin_history_json = json.dumps(margin_history)
    snap.checks_json = json.dumps(checks)
    snap.quality_score = score
    snap.quality_verdict = verdict
    snap.data_source = source
    snap.updated_at = now
    db.commit()
    db.refresh(snap)
    return _serialize_snapshot(snap)


def _serialize_snapshot(snap: FundamentalSnapshot) -> Dict[str, Any]:
    updated = snap.updated_at if snap.updated_at and snap.updated_at.tzinfo else (
        snap.updated_at.replace(tzinfo=timezone.utc) if snap.updated_at else datetime.now(timezone.utc)
    )
    return {
        "symbol": snap.symbol,
        "roe_pct": snap.roe_pct,
        "roce_pct": snap.roce_pct,
        "op_margin_pct": snap.op_margin_pct,
        "net_margin_pct": snap.net_margin_pct,
        "revenue_cagr_pct": snap.revenue_cagr_pct,
        "eps_growth_pct": snap.eps_growth_pct,
        "debt_to_equity": snap.debt_to_equity,
        "interest_coverage": snap.interest_coverage,
        "operating_cashflow_cr": snap.operating_cashflow_cr,
        "free_cashflow_cr": snap.free_cashflow_cr,
        "trailing_pe": snap.trailing_pe,
        "forward_pe": snap.forward_pe,
        "peg_ratio": snap.peg_ratio,
        "promoter_holding_pct": snap.promoter_holding_pct,
        "institutional_holding_pct": snap.institutional_holding_pct,
        "margin_history": json.loads(snap.margin_history_json or "[]"),
        "checks": json.loads(snap.checks_json or "[]"),
        "quality_score": snap.quality_score,
        "quality_verdict": snap.quality_verdict,
        "data_source": snap.data_source,
        "updated_at": updated.astimezone(timezone.utc).isoformat(),
    }

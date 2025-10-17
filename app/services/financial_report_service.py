import re
from decimal import Decimal, getcontext

import pandas as pd
from sqlalchemy import text

getcontext().prec = 28


def _load_formulas_from_db(engine):
    query = text(
        "SELECT code, description, formula, display_order, is_percent FROM financial_formulas ORDER BY display_order"
    )
    df = pd.read_sql(query, engine)
    return {
        row["code"]: {
            "description": row["description"],
            "formula": row["formula"],
            "order": row["display_order"],
            "is_percent": bool(row["is_percent"]),
        }
        for _, row in df.iterrows()
    }


def _build_safe_in_clause(base_query, params, list_param_name, list_values):
    if not list_values:
        return base_query + " AND 1=0", params
    placeholders = ", ".join(
        [f":{list_param_name}_{i}" for i in range(len(list_values))]
    )
    query = f"{base_query} AND {list_param_name} IN ({placeholders})"
    params.update(
        {f"{list_param_name}_{i}": value for i, value in enumerate(list_values)}
    )
    return query, params


def _get_values(engine, cd_cvm, periods, codes):
    if not codes or not periods:
        return pd.DataFrame(columns=["CD_BENCH", "VL_CONTA"])
    query, params = _build_safe_in_clause(
        "SELECT CD_BENCH, SUM(VL_CONTA) as VL_CONTA FROM demonstrativos WHERE CD_CVM = :cd_cvm",
        {"cd_cvm": cd_cvm},
        "PERIODO",
        periods,
    )
    query, params = _build_safe_in_clause(query, params, "CD_BENCH", codes)
    query += " GROUP BY CD_BENCH"
    return pd.read_sql(text(query), engine, params=params)


def _evaluate_formula(formula, values):
    def get_val(code):
        return Decimal(values.get(code, 0) or 0)

    # Substitui ltm(xxx) por seu valor
    formula = re.sub(
        r"ltm\((.*?)\)", lambda m: str(get_val(f"ltm({m.group(1)})")), formula
    )
    # Substitui outros códigos
    formula = re.sub(
        r"([a-zA-Z0-9_]+)",
        lambda m: str(get_val(m.group(1))) if m.group(1) in values else m.group(1),
        formula,
    )

    try:
        # Permite apenas operadores seguros
        safe_formula = "".join(re.findall(r"[\d\.\+\-\*\/\(\)\s_eE]+", formula))
        return float(eval(safe_formula, {"__builtins__": None}, {}))
    except (SyntaxError, TypeError, ZeroDivisionError, NameError):
        return None


def generate_financial_report(engine, cd_cvm, ano, periodo):
    accounts = _load_formulas_from_db(engine)
    if not accounts:
        raise ValueError("Fórmulas não encontradas no banco.")

    all_codes = {
        c
        for details in accounts.values()
        for c in re.findall(r"[a-zA-Z0-9_]+", details["formula"])
    }
    ltm_codes = {
        c
        for details in accounts.values()
        for c in re.findall(r"ltm\((.*?)\)", details["formula"])
    }

    df_base = _get_values(engine, cd_cvm, [periodo], list(all_codes))

    ltm_periods = []
    if ltm_codes and "_" in periodo:
        try:
            year, q_str = periodo.split("_")
            year, q = int(year), int(q_str[0])
            ltm_periods = [
                f"{year - (i // 4)}_{((q - 1 - i) % 4) + 1}T" for i in range(4)
            ]
        except (ValueError, IndexError):
            ltm_periods = [periodo]  # Fallback
    elif ltm_codes:
        ltm_periods = [periodo]

    df_ltm = _get_values(engine, cd_cvm, ltm_periods, list(ltm_codes))

    values = {row["CD_BENCH"]: row["VL_CONTA"] for _, row in df_base.iterrows()}
    values.update(
        {f"ltm({row['CD_BENCH']})": row["VL_CONTA"] for _, row in df_ltm.iterrows()}
    )

    report = []
    for code, details in sorted(accounts.items(), key=lambda item: item[1]["order"]):
        val = (
            _evaluate_formula(details["formula"], values)
            if details["formula"] != code
            else values.get(code)
        )
        values[code] = val
        if details["is_percent"] and val is not None:
            val *= 100
        report.append(
            {
                "code": code,
                "description": details["description"],
                "value": val,
                "is_percent": details["is_percent"],
            }
        )
    return report

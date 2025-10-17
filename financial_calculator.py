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
    formulas_dict = {}
    for _, row in df.iterrows():
        formulas_dict[row["code"]] = {
            "description": row["description"],
            "formula": row["formula"],
            "order": row["display_order"],
            "is_percent": bool(row["is_percent"]),
        }
    return formulas_dict


def _build_safe_in_clause(base_query, params, list_param_name, list_values):
    if not list_values:
        return base_query + " AND 1=0", params

    placeholders = ", ".join(
        [f":{list_param_name}_{i}" for i in range(len(list_values))]
    )
    query_with_in = f"{base_query} AND {list_param_name} IN ({placeholders})"
    params.update(
        {f"{list_param_name}_{i}": value for i, value in enumerate(list_values)}
    )
    return query_with_in, params


def _get_base_values(engine, cd_cvm, period, codes):
    if not codes:
        return pd.DataFrame(columns=["CD_BENCH", "VL_CONTA"])

    base_query = "SELECT CD_BENCH, SUM(VL_CONTA) as VL_CONTA FROM demonstrativos WHERE CD_CVM = :cd_cvm AND PERIODO = :period"
    final_query_str, params = _build_safe_in_clause(
        base_query, {"cd_cvm": cd_cvm, "period": period}, "CD_BENCH", codes
    )
    final_query_str += " GROUP BY CD_BENCH"
    return pd.read_sql(text(final_query_str), engine, params=params)


def _get_ltm_values(engine, cd_cvm, end_period, codes):
    if not codes:
        return pd.DataFrame(columns=["CD_BENCH", "VL_CONTA"])

    try:
        year, quarter_str = end_period.split("_")
        year = int(year)
        quarter = int(quarter_str[0])
    except (ValueError, IndexError):
        return _get_base_values(engine, cd_cvm, end_period, codes)

    relevant_periods = [
        f"{year - (i // 4)}_{((quarter - 1 - i) % 4) + 1}T" for i in range(4)
    ]

    base_query = "SELECT CD_BENCH, SUM(VL_CONTA) as VL_CONTA FROM demonstrativos WHERE CD_CVM = :cd_cvm"
    params = {"cd_cvm": cd_cvm}
    query_with_periods, params = _build_safe_in_clause(
        base_query, params, "PERIODO", relevant_periods
    )
    final_query_str, params = _build_safe_in_clause(
        query_with_periods, params, "CD_BENCH", codes
    )
    final_query_str += " GROUP BY CD_BENCH"
    return pd.read_sql(text(final_query_str), engine, params=params)


def _evaluate_formula(formula, values_dict):
    # Substitui os códigos por seus valores, tratando valores nulos como 0
    for code in re.findall(r"[a-zA-Z0-9_]+", formula):
        if code in values_dict:
            value = values_dict[code]
            formula = re.sub(
                r"\b" + code + r"\b",
                str(Decimal(value if value is not None else 0)),
                formula,
            )

    try:
        # Avalia a expressão matemática
        result = eval(formula, {"__builtins__": None}, {})
        return float(result)
    except (SyntaxError, TypeError, ZeroDivisionError, NameError):
        return None


def generate_financial_report(engine, cd_cvm, ano, periodo):
    financial_accounts = _load_formulas_from_db(engine)
    if not financial_accounts:
        raise ValueError("Não foi possível carregar as fórmulas do banco de dados.")

    # Extrai todos os códigos necessários das fórmulas
    all_codes_in_formulas = set()
    for details in financial_accounts.values():
        found_codes = re.findall(r"[a-zA-Z0-9_]+", details["formula"])
        all_codes_in_formulas.update(found_codes)

    # Separa códigos que são 'base' (fórmula é o próprio código)
    base_codes = {
        c
        for c in all_codes_in_formulas
        if c in financial_accounts and financial_accounts[c]["formula"] == c
    }

    # Determina quais códigos precisam de LTM (sem o wrapper ltm())
    ltm_codes = set()
    for details in financial_accounts.values():
        if "ltm(" in details["formula"]:
            found_ltm = re.findall(r"ltm\((.*?)\)", details["formula"])
            ltm_codes.update(found_ltm)

    df_base = _get_base_values(
        engine, cd_cvm, periodo, list(base_codes | ltm_codes)
    )  # Busca LTM codes no período atual também
    df_ltm = _get_ltm_values(engine, cd_cvm, periodo, list(ltm_codes))

    calculated_values = {
        row["CD_BENCH"]: row["VL_CONTA"] for _, row in df_base.iterrows()
    }
    calculated_values.update(
        {f"ltm({row['CD_BENCH']})": row["VL_CONTA"] for _, row in df_ltm.iterrows()}
    )

    sorted_accounts = sorted(
        financial_accounts.items(), key=lambda item: item[1]["order"]
    )

    report = []
    for code, details in sorted_accounts:
        if details["formula"] == code:
            value = calculated_values.get(code)
        else:
            # Para fórmulas LTM, precisamos de um dicionário com os valores ltm()
            formula_values = calculated_values.copy()
            for ltm_code in ltm_codes:
                if f"ltm({ltm_code})" in calculated_values:
                    formula_values[ltm_code] = calculated_values[f"ltm({ltm_code})"]

            # Limpa o 'ltm()' para a avaliação
            clean_formula = details["formula"].replace("ltm(", "").replace(")", "")
            value = _evaluate_formula(clean_formula, formula_values)

        calculated_values[code] = value

        if (
            details.get("is_percent")
            and value is not None
            and not isinstance(value, str)
        ):
            value *= 100

        report.append(
            {
                "code": code,
                "description": details["description"],
                "value": value,
                "is_percent": details.get("is_percent", False),
            }
        )

    return report

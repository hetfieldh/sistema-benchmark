from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import requests
from sqlalchemy import text

ANOS = [2023, 2024, 2025]
TIPO_PERIODO = ["ITR", "DFP"]
TIPO_DEMONSTRATIVO = "con"
DEMONSTRATIVOS = ["BPA", "BPP", "DMPL", "DRA", "DVA", "DFC_MD", "DFC_MI", "DRE"]
EMPRESAS_CVM = [
    "008672",
    "020982",
    "022357",
    "014460",
    "016101",
    "020524",
    "020770",
    "021350",
    "025100",
    "017329",
    "018660",
    "021237",
    "021490",
    "015253",
    "026620",
]
COLUNAS_PADRAO = [
    "CNPJ_CIA",
    "DENOM_CIA",
    "CD_CVM",
    "CD_CONTA",
    "DS_CONTA",
    "GRUPO_DFP",
    "DT_REFER",
    "DT_INI_EXERC",
    "DT_FIM_EXERC",
    "VL_CONTA",
    "MOEDA",
    "ESCALA_MOEDA",
    "ORDEM_EXERC",
    "ST_CONTA_FIXA",
    "VERSAO",
    "COLUNA_DF",
    "TIPO_DEMONSTRATIVO",
    "TIPO_PER",
    "PERIODO",
    "ANO",
    "FONTE",
    "CD_BENCH",
    "DS_BENCH",
]


def _baixar_zip(ano, tipo_periodo):
    url = f"http://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{tipo_periodo}/DADOS/{tipo_periodo.lower()}_cia_aberta_{ano}.zip"
    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with ZipFile(BytesIO(response.content)) as zf:
            datasets = {}
            for d in DEMONSTRATIVOS:
                nome_arquivo = f"{tipo_periodo.lower()}_cia_aberta_{d}_{TIPO_DEMONSTRATIVO}_{ano}.csv"
                if nome_arquivo in zf.namelist():
                    df = pd.read_csv(
                        zf.open(nome_arquivo), sep=";", encoding="ISO-8859-1", dtype=str
                    )
                    if not df.empty:
                        (
                            df["TIPO_PER"],
                            df["TIPO_DEMONSTRATIVO"],
                            df["ANO"],
                            df["FONTE"],
                        ) = (tipo_periodo, d, ano, "CVM")
                        datasets[d] = df
            return datasets
    except requests.exceptions.RequestException:
        return {}


def _aplicar_filtros(df, nome_demonstrativo, tipo_periodo, ano):
    if df.empty:
        return pd.DataFrame()
    for col in ["DT_REFER", "DT_INI_EXERC", "DT_FIM_EXERC"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    df = df[df["CD_CVM"].isin(EMPRESAS_CVM)].copy()

    if tipo_periodo == "DFP":
        mask = (df["DT_FIM_EXERC"].dt.month == 12) & (df["DT_FIM_EXERC"].dt.day == 31)
        out = df[mask].copy()
        if not out.empty:
            out["PERIODO"] = out["DT_FIM_EXERC"].dt.year.astype(str)
        return out

    if tipo_periodo == "ITR":
        df_f = df[df["DT_FIM_EXERC"].dt.year == ano].copy()
        if nome_demonstrativo in ["DRE", "DRA"]:
            mask = (
                (
                    (df_f["DT_INI_EXERC"].dt.month == 1)
                    & (df_f["DT_FIM_EXERC"].dt.month == 3)
                )
                | (
                    (df_f["DT_INI_EXERC"].dt.month == 4)
                    & (df_f["DT_FIM_EXERC"].dt.month == 6)
                )
                | (
                    (df_f["DT_INI_EXERC"].dt.month == 7)
                    & (df_f["DT_FIM_EXERC"].dt.month == 9)
                )
            )
        else:
            mask = (
                df_f["DT_FIM_EXERC"]
                .dt.strftime("%m-%d")
                .isin(["03-31", "06-30", "09-30"])
            )
        out = df_f[mask].copy()
        if not out.empty:
            out["PERIODO"] = (
                out["DT_FIM_EXERC"].dt.year.astype(str)
                + "_"
                + out["DT_FIM_EXERC"].dt.month.map({3: "1T", 6: "2T", 9: "3T"})
            )
        return out
    return pd.DataFrame()


def _gerar_dataset_cvm():
    lista_df = []
    fluxo = ["DRE", "DRA", "DFC_MD", "DFC_MI", "DVA", "DMPL"]
    for ano in ANOS:
        ds_dfp = _baixar_zip(ano, "DFP")
        ds_itr = _baixar_zip(ano, "ITR")
        for nome in DEMONSTRATIVOS:
            dfp_f = _aplicar_filtros(ds_dfp.get(nome, pd.DataFrame()), nome, "DFP", ano)
            if not dfp_f.empty:
                lista_df.append(dfp_f.copy())

            itr_f = _aplicar_filtros(ds_itr.get(nome, pd.DataFrame()), nome, "ITR", ano)
            if not itr_f.empty:
                lista_df.append(itr_f.copy())

            if nome in fluxo and not dfp_f.empty and not itr_f.empty:
                itr_soma = itr_f[itr_f["PERIODO"].str.contains("T")].copy()
                if not itr_soma.empty:
                    itr_soma["VL_CONTA"] = pd.to_numeric(
                        itr_soma["VL_CONTA"], errors="coerce"
                    )
                    soma = (
                        itr_soma.groupby(
                            ["CNPJ_CIA", "CD_CVM", "CD_CONTA", "DS_CONTA"]
                        )["VL_CONTA"]
                        .sum()
                        .reset_index()
                        .rename(columns={"VL_CONTA": "VL_SOMA"})
                    )
                    df_4t = pd.merge(
                        dfp_f,
                        soma,
                        on=["CNPJ_CIA", "CD_CVM", "CD_CONTA", "DS_CONTA"],
                        how="left",
                    )
                    df_4t["VL_CONTA"] = pd.to_numeric(
                        df_4t["VL_CONTA"], errors="coerce"
                    ) - df_4t["VL_SOMA"].fillna(0)
                    df_4t["PERIODO"], df_4t["TIPO_PER"] = f"{ano}_4T", "ITR"
                    lista_df.append(df_4t)
            elif nome not in fluxo and not dfp_f.empty:
                dfp_4t = dfp_f.copy()
                dfp_4t["PERIODO"], dfp_4t["TIPO_PER"] = f"{ano}_4T", "ITR"
                lista_df.append(dfp_4t)

    return pd.concat(lista_df, ignore_index=True) if lista_df else pd.DataFrame()


def processar_arquivos(terral_csv_file, contas_xlsx_file):
    df_cvm = _gerar_dataset_cvm()
    df_terral = pd.read_csv(terral_csv_file, dtype=str)
    for col in df_terral.columns:
        if col.startswith("VL_"):
            df_terral[col] = pd.to_numeric(df_terral[col], errors="coerce")
    df_terral["FONTE"] = "Terral"
    df_contas = pd.read_excel(contas_xlsx_file, dtype=str).dropna(subset=["CD_BENCH"])

    map_cvm = df_contas.drop_duplicates(subset=["CD_CVM", "DS_CVM"]).set_index(
        ["CD_CVM", "DS_CVM"]
    )[["CD_BENCH", "DS_BENCH"]]
    chaves_cvm = list(zip(df_cvm["CD_CONTA"], df_cvm["DS_CONTA"]))
    df_cvm["CD_BENCH"] = pd.Series(chaves_cvm).map(map_cvm["CD_BENCH"]).values
    df_cvm["DS_BENCH"] = pd.Series(chaves_cvm).map(map_cvm["DS_BENCH"]).values

    map_terral = df_contas.drop_duplicates(subset=["CD_TERRAL", "DS_TERRAL"]).set_index(
        ["CD_TERRAL", "DS_TERRAL"]
    )[["CD_BENCH", "DS_BENCH"]]
    chaves_terral = list(zip(df_terral["CD_CONTA"], df_terral["DS_CONTA"]))
    df_terral["CD_BENCH"] = pd.Series(chaves_terral).map(map_terral["CD_BENCH"]).values
    df_terral["DS_BENCH"] = pd.Series(chaves_terral).map(map_terral["DS_BENCH"]).values

    df_total = pd.concat([df_cvm, df_terral], ignore_index=True)
    for col in COLUNAS_PADRAO:
        if col not in df_total.columns:
            df_total[col] = None
    return df_total[COLUNAS_PADRAO]


def substituir_dados(df: pd.DataFrame, table_name: str, engine):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text(f"TRUNCATE TABLE {table_name}"))
            df.to_sql(
                table_name,
                con=connection,
                if_exists="append",
                index=False,
                chunksize=1000,
            )
            transaction.commit()
        except Exception as e:
            transaction.rollback()
            raise e

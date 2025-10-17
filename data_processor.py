from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import requests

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


def baixar_zip(ano, tipo_periodo, tipo_demonstrativo, demonstrativos):
    url = f"http://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{tipo_periodo}/DADOS/{tipo_periodo.lower()}_cia_aberta_{ano}.zip"
    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with ZipFile(BytesIO(response.content)) as zf:
            datasets = {}
            for demonstrativo in demonstrativos:
                nome_arquivo = f"{tipo_periodo.lower()}_cia_aberta_{demonstrativo}_{tipo_demonstrativo}_{ano}.csv"
                if nome_arquivo in zf.namelist():
                    df = pd.read_csv(
                        zf.open(nome_arquivo), sep=";", encoding="ISO-8859-1", dtype=str
                    )
                    if not df.empty:
                        df["TIPO_PER"] = tipo_periodo
                        df["TIPO_DEMONSTRATIVO"] = demonstrativo
                        df["ANO"] = ano
                        df["FONTE"] = "CVM"
                        datasets[demonstrativo] = df
            return datasets
    except requests.exceptions.RequestException:
        return {}


def aplicar_filtros(df, nome_demonstrativo, tipo_periodo, ano):
    if df.empty:
        return df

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
        df_filtrado = df[df["DT_FIM_EXERC"].dt.year == ano].copy()
        if nome_demonstrativo in ["DMPL", "DVA", "BPA", "BPP", "DFC_MD", "DFC_MI"]:
            mask = (
                df_filtrado["DT_FIM_EXERC"]
                .dt.strftime("%m-%d")
                .isin(["03-31", "06-30", "09-30"])
            )
            out = df_filtrado[mask].copy()
        elif nome_demonstrativo in ["DRE", "DRA"]:
            mask = (
                (
                    (df_filtrado["DT_INI_EXERC"].dt.month == 1)
                    & (df_filtrado["DT_FIM_EXERC"].dt.month == 3)
                )
                | (
                    (df_filtrado["DT_INI_EXERC"].dt.month == 4)
                    & (df_filtrado["DT_FIM_EXERC"].dt.month == 6)
                )
                | (
                    (df_filtrado["DT_INI_EXERC"].dt.month == 7)
                    & (df_filtrado["DT_FIM_EXERC"].dt.month == 9)
                )
            )
            out = df_filtrado[mask].copy()
        else:
            return pd.DataFrame()

        if not out.empty:
            out["PERIODO"] = (
                out["DT_FIM_EXERC"].dt.year.astype(str)
                + "_"
                + out["DT_FIM_EXERC"].dt.month.map({3: "1T", 6: "2T", 9: "3T"})
            )
        return out
    return pd.DataFrame()


def gerar_dataset_cvm():
    lista_df_final = []
    demonstrativos_fluxo = ["DRE", "DRA", "DFC_MD", "DFC_MI", "DVA", "DMPL"]

    for ano in ANOS:
        datasets_dfp = baixar_zip(ano, "DFP", TIPO_DEMONSTRATIVO, DEMONSTRATIVOS)
        datasets_itr = baixar_zip(ano, "ITR", TIPO_DEMONSTRATIVO, DEMONSTRATIVOS)

        for nome in DEMONSTRATIVOS:
            df_filtrado_dfp = pd.DataFrame()
            if nome in datasets_dfp:
                df_filtrado_dfp = aplicar_filtros(datasets_dfp[nome], nome, "DFP", ano)
                if not df_filtrado_dfp.empty:
                    lista_df_final.append(df_filtrado_dfp.copy())

            df_filtrado_itr = pd.DataFrame()
            if nome in datasets_itr:
                df_filtrado_itr = aplicar_filtros(datasets_itr[nome], nome, "ITR", ano)
                if not df_filtrado_itr.empty:
                    lista_df_final.append(df_filtrado_itr.copy())

            if (
                nome in demonstrativos_fluxo
                and not df_filtrado_dfp.empty
                and not df_filtrado_itr.empty
            ):
                df_itr_para_soma = df_filtrado_itr[
                    df_filtrado_itr["PERIODO"].str.contains("T")
                ].copy()
                if not df_itr_para_soma.empty:
                    df_itr_para_soma["VL_CONTA"] = pd.to_numeric(
                        df_itr_para_soma["VL_CONTA"], errors="coerce"
                    )
                    soma_trimestres = (
                        df_itr_para_soma.groupby(
                            ["CNPJ_CIA", "CD_CVM", "CD_CONTA", "DS_CONTA"]
                        )["VL_CONTA"]
                        .sum()
                        .reset_index()
                    )
                    soma_trimestres.rename(
                        columns={"VL_CONTA": "VL_CONTA_itr_soma"}, inplace=True
                    )

                    df_4t = pd.merge(
                        df_filtrado_dfp,
                        soma_trimestres,
                        on=["CNPJ_CIA", "CD_CVM", "CD_CONTA", "DS_CONTA"],
                        how="left",
                    )
                    df_4t["VL_CONTA"] = pd.to_numeric(
                        df_4t["VL_CONTA"], errors="coerce"
                    ) - df_4t["VL_CONTA_itr_soma"].fillna(0)
                    df_4t["PERIODO"] = f"{ano}_4T"
                    df_4t["TIPO_PER"] = "ITR"
                    lista_df_final.append(df_4t)

            elif nome not in demonstrativos_fluxo and not df_filtrado_dfp.empty:
                df_dfp_4t = df_filtrado_dfp.copy()
                df_dfp_4t["PERIODO"] = f"{ano}_4T"
                df_dfp_4t["TIPO_PER"] = "ITR"
                lista_df_final.append(df_dfp_4t)

    return (
        pd.concat(lista_df_final, ignore_index=True)
        if lista_df_final
        else pd.DataFrame()
    )


def processar_arquivos(terral_csv_file, contas_xlsx_file):
    df_cvm = gerar_dataset_cvm()

    df_terral = pd.read_csv(terral_csv_file, dtype=str)
    for col in df_terral.columns:
        if col.startswith("VL_"):
            df_terral[col] = pd.to_numeric(df_terral[col], errors="coerce")
    df_terral["FONTE"] = "Terral"

    df_contas = pd.read_excel(contas_xlsx_file, dtype=str).dropna(subset=["CD_BENCH"])

    df_cvm["CD_BENCH"], df_cvm["DS_BENCH"] = None, None
    df_terral["CD_BENCH"], df_terral["DS_BENCH"] = None, None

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

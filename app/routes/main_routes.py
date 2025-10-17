from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import text

from app import db_engine
from app.forms.forms import FilterForm, ReportForm, UploadForm
from app.services import data_processing_service, financial_report_service

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    form = UploadForm()
    return render_template("index.html", form=form)


@main_bp.route("/carregar_dados", methods=["POST"])
def carregar_dados():
    form = UploadForm()
    if form.validate_on_submit():
        try:
            df_total = data_processing_service.processar_arquivos(
                form.terral_csv.data, form.contas_xlsx.data
            )
            if df_total.empty:
                flash("Nenhum dado foi processado. Verifique os arquivos.", "warning")
            else:
                data_processing_service.substituir_dados(
                    df_total, "demonstrativos", db_engine
                )
                flash(
                    f"Dados carregados! {len(df_total)} registros processados.",
                    "success",
                )
        except Exception as e:
            flash(f"Ocorreu um erro: {e}", "error")
    else:
        flash(
            "Erro na validação do formulário. Ambos os arquivos são obrigatórios.",
            "error",
        )
    return redirect(url_for("main.index"))


@main_bp.route("/view_data", methods=["GET", "POST"])
def view_data():
    form = FilterForm(request.values)
    dados = []

    sort_by = request.values.get("sort_by", "CD_BENCH")
    order = request.values.get("order", "asc")

    if request.method == "POST" or any(request.args.values()):
        if sort_by not in [
            "CD_CVM",
            "DENOM_CIA",
            "PERIODO",
            "CD_BENCH",
            "DS_BENCH",
            "VL_CONTA",
        ]:
            sort_by = "CD_BENCH"
        if order not in ["asc", "desc"]:
            order = "asc"

        query = "SELECT CD_CVM, DENOM_CIA, PERIODO, CD_BENCH, DS_BENCH, VL_CONTA FROM demonstrativos WHERE 1=1"
        params = {}

        if form.denom_cia.data:
            query += " AND DENOM_CIA LIKE :denom_cia"
            params["denom_cia"] = f"%{form.denom_cia.data}%"
        if form.periodo.data:
            query += " AND PERIODO LIKE :periodo"
            params["periodo"] = f"%{form.periodo.data}%"
        if form.hide_empty.data:
            query += " AND CD_BENCH IS NOT NULL AND CD_BENCH != ''"

        query += f" ORDER BY {sort_by} {order.upper()} LIMIT 1000"

        with db_engine.connect() as connection:
            dados = connection.execute(text(query), params).fetchall()

    return render_template(
        "view_data.html",
        form=form,
        dados=dados,
        current_sort=sort_by,
        current_order=order,
    )


@main_bp.route("/relatorio", methods=["GET", "POST"])
def relatorio():
    form = ReportForm(request.form)
    report_data = None

    with db_engine.connect() as connection:
        empresas = connection.execute(
            text(
                "SELECT CD_CVM, DENOM_CIA FROM demonstrativos WHERE CD_CVM IS NOT NULL GROUP BY CD_CVM, DENOM_CIA ORDER BY DENOM_CIA"
            )
        ).fetchall()
        form.cd_cvm.choices = [("", "Selecione uma empresa...")] + [
            (e.CD_CVM, e.DENOM_CIA) for e in empresas
        ]

    if form.validate_on_submit():
        try:
            ano = form.periodo.data.split("_")[0]
            report_data = financial_report_service.generate_financial_report(
                db_engine, form.cd_cvm.data, ano, form.periodo.data
            )
        except Exception as e:
            flash(f"Erro ao gerar o relatório: {e}", "error")
            report_data = []

    return render_template("relatorio.html", form=form, report_data=report_data)

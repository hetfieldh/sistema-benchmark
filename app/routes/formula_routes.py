from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import text

from app import db_engine
from app.forms.forms import FormulaForm

formula_bp = Blueprint("formula", __name__)


@formula_bp.route("/manage_formulas")
def manage_formulas():
    form = FormulaForm()
    with db_engine.connect() as connection:
        result = connection.execute(
            text(
                "SELECT id, code, description, formula, display_order, is_percent FROM financial_formulas ORDER BY display_order"
            )
        )
        formulas = [dict(row._mapping) for row in result]
    return render_template("manage_formulas.html", formulas=formulas, form=form)


@formula_bp.route("/add_formula", methods=["POST"])
def add_formula():
    form = FormulaForm()
    if form.validate_on_submit():
        try:
            with db_engine.connect() as connection:
                stmt = text(
                    "INSERT INTO financial_formulas (code, description, formula, display_order, is_percent) VALUES (:code, :description, :formula, :display_order, :is_percent)"
                )
                connection.execute(
                    stmt,
                    {
                        "code": form.code.data,
                        "description": form.description.data,
                        "formula": form.formula.data,
                        "display_order": form.display_order.data,
                        "is_percent": form.is_percent.data,
                    },
                )
                connection.commit()
            flash("Fórmula adicionada com sucesso!", "success")
        except Exception as e:
            flash(f"Erro ao adicionar fórmula: {e}", "error")
    else:
        flash("Erro de validação no formulário.", "error")
    return redirect(url_for("formula.manage_formulas"))


@formula_bp.route("/update_formula/<int:id>", methods=["POST"])
def update_formula(id):
    form = FormulaForm()
    if form.validate_on_submit():
        try:
            with db_engine.connect() as connection:
                stmt = text(
                    "UPDATE financial_formulas SET code = :code, description = :description, formula = :formula, display_order = :display_order, is_percent = :is_percent WHERE id = :id"
                )
                connection.execute(
                    stmt,
                    {
                        "id": id,
                        "code": form.code.data,
                        "description": form.description.data,
                        "formula": form.formula.data,
                        "display_order": form.display_order.data,
                        "is_percent": form.is_percent.data,
                    },
                )
                connection.commit()
            flash("Fórmula atualizada com sucesso!", "success")
        except Exception as e:
            flash(f"Erro ao atualizar fórmula: {e}", "error")
    else:
        flash("Erro de validação no formulário de edição.", "error")
    return redirect(url_for("formula.manage_formulas"))


@formula_bp.route("/delete_formula/<int:id>", methods=["POST"])
def delete_formula(id):
    try:
        with db_engine.connect() as connection:
            stmt = text("DELETE FROM financial_formulas WHERE id = :id")
            connection.execute(stmt, {"id": id})
            connection.commit()
        flash("Fórmula excluída com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao excluir fórmula: {e}", "error")
    return redirect(url_for("formula.manage_formulas"))

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (
    BooleanField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length


class UploadForm(FlaskForm):
    terral_csv = FileField(
        "Arquivo de Plano (.csv)",
        validators=[FileRequired(), FileAllowed(["csv"], "Apenas arquivos CSV!")],
    )
    contas_xlsx = FileField(
        "Arquivo de Contas (.xlsx)",
        validators=[FileRequired(), FileAllowed(["xlsx"], "Apenas arquivos XLSX!")],
    )
    submit = SubmitField("Processar e Carregar Dados")


class FilterForm(FlaskForm):
    denom_cia = StringField("Nome da Empresa")
    periodo = StringField("Período")
    scale = SelectField(
        "Escala",
        choices=[
            ("reais", "R$ (Reais)"),
            ("milhares", "R$ (Milhares)"),
            ("milhoes", "R$ (Milhões)"),
        ],
        default="milhares",
    )
    hide_empty = BooleanField("Ocultar Cód. Bench Vazio")
    submit = SubmitField("Filtrar")


class ReportForm(FlaskForm):
    cd_cvm = SelectField("Empresa", validators=[DataRequired()])
    periodo = StringField(
        "Período",
        validators=[DataRequired(), Length(min=4, max=7)],
        render_kw={"placeholder": "Ex: 2024 ou 2024_3T"},
    )
    scale = SelectField(
        "Escala",
        choices=[
            ("reais", "R$ (Reais)"),
            ("milhares", "R$ (Milhares)"),
            ("milhoes", "R$ (Milhões)"),
        ],
        default="milhares",
    )
    submit = SubmitField("Gerar Relatório")


class FormulaForm(FlaskForm):
    code = StringField("Código", validators=[DataRequired()])
    description = StringField("Descrição", validators=[DataRequired()])
    formula = TextAreaField("Fórmula", validators=[DataRequired()])
    display_order = IntegerField("Ordem", validators=[DataRequired()])
    is_percent = BooleanField("É Percentual?")
    submit = SubmitField("Salvar")

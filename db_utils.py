import pandas as pd
from sqlalchemy import text


def substituir_dados(df: pd.DataFrame, table_name: str, engine):
    """
    Substitui todos os dados de uma tabela por um novo dataframe.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("O dado a ser inserido precisa ser um DataFrame do Pandas.")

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

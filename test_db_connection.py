# test_db_connection.py
# Este script testa a conexão com o banco de dados usando as credenciais do arquivo .env

from sqlalchemy import text  # <-- 1. Importar a função 'text'
from sqlalchemy.exc import SQLAlchemyError

import db_utils


def test_connection():
    """
    Tenta estabelecer uma conexão com o banco de dados e informa o resultado.
    """
    print("Tentando conectar ao banco de dados...")
    try:
        # Tenta obter a engine de conexão. A função já imprime uma mensagem em caso de sucesso.
        engine = db_utils.get_db_engine()

        # Realiza uma consulta simples para garantir que a conexão está realmente ativa.
        with engine.connect() as connection:
            # 2. Envolver a string SQL com a função text()
            result = connection.execute(text("SELECT 1"))
            for row in result:
                if row[0] == 1:
                    print("Consulta de verificação bem-sucedida.")
                    print("-" * 30)
                    print(
                        ">>> A conexão com o banco de dados foi estabelecida com SUCESSO! <<<"
                    )
                    print("-" * 30)
                else:
                    raise Exception("A consulta de verificação falhou.")

    except SQLAlchemyError as e:
        print("\n" + "=" * 30)
        print("!!! FALHA NA CONEXÃO !!!")
        print("=" * 30)
        print("Ocorreu um erro ao tentar conectar ao banco de dados.")
        print("Por favor, verifique os seguintes pontos:")
        print("1. O servidor MySQL está em execução?")
        print(
            "2. As credenciais no arquivo '.env' (DB_HOST, DB_USER, DB_PASSWORD, DB_NAME) estão corretas?"
        )
        print("3. O banco de dados especificado em DB_NAME existe?")
        print(f"\nErro detalhado: {e}")
    except Exception as e:
        print(f"Ocorreu um erro inesperado: {e}")


if __name__ == "__main__":
    test_connection()

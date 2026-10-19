from flask import Flask
import mysql.connector
from config import DB_CONFIG

app = Flask(__name__)


def conectar():
    return mysql.connector.connect(**DB_CONFIG)


@app.route("/")
def index():
    return """
    <h1>Projeto Alerta Vegetal</h1>
    <p>Projeto para suporte alimentício em geral.</p>
    <a href="/vegetais">Ver vegetais</a>
    """


@app.route("/vegetais")
def listar_vegetais():
    conexao = None
    cursor = None

    try:
        conexao = conectar()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute("SELECT * FROM vegetais")
        vegetais = cursor.fetchall()

        html = """
        <h1>Vegetais</h1>
        <a href="/">Voltar</a>
        <br><br>

        <table border="1" cellpadding="8">
            <tr>
                <th>id_vegetal</th>
                <th>nome</th>
                <th>data_compra</th>
                <th>data_validade</th>
                <th>quantidade</th>
                <th>estado</th>
            </tr>
        """

        for vegetal in vegetais:
            html += f"""
            <tr>
                <td>{vegetal['id_vegetal']}</td>
                <td>{vegetal['nome']}</td>
                <td>{vegetal['data_compra']}</td>
                <td>{vegetal['data_validade']}</td>
                <td>{vegetal['quantidade']}</td>
                 <td>{vegetal['estado']}</td>
            </tr>
            """

        html += "</table>"
        return html

    except Exception as erro:
        app.logger.exception("Erro ao listar vegetais")
        return f"Erro ao listar vegetais: {erro}", 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()

if __name__ == "__main__":
    app.run(debug=True)
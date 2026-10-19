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

            from flask import request, redirect

@app.route("/vegetais/novo")
def formulario_aluno():
    return """
    <h1>Cadastrar vegetais</h1>

    <form method="POST" action="/vegetais/cadastrar">
        <label>nome:</label><br>
        <input type="text" name="nome" required><br><br>

        <label>data_compra:</label><br>
        <input type="date" name="data_compra" required><br><br>

        <label>data_validade:</label><br>
        <input type="text" name="data_validade" required><br><br>

        <label>quantidade:</label><br>
        <input type="text" name="quantidade"><br><br>

        <label>estado:</label><br>
        <input type="text" name="estado"><br><br>
        <button type="submit">Salvar</button>
    </form>

    <br>
    <a href="/alunos">Voltar para lista</a>
    """


@app.route("/vegetais/cadastrar", methods=["POST"])
def cadastrar_vegetais():
    try:
        nome = request.form["nome"]
        data_compra = request.form["data_compra"]
        data_validade = request.form["data_validade"]
        quantidade = request.form.get("quantidade")

        conexao = conectar()
        cursor = conexao.cursor()

        sql = """
            INSERT INTO aluno (nome, serie, turma, telefone)
            VALUES (%s, %s, %s, %s)
        """

        valores = (nome, serie, turma, telefone)

        cursor.execute(sql, valores)
        conexao.commit()

        cursor.close()
        conexao.close()

        return redirect("/alunos")

    except Exception as erro:
        return f"Erro ao cadastrar aluno: {erro}"


if __name__ == "__main__":
    app.run(debug=True)
if __name__ == "__main__":
    app.run(debug=True)
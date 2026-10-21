
from flask import Flask, request, redirect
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
    <br><br>
    <a href="/vegetais/novo">Cadastrar vegetal</a>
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
        <a href="/vegetais/novo">Cadastrar vegetal</a>
        <br><br>

        <table border="1" cellpadding="8">
            <tr>
                <th>ID</th>
                <th>Nome</th>
                <th>Data da compra</th>
                <th>Data de validade</th>
                <th>Quantidade</th>
                <th>Estado</th>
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

    except Exception:
        app.logger.exception("Erro ao listar vegetais")
        return "Erro ao listar vegetais. Verifique o terminal.", 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


@app.route("/vegetais/novo")
def formulario_vegetal():
    return """
    <h1>Cadastrar vegetais</h1>

    <form method="POST" action="/vegetais/cadastrar">
        <label>Nome:</label><br>
        <input type="text" name="nome" required><br><br>

        <label>Data da compra:</label><br>
        <input type="date" name="data_compra" required><br><br>

        <label>Data de validade:</label><br>
        <input type="date" name="data_validade" required><br><br>

        <label>Quantidade:</label><br>
        <input type="number" name="quantidade" min="0" required><br><br>

        <label>Estado:</label><br>
        <select name="estado" required>
            <option value="">...</option>
            <option value="Bom">Bom</option>
            <option value="Estragado">Estragado</option>
        </select>
        <br><br>

        <button type="submit">Salvar</button>
    </form>

    <br>
    <a href="/vegetais">Voltar para a lista</a>
    """


@app.route("/vegetais/cadastrar", methods=["POST"])
def cadastrar_vegetal():
    conexao = None
    cursor = None

    try:
        nome = request.form["nome"]
        data_compra = request.form["data_compra"]
        data_validade = request.form["data_validade"]
        quantidade = request.form["quantidade"]
        estado = request.form["estado"]

        conexao = conectar()
        cursor = conexao.cursor()

        sql = """
            INSERT INTO vegetais
            (nome, data_compra, data_validade, quantidade, estado)
            VALUES (%s, %s, %s, %s, %s)
        """

        valores = (
            nome,
            data_compra,
            data_validade,
            quantidade,
            estado
        )

        cursor.execute(sql, valores)
        conexao.commit()

        return redirect("/vegetais")

    except Exception:
        app.logger.exception("Erro ao cadastrar vegetal")
        return "Erro ao cadastrar vegetal. Verifique o terminal.", 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


if __name__ == "__main__":
    app.run(debug=True)
from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import check_password_hash, generate_password_hash

# Certifique-se de definir a chave secreta da aplicação para o uso de session e flash
app.secret_key = "sua_chave_secreta_aqui"


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/login/autenticar", methods=["POST"])
def autenticar():
    email = request.form.get("email")
    senha = request.form.get("senha")

    if not email or not senha:
        flash("Preencha todos os campos.", "erro")
        return redirect("/login")

    conexao = None
    try:
        conexao = conectar()
        cursor = conexao.cursor(dictionary=True)

        # Busca o usuário apenas pelo e-mail e status ativo
        sql = """
            SELECT id_usuario, nome, perfil, senha
            FROM usuario
            WHERE email = %s
              AND status = 'Ativo'
        """

        cursor.execute(sql, (email,))
        usuario = cursor.fetchone()

        cursor.close()

        # Validação do usuário e da senha usando Hash (ou comparação direta se ainda não usar hash)
        if usuario and (usuario["senha"] == senha or check_password_hash(usuario["senha"], senha)):
            session["id_usuario"] = usuario["id_usuario"]
            session["nome"] = usuario["nome"]
            session["perfil"] = usuario["perfil"]

            flash("Login realizado com sucesso!", "sucesso")
            return redirect("/")
        else:
            flash("E-mail ou senha inválidos.", "erro")
            return redirect("/login")

    except Exception as erro:
        flash(f"Erro ao realizar login: {erro}", "erro")
        return redirect("/login")

    finally:
        # Garante o fechamento da conexão mesmo se ocorrer uma exceção
        if conexao and conexao.is_connected():
            conexao.close()


@app.route("/logout")
def logout():
    session.clear()
    flash("Você saiu do sistema.", "sucesso")
    return redirect("/login")
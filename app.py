
import os
from datetime import date

import mysql.connector
from mysql.connector import Error

from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired
)

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    session,
    flash,
    url_for,
    jsonify
)

from flask_mail import Mail, Message
from dotenv import load_dotenv

from config import DB_CONFIG


# =====================================================
# VARIÁVEIS DE AMBIENTE
# =====================================================

load_dotenv()


# =====================================================
# CONFIGURAÇÃO DO FLASK
# =====================================================

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

# CONFIGURAÇÃO DA SESSÃO
app.config.update(
    SESSION_PERMANENT=False,
    SESSION_COOKIE_NAME="alerta_vegetal_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False
)

if not app.secret_key:
    raise RuntimeError(
        "ERRO: SECRET_KEY não encontrada no arquivo .env"
    )


# =====================================================
# TOKEN DE RECUPERAÇÃO DE SENHA
# =====================================================

serializer = URLSafeTimedSerializer(app.secret_key)


# =====================================================
# CONFIGURAÇÃO DE E-MAIL
# =====================================================

app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_USERNAME")

mail = Mail(app)

print("GMAIL CONFIGURADO:", bool(os.getenv("MAIL_USERNAME")))
print("SENHA DO GMAIL CONFIGURADA:", bool(os.getenv("MAIL_PASSWORD")))
print("SECRET_KEY CONFIGURADA:", bool(app.secret_key))


# =====================================================
# CONEXÃO COM O BANCO DE DADOS
# =====================================================

def obter_conexao():
    return mysql.connector.connect(**DB_CONFIG)


def consultar_um(sql, parametros=()):
    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)
        cursor.execute(sql, parametros)
        return cursor.fetchone()

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


def consultar_todos(sql, parametros=()):
    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)
        cursor.execute(sql, parametros)
        return cursor.fetchall()

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


def executar(sql, parametros=()):
    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor()
        cursor.execute(sql, parametros)
        conexao.commit()
        return cursor.lastrowid

    except Error:
        if conexao is not None and conexao.is_connected():
            conexao.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


# =====================================================
# FUNÇÕES AUXILIARES
# =====================================================

def exigir_login():
    if "id_usuario" not in session:
        flash("Faça login para continuar.", "aviso")
        return False

    return True


def api_exigir_login():
    if "id_usuario" not in session:
        return jsonify({"erro": "Faça login novamente."}), 401

    return None


def converter_data(valor):
    if not valor:
        return None

    if isinstance(valor, date):
        return valor

    return date.fromisoformat(str(valor)[:10])


def determinar_estado(data_validade):
    """
    Calcula o estado do vegetal conforme os dias restantes.
    """

    if not data_validade:
        return "Sem validade"

    dias = (data_validade - date.today()).days

    if dias < 0:
        return "Vencido"
    elif dias <= 2:
        return "Atenção Crítica"
    elif dias <= 5:
        return "Consumir em Breve"
    else:
        return "Fresco & Seguro"


def obter_dados_vegetal(dados):
    """
    Recebe os dados enviados pelo formulário ou JavaScript.
    Aceita nomes de datas em snake_case e camelCase.
    """

    nome = str(dados.get("nome", "")).strip()

    categoria = (
        str(dados.get("categoria") or "Geral").strip()
        or "Geral"
    )

    data_compra = (
        dados.get("data_compra")
        or dados.get("dataCompra")
        or None
    )

    data_validade = (
        dados.get("data_validade")
        or dados.get("dataValidade")
        or None
    )

    quantidade = int(dados.get("quantidade", 0))

    data_compra = converter_data(data_compra)
    data_validade = converter_data(data_validade)

    if not nome:
        raise ValueError("Informe o nome do vegetal.")

    if quantidade < 0:
        raise ValueError("A quantidade não pode ser negativa.")

    if data_compra and data_validade:
        if data_validade < data_compra:
            raise ValueError(
                "A validade não pode ser anterior à data de compra."
            )

    estado = determinar_estado(data_validade)

    return {
        "nome": nome,
        "categoria": categoria,
        "data_compra": data_compra,
        "data_validade": data_validade,
        "quantidade": quantidade,
        "estado": estado
    }


# =====================================================
# CADASTRO DE USUÁRIO
# =====================================================

@app.route("/")
def index():
    if "id_usuario" in session:
        return redirect(url_for("listar_vegetais"))

    return redirect(url_for("cadastro"))


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():

    if "id_usuario" in session:
        return redirect(url_for("listar_vegetais"))

    if request.method == "GET":
        return render_template("cadastro.html")

    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip()
    senha = request.form.get("senha", "")
    confirmar_senha = request.form.get("confirmar_senha", "")

    if not nome or not email or not senha:
        flash("Preencha os campos obrigatórios.", "erro")
        return redirect(url_for("cadastro"))

    if senha != confirmar_senha:
        flash("As senhas não coincidem.", "erro")
        return redirect(url_for("cadastro"))

    if len(senha) < 4:
        flash("A senha deve ter pelo menos 4 caracteres.", "erro")
        return redirect(url_for("cadastro"))

    try:
        usuario_existente = consultar_um(
            "SELECT id_usuario FROM usuario WHERE email = %s",
            (email,)
        )

        if usuario_existente:
            flash("Este e-mail já está cadastrado.", "erro")
            return redirect(url_for("cadastro"))

        executar(
            """
            INSERT INTO usuario (nome, email, senha)
            VALUES (%s, %s, %s)
            """,
            (nome, email, senha)
        )

        flash(
            "Cadastro realizado com sucesso! Faça seu login.",
            "sucesso"
        )

        return redirect(url_for("login"))

    except Error as erro:
        print("ERRO AO CADASTRAR USUÁRIO:", repr(erro))
        flash("Não foi possível realizar o cadastro.", "erro")
        return redirect(url_for("cadastro"))


# =====================================================
# LOGIN
# =====================================================

@app.route("/login")
def login():
    if "id_usuario" in session:
        return redirect(url_for("listar_vegetais"))

    return render_template("login.html")


@app.route("/login/autenticar", methods=["POST"])
def autenticar():

    email = request.form.get("email", "").strip()
    senha = request.form.get("senha", "")

    if not email or not senha:
        flash("Preencha o e-mail e a senha.", "erro")
        return redirect(url_for("login"))

    try:
        usuario = consultar_um(
            """
            SELECT id_usuario, nome, email
            FROM usuario
            WHERE email = %s AND senha = %s
            """,
            (email, senha)
        )

        if usuario:
            # Limpa qualquer sessão anterior
            session.clear()

            # Cria uma sessão não permanente
            session.permanent = False

            # Salva os dados do usuário conectado
            session["id_usuario"] = usuario["id_usuario"]
            session["nome_usuario"] = usuario["nome"]

            flash("Login realizado com sucesso!", "sucesso")
            return redirect(url_for("listar_vegetais"))

        flash("E-mail ou senha incorretos.", "erro")
        return redirect(url_for("login"))

    except Error as erro:
        print("ERRO AO AUTENTICAR:", repr(erro))
        flash("Não foi possível acessar o banco de dados.", "erro")
        return redirect(url_for("login"))


# =====================================================
# LISTAR USUÁRIOS
# =====================================================

@app.route("/usuarios")
def listar_usuarios():

    if not exigir_login():
        return redirect(url_for("login"))

    try:
        usuarios = consultar_todos(
            """
            SELECT id_usuario, nome, email
            FROM usuario
            ORDER BY id_usuario ASC
            """
        )

        return render_template(
            "usuarios.html",
            usuarios=usuarios
        )

    except Error as erro:
        print("ERRO AO LISTAR USUÁRIOS:", repr(erro))
        flash("Não foi possível carregar os usuários.", "erro")
        return redirect(url_for("listar_vegetais"))


# =====================================================
# LISTAR E PESQUISAR VEGETAIS
# =====================================================

@app.route("/vegetais")
def listar_vegetais():

    if not exigir_login():
        return redirect(url_for("login"))

    busca = request.args.get("busca", "").strip()

    try:
        sql = """
            SELECT *
            FROM vegetais
            WHERE id_usuario = %s
              AND quantidade > 0
        """

        parametros = [session["id_usuario"]]

        if busca:
            sql += """
                AND (
                    nome LIKE %s
                    OR estado LIKE %s
                )
            """

            parametros.extend([
                f"%{busca}%",
                f"%{busca}%"
            ])

        sql += " ORDER BY data_validade ASC"

        vegetais = consultar_todos(sql, tuple(parametros))

        for vegetal in vegetais:
            vegetal.setdefault("categoria", "Geral")

        return render_template(
            "vegetais.html",
            vegetais=vegetais,
            busca=busca,
            hoje=date.today()
        )

    except Error as erro:
        print("ERRO AO LISTAR VEGETAIS:", repr(erro))
        flash("Não foi possível carregar os vegetais.", "erro")

        return render_template(
            "vegetais.html",
            vegetais=[],
            busca=busca,
            hoje=date.today()
        )


# =====================================================
# CADASTRAR VEGETAL - FORMULÁRIO TRADICIONAL
# =====================================================

@app.route("/vegetais/cadastrar", methods=["POST"])
def cadastrar_vegetal():

    if not exigir_login():
        return redirect(url_for("login"))

    try:
        dados = obter_dados_vegetal(request.form)

        if dados["quantidade"] <= 0:
            flash("A quantidade deve ser maior que zero.", "erro")
            return redirect(url_for("listar_vegetais"))

        executar(
            """
            INSERT INTO vegetais (
                id_usuario,
                nome,
                categoria,
                data_compra,
                data_validade,
                quantidade,
                estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["id_usuario"],
                dados["nome"],
                dados["categoria"],
                dados["data_compra"],
                dados["data_validade"],
                dados["quantidade"],
                dados["estado"]
            )
        )

        flash("Vegetal cadastrado com sucesso!", "sucesso")

    except (ValueError, TypeError) as erro:
        flash(str(erro), "erro")

    except Error as erro:
        print("ERRO AO CADASTRAR VEGETAL:", repr(erro))
        flash("Não foi possível cadastrar o vegetal.", "erro")

    return redirect(url_for("listar_vegetais"))


# =====================================================
# EDITAR VEGETAL - FORMULÁRIO TRADICIONAL
# =====================================================

@app.route("/vegetais/<int:id_vegetal>/editar", methods=["POST"])
def editar_vegetal(id_vegetal):

    if not exigir_login():
        return redirect(url_for("login"))

    try:
        vegetal = consultar_um(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        if not vegetal:
            flash("Vegetal não encontrado.", "erro")
            return redirect(url_for("listar_vegetais"))

        dados = obter_dados_vegetal(request.form)

        executar(
            """
            UPDATE vegetais
            SET nome = %s,
                categoria = %s,
                data_compra = %s,
                data_validade = %s,
                quantidade = %s,
                estado = %s
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (
                dados["nome"],
                dados["categoria"],
                dados["data_compra"],
                dados["data_validade"],
                dados["quantidade"],
                dados["estado"],
                id_vegetal,
                session["id_usuario"]
            )
        )

        flash("Vegetal atualizado com sucesso!", "sucesso")

    except (ValueError, TypeError) as erro:
        flash(str(erro), "erro")

    except Error as erro:
        print("ERRO AO EDITAR VEGETAL:", repr(erro))
        flash("Não foi possível atualizar o vegetal.", "erro")

    return redirect(url_for("listar_vegetais"))


# =====================================================
# EXCLUIR VEGETAL - FORMULÁRIO TRADICIONAL
# =====================================================

@app.route("/vegetais/<int:id_vegetal>/excluir", methods=["POST"])
def excluir_vegetal(id_vegetal):

    if not exigir_login():
        return redirect(url_for("login"))

    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        vegetal = cursor.fetchone()

        if not vegetal:
            flash("Vegetal não encontrado.", "erro")
            return redirect(url_for("listar_vegetais"))

        cursor.execute(
            """
            SELECT id_desperdicio
            FROM desperdicios
            WHERE id_vegetal = %s
            LIMIT 1
            """,
            (id_vegetal,)
        )

        tem_desperdicio = cursor.fetchone()

        cursor.execute(
            """
            SELECT id_aproveitamento
            FROM aproveitamentos
            WHERE id_vegetal = %s
            LIMIT 1
            """,
            (id_vegetal,)
        )

        tem_aproveitamento = cursor.fetchone()

        if tem_desperdicio or tem_aproveitamento:
            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Removido'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )
        else:
            cursor.execute(
                """
                DELETE FROM vegetais
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

        conexao.commit()
        flash("Vegetal removido com sucesso!", "sucesso")

    except Error as erro:
        if conexao is not None:
            conexao.rollback()

        print("ERRO AO EXCLUIR VEGETAL:", repr(erro))
        flash("Não foi possível excluir o vegetal.", "erro")

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()

    return redirect(url_for("listar_vegetais"))


# =====================================================
# APROVEITAR VEGETAL - FORMULÁRIO TRADICIONAL
# =====================================================

@app.route("/vegetais/<int:id_vegetal>/aproveitar", methods=["POST"])
def aproveitar_vegetal(id_vegetal):

    if not exigir_login():
        return redirect(url_for("login"))

    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        vegetal = cursor.fetchone()

        if not vegetal:
            flash("Vegetal não encontrado.", "erro")
            return redirect(url_for("listar_vegetais"))

        if not vegetal["quantidade"] or vegetal["quantidade"] <= 0:
            flash("Não há quantidade disponível desse vegetal.", "aviso")
            return redirect(url_for("listar_vegetais"))

        validade = vegetal["data_validade"]

        if validade is None:
            flash("Cadastre a data de validade antes de continuar.", "aviso")
            return redirect(url_for("listar_vegetais"))

        quantidade = vegetal["quantidade"]

        if validade >= date.today():

            cursor.execute(
                """
                INSERT INTO aproveitamentos (
                    id_vegetal,
                    quantidade_aproveitada,
                    data_aproveitamento
                )
                VALUES (%s, %s, %s)
                """,
                (id_vegetal, quantidade, date.today())
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Aproveitado'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

            mensagem = "Vegetal marcado como aproveitado!"

        else:

            cursor.execute(
                """
                INSERT INTO desperdicios (
                    id_vegetal,
                    motivo,
                    quantidade_perdida,
                    data_perda
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    id_vegetal,
                    "Passou da validade",
                    quantidade,
                    date.today()
                )
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Estragado'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

            mensagem = "Vegetal vencido registrado como desperdício."

        conexao.commit()
        flash(mensagem, "sucesso")

    except Error as erro:
        if conexao is not None:
            conexao.rollback()

        print("ERRO AO APROVEITAR VEGETAL:", repr(erro))
        flash("Não foi possível processar o vegetal.", "erro")

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()

    return redirect(url_for("listar_vegetais"))


# =====================================================
# SAIR DA CONTA
# =====================================================

@app.route("/logout")
def logout():
    session.clear()
    flash("Você saiu da sua conta.", "sucesso")
    return redirect(url_for("login"))


# =====================================================
# API DE USUÁRIOS
# =====================================================

@app.route("/api/usuarios", methods=["GET"])
def api_listar_usuarios():

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        usuarios = consultar_todos(
            """
            SELECT id_usuario, nome, email
            FROM usuario
            ORDER BY nome ASC
            """
        )

        return jsonify([
            {
                "id": usuario["id_usuario"],
                "nome": usuario["nome"],
                "email": usuario["email"]
            }
            for usuario in usuarios
        ])

    except Error as erro:
        print("ERRO NA API DE USUÁRIOS:", repr(erro))

        return jsonify({
            "erro": "Não foi possível carregar os usuários."
        }), 500


# =====================================================
# API - LISTAR VEGETAIS
# =====================================================

@app.route("/api/vegetais", methods=["GET"])
def api_listar_vegetais():

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        registros = consultar_todos(
            """
            SELECT
                id_vegetal,
                nome,
                categoria,
                data_compra,
                data_validade,
                quantidade,
                estado
            FROM vegetais
            WHERE id_usuario = %s
              AND quantidade > 0
            ORDER BY data_validade ASC
            """,
            (session["id_usuario"],)
        )

        resultado = []

        for item in registros:

            compra = item["data_compra"]
            validade = item["data_validade"]

            compra_formatada = (
                compra.isoformat() if compra else None
            )

            validade_formatada = (
                validade.isoformat() if validade else None
            )

            resultado.append({
                "id": item["id_vegetal"],
                "nome": item["nome"],
                "categoria": item["categoria"] or "Geral",

                "dataCompra": compra_formatada,
                "dataValidade": validade_formatada,

                "data_compra": compra_formatada,
                "data_validade": validade_formatada,

                "quantidade": item["quantidade"],

                "estado": (
                    determinar_estado(validade)
                    if item["estado"] in (None, "", "Bom")
                    else item["estado"]
                )
            })

        return jsonify(resultado)

    except Error as erro:
        print("ERRO AO LISTAR VEGETAIS NA API:", repr(erro))

        return jsonify({
            "erro": "Não foi possível consultar os vegetais."
        }), 500


# =====================================================
# API - CADASTRAR VEGETAL
# =====================================================


@app.route("/api/vegetais", methods=["POST"])
def api_cadastrar_vegetal():

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    dados = request.get_json(silent=True) or {}

    try:
        vegetal = obter_dados_vegetal(dados)

        if vegetal["quantidade"] <= 0:
            return jsonify({
                "erro": "A quantidade deve ser maior que zero."
            }), 400

        executar(
            """
            INSERT INTO vegetais (
                id_usuario,
                nome,
                categoria,
                data_compra,
                data_validade,
                quantidade,
                estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["id_usuario"],
                vegetal["nome"],
                vegetal["categoria"],
                vegetal["data_compra"],
                vegetal["data_validade"],
                vegetal["quantidade"],
                vegetal["estado"]
            )
        )

        return jsonify({
            "mensagem": "Vegetal cadastrado com sucesso!",
            "estado": vegetal["estado"]
        }), 201

    except (ValueError, TypeError) as erro:
        return jsonify({"erro": str(erro)}), 400

    except Error as erro:
        print("ERRO AO CADASTRAR VEGETAL NA API:", repr(erro))

        return jsonify({
            "erro": "Não foi possível cadastrar o vegetal."
        }), 500

# =====================================================
# API - EDITAR VEGETAL
# =====================================================

@app.route("/api/vegetais/<int:id_vegetal>", methods=["PUT"])
def api_editar_vegetal(id_vegetal):

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    dados = request.get_json(silent=True) or {}

    conexao = None
    cursor = None

    try:
        vegetal = obter_dados_vegetal(dados)

        if vegetal["quantidade"] <= 0:
            return jsonify({
                "erro": "A quantidade deve ser maior que zero."
            }), 400

        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        # Confere se o vegetal pertence ao usuário logado.
        cursor.execute(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        existente = cursor.fetchone()

        if not existente:
            return jsonify({
                "erro": "Vegetal não encontrado."
            }), 404

        # Atualiza os dados no MySQL.
        cursor.execute(
            """
            UPDATE vegetais
            SET nome = %s,
                categoria = %s,
                data_compra = %s,
                data_validade = %s,
                quantidade = %s,
                estado = %s
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (
                vegetal["nome"],
                vegetal["categoria"],
                vegetal["data_compra"],
                vegetal["data_validade"],
                vegetal["quantidade"],
                vegetal["estado"],
                id_vegetal,
                session["id_usuario"]
            )
        )

        conexao.commit()
        print("LINHAS ALTERADAS:", cursor.rowcount)

        # Busca novamente os dados diretamente do banco.
        cursor.execute(
            """
            SELECT
                id_vegetal,
                nome,
                categoria,
                data_compra,
                data_validade,
                quantidade,
                estado
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        atualizado = cursor.fetchone()
        print("DADOS APÓS ATUALIZAÇÃO:", atualizado)
        print("====================================\n")

        if not atualizado:
            return jsonify({
                "erro": "Não foi possível confirmar a atualização."
            }), 500

        return jsonify({
            "mensagem": "Vegetal atualizado com sucesso!",
            "vegetal": {
                "id": atualizado["id_vegetal"],
                "nome": atualizado["nome"],
                "categoria": atualizado["categoria"] or "Geral",
                "dataCompra": (
                    atualizado["data_compra"].isoformat()
                    if atualizado["data_compra"] else None
                ),
                "dataValidade": (
                    atualizado["data_validade"].isoformat()
                    if atualizado["data_validade"] else None
                ),
                "quantidade": atualizado["quantidade"],
                "estado": atualizado["estado"]
            }
        })

    except (ValueError, TypeError) as erro:
        return jsonify({"erro": str(erro)}), 400

    except Error as erro:
        if conexao is not None and conexao.is_connected():
            conexao.rollback()

        print("ERRO AO EDITAR VEGETAL NA API:", repr(erro))

        return jsonify({
            "erro": "Não foi possível atualizar o vegetal."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()
# =====================================================
# API - EXCLUIR VEGETAL
# =====================================================

@app.route("/api/vegetais/<int:id_vegetal>", methods=["DELETE"])
def api_excluir_vegetal(id_vegetal):

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        vegetal = cursor.fetchone()

        if not vegetal:
            return jsonify({
                "erro": "Vegetal não encontrado."
            }), 404

        cursor.execute(
            """
            SELECT id_desperdicio
            FROM desperdicios
            WHERE id_vegetal = %s
            LIMIT 1
            """,
            (id_vegetal,)
        )

        tem_desperdicio = cursor.fetchone()

        cursor.execute(
            """
            SELECT id_aproveitamento
            FROM aproveitamentos
            WHERE id_vegetal = %s
            LIMIT 1
            """,
            (id_vegetal,)
        )

        tem_aproveitamento = cursor.fetchone()

        if tem_desperdicio or tem_aproveitamento:

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Removido'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

        else:

            cursor.execute(
                """
                DELETE FROM vegetais
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

        conexao.commit()

        return jsonify({
            "mensagem": "Vegetal removido da geladeira."
        })

    except Error as erro:
        if conexao is not None:
            conexao.rollback()

        print("ERRO AO EXCLUIR VEGETAL NA API:", repr(erro))

        return jsonify({
            "erro": "Não foi possível remover o vegetal."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


# =====================================================
# API - APROVEITAR VEGETAL OU REGISTRAR DESPERDÍCIO
# =====================================================

@app.route(
    "/api/vegetais/<int:id_vegetal>/aproveitar",
    methods=["POST"]
)
def api_aproveitar_vegetal(id_vegetal):

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    conexao = None
    cursor = None

    try:
        conexao = obter_conexao()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        vegetal = cursor.fetchone()

        if not vegetal:
            return jsonify({
                "erro": "Vegetal não encontrado."
            }), 404

        quantidade = vegetal["quantidade"]

        if not quantidade or quantidade <= 0:
            return jsonify({
                "erro": "Não há quantidade disponível desse vegetal."
            }), 400

        validade = vegetal["data_validade"]

        if validade is None:
            return jsonify({
                "erro": "Cadastre a data de validade antes de continuar."
            }), 400

        if validade >= date.today():

            cursor.execute(
                """
                INSERT INTO aproveitamentos (
                    id_vegetal,
                    quantidade_aproveitada,
                    data_aproveitamento
                )
                VALUES (%s, %s, %s)
                """,
                (id_vegetal, quantidade, date.today())
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Aproveitado'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

            mensagem = "Vegetal marcado como aproveitado!"

        else:

            cursor.execute(
                """
                INSERT INTO desperdicios (
                    id_vegetal,
                    motivo,
                    quantidade_perdida,
                    data_perda
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    id_vegetal,
                    "Passou da validade",
                    quantidade,
                    date.today()
                )
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0,
                    estado = 'Estragado'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

            mensagem = "Vegetal vencido registrado como desperdício."

        conexao.commit()

        return jsonify({"mensagem": mensagem})

    except Error as erro:
        if conexao is not None and conexao.is_connected():
            conexao.rollback()

        print("ERRO AO APROVEITAR VEGETAL NA API:", repr(erro))

        return jsonify({
            "erro": "Não foi possível processar o vegetal."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


# =====================================================
# API - IMPACTO DO USUÁRIO
# =====================================================

@app.route("/api/impacto", methods=["GET"])
def api_meu_impacto():
    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        usuario = session["id_usuario"]

        aproveitamento = consultar_um(
            """
            SELECT COALESCE(SUM(a.quantidade_aproveitada), 0) AS total
            FROM aproveitamentos a
            INNER JOIN vegetais v ON a.id_vegetal = v.id_vegetal
            WHERE v.id_usuario = %s
            """,
            (usuario,)
        )

        desperdicio = consultar_um(
            """
            SELECT COALESCE(SUM(d.quantidade_perdida), 0) AS total
            FROM desperdicios d
            INNER JOIN vegetais v ON d.id_vegetal = v.id_vegetal
            WHERE v.id_usuario = %s
            """,
            (usuario,)
        )

        ativos = consultar_um(
            """
            SELECT COALESCE(SUM(quantidade), 0) AS total
            FROM vegetais
            WHERE id_usuario = %s AND quantidade > 0
            """,
            (usuario,)
        )

        total_aproveitado = int(aproveitamento["total"] or 0)
        total_desperdicado = int(desperdicio["total"] or 0)
        total_ativos = int(ativos["total"] or 0)

        total_registrado = (
            total_aproveitado +
            total_desperdicado +
            total_ativos
        )

        percentual_aproveitamento = (
            round(total_aproveitado / total_registrado * 100)
            if total_registrado else 0
        )

        percentual_desperdicio = (
            round(total_desperdicado / total_registrado * 100)
            if total_registrado else 0
        )

        return jsonify({
            "totalAproveitados": total_aproveitado,
            "totalEstragados": total_desperdicado,
            "totalAtivos": total_ativos,
            "totalRegistrado": total_registrado,
            "percentualAproveitamento": percentual_aproveitamento,
            "percentualDesperdicio": percentual_desperdicio
        })

    except Error as erro:
        print("ERRO AO CONSULTAR IMPACTO:", repr(erro))
        return jsonify({
            "erro": "Não foi possível carregar os dados do impacto."
        }), 500


# =====================================================
# API - LISTAR DESPERDÍCIOS
# =====================================================

@app.route("/api/desperdicios", methods=["GET"])
def api_listar_desperdicios():

    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        registros = consultar_todos(
            """
            SELECT
                d.id_desperdicio,
                v.nome AS vegetal,
                d.motivo,
                d.quantidade_perdida,
                d.data_perda
            FROM desperdicios d
            INNER JOIN vegetais v
                ON d.id_vegetal = v.id_vegetal
            WHERE v.id_usuario = %s
            ORDER BY d.data_perda DESC
            """,
            (session["id_usuario"],)
        )

        resultado = []

        for item in registros:
            resultado.append({
                "id": item["id_desperdicio"],
                "vegetal": item["vegetal"],
                "motivo": item["motivo"] or "",
                "quantidade_perdida": item["quantidade_perdida"],
                "data_perda": (
                    item["data_perda"].isoformat()
                    if item["data_perda"]
                    else ""
                )
            })

        return jsonify(resultado)

    except Error as erro:
        print("ERRO AO LISTAR DESPERDÍCIOS:", repr(erro))

        return jsonify({
            "erro": "Não foi possível consultar os desperdícios."
        }), 500


# =====================================================
# ESQUECEU A SENHA
# =====================================================

@app.route("/esqueceu-senha", methods=["GET", "POST"])
def esqueceu_senha():

    if request.method == "GET":
        return render_template("esqueceu_senha.html")

    email = request.form.get("email", "").strip().lower()

    if not email:
        flash("Informe seu e-mail.", "erro")
        return redirect(url_for("esqueceu_senha"))

    try:
        usuario = consultar_um(
            """
            SELECT id_usuario, nome, email
            FROM usuario
            WHERE email = %s
            """,
            (email,)
        )

        if usuario:

            token = serializer.dumps(
                {"id_usuario": usuario["id_usuario"]},
                salt="recuperacao-senha"
            )

            link_recuperacao = url_for(
                "redefinir_senha",
                token=token,
                _external=True
            )

            banner_url = url_for(
                "static",
                filename="img/banner-alerta-vegetal.png",
                _external=True
            )

            mensagem = Message(
                subject="🌿 Recuperação de senha - Alerta Vegetal",
                recipients=[usuario["email"]]
            )

            mensagem.body = (
                f"Olá, {usuario['nome']}! "
                "Acesse o link abaixo para redefinir sua senha: "
                f"{link_recuperacao}"
            )

            mensagem.html = render_template(
                "emails/recuperacao.html",
                nome=usuario["nome"],
                link_recuperacao=link_recuperacao,
                banner_url=banner_url
            )

            mail.send(mensagem)

        flash(
            "Se o e-mail estiver cadastrado, você receberá "
            "as instruções de recuperação.",
            "sucesso"
        )

        return redirect(url_for("esqueceu_senha"))

    except Exception as erro:
        print("ERRO NA RECUPERAÇÃO DE SENHA:", repr(erro))

        flash(
            "Não foi possível enviar o e-mail. Tente novamente.",
            "erro"
        )

        return redirect(url_for("esqueceu_senha"))


# =====================================================
# REDEFINIR SENHA
# =====================================================

@app.route("/redefinir-senha/<token>", methods=["GET", "POST"])
def redefinir_senha(token):

    try:
        dados = serializer.loads(
            token,
            salt="recuperacao-senha",
            max_age=3600
        )

        id_usuario = dados["id_usuario"]

    except SignatureExpired:
        flash(
            "O link de recuperação expirou. Solicite outro e-mail.",
            "erro"
        )
        return redirect(url_for("esqueceu_senha"))

    except (BadSignature, KeyError):
        flash("Link de recuperação inválido.", "erro")
        return redirect(url_for("esqueceu_senha"))

    try:
        usuario = consultar_um(
            """
            SELECT id_usuario
            FROM usuario
            WHERE id_usuario = %s
            """,
            (id_usuario,)
        )

        if not usuario:
            flash("Usuário não encontrado.", "erro")
            return redirect(url_for("esqueceu_senha"))

    except Error as erro:
        print("ERRO AO VERIFICAR USUÁRIO:", repr(erro))
        flash("Não foi possível verificar sua conta.", "erro")
        return redirect(url_for("esqueceu_senha"))

    if request.method == "GET":
        return render_template("redefinir_senha.html")

    senha = request.form.get("senha", "")
    confirmar_senha = request.form.get("confirmar_senha", "")

    if not senha or not confirmar_senha:
        flash("Preencha todos os campos.", "erro")
        return redirect(url_for("redefinir_senha", token=token))

    if senha != confirmar_senha:
        flash("As senhas não coincidem.", "erro")
        return redirect(url_for("redefinir_senha", token=token))

    if len(senha) < 4:
        flash("A senha deve ter pelo menos 4 caracteres.", "erro")
        return redirect(url_for("redefinir_senha", token=token))

    try:
        executar(
            """
            UPDATE usuario
            SET senha = %s
            WHERE id_usuario = %s
            """,
            (senha, id_usuario)
        )

        flash(
            "Senha redefinida com sucesso! Faça seu login.",
            "sucesso"
        )

        return redirect(url_for("login"))

    except Error as erro:
        print("ERRO AO REDEFINIR SENHA:", repr(erro))
        flash("Não foi possível alterar sua senha.", "erro")

        return redirect(
            url_for("redefinir_senha", token=token)
        )


# =====================================================
# TESTE DE E-MAIL
# =====================================================

@app.route("/teste-email")
def teste_email():

    try:
        mensagem = Message(
            subject="Teste do Alerta Vegetal",
            recipients=["enzo.barbado@escola.pr.gov.br"],
            body="Olá! Teste de envio do Alerta Vegetal!"
        )

        mail.send(mensagem)

        return "E-mail enviado com sucesso!"

    except Exception as erro:
        print("ERRO AO ENVIAR E-MAIL:", repr(erro))
        return f"Erro ao enviar e-mail: {erro}", 500


# =====================================================
# INICIAR A APLICAÇÃO
# =====================================================

if __name__ == "__main__":
    app.run(debug=True)

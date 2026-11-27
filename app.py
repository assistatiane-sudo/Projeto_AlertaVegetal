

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
from werkzeug.security import generate_password_hash, check_password_hash

from config import DB_CONFIG


# =====================================================
# CARREGAR VARIÁVEIS DE AMBIENTE
# =====================================================

load_dotenv()


# =====================================================
# CONFIGURAÇÃO DO FLASK
# =====================================================

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "ERRO: SECRET_KEY não encontrada no arquivo .env"
    )


# =====================================================
# CONFIGURAÇÃO DO TOKEN DE RECUPERAÇÃO
# =====================================================

serializer = URLSafeTimedSerializer(app.secret_key)


# =====================================================
# CONFIGURAÇÃO DO ENVIO DE E-MAIL
# =====================================================

app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False

app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")

app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_USERNAME")

mail = Mail(app)


# Verificação das configurações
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



#
# =====================================================
# CONTROLE DE LOGIN E CADASTRO
# =====================================================

def exigir_login():
    if "id_usuario" not in session:
        flash("Faça login para continuar.", "aviso")
        return False

    return True


# PÁGINA INICIAL: CADASTRO
@app.route("/")
def index():
    session.clear()
    return redirect(url_for("cadastro"))


# CADASTRAR USUÁRIO
@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "GET":
        return render_template("cadastro.html")

    # Mantenha aqui o restante do código de cadastro.

    # Aqui continua o código que salva o usuário

    if "id_usuario" in session:
        return redirect(url_for("listar_vegetais"))

    if request.method == "POST":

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

            flash("Cadastro realizado com sucesso! Faça seu login.", "sucesso")
            return redirect(url_for("login"))

        except Error as erro:
            print("ERRO COMPLETO AO CADASTRAR:", repr(erro))
            flash(f"Erro ao cadastrar: {erro}", "erro")
            return redirect(url_for("cadastro"))

    return render_template("cadastro.html")


# TELA DE LOGIN
@app.route("/login")
def login():
    if "id_usuario" in session:
        return redirect(url_for("listar_vegetais"))

    return render_template("login.html")


# AUTENTICAR USUÁRIO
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
            session["id_usuario"] = usuario["id_usuario"]
            session["nome_usuario"] = usuario["nome"]

            flash("Login realizado com sucesso!", "sucesso")
            return redirect(url_for("listar_vegetais"))

        flash("E-mail ou senha incorretos.", "erro")
        return redirect(url_for("login"))

    except Error as erro:
        print("Erro ao autenticar:", erro)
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
        usuarios = consultar_todos("""
            SELECT id_usuario, nome, email
            FROM usuario
            ORDER BY id_usuario ASC
        """)

        print("TOTAL DE USUÁRIOS:", len(usuarios))

        return render_template(
            "usuarios.html",
            usuarios=usuarios
        )

    except Error as erro:
        print("Erro ao listar usuários:", erro)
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
        if busca:
            vegetais = consultar_todos(
                """
                SELECT *
                FROM vegetais
                WHERE id_usuario = %s
                  AND quantidade > 0
                  AND (
                      nome LIKE %s
                      OR estado LIKE %s
                  )
                ORDER BY data_validade ASC
                """,
                (
                    session["id_usuario"],
                    f"%{busca}%",
                    f"%{busca}%"
                )
            )
        else:
            vegetais = consultar_todos(
                """
                SELECT *
                FROM vegetais
                WHERE id_usuario = %s
                  AND quantidade > 0
                ORDER BY data_validade ASC
                """,
                (session["id_usuario"],)
            )

        for vegetal in vegetais:
            vegetal.setdefault("categoria", "Outros")

        return render_template(
            "vegetais.html",
            vegetais=vegetais,
            busca=busca,
            hoje=date.today()
        )

    except Error as erro:
        print("Erro ao listar vegetais:", erro)
        flash("Não foi possível carregar os vegetais.", "erro")
        return render_template(
            "vegetais.html",
            vegetais=[],
            busca=busca,
            hoje=date.today()
        )
# =====================================================
# CADASTRAR VEGETAL
# =====================================================

@app.route("/vegetais/cadastrar", methods=["POST"])
def cadastrar_vegetal():
    if not exigir_login():
        return redirect(url_for("login"))

    nome = request.form.get("nome", "").strip()
    data_compra = request.form.get("data_compra") or None
    data_validade = request.form.get("data_validade") or None
    quantidade = request.form.get("quantidade", "").strip()
    estado = request.form.get("estado", "Bom").strip()

    if not nome or not quantidade:
        flash("Preencha o nome e a quantidade.", "erro")
        return redirect(url_for("listar_vegetais"))

    try:
        quantidade = int(quantidade)

        if quantidade <= 0:
            flash("A quantidade deve ser maior que zero.", "erro")
            return redirect(url_for("listar_vegetais"))

        executar(
            """
            INSERT INTO vegetais
                (id_usuario, nome, data_compra, data_validade, quantidade, estado)
            VALUES (%s, %s, %s, %s, %s, %s)
             """,
            (
            session["id_usuario"],
            nome,
            data_compra,
            data_validade,
            quantidade,
            estado
            )
        )
        

        flash("Vegetal cadastrado com sucesso!", "sucesso")

    except ValueError:
        flash("Informe uma quantidade numérica válida.", "erro")

    except Error as erro:
        print("Erro ao cadastrar vegetal:", erro)
        flash("Não foi possível cadastrar o vegetal.", "erro")

    return redirect(url_for("listar_vegetais"))


# =====================================================
# EDITAR VEGETAL
# =====================================================

@app.route("/vegetais/<int:id_vegetal>/editar", methods=["POST"])
def editar_vegetal(id_vegetal):
    if not exigir_login():
        return redirect(url_for("login"))

    nome = request.form.get("nome", "").strip()
    data_compra = request.form.get("data_compra") or None
    data_validade = request.form.get("data_validade") or None
    quantidade = request.form.get("quantidade", "").strip()
    estado = request.form.get("estado", "").strip()

    if not nome or not quantidade:
        flash("Preencha o nome e a quantidade.", "erro")
        return redirect(url_for("listar_vegetais"))

    try:
        quantidade = int(quantidade)

        if quantidade < 0:
            flash("A quantidade não pode ser negativa.", "erro")
            return redirect(url_for("listar_vegetais"))

        executar(
            """
            UPDATE vegetais
            SET nome = %s,
                data_compra = %s,
                data_validade = %s,
                quantidade = %s,
                estado = %s
            WHERE id_vegetal = %s
            AND id_usuario = %s
            """,
            (
                nome,
                data_compra,
                data_validade,
                quantidade,
                estado,
                id_vegetal,
                session["id_usuario"]
            )
        )

        flash("Vegetal atualizado com sucesso!", "sucesso")

    except ValueError:
        flash("Informe uma quantidade numérica válida.", "erro")

    except Error as erro:
        print("Erro ao editar vegetal:", erro)
        flash("Não foi possível atualizar o vegetal.", "erro")

    return redirect(url_for("listar_vegetais"))


# =====================================================
# EXCLUIR VEGETAL
# =====================================================

@app.route("/vegetais/<int:id_vegetal>/excluir", methods=["POST"])
def excluir_vegetal(id_vegetal):
    if not exigir_login():
        return redirect(url_for("login"))

    try:
        vegetal = consultar_um(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
            """,
            (id_vegetal,)
        )

        if not vegetal:
            flash("Vegetal não encontrado.", "erro")
            return redirect(url_for("listar_vegetais"))

        desperdicios = consultar_um(
            """
            SELECT id_desperdicio
            FROM desperdicios
            WHERE id_vegetal = %s
            LIMIT 1
            """,
            (id_vegetal,)
        )

        if desperdicios:
            # Preserva os registros de desperdício ligados
            # ao vegetal pela chave estrangeira.
            executar(
                """
                UPDATE vegetais
                SET quantidade = 0, estado = 'Removido'
                WHERE id_vegetal = %s
                """,
                (id_vegetal,)
            )
        else:
            executar(
                """
                DELETE FROM vegetais
                WHERE id_vegetal = %s
                """,
                (id_vegetal,)
            )

        flash("Vegetal removido com sucesso!", "sucesso")

    except Error as erro:
        print("Erro ao excluir vegetal:", erro)
        flash("Não foi possível excluir o vegetal.", "erro")

    return redirect(url_for("listar_vegetais"))


# =====================================================
# APROVEITAR VEGETAL OU REGISTRAR DESPERDÍCIO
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
            """,
            (id_vegetal,)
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

        if validade >= date.today():
            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0, estado = 'Aproveitado'
                WHERE id_vegetal = %s
                """,
                (id_vegetal,)
            )

            conexao.commit()
            flash("Vegetal marcado como aproveitado!", "sucesso")

        else:
            cursor.execute(
                """
                INSERT INTO desperdicios
                    (id_vegetal, motivo, quantidade_perdida, data_perda)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    id_vegetal,
                    "Passou da validade",
                    vegetal["quantidade"],
                    date.today()
                )
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0, estado = 'Estragado'
                WHERE id_vegetal = %s
                """,
                (id_vegetal,)
            )

            conexao.commit()
            flash("Vegetal vencido registrado como desperdício.", "sucesso")

    except Error as erro:
        if conexao is not None and conexao.is_connected():
            conexao.rollback()

        print("Erro ao aproveitar vegetal:", erro)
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
# INICIAR A APLICAÇÃO
# =====================================================


# =====================================================
# API JSON PARA O PAINEL HTML
# =====================================================
def api_exigir_login():
    if "id_usuario" not in session:
        return jsonify({"erro": "Faça login novamente."}), 401
    return None


@app.route("/api/usuarios", methods=["GET"])
def api_listar_usuarios():
    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        usuarios = consultar_todos("""
            SELECT id_usuario, nome, email
            FROM usuario
            ORDER BY nome ASC
        """)

        return jsonify([
            {
                "id": usuario["id_usuario"],
                "nome": usuario["nome"],
                "email": usuario["email"]
            }
            for usuario in usuarios
        ])

    except Error as erro:
        print("Erro ao listar usuários:", erro)
        return jsonify({
            "erro": "Não foi possível carregar os usuários."
        }), 500




@app.route("/api/vegetais", methods=["GET"])
def api_listar_vegetais():
    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    try:
        registros = consultar_todos(
            """
            SELECT id_vegetal, nome, categoria, data_compra,
                   data_validade, quantidade, estado
            FROM vegetais
            WHERE id_usuario = %s
              AND quantidade > 0
            ORDER BY data_validade ASC
            """,
            (session["id_usuario"],)
        )

        resultado = []

        for item in registros:
            resultado.append({
                "id": item["id_vegetal"],
                "nome": item["nome"],
                "categoria": item["categoria"] or "",
                "dataCompra": (
                    item["data_compra"].isoformat()
                    if item["data_compra"] else ""
                ),
                "dataValidade": (
                    item["data_validade"].isoformat()
                    if item["data_validade"] else ""
                ),
                "quantidade": item["quantidade"],
                "estado": item["estado"] or "Bom"
            })

        return jsonify(resultado)

    except Error as erro:
        print("Erro na API ao listar vegetais:", erro)
        return jsonify({
            "erro": "Não foi possível consultar o banco de dados."
        }), 500





@app.route("/api/vegetais", methods=["POST"])
def api_cadastrar_vegetal():
    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    dados = request.get_json(silent=True) or {}

    nome = str(dados.get("nome", "")).strip()
    categoria = str(dados.get("categoria", "")).strip()
    data_compra = dados.get("dataCompra") or None
    data_validade = dados.get("dataValidade") or None
    estado = str(dados.get("estado", "Bom")).strip() or "Bom"

    try:
        quantidade = int(dados.get("quantidade", 0))

        if not nome or not categoria or quantidade <= 0:
            return jsonify({
                "erro": "Preencha nome, categoria e quantidade maior que zero."
            }), 400

        executar(
            """
            INSERT INTO vegetais
                (id_usuario, nome, categoria, data_compra,
                 data_validade, quantidade, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["id_usuario"],
                nome,
                categoria,
                data_compra,
                data_validade,
                quantidade,
                estado
            )
        )

        return jsonify({
            "mensagem": "Vegetal cadastrado com sucesso!"
        }), 201

    except (ValueError, TypeError):
        return jsonify({
            "erro": "A quantidade precisa ser um número inteiro válido."
        }), 400

    except Error as erro:
        print("Erro na API ao cadastrar vegetal:", erro)
        return jsonify({
            "erro": "Não foi possível cadastrar o vegetal."
        }), 500



@app.route("/api/vegetais/<int:id_vegetal>", methods=["PUT"])
def api_editar_vegetal(id_vegetal):
    bloqueio = api_exigir_login()
    if bloqueio:
        return bloqueio

    dados = request.get_json(silent=True) or {}
    nome = str(dados.get("nome", "")).strip()
    data_compra = dados.get("dataCompra") or None
    data_validade = dados.get("dataValidade") or None
    estado = str(dados.get("estado", "Bom")).strip() or "Bom"

    try:
        quantidade = int(dados.get("quantidade", 0))

        if not nome or quantidade < 0:
            return jsonify({
                "erro": "Informe nome e quantidade igual ou maior que zero."
            }), 400

        existente = consultar_um(
            """
            SELECT id_vegetal
            FROM vegetais
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (id_vegetal, session["id_usuario"])
        )

        if not existente:
            return jsonify({"erro": "Vegetal não encontrado."}), 404

        executar(
            """
            UPDATE vegetais
            SET nome = %s,
                data_compra = %s,
                data_validade = %s,
                quantidade = %s,
                estado = %s
            WHERE id_vegetal = %s
              AND id_usuario = %s
            """,
            (
                nome,
                data_compra,
                data_validade,
                quantidade,
                estado,
                id_vegetal,
                session["id_usuario"]
            )
        )

        return jsonify({"mensagem": "Vegetal atualizado com sucesso!"})

    except (ValueError, TypeError):
        return jsonify({
            "erro": "A quantidade precisa ser um número inteiro válido."
        }), 400

    except Error as erro:
        print("Erro na API ao editar vegetal:", erro)
        return jsonify({
            "erro": "Não foi possível atualizar o vegetal."
        }), 500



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
            return jsonify({"erro": "Vegetal não encontrado."}), 404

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
                SET quantidade = 0, estado = 'Removido'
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

        print("Erro na API ao excluir vegetal:", erro)

        return jsonify({
            "erro": "Não foi possível remover o vegetal."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()


@app.route("/api/vegetais/<int:id_vegetal>/aproveitar", methods=["POST"])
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
            return jsonify({"erro": "Vegetal não encontrado."}), 404

        if not vegetal["quantidade"] or vegetal["quantidade"] <= 0:
            return jsonify({
                "erro": "Não há quantidade disponível desse vegetal."
            }), 400

        if vegetal["data_validade"] is None:
            return jsonify({
                "erro": "Cadastre a data de validade antes de continuar."
            }), 400

        quantidade = vegetal["quantidade"]

        if vegetal["data_validade"] >= date.today():

            cursor.execute(
                """
                INSERT INTO aproveitamentos
                    (id_vegetal, quantidade_aproveitada, data_aproveitamento)
                VALUES (%s, %s, %s)
                """,
                (id_vegetal, quantidade, date.today())
            )

            cursor.execute(
                """
                UPDATE vegetais
                SET quantidade = 0, estado = 'Aproveitado'
                WHERE id_vegetal = %s
                  AND id_usuario = %s
                """,
                (id_vegetal, session["id_usuario"])
            )

            mensagem = "Vegetal marcado como aproveitado!"

        else:
            cursor.execute(
                """
                INSERT INTO desperdicios
                    (id_vegetal, motivo, quantidade_perdida, data_perda)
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
                SET quantidade = 0, estado = 'Estragado'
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

        print("Erro na API ao aproveitar vegetal:", erro)

        return jsonify({
            "erro": "Não foi possível processar o vegetal."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if conexao is not None and conexao.is_connected():
            conexao.close()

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
            INNER JOIN vegetais v
                ON a.id_vegetal = v.id_vegetal
            WHERE v.id_usuario = %s
            """,
            (usuario,)
        )

        desperdicio = consultar_um(
            """
            SELECT COALESCE(SUM(d.quantidade_perdida), 0) AS total
            FROM desperdicios d
            INNER JOIN vegetais v
                ON d.id_vegetal = v.id_vegetal
            WHERE v.id_usuario = %s
            """,
            (usuario,)
        )

        total_aproveitado = int(aproveitamento["total"])
        total_desperdicado = int(desperdicio["total"])
        total_registrado = total_aproveitado + total_desperdicado

        percentual = (
            round((total_aproveitado / total_registrado) * 100, 1)
            if total_registrado > 0 else 0
        )

        return jsonify({
            "totalAproveitados": total_aproveitado,
            "totalEstragados": total_desperdicado,
            "totalRegistrado": total_registrado,
            "percentualAproveitamento": percentual
        })

    except Error as erro:
        print("Erro ao consultar impacto:", erro)
        return jsonify({
            "erro": "Não foi possível carregar os dados do impacto."
        }), 500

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
                    if item["data_perda"] else ""
                )
            })

        return jsonify(resultado)

    except Error as erro:
        print("Erro ao listar desperdícios:", erro)
        return jsonify({
            "erro": "Não foi possível consultar os desperdícios."
        }), 500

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

        # Não revelar se o e-mail está cadastrado.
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

    # Verificar validade do token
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

    # Verificar se o usuário existe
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

    # Abrir página
    if request.method == "GET":
        return render_template("redefinir_senha.html")

    # Receber nova senha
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

    # Salvar nova senha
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
        return redirect(url_for("redefinir_senha", token=token))


@app.route('/teste-email')
def teste_email():

    try:
        mensagem = Message(
            subject='Teste do Alerta Vegetal',
            recipients=['enzo.barbado@escola.pr.gov.br'],
            body='Olá! Teste de envio do Alerta Vegetal!'
        )

        mail.send(mensagem)

        return 'E-mail enviado com sucesso!'

    except Exception as erro:
        print("ERRO AO ENVIAR EMAIL:", repr(erro))
        return f"Erro ao enviar e-mail: {erro}", 500

if __name__ == "__main__":
    app.run(debug=True)
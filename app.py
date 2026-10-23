
from flask import (
    Flask, render_template, request,
    redirect, session, flash, url_for
)
from datetime import date, timedelta

app = Flask(__name__)
app.secret_key = "chave-temporaria-teste-escolar"

# Modo de teste: os dados ficam na memória.
# O MySQL ainda não está conectado.
MODO_TESTE = True


def data_relativa(dias):
    return (date.today() + timedelta(days=dias)).isoformat()


vegetais_teste = [
    {
        "id_vegetal": 1,
        "nome": "Alface Crespa",
        "categoria": "Verduras",
        "data_compra": data_relativa(-2),
        "data_validade": data_relativa(1),
        "quantidade": 2,
        "estado": "Bom"
    },
    {
        "id_vegetal": 2,
        "nome": "Tomate Italiano",
        "categoria": "Legumes",
        "data_compra": data_relativa(-3),
        "data_validade": data_relativa(4),
        "quantidade": 6,
        "estado": "Bom"
    },
    {
        "id_vegetal": 3,
        "nome": "Cenoura Orgânica",
        "categoria": "Legumes",
        "data_compra": data_relativa(-1),
        "data_validade": data_relativa(10),
        "quantidade": 1,
        "estado": "Bom"
    }
]

total_aproveitados = 12
total_estragados = 3


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/login/autenticar", methods=["POST"])
def autenticar():
    email = request.form.get("email", "").strip()
    senha = request.form.get("senha", "")

    # Credenciais provisórias para testar as telas.
    if email == "teste@alertavegetal.com" and senha == "123456":
        session.clear()
        session["id_usuario"] = 1
        session["nome"] = "Usuário de Teste"
        session["perfil"] = "Usuário"
        return redirect(url_for("listar_vegetais"))

    flash("E-mail ou senha incorretos.", "erro")
    return redirect(url_for("login"))


def exigir_login():
    if "id_usuario" not in session:
        return redirect(url_for("login"))
    return None



@app.route("/vegetais")
def listar_vegetais():
    if "id_usuario" not in session:
        return redirect("/login")

    busca = request.args.get("busca", "").strip().lower()

    filtrados = [
        v for v in vegetais_teste
        if busca in v["nome"].lower()
    ]

    return render_template(
        "vegetais.html",
        vegetais=filtrados,
        nome_usuario=session.get("nome"),
        busca=busca
    )



@app.route("/vegetais/cadastrar", methods=["POST"])
def cadastrar_vegetal():
    resposta = exigir_login()
    if resposta:
        return resposta

    nome = request.form.get("nome", "").strip()
    categoria = request.form.get("categoria", "Outros")
    compra = request.form.get("data_compra", "")
    validade = request.form.get("data_validade", "")
    quantidade_texto = request.form.get("quantidade", "1")

    try:
        quantidade = int(quantidade_texto)
        data_compra = date.fromisoformat(compra)
        data_validade = date.fromisoformat(validade)

        if not nome or quantidade < 1 or data_validade < data_compra:
            raise ValueError

    except (ValueError, TypeError):
        flash("Confira o nome, as datas e a quantidade.", "erro")
        return redirect(url_for("listar_vegetais"))

    novo_id = max(
        (v["id_vegetal"] for v in vegetais_teste),
        default=0
    ) + 1

    vegetais_teste.append({
        "id_vegetal": novo_id,
        "nome": nome,
        "categoria": categoria,
        "data_compra": compra,
        "data_validade": validade,
        "quantidade": quantidade,
        "estado": "Bom"
    })

    flash("Alimento cadastrado com sucesso!", "sucesso")
    return redirect(url_for("listar_vegetais"))


@app.route("/vegetais/<int:id_vegetal>/editar", methods=["POST"])
def editar_vegetal(id_vegetal):
    resposta = exigir_login()
    if resposta:
        return resposta

    vegetal = next(
        (v for v in vegetais_teste if v["id_vegetal"] == id_vegetal),
        None
    )

    if vegetal is None:
        return "Vegetal não encontrado.", 404

    nome = request.form.get("nome", "").strip()
    categoria = request.form.get("categoria", vegetal.get("categoria", "Outros"))
    compra = request.form.get("data_compra", "")
    validade = request.form.get("data_validade", "")

    try:
        quantidade = int(request.form.get("quantidade", "1"))
        data_compra = date.fromisoformat(compra)
        data_validade = date.fromisoformat(validade)

        if not nome or quantidade < 1 or data_validade < data_compra:
            raise ValueError

    except (ValueError, TypeError):
        flash("Confira os dados informados.", "erro")
        return redirect(url_for("listar_vegetais"))

    vegetal.update({
        "nome": nome,
        "categoria": categoria,
        "data_compra": compra,
        "data_validade": validade,
        "quantidade": quantidade,
        "estado": "Bom"
    })

    flash("Alimento atualizado!", "sucesso")
    return redirect(url_for("listar_vegetais"))


@app.route("/vegetais/<int:id_vegetal>/excluir", methods=["POST"])
def excluir_vegetal(id_vegetal):
    resposta = exigir_login()
    if resposta:
        return resposta

    vegetais_teste[:] = [
        v for v in vegetais_teste
        if v["id_vegetal"] != id_vegetal
    ]

    flash("Alimento excluído.", "sucesso")
    return redirect(url_for("listar_vegetais"))


@app.route("/vegetais/<int:id_vegetal>/aproveitar", methods=["POST"])
def aproveitar_vegetal(id_vegetal):
    global total_aproveitados, total_estragados

    resposta = exigir_login()
    if resposta:
        return resposta

    vegetal = next(
        (v for v in vegetais_teste if v["id_vegetal"] == id_vegetal),
        None
    )

    if vegetal is None:
        flash("Alimento não encontrado.", "erro")
        return redirect(url_for("listar_vegetais"))

    validade = date.fromisoformat(vegetal["data_validade"])

    if validade >= date.today():
        total_aproveitados += 1
        flash("Alimento marcado como aproveitado!", "sucesso")
    else:
        total_estragados += 1
        flash("Alimento vencido removido da lista.", "erro")

    vegetais_teste.remove(vegetal)
    return redirect(url_for("listar_vegetais"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)

import streamlit as st
import sqlite3
import os
import textwrap
import hashlib
import base64
from datetime import date
from PIL import Image, ImageDraw, ImageFont

# Caminhos seguros na mesma pasta do app.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAPAS_DIR = os.path.join(BASE_DIR, "capas")
FONTES_DIR = os.path.join(BASE_DIR, "fontes")
DB_PATH = os.path.join(BASE_DIR, "filmes.db")
os.makedirs(CAPAS_DIR, exist_ok=True)
os.makedirs(FONTES_DIR, exist_ok=True)

st.set_page_config(page_title="MYMovie", layout="wide")

FONTES_DISPONIVEIS = {
    "Arial (Moderna)": ["arial.ttf", "Arial.ttf"],
    "Times New Roman (Clássica)": ["times.ttf", "Times New Roman.ttf"],
    "Georgia (Elegante)": ["georgia.ttf", "Georgia.ttf"],
    "Verdana (Limpa)": ["verdana.ttf", "Verdana.ttf"],
    "Courier New (Máquina)": ["cour.ttf", "Courier New.ttf"],
    "Impact (Cinema)": ["impact.ttf", "Impact.ttf"],
    "Comic Sans (Descontraída)": ["comic.ttf", "Comic Sans MS.ttf"],
}

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS utilizadores (
        username TEXT PRIMARY KEY,
        password_hash TEXT NOT NULL
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS filmes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titulo TEXT NOT NULL,
        avaliacao INTEGER DEFAULT 0,
        comentario TEXT,
        caminho_capa TEXT,
        data_publicacao TEXT,
        data_visto TEXT,
        visto INTEGER DEFAULT 1,
        favorito INTEGER DEFAULT 0,
        cor_capa TEXT DEFAULT '#1E3A8A',
        fonte_capa TEXT DEFAULT 'Arial (Moderna)',
        tamanho_fonte INTEGER DEFAULT 28,
        utilizador TEXT DEFAULT ''
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS comentarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filme_id INTEGER NOT NULL,
        texto TEXT NOT NULL,
        data_comentario TEXT NOT NULL,
        FOREIGN KEY (filme_id) REFERENCES filmes(id) ON DELETE CASCADE
    )
""")

colunas_bd = [c[1] for c in cursor.execute("PRAGMA table_info(filmes)").fetchall()]
novas_colunas = [
    ("data_publicacao", "TEXT DEFAULT ''"),
    ("data_visto", "TEXT DEFAULT ''"),
    ("visto", "INTEGER DEFAULT 1"),
    ("favorito", "INTEGER DEFAULT 0"),
    ("cor_capa", "TEXT DEFAULT '#1E3A8A'"),
    ("fonte_capa", "TEXT DEFAULT 'Arial (Moderna)'"),
    ("tamanho_fonte", "INTEGER DEFAULT 28"),
    ("utilizador", "TEXT DEFAULT ''"),
]
for nome_col, definicao in novas_colunas:
    if nome_col not in colunas_bd:
        cursor.execute(f"ALTER TABLE filmes ADD COLUMN {nome_col} {definicao}")

antigos = cursor.execute(
    "SELECT id, comentario, data_visto FROM filmes WHERE comentario IS NOT NULL AND TRIM(comentario) != ''"
).fetchall()
for id_antigo, txt_antigo, data_antiga in antigos:
    ja_tem = cursor.execute("SELECT 1 FROM comentarios WHERE filme_id=?", (id_antigo,)).fetchone()
    if not ja_tem:
        data_c = data_antiga if data_antiga else str(date.today())
        cursor.execute(
            "INSERT INTO comentarios (filme_id, texto, data_comentario) VALUES (?, ?, ?)",
            (id_antigo, txt_antigo.strip(), data_c)
        )
        cursor.execute("UPDATE filmes SET comentario='' WHERE id=?", (id_antigo,))

conn.commit()

if "mostrar_form" not in st.session_state:
    st.session_state.mostrar_form = False
if "utilizador_atual" not in st.session_state:
    st.session_state.utilizador_atual = None


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def obter_imagem_base64(caminho):
    if os.path.exists(caminho):
        with open(caminho, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return ""


def cor_texto_contraste(hex_cor):
    try:
        hex_cor = (hex_cor or "#1E3A8A").lstrip("#")
        r, g, b = tuple(int(hex_cor[i:i+2], 16) for i in (0, 2, 4))
        luminancia = (0.299 * r + 0.587 * g + 0.114 * b)
        return "#FFFFFF" if luminancia < 150 else "#111111"
    except Exception:
        return "#FFFFFF"


def carregar_fonte(nome_fonte, tamanho=28):
    nomes = FONTES_DISPONIVEIS.get(nome_fonte, ["arial.ttf"])
    nomes_lower = [n.lower() for n in nomes]
    candidatos = []

    # 1. Procura na pasta fontes/ ignorando maiúsculas/minúsculas (ideal para Linux)
    if os.path.isdir(FONTES_DIR):
        for arq in os.listdir(FONTES_DIR):
            if arq.lower() in nomes_lower:
                candidatos.append(os.path.join(FONTES_DIR, arq))

    # 2. Procura caminhos exatos (local + raiz + sistema)
    for n in nomes:
        candidatos.append(os.path.join(FONTES_DIR, n))
        candidatos.append(os.path.join(BASE_DIR, n))
        candidatos.append(n)

    candidatos += [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for ficheiro in candidatos:
        try:
            return ImageFont.truetype(ficheiro, size=int(tamanho))
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=int(tamanho))
    except TypeError:
        return ImageFont.load_default()


def extrair_ano(valor):
    texto = str(valor or "").strip()
    return texto[:4] if len(texto) >= 4 else texto


def gerar_capa(titulo, cor_fundo, nome_fonte, nome_ficheiro, ano_pub="", tamanho_fonte=28):
    largura, altura = 300, 450
    img = Image.new("RGB", (largura, altura), cor_fundo or "#1E3A8A")
    draw = ImageDraw.Draw(img)
    cor_texto = cor_texto_contraste(cor_fundo)

    m = 18
    draw.rectangle([m, m, largura - m, altura - m], outline=cor_texto, width=2)

    tam = int(tamanho_fonte or 28)
    fonte_titulo = carregar_fonte(nome_fonte, tamanho=tam)
    largura_wrap = max(7, int(14 * (28 / tam)))
    linhas = textwrap.wrap((titulo or "FILME").upper(), width=largura_wrap)
    texto = "\n".join(linhas)

    caixa = draw.multiline_textbbox((0, 0), texto, font=fonte_titulo, align="center", spacing=10)
    x = (largura - (caixa[2] - caixa[0])) / 2
    y = (altura - (caixa[3] - caixa[1])) / 2 - 15
    draw.multiline_text((x, y), texto, fill=cor_texto, font=fonte_titulo, align="center", spacing=10)

    ano_str = extrair_ano(ano_pub)
    if ano_str:
        fonte_ano = carregar_fonte(nome_fonte, tamanho=18)
        caixa_a = draw.textbbox((0, 0), ano_str, font=fonte_ano)
        x_a = (largura - (caixa_a[2] - caixa_a[0])) / 2
        y_a = altura - m - 34
        draw.text((x_a, y_a), ano_str, fill=cor_texto, font=fonte_ano)

    caminho_final = os.path.join(CAPAS_DIR, nome_ficheiro)
    img.save(caminho_final)
    return caminho_final


def mostrar_grelha_filmes(lista_filmes, prefixo, user):
    if not lista_filmes:
        st.info("Ainda não há filmes nesta categoria. Clica em '➕ Adicionar Novo Filme' para começar!")
        return

    colunas = st.columns(4)
    for i, filme in enumerate(lista_filmes):
        id_f, titulo, av, com, capa, data_p, data_v, visto, fav, cor, fonte, tam_f = filme
        cor_atual = cor if cor else "#1E3A8A"
        lista_fontes = list(FONTES_DISPONIVEIS.keys())
        fonte_atual = fonte if fonte in FONTES_DISPONIVEIS else "Arial (Moderna)"
        tam_atual = int(tam_f) if tam_f else 28
        ano_mostrado = extrair_ano(data_p)

        caminho_img = capa
        if capa and not os.path.isabs(capa):
            caminho_img = os.path.join(BASE_DIR, capa)

        with colunas[i % 4]:
            with st.container(border=True):
                if caminho_img and os.path.exists(caminho_img):
                    st.image(caminho_img, use_container_width=True)
                st.markdown(f"**{titulo}**")
                if ano_mostrado:
                    st.caption(f"Ano: {ano_mostrado}")

                if visto:
                    if data_v:
                        st.caption(f"Visto em: {data_v}")
                    etiqueta = " | ❤️ Favorito" if fav else ""
                    st.markdown(f"Avaliação: {int(av or 0)}/5{etiqueta}")

                    lista_com = cursor.execute(
                        "SELECT id, texto, data_comentario FROM comentarios WHERE filme_id=? ORDER BY id DESC",
                        (id_f,)
                    ).fetchall()
                    for id_c, txt_c, data_c in lista_com:
                        st.caption(f"{data_c}:")
                        st.write(txt_c)

                    with st.expander("Adicionar comentário"):
                        novo_com = st.text_area("Novo comentário", key=f"ncom_{prefixo}_{id_f}")
                        if st.button("Guardar comentário", key=f"scom_{prefixo}_{id_f}", type="primary", use_container_width=True):
                            if novo_com.strip():
                                cursor.execute(
                                    "INSERT INTO comentarios (filme_id, texto, data_comentario) VALUES (?, ?, ?)",
                                    (id_f, novo_com.strip(), str(date.today()))
                                )
                                conn.commit()
                                st.rerun()
                            else:
                                st.warning("Escreve um comentário antes de guardar.")
                else:
                    st.caption("Quero ver")

                with st.expander("Editar Capa"):
                    nova_cor = st.color_picker("Nova cor", value=cor_atual, key=f"cor_{prefixo}_{id_f}")
                    idx_f = lista_fontes.index(fonte_atual)
                    nova_fnt = st.selectbox("Nova fonte", lista_fontes, index=idx_f, key=f"fnt_{prefixo}_{id_f}")
                    novo_tam = st.slider("Tamanho do título", 16, 48, tam_atual, key=f"tam_{prefixo}_{id_f}")
                    if st.button("Aplicar", key=f"sav_{prefixo}_{id_f}", type="primary", use_container_width=True):
                        nome_arq = os.path.basename(capa) if capa else f"{user}_filme_{id_f}.png"
                        novo_cam = gerar_capa(titulo, nova_cor, nova_fnt, nome_arq, ano_mostrado, novo_tam)
                        cursor.execute(
                            """
                            UPDATE filmes
                            SET cor_capa=?, fonte_capa=?, tamanho_fonte=?, caminho_capa=?
                            WHERE id=? AND LOWER(utilizador)=LOWER(?)
                            """,
                            (nova_cor, nova_fnt, novo_tam, novo_cam, id_f, user)
                        )
                        conn.commit()
                        st.rerun()

                if visto == 0:
                    with st.expander("Marcar como Visto"):
                        n_data_v = st.date_input("Quando viste?", value=date.today(), key=f"dv_{prefixo}_{id_f}")
                        n_av = st.slider("Avaliação", 1, 5, 4, key=f"av_{prefixo}_{id_f}")
                        n_com = st.text_area("Comentário", key=f"com_{prefixo}_{id_f}")
                        if st.button("Confirmar", key=f"conf_{prefixo}_{id_f}", type="primary", use_container_width=True):
                            cursor.execute(
                                """
                                UPDATE filmes
                                SET visto=1, data_visto=?, avaliacao=?
                                WHERE id=? AND LOWER(utilizador)=LOWER(?)
                                """,
                                (str(n_data_v), n_av, id_f, user)
                            )
                            if n_com.strip():
                                cursor.execute(
                                    "INSERT INTO comentarios (filme_id, texto, data_comentario) VALUES (?, ?, ?)",
                                    (id_f, n_com.strip(), str(date.today()))
                                )
                            conn.commit()
                            st.rerun()
                else:
                    if fav == 0:
                        if st.button("❤️ Adicionar aos Favoritos", key=f"addf_{prefixo}_{id_f}", use_container_width=True):
                            cursor.execute(
                                "UPDATE filmes SET favorito=1 WHERE id=? AND LOWER(utilizador)=LOWER(?)",
                                (id_f, user)
                            )
                            conn.commit()
                            st.rerun()
                    else:
                        if st.button("Remover dos Favoritos", key=f"remf_{prefixo}_{id_f}", use_container_width=True):
                            cursor.execute(
                                "UPDATE filmes SET favorito=0 WHERE id=? AND LOWER(utilizador)=LOWER(?)",
                                (id_f, user)
                            )
                            conn.commit()
                            st.rerun()

                if st.button("Apagar", key=f"del_{prefixo}_{id_f}", use_container_width=True):
                    cursor.execute("DELETE FROM comentarios WHERE filme_id=?", (id_f,))
                    cursor.execute("DELETE FROM filmes WHERE id=? AND LOWER(utilizador)=LOWER(?)", (id_f, user))
                    conn.commit()
                    st.rerun()


# --- ECRÃ DE LOGIN / REGISTO ---
if st.session_state.utilizador_atual is None:
    st.title("MYMovie")
    st.write("Inicia sessão ou cria uma conta para acederes apenas aos teus próprios filmes.")

    aba_login, aba_registo = st.tabs(["Iniciar Sessão", "Criar Conta"])

    with aba_login:
        l_user = st.text_input("Nome de utilizador", key="login_user").strip()
        l_pass = st.text_input("Palavra-passe", type="password", key="login_pass")
        if st.button("Entrar", type="primary", key="btn_entrar"):
            if not l_user or not l_pass:
                st.warning("Preenche o nome de utilizador e a palavra-passe.")
            else:
                res = cursor.execute(
                    "SELECT username, password_hash FROM utilizadores WHERE LOWER(username)=LOWER(?)",
                    (l_user,)
                ).fetchone()
                if res and res[1] == hash_password(l_pass):
                    st.session_state.utilizador_atual = res[0]
                    cursor.execute(
                        "UPDATE filmes SET utilizador=? WHERE utilizador IS NULL OR TRIM(utilizador)=''",
                        (res[0],)
                    )
                    conn.commit()
                    st.rerun()
                else:
                    st.error("Utilizador ou palavra-passe incorretos.")

    with aba_registo:
        r_user = st.text_input("Escolhe um nome de utilizador", key="reg_user").strip()
        r_pass = st.text_input("Escolhe uma palavra-passe", type="password", key="reg_pass")
        r_pass2 = st.text_input("Confirma a palavra-passe", type="password", key="reg_pass2")
        if st.button("Criar Conta", type="primary", key="btn_registar"):
            if not r_user or not r_pass:
                st.warning("Preenche todos os campos.")
            elif r_pass != r_pass2:
                st.error("As palavras-passe não coincidem.")
            else:
                existe = cursor.execute(
                    "SELECT 1 FROM utilizadores WHERE LOWER(username)=LOWER(?)",
                    (r_user,)
                ).fetchone()
                if existe:
                    st.error("Esse nome de utilizador já existe.")
                else:
                    cursor.execute(
                        "INSERT INTO utilizadores (username, password_hash) VALUES (?, ?)",
                        (r_user, hash_password(r_pass))
                    )
                    conn.commit()
                    st.session_state.utilizador_atual = r_user
                    st.rerun()
else:
    # --- APLICAÇÃO PRINCIPAL ---
    user_atual = st.session_state.utilizador_atual

    img_b64 = ""
    mime_type = "image/jpeg"
    for nome_img, mime in [
        ("fundo_topo.jpg", "image/jpeg"),
        ("fundo_topo.jpg.jpg", "image/jpeg"),
        ("fundo_topo.jpeg", "image/jpeg"),
        ("fundo_topo.jpeg.jpg", "image/jpeg"),
        ("fundo_topo.png", "image/png"),
        ("fundo_topo.webp", "image/webp"),
    ]:
        caminho_teste = os.path.join(BASE_DIR, nome_img)
        if os.path.exists(caminho_teste):
            img_b64 = obter_imagem_base64(caminho_teste)
            mime_type = mime
            break

    if img_b64:
        st.markdown(
            f"""
            <style>
            .st-key-cabecalho_topo {{
                background-image: linear-gradient(rgba(0, 0, 0, 0.45), rgba(0, 0, 0, 0.45)),
                                  url("data:{mime_type};base64,{img_b64}");
                background-size: cover;
                background-position: center;
                padding: 1.5rem 2rem;
                border-radius: 12px;
                margin-bottom: 1rem;
            }}
            .st-key-cabecalho_topo h1,
            .st-key-cabecalho_topo p,
            .st-key-cabecalho_topo span {{
                color: #FFFFFF !important;
            }}
            .st-key-btn_sair button {{
                background-color: rgba(0, 0, 0, 0.65) !important;
                border: 1px solid #FFFFFF !important;
                color: #FFFFFF !important;
            }}
            .st-key-btn_sair button:hover {{
                background-color: #DC2626 !important;
                border-color: #DC2626 !important;
            }}
            </style>
            """,
            unsafe_allow_html=True
        )
    else:
        st.error(f"Imagem não encontrada em: {BASE_DIR}")

    with st.container(key="cabecalho_topo"):
        col_titulo, col_user = st.columns([4, 1])
        with col_titulo:
            st.title("MYMovie")
        with col_user:
            st.write("")
            st.caption(f"Conta: **{user_atual}**")
            if st.button("Sair", key="btn_sair", use_container_width=True):
                st.session_state.utilizador_atual = None
                st.session_state.mostrar_form = False
                st.rerun()

        txt_btn = "✖ Fechar formulário" if st.session_state.mostrar_form else "➕ Adicionar Novo Filme"
        if st.button(txt_btn, type="primary", use_container_width=True):
            st.session_state.mostrar_form = not st.session_state.mostrar_form
            st.rerun()

    if st.session_state.mostrar_form:
        with st.form("form_novo_filme", border=True):
            st.subheader("Adicionar Novo Filme")
            titulo = st.text_input("Título do filme")

            c1, c2, c3, c4 = st.columns(4)
            with c1:
                cor_capa = st.color_picker("Cor da capa", value="#1E3A8A")
            with c2:
                fonte_capa = st.selectbox("Fonte do título", list(FONTES_DISPONIVEIS.keys()))
            with c3:
                tamanho_capa = st.slider("Tamanho do título", 16, 48, 28)
            with c4:
                ano_atual = date.today().year
                ano_pub = st.number_input(
                    "Ano de publicação",
                    min_value=1888,
                    max_value=ano_atual + 5,
                    value=ano_atual,
                    step=1
                )

            cat = st.radio("Categoria", ["Filmes Vistos", "Quero Ver"], horizontal=True)
            data_visto = st.date_input("Quando viste o filme? (ignorado se for 'Quero Ver')", value=date.today())
            av = st.slider("Avaliação (ignorado se for 'Quero Ver')", 1, 5, 4)
            com = st.text_area("Comentário (opcional)")

            submetido = st.form_submit_button("Guardar filme", type="primary", use_container_width=True)
            if submetido:
                if not titulo.strip():
                    st.warning("Por favor, escreve o título do filme.")
                else:
                    visto = 1 if cat == "Filmes Vistos" else 0
                    dv_str = str(data_visto) if visto == 1 else ""
                    av_final = av if visto == 1 else 0
                    ano_str = str(int(ano_pub))
                    limpo_user = "".join(c for c in user_atual if c.isalnum() or c == "_") or "user"
                    limpo = "".join(c for c in titulo if c.isalnum() or c in (" ", "_")).strip() or "filme"
                    nome_arq = f"{limpo_user}_{limpo.replace(' ', '_')}_{ano_str}.png"
                    caminho = gerar_capa(titulo.strip(), cor_capa, fonte_capa, nome_arq, ano_str, tamanho_capa)

                    cursor.execute(
                        """
                        INSERT INTO filmes
                        (titulo, avaliacao, comentario, caminho_capa, data_publicacao,
                         data_visto, visto, favorito, cor_capa, fonte_capa, tamanho_fonte, utilizador)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (titulo.strip(), av_final, "", caminho, ano_str, dv_str, visto, 0, cor_capa, fonte_capa, tamanho_capa, user_atual)
                    )
                    novo_id = cursor.lastrowid
                    if visto == 1 and com.strip():
                        cursor.execute(
                            "INSERT INTO comentarios (filme_id, texto, data_comentario) VALUES (?, ?, ?)",
                            (novo_id, com.strip(), str(date.today()))
                        )
                    conn.commit()
                    st.session_state.mostrar_form = False
                    st.rerun()

    st.divider()

    cols_sql = (
        "id, titulo, avaliacao, comentario, caminho_capa, "
        "data_publicacao, data_visto, visto, favorito, cor_capa, fonte_capa, tamanho_fonte"
    )
    vistos = cursor.execute(
        f"SELECT {cols_sql} FROM filmes WHERE LOWER(utilizador)=LOWER(?) AND visto=1 ORDER BY id DESC",
        (user_atual,)
    ).fetchall()
    favoritos = cursor.execute(
        f"SELECT {cols_sql} FROM filmes WHERE LOWER(utilizador)=LOWER(?) AND favorito=1 ORDER BY id DESC",
        (user_atual,)
    ).fetchall()
    quero_ver = cursor.execute(
        f"SELECT {cols_sql} FROM filmes WHERE LOWER(utilizador)=LOWER(?) AND visto=0 ORDER BY id DESC",
        (user_atual,)
    ).fetchall()

    aba_v, aba_f, aba_q = st.tabs([
        f"Filmes Vistos ({len(vistos)})",
        f"❤️ Favoritos ({len(favoritos)})",
        f"Quero Ver ({len(quero_ver)})"
    ])

    with aba_v:
        mostrar_grelha_filmes(vistos, "vistos", user_atual)

    with aba_f:
        mostrar_grelha_filmes(favoritos, "fav", user_atual)

    with aba_q:
        mostrar_grelha_filmes(quero_ver, "quero_ver", user_atual)

    # Linha de diagnóstico (podes apagar depois de confirmar que está tudo certo)
    st.divider()
    arquivos_fontes = os.listdir(FONTES_DIR) if os.path.isdir(FONTES_DIR) else []
    st.caption(f"Fontes detetadas em `{FONTES_DIR}`: {arquivos_fontes}")

import streamlit as st
import sqlite3
import os
import textwrap
from datetime import date
from PIL import Image, ImageDraw, ImageFont

# Garante que a base de dados e as capas ficam sempre na mesma pasta do app.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAPAS_DIR = os.path.join(BASE_DIR, "capas")
DB_PATH = os.path.join(BASE_DIR, "filmes.db")
os.makedirs(CAPAS_DIR, exist_ok=True)

st.set_page_config(page_title="Diário de Filmes", page_icon="🎬", layout="wide")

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
cursor = conn.cursor()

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
        fonte_capa TEXT DEFAULT 'Arial (Moderna)'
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
]
for nome_col, definicao in novas_colunas:
    if nome_col not in colunas_bd:
        cursor.execute(f"ALTER TABLE filmes ADD COLUMN {nome_col} {definicao}")
conn.commit()

if "mostrar_form" not in st.session_state:
    st.session_state.mostrar_form = False


def cor_texto_contraste(hex_cor):
    try:
        hex_cor = (hex_cor or "#1E3A8A").lstrip("#")
        r, g, b = tuple(int(hex_cor[i:i+2], 16) for i in (0, 2, 4))
        luminancia = (0.299 * r + 0.587 * g + 0.114 * b)
        return "#FFFFFF" if luminancia < 150 else "#111111"
    except Exception:
        return "#FFFFFF"


def carregar_fonte(nome_fonte, tamanho=28):
    candidatos = FONTES_DISPONIVEIS.get(nome_fonte, ["arial.ttf"])
    for ficheiro in candidatos:
        try:
            return ImageFont.truetype(ficheiro, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def extrair_ano(valor):
    """Se um filme antigo tiver '2024-05-10', extrai apenas '2024'."""
    texto = str(valor or "").strip()
    return texto[:4] if len(texto) >= 4 else texto


def gerar_capa(titulo, cor_fundo, nome_fonte, nome_ficheiro, ano_pub=""):
    largura, altura = 300, 450
    img = Image.new("RGB", (largura, altura), cor_fundo or "#1E3A8A")
    draw = ImageDraw.Draw(img)
    cor_texto = cor_texto_contraste(cor_fundo)

    m = 18
    draw.rectangle([m, m, largura - m, altura - m], outline=cor_texto, width=2)

    fonte_titulo = carregar_fonte(nome_fonte, tamanho=28)
    linhas = textwrap.wrap((titulo or "FILME").upper(), width=14)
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


def mostrar_grelha_filmes(lista_filmes, prefixo):
    if not lista_filmes:
        st.info("Ainda não há filmes nesta categoria.")
        return

    colunas = st.columns(4)
    for i, filme in enumerate(lista_filmes):
        id_f, titulo, av, com, capa, data_p, data_v, visto, fav, cor, fonte = filme
        cor_atual = cor if cor else "#1E3A8A"
        lista_fontes = list(FONTES_DISPONIVEIS.keys())
        fonte_atual = fonte if fonte in FONTES_DISPONIVEIS else "Arial (Moderna)"
        ano_mostrado = extrair_ano(data_p)

        caminho_img = capa
        if capa and not os.path.isabs(capa):
            caminho_img = os.path.join(BASE_DIR, capa)

        with colunas[i % 4]:
            with st.container(border=True):
                if caminho_img and os.path.exists(caminho_img):
                    st.image(caminho_img, width="stretch")
                st.markdown(f"**{titulo}**")
                if ano_mostrado:
                    st.caption(f"Ano: {ano_mostrado}")

                if visto:
                    if data_v:
                        st.caption(f"Visto em: {data_v}")
                    etiqueta = " ❤️ Favorito" if fav else ""
                    st.markdown("⭐" * int(av or 0) + f" ({av}/5){etiqueta}")
                    if com:
                        st.write(com)
                else:
                    st.caption("📌 Quero ver")

                with st.expander("🎨 Editar Capa"):
                    k_cor = f"cor_{prefixo}_{id_f}"
                    k_fnt = f"fnt_{prefixo}_{id_f}"
                    k_sav = f"sav_{prefixo}_{id_f}"
                    nova_cor = st.color_picker("Nova cor", value=cor_atual, key=k_cor)
                    idx_f = lista_fontes.index(fonte_atual)
                    nova_fnt = st.selectbox("Nova fonte", lista_fontes, index=idx_f, key=k_fnt)
                    if st.button("Aplicar", key=k_sav, type="primary", width="stretch"):
                        nome_arq = os.path.basename(capa) if capa else f"filme_{id_f}.png"
                        novo_cam = gerar_capa(titulo, nova_cor, nova_fnt, nome_arq, ano_mostrado)
                        cursor.execute(
                            "UPDATE filmes SET cor_capa=?, fonte_capa=?, caminho_capa=? WHERE id=?",
                            (nova_cor, nova_fnt, novo_cam, id_f)
                        )
                        conn.commit()
                        st.rerun()

                if visto == 0:
                    with st.expander("✅ Marcar como Visto"):
                        n_data_v = st.date_input("Quando viste?", value=date.today(), key=f"dv_{prefixo}_{id_f}")
                        n_av = st.slider("Avaliação", 1, 5, 4, key=f"av_{prefixo}_{id_f}")
                        n_com = st.text_area("Comentário", key=f"com_{prefixo}_{id_f}")
                        k_conf = f"conf_{prefixo}_{id_f}"
                        if st.button("Confirmar", key=k_conf, type="primary", width="stretch"):
                            cursor.execute(
                                "UPDATE filmes SET visto=1, data_visto=?, avaliacao=?, comentario=? WHERE id=?",
                                (str(n_data_v), n_av, n_com, id_f)
                            )
                            conn.commit()
                            st.rerun()
                else:
                    if fav == 0:
                        k_add = f"addf_{prefixo}_{id_f}"
                        if st.button("❤️ Adicionar aos Favoritos", key=k_add, width="stretch"):
                            cursor.execute("UPDATE filmes SET favorito=1 WHERE id=?", (id_f,))
                            conn.commit()
                            st.rerun()
                    else:
                        k_rem = f"remf_{prefixo}_{id_f}"
                        if st.button("💔 Remover dos Favoritos", key=k_rem, width="stretch"):
                            cursor.execute("UPDATE filmes SET favorito=0 WHERE id=?", (id_f,))
                            conn.commit()
                            st.rerun()

                k_del = f"del_{prefixo}_{id_f}"
                if st.button("🗑️ Apagar", key=k_del, width="stretch"):
                    cursor.execute("DELETE FROM filmes WHERE id=?", (id_f,))
                    conn.commit()
                    st.rerun()


col_titulo, col_botao = st.columns([8, 1])
with col_titulo:
    st.title("🎬 O Meu Diário de Filmes")
with col_botao:
    st.write("")
    txt_btn = "✖️" if st.session_state.mostrar_form else "➕"
    if st.button(txt_btn, help="Adicionar novo filme", type="primary", width="stretch"):
        st.session_state.mostrar_form = not st.session_state.mostrar_form
        st.rerun()

if st.session_state.mostrar_form:
    with st.container(border=True):
        st.subheader("➕ Adicionar Novo Filme")
        titulo = st.text_input("Título do filme")

        c1, c2, c3 = st.columns(3)
        with c1:
            cor_capa = st.color_picker("Cor da capa", value="#1E3A8A")
        with c2:
            fonte_capa = st.selectbox("Fonte do título", list(FONTES_DISPONIVEIS.keys()))
        with c3:
            ano_atual = date.today().year
            ano_pub = st.number_input(
                "Ano de publicação",
                min_value=1888,
                max_value=ano_atual + 5,
                value=ano_atual,
                step=1
            )

        cat = st.radio("Categoria", ["Filmes Vistos", "Quero Ver"], horizontal=True)

        if cat == "Filmes Vistos":
            data_visto = st.date_input("Quando viste o filme?", value=date.today())
            av = st.slider("Avaliação (estrelas)", 1, 5, 4)
            com = st.text_area("Comentário")
        else:
            data_visto = ""
            av = 0
            com = ""
            st.caption("ℹ️ A data em que viste, avaliação e comentário ficam disponíveis ao marcar como visto.")

        if st.button("Guardar filme", type="primary", width="stretch"):
            if not titulo:
                st.warning("Por favor, escreve o título do filme.")
            else:
                visto = 1 if cat == "Filmes Vistos" else 0
                dv_str = str(data_visto) if visto == 1 else ""
                ano_str = str(int(ano_pub))
                limpo = "".join(c for c in titulo if c.isalnum() or c in (" ", "_")).strip()
                nome_arq = f"{limpo.replace(' ', '_')}_{ano_str}.png"
                caminho = gerar_capa(titulo, cor_capa, fonte_capa, nome_arq, ano_str)

                cursor.execute(
                    """
                    INSERT INTO filmes
                    (titulo, avaliacao, comentario, caminho_capa, data_publicacao,
                     data_visto, visto, favorito, cor_capa, fonte_capa)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (titulo, av, com, caminho, ano_str, dv_str, visto, 0, cor_capa, fonte_capa)
                )
                conn.commit()
                st.session_state.mostrar_form = False
                st.rerun()

cols_sql = (
    "id, titulo, avaliacao, comentario, caminho_capa, "
    "data_publicacao, data_visto, visto, favorito, cor_capa, fonte_capa"
)
vistos = cursor.execute(f"SELECT {cols_sql} FROM filmes WHERE visto=1 ORDER BY id DESC").fetchall()
favoritos = cursor.execute(f"SELECT {cols_sql} FROM filmes WHERE favorito=1 ORDER BY id DESC").fetchall()
quero_ver = cursor.execute(f"SELECT {cols_sql} FROM filmes WHERE visto=0 ORDER BY id DESC").fetchall()

aba_v, aba_f, aba_q = st.tabs([
    f"✅ Filmes Vistos ({len(vistos)})",
    f"❤️ Favoritos ({len(favoritos)})",
    f"📌 Quero Ver ({len(quero_ver)})"
])

with aba_v:
    mostrar_grelha_filmes(vistos, "vistos")

with aba_f:
    mostrar_grelha_filmes(favoritos, "fav")

with aba_q:
    mostrar_grelha_filmes(quero_ver, "quero_ver")

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import gspread
from google.oauth2.service_account import Credentials
from gspread_dataframe import set_with_dataframe, get_as_dataframe
from google import genai
from google.genai import types
from PIL import Image
import json
import time

# 1. LAYOUT ANALÍTICO MOBILE-FIRST (ESTILO ENGENHARIA / BI)
st.set_page_config(page_title="ProScout Analytics", layout="centered", page_icon="📐")

# --- ESTILIZAÇÃO VISUAL (Light Analytical / High Contrast) ---
st.markdown("""
    <style>
    .stApp {
        background-color: #F1F5F9;
        color: #0F172A;
    }
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #CBD5E1;
    }
    section[data-testid="stSidebar"] * {
        color: #0F172A;
    }
    h1, h2, h3, h4, h5, p, label, span {
        color: #0F172A;
    }
    div[data-testid="metric-container"] {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        padding: 10px 12px;
        border-radius: 8px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
        border-top: 3px solid #1D4ED8;
    }
    div[data-testid="metric-container"] label {
        color: #475569 !important;
        font-weight: 700;
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    div[data-testid="metric-container"] div {
        color: #0F172A !important;
        font-size: 1.3rem !important;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
    }
    div[data-testid="stExpander"] {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
    }
    div[data-testid="stExpander"] summary {
        color: #0F172A !important;
        font-weight: 600;
    }
    .eng-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-left: 5px solid #1D4ED8;
        border-radius: 8px;
        padding: 14px 16px;
        margin: 8px 0 14px 0;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.07);
    }
    .eng-card-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        padding-bottom: 10px;
        margin-bottom: 10px;
        border-bottom: 1px solid #E2E8F0;
    }
    .eng-name {
        font-size: 1.15rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
    }
    .eng-meta {
        font-size: 0.8rem;
        color: #475569;
        margin-top: 2px;
        font-family: monospace;
    }
    .eng-ovr-box {
        background-color: #EFF6FF;
        border: 1px solid #93C5FD;
        color: #1D4ED8;
        font-weight: 800;
        font-size: 1.2rem;
        padding: 6px 12px;
        border-radius: 8px;
        text-align: center;
        min-width: 64px;
        font-variant-numeric: tabular-nums;
    }
    .eng-ovr-sub {
        display: block;
        font-size: 0.62rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        color: #1E40AF;
    }
    .eng-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
    }
    .eng-cell {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 6px;
        padding: 7px 9px;
    }
    .eng-cell-label {
        font-size: 0.68rem;
        color: #475569;
        text-transform: uppercase;
        font-weight: 700;
    }
    .eng-cell-val {
        font-size: 0.92rem;
        font-weight: 700;
        color: #0F172A;
        margin-top: 2px;
        font-variant-numeric: tabular-nums;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
    }
    .stTabs [data-baseweb="tab"] {
        color: #334155;
        font-weight: 600;
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        padding-left: 0.85rem;
        padding-right: 0.85rem;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# CONEXÃO E GESTÃO DO GOOGLE SHEETS
# ==========================================
@st.cache_resource
def get_gspread_client():
    try:
        raw_creds = st.secrets["google_credentials"]
        creds_dict = json.loads(raw_creds) if isinstance(raw_creds, str) else dict(raw_creds)
        if "private_key" in creds_dict and isinstance(creds_dict["private_key"], str):
            creds_dict["private_key"] = (
                creds_dict["private_key"]
                .replace("\r\n", "\n")
                .replace("\\n", "\n")
                .strip()
            )
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        return gspread.authorize(creds)
    except Exception as e:
        st.error(f"Erro nas credenciais: {e}")
        return None

def get_or_create_worksheet(sheet_name, rows=100, cols=20):
    client = get_gspread_client()
    if not client:
        return None
    sh = client.open("Database_Scout")
    try:
        return sh.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        return sh.add_worksheet(title=sheet_name, rows=str(rows), cols=str(cols))

def carregar_aba(aba_nome, colunas_padrao=None):
    try:
        ws = get_or_create_worksheet(aba_nome)
        if not ws:
            return pd.DataFrame(columns=colunas_padrao or [])
        df = get_as_dataframe(ws, evaluate_formulas=True)
        df = df.dropna(how='all').dropna(axis=1, how='all')
        if df.empty:
            return pd.DataFrame(columns=colunas_padrao or [])
        if colunas_padrao:
            for col in colunas_padrao:
                if col not in df.columns:
                    df[col] = 0
        return df
    except Exception:
        return pd.DataFrame(columns=colunas_padrao or [])

def salvar_aba(aba_nome, df_novo):
    try:
        ws = get_or_create_worksheet(aba_nome)
        if ws:
            ws.clear()
            set_with_dataframe(ws, df_novo)
            return True
    except Exception:
        return False
    return False

# --- EXTRAÇÃO DE DADOS POR FOTO (API GEMINI COM RETRY E FALLBACK) ---
def extrair_dados_jogador_imagem(img: Image.Image, lista_posicoes: list, lista_atributos: list):
    if "GEMINI_API_KEY" not in st.secrets:
        return None, "Chave GEMINI_API_KEY não encontrada em st.secrets."

    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    prompt = f"""
    Você é um extrator preciso de dados de jogadores de futebol a partir de prints ou fotos de telas de jogo (ex.: EA FC / FIFA).
    Analise a imagem e retorne APENAS um objeto JSON válido com as chaves abaixo que conseguir identificar com segurança.
    Não invente valores: se um campo não estiver visível na imagem, omita-o ou use null.

    Chaves permitidas:
    - "Nome": string
    - "Posição": string (deve ser exatamente uma destas: {lista_posicoes})
    - "Idade": inteiro
    - "OVR": inteiro (overall atual)
    - "Potencial": inteiro
    - "Valor (€M)": número float (em milhões de euros)
    - "Salário (€k/mês)": número float (em milhares de euros por mês)
    - "Gols": inteiro
    - "Assistências": inteiro
    - "Jogos": inteiro
    - "Jogos sem sofrer gols": inteiro
    - "Cartões Amarelos": inteiro
    - "Cartões Vermelhos": inteiro
    - "Atributos": objeto JSON onde as chaves são somente nomes desta lista: {lista_atributos} e os valores são inteiros de 0 a 99.
    """

    modelos_fallback = [
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
    ]

    ultimo_erro = None
    for modelo in modelos_fallback:
        for tentativa in range(2):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=[prompt, img],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.0
                    )
                )
                texto = (response.text or "").strip()
                if texto:
                    return json.loads(texto), None
            except Exception as e:
                ultimo_erro = e
                msg = str(e)
                transitorio = any(
                    cod in msg for cod in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "500", "INTERNAL")
                )
                if "404" in msg or "NOT_FOUND" in msg:
                    break
                if transitorio:
                    if tentativa == 0:
                        time.sleep(1.5)
                        continue
                    break
                return None, f"Erro ao ler imagem com Gemini ({modelo}): {e}"

    return None, f"Modelos temporariamente indisponíveis (503/cota). Último erro: {ultimo_erro}"

# --- ESTATÍSTICAS MANTIDAS ---
COLS_ESTATISTICAS_BASE = [
    'Gols', 'Assistências', 'Jogos', 'Jogos sem sofrer gols',
    'Cartões Amarelos', 'Cartões Vermelhos'
]
METRICAS_RANKING = COLS_ESTATISTICAS_BASE + ['Participações em Gols']

COLS_JOGADORES_NOVAS = COLS_ESTATISTICAS_BASE + [
    'Participações em Gols', 'OVR Inicial', 'Salário (€k/mês)'
]
COLS_ANTIGAS_REMOVIDAS = ['Chutes Certos', 'Passes Certos', 'Desarmes', 'Clean Sheets']

def calcular_participacoes(df):
    if df.empty:
        return df
    for col in COLS_ESTATISTICAS_BASE:
        if col not in df.columns:
            df[col] = 0
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)
    df['Participações em Gols'] = df['Gols'] + df['Assistências']
    return df

# --- CARREGAMENTO DOS DADOS ---
df_atual = carregar_aba("Jogadores", COLS_JOGADORES_NOVAS)
if not df_atual.empty:
    df_atual = df_atual.drop(columns=COLS_ANTIGAS_REMOVIDAS, errors='ignore')
    df_atual = calcular_participacoes(df_atual)
    df_atual['Nome'] = df_atual['Nome'].fillna('').astype(str).str.strip()
    df_atual['Status'] = df_atual['Status'].fillna('Meu Elenco').astype(str).str.strip()
    df_atual['Posição'] = df_atual['Posição'].fillna('').astype(str).str.strip()
    df_atual['OVR'] = pd.to_numeric(df_atual['OVR'], errors='coerce').fillna(70)
    df_atual['OVR Inicial'] = pd.to_numeric(df_atual['OVR Inicial'], errors='coerce')
    df_atual['OVR Inicial'] = df_atual['OVR Inicial'].where(df_atual['OVR Inicial'] > 0, df_atual['OVR'])
    df_atual['Salário (€k/mês)'] = pd.to_numeric(df_atual['Salário (€k/mês)'], errors='coerce').fillna(0.0)
    df_atual['Evolução'] = (df_atual['OVR'] - df_atual['OVR Inicial']).astype(int)

COLS_METAS = ['ID', 'Prazo', 'Temporada', 'Categoria', 'Meta', 'Status', 'Progresso (%)']
df_metas = carregar_aba("Metas", COLS_METAS)

COLS_FIN = ['Categoria', 'Tipo', 'Descrição', 'Valor (€M)', 'Temporada']
df_fin = carregar_aba("Financeiro", COLS_FIN)

COLS_ESCALACAO = ['Esquema', 'Slot', 'Atleta']
df_escalacao_salva = carregar_aba("Escalacao", COLS_ESCALACAO)

# --- CONFIGURAÇÕES TÁTICAS ---
SUGESTOES_POSICAO = {
    "Goleiro": ["Reflexo", "Elasticidade", "Saída de Gol", "Posicionamento", "Jogo com os Pés", "Comunicação"],
    "Zagueiro": ["Posicionamento", "Força", "Impulsão", "Cabeceio", "Divididas", "Desarme"],
    "Lateral Direito": ["Velocidade", "Cruzamento", "Resistência", "Desarme", "Drible", "Passe Curto"],
    "Lateral Esquerdo": ["Velocidade", "Cruzamento", "Resistência", "Desarme", "Drible", "Passe Curto"],
    "Volante": ["Desarme", "Interceptação", "Resistência", "Passe Curto", "Força", "Posicionamento"],
    "Meia Central": ["Visão", "Passe", "Controle de Bola", "Resistência", "Interceptação", "Agilidade"],
    "Meia Direito": ["Velocidade", "Cruzamento", "Passe", "Visão", "Controle de Bola", "Resistência"],
    "Meia Esquerdo": ["Velocidade", "Cruzamento", "Passe", "Visão", "Controle de Bola", "Resistência"],
    "Meia Atacante": ["Visão", "Passe", "Drible", "Agilidade", "Finalização", "Controle de Bola"],
    "Ponta Direito": ["Velocidade", "Drible", "Agilidade", "Cruzamento", "Finalização", "Controle de Bola"],
    "Ponta Esquerdo": ["Velocidade", "Drible", "Agilidade", "Cruzamento", "Finalização", "Controle de Bola"],
    "Centroavante": ["Finalização", "Posicionamento", "Força", "Cabeceio", "Impulsão", "Controle de Bola"]
}
TODOS_ATRIBUTOS = list(set(
    [item for sublist in SUGESTOES_POSICAO.values() for item in sublist] +
    ["Resistência", "Interceptação", "Divididas", "Passe Curto", "Drible", "Cruzamento"]
))

ESTILOS_TATICOS = {
    "Gegenpressing": ["Resistência", "Agilidade", "Divididas", "Velocidade", "Interceptação"],
    "Tiki-Taka": ["Passe", "Visão", "Controle de Bola", "Passe Curto", "Posicionamento"],
    "Goleiro Líbero": ["Jogo com os Pés", "Passe Curto", "Visão", "Posicionamento", "Saída de Gol"],
    "Jogo de Pontas": ["Velocidade", "Cruzamento", "Drible", "Agilidade", "Finalização"],
    "Jogo Direto": ["Força", "Impulsão", "Cabeceio", "Passe", "Finalização"],
    "Contra-Ataque": ["Velocidade", "Agilidade", "Finalização", "Drible", "Visão"]
}

FUNCOES_TATICAS = {
    "Goleiro": {"Goleiro Tradicional": ["Reflexo", "Elasticidade", "Posicionamento", "Comunicação"], "Goleiro Líbero": ["Jogo com os Pés", "Saída de Gol", "Visão", "Passe Curto"]},
    "Zagueiro": {"Zagueiro Raiz": ["Força", "Divididas", "Desarme", "Cabeceio"], "Zagueiro Construtor": ["Passe Curto", "Visão", "Controle de Bola", "Posicionamento"]},
    "Lateral Direito": {"Ala Ofensivo": ["Velocidade", "Cruzamento", "Drible", "Resistência", "Agilidade"], "Lateral Defensivo": ["Desarme", "Posicionamento", "Força", "Interceptação"]},
    "Lateral Esquerdo": {"Ala Ofensivo": ["Velocidade", "Cruzamento", "Drible", "Resistência", "Agilidade"], "Lateral Defensivo": ["Desarme", "Posicionamento", "Força", "Interceptação"]},
    "Volante": {"Cão de Guarda": ["Desarme", "Interceptação", "Força", "Posicionamento"], "Segundo Volante": ["Resistência", "Passe Curto", "Divididas", "Visão"], "Armador Recuado": ["Visão", "Passe", "Controle de Bola", "Posicionamento"]},
    "Meia Central": {"Box-to-Box": ["Resistência", "Velocidade", "Divididas", "Finalização"], "Armador Central": ["Visão", "Passe", "Controle de Bola", "Drible", "Passe Curto"], "Meia Recuperador": ["Desarme", "Interceptação", "Resistência", "Posicionamento"]},
    "Meia Direito": {"Meia Aberto": ["Velocidade", "Cruzamento", "Resistência", "Passe", "Controle de Bola"], "Armador Aberto": ["Visão", "Passe", "Drible", "Controle de Bola", "Agilidade"]},
    "Meia Esquerdo": {"Meia Aberto": ["Velocidade", "Cruzamento", "Resistência", "Passe", "Controle de Bola"], "Armador Aberto": ["Visão", "Passe", "Drible", "Controle de Bola", "Agilidade"]},
    "Meia Atacante": {"Camisa 10": ["Visão", "Passe", "Drible", "Controle de Bola", "Agilidade"], "Trequartista": ["Visão", "Passe", "Drible", "Finalização", "Posicionamento"], "Atacante Sombra": ["Finalização", "Posicionamento", "Velocidade", "Agilidade"]},
    "Ponta Direito": {"Ponta Clássico": ["Velocidade", "Cruzamento", "Drible", "Agilidade"], "Ponta Invertido": ["Velocidade", "Drible", "Finalização", "Agilidade", "Visão"]},
    "Ponta Esquerdo": {"Ponta Clássico": ["Velocidade", "Cruzamento", "Drible", "Agilidade"], "Ponta Invertido": ["Velocidade", "Drible", "Finalização", "Agilidade", "Visão"]},
    "Centroavante": {"Falso 9": ["Passe Curto", "Visão", "Controle de Bola", "Drible"], "Homem Alvo": ["Força", "Impulsão", "Cabeceio", "Posicionamento"], "Atacante Avançado": ["Velocidade", "Agilidade", "Finalização", "Posicionamento"], "Centroavante Fixo": ["Finalização", "Cabeceio", "Força", "Posicionamento"]}
}

# --- ESQUEMAS DO CAMPO TÁTICO ---
ESQUEMAS_TATICOS = {
    "4-3-3 Ofensivo": [
        {"slot": "GOL", "pos_alvo": ["Goleiro"], "setor": "Defesa", "x": 50, "y": 8},
        {"slot": "LD",  "pos_alvo": ["Lateral Direito"], "setor": "Defesa", "x": 84, "y": 24},
        {"slot": "ZAG D", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 63, "y": 20},
        {"slot": "ZAG E", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 37, "y": 20},
        {"slot": "LE",  "pos_alvo": ["Lateral Esquerdo"], "setor": "Defesa", "x": 16, "y": 24},
        {"slot": "VOL", "pos_alvo": ["Volante", "Meia Central"], "setor": "Meio-Campo", "x": 50, "y": 42},
        {"slot": "MC D", "pos_alvo": ["Meia Central", "Meia Atacante"], "setor": "Meio-Campo", "x": 70, "y": 55},
        {"slot": "MC E", "pos_alvo": ["Meia Central", "Meia Atacante"], "setor": "Meio-Campo", "x": 30, "y": 55},
        {"slot": "PD",  "pos_alvo": ["Ponta Direito", "Meia Direito"], "setor": "Ataque", "x": 82, "y": 76},
        {"slot": "CA",  "pos_alvo": ["Centroavante"], "setor": "Ataque", "x": 50, "y": 84},
        {"slot": "PE",  "pos_alvo": ["Ponta Esquerdo", "Meia Esquerdo"], "setor": "Ataque", "x": 18, "y": 76},
    ],
    "4-3-3 Contenção": [
        {"slot": "GOL", "pos_alvo": ["Goleiro"], "setor": "Defesa", "x": 50, "y": 8},
        {"slot": "LD",  "pos_alvo": ["Lateral Direito"], "setor": "Defesa", "x": 84, "y": 24},
        {"slot": "ZAG D", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 63, "y": 20},
        {"slot": "ZAG E", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 37, "y": 20},
        {"slot": "LE",  "pos_alvo": ["Lateral Esquerdo"], "setor": "Defesa", "x": 16, "y": 24},
        {"slot": "VOL D", "pos_alvo": ["Volante", "Meia Central"], "setor": "Meio-Campo", "x": 64, "y": 42},
        {"slot": "VOL E", "pos_alvo": ["Volante", "Meia Central"], "setor": "Meio-Campo", "x": 36, "y": 42},
        {"slot": "MEI", "pos_alvo": ["Meia Atacante", "Meia Central"], "setor": "Meio-Campo", "x": 50, "y": 60},
        {"slot": "PD",  "pos_alvo": ["Ponta Direito", "Meia Direito"], "setor": "Ataque", "x": 82, "y": 76},
        {"slot": "CA",  "pos_alvo": ["Centroavante"], "setor": "Ataque", "x": 50, "y": 84},
        {"slot": "PE",  "pos_alvo": ["Ponta Esquerdo", "Meia Esquerdo"], "setor": "Ataque", "x": 18, "y": 76},
    ],
    "4-2-3-1": [
        {"slot": "GOL", "pos_alvo": ["Goleiro"], "setor": "Defesa", "x": 50, "y": 8},
        {"slot": "LD",  "pos_alvo": ["Lateral Direito"], "setor": "Defesa", "x": 84, "y": 23},
        {"slot": "ZAG D", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 63, "y": 19},
        {"slot": "ZAG E", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 37, "y": 19},
        {"slot": "LE",  "pos_alvo": ["Lateral Esquerdo"], "setor": "Defesa", "x": 16, "y": 23},
        {"slot": "VOL D", "pos_alvo": ["Volante", "Meia Central"], "setor": "Meio-Campo", "x": 64, "y": 40},
        {"slot": "VOL E", "pos_alvo": ["Volante", "Meia Central"], "setor": "Meio-Campo", "x": 36, "y": 40},
        {"slot": "MD",  "pos_alvo": ["Ponta Direito", "Meia Direito"], "setor": "Meio-Campo", "x": 80, "y": 62},
        {"slot": "MEI", "pos_alvo": ["Meia Atacante", "Meia Central"], "setor": "Meio-Campo", "x": 50, "y": 62},
        {"slot": "ME",  "pos_alvo": ["Ponta Esquerdo", "Meia Esquerdo"], "setor": "Meio-Campo", "x": 20, "y": 62},
        {"slot": "CA",  "pos_alvo": ["Centroavante"], "setor": "Ataque", "x": 50, "y": 84},
    ],
    "4-4-2": [
        {"slot": "GOL", "pos_alvo": ["Goleiro"], "setor": "Defesa", "x": 50, "y": 8},
        {"slot": "LD",  "pos_alvo": ["Lateral Direito"], "setor": "Defesa", "x": 84, "y": 24},
        {"slot": "ZAG D", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 63, "y": 20},
        {"slot": "ZAG E", "pos_alvo": ["Zagueiro"], "setor": "Defesa", "x": 37, "y": 20},
        {"slot": "LE",  "pos_alvo": ["Lateral Esquerdo"], "setor": "Defesa", "x": 16, "y": 24},
        {"slot": "MD",  "pos_alvo": ["Meia Direito", "Ponta Direito"], "setor": "Meio-Campo", "x": 82, "y": 52},
        {"slot": "MC D", "pos_alvo": ["Meia Central", "Volante"], "setor": "Meio-Campo", "x": 62, "y": 48},
        {"slot": "MC E", "pos_alvo": ["Meia Central", "Volante"], "setor": "Meio-Campo", "x": 38, "y": 48},
        {"slot": "ME",  "pos_alvo": ["Meia Esquerdo", "Ponta Esquerdo"], "setor": "Meio-Campo", "x": 18, "y": 52},
        {"slot": "ATA D", "pos_alvo": ["Centroavante", "Meia Atacante"], "setor": "Ataque", "x": 64, "y": 80},
        {"slot": "ATA E", "pos_alvo": ["Centroavante", "Meia Atacante"], "setor": "Ataque", "x": 36, "y": 80},
    ]
}

def escalar_automatico(df_elenco, esquema_slots):
    usados = set()
    df_ord = df_elenco.sort_values(by='OVR', ascending=False)
    escalacao = []
    for item in esquema_slots:
        candidatos = df_ord[(df_ord['Posição'].isin(item['pos_alvo'])) & (~df_ord['Nome'].isin(usados))]
        improvisado = False
        if candidatos.empty:
            candidatos = df_ord[~df_ord['Nome'].isin(usados)]
            improvisado = True
        if not candidatos.empty:
            jog = candidatos.iloc[0]
            usados.add(jog['Nome'])
            escalacao.append({
                **item,
                'nome': jog['Nome'],
                'pos_real': jog['Posição'],
                'ovr': int(jog['OVR']),
                'amarelos': int(jog.get('Cartões Amarelos', 0)),
                'vermelhos': int(jog.get('Cartões Vermelhos', 0)),
                'improvisado': improvisado
            })
        else:
            escalacao.append({
                **item,
                'nome': 'Vago',
                'pos_real': '-',
                'ovr': 0,
                'amarelos': 0,
                'vermelhos': 0,
                'improvisado': True
            })
    return escalacao

def aplicar_escalacao_salva(df_elenco, escalacao_base, df_salva, esquema_sel):
    if df_salva.empty:
        return escalacao_base, False
    df_esq = df_salva[df_salva['Esquema'].astype(str).str.strip() == esquema_sel]
    if df_esq.empty:
        return escalacao_base, False
    mapa_salvo = dict(zip(
        df_esq['Slot'].astype(str).str.strip(),
        df_esq['Atleta'].astype(str).str.strip()
    ))
    nova_esc = []
    encontrou_algum = False
    for item in escalacao_base:
        atleta_salvo = mapa_salvo.get(item['slot'], '')
        match = df_elenco[df_elenco['Nome'] == atleta_salvo]
        if not match.empty:
            jog = match.iloc[0]
            encontrou_algum = True
            nova_esc.append({
                **item,
                'nome': jog['Nome'],
                'pos_real': jog['Posição'],
                'ovr': int(jog['OVR']),
                'amarelos': int(jog.get('Cartões Amarelos', 0)),
                'vermelhos': int(jog.get('Cartões Vermelhos', 0)),
                'improvisado': jog['Posição'] not in item['pos_alvo']
            })
        else:
            nova_esc.append(item)
    return nova_esc, encontrou_algum

def desenhar_campo_tatico(escalacao):
    fig = go.Figure()

    fig.add_shape(
        type="rect", x0=0, y0=0, x1=100, y1=100,
        fillcolor="#1E6B43", line=dict(color="#FFFFFF", width=2),
        layer="below"
    )
    for y_faixa in range(0, 100, 20):
        fig.add_shape(
            type="rect", x0=0, y0=y_faixa, x1=100, y1=y_faixa + 10,
            fillcolor="rgba(255,255,255,0.05)", line=dict(width=0),
            layer="below"
        )

    linhas_campo = [
        dict(type="line", x0=0, y0=50, x1=100, y1=50),
        dict(type="circle", x0=36, y0=40, x1=64, y1=60),
        dict(type="rect", x0=22, y0=0, x1=78, y1=16),
        dict(type="rect", x0=36, y0=0, x1=64, y1=6),
        dict(type="rect", x0=22, y0=84, x1=78, y1=100),
        dict(type="rect", x0=36, y0=94, x1=64, y1=100),
    ]
    for sh in linhas_campo:
        fig.add_shape(**sh, line=dict(color="rgba(255,255,255,0.8)", width=1.5), layer="below")

    xs = [float(p['x']) for p in escalacao]
    ys = [float(p['y']) for p in escalacao]
    cores = [
        "#DC2626" if p['vermelhos'] > 0 else ("#D97706" if (p['improvisado'] or p['amarelos'] >= 2) else "#1D4ED8")
        for p in escalacao
    ]
    textos_circulo = [str(p['ovr']) if p['ovr'] > 0 else "?" for p in escalacao]
    labels_abaixo = [
        f"<b>{p['slot']}</b> • {str(p['nome']).split()[-1] if p['nome'] != 'Vago' else 'Vago'}"
        for p in escalacao
    ]
    hovers = [
        f"{p['slot']} | {p['nome']} ({p['pos_real']})<br>OVR: {p['ovr']} | CA: {p['amarelos']} | CV: {p['vermelhos']}"
        for p in escalacao
    ]

    fig.add_trace(go.Scatter(
        x=xs, y=ys,
        mode="markers+text",
        marker=dict(size=34, color=cores, line=dict(color="#FFFFFF", width=2)),
        text=textos_circulo,
        textposition="middle center",
        textfont=dict(color="#FFFFFF", size=12),
        hovertext=hovers,
        hoverinfo="text",
        showlegend=False
    ))

    fig.add_trace(go.Scatter(
        x=xs, y=[y - 5.5 for y in ys],
        mode="text",
        text=labels_abaixo,
        textposition="bottom center",
        textfont=dict(color="#FFFFFF", size=10),
        hoverinfo="none",
        showlegend=False
    ))

    fig.update_layout(
        height=500,
        margin=dict(l=6, r=6, t=8, b=8),
        xaxis=dict(range=[0, 100], visible=False, fixedrange=True),
        yaxis=dict(range=[-6, 103], visible=False, fixedrange=True),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#1E6B43"
    )
    return fig

def obter_funcao_ideal(row):
    funcoes_possiveis = FUNCOES_TATICAS.get(row.get('Posição', ''), {})
    if not funcoes_possiveis:
        return "Polivalente", 0.0
    notas = {f: sum([row.get(a, 0) for a in atts]) / len(atts) for f, atts in funcoes_possiveis.items()}
    melhor_func, melhor_nota = sorted(notas.items(), key=lambda x: x[1], reverse=True)[0]
    return melhor_func, melhor_nota

def render_player_card(row):
    funcao_ideal, nota_func = obter_funcao_ideal(row)
    ovr = int(row.get('OVR', 70))
    ev = int(row.get('Evolução', 0))
    pot = int(row.get('Potencial', ovr))
    idade = int(row.get('Idade', 22))
    jogos = int(row.get('Jogos', 0))
    part = int(row.get('Participações em Gols', 0))
    valor = float(row.get('Valor (€M)', 0.0))
    salario = float(row.get('Salário (€k/mês)', 0.0))
    ev_txt = f"+{ev}" if ev > 0 else str(ev)

    st.markdown(f"""
        <div class="eng-card">
            <div class="eng-card-top">
                <div>
                    <div class="eng-name">{row.get('Nome', 'Atleta')}</div>
                    <div class="eng-meta">{row.get('Posição', '')} | {idade}a | {row.get('Status', 'Meu Elenco')}</div>
                </div>
                <div class="eng-ovr-box">
                    <span class="eng-ovr-sub">OVR</span>
                    {ovr}
                </div>
            </div>
            <div class="eng-grid">
                <div class="eng-cell">
                    <div class="eng-cell-label">Evolução</div>
                    <div class="eng-cell-val">{ev_txt} OVR</div>
                </div>
                <div class="eng-cell">
                    <div class="eng-cell-label">Potencial</div>
                    <div class="eng-cell-val">{pot}</div>
                </div>
                <div class="eng-cell">
                    <div class="eng-cell-label">Part. Gols</div>
                    <div class="eng-cell-val">{part} ({jogos}J)</div>
                </div>
                <div class="eng-cell">
                    <div class="eng-cell-label">Valor</div>
                    <div class="eng-cell-val">€ {valor:.1f}M</div>
                </div>
                <div class="eng-cell">
                    <div class="eng-cell-label">Salário/mês</div>
                    <div class="eng-cell-val">€ {salario:.0f}k</div>
                </div>
                <div class="eng-cell">
                    <div class="eng-cell-label">Função Ideal</div>
                    <div class="eng-cell-val">{funcao_ideal} ({nota_func:.0f})</div>
                </div>
            </div>
        </div>
    """, unsafe_allow_html=True)

# ==========================================
# MENU LATERAL
# ==========================================
st.sidebar.title("📐 ProScout Analytics")
st.sidebar.caption("Telemetria e Gestão de Carreira")
st.sidebar.markdown("---")
menu = st.sidebar.radio("Módulos:", [
    "🏠 Dashboard & Elenco",
    "🏆 Metas (1 a 5 Temp.)",
    "💰 Teto & Finanças",
    "📈 Evolução do Plantel",
    "🔍 Olheiros (Cadastro)",
    "🎯 Tática e Treino",
    "📊 Ranking da Temporada",
    "⚙️ Ajustes (Banco)"
])

# ==========================================
# PÁGINA 1: DASHBOARD & ELENCO
# ==========================================
if menu == "🏠 Dashboard & Elenco":
    st.subheader("Visão Geral do Clube")

    if not df_atual.empty and 'Status' in df_atual.columns:
        df_elenco = df_atual[df_atual['Status'] == 'Meu Elenco'].copy()
        if not df_elenco.empty:
            c1, c2 = st.columns(2)
            c1.metric("Atletas no Elenco", len(df_elenco))
            c2.metric("OVR Médio", f"{df_elenco['OVR'].mean():.1f}")

            c3, c4 = st.columns(2)
            c3.metric("Idade Média", f"{df_elenco['Idade'].mean():.1f} anos")
            c4.metric("Valor do Plantel", f"€ {df_elenco['Valor (€M)'].sum():.1f}M")

            folha_mensal = df_elenco['Salário (€k/mês)'].sum()
            maior_evolucao = df_elenco.sort_values(by='Evolução', ascending=False).iloc[0]
            c5, c6 = st.columns(2)
            c5.metric("Folha Mensal", f"€ {folha_mensal:.0f}k")
            c6.metric("Destaque Evolução", f"{maior_evolucao['Nome']}", f"+{int(maior_evolucao['Evolução'])} OVR")

            st.markdown("---")
            st.markdown("##### Força por Posição (OVR Médio)")
            ovr_pos = df_elenco.groupby('Posição', as_index=False)['OVR'].mean().sort_values('OVR', ascending=True)
            fig_pos = px.bar(ovr_pos, x='OVR', y='Posição', orientation='h', text_auto='.1f',
                             color='OVR', color_continuous_scale='Blues')
            fig_pos.update_layout(template="plotly_white", height=280, margin=dict(l=0, r=12, t=10, b=0),
                                  coloraxis_showscale=False, xaxis_range=[50, 99],
                                  paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_pos, use_container_width=True)

            if not df_metas.empty:
                concluidas = len(df_metas[df_metas['Status'] == 'Concluída'])
                st.progress(int((concluidas / len(df_metas)) * 100), text=f"Metas concluídas: {concluidas}/{len(df_metas)}")

            st.markdown("##### Elenco Principal")
            colunas_mobile = ['Nome', 'Posição', 'Jogos', 'OVR', 'Evolução', 'Participações em Gols']
            st.dataframe(
                df_elenco[colunas_mobile].sort_values(by='OVR', ascending=False),
                use_container_width=True, hide_index=True
            )
        else:
            st.info("Sem jogadores no elenco. Cadastre em 'Olheiros'.")
    else:
        st.info("Banco de dados vazio.")

# ==========================================
# PÁGINA 2: METAS (CURTO, TEMPORADA E 5 ANOS)
# ==========================================
elif menu == "🏆 Metas (1 a 5 Temp.)":
    st.subheader("Planejamento de Metas")

    tab_visao, tab_nova = st.tabs(["Acompanhar", "Nova Meta"])

    with tab_visao:
        if not df_metas.empty:
            filtro_prazo = st.selectbox("Filtrar por horizonte:", ["Todas", "Temporada Atual", "Curto Prazo (1-2 Temp.)", "Longo Prazo (3-5 Temp.)"])
            df_m_show = df_metas.copy()
            if filtro_prazo != "Todas":
                df_m_show = df_m_show[df_m_show['Prazo'] == filtro_prazo]

            total = len(df_m_show)
            conc = len(df_m_show[df_m_show['Status'] == 'Concluída'])
            prog_medio = pd.to_numeric(df_m_show['Progresso (%)'], errors='coerce').fillna(0).mean() if total > 0 else 0

            m1, m2 = st.columns(2)
            m1.metric("Metas Concluídas", f"{conc}/{total}")
            m2.metric("Progresso Médio", f"{prog_medio:.0f}%")

            for idx, row in df_m_show.iterrows():
                prog = int(pd.to_numeric(row.get('Progresso (%)', 0), errors='coerce') or 0)
                icone = "✅" if row['Status'] == 'Concluída' else ("🟡" if row['Status'] == 'Em Andamento' else "⚪")
                with st.expander(f"{icone} [{row['Temporada']}] {row['Meta']}"):
                    st.write(f"**Horizonte:** {row['Prazo']} | **Categoria:** {row['Categoria']}")
                    st.progress(max(0, min(100, prog)), text=f"{prog}%")
                    c_upd1, c_upd2 = st.columns(2)
                    novo_prog = c_upd1.number_input("Atualizar %", 0, 100, max(0, min(100, prog)), step=5, key=f"mp_{idx}")
                    novo_status = c_upd2.selectbox(
                        "Status", ["Pendente", "Em Andamento", "Concluída"],
                        index=["Pendente", "Em Andamento", "Concluída"].index(row['Status']) if row['Status'] in ["Pendente", "Em Andamento", "Concluída"] else 0,
                        key=f"ms_{idx}"
                    )
                    if st.button("Salvar Progresso", key=f"btn_m_{idx}", use_container_width=True):
                        df_metas.loc[idx, 'Progresso (%)'] = int(novo_prog)
                        df_metas.loc[idx, 'Status'] = "Concluída" if novo_prog == 100 else novo_status
                        if salvar_aba("Metas", df_metas):
                            st.success("Meta atualizada!")
                            st.rerun()
        else:
            st.info("Nenhuma meta cadastrada ainda. Crie sua primeira na aba 'Nova Meta'.")

    with tab_nova:
        prazo_in = st.selectbox("Horizonte da Meta:", ["Temporada Atual", "Curto Prazo (1-2 Temp.)", "Longo Prazo (3-5 Temp.)"])
        temp_in = st.selectbox("Temporada Alvo:", ["Temp 1", "Temp 2", "Temp 3", "Temp 4", "Temp 5"])
        cat_in = st.selectbox("Categoria:", ["Títulos/Esportivo", "Financeiro", "Base/Juventude", "Contratações", "Evolução de Elenco"])
        meta_txt = st.text_input("Descrição da Meta (ex: Vencer a Copa Nacional, Zerar dívida, 3 da base no titular)")
        prog_ini = st.number_input("Progresso Inicial (%)", 0, 100, 0, step=5)

        if st.button("Adicionar Meta", type="primary", use_container_width=True):
            if meta_txt.strip():
                novo_id = len(df_metas) + 1
                nova_meta = pd.DataFrame([{
                    'ID': novo_id,
                    'Prazo': prazo_in,
                    'Temporada': temp_in,
                    'Categoria': cat_in,
                    'Meta': meta_txt.strip(),
                    'Status': 'Concluída' if prog_ini == 100 else ('Em Andamento' if prog_ini > 0 else 'Pendente'),
                    'Progresso (%)': int(prog_ini)
                }])
                df_metas_novo = pd.concat([df_metas, nova_meta], ignore_index=True)
                if salvar_aba("Metas", df_metas_novo):
                    st.success("Meta salva no Google Sheets.")
                    st.rerun()
            else:
                st.warning("Escreva a descrição da meta.")

# ==========================================
# PÁGINA 3: TETO DE GASTOS & FINANÇAS
# ==========================================
elif menu == "💰 Teto & Finanças":
    st.subheader("Controle de Teto & Gastos")

    tab_painel, tab_lancar, tab_sim = st.tabs(["Painel do Teto", "Lançar Movimentação", "Simulador"])

    temp_sel = st.selectbox("Temporada de Referência:", ["Temp 1", "Temp 2", "Temp 3", "Temp 4", "Temp 5"], key="fin_temp_ref")
    df_f = df_fin[df_fin['Temporada'] == temp_sel].copy() if not df_fin.empty else pd.DataFrame(columns=COLS_FIN)

    if not df_f.empty:
        df_f['Valor (€M)'] = pd.to_numeric(df_f['Valor (€M)'], errors='coerce').fillna(0.0)
        teto_total = float(df_f[df_f['Tipo'] == 'Teto/Orçamento']['Valor (€M)'].sum())
        gastos_df = df_f[df_f['Tipo'] == 'Gasto']
        gasto_total = float(gastos_df['Valor (€M)'].sum())
        saldo = teto_total - gasto_total
    else:
        teto_total, gasto_total, saldo, gastos_df = 0.0, 0.0, 0.0, pd.DataFrame()

    with tab_painel:
        f1, f2 = st.columns(2)
        f1.metric("Teto Definido", f"€ {teto_total:.2f}M")
        f2.metric("Total Gasto", f"€ {gasto_total:.2f}M")
        st.metric("Saldo Disponível no Teto", f"€ {saldo:.2f}M", delta=f"{'Dentro' if saldo >= 0 else 'ESTOURADO'} do limite")

        if teto_total > 0:
            pct_uso = (gasto_total / teto_total) * 100
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=pct_uso,
                number={'suffix': "%", 'font': {'size': 28, 'color': '#0F172A'}},
                title={'text': "Uso do Teto da Temporada", 'font': {'color': '#334155', 'size': 14}},
                gauge={
                    'axis': {'range': [0, 120]},
                    'bar': {'color': "#DC2626" if pct_uso > 100 else ("#D97706" if pct_uso > 85 else "#0F766E")},
                    'steps': [
                        {'range': [0, 85], 'color': "#ECFDF5"},
                        {'range': [85, 100], 'color': "#FFFBEB"},
                        {'range': [100, 120], 'color': "#FEF2F2"}
                    ]
                }
            ))
            fig_gauge.update_layout(template="plotly_white", height=240, margin=dict(l=15, r=15, t=35, b=10), paper_bgcolor='#FFFFFF')
            st.plotly_chart(fig_gauge, use_container_width=True)

        if not gastos_df.empty:
            st.markdown("##### Gastos por Categoria (€M)")
            g_cat = gastos_df.groupby('Categoria', as_index=False)['Valor (€M)'].sum()
            fig_pie = px.pie(g_cat, values='Valor (€M)', names='Categoria', hole=0.5,
                             color_discrete_sequence=['#1D4ED8', '#0F766E', '#D97706', '#64748B'])
            fig_pie.update_layout(template="plotly_white", height=260, margin=dict(l=0, r=0, t=10, b=10), paper_bgcolor='#FFFFFF')
            st.plotly_chart(fig_pie, use_container_width=True)

            st.markdown("##### Histórico de Lançamentos")
            st.dataframe(df_f[['Categoria', 'Tipo', 'Descrição', 'Valor (€M)']], use_container_width=True, hide_index=True)
        else:
            st.info(f"Nenhum lançamento em {temp_sel}. Defina o teto e lance seus gastos na aba ao lado.")

    with tab_lancar:
        tipo_l = st.selectbox("Tipo:", ["Teto/Orçamento", "Gasto"])
        cat_l = st.selectbox("Categoria:", ["Salários (Anual)", "Luvas e Bônus", "Contratações", "Teto Geral"])
        temp_l = st.selectbox("Temporada do Lançamento:", ["Temp 1", "Temp 2", "Temp 3", "Temp 4", "Temp 5"], index=["Temp 1", "Temp 2", "Temp 3", "Temp 4", "Temp 5"].index(temp_sel))
        desc_l = st.text_input("Descrição (ex: Luvas de assinatura - Atacante)")
        val_l = st.number_input("Valor (€M)", min_value=0.0, step=0.5, value=1.0)

        if st.button("Registrar Finanças", type="primary", use_container_width=True):
            novo_l = pd.DataFrame([{
                'Categoria': cat_l, 'Tipo': tipo_l,
                'Descrição': desc_l or cat_l, 'Valor (€M)': val_l, 'Temporada': temp_l
            }])
            df_fin_novo = pd.concat([df_fin, novo_l], ignore_index=True)
            if salvar_aba("Financeiro", df_fin_novo):
                st.success("Lançamento registrado.")
                st.rerun()

    with tab_sim:
        modo_sim = st.radio("Modo da Simulação:", ["Contratação", "Renovação de Contrato"], horizontal=True)

        if modo_sim == "Contratação":
            st.markdown("##### Simulador de Impacto no Teto (Contratação)")
            alvo_nome = st.text_input("Nome do Reforço (opcional)", placeholder="Ex: Jogador Alvo")

            s1, s2 = st.columns(2)
            passe_m = s1.number_input("Passe / Transferência (€M)", min_value=0.0, step=0.5, value=4.0)
            salario_mensal_k = s2.number_input("Salário Mensal (€k/mês)", min_value=0.0, step=10.0, value=120.0)

            s3, s4 = st.columns(2)
            luvas_m = s3.number_input("Luvas (€M)", min_value=0.0, step=0.25, value=1.0)
            bonus_m = s4.number_input("Bônus / Metas (€M)", min_value=0.0, step=0.25, value=0.5)

            salario_anual_m = (float(salario_mensal_k) * 12.0) / 1000.0
            custo_total_reforco = float(passe_m) + salario_anual_m + float(luvas_m) + float(bonus_m)
            novo_gasto_total = gasto_total + custo_total_reforco
            novo_saldo = teto_total - novo_gasto_total
            novo_pct_uso = (novo_gasto_total / teto_total * 100.0) if teto_total > 0 else 0.0

            r1, r2 = st.columns(2)
            r1.metric("Salário Anual (Est.)", f"€ {salario_anual_m:.2f}M")
            r2.metric("Pacote Total (1º Ano)", f"€ {custo_total_reforco:.2f}M")

            r3, r4 = st.columns(2)
            r3.metric("Novo Gasto Projetado", f"€ {novo_gasto_total:.2f}M")
            r4.metric("Saldo Pós-Fechamento", f"€ {novo_saldo:.2f}M", delta=f"{novo_pct_uso:.1f}% do teto")

            if teto_total <= 0:
                st.warning(f"Cadastre um 'Teto/Orçamento' para {temp_sel} para validar o percentual de uso.")
            elif novo_saldo < 0:
                st.error(f"Estoura o teto de {temp_sel} em € {abs(novo_saldo):.2f}M.")
            elif novo_pct_uso > 85:
                st.warning(f"Atenção: operação em zona de alerta ({novo_pct_uso:.1f}% do teto).")
            else:
                st.success(f"Aprovado no teto: restarão € {novo_saldo:.2f}M em {temp_sel}.")

            comp_df = pd.DataFrame({
                'Cenário': ['Atual', 'Projetado'],
                'Gasto (€M)': [gasto_total, novo_gasto_total]
            })
            fig_sim = px.bar(comp_df, x='Cenário', y='Gasto (€M)', text_auto='.2f', color='Cenário',
                             color_discrete_map={'Atual': '#1D4ED8', 'Projetado': '#DC2626' if novo_saldo < 0 else '#0F766E'})
            if teto_total > 0:
                fig_sim.add_hline(y=teto_total, line_dash="dash", line_color="#0F172A", annotation_text="Teto")
            fig_sim.update_layout(template="plotly_white", height=240, showlegend=False,
                                  margin=dict(l=0, r=10, t=20, b=0), paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_sim, use_container_width=True)

            if st.button("Efetivar Pacote no Sheets", type="primary", use_container_width=True):
                rotulo = alvo_nome.strip() if alvo_nome.strip() else "Reforço Simulado"
                linhas_novas = []
                if passe_m > 0:
                    linhas_novas.append({'Categoria': 'Contratações', 'Tipo': 'Gasto', 'Descrição': f"Passe - {rotulo}", 'Valor (€M)': float(passe_m), 'Temporada': temp_sel})
                if salario_anual_m > 0:
                    linhas_novas.append({'Categoria': 'Salários (Anual)', 'Tipo': 'Gasto', 'Descrição': f"Salário anual - {rotulo}", 'Valor (€M)': round(salario_anual_m, 4), 'Temporada': temp_sel})
                if luvas_m > 0:
                    linhas_novas.append({'Categoria': 'Luvas e Bônus', 'Tipo': 'Gasto', 'Descrição': f"Luvas - {rotulo}", 'Valor (€M)': float(luvas_m), 'Temporada': temp_sel})
                if bonus_m > 0:
                    linhas_novas.append({'Categoria': 'Luvas e Bônus', 'Tipo': 'Gasto', 'Descrição': f"Bônus - {rotulo}", 'Valor (€M)': float(bonus_m), 'Temporada': temp_sel})

                if linhas_novas:
                    df_fin_novo = pd.concat([df_fin, pd.DataFrame(linhas_novas)], ignore_index=True)
                    if salvar_aba("Financeiro", df_fin_novo):
                        st.success(f"Pacote de {rotulo} salvo em {temp_sel}.")
                        st.rerun()
                else:
                    st.info("Informe algum valor maior que zero para efetivar.")

        else:
            st.markdown("##### Simulador de Renovação (Impacto Marginal)")
            if not df_atual.empty:
                nomes_ren = df_atual['Nome'].unique().tolist()
                atleta_ren = st.selectbox("Atleta para Renovar:", nomes_ren, key="ren_atleta")
                row_ren = df_atual[df_atual['Nome'] == atleta_ren].iloc[0]
                sal_atual_k = float(row_ren.get('Salário (€k/mês)', 0.0))
            else:
                atleta_ren = "Atleta"
                sal_atual_k = 0.0

            r_c1, r_c2 = st.columns(2)
            sal_novo_k = r_c1.number_input("Novo Salário (€k/mês)", min_value=0.0, step=5.0, value=max(sal_atual_k, 60.0))
            anos_vinculo = r_c2.number_input("Novo Vínculo (anos)", min_value=1, max_value=5, step=1, value=3)

            r_c3, r_c4 = st.columns(2)
            luvas_ren_m = r_c3.number_input("Luvas de Renovação (€M)", min_value=0.0, step=0.25, value=0.5)
            bonus_ren_m = r_c4.number_input("Bônus / Gatilhos (€M)", min_value=0.0, step=0.25, value=0.25)

            delta_mensal_k = float(sal_novo_k) - sal_atual_k
            delta_anual_m = (delta_mensal_k * 12.0) / 1000.0
            custo_1ano_ren = delta_anual_m + float(luvas_ren_m) + float(bonus_ren_m)
            compromisso_total_m = (delta_anual_m * int(anos_vinculo)) + float(luvas_ren_m) + float(bonus_ren_m)

            novo_gasto_ren = gasto_total + custo_1ano_ren
            novo_saldo_ren = teto_total - novo_gasto_ren
            novo_pct_ren = (novo_gasto_ren / teto_total * 100.0) if teto_total > 0 else 0.0

            m_r1, m_r2 = st.columns(2)
            m_r1.metric("Salário Atual", f"€ {sal_atual_k:.0f}k/mês")
            m_r2.metric("Delta Mensal", f"{delta_mensal_k:+.0f}k/mês")

            m_r3, m_r4 = st.columns(2)
            m_r3.metric("Impacto 1º Ano", f"€ {custo_1ano_ren:+.2f}M")
            m_r4.metric(f"Compromisso ({int(anos_vinculo)}a)", f"€ {compromisso_total_m:+.2f}M")

            if teto_total <= 0:
                st.warning(f"Cadastre um 'Teto/Orçamento' para {temp_sel} para validar o percentual de uso.")
            elif novo_saldo_ren < 0:
                st.error(f"Estoura o teto de {temp_sel} em € {abs(novo_saldo_ren):.2f}M.")
            elif novo_pct_ren > 85:
                st.warning(f"Atenção: operação em zona de alerta ({novo_pct_ren:.1f}% do teto).")
            else:
                st.success(f"Aprovado no teto: saldo pós-renovação de € {novo_saldo_ren:.2f}M ({novo_pct_ren:.1f}% do teto).")

            comp_ren_df = pd.DataFrame({
                'Cenário': ['Atual', 'Pós-Renovação'],
                'Gasto (€M)': [gasto_total, novo_gasto_ren]
            })
            fig_ren = px.bar(comp_ren_df, x='Cenário', y='Gasto (€M)', text_auto='.2f', color='Cenário',
                             color_discrete_map={'Atual': '#1D4ED8', 'Pós-Renovação': '#DC2626' if novo_saldo_ren < 0 else '#0F766E'})
            if teto_total > 0:
                fig_ren.add_hline(y=teto_total, line_dash="dash", line_color="#0F172A", annotation_text="Teto")
            fig_ren.update_layout(template="plotly_white", height=240, showlegend=False,
                                  margin=dict(l=0, r=10, t=20, b=0), paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_ren, use_container_width=True)

            if st.button("Efetivar Renovação no Sheets", type="primary", use_container_width=True):
                linhas_ren = []
                if abs(delta_anual_m) > 0:
                    linhas_ren.append({
                        'Categoria': 'Salários (Anual)',
                        'Tipo': 'Gasto',
                        'Descrição': f"Ajuste salarial ({int(anos_vinculo)}a) - {atleta_ren}",
                        'Valor (€M)': round(delta_anual_m, 4),
                        'Temporada': temp_sel
                    })
                if luvas_ren_m > 0:
                    linhas_ren.append({
                        'Categoria': 'Luvas e Bônus',
                        'Tipo': 'Gasto',
                        'Descrição': f"Luvas renovação - {atleta_ren}",
                        'Valor (€M)': float(luvas_ren_m),
                        'Temporada': temp_sel
                    })
                if bonus_ren_m > 0:
                    linhas_ren.append({
                        'Categoria': 'Luvas e Bônus',
                        'Tipo': 'Gasto',
                        'Descrição': f"Bônus renovação - {atleta_ren}",
                        'Valor (€M)': float(bonus_ren_m),
                        'Temporada': temp_sel
                    })

                if linhas_ren:
                    df_fin_novo = pd.concat([df_fin, pd.DataFrame(linhas_ren)], ignore_index=True)
                    if salvar_aba("Financeiro", df_fin_novo):
                        df_jog_upd = df_atual.drop(columns=['Evolução'] + COLS_ANTIGAS_REMOVIDAS, errors='ignore').copy()
                        df_jog_upd.loc[df_jog_upd['Nome'] == atleta_ren, 'Salário (€k/mês)'] = float(sal_novo_k)
                        df_jog_upd = calcular_participacoes(df_jog_upd)
                        salvar_aba("Jogadores", df_jog_upd)
                        st.success(f"Renovação de {atleta_ren} salva em {temp_sel}.")
                        st.rerun()
                else:
                    st.info("Informe alteração salarial, luvas ou bônus para registrar.")

# ==========================================
# PÁGINA 4: EVOLUÇÃO DO PLANTEL
# ==========================================
elif menu == "📈 Evolução do Plantel":
    st.subheader("Evolução do Plantel")

    if not df_atual.empty:
        df_ev = df_atual[df_atual['Status'] == 'Meu Elenco'].copy()
        if not df_ev.empty:
            df_ev = df_ev.sort_values(by='Evolução', ascending=False)
            top_ev = df_ev.head(8)

            e1, e2 = st.columns(2)
            e1.metric("Evolução Média", f"+{df_ev['Evolução'].mean():.1f} OVR")
            e2.metric("Maior Crescimento", f"+{int(top_ev.iloc[0]['Evolução'])} OVR", top_ev.iloc[0]['Nome'])

            fig_ev = px.bar(
                top_ev.sort_values(by='Evolução', ascending=True),
                x='Evolução', y='Nome', orientation='h',
                text='Evolução', color='Evolução', color_continuous_scale='Blues'
            )
            fig_ev.update_traces(texttemplate='+%{text}', textposition='outside')
            fig_ev.update_layout(template="plotly_white", height=320, margin=dict(l=0, r=24, t=15, b=0),
                                 coloraxis_showscale=False, paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_ev, use_container_width=True)

            st.markdown("##### Tabela de Evolução vs Potencial")
            df_ev['Falta p/ Teto'] = (df_ev['Potencial'] - df_ev['OVR']).astype(int)
            st.dataframe(
                df_ev[['Nome', 'Idade', 'OVR Inicial', 'OVR', 'Evolução', 'Falta p/ Teto']],
                use_container_width=True, hide_index=True
            )
            st.caption("Dica: em 'Olheiros (Cadastro)', mantenha o OVR Inicial da temporada e atualize apenas o OVR atual.")
        else:
            st.info("Nenhum jogador no elenco.")
    else:
        st.info("Banco de dados vazio.")

# ==========================================
# PÁGINA 5: CENTRAL DE OLHEIROS (SELETOR + BUSCA + FOTO/GEMINI)
# ==========================================
elif menu == "🔍 Olheiros (Cadastro)":
    st.subheader("Gestão de Atletas")

    def _int_seguro(valor, padrao: int, minimo: int = 0, maximo: int = 999) -> int:
        if valor is None:
            return max(minimo, min(maximo, int(padrao)))
        if isinstance(valor, str):
            limpo = "".join(ch for ch in valor if ch.isdigit() or ch == "-")
            num = pd.to_numeric(limpo, errors='coerce') if limpo else float("nan")
        else:
            num = pd.to_numeric(valor, errors='coerce')
        if pd.isna(num):
            return max(minimo, min(maximo, int(padrao)))
        return max(minimo, min(maximo, int(round(float(num)))))

    def sincronizar_form_atleta(dados: dict, ovr_fallback: int = 75):
        status_val = str(dados.get("Status", "Meu Elenco") or "Meu Elenco").strip()
        st.session_state["olh_status"] = status_val if status_val in ["Meu Elenco", "Alvo"] else "Meu Elenco"

        pos_val = str(dados.get("Posição", "Centroavante") or "Centroavante").strip()
        st.session_state["olh_pos"] = pos_val if pos_val in SUGESTOES_POSICAO else "Centroavante"

        ovr_val = _int_seguro(dados.get("OVR"), ovr_fallback, 1, 99)
        ovr_ini_val = _int_seguro(dados.get("OVR Inicial"), ovr_val, 1, 99)

        st.session_state["olh_idade"] = _int_seguro(dados.get("Idade"), 22, 15, 45)
        st.session_state["olh_ovr"] = ovr_val
        st.session_state["olh_ovr_ini"] = ovr_ini_val
        st.session_state["olh_pot"] = _int_seguro(dados.get("Potencial"), 85, 1, 99)

        val_num = pd.to_numeric(dados.get("Valor (€M)"), errors='coerce')
        st.session_state["olh_valor"] = 10.0 if pd.isna(val_num) else max(0.0, float(val_num))

        sal_num = pd.to_numeric(dados.get("Salário (€k/mês)"), errors='coerce')
        st.session_state["olh_salario"] = 50.0 if pd.isna(sal_num) else max(0.0, float(sal_num))

        mapa_stats = {
            "Gols": "olh_gols",
            "Assistências": "olh_asts",
            "Jogos": "olh_jogos",
            "Jogos sem sofrer gols": "olh_sem_gols",
            "Cartões Amarelos": "olh_amarelos",
            "Cartões Vermelhos": "olh_vermelhos",
        }
        for col_df, key_ss in mapa_stats.items():
            st.session_state[key_ss] = _int_seguro(dados.get(col_df), 0, 0, 999)

        padrao_sec = max(1, ovr_val - 10)
        for att in TODOS_ATRIBUTOS:
            st.session_state[f"p_{att}"] = _int_seguro(dados.get(att), padrao_sec, 0, 99)
            st.session_state[f"c_{att}"] = _int_seguro(dados.get(att), padrao_sec, 0, 99)

    tab_registro, tab_comparacao = st.tabs(["Registrar / Editar", "Comparar"])

    with tab_registro:
        # Aplica atualizações pendentes de widgets ANTES de instanciá-los
        if "olh_pending_nome" in st.session_state:
            st.session_state["olh_nome"] = st.session_state.pop("olh_pending_nome")

        nomes_existentes = []
        if not df_atual.empty and 'Nome' in df_atual.columns:
            nomes_existentes = sorted(
                [n for n in df_atual['Nome'].dropna().astype(str).str.strip().unique() if n],
                key=str.lower
            )

        opcoes_atletas = [""] + nomes_existentes
        if "olh_pending_sel_atleta" in st.session_state:
            pend_sel = st.session_state.pop("olh_pending_sel_atleta")
            st.session_state["olh_sel_atleta"] = pend_sel if pend_sel in opcoes_atletas else ""
        elif "olh_sel_atleta" not in st.session_state or st.session_state["olh_sel_atleta"] not in opcoes_atletas:
            st.session_state["olh_sel_atleta"] = ""

        with st.expander("📷 Preencher automaticamente por foto (Gemini)", expanded=False):
            origem_img = st.radio(
                "Origem da imagem:",
                ["Enviar print/foto", "Usar câmera"],
                horizontal=True,
                key="origem_img_scout"
            )
            arquivo_img = None
            if origem_img == "Enviar print/foto":
                arquivo_img = st.file_uploader(
                    "Selecione uma imagem (PNG/JPG)",
                    type=["png", "jpg", "jpeg"],
                    key="upload_img_scout"
                )
            else:
                arquivo_img = st.camera_input("Tire uma foto da tela do jogador", key="cam_img_scout")

            if arquivo_img is not None:
                img_pil = Image.open(arquivo_img)
                st.image(img_pil, caption="Imagem carregada para leitura", use_container_width=True)
                if st.button("✨ Extrair Dados da Foto", type="primary", use_container_width=True):
                    with st.spinner("Lendo atributos e estatísticas com Gemini..."):
                        dados_ia, erro_ia = extrair_dados_jogador_imagem(
                            img_pil,
                            list(SUGESTOES_POSICAO.keys()),
                            TODOS_ATRIBUTOS
                        )
                    if erro_ia:
                        st.error(erro_ia)
                    elif dados_ia:
                        st.session_state["ia_dados_jogador"] = dados_ia
                        dados_merge = dict(dados_ia)
                        atributos_ia = dados_ia.get("Atributos") or {}
                        if isinstance(atributos_ia, dict):
                            dados_merge.update(atributos_ia)
                        sincronizar_form_atleta(dados_merge)
                        if dados_ia.get("Nome"):
                            nome_ia = str(dados_ia["Nome"]).strip()
                            st.session_state["olh_pending_nome"] = nome_ia
                            st.session_state["olh_loaded_key"] = nome_ia.lower()
                            if nome_ia in nomes_existentes:
                                st.session_state["olh_pending_sel_atleta"] = nome_ia
                            else:
                                st.session_state["olh_pending_sel_atleta"] = ""
                        st.success("Campos preenchidos! Revise os números abaixo antes de salvar.")
                        st.rerun()

        # --- SELETOR RÁPIDO DE ATLETAS EXISTENTES ---
        def _on_select_atleta():
            escolhido = st.session_state.get("olh_sel_atleta", "").strip()
            if not escolhido:
                st.session_state["olh_pending_nome"] = ""
                st.session_state["olh_loaded_key"] = ""
                sincronizar_form_atleta({})
                return

            st.session_state["olh_pending_nome"] = escolhido
            chave = escolhido.lower()
            st.session_state["olh_loaded_key"] = chave
            if not df_atual.empty:
                busca = df_atual[df_atual['Nome'].str.lower() == chave]
                if not busca.empty:
                    sincronizar_form_atleta(busca.iloc[0].to_dict())

        st.selectbox(
            "Selecionar atleta cadastrado (rápido):",
            options=opcoes_atletas,
            format_func=lambda x: "— Novo / digitar manualmente —" if x == "" else x,
            key="olh_sel_atleta",
            on_change=_on_select_atleta
        )

        c_busca, c_limpar = st.columns([4, 1])
        nome_in = c_busca.text_input("Nome do Atleta (Enter para buscar)", key="olh_nome").strip()
        if c_limpar.button("Limpar", use_container_width=True):
            st.session_state["olh_pending_sel_atleta"] = ""
            st.session_state["olh_pending_nome"] = ""
            st.session_state["olh_loaded_key"] = ""
            sincronizar_form_atleta({})
            st.rerun()

        jog_dados = {}
        chave_busca = nome_in.lower()
        if nome_in and not df_atual.empty:
            busca = df_atual[df_atual['Nome'].str.lower() == chave_busca]
            if not busca.empty:
                jog_dados = busca.iloc[0].to_dict()
                if st.session_state.get("olh_loaded_key") != chave_busca:
                    st.session_state["olh_loaded_key"] = chave_busca
                    nome_banco = str(jog_dados.get("Nome", nome_in)).strip()
                    if nome_banco in nomes_existentes:
                        st.session_state["olh_pending_sel_atleta"] = nome_banco
                    sincronizar_form_atleta(jog_dados)
                    st.rerun()
                st.success("Dados carregados do banco.")
        elif not nome_in:
            st.session_state["olh_loaded_key"] = ""

        if "olh_status" not in st.session_state:
            st.session_state["olh_status"] = "Meu Elenco"
        if "olh_pos" not in st.session_state:
            st.session_state["olh_pos"] = "Centroavante"

        cx_stat, cx_pos = st.columns(2)
        status_in = cx_stat.selectbox("Status", ["Meu Elenco", "Alvo"], key="olh_status")
        pos_in = cx_pos.selectbox("Posição", list(SUGESTOES_POSICAO.keys()), key="olh_pos")

        with st.expander("Perfil, Evolução e Salário", expanded=True):
            cx1, cx2 = st.columns(2)
            idade_in = cx1.number_input("Idade", 15, 45, value=_int_seguro(st.session_state.get("olh_idade"), 22, 15, 45), key="olh_idade")
            ovr_in = cx2.number_input("OVR Atual", 1, 99, value=_int_seguro(st.session_state.get("olh_ovr"), 75, 1, 99), key="olh_ovr")

            cx3, cx4 = st.columns(2)
            ovr_ini_in = cx3.number_input("OVR Inicial (Início Temp.)", 1, 99, value=_int_seguro(st.session_state.get("olh_ovr_ini"), ovr_in, 1, 99), key="olh_ovr_ini")
            pot_in = cx4.number_input("Potencial", 1, 99, value=_int_seguro(st.session_state.get("olh_pot"), 85, 1, 99), key="olh_pot")

            cx5, cx6 = st.columns(2)
            val_ss = pd.to_numeric(st.session_state.get("olh_valor"), errors='coerce')
            sal_ss = pd.to_numeric(st.session_state.get("olh_salario"), errors='coerce')
            valor_in = cx5.number_input("Valor (€M)", 0.0, step=0.5, value=10.0 if pd.isna(val_ss) else max(0.0, float(val_ss)), key="olh_valor")
            salario_in = cx6.number_input("Salário (€k/mês)", 0.0, step=5.0, value=50.0 if pd.isna(sal_ss) else max(0.0, float(sal_ss)), key="olh_salario")

        with st.expander("Estatísticas da Temporada", expanded=False):
            cs1, cs2 = st.columns(2)
            gols_in = cs1.number_input("Gols", 0, value=_int_seguro(st.session_state.get("olh_gols"), 0, 0, 999), key="olh_gols")
            asts_in = cs2.number_input("Assistências", 0, value=_int_seguro(st.session_state.get("olh_asts"), 0, 0, 999), key="olh_asts")

            cs3, cs4 = st.columns(2)
            jogos_in = cs3.number_input("Jogos", 0, value=_int_seguro(st.session_state.get("olh_jogos"), 0, 0, 999), key="olh_jogos")
            sem_gols_in = cs4.number_input("Jogos sem sofrer gols", 0, value=_int_seguro(st.session_state.get("olh_sem_gols"), 0, 0, 999), key="olh_sem_gols")

            cs5, cs6 = st.columns(2)
            amarelos_in = cs5.number_input("Cartões Amarelos", 0, value=_int_seguro(st.session_state.get("olh_amarelos"), 0, 0, 999), key="olh_amarelos")
            vermelhos_in = cs6.number_input("Cartões Vermelhos", 0, value=_int_seguro(st.session_state.get("olh_vermelhos"), 0, 0, 999), key="olh_vermelhos")

            participacoes_calc = int(gols_in) + int(asts_in)
            st.metric("Participações em Gols (Auto)", participacoes_calc)

        attrs_val = {}
        with st.expander("Atributos Técnicos / Físicos (Numérico)", expanded=False):
            st.markdown("**Principais (Posição)**")
            principais = SUGESTOES_POSICAO[pos_in]
            for i in range(0, len(principais), 2):
                cols_p = st.columns(2)
                for j, a in enumerate(principais[i:i+2]):
                    val_p = _int_seguro(st.session_state.get(f"p_{a}"), ovr_in, 0, 99)
                    attrs_val[a] = cols_p[j].number_input(a, 0, 99, value=val_p, key=f"p_{a}")

            st.markdown("**Secundários**")
            secundarios = [a for a in TODOS_ATRIBUTOS if a not in principais]
            for i in range(0, len(secundarios), 2):
                cols_s = st.columns(2)
                for j, a in enumerate(secundarios[i:i+2]):
                    padrao_s = max(1, int(ovr_in) - 10)
                    val_s = _int_seguro(st.session_state.get(f"c_{a}"), padrao_s, 0, 99)
                    attrs_val[a] = cols_s[j].number_input(a, 0, 99, value=val_s, key=f"c_{a}")

        if st.button("Salvar Atleta", type="primary", use_container_width=True):
            if nome_in:
                with st.spinner("Salvando..."):
                    dados_completos = {a: 50 for a in TODOS_ATRIBUTOS}
                    dados_completos.update(attrs_val)
                    dados_completos.update({
                        'Nome': nome_in, 'Status': status_in, 'Posição': pos_in,
                        'Idade': idade_in, 'OVR': ovr_in, 'OVR Inicial': ovr_ini_in,
                        'Potencial': pot_in, 'Valor (€M)': valor_in, 'Salário (€k/mês)': salario_in,
                        'Gols': gols_in, 'Assistências': asts_in, 'Jogos': jogos_in,
                        'Jogos sem sofrer gols': sem_gols_in,
                        'Cartões Amarelos': amarelos_in, 'Cartões Vermelhos': vermelhos_in,
                        'Participações em Gols': int(gols_in) + int(asts_in)
                    })
                    df_novo = df_atual.drop(columns=['Evolução'] + COLS_ANTIGAS_REMOVIDAS, errors='ignore').copy()
                    if not df_novo.empty:
                        df_novo = df_novo[df_novo['Nome'].str.lower() != nome_in.lower()]
                    df_novo = pd.concat([df_novo, pd.DataFrame([dados_completos])], ignore_index=True)
                    df_novo = calcular_participacoes(df_novo)
                    if salvar_aba("Jogadores", df_novo):
                        st.session_state["olh_loaded_key"] = nome_in.lower()
                        st.session_state["olh_pending_sel_atleta"] = nome_in
                        st.success("Salvo com sucesso.")
                        st.rerun()

    with tab_comparacao:
        if not df_atual.empty and len(df_atual) > 1:
            j1 = st.selectbox("Jogador 1:", df_atual['Nome'].unique(), index=0)
            j2 = st.selectbox("Jogador 2:", df_atual['Nome'].unique(), index=1)
            d1, d2 = df_atual[df_atual['Nome'] == j1].iloc[0], df_atual[df_atual['Nome'] == j2].iloc[0]
            atts_c = SUGESTOES_POSICAO[d1['Posição']]

            fig_c = go.Figure()
            fig_c.add_trace(go.Scatterpolar(r=[d1.get(a, 0) for a in atts_c], theta=atts_c, fill='toself', name=j1, line_color="#1D4ED8"))
            fig_c.add_trace(go.Scatterpolar(r=[d2.get(a, 0) for a in atts_c], theta=atts_c, fill='toself', name=j2, line_color="#0F766E"))
            fig_c.update_layout(template="plotly_white", polar=dict(radialaxis=dict(visible=True, range=[0, 99])),
                                margin=dict(l=20, r=20, t=20, b=20), paper_bgcolor='#FFFFFF')
            st.plotly_chart(fig_c, use_container_width=True)
        else:
            st.warning("Adicione pelo menos 2 jogadores.")

# ==========================================
# PÁGINA 6: TÁTICA E TREINO (COM CAMPO TÁTICO VISUAL E PERSISTÊNCIA)
# ==========================================
elif menu == "🎯 Tática e Treino":
    st.subheader("Inteligência Tática")

    if not df_atual.empty:
        tab_campo, tab_t, tab_tr = st.tabs(["Campo Tático", "Função Ideal", "Treino"])

        with tab_campo:
            df_elenco_campo = df_atual[df_atual['Status'] == 'Meu Elenco'].copy()
            if not df_elenco_campo.empty:
                c_esq1, c_esq2 = st.columns(2)
                esquema_sel = c_esq1.selectbox("Esquema Tático:", list(ESQUEMAS_TATICOS.keys()), index=0)
                modo_esc = c_esq2.selectbox(
                    "Escalação:",
                    ["Automática (Melhor OVR)", "Manual por Vaga", "Salva no Sheets"],
                    key="modo_esc_campo"
                )

                slots_esquema = ESQUEMAS_TATICOS[esquema_sel]
                escalacao = escalar_automatico(df_elenco_campo, slots_esquema)

                if modo_esc == "Salva no Sheets":
                    escalacao, achou = aplicar_escalacao_salva(df_elenco_campo, escalacao, df_escalacao_salva, esquema_sel)
                    if not achou:
                        st.info(f"Nenhuma escalação salva ainda para {esquema_sel}. Mostrando automática por OVR.")

                if modo_esc == "Manual por Vaga":
                    escalacao, _ = aplicar_escalacao_salva(df_elenco_campo, escalacao, df_escalacao_salva, esquema_sel)
                    nomes_disp = df_elenco_campo.sort_values(by='OVR', ascending=False)['Nome'].tolist()
                    with st.expander("Ajustar 11 Inicial", expanded=True):
                        for i, item in enumerate(escalacao):
                            chave_slot = f"slot_man_{esquema_sel}_{i}"
                            if chave_slot not in st.session_state or st.session_state[chave_slot] not in nomes_disp:
                                st.session_state[chave_slot] = item['nome'] if item['nome'] in nomes_disp else nomes_disp[0]
                            escolhido = st.selectbox(
                                f"{item['slot']} ({'/'.join(item['pos_alvo'])})",
                                nomes_disp,
                                key=chave_slot
                            )
                            jog_m = df_elenco_campo[df_elenco_campo['Nome'] == escolhido].iloc[0]
                            escalacao[i].update({
                                'nome': jog_m['Nome'],
                                'pos_real': jog_m['Posição'],
                                'ovr': int(jog_m['OVR']),
                                'amarelos': int(jog_m.get('Cartões Amarelos', 0)),
                                'vermelhos': int(jog_m.get('Cartões Vermelhos', 0)),
                                'improvisado': jog_m['Posição'] not in item['pos_alvo']
                            })

                b_c1, b_c2 = st.columns(2)
                if b_c1.button("💾 Salvar Escalação no Sheets", type="primary", use_container_width=True):
                    novas_linhas = pd.DataFrame([
                        {'Esquema': esquema_sel, 'Slot': p['slot'], 'Atleta': p['nome']}
                        for p in escalacao
                    ])
                    df_restante = df_escalacao_salva[df_escalacao_salva['Esquema'] != esquema_sel].copy() if not df_escalacao_salva.empty else pd.DataFrame(columns=COLS_ESCALACAO)
                    df_esc_final = pd.concat([df_restante, novas_linhas], ignore_index=True)
                    if salvar_aba("Escalacao", df_esc_final):
                        st.success(f"Escalação ({esquema_sel}) salva na aba 'Escalacao' do Sheets!")
                        st.rerun()
                    else:
                        st.error("Erro ao salvar escalação no Google Sheets.")

                if b_c2.button("🔄 Carregar Salva do Sheets", use_container_width=True):
                    df_recarregada = carregar_aba("Escalacao", COLS_ESCALACAO)
                    escalacao_sync, achou = aplicar_escalacao_salva(df_elenco_campo, escalacao, df_recarregada, esquema_sel)
                    if achou:
                        nomes_disp = df_elenco_campo.sort_values(by='OVR', ascending=False)['Nome'].tolist()
                        for i, p_sync in enumerate(escalacao_sync):
                            if p_sync['nome'] in nomes_disp:
                                st.session_state[f"slot_man_{esquema_sel}_{i}"] = p_sync['nome']
                        st.session_state["modo_esc_campo"] = "Salva no Sheets"
                        st.success(f"Escalação salva de {esquema_sel} carregada!")
                        st.rerun()
                    else:
                        st.warning(f"Nenhuma escalação salva encontrada para {esquema_sel}.")

                def_ovrs = [p['ovr'] for p in escalacao if p['setor'] == 'Defesa' and p['ovr'] > 0]
                mei_ovrs = [p['ovr'] for p in escalacao if p['setor'] == 'Meio-Campo' and p['ovr'] > 0]
                ata_ovrs = [p['ovr'] for p in escalacao if p['setor'] == 'Ataque' and p['ovr'] > 0]

                s_c1, s_c2, s_c3 = st.columns(3)
                s_c1.metric("OVR Defesa", f"{(sum(def_ovrs)/len(def_ovrs)):.1f}" if def_ovrs else "-")
                s_c2.metric("OVR Meio", f"{(sum(mei_ovrs)/len(mei_ovrs)):.1f}" if mei_ovrs else "-")
                s_c3.metric("OVR Ataque", f"{(sum(ata_ovrs)/len(ata_ovrs)):.1f}" if ata_ovrs else "-")

                fig_campo = desenhar_campo_tatico(escalacao)
                resumo_nomes = "|".join([f"{p['slot']}:{p['nome']}:{p['ovr']}" for p in escalacao])
                st.plotly_chart(
                    fig_campo,
                    use_container_width=True,
                    key=f"campo_{esquema_sel}_{modo_esc}_{abs(hash(resumo_nomes))}"
                )
                st.caption("Legenda: Azul = Titular na posição | Âmbar = Improvisado ou >= 2 amarelos | Vermelho = Expulso/Suspenso")

                alertas = []
                for p in escalacao:
                    if p['vermelhos'] > 0:
                        alertas.append(f"Suspensão/Vermelho: {p['nome']} ({p['slot']}) tem {p['vermelhos']} vermelho(s).")
                    elif p['amarelos'] >= 2:
                        alertas.append(f"Pendurado: {p['nome']} ({p['slot']}) acumula {p['amarelos']} cartões amarelos.")
                    if p['improvisado'] and p['nome'] != 'Vago':
                        alertas.append(f"Improvisação em {p['slot']}: {p['nome']} atua de origem como {p['pos_real']}.")
                    elif p['nome'] == 'Vago':
                        alertas.append(f"Lacuna no elenco: sem atleta disponível para {p['slot']}.")

                if alertas:
                    with st.expander(f"Alertas Táticos e Disciplinares ({len(alertas)})", expanded=True):
                        for al in alertas:
                            st.write(f"- {al}")

                df_esc_tab = pd.DataFrame([{
                    'Vaga': p['slot'],
                    'Setor': p['setor'],
                    'Atleta': p['nome'],
                    'Posição': p['pos_real'],
                    'OVR': p['ovr'],
                    'Amarelos': p['amarelos'],
                    'Vermelhos': p['vermelhos']
                } for p in escalacao])
                st.dataframe(df_esc_tab, use_container_width=True, hide_index=True)
            else:
                st.info("Cadastre atletas com status 'Meu Elenco' para montar o campo tático.")

        with tab_t:
            sel = st.selectbox("Selecione o Atleta:", df_atual['Nome'].unique(), key="sel_func")
            d = df_atual[df_atual['Nome'] == sel].iloc[0]
            render_player_card(d)

            funcoes_possiveis = FUNCOES_TATICAS.get(d['Posição'], {})
            if funcoes_possiveis:
                notas_funcoes = {f: sum([d.get(a, 0) for a in atts]) / len(atts) for f, atts in funcoes_possiveis.items()}
                funcoes_ordenadas = sorted(notas_funcoes.items(), key=lambda x: x[1], reverse=True)
                st.success(f"Sugestão: {funcoes_ordenadas[0][0]} ({funcoes_ordenadas[0][1]:.1f}/99)")
                with st.expander("Outras funções"):
                    for func, nota in funcoes_ordenadas[1:]:
                        st.write(f"- {func}: {nota:.1f}")

            st.markdown("##### Adequação ao Time")
            fits = {e: round(sum([d.get(a, 0) for a in atts]) / len(atts), 1) for e, atts in ESTILOS_TATICOS.items()}
            fit_df = pd.DataFrame(list(fits.items()), columns=['Estilo', 'Fit %'])
            fig_fit = px.bar(fit_df, x='Fit %', y='Estilo', orientation='h', color='Fit %', color_continuous_scale='Blues', range_x=[0, 100])
            fig_fit.update_layout(template="plotly_white", height=300, margin=dict(l=0, r=0, t=20, b=0),
                                  coloraxis_showscale=False, paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_fit, use_container_width=True)

        with tab_tr:
            sel_tr = st.selectbox("Selecione o Atleta:", df_atual['Nome'].unique(), key="sel_treino")
            d_tr = df_atual[df_atual['Nome'] == sel_tr].iloc[0]
            render_player_card(d_tr)

            estilo = st.selectbox("Estilo de Treino:", list(ESTILOS_TATICOS.keys()))
            alvo_atts = ESTILOS_TATICOS[estilo]
            fig = go.Figure()
            fig.add_trace(go.Scatterpolar(r=[d_tr.get(a, 0) for a in alvo_atts], theta=alvo_atts, fill='toself', name='Atual', line_color="#1D4ED8"))
            fig.add_trace(go.Scatterpolar(r=[d_tr['Potencial']] * len(alvo_atts), theta=alvo_atts, line_dash='dash', name='Teto', line_color="#94A3B8"))
            fig.update_layout(template="plotly_white", polar=dict(radialaxis=dict(visible=True, range=[0, 99])),
                              margin=dict(l=20, r=20, t=20, b=20), paper_bgcolor='#FFFFFF')
            st.plotly_chart(fig, use_container_width=True)
            st.markdown("**Gaps para evoluir:**")
            for a in alvo_atts:
                val, meta = int(d_tr.get(a, 0)), int(d_tr['Potencial'])
                if val < meta:
                    st.progress(max(0, min(100, val)), text=f"{a}: {val}/{meta}")
    else:
        st.warning("Banco de dados vazio.")

# ==========================================
# PÁGINA 7: RANKING DA TEMPORADA
# ==========================================
elif menu == "📊 Ranking da Temporada":
    st.subheader("Ranking do Elenco")

    if not df_atual.empty:
        col_f1, col_f2 = st.columns(2)
        pos_ranking = col_f1.selectbox("Posição:", ["Todos"] + list(SUGESTOES_POSICAO.keys()))
        metrica_ranking = col_f2.selectbox("Métrica:", METRICAS_RANKING)

        df_rank = df_atual[df_atual['Status'] == 'Meu Elenco'].copy()
        if pos_ranking != "Todos":
            df_rank = df_rank[df_rank['Posição'] == pos_ranking]

        if not df_rank.empty:
            top5 = df_rank.sort_values(by=metrica_ranking, ascending=False).head(5)
            fig_rank = px.bar(top5, x='Nome', y=metrica_ranking, text=metrica_ranking)
            fig_rank.update_traces(marker_color='#1D4ED8', textposition='outside')
            fig_rank.update_layout(template="plotly_white", height=300, margin=dict(l=0, r=0, t=20, b=0),
                                   paper_bgcolor='#FFFFFF', plot_bgcolor='#F8FAFC')
            st.plotly_chart(fig_rank, use_container_width=True)
        else:
            st.warning("Nenhum dado encontrado.")
    else:
        st.info("Banco de dados vazio.")

# ==========================================
# PÁGINA 8: BANCO DE DADOS (CONFIG)
# ==========================================
elif menu == "⚙️ Ajustes (Banco)":
    st.subheader("Nuvem (Google Sheets)")

    if not df_atual.empty:
        st.success("Conectado ao Database_Scout")
        jogador_excluir = st.selectbox("Remover jogador:", df_atual['Nome'].unique())
        if st.button("Excluir Definitivamente", type="primary", use_container_width=True):
            df_novo = df_atual[df_atual['Nome'] != jogador_excluir].drop(
                columns=['Evolução'] + COLS_ANTIGAS_REMOVIDAS, errors='ignore'
            )
            if salvar_aba("Jogadores", df_novo):
                st.success("Removido.")
                st.rerun()
    else:
        st.info("Banco de dados vazio.")

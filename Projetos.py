import streamlit as st
import pandas as pd
import datetime
from funcoes_auxiliares import (
    conectar_mongo_portal_ispn,
    br_to_float,
    float_to_br,
    dialog_editar_entrega,
    ajustar_altura_dataframe,
    mostrar_detalhes_entrega,
)
import streamlit_shadcn_ui as ui
import plotly.express as px
import time
import bson



st.set_page_config(layout="wide")
st.logo("images/logo_ISPN_horizontal_ass.png", size='large')



######################################################################################################
# FUNÇÕES AUXILIARES
######################################################################################################


# Formatando as moedas nos valores
# Dicionário de símbolos por moeda
moedas = {
    "reais": "R$",
    "real": "R$",
    "dólares": "US$",
    "dólar": "US$",
    "euros": "€",  # Incluído para futuro uso
    "euro": "€"
}

# Opções fixas dos campos de classificação dos projetos
OPCOES_SITUACAO_PROJETO = [
    "Em andamento",
    "Finalizado",
    "Cancelado",
]

OPCOES_TIPO_PROJETO = [
    "Executado pelo ISPN",
    "Projeto estratégico",
    "Responsável financeiro",
]

# Lista de nomes legíveis na ordem definida
ordem_indicadores = [
    "Número de organizações apoiadas",
    "Número de comunidades fortalecidas",
    "Número de famílias",
    "Número de homens jovens (até 29 anos)",
    "Número de homens adultos",
    "Número de mulheres jovens (até 29 anos)",
    "Número de mulheres adultas",
    "Número de indígenas",
    "Número de lideranças comunitárias fortalecidas",
    "Número de famílias comercializando produtos da sociobio com apoio do Fundo Ecos",
    "Número de famílias acessando vendas institucionais com apoio do Fundo Ecos",
    "Número de estudantes recebendo bolsa",
    "Número de capacitações realizadas",
    "Número de homens jovens capacitados (até 29 anos)",
    "Número de homens adultos capacitados",
    "Número de mulheres jovens capacitadas (até 29 anos)",
    "Número de mulheres adultas capacitadas",
    "Número de intercâmbios realizados",
    "Número de homens em intercâmbios",
    "Número de mulheres em intercâmbios",
    "Número de iniciativas de Gestão Territorial implantadas",
    "Área com manejo ecológico do fogo (ha)",
    "Área com manejo agroecológico (ha)",
    "Área com manejo para restauração (ha)",
    "Área com manejo para extrativismo (ha)",
    "Número de agroindústrias implementadas/reformadas",
    "Número de tecnologias instaladas",
    "Número de pessoas beneficiadas com tecnologias",
    "Número de vídeos produzidos",
    "Número de aparições na mídia",
    "Número de publicações de caráter técnico",
    "Número de artigos acadêmicos produzidos e publicados",
    "Número de comunicadores comunitários contribuindo na execução das ações do ISPN",
    "Faturamento bruto anual pré-projeto",
    "Faturamento bruto anual pós-projeto",
    "Volume financeiro de vendas institucionais com apoio do Fundo Ecos",
    "Número de visitas de monitoramento realizadas ao projeto apoiado",
    "Valor da contrapartida financeira projetinhos",
    "Valor da contrapartida não financeira projetinhos",
    "Espécies",
    "Número de organizações apoiadas que alavancaram recursos",
    "Valor mobilizado de novos recursos",
    "Número de políticas públicas monitoradas pelo ISPN",
    "Número de proposições legislativas acompanhadas pelo ISPN",
    "Número de contribuições (notas técnicas, participações e/ou documentos) que apoiam a construção e aprimoramento de políticas públicas"
]


# Função de parse valor para indicadores float
def parse_valor(valor):
    """Converte valor string para float, retornando 0.0 se não for possível."""
    if isinstance(valor, (int, float)):
        return float(valor)
    if isinstance(valor, str):
        valor = valor.strip()
        if valor == "":
            return 0.0
        # Remover separadores de milhar e converter vírgula decimal para ponto
        valor = valor.replace(".", "").replace(",", ".")
        try:
            return float(valor)
        except ValueError:
            return 0.0
    return 0.0


# Função para limpar e formatar o valor com notação de moeda (duas casas decimais)
def formatar_valor(row):
    """
    Formata o valor do projeto com símbolo monetário.
    Trata valores nulos, NaN e tipos inesperados.
    """

    moeda_raw = row.get("moeda", "")

    if pd.isna(moeda_raw):
        moeda_raw = ""

    moeda = moedas.get(str(moeda_raw).strip().lower(), "")

    try:
        valor = row.get("valor", 0)

        if pd.isna(valor):
            valor = 0

        valor_num = float(
            str(valor)
            .replace(".", "")
            .replace(",", ".")
        )

        valor_formatado = (
            f"{valor_num:,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

        return f"{moeda} {valor_formatado}"

    except:
        return f"{moeda} 0,00"


def formatar_contrapartida(row):
    """
    Formata a contrapartida usando a mesma moeda do projeto.
    Trata valores nulos, NaN e tipos inesperados.
    """

    moeda_raw = row.get("moeda", "")

    if pd.isna(moeda_raw):
        moeda_raw = ""

    moeda = moedas.get(str(moeda_raw).strip().lower(), "")

    try:
        valor = row.get("valor_contrapartida", 0)

        if pd.isna(valor):
            valor = 0

        valor_num = float(
            str(valor)
            .replace(".", "")
            .replace(",", ".")
        )

        valor_formatado = (
            f"{valor_num:,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

        return f"{moeda} {valor_formatado}"

    except:
        return f"{moeda} 0,00"


# Converter objectid para string
def convert_objectid(obj):
    if isinstance(obj, bson.ObjectId):
        return str(obj)
    elif isinstance(obj, list):
        return [convert_objectid(x) for x in obj]
    elif isinstance(obj, dict):
        return {k: convert_objectid(v) for k, v in obj.items()}
    else:
        return obj

# Aplicar mapeamento no df_pessoas
def map_programa_area(lista_ids):
    if not isinstance(lista_ids, list):
        lista_ids = [lista_ids] if lista_ids else []

    nomes = [
        mapa_programa.get(str(pid), "")
        for pid in lista_ids
        if str(pid) in mapa_programa
    ]

    return ", ".join(sorted(nomes)) if nomes else "Não informado"


def gerar_anos_intervalo(data_inicio, data_fim):
    """
    Retorna lista de anos entre duas datas (inclusive).
    """
    if not data_inicio or not data_fim:
        return []
    
    ano_inicio = data_inicio.year
    ano_fim = data_fim.year
    
    return list(range(ano_inicio, ano_fim + 1))


######################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
######################################################################################################


db = conectar_mongo_portal_ispn()
estrategia = db["estrategia"]  
programas = db["programas_areas"]
projetos_ispn = db["projetos_ispn"]  
indicadores = db["indicadores"]
colecao_lancamentos = db["lancamentos_indicadores"]
estatistica = db["estatistica"] 


###########################################################################################################
# CONTADOR DE ACESSOS À PÁGINA
###########################################################################################################


PAGINA_ID = "pagina_projetos"
nome_pagina = "Projetos"

hoje = datetime.datetime.now().strftime("%d/%m/%Y")

pagina_anterior = st.session_state.get("pagina_anterior")
navegou_para_esta_pagina = (pagina_anterior != PAGINA_ID)

if navegou_para_esta_pagina:

    # Obter o único documento
    doc = estatistica.find_one({})

    # Criar o campo caso não exista
    if nome_pagina not in doc:
        estatistica.update_one(
            {},
            {"$set": {nome_pagina: []}}
        )

    estatistica.update_one(
            {},
            {"$inc": {f"{nome_pagina}.$[elem].numero_de_acessos": 1}},
            array_filters=[{"elem.data": hoje}]
        )

    estatistica.update_one(
        {f"{nome_pagina}.data": {"$ne": hoje}},
        {"$push": {
            nome_pagina: {"data": hoje, "numero_de_acessos": 1}
        }}
    )

# Registrar página anterior
st.session_state["pagina_anterior"] = PAGINA_ID


######################################################################################################
# TRATAMENTO DOS DADOS
######################################################################################################


# Verifica se o usuário é visitante
usuario_visitante = "visitante" in st.session_state.get("tipo_usuario", [])


# --- 1. Converter listas de documentos em DataFrames ---
df_doadores = pd.DataFrame(list(db["doadores"].find()))
df_programas = pd.DataFrame(list(db["programas_areas"].find()))
df_projetos_ispn = pd.DataFrame(list(projetos_ispn.find()))
df_pessoas = pd.DataFrame(list(db["pessoas"].find()))


# PROJETOS

# Garantir existência da coluna tipo_projeto
if "tipo_projeto" not in df_projetos_ispn.columns:
    df_projetos_ispn["tipo_projeto"] = "normal"

# Preencher valores vazios
df_projetos_ispn["tipo_projeto"] = (
    df_projetos_ispn["tipo_projeto"]
    .fillna("normal")
)

# --- 2. Criar dicionários de mapeamento ---
mapa_doador = {d["_id"]: d["nome_doador"] for d in db["doadores"].find()}
mapa_programa = {p["_id"]: p["nome_programa_area"] for p in db["programas_areas"].find()}

# --- 3. Aplicar os mapeamentos ao df_projetos_ispn ---
df_projetos_ispn["doador_nome"] = df_projetos_ispn["doador"].apply(
    lambda x: mapa_doador.get(x, "não informado")
)
def map_programas(lista_ids):
    if not isinstance(lista_ids, list):
        lista_ids = [lista_ids] if lista_ids else []

    nomes = [
        mapa_programa.get(pid, "")
        for pid in lista_ids
        if pid in mapa_programa
    ]

    return ", ".join(sorted(nomes)) if nomes else "Não informado"

# Padronizar campo programas
if "programas" not in df_projetos_ispn.columns:
    if "programa" in df_projetos_ispn.columns:
        df_projetos_ispn["programas"] = df_projetos_ispn["programa"]
    else:
        df_projetos_ispn["programas"] = [[] for _ in range(len(df_projetos_ispn))]

# Aplicar mapeamento
df_projetos_ispn["programa_nome"] = df_projetos_ispn["programas"].apply(map_programas)

# --- 4. Criar a coluna 'valor_com_moeda' ---
df_projetos_ispn['valor_com_moeda'] = df_projetos_ispn.apply(formatar_valor, axis=1)

# --- NOVO: Criar coluna de contrapartida com moeda ---
df_projetos_ispn['contrapartida_com_moeda'] = df_projetos_ispn.apply(formatar_contrapartida, axis=1)

# --- 5. Converter datas para datetime
df_projetos_ispn['data_inicio_contrato'] = pd.to_datetime(
    df_projetos_ispn['data_inicio_contrato'], format="%d/%m/%Y", errors="coerce"
)
df_projetos_ispn['data_fim_contrato'] = pd.to_datetime(
    df_projetos_ispn['data_fim_contrato'], format="%d/%m/%Y", errors="coerce"
)

# PESSOAS
# Converter objectid para string em df_pessoas
df_pessoas = df_pessoas.map(convert_objectid)

# Criar mapa de _id -> nome_programa_area (como string)
mapa_programa = {str(p["_id"]): p["nome_programa_area"] for p in db["programas_areas"].find()}

# Criar mapa de _id -> nome_completo (coordenador)
mapa_coordenador = {str(p["_id"]): p["nome_completo"] for p in db["pessoas"].find()}

df_pessoas["programa_area_nome"] = df_pessoas["programa_area"].apply(map_programa_area)
df_pessoas["coordenador_nome"] = df_pessoas["coordenador"].map(mapa_coordenador)
df_pessoas = df_pessoas.sort_values(by="nome_completo", ascending=True).reset_index(drop=True)


######################################################################################################
# DIÁLOGOS
######################################################################################################


# Função do diálogo
@st.dialog("Cadastrar novo projeto", width="large")
def dialog_cadastrar_projeto(): 

    # # Aumentar largura do diálogo com css
    # st.html("<span class='big-dialog'></span>")
    
    ######################################################################
    # CARREGAR DADOS DA COLEÇÃO ufs_municipios
    ######################################################################

    colecao_ufs = db["ufs_municipios"]

    # ---- Buscar todos os documentos ----
    docs = list(colecao_ufs.find({}))

    # Inicializar variáveis
    dados_ufs = []
    dados_municipios = []
    dados_biomas = []
    dados_assentamentos = []
    dados_ti = []
    dados_quilombos = []
    dados_uc = []


    # Encontrar o documento que tem o campo bacias_hidrograficas
    doc_bacias = next((d for d in docs if "bacias_hidrograficas" in d), None)
    bacias = doc_bacias.get("bacias_hidrograficas", []) if doc_bacias else []

    # Normalizar os dados das bacias (criar dict padronizado)
    dados_bacias_macro = [
        {"codigo": b["codigo_bacia_nivel_2"], "label": b["nome_bacia_nivel_2"]}
        for b in bacias if "nome_bacia_nivel_2" in b
    ]

    dados_bacias_meso = [
        {"codigo": b["codigo_bacia_nivel_3"], "label": b["nome_bacia_nivel_3"]}
        for b in bacias if "nome_bacia_nivel_3" in b
    ]

    dados_bacias_micro = [
        {"codigo": b["codigo_bacia_nivel_4"], "label": b["nome_bacia_nivel_4"]}
        for b in bacias if "nome_bacia_nivel_4" in b
    ]
    

    # ---- Identificar cada documento pela chave existente ----
    for doc in docs:
        if "ufs" in doc:
            dados_ufs = doc["ufs"]

        elif "municipios" in doc:
            dados_municipios = doc["municipios"]
        
        elif "biomas" in doc:
            dados_biomas = doc["biomas"]

        elif "assentamentos" in doc:
            dados_assentamentos = doc["assentamentos"]

        elif "tis" in doc:
            dados_ti = doc["tis"]

        elif "quilombos" in doc:
            dados_quilombos = doc["quilombos"]

        elif "ucs" in doc:
            dados_uc = doc["ucs"]




    # =========================================================
    # TIPO DE PROJETO
    # =========================================================

    st.write("")

    tipo_projeto = st.radio(
        "Tipo de projeto",
        options=OPCOES_TIPO_PROJETO,
        horizontal=True,
        index=0
    )

    projeto_estrategico = tipo_projeto == "Projeto estratégico"
    projeto_responsavel_financeiro = tipo_projeto == "Responsável financeiro"

    st.write("")


    with st.form("form_cadastrar_projeto", border=False):
        
        st.subheader("Dados do projeto")
        st.write("")

        # =========================================================
        # FORMULÁRIO REDUZIDO - PROJETO ESTRATÉGICO
        # =========================================================

        if projeto_estrategico:

            col1, col2, col3 = st.columns(3)

            # Código
            codigo = col1.text_input("Código", value="")

            # Sigla
            sigla = col2.text_input("Sigla", value="")

            # Status fixo
            status = "Estratégico"

            col3.text_input(
                "Status",
                value="Estratégico",
                disabled=True
            )

            # Nome do projeto
            nome_do_projeto = st.text_input(
                "Nome do projeto",
                value=""
            )

            col1, col2, col3 = st.columns(3)

            # -----------------------------------
            # Pessoas ativas
            # -----------------------------------

            df_pessoas_ativas = df_pessoas[
                df_pessoas["status"] == "ativo"
            ].copy()

            pessoas_options = (
                df_pessoas_ativas["_id"]
                .astype(str)
                .tolist()
            )

            # Programa / Área
            programa_options = [""] + list(mapa_programa.keys())

            programas_selecionados = col1.multiselect(
                "Programa / Área",
                options=programa_options,
                format_func=lambda x:
                    "" if x == "" else mapa_programa[x],
                placeholder=""
            )

            coordenador_options = [""] + pessoas_options

            coordenador = col2.selectbox(
                "Coordenador(a)",
                options=coordenador_options,
                format_func=lambda x:
                    "" if x == "" else
                    df_pessoas_ativas.loc[
                        df_pessoas_ativas["_id"].astype(str) == x,
                        "nome_completo"
                    ].values[0],
                index=0
            )

            gestores = col3.multiselect(
                "Gestores(as) do projeto",
                options=pessoas_options,
                format_func=lambda x: df_pessoas_ativas
                    .loc[
                        df_pessoas_ativas["_id"].astype(str) == x,
                        "nome_completo"
                    ]
                    .values[0],
                placeholder=""
            )

            # Campos não utilizados no estratégico
            contrapartida = 0
            doador = None
            regioes_atuacao = []
            orcamento_por_ano = {}
            data_inicio = None
            data_fim = None

            st.write("")


        # =========================================================
        # FORMULÁRIO COMPLETO
        # =========================================================

        else:
        
            # --- Colunas ---
            col1, col2 = st.columns(2)

            # --- Código ---
            codigo = col1.text_input("Código", value="")

            # --- Sigla ---
            sigla = col2.text_input("Sigla", value="")

            # --- Nome do projeto ---
            nome_do_projeto = st.text_input("Nome do Projeto", value="")
            
            col1, col2, col3 = st.columns(3)

            # --- Status ---
            status = col1.selectbox(
            "Situação",
                options=OPCOES_SITUACAO_PROJETO,
                index=None,
                placeholder=""
            )

            # --- Datas ---
            data_inicio = col2.date_input("Data de início", value=datetime.date.today(), format="DD/MM/YYYY")
            data_fim = col3.date_input("Data de fim", value=datetime.date.today(), format="DD/MM/YYYY")
            
            # -----------------------------------
            # Pessoas ativas (para coordenador e gestores)
            # -----------------------------------
            df_pessoas_ativas = df_pessoas[df_pessoas["status"] == "ativo"].copy()

            # Lista de opções (ObjectId como string)
            pessoas_options = df_pessoas_ativas["_id"].astype(str).tolist()

            # --- Coordenador ---
            coordenador_options = [""] + pessoas_options
            
            col1, col2, col3 = st.columns(3)

            coordenador = col1.selectbox(
                "Coordenador(a)",
                options=coordenador_options,
                format_func=lambda x: "" if x == "" else df_pessoas_ativas
                    .loc[df_pessoas_ativas["_id"].astype(str) == x, "nome_completo"]
                    .values[0],
                index=0
            )
            
            # --- Programa / Área ---
            programa_options = [""] + list(mapa_programa.keys())
            programas_selecionados = col2.multiselect(
                "Programa / Área",
                options=programa_options,
                format_func=lambda x: "" if x == "" else mapa_programa[x],
                placeholder=""
            )

            # --- Doador ---
            doador_options = [""] + list(mapa_doador.keys())
            doador = col3.selectbox(
                "Doador",
                options=doador_options,
                format_func=lambda x: "" if x=="" else mapa_doador[x],
                index=0
            )

            # Gestores do projeto: aplicável somente aos projetos executados pelo ISPN.
            gestores = []

            if tipo_projeto == "Executado pelo ISPN":

                gestores = st.multiselect(
                    "Gestores(as) do projeto",
                    options=pessoas_options,
                    format_func=lambda x: df_pessoas_ativas
                        .loc[df_pessoas_ativas["_id"].astype(str) == x, "nome_completo"]
                        .values[0],
                    placeholder=""
                )


            # -----------------------------------
            # Objetivo geral
            # -----------------------------------

            objetivo_geral = st.text_area(
                "Objetivo Geral",
                value=""
            )

            # -----------------------------------
            # Resumo do projeto
            # -----------------------------------

            resumo_projeto = st.text_area(
                "Resumo do projeto (sem resultados, máximo de 2000 caracteres)",
                value="",
                max_chars=2000
            )



            # =========================================================
            # INFORMAÇÕES FINANCEIRAS
            # =========================================================
            
            st.divider()
            
            st.subheader("Informações financeiras")
            st.write("")

            col1, col2, col3 = st.columns(3)

            # --- Moeda ---
            moeda_options = ["", "Dólares", "Reais", "Euros"]
            moeda = col1.selectbox("Moeda", options=moeda_options, index=0)

            # --- Valor ---
            valor = col2.number_input(
                "Valor",
                value=0.00,
                step=0.01,
                min_value=0.0,
                format="%.2f"
            )

            # Contrapartida: aplicável somente aos projetos executados pelo ISPN.
            contrapartida = 0.0

            if tipo_projeto == "Executado pelo ISPN":

                contrapartida = col3.number_input(
                    "Contrapartida",
                    value=0.00,
                    step=0.01,
                    min_value=0.0,
                    format="%.2f"
                )
            
            # Orçamento por ano: aplicável somente aos projetos executados pelo ISPN.
            orcamento_por_ano = {}

            if tipo_projeto == "Executado pelo ISPN":

                anos_projeto = gerar_anos_intervalo(data_inicio, data_fim)

                if anos_projeto:

                    cols = st.columns(len(anos_projeto))

                    for i, ano in enumerate(anos_projeto):

                        valor_ano = cols[i].number_input(
                            f"Orçamento de {ano}",
                            min_value=0.0,
                            value=0.0,
                            step=0.01,
                            format="%.2f",
                            key=f"orcamento_{ano}"
                        )

                        orcamento_por_ano[str(ano)] = valor_ano

                else:
                    st.warning("Defina as datas para lançar o orçamento por ano.")
            
            st.divider()
            
            ######################################################################
            # REGIÕES DE ATUAÇÃO
            ######################################################################

            st.subheader("Regiões de atuação")
            st.write("")

            # Criar dicionário código_uf -> sigla
            codigo_uf_para_sigla = {
                '11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO',
                '21': 'MA', '22': 'PI', '23': 'CE', '24': 'RN', '25': 'PB', '26': 'PE', '27': 'AL', '28': 'SE', '29': 'BA',
                '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP',
                '41': 'PR', '42': 'SC', '43': 'RS',
                '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF'
            }
            
            uf_codigo_para_label = {
                uf["codigo_uf"]: f"{uf['nome_uf']} ({uf['codigo_uf']})"
                for uf in dados_ufs
            }


            # Criar mapeamento código -> "Município - UF"
            municipios_codigo_para_label = {
                int(m["codigo_municipio"]): f"{m['nome_municipio']} - {codigo_uf_para_sigla[str(m['codigo_municipio'])[:2]]}"
                for m in dados_municipios
            }
            
            biomas_codigo_para_label = {
                b["codigo_bioma"]: f"{b['nome_bioma']} ({b['codigo_bioma']})"
                for b in dados_biomas
            }

            assent_codigo_para_label = {
                a["codigo_assentamento"]: f"{a['nome_assentamento']} ({a['codigo_assentamento']})"
                for a in dados_assentamentos
            }

            quilombo_codigo_para_label = {
                q["codigo_quilombo"]: f"{q['nome_quilombo']} ({q['codigo_quilombo']})"
                for q in dados_quilombos
            }

            ti_codigo_para_label = {
                ti["codigo_ti"]: f"{ti['nome_ti']} ({ti['codigo_ti']})"
                for ti in dados_ti
            }

            uc_codigo_para_label = {
                u["codigo_uc"]: f"{u['nome_uc']} ({u['codigo_uc']})"
                for u in dados_uc
            }

            bacia_macro_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_macro
            }

            bacia_meso_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_meso
            }

            bacia_micro_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_micro
            }
            

            # ----------------------- TERRAS INDÍGENAS -----------------------
            col1, col2, col3 = st.columns(3)

            ufs_selecionadas = col1.multiselect(
                "Estados",
                options=sorted(uf_codigo_para_label.values()),
                placeholder=""
            )

            municipios_selecionadas = col2.multiselect(
                "Municípios",
                options=sorted(municipios_codigo_para_label.values()),
                placeholder=""
            )

            biomas_selecionados = col3.multiselect(
                "Biomas",
                options=sorted(biomas_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- TERRAS INDÍGENAS -----------------------
            col1, col2 = st.columns(2)

            tis_selecionadas = col1.multiselect(
                "Terras Indígenas",
                options=sorted(ti_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- UNIDADES DE CONSERVAÇÃO -----------------------
            ucs_selecionadas = col2.multiselect(
                "Unidades de Conservação",
                options=sorted(uc_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- ASSENTAMENTOS -----------------------
            col1, col2 = st.columns(2)
            assentamentos_selecionados = col1.multiselect(
                "Assentamentos",
                options=sorted(assent_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- QUILOMBOS -----------------------
            quilombos_selecionados = col2.multiselect(
                "Quilombos",
                options=sorted(quilombo_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- BACIAS HIDROGRÁFICAS -----------------------
            col1, col2, col3 = st.columns(3)

            bacias_macro_sel = col1.multiselect(
                "Bacias Hidrográficas - Nível 2",
                options=sorted(bacia_macro_codigo_para_label.values()),
                placeholder=""
            )

            bacias_meso_sel = col2.multiselect(
                "Bacias Hidrográficas - Nível 3",
                options=sorted(bacia_meso_codigo_para_label.values()),
                placeholder=""
            )

            bacias_micro_sel = col3.multiselect(
                "Bacias Hidrográficas - Nível 4",
                options=sorted(bacia_micro_codigo_para_label.values()),
                placeholder=""
            )

            # ----------------------- OBSERVAÇÕES -----------------------
            observacoes_regioes = st.text_area(
                "Observações",
                value="",
                placeholder="Informações adicionais sobre as regiões de atuação"
            )
    
            st.write('')




        # ----------------------------------------------------------
        # ADAPTAÇÃO E MITIGAÇÃO DAS MUDANÇAS CLIMÁTICAS
        # ----------------------------------------------------------


        col1, col2 = st.columns(2)

        adaptacao = col1.toggle(
            "Contribui com a adaptação às mudanças climáticas",
            value=False
        )

        mitigacao = col2.toggle(
            "Contribui para a mitigação das mudanças climáticas",
            value=False
        )

        st.write("")




        # --- Botão de salvar ---
        submit = st.form_submit_button("Cadastrar", icon=":material/save:", width=200, type="primary")
        if submit:
            
            # --- Validar unicidade de sigla e código ---
            sigla_existente = (df_projetos_ispn["sigla"] == sigla).any()
            codigo_existente = (df_projetos_ispn["codigo"] == codigo).any()

            if sigla_existente:
                st.warning(f"A sigla '{sigla}' já está cadastrada em outro projeto. Escolha outra.")
                
            elif codigo_existente:
                st.warning(f"O código '{codigo}' já está cadastrado em outro projeto. Escolha outro.")

            # ==========================================================
            # SALVAR PROJETO ESTRATÉGICO
            # ==========================================================

            elif projeto_estrategico:

                projeto_id = bson.ObjectId()

                coordenador_objid = (
                    bson.ObjectId(coordenador)
                    if coordenador else None
                )

                programas_objids = [
                    bson.ObjectId(p)
                    for p in programas_selecionados
                ] if programas_selecionados else []

                gestores_objids = [
                    bson.ObjectId(g)
                    for g in gestores
                ] if gestores else []

                doc = {
                    "_id": projeto_id,
                    "tipo_projeto": tipo_projeto,
                    "codigo": codigo,
                    "sigla": sigla,
                    "nome_do_projeto": nome_do_projeto,
                    "status": "Estratégico",
                    "coordenador": coordenador_objid,
                    "programas": programas_objids,
                    "gestores": gestores_objids,
                }

                projetos_ispn.insert_one(doc)

                st.success("Projeto estratégico cadastrado com sucesso!")

                time.sleep(2)
                st.rerun()
                
            else:
                # --- Criar ObjectIds ---
                projeto_id = bson.ObjectId()
                coordenador_objid = bson.ObjectId(coordenador) if coordenador else None
                gestores_objids = [bson.ObjectId(g) for g in gestores] if gestores else []
                doador_objid = bson.ObjectId(doador) if doador else None
                programas_objids = [bson.ObjectId(p) for p in programas_selecionados] if programas_selecionados else []

                # ----------------------------------------------------------
                # MONTAR LISTA DE REGIÕES DE ATUAÇÃO PARA SALVAR NO MONGODB
                # ----------------------------------------------------------

                # Função auxiliar
                def get_codigo_por_label(dicionario, valor):
                    return next((codigo for codigo, label in dicionario.items() if label == valor), None)

                regioes_atuacao = []

                # Tipos simples com lookup
                for tipo, selecionados, dicionario in [
                    ("uf", ufs_selecionadas, uf_codigo_para_label),
                    ("municipio", municipios_selecionadas, municipios_codigo_para_label),
                    ("bioma", biomas_selecionados, biomas_codigo_para_label),
                    ("terra_indigena", tis_selecionadas, ti_codigo_para_label),
                    ("uc", ucs_selecionadas, uc_codigo_para_label),
                    ("assentamento", assentamentos_selecionados, assent_codigo_para_label),
                    ("quilombo", quilombos_selecionados, quilombo_codigo_para_label),
                    ("bacia_micro", bacias_micro_sel, bacia_micro_codigo_para_label),
                    ("bacia_meso", bacias_meso_sel, bacia_meso_codigo_para_label),
                    ("bacia_macro", bacias_macro_sel, bacia_macro_codigo_para_label),
                ]:
                    for item in selecionados:
                        codigo_atuacao = get_codigo_por_label(dicionario, item)
                        if codigo_atuacao:
                            regioes_atuacao.append({"tipo": tipo, "codigo": codigo_atuacao})

                # ----------------------------------------------------------

                # Monta os dados gerais do projeto.
                doc = {
                    "_id": projeto_id,
                    "tipo_projeto": tipo_projeto,
                    "codigo": codigo,
                    "sigla": sigla,
                    "nome_do_projeto": nome_do_projeto,
                    "status": status,
                    "moeda": moeda,
                    "valor": float_to_br(valor),
                    "coordenador": coordenador_objid,
                    "doador": doador_objid if doador else None,
                    "programas": programas_objids,
                    "data_inicio_contrato": (
                        data_inicio.strftime("%d/%m/%Y")
                        if data_inicio else None
                    ),
                    "data_fim_contrato": (
                        data_fim.strftime("%d/%m/%Y")
                        if data_fim else None
                    ),
                    "objetivo_geral": objetivo_geral,
                    "resumo_projeto": resumo_projeto,
                    "regioes_atuacao": regioes_atuacao,
                    "observacoes_regioes": observacoes_regioes,
                    "adaptacao": adaptacao,
                    "mitigacao": mitigacao,
                }

                # Inclui os campos complementares somente para projetos executados pelo ISPN.
                if tipo_projeto == "Executado pelo ISPN":

                    doc.update({
                        "valor_contrapartida": float_to_br(contrapartida),
                        "gestores": gestores_objids,
                        "orcamento_por_ano": {
                            ano: float_to_br(v)
                            for ano, v in orcamento_por_ano.items()
                            if v > 0
                        },
                    })

                # --- Inserir no MongoDB ---
                projetos_ispn.insert_one(doc)
                st.success("Projeto cadastrado com sucesso!", icon=":material/check:")
                time.sleep(3)
                st.rerun()


def normalizar_texto(txt):
    if not txt:
        return None
    return " ".join(txt.split())


# Função do diálogo para gerenciar projeto
@st.dialog("Editar Projeto", width="large")
def dialog_editar_projeto():
    

    ######################################################################
    # CARREGAR DADOS DA COLEÇÃO ufs_municipios
    ######################################################################

    colecao_ufs = db["ufs_municipios"]

    # ---- Buscar todos os documentos ----
    docs = list(colecao_ufs.find({}))

    # Inicializar variáveis
    dados_ufs = []
    dados_municipios = []
    dados_biomas = []
    dados_assentamentos = []
    dados_ti = []
    dados_quilombos = []
    dados_uc = []


    # Encontrar o documento que tem o campo bacias_hidrograficas
    doc_bacias = next((d for d in docs if "bacias_hidrograficas" in d), None)
    bacias = doc_bacias.get("bacias_hidrograficas", []) if doc_bacias else []

    # Normalizar os dados das bacias (criar dict padronizado)
    dados_bacias_macro = [
        {"codigo": b["codigo_bacia_nivel_2"], "label": b["nome_bacia_nivel_2"]}
        for b in bacias if "nome_bacia_nivel_2" in b
    ]

    dados_bacias_meso = [
        {"codigo": b["codigo_bacia_nivel_3"], "label": b["nome_bacia_nivel_3"]}
        for b in bacias if "nome_bacia_nivel_3" in b
    ]

    dados_bacias_micro = [
        {"codigo": b["codigo_bacia_nivel_4"], "label": b["nome_bacia_nivel_4"]}
        for b in bacias if "nome_bacia_nivel_4" in b
    ]
    

    # ---- Identificar cada documento pela chave existente ----
    for doc in docs:
        if "ufs" in doc:
            dados_ufs = doc["ufs"]

        elif "municipios" in doc:
            dados_municipios = doc["municipios"]
        
        elif "biomas" in doc:
            dados_biomas = doc["biomas"]

        elif "assentamentos" in doc:
            dados_assentamentos = doc["assentamentos"]

        elif "tis" in doc:
            dados_ti = doc["tis"]

        elif "quilombos" in doc:
            dados_quilombos = doc["quilombos"]

        elif "ucs" in doc:
            dados_uc = doc["ucs"]

    projeto_info = df_projetos_ispn[df_projetos_ispn["sigla"] == projeto_selecionado].iloc[0]

    # Identifica o tipo de projeto cadastrado.
    tipo_projeto = projeto_info.get("tipo_projeto", "Executado pelo ISPN")

    projeto_estrategico = (
        tipo_projeto == "Projeto estratégico"
    )

    projeto_responsavel_financeiro = (
        tipo_projeto == "Responsável financeiro"
    )

    orcamento_existente = projeto_info.get("orcamento_por_ano", {})

    # Se vier None, float, NaN, etc → vira dict vazio
    if not isinstance(orcamento_existente, dict):
        orcamento_existente = {}

    # ==============================================================
    # INTERFACE DO DIÁLOGO DE EDITAR PROJETO
    # ==============================================================

        
    st.write("")

    with st.form("form_editar_projeto", border=False):



        # =========================================================
        # FORMULÁRIO REDUZIDO - PROJETO ESTRATÉGICO
        # =========================================================

        if projeto_estrategico:

            col1, col2, col3 = st.columns(3)

            # Código
            codigo = col1.text_input("Código", value="")

            # Sigla
            sigla = col2.text_input("Sigla", value="")

            # Status fixo
            status = "Estratégico"

            col3.text_input(
                "Status",
                value="Estratégico",
                disabled=True
            )

            # Nome do projeto
            nome_do_projeto = st.text_input(
                "Nome do projeto",
                value=""
            )

            col1, col2, col3 = st.columns(3)

            # Pessoas ativas
            df_pessoas_ativas = df_pessoas[
                df_pessoas["status"] == "ativo"
            ].copy()

            pessoas_options = (
                df_pessoas_ativas["_id"]
                .astype(str)
                .tolist()
            )

            # Programa / Área
            programa_options = [""] + list(mapa_programa.keys())

            programas_selecionados = col1.multiselect(
                "Programa / Área",
                options=programa_options,
                format_func=lambda x:
                    "" if x == "" else mapa_programa[x],
                placeholder=""
            )

            coordenador_options = [""] + pessoas_options

            coordenador = col2.selectbox(
                "Coordenador(a)",
                options=coordenador_options,
                format_func=lambda x:
                    "" if x == "" else
                    df_pessoas_ativas.loc[
                        df_pessoas_ativas["_id"].astype(str) == x,
                        "nome_completo"
                    ].values[0],
                index=0
            )

            gestores = col3.multiselect(
                "Gestores(as) do projeto",
                options=pessoas_options,
                format_func=lambda x: df_pessoas_ativas
                    .loc[
                        df_pessoas_ativas["_id"].astype(str) == x,
                        "nome_completo"
                    ]
                    .values[0],
                placeholder=""
            )

            # Campos não utilizados no estratégico
            contrapartida = 0
            doador = None
            regioes_atuacao = []
            orcamento_por_ano = {}
            data_inicio = None
            data_fim = None


        # =========================================================
        # FORMULÁRIO COMPLETO
        # =========================================================

        else:

            # Inicializa os campos que podem não ser apresentados.
            gestores = []
            contrapartida = 0
            orcamento_por_ano = {}



        
            #######################################################################
            # DADOS DO PROJETO
            #######################################################################
            
            st.subheader("Dados do projeto")
            st.write("")

            col1, col2 = st.columns(2)
            
            # Código
            codigo = col1.text_input("Código", value=projeto_info.get("codigo", ""))
            
            # Sigla
            sigla = col2.text_input("Sigla", value=projeto_info.get("sigla", ""))
            
            # Nome do projeto
            nome_do_projeto = st.text_input("Nome do Projeto", value=projeto_info.get("nome_do_projeto", ""))

            col1, col2, col3 = st.columns(3)

            # Status
            status_atual = projeto_info.get("status", "")
            index_status = (
                OPCOES_SITUACAO_PROJETO.index(status_atual)
                if status_atual in OPCOES_SITUACAO_PROJETO
                else None
            )

            status = col1.selectbox(
                "Situação",
                options=OPCOES_SITUACAO_PROJETO,
                index=index_status,
                placeholder=""
            )

            # Datas
            data_inicio_raw = projeto_info.get("data_inicio_contrato")

            data_inicio = col2.date_input(
                "Data de início",
                value=(
                    pd.to_datetime(data_inicio_raw, errors="coerce").date()
                    if data_inicio_raw and not pd.isna(pd.to_datetime(data_inicio_raw, errors="coerce"))
                    else None
                ),
                format="DD/MM/YYYY"
            )

            data_fim_raw = projeto_info.get("data_fim_contrato")

            data_fim = col3.date_input(
                "Data de fim",
                value=(
                    pd.to_datetime(data_fim_raw, errors="coerce").date()
                    if data_fim_raw and not pd.isna(pd.to_datetime(data_fim_raw, errors="coerce"))
                    else None
                ),
                format="DD/MM/YYYY"
            )
            
            # -----------------------------------
            # Pessoas ativas (base para selects)
            # -----------------------------------
            df_pessoas_ativas = df_pessoas[df_pessoas["status"] == "ativo"].copy()

            pessoas_ativas_options = df_pessoas_ativas["_id"].astype(str).tolist()

            # Coordenador atual
            coordenador_atual_obj = projeto_info.get("coordenador")
            coordenador_atual_str = str(coordenador_atual_obj) if coordenador_atual_obj else ""

            # Opções: pessoas ativas + coordenador atual (se não estiver ativo)
            coordenador_options = pessoas_ativas_options.copy()

            if coordenador_atual_str and coordenador_atual_str not in coordenador_options:
                coordenador_options.insert(0, coordenador_atual_str)

            coordenador_options = [""] + coordenador_options

            index_coordenador = (
                coordenador_options.index(coordenador_atual_str)
                if coordenador_atual_str in coordenador_options
                else 0
            )

            coordenador = col1.selectbox(
                "Coordenador(a)",
                options=coordenador_options,
                format_func=lambda x: "" if x == "" else df_pessoas
                    .loc[df_pessoas["_id"].astype(str) == x, "nome_completo"]
                    .values[0],
                index=index_coordenador
            )

            # Programa / Área
            mapa_programa_str = {str(k): v for k, v in mapa_programa.items()}

            programa_options = list(mapa_programa_str.keys())
            programas_atuais = projeto_info.get("programas", [])

            # Garante lista
            if not isinstance(programas_atuais, list):
                programas_atuais = [programas_atuais] if programas_atuais else []

            # Converte para string e remove inválidos
            programas_atuais_str = [
                str(p) for p in programas_atuais
                if p and str(p) != "nan"
            ]

            # Mantém apenas os que existem nas opções
            programas_atuais_str = [
                p for p in programas_atuais_str
                if p in programa_options
            ]

            programa_options = list(mapa_programa_str.keys())

            programas_selecionados = col2.multiselect(
                "Programa / Área",
                options=programa_options,
                default=programas_atuais_str,
                format_func=lambda x: mapa_programa_str[x],
                placeholder=""
            )
            
            # Doador
            doador_options = list(mapa_doador.keys())
            doador_atual = projeto_info.get("doador", "")
            index_doador = doador_options.index(doador_atual) if doador_atual in doador_options else 0
            doador = col3.selectbox(
                "Doador",
                options=doador_options,
                format_func=lambda x: mapa_doador[x],
                index=index_doador
            )
            
            # -----------------------------------
            # Gestores do projeto
            # -----------------------------------

            gestores = []

            # Exibe gestores somente para projetos executados pelo ISPN e estratégicos.
            if tipo_projeto in (
                "Executado pelo ISPN",
                "Projeto estratégico"
            ):

                gestores_raw = projeto_info.get("gestores", [])

                if not isinstance(gestores_raw, list):
                    gestores_raw = []

                gestores_atuais = [str(g) for g in gestores_raw if g]

                gestores_options = pessoas_ativas_options.copy()

                for g in gestores_atuais:
                    if g not in gestores_options:
                        gestores_options.append(g)

                gestores = st.multiselect(
                    "Gestores(as) do projeto",
                    options=gestores_options,
                    default=gestores_atuais,
                    format_func=lambda x: df_pessoas
                        .loc[
                            df_pessoas["_id"].astype(str) == x,
                            "nome_completo"
                        ]
                        .values[0],
                    placeholder=""
                )

            # -----------------------------------
            # Objetivo geral
            # -----------------------------------

            objetivo_geral = st.text_area(
                "Objetivo Geral",
                value=str(projeto_info.get("objetivo_geral", "")) if pd.notna(projeto_info.get("objetivo_geral")) else ""
            )

            # -----------------------------------
            # Resumo do projeto
            # -----------------------------------

            resumo_projeto = st.text_area(
                "Resumo do projeto (sem resultados, máximo de 2000 caracteres)",
                max_chars=2000,
                value=str(projeto_info.get("resumo_projeto", "")) if pd.notna(projeto_info.get("resumo_projeto")) else ""
            )




            #######################################################################
            # INFORMAÇÕES FINANCEIRAS
            #######################################################################
            
            st.divider()
            
            st.subheader("Informações Financeiras")
            st.write("")

            col1, col2, col3 = st.columns(3)

            # Moeda
            moeda_options = ["", "Dólares", "Reais", "Euros"]
            moeda_atual = projeto_info.get("moeda", "")
            index_atual = moeda_options.index(moeda_atual) if moeda_atual in moeda_options else 0

            moeda = col1.selectbox(
                "Moeda",
                options=moeda_options,
                index=index_atual
            )

            # Valor
            valor_atual = br_to_float(projeto_info.get("valor", "0"))

            valor = col2.number_input(
                "Valor",
                value=valor_atual,
                step=0.01,
                min_value=0.0,
                format="%.2f"
            )

            # Contrapartida: aplicável somente aos projetos executados pelo ISPN.
            contrapartida = 0

            if tipo_projeto == "Executado pelo ISPN":

                contrapartida_atual = br_to_float(
                    projeto_info.get("valor_contrapartida", "0")
                )

                contrapartida = col3.number_input(
                    "Contrapartida",
                    value=contrapartida_atual,
                    step=0.01,
                    min_value=0.0,
                    format="%.2f"
                )


            # Orçamento por ano: aplicável somente aos projetos executados pelo ISPN.
            orcamento_por_ano = {}

            if tipo_projeto == "Executado pelo ISPN":

                anos_projeto = gerar_anos_intervalo(data_inicio, data_fim)

                if anos_projeto:

                    cols = st.columns(len(anos_projeto))

                    for i, ano in enumerate(anos_projeto):

                        valor_existente = br_to_float(
                            orcamento_existente.get(str(ano), "0")
                        )

                        valor_ano = cols[i].number_input(
                            f"Orçamento de {ano}",
                            min_value=0.0,
                            value=valor_existente,
                            step=0.01,
                            format="%.2f",
                            key=f"orcamento_{ano}"
                        )

                        orcamento_por_ano[str(ano)] = valor_ano

                else:
                    st.warning("Defina as datas para lançar o orçamento por ano.")




            ######################################################################
            # REGIÕES DE ATUAÇÃO
            ######################################################################

            st.divider()

            # --- Carrega dados do Mongo ---
            doc_ufs = colecao_ufs.find_one({"ufs": {"$exists": True}})
            doc_municipios = colecao_ufs.find_one({"municipios": {"$exists": True}})

            dados_ufs = doc_ufs.get("ufs", []) if doc_ufs else []
            dados_municipios = doc_municipios.get("municipios", []) if doc_municipios else []

            # Criar dicionário código_uf -> sigla
            codigo_uf_para_sigla = {
                '11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO',
                '21': 'MA', '22': 'PI', '23': 'CE', '24': 'RN', '25': 'PB', '26': 'PE', '27': 'AL', '28': 'SE', '29': 'BA',
                '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP',
                '41': 'PR', '42': 'SC', '43': 'RS',
                '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF'
            }
            
            uf_codigo_para_label = {
                uf["codigo_uf"]: f"{uf['nome_uf']} ({uf['codigo_uf']})"
                for uf in dados_ufs
            }


            # Criar mapeamento código -> "Município - UF"
            municipios_codigo_para_label = {
                int(m["codigo_municipio"]): f"{m['nome_municipio']} - {codigo_uf_para_sigla[str(m['codigo_municipio'])[:2]]}"
                for m in dados_municipios
            }
            
            biomas_codigo_para_label = {
                b["codigo_bioma"]: f"{b['nome_bioma']} ({b['codigo_bioma']})"
                for b in dados_biomas
            }

            assent_codigo_para_label = {
                a["codigo_assentamento"]: f"{a['nome_assentamento']} ({a['codigo_assentamento']})"
                for a in dados_assentamentos
            }

            quilombo_codigo_para_label = {
                q["codigo_quilombo"]: f"{q['nome_quilombo']} ({q['codigo_quilombo']})"
                for q in dados_quilombos
            }

            ti_codigo_para_label = {
                ti["codigo_ti"]: f"{ti['nome_ti']} ({ti['codigo_ti']})"
                for ti in dados_ti
            }

            uc_codigo_para_label = {
                u["codigo_uc"]: f"{u['nome_uc']} ({u['codigo_uc']})"
                for u in dados_uc
            }

            bacia_macro_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_macro
            }

            bacia_meso_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_meso
            }

            bacia_micro_codigo_para_label = {
                b["codigo"]: f"{b['label']} ({b['codigo']})" 
                for b in dados_bacias_micro
            }

            # -------------------- VALORES PADRÃO (REGIÕES JÁ CADASTRADAS) --------------------
            regioes = projeto.get("regioes_atuacao", [])

            ufs_default = [r["codigo"] for r in regioes if r["tipo"] == "uf"]
            muni_default = [r["codigo"] for r in regioes if r["tipo"] == "municipio"]
            biomas_default = [r["codigo"] for r in regioes if r["tipo"] == "bioma"]
            ti_default = [r["codigo"] for r in regioes if r["tipo"] == "terra_indigena"]
            uc_default = [r["codigo"] for r in regioes if r["tipo"] == "uc"]
            assent_default = [r["codigo"] for r in regioes if r["tipo"] == "assentamento"]
            quilombo_default = [r["codigo"] for r in regioes if r["tipo"] == "quilombo"]
            bacia_micro_default = [r["codigo"] for r in regioes if r["tipo"] == "bacia_micro"]
            bacia_meso_default = [r["codigo"] for r in regioes if r["tipo"] == "bacia_meso"]
            bacia_macro_default = [r["codigo"] for r in regioes if r["tipo"] == "bacia_macro"]
            
            st.subheader("Regiões de atuação")
            st.write("")

            # ----------------------- ESTADOS, MUNICÍPIOS E BIOMAS -----------------------
            col1, col2, col3 = st.columns(3)

            ufs_selecionadas = col1.multiselect(
                "Estados",
                options=sorted(uf_codigo_para_label.values()),
                default=[uf_codigo_para_label[c] for c in ufs_default if c in uf_codigo_para_label],
                placeholder=""
            )

            municipios_selecionadas = col2.multiselect(
                "Municípios",
                options=sorted(municipios_codigo_para_label.values()),
                default=[municipios_codigo_para_label[c] for c in muni_default if c in municipios_codigo_para_label],
                placeholder=""
            )

            biomas_selecionados = col3.multiselect(
                "Biomas",
                options=sorted(biomas_codigo_para_label.values()),
                default=[biomas_codigo_para_label[c] for c in biomas_default if c in biomas_codigo_para_label],
                placeholder=""
            )

            # ----------------------- UNIDADES DE CONSERVAÇÃO -----------------------

            col1, col2 = st.columns(2)

            ucs_selecionadas = col1.multiselect(
                "Unidades de Conservação",
                options=sorted(uc_codigo_para_label.values()),
                default=[uc_codigo_para_label[c] for c in uc_default if c in uc_codigo_para_label],
                placeholder=""
            )

            # ----------------------- TERRAS INDÍGENAS -----------------------
            
            tis_selecionadas = col2.multiselect(
                "Terras Indígenas",
                options=sorted(ti_codigo_para_label.values()),  # lista de labels
                default=[ti_codigo_para_label[c] for c in ti_default if c in ti_codigo_para_label],
                placeholder=""
            )

            # ----------------------- ASSENTAMENTOS -----------------------
            
            col1, col2 = st.columns(2)
            
            assentamentos_selecionados = col1.multiselect(
                "Assentamentos",
                options=sorted(assent_codigo_para_label.values()),
                default=[assent_codigo_para_label[c] for c in assent_default],
                placeholder=""
            )

            # ----------------------- QUILOMBOS -----------------------
            quilombos_selecionados = col2.multiselect(
                "Quilombos",
                options=sorted(quilombo_codigo_para_label.values()),
                default=[quilombo_codigo_para_label[c] for c in quilombo_default],
                placeholder=""
            )

            # ----------------------- BACIAS HIDROGRÁFICAS -----------------------
            col1, col2, col3 = st.columns(3)
            
            bacias_macro_sel = col1.multiselect(
                "Bacias Hidrográficas - Nível 2",
                options=sorted(bacia_macro_codigo_para_label.values()),
                default=[bacia_macro_codigo_para_label[c] for c in bacia_macro_default],
                placeholder=""
            )
            

            bacias_meso_sel = col2.multiselect(
                "Bacias Hidrográficas - Nível 3",
                options=sorted(bacia_meso_codigo_para_label.values()),
                default=[bacia_meso_codigo_para_label[c] for c in bacia_meso_default],
                placeholder=""
            )
            
            bacias_micro_sel = col3.multiselect(
                "Bacias Hidrográficas - Nível 4",
                options=sorted(bacia_micro_codigo_para_label.values()),
                default=[bacia_micro_codigo_para_label[c] for c in bacia_micro_default],
                placeholder=""
            )

            # ----------------------- OBSERVAÇÕES -----------------------
            observacoes_regioes_atual = projeto_info.get("observacoes_regioes", "")

            observacoes_regioes = st.text_area(
                "Observações",
                value=str(observacoes_regioes_atual) if pd.notna(observacoes_regioes_atual) else "",
                placeholder="Informações adicionais sobre as regiões de atuação"
            )

            st.write('')


            # ADAPTAÇÃO E MITIGAÇÃO DAS MUDANÇAS CLIMÁTICAS
            col1, col2 = st.columns(2)

            adaptacao = col1.toggle(
                "Contribui com a adaptação às mudanças climáticas",
                value=projeto_info.get("adaptacao", False)
            )

            mitigacao = col2.toggle(
                "Contribui para a mitigação das mudanças climáticas",
                value=projeto_info.get("mitigacao", False)
            )

            st.write("")



            # Botão de salvar
            submit = st.form_submit_button(
                "Salvar",
                icon=":material/save:",
                type="primary",
                width=200
            )



            if submit:
                # Converter coordenador, doador e programa para ObjectId antes de salvar
                coordenador_objid = bson.ObjectId(coordenador) if coordenador else None
                gestores_objids = [bson.ObjectId(g) for g in gestores] if gestores else []
                doador_objid = bson.ObjectId(doador) if doador else None
                programas_objids = [bson.ObjectId(p) for p in programas_selecionados] if programas_selecionados else []


                # Checar duplicidade de sigla
                sigla_existente = ((df_projetos_ispn["sigla"] == sigla) & (df_projetos_ispn["_id"] != projeto_info["_id"])).any()

                # Checar duplicidade de código
                codigo_existente = ((df_projetos_ispn["codigo"] == codigo) & (df_projetos_ispn["_id"] != projeto_info["_id"])).any()

                if sigla_existente:
                    st.warning(f"A sigla '{sigla}' já está cadastrada em outro projeto. Escolha outra.")
                elif codigo_existente:
                    st.warning(f"O código '{codigo}' já está cadastrado em outro projeto. Escolha outro.")
                    
                else:

                    # Função auxiliar
                    def get_codigo_por_label(dicionario, valor):
                        return next((codigo for codigo, label in dicionario.items() if label == valor), None)

                    regioes_atuacao = []

                    # Tipos simples com lookup
                    for tipo, selecionados, dicionario in [
                        ("uf", ufs_selecionadas, uf_codigo_para_label),
                        ("municipio", municipios_selecionadas, municipios_codigo_para_label),
                        ("bioma", biomas_selecionados, biomas_codigo_para_label),
                        ("terra_indigena", tis_selecionadas, ti_codigo_para_label),
                        ("uc", ucs_selecionadas, uc_codigo_para_label),
                        ("assentamento", assentamentos_selecionados, assent_codigo_para_label),
                        ("quilombo", quilombos_selecionados, quilombo_codigo_para_label),
                        ("bacia_micro", bacias_micro_sel, bacia_micro_codigo_para_label),
                        ("bacia_meso", bacias_meso_sel, bacia_meso_codigo_para_label),
                        ("bacia_macro", bacias_macro_sel, bacia_macro_codigo_para_label),
                    ]:
                        for item in selecionados:
                            codigo_atuacao = get_codigo_por_label(dicionario, item)
                            if codigo_atuacao:
                                regioes_atuacao.append({"tipo": tipo, "codigo": codigo_atuacao})

                    # Prepara os dados gerais para atualização do projeto.
                    update_doc = {
                        "codigo": codigo,
                        "sigla": sigla,
                        "nome_do_projeto": nome_do_projeto,
                        "tipo_projeto": tipo_projeto,
                        "moeda": moeda,
                        "valor": float_to_br(valor),
                        "coordenador": coordenador_objid,
                        "doador": doador_objid,
                        "programas": programas_objids,
                        "status": status,
                        "data_inicio_contrato": data_inicio.strftime("%d/%m/%Y"),
                        "data_fim_contrato": data_fim.strftime("%d/%m/%Y"),
                        "objetivo_geral": objetivo_geral,
                        "resumo_projeto": resumo_projeto,
                        "regioes_atuacao": regioes_atuacao,
                        "observacoes_regioes": observacoes_regioes,
                        "adaptacao": adaptacao,
                        "mitigacao": mitigacao,
                    }

                    # Salva os gestores para projetos executados pelo ISPN e estratégicos.
                    if tipo_projeto in (
                        "Executado pelo ISPN",
                        "Projeto estratégico"
                    ):
                        update_doc["gestores"] = gestores_objids

                    # Salva os campos financeiros complementares somente para projetos executados pelo ISPN.
                    if tipo_projeto == "Executado pelo ISPN":

                        update_doc.update({
                            "valor_contrapartida": float_to_br(contrapartida),
                            "orcamento_por_ano": {
                                ano: float_to_br(v)
                                for ano, v in orcamento_por_ano.items()
                                if v > 0
                            },
                        })

                    projetos_ispn.update_one({"_id": projeto_info["_id"]}, {"$set": update_doc})
                    st.success("Projeto atualizado com sucesso!", icon=":material/check:")
                    time.sleep(2)
                    st.rerun()


















        # # ======================================================
        # # FORMULÁRIO DE PROJETO ESTRATÉGICO
        # # ======================================================

        # if projeto_estrategico:

        #     st.subheader("Dados do projeto")
        #     st.write("")

        #     # -----------------------------------
        #     # Pessoas ativas
        #     # -----------------------------------

        #     df_pessoas_ativas = df_pessoas[
        #         df_pessoas["status"] == "ativo"
        #     ].copy()

        #     pessoas_ativas_options = df_pessoas_ativas["_id"].astype(str).tolist()

        #     pessoas_options = (
        #         df_pessoas_ativas["_id"]
        #         .astype(str)
        #         .tolist()
        #     )

        #     coordenador_atual = (
        #         str(projeto_info.get("coordenador"))
        #         if projeto_info.get("coordenador")
        #         else ""
        #     )

        #     coordenador_options = [""] + pessoas_options

        #     if (
        #         coordenador_atual and
        #         coordenador_atual not in coordenador_options
        #     ):
        #         coordenador_options.append(
        #             coordenador_atual
        #         )

        #     # -----------------------------------
        #     # Programas
        #     # -----------------------------------

        #     mapa_programa_str = {
        #         str(k): v
        #         for k, v in mapa_programa.items()
        #     }

        #     programa_options = list(
        #         mapa_programa_str.keys()
        #     )

        #     programas_atuais = projeto_info.get(
        #         "programas",
        #         []
        #     )

        #     if not isinstance(programas_atuais, list):
        #         programas_atuais = []

        #     programas_atuais = [
        #         str(p)
        #         for p in programas_atuais
        #     ]

        #     # -----------------------------------
        #     # Gestores atuais (normalização segura)
        #     # -----------------------------------
        #     gestores_raw = projeto_info.get("gestores", [])

        #     if not isinstance(gestores_raw, list):
        #         gestores_raw = []

        #     gestores_atuais = [str(g) for g in gestores_raw if g]
            
        #     gestores_options = pessoas_ativas_options.copy()

        #     for g in gestores_atuais:
        #         if g not in gestores_options:
        #             gestores_options.append(g)

        #     col1, col2, col3 = st.columns(3)

        #     codigo = col1.text_input(
        #         "Código",
        #         value=projeto_info.get("codigo", "")
        #     )

        #     sigla = col2.text_input(
        #         "Sigla",
        #         value=projeto_info.get("sigla", "")
        #     )

        #     col3.text_input(
        #         "Status",
        #         value="Estratégico",
        #         disabled=True
        #     )

        #     nome_do_projeto = st.text_input(
        #         "Nome do projeto",
        #         value=projeto_info.get("nome_do_projeto", "")
        #     )

        #     col1, col2, col3 = st.columns(3)

        #     programas_selecionados = col1.multiselect(
        #         "Programa / Área",
        #         options=programa_options,
        #         default=programas_atuais,
        #         format_func=lambda x:
        #             mapa_programa_str[x],
        #         placeholder=""
        #     )

        #     coordenador = col2.selectbox(
        #         "Coordenador(a)",
        #         options=coordenador_options,
        #         index=(
        #             coordenador_options.index(coordenador_atual)
        #             if coordenador_atual in coordenador_options
        #             else 0
        #         ),
        #         format_func=lambda x:
        #             "" if x == "" else
        #             df_pessoas.loc[
        #                 df_pessoas["_id"].astype(str) == x,
        #                 "nome_completo"
        #             ].values[0]
        #     )

        #     gestores = col3.multiselect(
        #         "Gestores(as) do projeto",
        #         options=gestores_options,
        #         default=gestores_atuais,
        #         format_func=lambda x: df_pessoas
        #             .loc[df_pessoas["_id"].astype(str) == x, "nome_completo"]
        #             .values[0],
        #         placeholder=""
        #     )

        #     st.write("")

        #     submit = st.form_submit_button(
        #         "Salvar",
        #         icon=":material/save:",
        #         type="primary",
        #         width=200
        #     )

        #     if submit:

        #         coordenador_objid = (
        #             bson.ObjectId(coordenador)
        #             if coordenador else None
        #         )

        #         programas_objids = [
        #             bson.ObjectId(p)
        #             for p in programas_selecionados
        #         ] if programas_selecionados else []

        #         gestores_objids = [bson.ObjectId(g) for g in gestores] if gestores else []

        #         update_doc = {
        #             "codigo": codigo,
        #             "sigla": sigla,
        #             "nome_do_projeto": nome_do_projeto,
        #             "status": "Estratégico",
        #             "tipo_projeto": "estrategico",
        #             "coordenador": coordenador_objid,
        #             "programas": programas_objids,
        #             "gestores": gestores_objids,
        #         }

        #         projetos_ispn.update_one(
        #             {"_id": projeto_info["_id"]},
        #             {"$set": update_doc}
        #         )

        #         st.success(
        #             "Projeto estratégico atualizado com sucesso!"
        #         )

        #         time.sleep(2)
        #         st.rerun()

        # else:









######################################################################################################
# INTERFACE
######################################################################################################


st.header("Projetos do ISPN")

if "projeto_selecionado_projetos" not in st.session_state:
    st.session_state["projeto_selecionado_projetos"] = None

st.write('')


# VISÃO GERAL -------------------------------------------------------------


st.write('')

container_selecao = st.container(horizontal=True, horizontal_alignment="right")

# Botão para cadastrar projeto ------------------------------------
if set(st.session_state.tipo_usuario) & {"admin", "coordenador(a)", "gestao_projetos"}:
    if container_selecao.button("Cadastrar projeto", icon=":material/add:", width=300):
        dialog_cadastrar_projeto()

    st.write('')
    st.write('')



# FILTROS ---------------------------------------------------------------

col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 1])

# Filtro doadores
doadores_disponiveis = sorted(df_projetos_ispn['doador_nome'].unique())
doador_selecionado = col1.selectbox("Doador", options=["Todos"] + doadores_disponiveis, index=0, key="doador")

# Filtro programas
programas_disponiveis = sorted(df_projetos_ispn['programa_nome'].unique())
programa_selecionado = col2.selectbox("Programa", options=["Todos"] + programas_disponiveis, index=0, key='programa_aba1')

# Filtro situação
# Recupera as situações cadastradas, ignorando valores vazios.
situacoes_disponiveis = sorted(
    df_projetos_ispn["status"]
    .dropna()
    .astype(str)
    .unique()
)

# Inclui Todas como primeira opção
situacoes_disponiveis = ["Todos"] + situacoes_disponiveis
# Define índice padrão como "Em andamento", se existir
index_padrao = situacoes_disponiveis.index("Em andamento") if "Em andamento" in situacoes_disponiveis else 0
# Selectbox com valor padrão
status_selecionado = col3.selectbox("Situação", options=situacoes_disponiveis, index=index_padrao, key='situacao')
# status_selecionado = col3.selectbox("Situação", options=["Todas"] + situacoes_disponiveis, index=situacoes_disponiveis.index("Em andamento"), key='situacao')


# Filtro de ano de início
# Pegar o menor e maior anos
anos_disponiveis_inicio = sorted(df_projetos_ispn['data_inicio_contrato'].dt.year.unique())        
anos_disponiveis_inicio = [ano for ano in anos_disponiveis_inicio if not pd.isna(ano)]        # Remove anos vazios
menor_ano_inicio = int(anos_disponiveis_inicio[0])
maior_ano_inicio = int(anos_disponiveis_inicio[-1])
# Faz um range de anos entre o menor e o maior
anos_disponiveis_inicio = [str(ano) for ano in range(menor_ano_inicio, maior_ano_inicio + 1)]
# Input de ano de início
ano_inicio_selecionado = col4.selectbox("Vigentes entre", options=anos_disponiveis_inicio, index=0, key="ano_inicio")

# Filtro de ano de fim
# Pegar o menor e maior anos
anos_disponiveis_fim = sorted(df_projetos_ispn['data_fim_contrato'].dt.year.unique())        
anos_disponiveis_fim = [ano for ano in anos_disponiveis_fim if not pd.isna(ano)]        # Remove anos vazios
menor_ano_fim = anos_disponiveis_fim[0].astype(int)
maior_ano_fim = anos_disponiveis_fim[-1].astype(int)
# Faz um range de anos entre o menor e o maior
anos_disponiveis_fim = [str(ano) for ano in range(menor_ano_fim, maior_ano_fim + 1)]
# Input de ano de fim
ano_fim_selecionado = col5.selectbox("e", options=anos_disponiveis_fim, index=len(anos_disponiveis_fim) - 1, key="ano_fim")

# Filtrando
df_projetos_ispn_filtrado = df_projetos_ispn.copy()

if doador_selecionado != "Todos":
    df_projetos_ispn_filtrado = df_projetos_ispn_filtrado[df_projetos_ispn_filtrado['doador_nome'] == doador_selecionado]

if programa_selecionado != "Todos":
    df_projetos_ispn_filtrado = df_projetos_ispn_filtrado[
        df_projetos_ispn_filtrado["programa_nome"].str.contains(programa_selecionado, na=False)
    ]

if status_selecionado != "Todos":
    df_projetos_ispn_filtrado = df_projetos_ispn_filtrado[df_projetos_ispn_filtrado['status'] == status_selecionado]


# Filtro dos anos
# Converter anos selecionados em datas reais (01/01 e 31/12)
data_inicio_periodo = pd.to_datetime(f"{ano_inicio_selecionado}-01-01")
data_fim_periodo = pd.to_datetime(f"{ano_fim_selecionado}-12-31")

# ----------------------------------------------------------
# FILTRO DE DATAS
# ----------------------------------------------------------

# Projetos estratégicos
mask_estrategicos = (
    df_projetos_ispn_filtrado["tipo_projeto"] == "estrategico"
)

# Projetos normais dentro do intervalo
mask_periodo = (
    (df_projetos_ispn_filtrado['data_fim_contrato'] >= data_inicio_periodo) &
    (df_projetos_ispn_filtrado['data_inicio_contrato'] <= data_fim_periodo)
)

# Mantém:
# - estratégicos
# - normais dentro do período
df_projetos_ispn_filtrado = df_projetos_ispn_filtrado[
    mask_estrategicos | mask_periodo
]

# Fim dos filtros -----------------------------------------------------------------------------

# Contagem de projetos na interface -------------------------------
st.write('')
st.subheader(f'{len(df_projetos_ispn_filtrado)} projetos')
st.write('')


# Define o estado inicial da visualização de detalhes do projeto ou da listagem
if "ver_detalhes_projeto" not in st.session_state:
    st.session_state["ver_detalhes_projeto"] = "lista_de_projetos"







# Abas para separar a listagem de projetos do cronograma
tab_projetos, tab_cronograma = st.tabs([
    "Projetos",
    "Cronograma de contratos"
])


# Aba Projetos ------------------------------------------

with tab_projetos:

    st.write('')

    # LISTA DE PROJETOS

    if st.session_state["ver_detalhes_projeto"] == "lista_de_projetos":

        
        # Selecionando colunas pra mostrar
        df_projetos_ispn_filtrado_show = df_projetos_ispn_filtrado[['sigla', 'nome_do_projeto', 'programa_nome', 'doador_nome', 'valor_com_moeda', 'data_inicio_contrato', 'data_fim_contrato', 'status']]

        # ==========================================================
        # PROJETOS ESTRATÉGICOS
        # Substitui Doador e Datas por "-"
        # ==========================================================

        mask_estrategico = (
            df_projetos_ispn_filtrado["status"] == "Estratégico"
        )

        df_projetos_ispn_filtrado_show.loc[
            mask_estrategico,
            ["doador_nome", "data_inicio_contrato", "data_fim_contrato"]
        ] = ""

        # Formatando as datas
        df_projetos_ispn_filtrado_show = df_projetos_ispn_filtrado_show.copy()



        # Renomeando as colunas
        df_projetos_ispn_filtrado_show = df_projetos_ispn_filtrado_show.rename(columns={
            'sigla': 'Sigla',
            'programa_nome': 'Programa',
            'doador_nome': 'Doador',
            'data_inicio_contrato': 'Início do contrato',
            'data_fim_contrato': 'Fim do contrato',
            'status': 'Situação',
            'valor_com_moeda': 'Valor',
            'nome_do_projeto': 'Nome do projeto'
        })


        # Reorganizar a ordem das colunas
        df_projetos_ispn_filtrado_show = df_projetos_ispn_filtrado_show[
            ["Sigla", "Nome do projeto", "Programa", "Doador", "Valor", 
            "Início do contrato", "Fim do contrato", "Situação"]
        ]

        df_original = df_projetos_ispn_filtrado_show.copy()


        def criar_callback_selecao_projeto(df_visivel, key_df):

            def handle_selecao():
                estado = st.session_state.get(key_df, {})
                linhas = estado.get("selection", {}).get("rows", [])

                # Mantém a lista de projetos quando não há seleção ativa.
                if not linhas:
                    st.session_state["projeto_selecionado_projetos"] = None
                    st.session_state["ver_detalhes_projeto"] = "lista_de_projetos"
                    return

                idx = linhas[0]
                sigla = df_visivel.iloc[idx]["Sigla"]

                # Registra o projeto selecionado e alterna para a visualização de detalhes.
                st.session_state["projeto_selecionado_projetos"] = sigla
                st.session_state["ver_detalhes_projeto"] = "projeto_selecionado"

            return handle_selecao


        key_df = "df_visao_geral"

        callback = criar_callback_selecao_projeto(
            df_projetos_ispn_filtrado_show,
            key_df
        )



        st.dataframe(
            df_projetos_ispn_filtrado_show,
            hide_index=True,
            selection_mode="single-row",
            on_select=callback,
            height="content",
            key=key_df,
            column_config={
                "Abrir": st.column_config.CheckboxColumn(
                    "Abrir",
                    help="Abrir projeto"
                ),
                "Início do contrato": st.column_config.DateColumn(
                    "Início do contrato",
                    format="DD/MM/YYYY"
                ),
                "Fim do contrato": st.column_config.DateColumn(
                    "Fim do contrato",
                    format="DD/MM/YYYY"
                ),
            }
        )








    # DETALHES DO PROJETO

    elif st.session_state["ver_detalhes_projeto"] == "projeto_selecionado":

        # Linha de botões abaixo  das guias
        
        linha_botoes = st.container(horizontal=True, horizontal_alignment="distribute")




        # Botão para VOLTAR à lista de projetos
        if linha_botoes.button(
            "Voltar para lista",
            icon=":material/arrow_back:",
            # width=200,
            type="primary",
        ):
            st.session_state["ver_detalhes_projeto"] = "lista_de_projetos"
            st.session_state["projeto_selecionado_projetos"] = None

            # Remove a seleção persistida no dataframe.
            if "df_visao_geral" in st.session_state:
                del st.session_state["df_visao_geral"]

            st.rerun()





        # ==========================================================
        # PROJETO SELECIONADO
        # ==========================================================

        projeto_selecionado = st.session_state.get("projeto_selecionado_projetos")

        projeto_info = df_projetos_ispn.loc[
            df_projetos_ispn["sigla"] == projeto_selecionado
        ]

        if projeto_info.empty:

            st.session_state["projeto_selecionado_projetos"] = None
            st.stop()

        projeto = projeto_info.iloc[0]

        # Verifica se o projeto é estratégico
        projeto_estrategico = (
            projeto.get("tipo_projeto") == "estrategico"
        )

        # Sigla do projeto
        st.markdown(f"<h3 style='color:#007ad3'>{projeto_selecionado}</h3>", unsafe_allow_html=True)
        st.write('')
        
        # --------------------------------------------------
        # DADOS DO USUÁRIO LOGADO
        # --------------------------------------------------
        usuario_id = str(st.session_state.get("id_usuario"))  
        tipos_usuario = set(st.session_state.tipo_usuario)

        # --------------------------------------------------
        # DADOS DO PROJETO SELECIONADO
        # --------------------------------------------------
        projeto = projeto_info.iloc[0]

        coordenador_projeto_id = str(projeto.get("coordenador")) if projeto.get("coordenador") else None
        programa_projeto_id = str(projeto.get("programa")) if projeto.get("programa") else None

        # --------------------------------------------------
        # ORÇAMENTO POR ANO (TRANSFORMAR EM DATAFRAME)
        # --------------------------------------------------

        orcamento_dict = projeto.get("orcamento_por_ano", {})

        # Garantir que é dict
        if not isinstance(orcamento_dict, dict):
            orcamento_dict = {}

        dados_orcamento = []

        for ano, valor in orcamento_dict.items():
            dados_orcamento.append({
                "Ano": ano,
                "Orçamento": valor
            })

        df_orcamento = pd.DataFrame(dados_orcamento)

        # Ordenar por ano
        if not df_orcamento.empty:
            df_orcamento = df_orcamento.sort_values(by="Ano")
        
        # --------------------------------------------------
        # COORDENADOR DO PROGRAMA
        # --------------------------------------------------
        coordenador_programa_id = None

        if programa_projeto_id:
            coord_prog = df_programas.loc[
                df_programas["_id"].astype(str) == programa_projeto_id,
                "coordenador_id"
            ]

            if not coord_prog.empty and coord_prog.iloc[0]:
                coordenador_programa_id = str(coord_prog.iloc[0])
            
        # --------------------------------------------------
        # GESTORES DO PROJETO
        # --------------------------------------------------
        gestores_raw = projeto.get("gestores", [])

        if not isinstance(gestores_raw, list):
            gestores_raw = []

        gestores_ids = [str(g) for g in gestores_raw if g]

        # --------------------------------------------------
        # REGRAS DE PERMISSÃO
        # --------------------------------------------------
        eh_admin = "admin" in tipos_usuario or "gestao_projetos" in tipos_usuario 
        eh_coord_projeto = usuario_id == coordenador_projeto_id
        eh_coord_programa = usuario_id == coordenador_programa_id
        eh_gestor_projeto = usuario_id in gestores_ids

        pode_gerenciar_projeto = any([
            eh_admin,
            eh_coord_projeto,
            eh_coord_programa,
            eh_gestor_projeto
        ])



        # Botão de gerenciar -------------------
        
        if pode_gerenciar_projeto:
            linha_botoes.button(
                "Gerenciar projeto",
                width=200,
                icon=":material/contract_edit:",
                on_click=dialog_editar_projeto
            )

        # ------------------------------------------

        # Nome do projeto
        st.subheader(
            "**" + 
            df_projetos_ispn.loc[
                df_projetos_ispn['sigla'] == projeto_selecionado, 
                'nome_do_projeto'
            ].squeeze() + 
            "**"
        )

        st.write('')

        # ==========================================================
        # INTERFACE - PROJETO ESTRATÉGICO
        # ==========================================================

        def render_visualizacao_projeto_estrategico():

            st.write("")

            col1, col2= st.columns(2)

            # Programa
            programa = (
                projeto_info["programa_nome"].values[0]
                if not projeto_info.empty else ""
            )

            col1.write(f"**Programa(s):** {programa}")

            # Coordenador
            coordenador_id = (
                projeto_info["coordenador"].values[0]
                if not projeto_info.empty else None
            )

            coordenador_nome = (
                mapa_coordenador.get(str(coordenador_id), "")
                if coordenador_id else ""
            )

            col2.write(f"**Coordenador(a):** {coordenador_nome}")

            col1, col2= st.columns(2)

            # Gestores
            gestores_ids = (
                projeto_info["gestores"].values[0]
                if (
                    not projeto_info.empty
                    and "gestores" in projeto_info.columns
                )
                else []
            )

            if not isinstance(gestores_ids, list):
                gestores_ids = [gestores_ids] if gestores_ids else []

            gestores_nomes = [
                mapa_coordenador.get(str(gestor_id), str(gestor_id))
                for gestor_id in gestores_ids
                if gestor_id
            ]

            gestores_texto = ", ".join(gestores_nomes) if gestores_nomes else "-"

            col1.write(f"**Gestor(es):** {gestores_texto}")

            # Situação
            situacao = (
                df_projetos_ispn.loc[
                    df_projetos_ispn['sigla'] == projeto_selecionado,
                    'status'
                ].values[0]
                if not df_projetos_ispn.loc[
                    df_projetos_ispn['sigla'] == projeto_selecionado
                ].empty
                else ""
            )

            col2.write(f"**Situação:** {situacao}")

            st.write("")



        # ==========================================================
        # INTERFACE - PROJETO NORMAL
        # ==========================================================

        def render_visualizacao_projeto_normal():

            col1, col2, col3 = st.columns(3)

            # Valor
            col1.metric(
                "Valor",
                df_projetos_ispn.loc[
                    df_projetos_ispn['sigla'] == projeto_selecionado,
                    'valor_com_moeda'
                ].values[0]
            )

            # Contrapartida
            col2.metric(
                "Contrapartida",
                df_projetos_ispn.loc[
                    df_projetos_ispn['sigla'] == projeto_selecionado,
                    'contrapartida_com_moeda'
                ].values[0]
            )

            # Orçamento
            if df_orcamento.empty:
                col3.write("_Sem orçamento por ano cadastrado_")
            else:
                col3.write("**Orçamento por ano:**")
                col3.dataframe(df_orcamento, hide_index=True)

            st.write("")

            col1, col2, col3 = st.columns(3)

            # Coordenador
            coordenador_id = (
                projeto_info["coordenador"].values[0]
                if not projeto_info.empty else None
            )

            coordenador_nome = (
                mapa_coordenador.get(str(coordenador_id), "")
                if coordenador_id else ""
            )

            col1.write(f"**Coordenador(a):** {coordenador_nome}")

            # Programa
            programa = (
                projeto_info["programa_nome"].values[0]
                if not projeto_info.empty else ""
            )

            col1.write(f"**Programa(s):** {programa}")

            # Doador
            doador = (
                projeto_info["doador_nome"].values[0]
                if not projeto_info.empty else ""
            )

            col2.write(f"**Doador:** {doador}")
            # Situação
            col2.write(
                f"**Situação:** {
                    df_projetos_ispn.loc[
                        df_projetos_ispn['sigla'] == projeto_selecionado,
                        'status'
                    ].values[0]
                }"
            )

            # Datas
            data_inicio = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado,
                "data_inicio_contrato"
            ].dt.strftime("%d/%m/%Y").values[0]

            data_fim = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado,
                "data_fim_contrato"
            ].dt.strftime("%d/%m/%Y").values[0]

            col3.write(f"**Data de início:** {data_inicio}")
            col3.write(f"**Data de término:** {data_fim}")

            # Objetivo geral
            objetivo_geral = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado, "objetivo_geral"
            ].values[0]

            # Verificando se é NaN ou vazio
            if pd.isna(objetivo_geral) or objetivo_geral == "":
                objetivo_geral = "_Não cadastrado_"

            st.write(f'**Objetivo geral:** {objetivo_geral}')

            # Resumo do projeto

            resumo_do_projeto = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado, "resumo_projeto"
            ].values[0]

            # Verificando se é NaN ou vazio
            if pd.isna(resumo_do_projeto) or resumo_do_projeto == "":
                st.markdown(
                    "**Resumo do projeto:** <span style='color:#F59E0B; font-style: italic;'>Não cadastrado</span>",
                    unsafe_allow_html=True
                )
            else:
                st.write(f"**Resumo do projeto:** {resumo_do_projeto}")



            # Adaptação e mitigação das mudanças climáticas

            adaptacao = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado,
                "adaptacao"
            ].values[0] if "adaptacao" in df_projetos_ispn.columns else False

            mitigacao = df_projetos_ispn.loc[
                df_projetos_ispn["sigla"] == projeto_selecionado,
                "mitigacao"
            ].values[0] if "mitigacao" in df_projetos_ispn.columns else False

            col1, col2 = st.columns(2)

            with col1:
                
                with st.container(horizontal=True):

                    st.write("**Contribui com a adaptação às mudanças climáticas**")
                    st.badge(
                        "Sim" if adaptacao else "Não",
                        color="blue" if adaptacao else "red"
                    )

            with col2:
                
                with st.container(horizontal=True):

                    st.write("**Contribui para a mitigação das mudanças climáticas**")
                    st.badge(
                        "Sim" if mitigacao else "Não",
                        color="blue" if mitigacao else "red"
                    )

            st.write("")








            st.write('')

            


        # ==========================================================
        # RENDERIZAÇÃO
        # ==========================================================

        if projeto_estrategico:
            render_visualizacao_projeto_estrategico()
        else:
            render_visualizacao_projeto_normal()





        # Obter o _id do projeto selecionado
        projeto_id = df_projetos_ispn.loc[
            df_projetos_ispn["sigla"] == projeto_selecionado, "_id"
        ].values[0]


        # ==========================================================
        # ABAS DO PROJETO
        # ==========================================================
        # Projetos estratégicos não possuem a aba "Resultados".
        # Projetos normais continuam exibindo todas as abas.
        # A estrutura das abas também respeita a permissão do usuário
        # para visualizar a aba "Entregas".

        tem_permissao_entregas = (
            set(st.session_state.tipo_usuario)
            & {"admin", "coordenador(a)", "gestao_projetos"}
        )

        if projeto_estrategico:

            # ------------------------------------------------------
            # PROJETO ESTRATÉGICO
            # ------------------------------------------------------
            # Para projetos estratégicos, a aba "Resultados" não
            # deve ser criada nem exibida.
            # ------------------------------------------------------

            if tem_permissao_entregas:

                tab_equipe, tab_indicadores, tab_entregas, tab_anotacoes = st.tabs([
                    ":material/group: Equipe",
                    ":material/show_chart: Indicadores",
                    ":material/package_2: Entregas",
                    ":material/notes: Anotações"
                ])

            else:

                tab_equipe, tab_indicadores, tab_anotacoes = st.tabs([
                    ":material/group: Equipe",
                    ":material/show_chart: Indicadores",
                    ":material/notes: Anotações"
                ])

        else:

            # ------------------------------------------------------
            # PROJETO NORMAL
            # ------------------------------------------------------
            # Projetos normais continuam com a aba "Resultados".
            # ------------------------------------------------------

            if tem_permissao_entregas:

                tab_equipe, tab_indicadores, tab_entregas, tab_resultados, tab_anotacoes = st.tabs([
                    ":material/group: Equipe",
                    ":material/show_chart: Indicadores",
                    ":material/package_2: Entregas",
                    ":material/beenhere: Resultados",
                    ":material/notes: Anotações"
                ])

            else:

                tab_equipe, tab_indicadores, tab_resultados, tab_anotacoes = st.tabs([
                    ":material/group: Equipe",
                    ":material/show_chart: Indicadores",
                    ":material/beenhere: Resultados",
                    ":material/notes: Anotações"
                ])

        # ##########################################################
        # Equipe do projeto
        # ##########################################################

        with tab_equipe:

            st.write('**Equipe contratada pelo projeto:**')

            # 2- Filtrar pessoas que têm pelo menos um contrato com esse projeto
            def pertence_ao_projeto(contratos):
                if not isinstance(contratos, list):
                    return False
                for c in contratos:
                    if c.get("status_contrato") == "Em vigência":
                        # projeto_pagador já convertido em string se você aplicou a função anterior
                        ids = [str(p) for p in c.get("projeto_pagador", [])]
                        if str(projeto_id) in ids:
                            return True
                return False

            df_equipe = df_pessoas[df_pessoas["contratos"].apply(pertence_ao_projeto)].copy()

            # 3- Criar coluna 'datas_fim_contrato' com todas as datas de fim de contratos em vigência
            def datas_fim_em_vigencia(contratos):
                if not isinstance(contratos, list):
                    return ""
                datas = [c['data_fim'] for c in contratos if c.get('status_contrato') == 'Em vigência']
                return ", ".join(datas)

            df_equipe['datas_fim_contrato'] = df_equipe['contratos'].apply(datas_fim_em_vigencia)

            # 4- Exibição
            colunas_exibir = [
                "nome_completo",
                "programa_area_nome",
                "coordenador_nome",
                "escritorio",
                "cargo",
                "tipo_contratacao",
                "datas_fim_contrato",
                "status",
            ]

            # Novo nome das colunas
            novos_nomes = {
                "nome_completo": "Nome",
                "programa_area_nome": "Programa / Área",
                "status": "Status",
                "coordenador_nome": "Coordenador(a)",
                "cargo": "Cargo",
                "tipo_contratacao": "Tipo de Contratação",
                "escritorio": "Escritório",
                "datas_fim_contrato": "Data de fim do contrato"
            }

            # Exibir somente essas colunas com os nomes renomeados
            if df_equipe.empty:
                st.write("_Não há equipe cadastrada para este projeto_")
            else:
                st.dataframe(
                    df_equipe[colunas_exibir]
                    .rename(columns=novos_nomes)
                    .reset_index(drop=True),
                    hide_index=True
                )

            st.write('')




        # ##########################################################
        # Indicadores
        # ##########################################################

        with tab_indicadores:
            st.write('**Indicadores do projeto:** (não inclui indicadores de projetos apoiados ou "grants")')


            # Tratamento dos dados

            autor_nome = st.session_state.get("nome", "")
            tipo_usuario = st.session_state.get("tipo_usuario", [])
            projeto_id = projeto_info["_id"].iloc[0]   # pega o valor da célula
            projeto_id = bson.ObjectId(projeto_id)     # garante que é ObjectId

            lancamentos = list(db["lancamentos_indicadores"].find({"projeto": projeto_id}))


            linhas = []
            if not lancamentos:
                st.caption("Não há lançamentos de indicadores para este projeto.")
                df_resumo = pd.DataFrame(columns=["Indicador", "Total"])
                df_indicadores = pd.DataFrame(columns=["Indicador", "Valor", "Ano", "Autor(a)", "Data anotação", "Observações"])
            
            else:
                
                for lan in lancamentos:
                    ind_id = lan.get("id_do_indicador")

                    # Garantir que seja ObjectId para consulta
                    if isinstance(ind_id, str):
                        try:
                            ind_id_obj = bson.ObjectId(ind_id)
                        except Exception:
                            ind_id_obj = None
                    elif isinstance(ind_id, bson.ObjectId):
                        ind_id_obj = ind_id
                    else:
                        ind_id_obj = None

                    indicador_nome = str(ind_id)

                    if ind_id_obj:
                        indicador_doc = db["indicadores"].find_one({"_id": ind_id_obj})
                        if indicador_doc:
                            indicador_nome = indicador_doc.get("nome_indicador") or str(ind_id)
                    

                    linhas.append({
                        "Indicador": indicador_nome,
                        "Valor": lan.get("valor", ""),
                        "Ano": lan.get("ano", ""),
                        "Autor(a)": lan.get("autor_anotacao", ""),
                        "Observações": lan.get("observacoes", ""),
                        "Data anotação": lan.get("data_anotacao", ""),
                    })


                # Cria o DataFrame mesmo que linhas esteja vazio.
                # A coluna "Valor" é mantida com o valor original (int, float ou str),
                # sem sobrescrever, para preservar textos na visão detalhada.
                df_indicadores = pd.DataFrame(linhas, columns=["Indicador", "Valor", "Ano", "Autor(a)", "Data anotação", "Observações"])

                def tentar_converter_numero(valor):
                    """
                    Tenta converter um valor para float, tratando o padrão brasileiro
                    (1.234,56). Retorna None quando o valor é texto (ex: indicadores
                    com tipo_variavel == "str"), sem cair em nenhum fallback numérico.
                    """
                    if isinstance(valor, (int, float)):
                        return float(valor)
                    if isinstance(valor, str):
                        valor = valor.strip()
                        if valor == "":
                            return None
                        try:
                            return float(valor.replace(".", "").replace(",", "."))
                        except ValueError:
                            return None
                    return None

                def consolidar_valores(grupo):
                    """
                    Consolida os lançamentos de um mesmo indicador:
                    - valores numéricos são somados;
                    - valores textuais são preservados e exibidos separados por vírgula
                    quando houver mais de um lançamento de texto;
                    - valores vazios são ignorados.
                    """
                    valores_numericos = []
                    valores_textuais = []
                    for valor in grupo:
                        if pd.isna(valor):
                            continue
                        valor_str = str(valor).strip()
                        if not valor_str:
                            continue
                        valor_num = tentar_converter_numero(valor_str)
                        if valor_num is not None:
                            valores_numericos.append(valor_num)
                        else:
                            valores_textuais.append(valor_str)
                    if not valores_numericos and not valores_textuais:
                        return ""
                    if not valores_numericos:
                        return ", ".join(valores_textuais)
                    if not valores_textuais:
                        return sum(valores_numericos)
                    total_numerico = sum(valores_numericos)
                    return f"{total_numerico}, {', '.join(valores_textuais)}"

                # Resumo por indicador: soma números e preserva/concatena textos
                df_resumo = (
                    df_indicadores
                    .groupby("Indicador", as_index=False)
                    .agg(Total=("Valor", consolidar_valores))
                )


            # Interface dos indicadores-------------------------------------------------------------

            # ====================
            # Função do diálogo de indicadores
            # ====================
            @st.dialog("Gerenciar indicadores", on_dismiss="rerun")
            def dialog_indicadores():

                # Aumentar largura do diálogo com css
                st.html("<span class='big-dialog'></span>")

                # Carrega indicadores
                indicadores_lista = list(db["indicadores"].find({}, {"_id": 1, "nome_indicador": 1, "tipo_variavel": 1}))
                indicadores_opcoes = {
                    i["nome_indicador"]: i
                    for i in indicadores_lista
                }


                tab_add, tab_edit, tab_delete = st.tabs([
                    ":material/add: Adicionar",
                    ":material/edit: Editar",
                    ":material/delete: Excluir"
                ])

                # ------------------------- ABA ADICIONAR -------------------------
                with tab_add:
                    st.subheader("Novo lançamento de indicador")
                    indicador_legivel = st.selectbox(
                        "Indicador",
                        [""] + list(indicadores_opcoes.keys()),
                        placeholder=""
                    )
                    if indicador_legivel != "":
                        
                        indicador_doc = indicadores_opcoes[indicador_legivel]
                        
                        indicador_oid = indicador_doc["_id"]
                        
                        tipo_variavel = indicador_doc.get("tipo_variavel")
                        
                        if not tipo_variavel:
                            st.warning("Este indicador não possui um tipo de variável definido. Edite-o em 'Gerenciar indicadores' antes de lançar valores.")
                        
                        else:
                            with st.form(key="form_add_lancamento"):
                                col1, col2 = st.columns(2)
                                if tipo_variavel == "str":
                                    valor = col1.text_input("Valor")
                                
                                elif tipo_variavel == "float":
                                    valor = col1.number_input("Valor", value=0.00, step=0.01, format="%.2f")
                                
                                else:  # int
                                    valor = col1.number_input("Valor", value=0, step=1, format="%d")
                                
                                ano_atual = datetime.datetime.now().year
                                anos = ["até 2024"] + [str(ano) for ano in range(2025, ano_atual + 2)]
                                ano = col2.selectbox("Ano", anos)
                                
                                observacoes = st.text_area("Observações", height=100)
                                
                                submit = st.form_submit_button(":material/save: Salvar lançamento", type="primary")
                        

                            if submit:
                                
                                if tipo_variavel == "float":
                                    valor = float(valor)
                                
                                elif tipo_variavel == "int":
                                    valor = int(valor)
                                
                                novo_lancamento = {
                                    "id_do_indicador": indicador_oid,
                                    "projeto": bson.ObjectId(projeto_id),
                                    "valor": valor,
                                    "ano": str(ano),
                                    "observacoes": observacoes,
                                    "autor_anotacao": autor_nome,
                                    "data_anotacao": datetime.datetime.now(),
                                    "tipo": "ispn"
                                }
                                
                                colecao_lancamentos.insert_one(novo_lancamento)
                                
                                st.success("Lançamento salvo com sucesso!")
                                time.sleep(2)
                                
                                st.rerun(scope="fragment")

                # ------------------------- ABA EDITAR -------------------------
                with tab_edit:
                    st.subheader("Editar lançamento")

                    lancamentos_proj = list(
                        colecao_lancamentos.find({"projeto": bson.ObjectId(projeto_id)}).sort("data_anotacao", -1)
                    )

                    if "admin" not in tipo_usuario:
                        lancamentos_proj = [l for l in lancamentos_proj if l.get("autor_anotacao") == autor_nome]

                    if not lancamentos_proj:
                        st.caption("Nenhum lançamento disponível para edição.")
                    else:
                        lanc_opcoes = {}
                        for l in lancamentos_proj:
                            data_str = l["data_anotacao"].strftime("%d/%m/%Y %H:%M:%S") if isinstance(l["data_anotacao"], datetime.datetime) else "Sem data"
                            autor = l.get("autor_anotacao", "Sem autor")
                            indicador = indicadores.find_one({"_id": l["id_do_indicador"]})
                            nome_original = indicador["nome_indicador"] if indicador else ""
                            label = f"{data_str} - {autor} - {nome_original}"
                            
                            lanc_opcoes[label] = l["_id"]

                        lanc_sel = st.selectbox("Selecione o lançamento", [""] + list(lanc_opcoes.keys()), key=f"select_lanc_{bson.ObjectId(projeto_id)}", disabled=usuario_visitante, placeholder="")

                        if lanc_sel != "":
                            lanc_id = lanc_opcoes[lanc_sel]
                            
                            doc = colecao_lancamentos.find_one({"_id": lanc_id})
                            
                            indicador = indicadores.find_one({"_id": doc["id_do_indicador"]})
                            
                            tipo_variavel_edit = indicador.get("tipo_variavel") if indicador else None
                            
                            col1, col2 = st.columns(2)
                            if tipo_variavel_edit == "str":
                                novo_valor = col1.text_input("Valor", value=str(doc["valor"]))
                            elif tipo_variavel_edit == "float":
                                valor_inicial = float(doc["valor"]) if doc["valor"] != "" else 0.00
                                novo_valor = col1.number_input("Valor", value=valor_inicial, step=0.01, format="%.2f")
                            else:  # int (fallback também para indicadores sem tipo_variavel definido)
                                valor_inicial = int(doc["valor"]) if str(doc["valor"]).isdigit() else 0
                                novo_valor = col1.number_input("Valor", value=valor_inicial, step=1, format="%d")
                            anos = ["até 2024"] + [str(ano) for ano in range(2025, datetime.datetime.now().year + 2)]
                            ano_str = doc.get("ano", "2025")
                            if ano_str not in anos:
                                anos.insert(0, ano_str)
                            novo_ano = col2.selectbox("Ano", anos, index=anos.index(ano_str))
                            novas_obs = st.text_area("Observações", value=doc.get("observacoes", ""))
                            if st.button(":material/save: Salvar alterações", type="primary"):
                                if tipo_variavel_edit == "float":
                                    novo_valor = float(novo_valor)
                                elif tipo_variavel_edit != "str":
                                    novo_valor = int(novo_valor)
                                colecao_lancamentos.update_one(
                                    {"_id": lanc_id},
                                    {"$set": {"valor": novo_valor, "ano": str(novo_ano), "observacoes": novas_obs}}
                                )
                                st.success("Lançamento atualizado com sucesso!")
                                st.cache_data.clear()
                                st.rerun(scope="fragment")

                # ------------------------- ABA EXCLUIR -------------------------
                with tab_delete:
                    st.subheader("Excluir lançamento")

                    lancamentos_proj = list(
                        colecao_lancamentos.find({"projeto": bson.ObjectId(projeto_id)}).sort("data_anotacao", -1)
                    )

                    if "admin" not in tipo_usuario:
                        lancamentos_proj = [l for l in lancamentos_proj if l.get("autor_anotacao") == autor_nome]

                    if not lancamentos_proj:
                        st.caption("Nenhum lançamento disponível para exclusão.")
                    else:
                        lanc_opcoes = {}
                        for l in lancamentos_proj:
                            data_str = l["data_anotacao"].strftime("%d/%m/%Y %H:%M:%S") if isinstance(l["data_anotacao"], datetime.datetime) else "Sem data"
                            autor = l.get("autor_anotacao", "Sem autor")
                            indicador = indicadores.find_one({"_id": l["id_do_indicador"]})
                            nome_original = indicador["nome_indicador"] if indicador else ""
                            label = f"{data_str} - {autor} - {nome_original}"
                            
                            lanc_opcoes[label] = l["_id"]

                        lanc_sel = st.selectbox("Selecione o lançamento", [""] + list(lanc_opcoes.keys()), key=f"select_lanc_2", disabled=usuario_visitante, placeholder="")

                        if lanc_sel != "":
                            lanc_id = lanc_opcoes[lanc_sel]
                            doc = colecao_lancamentos.find_one({"_id": lanc_id})
                            indicador = indicadores.find_one({"_id": doc["id_do_indicador"]})
                            nome_original = indicador["nome_indicador"] if indicador else ""

                            valor_lanc = doc.get("valor", "Sem valor")

                            st.warning(
                                f"Tem certeza que deseja excluir o lançamento de **{nome_original}** "
                                f"registrado por {doc['autor_anotacao']} em {doc['data_anotacao'].strftime('%d/%m/%Y')}?\n\n"
                                f"**Valor:** {valor_lanc}"
                            )

                            if st.button("Excluir", icon=":material/delete:"):
                                colecao_lancamentos.delete_one({"_id": lanc_id})
                                st.success("Lançamento excluído com sucesso!")
                                st.cache_data.clear()
                                st.rerun(scope="fragment")

            # ====================
            # Botão para abrir o diálogo de Gerenciar indicadores
            # ====================
            
            with st.container(horizontal=True, horizontal_alignment="right"):
                
                if st.button("Gerenciar indicadores", icon=":material/edit:", width=300):
                    dialog_indicadores()

            # ====================
            # Toggle para ver consolidado ou todos os lançamentos
            # ====================

            ver_lancamentos = st.toggle("Ver lançamentos detalhados")

            st.write('')

            # Renderização da tabela dataframe

            # Por padrão, mostra o consolidado
            if not ver_lancamentos:
                
                st.write('**MOSTRANDO INDICADORES CONSOLIDADOS (NÚMEROS SOMADOS):**')
                st.write('')

                ui.table(data=df_resumo.drop(columns=["Valor_num"], errors="ignore"))


            # Ao acionar o toggle, mostra todos os lançamentos detalhados
            else:
                
                st.write('**MOSTRANDO TODOS OS LANÇAMENTOS DE INDICADORES:**')
                st.write('')

                # ui.table(data=df_indicadores.drop(columns=["Valor_num"], errors="ignore"))


                ajustar_altura_dataframe(df_indicadores.drop(columns=["Valor_num"], errors="ignore"), linhas_adicionais=1)









        # ==========================================================
        # INTERFACE - ENTREGAS
        # ==========================================================

        with tab_entregas:

            @st.fragment
            def render_entregas():

                # --------------------------------------------------
                # Estado da entrega selecionada
                # --------------------------------------------------

                if "entrega_selecionada_id" not in st.session_state:
                    st.session_state["entrega_selecionada_id"] = None


                # --------------------------------------------------
                # Dados das entregas
                # --------------------------------------------------

                entregas = projeto.get("entregas", [])

                if not isinstance(entregas, list):
                    entregas = []



                # --------------------------------------------------
                # Inicialização dos estados dos checkboxes
                # --------------------------------------------------

                for entrega in entregas:

                    entrega_id = str(entrega.get("_id"))

                    chave_checkbox = f"checkbox_entrega_{entrega_id}"

                    if chave_checkbox not in st.session_state:

                        st.session_state[chave_checkbox] = False



                # --------------------------------------------------
                # Callback de seleção
                # --------------------------------------------------


                def alterar_entrega_selecionada(entrega_id):

                    """
                    Atualiza a entrega selecionada e garante que somente
                    um checkbox permaneça marcado simultaneamente.
                    """

                    entrega_id = str(entrega_id)

                    chave_checkbox = f"checkbox_entrega_{entrega_id}"

                    selecionada = st.session_state.get(
                        chave_checkbox,
                        False
                    )

                    if selecionada:

                        # Registra a entrega atualmente selecionada.
                        st.session_state["entrega_selecionada_id"] = entrega_id

                        # Desmarca todos os demais checkboxes.
                        for entrega in entregas:

                            outro_id = str(entrega.get("_id"))

                            if outro_id != entrega_id:

                                outra_chave = f"checkbox_entrega_{outro_id}"

                                st.session_state[outra_chave] = False

                    else:

                        # Remove a seleção quando o checkbox atualmente selecionado
                        # é desmarcado.
                        if (
                            st.session_state.get("entrega_selecionada_id")
                            == entrega_id
                        ):

                            st.session_state["entrega_selecionada_id"] = None









                # --------------------------------------------------
                # Layout principal
                # --------------------------------------------------
                st.write('')
                st.write('')

                st.write("*Selecione a **Entrega planejada** para visualizar os seus **Registros**.*")

                st.write('')


                col_entregas, col_registros = st.columns([1, 1], gap="medium")


                # ==================================================
                # COLUNA 1 — ENTREGAS PLANEJADAS
                # ==================================================

                with col_entregas:

                    st.markdown("#### Entregas planejadas")

                    if not entregas:

                        st.caption("Nenhuma entrega cadastrada.")

                    else:

                        for entrega in entregas:

                            entrega_id = str(entrega.get("_id"))

                            chave_checkbox = f"checkbox_entrega_{entrega_id}"





                            # --------------------------------------------------
                            # CARD da entrega
                            # --------------------------------------------------

                            with st.container(border=True):


                                col1, col2 = st.columns([3, 1])



                                with col1:



                                    # --------------------------------------------------
                                    # Nome da entrega
                                    # --------------------------------------------------

                                    nome_entrega = entrega.get(
                                        "nome_da_entrega",
                                        "Entrega sem nome"
                                    )

                                    st.markdown(
                                        f"**{nome_entrega}**"
                                    )


                                    # --------------------------------------------------
                                    # Responsáveis
                                    # --------------------------------------------------

                                    responsaveis_ids = entrega.get(
                                        "responsaveis",
                                        []
                                    )

                                    if not isinstance(responsaveis_ids, list):
                                        responsaveis_ids = []


                                    responsaveis_nomes = []

                                    for responsavel_id in responsaveis_ids:

                                        nome = mapa_coordenador.get(
                                            str(responsavel_id)
                                        )

                                        if nome:
                                            responsaveis_nomes.append(nome)


                                    responsaveis_texto = (
                                        ", ".join(responsaveis_nomes)
                                        if responsaveis_nomes
                                        else "Não informado"
                                    )


                                    st.markdown(
                                        f"**Responsável(is):** {responsaveis_texto}"
                                    )



                                with col2:


                                    with st.container(horizontal=True, horizontal_alignment="right"):


                                        # --------------------------------------------------
                                        # Botão de ver menu do card
                                        # --------------------------------------------------

                                        with st.popover(":material/more_vert:", width="content"):


                                            # Botão de ver detalhes
                                            ver_detalhes_entrega = st.button(
                                                "Ver detalhes",
                                                icon=":material/menu:",
                                                type="tertiary",
                                                key=f"ver_detalhes_entrega_{entrega_id}",
                                            )

                                            if ver_detalhes_entrega:
                                                mostrar_detalhes_entrega(entrega_id)






                                            editar_entrega = st.button(
                                                "Editar Entrega",
                                                icon=":material/edit:",
                                                type="tertiary",
                                                key=f"editar_entrega_{entrega_id}",
                                            )


                                            if editar_entrega:
                                                dialog_editar_entrega(
                                                    entrega_id=entrega_id,
                                                )






                                with st.container(horizontal=True, horizontal_alignment="distribute"):


                                    # --------------------------------------------------
                                    # Situação
                                    # --------------------------------------------------

                                    situacao = entrega.get(
                                        "situacao",
                                        "Não informada"
                                    )

                                    st.markdown(
                                        f"**Situação:** {situacao}"
                                    )



                                    # --------------------------------------------------
                                    # Previsão de conclusão
                                    # --------------------------------------------------

                                    previsao = entrega.get(
                                        "previsao_da_conclusao"
                                    )

                                    if previsao:

                                        st.markdown(
                                            f":material/schedule: {previsao}"
                                        )





                                    # --------------------------------------------------
                                    # Número de registros / lançamentos
                                    # --------------------------------------------------

                                    lancamentos = entrega.get(
                                        "lancamentos_entregas",
                                        []
                                    )

                                    if not isinstance(lancamentos, list):
                                        lancamentos = []

                                    quantidade_lancamentos = len(lancamentos)

                                    if quantidade_lancamentos == 0:

                                        st.markdown(
                                            '<span style="color:#F59E0B;"><i>Nenhum registro</i></span>',
                                            unsafe_allow_html=True
                                        )

                                    else:

                                        texto_registros = (
                                            "registro"
                                            if quantidade_lancamentos == 1
                                            else "registros"
                                        )

                                        # --------------------------------------------------
                                        # Checkbox
                                        # --------------------------------------------------

                                        st.checkbox(
                                            f"**Ver {quantidade_lancamentos} {texto_registros} >>**",
                                            key=chave_checkbox,
                                            on_change=alterar_entrega_selecionada,
                                            args=(entrega_id,)
                                        )






                                # --------------------------------------------------
                                # Progresso
                                # --------------------------------------------------

                                progresso = entrega.get(
                                    "progresso",
                                    0
                                )

                                try:
                                    progresso = float(progresso)
                                except (TypeError, ValueError):
                                    progresso = 0


                                progresso = max(
                                    0,
                                    min(100, progresso)
                                )


                                st.progress(
                                    progresso / 100,
                                    text=f"Progresso: {progresso:.0f}%"
                                )





                # --------------------------------------------------
                # Identificação atual da entrega selecionada
                # --------------------------------------------------

                entrega_selecionada_id = st.session_state.get(
                    "entrega_selecionada_id"
                )

                entrega_selecionada = None

                if entrega_selecionada_id:

                    for entrega in entregas:

                        if str(entrega.get("_id")) == str(entrega_selecionada_id):

                            entrega_selecionada = entrega
                            break






                # ==================================================
                # COLUNA 2 — REGISTROS
                # ==================================================

                with col_registros:

                    st.markdown("#### Registros")


                    # Nome da entrega selecionada
                    if entrega_selecionada is not None:

                        nome_entrega_selecionada = entrega_selecionada.get(
                            "nome_da_entrega",
                            "Entrega sem nome"
                        )

                        st.markdown(
                            f"##### Entrega: {nome_entrega_selecionada}"
                        )


                    if entrega_selecionada is None:

                        st.caption(
                            "Selecione uma Entrega na coluna da esquerda"
                        )

                        st.caption(
                            "Clique em :material/select_check_box: **Ver x registros**."
                        )

                    else:

                        lancamentos = entrega_selecionada.get(
                            "lancamentos_entregas",
                            []
                        )

                        if not isinstance(lancamentos, list):
                            lancamentos = []


                        if not lancamentos:

                            st.caption(
                                "Nenhum registro cadastrado para esta entrega."
                            )

                        else:

                            # --------------------------------------------------
                            # Cards dos registros
                            # --------------------------------------------------

                            for lancamento in lancamentos:

                                with st.container(border=True):

                                    # Linha com ano e autor
                                    with st.container(horizontal=True, horizontal_alignment="distribute"):

                                        # Ano do registro
                                        ano = lancamento.get(
                                            "ano",
                                            "Não informado"
                                        )

                                        # Autor do registro
                                        autor = lancamento.get(
                                            "autor",
                                            "Não informado"
                                        )

                                        # Ano + autor
                                        st.caption(
                                            f"**{ano}** | Registrado por **{autor}**"
                                        )

                                        # with st.container(horizontal=True, horizontal_alignment="right"):


                                        # --------------------------------------------------
                                        # Botão de editar Entrega
                                        # --------------------------------------------------

                                        # if st.toggle("Editar"):

                                        #     st.write('....')



                                    # Anotações do registro
                                    anotacoes = lancamento.get(
                                        "anotacoes",
                                        ""
                                    )

                                    if anotacoes:

                                        st.write(anotacoes)

                                    else:

                                        st.caption(
                                            "Sem anotações cadastradas."
                                        )



            # ------------------------------------------------------
            # Renderização do fragmento
            # ------------------------------------------------------

            render_entregas()







        # ##########################################################
        # Resultados
        # ##########################################################


        if not projeto_estrategico:

            with tab_resultados:


                # -----------------------------------
                # Verifica permissão de edição (admin, coord. do projeto, coord. de algum programa do projeto, gestor do projeto)
                # -----------------------------------



                # Verifica as permissões de edição do projeto.
                pode_editar = False

                # Admin
                if "admin" in st.session_state.tipo_usuario:
                    pode_editar = True

                # Coordenador do projeto
                if str(projeto.get("coordenador")) == str(st.session_state.id_usuario):
                    pode_editar = True

                # Gestores do projeto
                gestores_projeto = projeto.get("gestores", [])

                if not isinstance(gestores_projeto, list):
                    gestores_projeto = []

                if any(
                    str(gestor) == str(st.session_state.id_usuario)
                    for gestor in gestores_projeto
                ):
                    pode_editar = True

                # Coordenador de algum programa do projeto
                ids_programas_projeto = {
                    str(id_programa)
                    for id_programa in projeto.get("programas", [])
                }

                ids_programas_coordenados = set(
                    df_programas.loc[
                        df_programas["coordenador_id"].astype(str)
                        == str(st.session_state.id_usuario),
                        "_id"
                    ].astype(str)
                )

                if ids_programas_projeto.intersection(ids_programas_coordenados):
                    pode_editar = True



                # pode_editar = False

                # # Admin
                # if "admin" in st.session_state.tipo_usuario:
                #     pode_editar = True

                # # Coordenador do projeto
                # if str(projeto.get("coordenador")) == str(st.session_state.id_usuario):
                #     pode_editar = True

                # # Gestores do projeto
                # else:
                #     gestores_projeto = projeto.get("gestores", [])
                #     if not isinstance(gestores_projeto, list):
                #         gestores_projeto = []

                #     if any(
                #         str(gestor) == str(st.session_state.id_usuario)
                #         for gestor in gestores_projeto
                #     ):
                #         pode_editar = True

                #     # Coordenador de algum programa do projeto
                #     else:
                #         ids_programas_projeto = {
                #             str(id_programa)
                #             for id_programa in projeto.get("programas", [])
                #         }

                #     ids_programas_coordenados = set(
                #         df_programas.loc[
                #             df_programas["coordenador_id"].astype(str)
                #             == str(st.session_state.id_usuario),
                #             "_id"
                #         ].astype(str)
                #     )

                #     if ids_programas_projeto.intersection(ids_programas_coordenados):

                #         pode_editar = True



                # Colunas
                col_esq, col_dir = st.columns(2, gap="large")



                # COLUNA DA ESQUERDA COM RESULTADOS ANUAIS

                with col_esq:

                    st.subheader('Resultados por ano:')



                    # -----------------------------------
                    # Obtém a linha do projeto
                    # -----------------------------------

                    projeto = projeto_info.iloc[0]




                    # -----------------------------------
                    # Obtém os resultados anuais cadastrados
                    # -----------------------------------

                    resultados_anuais = projeto.get("resultados_anuais", [])
                    if not isinstance(resultados_anuais, list):
                        resultados_anuais = []



                    # -----------------------------------
                    # Define os anos que serão exibidos
                    # -----------------------------------

                    ano_inicio = projeto["data_inicio_contrato"].year
                    ano_fim = projeto["data_fim_contrato"].year

                    anos = list(range(ano_inicio, ano_fim + 1))

                    # -----------------------------------
                    # Remove duplicidades e ordena
                    # -----------------------------------

                    anos = sorted(set(anos))





                    # -----------------------------------
                    # Anos do contrato
                    # -----------------------------------

                    anos = set(range(ano_inicio, ano_fim + 1))

                    # -----------------------------------
                    # Inclui anos existentes no banco
                    # -----------------------------------

                    anos.update(
                        item["ano"]
                        for item in resultados_anuais
                        if "ano" in item
                    )



                    # -----------------------------------
                    # Ordena
                    # -----------------------------------

                    anos = sorted(anos)


                    # -----------------------------------
                    # Indexa os resultados anuais por ano
                    # -----------------------------------

                    resultados_por_ano = {
                        item["ano"]: item
                        for item in resultados_anuais
                        if "ano" in item
                    }


                    # -----------------------------------
                    # Exibe um bloco para cada ano
                    # -----------------------------------

                    for ano in anos:

                        resultado = resultados_por_ano.get(ano, {})

                        texto_resultado = resultado.get("resultados", "")
                        data_atualizacao = resultado.get("data_anotacao", "")
                        autor_id = resultado.get("autor")



                        autor_resultado_nome = ""

                        if autor_id is not None:

                            pessoa = df_pessoas.loc[
                                df_pessoas["_id"].astype(str) == str(autor_id),
                                "nome_completo"
                            ]

                            if not pessoa.empty:
                                autor_resultado_nome = pessoa.iloc[0]

                            if not pessoa.empty:
                                autor_resultado_nome = pessoa.iloc[0]

                        st.subheader(str(ano))


                        # Regra de visibilidade
                        if pode_editar:

                            st.text_area(
                                "Resultados",
                                value=texto_resultado,
                                max_chars=1500,
                                height=180,
                                key=f"resultado_{ano}",
                                label_visibility="collapsed"
                            )



                            with st.container(horizontal=True):


                                if st.button(
                                    "Salvar",
                                    key=f"salvar_{ano}",
                                    width=180,
                                    icon=":material/save:"
                                ):

                                    # -----------------------------------
                                    # Atualiza ou cria o resultado anual
                                    # -----------------------------------

                                    resultados_atualizados = projeto.get(
                                        "resultados_anuais",
                                        []
                                    ).copy()

                                    encontrou = False

                                    for item in resultados_atualizados:

                                        if item["ano"] == ano:

                                            item["resultados"] = st.session_state[f"resultado_{ano}"]
                                            item["data_anotacao"] = datetime.datetime.now().strftime("%d/%m/%Y")
                                            item["autor"] = st.session_state.id_usuario

                                            encontrou = True
                                            break

                                    if not encontrou:

                                        resultados_atualizados.append(
                                            {
                                                "ano": ano,
                                                "resultados": st.session_state[f"resultado_{ano}"],
                                                "data_anotacao": datetime.datetime.now().strftime("%d/%m/%Y"),
                                                "autor": st.session_state.id_usuario,
                                            }
                                        )

                                    # -----------------------------------
                                    # Mantém os anos em ordem decrescente
                                    # -----------------------------------

                                    resultados_atualizados = sorted(
                                        resultados_atualizados,
                                        key=lambda x: x["ano"],
                                        reverse=True,
                                    )

                                    # -----------------------------------
                                    # Atualiza o documento do projeto
                                    # -----------------------------------

                                    id_projeto = projeto["_id"]

                                    projetos_ispn.update_one(
                                        {"_id": id_projeto},
                                        {
                                            "$set": {
                                                "resultados_anuais": resultados_atualizados
                                            }
                                        }
                                    )

                                    st.success("Resultados atualizados com sucesso.", icon=":material/check:")

                                    time.sleep(3)

                                    st.rerun()






                        else:

                            if texto_resultado:

                                st.write(texto_resultado)

                            else:

                                st.write("_")



                        st.write("")





                        # Caption do log de autor e data
                        
                        if autor_nome:

                            st.caption(
                                f"Atualizado por {autor_nome} em {data_atualizacao}"
                            )



                        st.divider()



                # COLUNA DA DIREITA COM SÍNTESE DOS RESULTADOS


                with col_dir:

                    # Carregando os dados do banco 

                    sintese = projeto.get("sintese_resultados", {})
                    if not isinstance(sintese, dict):
                        sintese = {}

                    texto_sintese = sintese.get("texto", "")
                    data_sintese = sintese.get("data_anotacao", "")
                    autor_sintese_id = sintese.get("autor")


                    autor_sintese_nome = ""

                    if autor_sintese_id is not None:

                        pessoa = df_pessoas.loc[
                            df_pessoas["_id"].astype(str) == str(autor_sintese_id),
                            "nome_completo"
                        ]

                        if not pessoa.empty:
                            autor_sintese_nome = pessoa.iloc[0]


                    # Exibindo a síntese

                    st.subheader("Síntese do resultado final do projeto:")

                    if pode_editar:

                        st.text_area(
                            "Síntese",
                            value=texto_sintese,
                            max_chars=4000,
                            height=200,
                            key="sintese_resultados",
                            label_visibility="collapsed"
                        )


                        with st.container(horizontal=True):

                            if st.button(
                                "Salvar",
                                key="salvar_sintese",
                                width=200,
                                icon=":material/save:"
                            ):

                                projetos_ispn.update_one(
                                    {"_id": projeto["_id"]},
                                    {
                                        "$set": {
                                            "sintese_resultados": {
                                                "texto": st.session_state["sintese_resultados"],
                                                "data_anotacao": datetime.datetime.now().strftime("%d/%m/%Y"),
                                                "autor": st.session_state.id_usuario,
                                            }
                                        }
                                    }
                                )

                                st.success("Síntese atualizada com sucesso.", icon=":material/check:")

                                time.sleep(3)

                                st.rerun()




                    else:

                        if texto_sintese:

                            st.write(texto_sintese)

                        else:

                            st.write("_")



                    if autor_sintese_nome:

                        st.caption(
                            f"Atualizado por {autor_sintese_nome} em {data_sintese}"
                        )




        # ##########################################################
        # Anotações
        # ##########################################################

        with tab_anotacoes:
            st.write('**Anotações:**')

            # ====================
            # Função do diálogo
            # ====================
            @st.dialog("Gerenciar Anotações")
            def dialog_anotacoes():
                tab1, tab2, tab3 = st.tabs([":material/add: Nova anotação", ":material/edit: Editar", ":material/delete: Apagar"])

                # ====================
                # ABA 1: Cadastrar
                # ====================
                with tab1:
                    with st.form("form_cadastrar_anotacao"):
                        hoje = datetime.datetime.today().strftime("%d/%m/%Y")

                        st.write(f"Data: {hoje}")

                        anotacao_texto = st.text_area("Anotação", disabled=usuario_visitante)

                        submit = st.form_submit_button("Salvar anotação", icon=':material/save:', type="primary")

                        if submit:
                            if not anotacao_texto.strip():
                                st.warning("A anotação não pode estar vazia.")
                            else:
                                # Buscar _id do projeto
                                projeto = projetos_ispn.find_one({"sigla": projeto_selecionado})
                                if not projeto:
                                    st.error("Projeto não encontrado no banco de dados.")
                                else:
                                    nova_anotacao = {
                                        "data_anotacao": datetime.datetime.today(),
                                        "autor": st.session_state.get("nome", "Desconhecido"),
                                        "anotacao": anotacao_texto.strip()
                                    }

                                    # Atualiza o projeto adicionando a nova anotação
                                    projetos_ispn.update_one(
                                        {"_id": projeto["_id"]},
                                        {"$push": {"anotacoes": nova_anotacao}}
                                    )
                                    st.success("Anotação cadastrada com sucesso!")
                                    time.sleep(3)
                                    st.rerun()

                # ====================
                # ABA 2: Editar
                # ====================
                with tab2:
                    projeto = projetos_ispn.find_one({"sigla": projeto_selecionado})
                    
                    if not projeto or "anotacoes" not in projeto or len(projeto["anotacoes"]) == 0:
                        st.write("_Não há anotações para editar._")
                    else:
                        anotacoes = projeto["anotacoes"]
                        usuario_logado = st.session_state.get("nome", "Desconhecido")
                        
                        # Criar lista de opções com apenas anotações do próprio usuário
                        opcoes = [
                            f'{a["data_anotacao"].strftime("%d/%m/%Y") if isinstance(a["data_anotacao"], datetime.datetime) else a["data_anotacao"]} - {a["anotacao"][:30]}...'
                            for a in anotacoes if a.get("autor") == usuario_logado
                        ]
                        
                        if not opcoes:
                            st.write("Você não possui anotações para editar.")
                        else:
                            # Adiciona opção vazia no início
                            opcoes_com_vazio = [""] + opcoes
                            
                            # Selecionar anotação (valor padrão vazio)
                            selecionada = st.selectbox(
                                "Selecione a anotação para editar",
                                options=opcoes_com_vazio,
                                index=0,
                                disabled=usuario_visitante
                            )
                            
                            if selecionada:  # só prosseguir se o usuário selecionar algo
                                # Índice real dentro da lista completa de anotações
                                index = [i for i, a in enumerate(anotacoes) if a.get("autor") == usuario_logado][opcoes.index(selecionada)]
                                anotacao_atual = anotacoes[index]["anotacao"]
                                
                                # Campo para editar
                                nova_texto = st.text_area("Editar anotação", value=anotacao_atual)
                                
                                if st.button("Salvar alterações", icon=":material/save:", type="primary"):
                                    if not nova_texto.strip():
                                        st.warning("A anotação não pode ficar vazia.")
                                    else:
                                        # Atualizar a anotação no MongoDB
                                        projetos_ispn.update_one(
                                            {"_id": projeto["_id"]},
                                            {"$set": {f"anotacoes.{index}.anotacao": nova_texto.strip()}}
                                        )
                                        st.success("Anotação editada com sucesso!")
                                        time.sleep(3)  # pausa antes do rerun
                                        st.rerun()




                # ====================
                # ABA 3: Apagar
                # ====================
                with tab3:
                    projeto = projetos_ispn.find_one({"sigla": projeto_selecionado})
                    usuario_logado = st.session_state.get("nome", "Desconhecido")
                    
                    if not projeto or "anotacoes" not in projeto or len(projeto["anotacoes"]) == 0:
                        st.write("_Não há anotações para apagar._")
                    else:
                        anotacoes = projeto["anotacoes"]
                        
                        # Lista apenas anotações do próprio usuário
                        opcoes = [
                            f'{a["data_anotacao"].strftime("%d/%m/%Y") if isinstance(a["data_anotacao"], datetime.datetime) else a["data_anotacao"]} - {a["anotacao"][:30]}...'
                            for a in anotacoes if a.get("autor") == usuario_logado
                        ]
                        
                        if not opcoes:
                            st.write("_Você não possui anotações para apagar._")
                        else:
                            # Adiciona opção vazia no início
                            opcoes_com_vazio = [""] + opcoes
                            
                            selecionada = st.selectbox(
                                "Selecione a anotação para apagar",
                                options=opcoes_com_vazio,
                                index=0,  # valor padrão vazio
                                disabled=usuario_visitante
                            )
                            
                            if selecionada:  # só prosseguir se o usuário selecionar algo
                                # Índice real dentro da lista completa de anotações
                                index = [i for i, a in enumerate(anotacoes) if a.get("autor") == usuario_logado][opcoes.index(selecionada)]
                                
                                # Passo de confirmação
                                st.warning("Você tem certeza que deseja apagar essa anotação?")
                                if st.button("Sim, apagar anotação", key="confirm_delete", icon=":material/check:"):
                                    # Remover a anotação pelo índice
                                    projetos_ispn.update_one(
                                        {"_id": projeto["_id"]},
                                        {"$unset": {f"anotacoes.{index}": 1}}
                                    )
                                    # Remover o elemento "vazio" deixado pelo $unset
                                    projetos_ispn.update_one(
                                        {"_id": projeto["_id"]},
                                        {"$pull": {"anotacoes": None}}
                                    )
                                    st.success("Anotação apagada com sucesso!")
                                    time.sleep(3)
                                    st.rerun()

            # ====================
            # Botão para abrir o diálogo
            # ====================
            
            with st.container(horizontal=True, horizontal_alignment="right"):
                if st.button("Gerenciar anotações", icon=":material/edit:", width=300):
                    dialog_anotacoes()


            # ====================
            # Mostrar as anotações existentes
            # ====================
            projeto = projetos_ispn.find_one({"sigla": projeto_selecionado})
            if projeto and "anotacoes" in projeto:
                anotacoes = [
                    [a["data_anotacao"].strftime("%d/%m/%Y") if isinstance(a["data_anotacao"], datetime.datetime) else a["data_anotacao"],
                    a["anotacao"],
                    a.get("autor", "Desconhecido")]
                    for a in projeto["anotacoes"]
                ]
                df = pd.DataFrame(anotacoes, columns=["Data", "Anotação", "Autor"])
                ui.table(data=df)
            else:
                st.write("_Não há anotações cadastradas para este projeto._")








    # Aba Cronograma ------------------------------------------

    with tab_cronograma:
        

        # Gráfico de gantt cronograma 

        # Organizando o df por ordem de data_fim_contrato
        df_projetos_ispn_filtrado = df_projetos_ispn_filtrado.sort_values(by='data_fim_contrato', ascending=False)

        # Mapeamento de meses em português para número
        meses = {
            "janeiro": "01", "fevereiro": "02", "março": "03", "abril": "04",
            "maio": "05", "junho": "06", "julho": "07", "agosto": "08",
            "setembro": "09", "outubro": "10", "novembro": "11", "dezembro": "12"
        }

        # Tentando calcular a altura do gráfico dinamicamente
        altura_base = 400  # altura mínima
        altura_extra = sum([10 / (1 + i * 0.01) for i in range(len(df_projetos_ispn_filtrado))])
        altura = int(altura_base + altura_extra)



        fig = px.timeline(
            df_projetos_ispn_filtrado,
            x_start='data_inicio_contrato',
            x_end='data_fim_contrato',
            y='sigla',
            color='status',
            color_discrete_map={
                'Em andamento': 'rgba(0,122,211,0.5)',
                'Responsável financeiro': 'rgba(245,158,11,0.5)',
                'Finalizado': "rgba(131,201,255,0.5)",
                'Cancelado': 'rgba(150,150,150,0.5)',
                '': 'red',
            },
            height=altura,  
            labels={
                'sigla': 'Projeto',
                'status': 'Situação',
                'data_inicio_contrato': 'Início',
                'data_fim_contrato': 'Fim'
            },
        )

        # Adiciona a linha vertical para o dia de hoje
        fig.add_vline(
            x=datetime.datetime.today(),
            line_width=2,
            line_dash="dash",
            line_color="black",
        )

        # Ajusta layout
        fig.update_layout(
            legend=dict(
                orientation="h",   # horizontal
                yanchor="bottom",
                y=-0.2,            # move para baixo do gráfico
                xanchor="center",
                x=0.5
            ),
            yaxis=dict(
                title=None,
                side="right"       # coloca labels do eixo Y à direita
            ),
            xaxis=dict(
                showgrid=True,
                gridcolor='lightgray',
                tickmode='linear',
                dtick="M12",        # Mostra 1 tick por ano (12 meses)
                tickformat="%Y"
            )
        )

        st.plotly_chart(fig)


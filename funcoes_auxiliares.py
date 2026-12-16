import streamlit as st
from pymongo import MongoClient
from pymongo.errors import CollectionInvalid
import time
import pandas as pd
from datetime import datetime
from bson import ObjectId
import bson


# Google Drive API
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload


@st.cache_resource
def conectar_mongo_portal_ispn():
    cliente = MongoClient(
    st.secrets["senhas"]["senha_mongo_portal_ispn"])
    db_portal_ispn = cliente["ISPN_Hub"]
    return db_portal_ispn


@st.cache_resource
def conectar_mongo_pls():
    cliente_2 = MongoClient(
    st.secrets["senhas"]["senha_mongo_pls"])
    db_pls = cliente_2["db_pls"]
    return db_pls


@st.cache_resource
def conectar_mongo_coruja2():
    cliente_3 = MongoClient(
    st.secrets["senhas"]["senha_mongo_coruja2"])
    db_coruja2 = cliente_3["Coruja"]
    return db_coruja2


# VERSÃO NOVA
def altura_dataframe(df, linhas_adicionais=1):
    """
    Calcula a altura ideal para st.dataframe,
    garantindo que todas as linhas fiquem visíveis
    sem barra de rolagem.

    Parâmetros:
    - df: DataFrame exibido no dataframe
    - linhas_adicionais: linhas extras de folga (default=1)

    Retorna:
    - altura em pixels (int)
    """

    ALTURA_LINHA = 35      # altura média de cada linha
    ALTURA_HEADER = 38    # cabeçalho do dataframe

    try:
        total_linhas = len(df) + linhas_adicionais
    except Exception:
        total_linhas = linhas_adicionais

    altura = (total_linhas * ALTURA_LINHA) + ALTURA_HEADER

    return altura



# VERSÃO ANTIGA
def ajustar_altura_dataframe(
    df_nao_atualizado,
    linhas_adicionais=0,
    altura_maxima=None,  # Se None, não aplica limite
    #width="stretch",
    hide_index=True,
    column_config={
        "Link": st.column_config.Column(
            width="medium"
        ),
        "Data da Última Ação Legislativa": st.column_config.Column(
            label="Última ação",
        )
    }
):
    """
    Ajusta a altura da exibição de um DataFrame no Streamlit com base no número de linhas.
    Se 'altura_maxima' for informado, limita a altura até esse valor.
    """

    # Define a altura em pixels de cada linha
    altura_por_linha = 35

    # Calcula a altura total necessária
    altura_total = ((df_nao_atualizado.shape[0] + linhas_adicionais) * altura_por_linha) + 2

    # Se altura_maxima foi informada, aplica o limite
    if altura_maxima is not None:
        altura_total = min(altura_total, altura_maxima)

    # Exibe o DataFrame no Streamlit
    st.dataframe(
        df_nao_atualizado,
        height=altura_total,
        #width=width,
        hide_index=hide_index,
        column_config=column_config
    )



# --- Conversor string brasileira -> float ---
def br_to_float(valor_str: str) -> float:
    """
    Converte string no formato brasileiro (1.234,56) para float (1234.56).
    """
    if not valor_str or not isinstance(valor_str, str):
        return 0.00
    # Remove pontos (milhares) e troca vírgula por ponto
    valor_str = valor_str.replace(".", "").replace(",", ".")
    try:
        return round(float(valor_str), 2)
    except ValueError:
        return 0.00


# --- Conversor float -> string brasileira ---
def float_to_br(valor_float: float) -> str:
    """
    Converte float (1234.56) para string no formato brasileiro (1.234,56).
    """
    if valor_float is None:
        return "0,00"
    return f"{valor_float:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")



def normalizar_texto(txt):
    if not txt:
        return None
    return " ".join(txt.split())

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


# ##########################################################
# Situações das entregas
# ##########################################################

SITUACOES_ENTREGA = [
    "Prevista",
    "Em andamento",
    "Atrasada",
    "Concluída"
]

# Cor no calendário e cor do badge, por situação.
ESTILO_SITUACAO = {
    "Prevista":     {"cor_calendario": "#FFF2CC", "badge": "orange"},
    "Em andamento": {"cor_calendario": "#D9EAD3", "badge": "green"},
    "Atrasada":     {"cor_calendario": "#F4CCCC", "badge": "red"},
    "Concluída":    {"cor_calendario": "#ADD8E6", "badge": "blue"},
}


# ##########################################################
# Indicadores dos objetivos estratégicos organizacionais (OEO)
# ##########################################################
#
# Caminho da ligação:
#   entrega.acoes_estrat_programa
#     -> ação estratégica do programa (programas_areas.acoes_estrategicas)
#     -> ação estratégica do OEO
#        (estrategia.objetivos_estrategicos_institucionais.obj_estrat_inst[].acoes_estrategicas)
#     -> objetivo estratégico
#     -> metas do objetivo (metas[].id_indicador)
#     -> indicadores (coleção indicadores_oeo)
#
# A entrega não se liga direto aos OEO: a ligação está na ação
# estratégica do programa, no campo "objetivos_estrategicos_relacionados",
# que guarda os _id das ações estratégicas dos OEO.

COLECAO_ESTRATEGIA = "estrategia"
COLECAO_INDICADORES_OEO = "indicadores_oeo"
COLECAO_LANCAMENTOS_OEO = "lancamentos_indicadores_oeo"

# Bloco dos objetivos no documento da coleção "estrategia" e lista de objetivos dentro dele.
CAMPO_BLOCO_OEO = "objetivos_estrategicos_institucionais"
CAMPO_LISTA_OEO = "obj_estrat_inst"

# Lista de ações estratégicas dentro de cada objetivo.
CAMPO_ACOES_OEO = "acoes_estrategicas"

# Lista de metas dentro de cada objetivo e campo com o id do indicador.
CAMPO_METAS_OEO = "metas"
CAMPO_INDICADOR_NA_META = "id_indicador"

# Na ação estratégica do programa: ids das ações estratégicas dos OEO associadas.
CAMPO_ACOES_OEO_NA_ACAO_PROGRAMA = "objetivos_estrategicos_relacionados"

TITULO_SECAO_ISPN = "### Lançamento de indicadores ISPN"
TITULO_SECAO_OEO = "### Lançamento de indicadores dos Objetivos Estratégicos Organizacionais"


def _ids_como_str(valor):
    """
    Normaliza um id ou uma lista de ids para um set de strings.
    """

    if valor is None:
        return set()

    if not isinstance(valor, list):
        valor = [valor]

    return {
        str(item)
        for item in valor
        if item
    }


def _nome_objetivo_oeo(objetivo):

    return (
        objetivo.get("titulo")
        or objetivo.get("objetivo")
        or objetivo.get("nome")
        or "Objetivo sem título"
    )


def obter_colecao_lancamentos_oeo(db):
    """
    Retorna a coleção de lançamentos de indicadores dos OEO,
    criando-a (com índice por registro de entrega) caso ainda não exista.
    """

    if COLECAO_LANCAMENTOS_OEO not in db.list_collection_names():

        try:

            db.create_collection(
                COLECAO_LANCAMENTOS_OEO
            )

        except CollectionInvalid:

            # Criada por outra sessão ao mesmo tempo.
            pass

        db[COLECAO_LANCAMENTOS_OEO].create_index(
            "id_lanc_entrega"
        )

    return db[COLECAO_LANCAMENTOS_OEO]


def listar_objetivos_oeo(db):
    """
    Lista os objetivos estratégicos organizacionais cadastrados.
    """

    objetivos = []

    for doc in db[COLECAO_ESTRATEGIA].find(
        {
            CAMPO_BLOCO_OEO: {"$exists": True}
        },
        {
            CAMPO_BLOCO_OEO: 1
        }
    ):

        bloco = doc.get(CAMPO_BLOCO_OEO) or {}

        lista = bloco.get(
            CAMPO_LISTA_OEO
        ) if isinstance(bloco, dict) else None

        if isinstance(lista, list):

            objetivos.extend(
                objetivo
                for objetivo in lista
                if isinstance(objetivo, dict)
            )

    return objetivos


def obter_indicadores_oeo_da_entrega(db, entrega):
    """
    Retorna os indicadores OEO que se aplicam à entrega, agrupados por objetivo:

    [
        {
            "objetivo_id": <id do objetivo>,
            "objetivo_nome": str,
            "indicadores": [documento de indicadores_oeo, ...]
        },
        ...
    ]

    Lista vazia quando nenhuma ação estratégica da entrega
    está associada a ações dos objetivos estratégicos.
    """

    acoes_entrega = _ids_como_str(
        entrega.get("acoes_estrat_programa", [])
    )

    if not acoes_entrega:
        return []

    objetivos = listar_objetivos_oeo(db)

    # Mapa: ação estratégica do OEO -> objetivo ao qual ela pertence.
    # (os _id das ações dos OEO podem estar gravados como string,
    # por isso a comparação é sempre feita em string)
    objetivo_da_acao_oeo = {}
    objetivos_vinculados = set()

    for objetivo in objetivos:

        objetivo_id = str(objetivo.get("_id"))

        acoes_oeo = objetivo.get(CAMPO_ACOES_OEO) or []

        for acao_oeo in acoes_oeo:

            if not isinstance(acao_oeo, dict):
                continue

            objetivo_da_acao_oeo[
                str(acao_oeo.get("_id"))
            ] = objetivo_id

    # Ações estratégicas do programa usadas na entrega.
    acoes_entrega_object_ids = [
        ObjectId(acao_id)
        for acao_id in acoes_entrega
        if ObjectId.is_valid(acao_id)
    ]

    programas_com_acoes = db["programas_areas"].find(
        {
            "acoes_estrategicas._id": {
                "$in": acoes_entrega_object_ids
            }
        },
        {
            "acoes_estrategicas": 1
        }
    )

    for programa in programas_com_acoes:

        for acao in programa.get("acoes_estrategicas", []):

            if str(acao.get("_id")) not in acoes_entrega:
                continue

            acoes_oeo_ligadas = _ids_como_str(
                acao.get(CAMPO_ACOES_OEO_NA_ACAO_PROGRAMA)
            )

            for acao_oeo_id in acoes_oeo_ligadas:

                objetivo_id = objetivo_da_acao_oeo.get(
                    acao_oeo_id
                )

                if objetivo_id:
                    objetivos_vinculados.add(objetivo_id)

    if not objetivos_vinculados:
        return []

    mapa_indicadores_oeo = {
        str(indicador["_id"]): indicador
        for indicador in db[COLECAO_INDICADORES_OEO].find()
    }

    grupos = []
    indicadores_ja_incluidos = set()

    # Mantém a ordem dos objetivos da página de Estratégia.
    for objetivo in objetivos:

        objetivo_id = str(objetivo.get("_id"))

        if objetivo_id not in objetivos_vinculados:
            continue

        # Indicadores referenciados nas metas do objetivo.
        ids_indicadores_objetivo = []

        for meta in objetivo.get(CAMPO_METAS_OEO) or []:

            if not isinstance(meta, dict):
                continue

            id_indicador = meta.get(CAMPO_INDICADOR_NA_META)

            if id_indicador:
                ids_indicadores_objetivo.append(str(id_indicador))

        indicadores_objetivo = sorted(
            [
                mapa_indicadores_oeo[indicador_id]
                for indicador_id in dict.fromkeys(ids_indicadores_objetivo)
                if indicador_id in mapa_indicadores_oeo
                and indicador_id not in indicadores_ja_incluidos
            ],
            key=lambda i: str(i.get("nome_indicador", "")).lower()
        )

        if not indicadores_objetivo:
            continue

        indicadores_ja_incluidos.update(
            str(indicador["_id"])
            for indicador in indicadores_objetivo
        )

        grupos.append(
            {
                "objetivo_id": objetivo.get("_id"),
                "objetivo_nome": _nome_objetivo_oeo(objetivo),
                "indicadores": indicadores_objetivo
            }
        )

    return grupos


def campo_valor_indicador(
    container,
    tipo_variavel,
    key,
    valor_atual=None
):
    """
    Desenha o campo de valor conforme o tipo do indicador (int, float ou str).
    """

    if tipo_variavel == "float":

        try:
            valor_inicial = float(valor_atual) if valor_atual not in [None, ""] else 0.0
        except (TypeError, ValueError):
            valor_inicial = 0.0

        return container.number_input(
            "Valor",
            value=valor_inicial,
            step=0.01,
            format="%.2f",
            key=key
        )

    if tipo_variavel == "str":

        return container.text_input(
            "Valor",
            value="" if valor_atual is None else str(valor_atual),
            key=key
        )

    try:
        valor_inicial = int(valor_atual) if valor_atual not in [None, ""] else 0
    except (TypeError, ValueError):
        valor_inicial = 0

    return container.number_input(
        "Valor",
        value=valor_inicial,
        step=1,
        format="%d",
        key=key
    )


# Tipo do indicador no momento do lançamento:
#   "Número inteiro" -> int | "Número decimal" -> float | "Texto" -> str
# (também aceita os valores antigos "int", "float" e "str").
MAPA_TIPO_INDICADOR = {
    "Número inteiro": "int",
    "Número decimal": "float",
    "Texto": "str",
    "int": "int",
    "float": "float",
    "str": "str"
}


def tipo_variavel_indicador(indicador):
    """
    Retorna o tipo do indicador no padrão int / float / str,
    lendo o campo "tipo_dado" ou "tipo_variavel".
    Sem tipo reconhecido, considera int.
    """

    for campo in ["tipo_dado", "tipo_variavel"]:

        tipo = MAPA_TIPO_INDICADOR.get(
            str(indicador.get(campo) or "").strip()
        )

        if tipo:
            return tipo

    return "int"


def converter_valor_indicador(tipo_variavel, valor):

    if tipo_variavel == "float":
        return float(valor)

    if tipo_variavel == "str":
        return str(valor)

    return int(valor)


# ##########################################################
# Tipo e valor dos indicadores OEO (somente int / float)
# ##########################################################

# Aceita também os rótulos antigos, caso algum indicador ainda não tenha sido convertido.
MAPA_TIPO_INDICADOR_OEO = {
    "int": "int",
    "float": "float",
    "Número inteiro": "int",
    "Número decimal": "float",
}


def tipo_variavel_indicador_oeo(indicador):
    """
    Retorna "int" ou "float" para um indicador OEO.
    Sem tipo reconhecido (inclusive indicadores antigos do tipo "Texto"), considera int.
    """

    tipo = str(indicador.get("tipo_dado") or "").strip()

    return MAPA_TIPO_INDICADOR_OEO.get(tipo, "int")


def _numero_salvo(valor):
    """
    Converte o valor já salvo (int, float ou texto no formato brasileiro) em número.
    """

    if valor in [None, ""] or isinstance(valor, bool):
        return 0

    if isinstance(valor, (int, float)):
        return valor

    return br_to_float(str(valor))


def campo_valor_indicador_oeo(container, tipo_variavel, key, valor_atual=None):
    """
    Desenha o campo de valor de um indicador OEO: inteiro ou decimal.
    """

    numero = _numero_salvo(valor_atual)

    if tipo_variavel == "float":

        return container.number_input(
            "Valor",
            value=float(numero),
            step=0.01,
            format="%.2f",
            key=key
        )

    return container.number_input(
        "Valor",
        value=int(round(numero)),
        step=1,
        format="%d",
        key=key
    )


def converter_valor_indicador_oeo(tipo_variavel, valor):

    if tipo_variavel == "float":
        return float(valor)

    return int(valor)


def formulario_indicadores_oeo(
    grupos_oeo,
    prefixo_key,
    lancamentos_atuais=None
):
    """
    Desenha os campos de lançamento dos indicadores dos objetivos estratégicos.

    - lancamentos_atuais: dict {id_indicador (str): lançamento existente}, usado na edição.

    Retorna dict {id_indicador (str): dados digitados}.
    """

    valores = {}

    st.markdown(
        TITULO_SECAO_OEO
    )

    if not grupos_oeo:

        st.caption(
            "Esta entrega não está associada a ações dos Objetivos Estratégicos Organizacionais."
        )

        st.divider()

        return valores

    lancamentos_atuais = lancamentos_atuais or {}

    for grupo in grupos_oeo:

        st.caption(
            f"Objetivo estratégico: **{grupo['objetivo_nome']}**"
        )

        for indicador in grupo["indicadores"]:

            indicador_id = str(indicador["_id"])

            tipo_variavel = tipo_variavel_indicador_oeo(
                indicador
            )

            lancamento_atual = lancamentos_atuais.get(
                indicador_id
            )

            st.markdown(
                f"**{indicador.get('nome_indicador', 'Indicador sem nome')}**"
            )

            col1, col2 = st.columns([1, 4])

            valor = campo_valor_indicador_oeo(
                col1,
                tipo_variavel,
                key=f"{prefixo_key}_oeo_valor_{indicador_id}",
                valor_atual=(
                    lancamento_atual.get("valor")
                    if lancamento_atual
                    else None
                )
            )

            observacoes = col2.text_input(
                "Observações",
                value=(
                    lancamento_atual.get("observacoes") or ""
                    if lancamento_atual
                    else ""
                ),
                key=f"{prefixo_key}_oeo_obs_{indicador_id}"
            )

            valores[indicador_id] = {
                "valor": valor,
                "observacoes": observacoes,
                "tipo_variavel": tipo_variavel,
                "lancamento": lancamento_atual
            }

            st.divider()

    return valores


def salvar_lancamentos_oeo(
    db,
    valores_oeo,
    id_lanc_entrega,
    ano
):
    """
    Insere ou atualiza os lançamentos de indicadores OEO de um registro de entrega
    na coleção lancamentos_indicadores_oeo (criada se ainda não existir).
    """

    if not valores_oeo:
        return

    colecao = obter_colecao_lancamentos_oeo(db)

    ano = str(ano)

    for indicador_id, dados in valores_oeo.items():

        valor_novo = converter_valor_indicador_oeo(
            dados["tipo_variavel"],
            dados["valor"]
        )

        lancamento_existente = dados.get("lancamento")

        # Lançamento novo.
        if not lancamento_existente:

            if valor_novo == 0:
                continue

            colecao.insert_one(
                {
                    "id_do_indicador": ObjectId(indicador_id),
                    "data_anotacao": datetime.now(),
                    "valor": valor_novo,
                    "ano": ano,
                    "observacoes": dados["observacoes"],
                    "tipo": "ispn",
                    "id_lanc_entrega": id_lanc_entrega
                }
            )

            continue

        # Atualiza somente os campos modificados.
        campos = {}

        if lancamento_existente.get("valor") != valor_novo:
            campos["valor"] = valor_novo

        if lancamento_existente.get("observacoes", "") != dados["observacoes"]:
            campos["observacoes"] = dados["observacoes"]

        if lancamento_existente.get("ano", "") != ano:
            campos["ano"] = ano

        if campos:

            colecao.update_one(
                {
                    "_id": lancamento_existente["_id"]
                },
                {
                    "$set": campos
                }
            )


# ##########################################################
# Diálogo para cadastro de nova entrega
# ##########################################################

@st.dialog("Cadastrar nova entrega", width="large", on_dismiss="rerun")
def cadastrar_entrega():

    # Conexão com as coleções utilizadas no formulário.
    db = conectar_mongo_portal_ispn()

    projetos_ispn = db["projetos_ispn"]
    programas = db["programas_areas"]
    indicadores = db["indicadores"]
    pessoas = db["pessoas"]

    # ----------------------------------------------------------
    # Mapa de projetos
    # ----------------------------------------------------------

    projetos = list(
        projetos_ispn.find(
            {},
            {
                "_id": 1,
                "sigla": 1,
                "programas": 1
            }
        )
    )

    projetos_dict = {
        str(p["_id"]): p.get("sigla", "")
        for p in projetos
    }

    projetos_options = sorted(
        projetos_dict.keys(),
        key=lambda x: projetos_dict[x].lower()
    )

    # ----------------------------------------------------------
    # Projeto de origem
    # ----------------------------------------------------------

    projeto_selecionado = st.selectbox(
        "Projeto",
        options=projetos_options,
        index=None,
        format_func=lambda x: projetos_dict.get(
            x,
            "Projeto não encontrado"
        ),
        placeholder=""
    )

    # ----------------------------------------------------------
    # Dados do projeto selecionado
    # ----------------------------------------------------------

    projeto = None

    if projeto_selecionado:

        projeto = projetos_ispn.find_one(
            {
                "_id": ObjectId(projeto_selecionado)
            }
        )

    # ----------------------------------------------------------
    # Programas envolvidos na entrega
    # ----------------------------------------------------------

    programas_ids = set()

    if projeto:

        programas_projeto = projeto.get(
            "programas",
            []
        )

        if isinstance(programas_projeto, list):

            for programa_id in programas_projeto:

                programas_ids.add(
                    str(programa_id)
                )

    # ----------------------------------------------------------
    # Ações estratégicas dos programas envolvidos
    # ----------------------------------------------------------

    mapa_acoes_programa = {}
    mapa_programa_acao = {}

    for programa in programas.find():

        programa_id = str(programa["_id"])

        if programa_id not in programas_ids:
            continue

        nome_programa = programa.get(
            "nome_programa_area",
            ""
        )

        for acao in programa.get(
            "acoes_estrategicas",
            []
        ):

            acao_id = str(acao["_id"])

            mapa_acoes_programa[acao_id] = acao.get(
                "acao_estrategica",
                ""
            )

            mapa_programa_acao[acao_id] = nome_programa

    # Ordena primeiro pelo programa e depois pela ação.
    acoes_programa_options = sorted(
        mapa_acoes_programa.keys(),
        key=lambda x: (
            mapa_programa_acao.get(x, "").lower(),
            mapa_acoes_programa.get(x, "").lower()
        )
    )

    # ----------------------------------------------------------
    # Mapa de pessoas
    # ----------------------------------------------------------

    pessoas_dict = {
        str(p["_id"]): p.get("nome_completo", "")
        for p in pessoas.find(
            {},
            {
                "_id": 1,
                "nome_completo": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Mapa de indicadores
    # ----------------------------------------------------------

    indicadores_dict = {
        str(indicador["_id"]): indicador.get(
            "nome_indicador",
            ""
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "nome_indicador": 1
            }
        )
    }

    indicadores_options = sorted(
        indicadores_dict.keys(),
        key=lambda x: indicadores_dict[x].lower()
    )

    # ----------------------------------------------------------
    # Identificação da entrega
    # ----------------------------------------------------------

    if projeto:

        projeto_sigla = projeto.get(
            "sigla",
            ""
        )

        st.caption(
            f"Projeto: **{projeto_sigla}**"
        )

    st.write("")

    # ----------------------------------------------------------
    # Formulário de cadastro
    # ----------------------------------------------------------

    nome_da_entrega = st.text_input(
        "Nome da entrega *",
        value=""
    )

    col1, col2 = st.columns(2)

    data_inicio = col1.date_input(
        "Data de início *",
        value=None,
        format="DD/MM/YYYY"
    )

    data_fim = col2.date_input(
        "Previsão de conclusão *",
        value=None,
        format="DD/MM/YYYY"
    )

    col1, col2 = st.columns(2)

    situacoes = [
        "Prevista",
        "Atrasada",
        "Concluída"
    ]

    situacao = col1.selectbox(
        "Situação",
        options=SITUACOES_ENTREGA,
        index=None,
        placeholder=""
    )

    opcoes_progresso = [
        0,
        10,
        20,
        30,
        40,
        50,
        60,
        70,
        80,
        90,
        100
    ]

    progresso = col2.selectbox(
        "Progresso",
        options=opcoes_progresso,
        index=None,
        format_func=lambda x: f"{x}%",
        placeholder=""
    )

    col1, col2 = st.columns(2)

    with col1:

        responsaveis = st.multiselect(
            "Responsáveis",
            options=list(
                pessoas_dict.keys()
            ),
            format_func=lambda x: pessoas_dict.get(
                x,
                "Pessoa não encontrada"
            ),
            placeholder=""
        )

    with col2:

        projetos_relacionados_options = [
            projeto_id
            for projeto_id in projetos_dict.keys()
            if projeto_id != projeto_selecionado
        ]

        projetos_relacionados = st.multiselect(
            "Demais projetos relacionados",
            options=projetos_relacionados_options,
            format_func=lambda x: projetos_dict.get(
                x,
                "Projeto não encontrado"
            ),
            placeholder=""
        )

    # ----------------------------------------------------------
    # Ações estratégicas
    # ----------------------------------------------------------

    acoes_estrat_programa = st.multiselect(
        "Contribui com quais ações estratégicas do programa/área?",
        options=acoes_programa_options,
        format_func=lambda x: (
            f"[{mapa_programa_acao.get(x, '')}] "
            f"{mapa_acoes_programa.get(x, '')}"
        ),
        placeholder=""
    )

    # ----------------------------------------------------------
    # Indicadores
    # ----------------------------------------------------------

    indicadores_relacionados = st.multiselect(
        "Contribui com quais indicadores?",
        options=indicadores_options,
        format_func=lambda x: indicadores_dict.get(
            x,
            "Indicador não encontrado"
        ),
        placeholder=""
    )

    st.write("")

    cadastrar = st.button(
        "Cadastrar entrega",
        icon=":material/save:",
        width=200
    )

    # ----------------------------------------------------------
    # Salvamento da nova entrega
    # ----------------------------------------------------------

    if cadastrar:

        if not projeto_selecionado:
            st.warning(
                "Selecione o projeto da entrega."
            )
            return

        if not nome_da_entrega.strip():
            st.warning(
                "Informe o nome da entrega."
            )
            return

        if not data_inicio:
            st.warning(
                "Informe a data de início da entrega."
            )
            return

        if not data_fim:
            st.warning(
                "Informe a previsão de conclusão da entrega."
            )
            return

        if data_fim < data_inicio:
            st.warning(
                "A previsão de conclusão não pode ser anterior à data de início."
            )
            return

        # Mantém o formato de datas utilizado nos documentos existentes.
        data_inicio_salvar = data_inicio.strftime("%d/%m/%Y")
        data_fim_salvar = data_fim.strftime("%d/%m/%Y")

        entrega_id = ObjectId()

        nova_entrega = {
            "_id": entrega_id,
            "nome_da_entrega": nome_da_entrega.strip(),
            "data_inicio": data_inicio_salvar,
            "previsao_da_conclusao": data_fim_salvar,
            "responsaveis": [
                ObjectId(r)
                for r in responsaveis
            ],
            "situacao": situacao,
            "progresso": int(progresso) if progresso is not None else 0,
            "projetos_relacionados": [
                ObjectId(p)
                for p in projetos_relacionados
            ],
            "acoes_estrat_programa": [
                ObjectId(a)
                for a in acoes_estrat_programa
            ],
            "indicadores_relacionados": [
                ObjectId(i)
                for i in indicadores_relacionados
            ],
            "_projeto_origem_id": ObjectId(
                projeto_selecionado
            ),
            "_projeto_origem_sigla": projetos_dict[
                projeto_selecionado
            ],
            "lancamentos_entregas": []
        }

        resultado = projetos_ispn.update_one(
            {
                "_id": ObjectId(projeto_selecionado)
            },
            {
                "$push": {
                    "entregas": nova_entrega
                }
            }
        )

        if resultado.modified_count:

            st.success(
                "Entrega cadastrada com sucesso!"
            )

            time.sleep(3)

            st.rerun()

        else:

            st.error(
                "Não foi possível cadastrar a entrega."
            )







# Função do diálogo para exibição dos detalhes da entrega
@st.dialog("Detalhes da Entrega", width="large", on_dismiss="rerun")
def mostrar_detalhes_entrega(entrega_id):

    db = conectar_mongo_portal_ispn()

    projeto = db["projetos_ispn"].find_one(
        {
            "entregas._id": ObjectId(entrega_id)
        }
    )

    if not projeto:
        st.warning("Projeto da entrega não encontrado.")
        return

    projeto_sigla = projeto.get("sigla", "")
    projeto_nome = projeto.get("nome_do_projeto", "")

    projeto_identificacao = " - ".join(
        valor
        for valor in [projeto_sigla, projeto_nome]
        if valor
    )

    entrega = None

    for item in projeto.get("entregas", []):

        if str(item.get("_id")) == str(entrega_id):

            entrega = item
            break

    if not entrega:
        st.warning("Entrega não encontrada no projeto.")
        return

    # --------------------------------------------------
    # Mapas auxiliares
    # --------------------------------------------------

    mapa_pessoas = {
        str(p["_id"]): p.get(
            "nome_completo",
            "Nome não informado"
        )
        for p in db["pessoas"].find()
    }

    mapa_indicadores = {
        str(i["_id"]): i
        for i in db["indicadores"].find()
    }

    mapa_projetos = {
        str(p["_id"]): p.get(
            "nome_do_projeto",
            p.get("sigla", "Projeto não informado")
        )
        for p in db["projetos_ispn"].find()
    }

    # Ações estratégicas ficam dentro de programas_areas.acoes_estrategicas
    mapa_acoes = {}

    for programa in db["programas_areas"].find(
        {"acoes_estrategicas": {"$exists": True}},
        {"nome_programa_area": 1, "acoes_estrategicas": 1}
    ):

        nome_programa = programa.get("nome_programa_area", "")

        for acao in programa.get("acoes_estrategicas", []) or []:

            if not isinstance(acao, dict) or not acao.get("_id"):
                continue

            mapa_acoes[str(acao["_id"])] = {
                "acao_estrategica": acao.get("acao_estrategica", ""),
                "programa": nome_programa
            }

    # --------------------------------------------------
    # Dados principais da entrega
    # --------------------------------------------------

    nome_entrega = entrega.get(
        "nome_da_entrega",
        "Entrega sem nome"
    )

    situacao = entrega.get(
        "situacao",
        "Não informada"
    )

    progresso = entrega.get(
        "progresso",
        0
    )

    data_inicio = entrega.get(
        "data_inicio",
        "Não informada"
    )

    previsao = entrega.get(
        "previsao_da_conclusao",
        "Não informada"
    )

    # --------------------------------------------------
    # Responsáveis
    # --------------------------------------------------

    responsaveis = entrega.get(
        "responsaveis",
        []
    )

    if not isinstance(responsaveis, list):
        responsaveis = []

    nomes_responsaveis = []

    for responsavel_id in responsaveis:

        nome = mapa_pessoas.get(
            str(responsavel_id)
        )

        if nome:
            nomes_responsaveis.append(nome)

    responsaveis_texto = (
        ", ".join(nomes_responsaveis)
        if nomes_responsaveis
        else "Nenhum responsável informado"
    )

    # --------------------------------------------------
    # Indicadores relacionados
    # --------------------------------------------------

    indicadores_ids = entrega.get(
        "indicadores_relacionados",
        []
    )

    if not isinstance(indicadores_ids, list):
        indicadores_ids = []

    nomes_indicadores = []

    for indicador_id in indicadores_ids:

        indicador = mapa_indicadores.get(
            str(indicador_id)
        )

        if indicador:

            nome_indicador = (
                indicador.get("nome")
                or indicador.get("nome_indicador")
                or indicador.get("descricao")
                or str(indicador_id)
            )

            nomes_indicadores.append(
                nome_indicador
            )

    # --------------------------------------------------
    # Projetos relacionados
    # --------------------------------------------------

    projetos_ids = entrega.get(
        "projetos_relacionados",
        []
    )

    if not isinstance(projetos_ids, list):
        projetos_ids = []

    nomes_projetos = []

    for projeto_id in projetos_ids:

        nome_projeto = mapa_projetos.get(
            str(projeto_id)
        )

        if nome_projeto:
            nomes_projetos.append(
                nome_projeto
            )

    # --------------------------------------------------
    # Ações estratégicas relacionadas
    # --------------------------------------------------

    acoes_ids = entrega.get(
        "acoes_estrat_programa",
        []
    )

    if not isinstance(acoes_ids, list):
        acoes_ids = []

    nomes_acoes = []

    for acao_id in acoes_ids:

        acao = mapa_acoes.get(
            str(acao_id)
        )

        if not acao:
            continue

        nome_acao = acao["acao_estrategica"] or str(acao_id)

        if acao["programa"]:
            nome_acao = f"{nome_acao}"

        nomes_acoes.append(
            nome_acao
        )

    # --------------------------------------------------
    # Apresentação
    # --------------------------------------------------

    st.markdown(
        f"### {nome_entrega}"
    )

    st.write("")


    # Identificação do projeto

    st.write(
        f"**Projeto:** {projeto_identificacao}"
    )




    col1, col2 = st.columns(
        [1, 1],
        gap="medium"
    )

    # ==================================================
    # COLUNA 1 — INFORMAÇÕES DA ENTREGA
    # ==================================================

    with col1:

        st.write(
            f"**Responsável(is):** {responsaveis_texto}"
        )

        st.write("")


        sub_col1, sub_col2 = st.columns(2        )


        sub_col1.write(
            "**Data de início:**"
        )

        sub_col1.write(
            "**Previsão de conclusão:**"
        )


        sub_col2.write(
            f"{data_inicio}"
        )


        sub_col2.write(
            f"{previsao}"
        )

        st.write('')


        cor_badge = ESTILO_SITUACAO.get(
            situacao,
            {}
        ).get("badge", "gray")

        st.markdown(
            f"**Situação:** :{cor_badge}-badge[{situacao}]"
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





    # ==================================================
    # COLUNA 2 — RELAÇÕES E RESPONSABILIDADES
    # ==================================================

    with col2:


        st.write(
            "**Indicadores relacionados:**"
        )

        if nomes_indicadores:

            for nome in nomes_indicadores:
                st.write(
                    f"- {nome}"
                )

        else:

            st.caption(
                "Nenhum indicador relacionado."
            )

        st.write(
            "**Projetos relacionados:**"
        )

        if nomes_projetos:

            for nome in nomes_projetos:
                st.write(
                    f"- {nome}"
                )

        else:

            st.caption(
                "Nenhum projeto relacionado."
            )

        st.write(
            "**Ações estratégicas do programa relacionadas:**"
        )

        if nomes_acoes:

            for nome in nomes_acoes:
                st.write(
                    f"- {nome}"
                )

        else:

            st.caption(
                "Nenhuma ação estratégica relacionada."
            )






# ##########################################################
# Diálogo para cadastro de novo registro da entrega
# ##########################################################

@st.dialog("Novo registro de entrega", width="large", on_dismiss="rerun")
def cadastrar_registro_entrega(
    entrega_id=None,
    entrega_selecionada=True
):

    # Conexão com as coleções utilizadas no registro.
    db = conectar_mongo_portal_ispn()

    projetos_ispn = db["projetos_ispn"]
    indicadores = db["indicadores"]
    colecao_lancamentos = db["lancamentos_indicadores"]



    # ----------------------------------------------------------
    # Seleção do projeto e da entrega
    # ----------------------------------------------------------

    if not entrega_selecionada:

        projetos = list(
            projetos_ispn.find(
                {},
                {
                    "_id": 1,
                    "sigla": 1,
                    "entregas": 1
                }
            )
        )

        projetos_com_entregas = [
            projeto
            for projeto in projetos
            if projeto.get("entregas")
        ]

        if not projetos_com_entregas:

            st.warning(
                "Não há projetos com entregas cadastradas."
            )

            return

        projetos_dict = {
            str(projeto["_id"]): projeto.get(
                "sigla",
                "Projeto sem sigla"
            )
            for projeto in projetos_com_entregas
        }

        projeto_id_selecionado = st.selectbox(
            "Projeto",
            options=list(projetos_dict.keys()),
            format_func=lambda projeto_id: projetos_dict[projeto_id],
            index=None,
            placeholder="Selecione o projeto"
        )

        if not projeto_id_selecionado:

            st.caption(
                "Selecione um projeto para visualizar suas entregas."
            )

            return

        projeto = next(
            projeto
            for projeto in projetos_com_entregas
            if str(projeto["_id"]) == projeto_id_selecionado
        )

        entregas_projeto = projeto.get(
            "entregas",
            []
        )

        entregas_dict = {
            str(entrega["_id"]): entrega.get(
                "nome_da_entrega",
                "Entrega sem nome"
            )
            for entrega in entregas_projeto
        }

        entrega_id_selecionada = st.selectbox(
            "Entrega",
            options=list(entregas_dict.keys()),
            format_func=lambda entrega_id: entregas_dict[entrega_id],
            index=None,
            placeholder="Selecione a entrega"
        )

        if not entrega_id_selecionada:

            st.caption(
                "Selecione uma entrega para continuar."
            )

            return

        entrega_id = entrega_id_selecionada


    # ----------------------------------------------------------
    # Localiza o projeto que contém a entrega
    # ----------------------------------------------------------

    try:

        entrega_object_id = ObjectId(
            entrega_id
        )

    except Exception:

        st.error(
            "Identificador da entrega inválido."
        )

        return

    projeto = projetos_ispn.find_one(
        {
            "entregas._id": entrega_object_id
        }
    )

    if not projeto:

        st.error(
            "Projeto da entrega não encontrado."
        )

        return



    # ----------------------------------------------------------
    # Localiza a entrega
    # ----------------------------------------------------------

    entrega = next(
        (
            item
            for item in projeto.get("entregas", [])
            if item.get("_id") == entrega_object_id
        ),
        None
    )

    if not entrega:
        st.error("Entrega não encontrada.")
        return

    # ----------------------------------------------------------
    # Mapa de indicadores
    # ----------------------------------------------------------

    mapa_indicadores = {
        str(indicador["_id"]): indicador.get(
            "nome_indicador",
            ""
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "nome_indicador": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Mapa do tipo de variável
    # ----------------------------------------------------------

    mapa_tipo_variavel = {
        str(indicador["_id"]): tipo_variavel_indicador(
            indicador
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "tipo_variavel": 1,
                "tipo_dado": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Indicadores dos objetivos estratégicos ligados à entrega
    # ----------------------------------------------------------

    grupos_oeo = obter_indicadores_oeo_da_entrega(
        db,
        entrega
    )

    # ----------------------------------------------------------
    # Identificação da entrega
    # ----------------------------------------------------------

    st.write(
        f"Entrega: **{entrega.get('nome_da_entrega', '')}**"
    )

    st.write("")

    # ----------------------------------------------------------
    # Dados do lançamento
    # ----------------------------------------------------------

    ano_atual = datetime.now().year
    ano_inicial = 2024
    ano_final = ano_atual + 6

    anos_disponiveis = list(
        range(
            ano_inicial,
            ano_final + 1
        )
    )

    ano_lancamento = st.selectbox(
        "Ano do registro",
        options=anos_disponiveis,
        index=anos_disponiveis.index(ano_atual)
    )

    anotacoes_lancamento = st.text_area(
        "Anotações"
    )

    st.divider()

    st.markdown(
        TITULO_SECAO_ISPN
    )

    valores_indicadores = {}

    indicadores_entrega = entrega.get(
        "indicadores_relacionados",
        []
    )

    if not indicadores_entrega:

        st.caption(
            "Nenhum indicador ISPN relacionado a esta entrega."
        )

        st.divider()

    for indicador in indicadores_entrega:

        indicador_id = str(indicador)

        nome_indicador = mapa_indicadores.get(
            indicador_id,
            "Indicador não encontrado"
        )

        tipo_variavel = mapa_tipo_variavel.get(
            indicador_id,
            "int"
        )

        st.markdown(
            f"**{nome_indicador}**"
        )

        col1, col2 = st.columns([1, 4])

        if tipo_variavel == "float":

            valor = col1.number_input(
                "Valor",
                step=0.01,
                format="%.2f",
                key=f"valor_{entrega_id}_{indicador_id}"
            )

        elif tipo_variavel == "str":

            valor = col1.text_input(
                "Valor",
                key=f"valor_{entrega_id}_{indicador_id}"
            )

        else:

            valor = col1.number_input(
                "Valor",
                step=1,
                format="%d",
                key=f"valor_{entrega_id}_{indicador_id}"
            )

        observacoes = col2.text_input(
            "Observações",
            key=f"obs_{entrega_id}_{indicador_id}"
        )

        valores_indicadores[indicador] = {
            "valor": valor,
            "observacoes": observacoes
        }

        st.divider()

    # ----------------------------------------------------------
    # Lançamento dos indicadores dos objetivos estratégicos
    # ----------------------------------------------------------

    valores_oeo = formulario_indicadores_oeo(
        grupos_oeo,
        prefixo_key=f"novo_{entrega_id}"
    )

    # ----------------------------------------------------------
    # Salvamento
    # ----------------------------------------------------------

    salvar = st.button(
        "Salvar registro",
        icon=":material/save:",
        type="primary"
    )

    if salvar:

        if not ano_lancamento:

            st.warning(
                "Informe o ano do registro."
            )

            return

        novo_lancamento_entrega = {
            "_id": ObjectId(),
            "ano": str(ano_lancamento),
            "anotacoes": anotacoes_lancamento,
            "autor": st.session_state.get("nome")
        }

        id_lanc_entrega = novo_lancamento_entrega["_id"]

        # Adiciona o lançamento somente à entrega selecionada.
        resultado = projetos_ispn.update_one(
            {
                "_id": projeto["_id"],
                "entregas._id": entrega_object_id
            },
            {
                "$push": {
                    "entregas.$.lancamentos_entregas":
                        novo_lancamento_entrega
                }
            }
        )

        if not resultado.modified_count:

            st.error(
                "Não foi possível salvar o registro."
            )

            return

        # ------------------------------------------------------
        # Registros dos indicadores
        # ------------------------------------------------------

        for indicador_id, dados in valores_indicadores.items():

            if dados["valor"] in ["", None, 0]:
                continue

            tipo_variavel = mapa_tipo_variavel.get(
                str(indicador_id),
                "int"
            )

            if tipo_variavel == "float":

                valor_final = float(
                    dados["valor"]
                )

            elif tipo_variavel == "str":

                valor_final = str(
                    dados["valor"]
                )

            else:

                valor_final = int(
                    dados["valor"]
                )

            colecao_lancamentos.insert_one(
                {
                    "id_do_indicador": ObjectId(
                        indicador_id
                    ),
                    "projeto": projeto["_id"],
                    "data_anotacao": datetime.now(),
                    "autor_anotacao": st.session_state.get(
                        "nome"
                    ),
                    "valor": valor_final,
                    "ano": str(ano_lancamento),
                    "observacoes": dados["observacoes"],
                    "tipo": "ispn",
                    "id_lanc_entrega": id_lanc_entrega
                }
            )

        # ------------------------------------------------------
        # Registros dos indicadores dos objetivos estratégicos
        # ------------------------------------------------------

        salvar_lancamentos_oeo(
            db,
            valores_oeo,
            id_lanc_entrega=id_lanc_entrega,
            ano=ano_lancamento
        )

        st.success(
            "Registro salvo com sucesso!",
            icon=":material/check:"
        )

        time.sleep(3)

        st.rerun()



# ##########################################################
# Diálogo para edição de registro da entrega
# ##########################################################

@st.dialog("Editar registro", width="large", on_dismiss="rerun")
def editar_registro_entrega(
    lancamento_id,
    entrega_id
):

    # Conexão com as coleções utilizadas no registro.
    db = conectar_mongo_portal_ispn()

    projetos_ispn = db["projetos_ispn"]
    indicadores = db["indicadores"]
    colecao_lancamentos = db["lancamentos_indicadores"]
    colecao_lancamentos_oeo = db[COLECAO_LANCAMENTOS_OEO]

    # ----------------------------------------------------------
    # Converte os identificadores
    # ----------------------------------------------------------

    try:

        lancamento_object_id = ObjectId(
            lancamento_id
        )

        entrega_object_id = ObjectId(
            entrega_id
        )

    except Exception:

        st.error(
            "Identificador do registro ou da entrega inválido."
        )

        return

    # ----------------------------------------------------------
    # Localiza o projeto e a entrega
    # ----------------------------------------------------------

    projeto = projetos_ispn.find_one(
        {
            "entregas._id": entrega_object_id
        }
    )

    if not projeto:

        st.error(
            "Projeto da entrega não encontrado."
        )

        return

    entrega = next(
        (
            item
            for item in projeto.get("entregas", [])
            if item.get("_id") == entrega_object_id
        ),
        None
    )

    if not entrega:

        st.error(
            "Entrega não encontrada."
        )

        return

    # ----------------------------------------------------------
    # Localiza o registro
    # ----------------------------------------------------------

    lancamento = next(
        (
            item
            for item in entrega.get(
                "lancamentos_entregas",
                []
            )
            if item.get("_id") == lancamento_object_id
        ),
        None
    )

    if not lancamento:

        st.error(
            "Registro não encontrado."
        )

        return

    # ----------------------------------------------------------
    # Mapa de indicadores
    # ----------------------------------------------------------

    mapa_indicadores = {
        str(indicador["_id"]): indicador.get(
            "nome_indicador",
            ""
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "nome_indicador": 1
            }
        )
    }

    mapa_tipo_variavel = {
        str(indicador["_id"]): tipo_variavel_indicador(
            indicador
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "tipo_variavel": 1,
                "tipo_dado": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Indicadores dos objetivos estratégicos e lançamentos atuais
    # ----------------------------------------------------------

    grupos_oeo = obter_indicadores_oeo_da_entrega(
        db,
        entrega
    )

    lancamentos_oeo_atuais = {
        str(item["id_do_indicador"]): item
        for item in colecao_lancamentos_oeo.find(
            {
                "id_lanc_entrega": lancamento_object_id
            }
        )
    }

    # ----------------------------------------------------------
    # Identificação
    # ----------------------------------------------------------

    st.caption(
        f"Entrega: **{entrega.get('nome_da_entrega', '')}**"
    )

    st.write("")

    # ----------------------------------------------------------
    # Dados atuais do registro
    # ----------------------------------------------------------

    ano_atual_registro = lancamento.get(
        "ano",
        ""
    )

    try:

        ano_atual_registro = int(
            ano_atual_registro
        )

    except (TypeError, ValueError):

        ano_atual_registro = datetime.now().year

    ano_atual = datetime.now().year
    ano_inicial = 2024
    ano_final = ano_atual + 6

    anos_disponiveis = list(
        range(
            ano_inicial,
            ano_final + 1
        )
    )

    if ano_atual_registro not in anos_disponiveis:

        anos_disponiveis.append(
            ano_atual_registro
        )

        anos_disponiveis.sort()

    ano_lancamento = st.selectbox(
        "Ano do registro",
        options=anos_disponiveis,
        index=anos_disponiveis.index(
            ano_atual_registro
        )
    )

    anotacoes_lancamento = st.text_area(
        "Anotações",
        value=lancamento.get(
            "anotacoes",
            ""
        )
    )

    st.divider()

    st.markdown(
        TITULO_SECAO_ISPN
    )

    # ----------------------------------------------------------
    # Registros dos indicadores
    # ----------------------------------------------------------

    valores_indicadores = {}

    indicadores_entrega = entrega.get(
        "indicadores_relacionados",
        []
    )

    if not indicadores_entrega:

        st.caption(
            "Nenhum indicador ISPN relacionado a esta entrega."
        )

        st.divider()

    for indicador in indicadores_entrega:

        indicador_id = str(indicador)

        nome_indicador = mapa_indicadores.get(
            indicador_id,
            "Indicador não encontrado"
        )

        tipo_variavel = mapa_tipo_variavel.get(
            indicador_id,
            "int"
        )

        st.markdown(
            f"**{nome_indicador}**"
        )

        # Busca o lançamento atual deste indicador.
        lancamento_indicador = colecao_lancamentos.find_one(
            {
                "id_lanc_entrega": lancamento_object_id,
                "id_do_indicador": ObjectId(indicador_id)
            }
        )

        valor_atual = ""

        observacoes_atual = ""

        if lancamento_indicador:

            valor_atual = lancamento_indicador.get(
                "valor",
                ""
            )

            observacoes_atual = lancamento_indicador.get(
                "observacoes",
                ""
            )

        col1, col2 = st.columns([2, 3])

        if tipo_variavel == "float":

            try:
                valor_atual = float(
                    valor_atual
                )

            except (TypeError, ValueError):

                valor_atual = 0.0

            valor = col1.number_input(
                "Valor",
                value=valor_atual,
                step=0.01,
                format="%.2f",
                key=f"editar_valor_{lancamento_id}_{indicador_id}"
            )

        elif tipo_variavel == "str":

            valor = col1.text_input(
                "Valor",
                value=str(valor_atual)
                if valor_atual is not None
                else "",
                key=f"editar_valor_{lancamento_id}_{indicador_id}"
            )

        else:

            try:
                valor_atual = int(
                    valor_atual
                )

            except (TypeError, ValueError):

                valor_atual = 0

            valor = col1.number_input(
                "Valor",
                value=valor_atual,
                step=1,
                format="%d",
                key=f"editar_valor_{lancamento_id}_{indicador_id}"
            )

        observacoes = col2.text_input(
            "Observações",
            value=str(observacoes_atual)
            if observacoes_atual is not None
            else "",
            key=f"editar_obs_{lancamento_id}_{indicador_id}"
        )

        valores_indicadores[indicador] = {
            "valor": valor,
            "observacoes": observacoes,
            "lancamento": lancamento_indicador
        }

        st.divider()

    # ----------------------------------------------------------
    # Registros dos indicadores dos objetivos estratégicos
    # ----------------------------------------------------------

    valores_oeo = formulario_indicadores_oeo(
        grupos_oeo,
        prefixo_key=f"editar_{lancamento_id}",
        lancamentos_atuais=lancamentos_oeo_atuais
    )

    # ----------------------------------------------------------
    # Botões
    # ----------------------------------------------------------

    chave_confirmacao = f"confirmar_exclusao_registro_{lancamento_id}"

    with st.container(horizontal=True, horizontal_alignment="distribute"):

        atualizar = st.button(
            "Atualizar",
            icon=":material/save:",
            type="primary",
            width=200
        )

        excluir = st.button(
            "Excluir",
            icon=":material/delete:",
            type="secondary",
            width=200
        )

    # O clique em "Excluir" só vale numa execução; guarda a confirmação na sessão.
    if excluir:
        st.session_state[chave_confirmacao] = True

    # ----------------------------------------------------------
    # Confirmação de exclusão
    # ----------------------------------------------------------

    if st.session_state.get(chave_confirmacao):

        col1, col2 = st.columns(2)

        with col2:

            st.warning(
                "Tem certeza que deseja excluir este registro?"
            )

            with st.container(horizontal=True, horizontal_alignment="right"):

                confirmar_exclusao = st.button(
                    "Sim, excluir",
                    icon=":material/delete:",
                    type="primary",
                    key=f"confirmar_exclusao_{lancamento_id}"
                )

                cancelar_exclusao = st.button(
                    "Cancelar",
                    key=f"cancelar_exclusao_{lancamento_id}"
                )

        if cancelar_exclusao:

            st.session_state.pop(chave_confirmacao, None)

            st.rerun(scope="fragment")

        if confirmar_exclusao:

            st.session_state.pop(chave_confirmacao, None)

            # Remove o registro somente da entrega correspondente.
            resultado = projetos_ispn.update_one(
                {
                    "_id": projeto["_id"],
                    "entregas._id": entrega_object_id
                },
                {
                    "$pull": {
                        "entregas.$.lancamentos_entregas": {
                            "_id": lancamento_object_id
                        }
                    }
                }
            )

            if resultado.modified_count:

                # Remove os lançamentos dos indicadores vinculados ao registro.
                colecao_lancamentos.delete_many(
                    {
                        "id_lanc_entrega": lancamento_object_id
                    }
                )

                # Remove os lançamentos dos indicadores OEO vinculados ao registro.
                colecao_lancamentos_oeo.delete_many(
                    {
                        "id_lanc_entrega": lancamento_object_id
                    }
                )

                st.success(
                    "Registro excluído com sucesso!"
                )

                time.sleep(3)

                st.rerun()

            else:

                st.error(
                    "Não foi possível excluir o registro."
                )

        return

    # ----------------------------------------------------------
    # Atualização do registro
    # ----------------------------------------------------------

    if atualizar:

        # Atualiza somente os campos que realmente foram alterados.
        campos_atualizacao = {}

        ano_novo = str(
            ano_lancamento
        )

        ano_atual_salvo = str(
            lancamento.get(
                "ano",
                ""
            )
        )

        if ano_novo != ano_atual_salvo:

            campos_atualizacao[
                "entregas.$.lancamentos_entregas.$[registro].ano"
            ] = ano_novo

        anotacoes_novas = anotacoes_lancamento

        anotacoes_atuais = lancamento.get(
            "anotacoes",
            ""
        )

        if anotacoes_novas != anotacoes_atuais:

            campos_atualizacao[
                "entregas.$.lancamentos_entregas.$[registro].anotacoes"
            ] = anotacoes_novas

        # Atualiza o registro principal.
        if campos_atualizacao:

            resultado = projetos_ispn.update_one(
                {
                    "_id": projeto["_id"],
                    "entregas._id": entrega_object_id
                },
                {
                    "$set": campos_atualizacao
                },
                array_filters=[
                    {
                        "registro._id": lancamento_object_id
                    }
                ]
            )

        # ------------------------------------------------------
        # Atualiza os indicadores
        # ------------------------------------------------------

        for indicador_id, dados in valores_indicadores.items():

            indicador_object_id = ObjectId(
                indicador_id
            )

            lancamento_indicador = dados[
                "lancamento"
            ]

            tipo_variavel = mapa_tipo_variavel.get(
                indicador_id,
                "int"
            )

            valor = dados["valor"]

            if tipo_variavel == "float":

                valor_novo = float(valor)

            elif tipo_variavel == "str":

                valor_novo = str(valor)

            else:

                valor_novo = int(valor)

            observacoes_novas = dados[
                "observacoes"
            ]

            # Registro de indicador ainda não existente.
            if not lancamento_indicador:

                if valor in ["", None, 0]:

                    continue

                colecao_lancamentos.insert_one(
                    {
                        "id_do_indicador": indicador_object_id,
                        "projeto": projeto["_id"],
                        "data_anotacao": datetime.now(),
                        "valor": valor_novo,
                        "ano": ano_novo,
                        "observacoes": observacoes_novas,
                        "tipo": "ispn",
                        "id_lanc_entrega": lancamento_object_id
                    }
                )

                continue

            # Atualiza somente os campos modificados.
            campos_indicador = {}

            if lancamento_indicador.get(
                "valor"
            ) != valor_novo:

                campos_indicador["valor"] = valor_novo

            if lancamento_indicador.get(
                "observacoes",
                ""
            ) != observacoes_novas:

                campos_indicador[
                    "observacoes"
                ] = observacoes_novas

            if lancamento_indicador.get(
                "ano",
                ""
            ) != ano_novo:

                campos_indicador[
                    "ano"
                ] = ano_novo

            if campos_indicador:

                colecao_lancamentos.update_one(
                    {
                        "_id": lancamento_indicador["_id"]
                    },
                    {
                        "$set": campos_indicador
                    }
                )

        # ------------------------------------------------------
        # Atualiza os indicadores dos objetivos estratégicos
        # ------------------------------------------------------

        salvar_lancamentos_oeo(
            db,
            valores_oeo,
            id_lanc_entrega=lancamento_object_id,
            ano=ano_novo
        )

        st.success(
            "Registro atualizado com sucesso!"
        )

        time.sleep(3)

        st.rerun()




# ##########################################################
# Diálogo para visualização de registro da entrega
# ##########################################################

@st.dialog(
    "Detalhes do registro",
    width="large",
    on_dismiss="rerun"
)
def mostrar_detalhes_registro_entrega(
    lancamento_id,
    entrega_id
):

    # Conexão com as coleções utilizadas no registro.
    db = conectar_mongo_portal_ispn()

    projetos_ispn = db["projetos_ispn"]
    indicadores = db["indicadores"]
    colecao_lancamentos = db["lancamentos_indicadores"]
    colecao_lancamentos_oeo = db[COLECAO_LANCAMENTOS_OEO]

    # ----------------------------------------------------------
    # Converte os identificadores
    # ----------------------------------------------------------

    try:

        lancamento_object_id = ObjectId(
            lancamento_id
        )

        entrega_object_id = ObjectId(
            entrega_id
        )

    except Exception:

        st.error(
            "Identificador do registro ou da entrega inválido."
        )

        return

    # ----------------------------------------------------------
    # Localiza o projeto e a entrega
    # ----------------------------------------------------------

    projeto = projetos_ispn.find_one(
        {
            "entregas._id": entrega_object_id
        }
    )

    if not projeto:

        st.error(
            "Projeto da entrega não encontrado."
        )

        return

    entrega = next(
        (
            item
            for item in projeto.get("entregas", [])
            if item.get("_id") == entrega_object_id
        ),
        None
    )

    if not entrega:

        st.error(
            "Entrega não encontrada."
        )

        return

    # ----------------------------------------------------------
    # Localiza o registro
    # ----------------------------------------------------------

    lancamento = next(
        (
            item
            for item in entrega.get(
                "lancamentos_entregas",
                []
            )
            if item.get("_id") == lancamento_object_id
        ),
        None
    )

    if not lancamento:

        st.error(
            "Registro não encontrado."
        )

        return

    # ----------------------------------------------------------
    # Mapas de indicadores
    # ----------------------------------------------------------

    mapa_indicadores = {
        str(indicador["_id"]): indicador.get(
            "nome_indicador",
            ""
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "nome_indicador": 1
            }
        )
    }

    mapa_tipo_variavel = {
        str(indicador["_id"]): tipo_variavel_indicador(
            indicador
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "tipo_variavel": 1,
                "tipo_dado": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Identificação
    # ----------------------------------------------------------

    st.write(
        f"Entrega: **{entrega.get('nome_da_entrega', '')}**"
    )

    st.write("")

    # ----------------------------------------------------------
    # Dados do registro
    # ----------------------------------------------------------


    ano = lancamento.get(
        "ano",
        "Não informado"
    )

    autor = lancamento.get(
        "autor",
        "Não informado"
    )



    col1, col2 = st.columns([2, 3])


    col1.markdown(
        f"**Ano do registro:** {ano}"
    )

    col2.markdown(
        f"**Registrado por:** {autor}"
    )

    anotacoes = lancamento.get(
        "anotacoes",
        ""
    )

    if anotacoes:

        st.markdown(
            f"**Anotações:**  \n{anotacoes}"
        )

    else:

        st.caption(
            "Sem anotações cadastradas."
        )

    # ----------------------------------------------------------
    # Indicadores
    # ----------------------------------------------------------

    st.divider()

    st.markdown(
        TITULO_SECAO_ISPN
    )

    indicadores_entrega = entrega.get(
        "indicadores_relacionados",
        []
    )

    if not indicadores_entrega:

        st.caption(
            "Nenhum indicador ISPN relacionado a esta entrega."
        )

        st.divider()

    else:

        for indicador in indicadores_entrega:

            indicador_id = str(indicador)

            nome_indicador = mapa_indicadores.get(
                indicador_id,
                "Indicador não encontrado"
            )

            tipo_variavel = mapa_tipo_variavel.get(
                indicador_id,
                "int"
            )

            st.markdown(
                f"**{nome_indicador}**"
            )

            # Localiza o lançamento do indicador.
            lancamento_indicador = (
                colecao_lancamentos.find_one(
                    {
                        "id_lanc_entrega": lancamento_object_id,
                        "id_do_indicador": ObjectId(
                            indicador_id
                        )
                    }
                )
            )

            if not lancamento_indicador:

                st.caption(
                    "Nenhum valor registrado."
                )

                st.divider()

                continue

            valor = lancamento_indicador.get(
                "valor",
                ""
            )

            observacoes = lancamento_indicador.get(
                "observacoes",
                ""
            )

            col1, col2 = st.columns([2, 3])

            with col1:

                st.markdown(
                    f"**Valor**  \n{valor}"
                )

            with col2:

                if observacoes:

                    st.markdown(
                        f"**Observações**  \n{observacoes}"
                    )

                else:

                    st.caption(
                        "Sem observações."
                    )

            st.divider()

    # ----------------------------------------------------------
    # Indicadores dos objetivos estratégicos
    # ----------------------------------------------------------

    grupos_oeo = obter_indicadores_oeo_da_entrega(
        db,
        entrega
    )

    st.markdown(
        TITULO_SECAO_OEO
    )

    if not grupos_oeo:

        st.caption(
            "Esta entrega não está associada a ações dos Objetivos Estratégicos Organizacionais."
        )

    else:

        lancamentos_oeo = {
            str(item["id_do_indicador"]): item
            for item in colecao_lancamentos_oeo.find(
                {
                    "id_lanc_entrega": lancamento_object_id
                }
            )
        }

        for grupo in grupos_oeo:

            st.caption(
                f"Objetivo estratégico: **{grupo['objetivo_nome']}**"
            )

            for indicador in grupo["indicadores"]:

                st.markdown(
                    f"**{indicador.get('nome_indicador', 'Indicador sem nome')}**"
                )

                lancamento_oeo = lancamentos_oeo.get(
                    str(indicador["_id"])
                )

                if not lancamento_oeo:

                    st.caption(
                        "Nenhum valor registrado."
                    )

                    st.divider()

                    continue

                observacoes = lancamento_oeo.get(
                    "observacoes",
                    ""
                )

                col1, col2 = st.columns([2, 3])

                with col1:

                    st.markdown(
                        f"**Valor**  \n{lancamento_oeo.get('valor', '')}"
                    )

                with col2:

                    if observacoes:

                        st.markdown(
                            f"**Observações**  \n{observacoes}"
                        )

                    else:

                        st.caption(
                            "Sem observações."
                        )

                st.divider()



# ##########################################################
# Permissão de exclusão de entregas
# ##########################################################

MSG_ENTREGA_COM_LANCAMENTOS = (
    "Essa entrega não pode ser deletada porque tem lançamentos associados. Delete antes todos os lançamentos."
)


def usuario_coordena_programa_do_projeto(db, projeto):
    """
    Retorna True se o usuário logado é coordenador (coordenador_id)
    de algum dos programas/áreas do projeto.
    """

    usuario_id = st.session_state.get("id_usuario")

    if not usuario_id or not ObjectId.is_valid(str(usuario_id)):
        return False

    programas_projeto = projeto.get("programas", [])

    if not isinstance(programas_projeto, list):
        programas_projeto = []

    programas_ids = [
        ObjectId(str(programa_id))
        for programa_id in programas_projeto
        if ObjectId.is_valid(str(programa_id))
    ]

    if not programas_ids:
        return False

    return db["programas_areas"].count_documents(
        {
            "_id": {"$in": programas_ids},
            "coordenador_id": ObjectId(str(usuario_id))
        },
        limit=1
    ) > 0


# ##########################################################
# Diálogo para edição de uma entrega específica
# ##########################################################


@st.dialog("Editar entrega", width="large", on_dismiss="rerun")
def dialog_editar_entrega(entrega_id):

    # Conexão com as coleções utilizadas no formulário.
    db = conectar_mongo_portal_ispn()

    projetos_ispn = db["projetos_ispn"]
    programas = db["programas_areas"]
    indicadores = db["indicadores"]
    pessoas = db["pessoas"]

    # Converte o identificador recebido pelo Streamlit para ObjectId.
    try:
        entrega_object_id = ObjectId(entrega_id)
    except Exception:
        st.error("Identificador da entrega inválido.")
        return

    # Localiza o projeto que contém a entrega selecionada.
    projeto = projetos_ispn.find_one(
        {
            "entregas._id": entrega_object_id
        }
    )

    if not projeto:
        st.error("Projeto da entrega não encontrado.")
        return

    # Localiza a entrega dentro do projeto encontrado.
    entrega = next(
        (
            item
            for item in projeto.get("entregas", [])
            if item.get("_id") == entrega_object_id
        ),
        None
    )

    if not entrega:
        st.error("Entrega não encontrada.")
        return

    # ----------------------------------------------------------
    # Dados básicos do projeto de origem
    # ----------------------------------------------------------

    projeto_id = projeto["_id"]
    projeto_sigla = projeto.get("sigla", "")

    # ----------------------------------------------------------
    # Mapa de pessoas
    # ----------------------------------------------------------

    pessoas_dict = {
        str(p["_id"]): p.get("nome_completo", "")
        for p in pessoas.find(
            {},
            {
                "_id": 1,
                "nome_completo": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Mapa de projetos
    # ----------------------------------------------------------

    projetos_dict = {
        str(p["_id"]): p.get("sigla", "")
        for p in projetos_ispn.find(
            {},
            {
                "_id": 1,
                "sigla": 1,
                "programas": 1
            }
        )
    }

    # ----------------------------------------------------------
    # Mapa de indicadores
    # ----------------------------------------------------------

    indicadores_dict = {
        str(indicador["_id"]): indicador.get(
            "nome_indicador",
            ""
        )
        for indicador in indicadores.find(
            {},
            {
                "_id": 1,
                "nome_indicador": 1
            }
        )
    }

    indicadores_options = sorted(
        indicadores_dict.keys(),
        key=lambda x: indicadores_dict[x].lower()
    )

    # ----------------------------------------------------------
    # Projetos relacionados
    # ----------------------------------------------------------

    projetos_relacionados_existentes = [
        str(pid)
        for pid in entrega.get(
            "projetos_relacionados",
            []
        )
    ]

    projetos_relacionados_options = sorted(
        [
            projeto_id_str
            for projeto_id_str in projetos_dict.keys()
            if projeto_id_str != str(projeto_id)
        ],
        key=lambda x: projetos_dict[x].lower()
    )

    # ----------------------------------------------------------
    # Programas envolvidos na entrega
    # ----------------------------------------------------------

    programas_ids = set()

    # Programa(s) do projeto de origem.
    programas_projeto = projeto.get("programas", [])

    if not isinstance(programas_projeto, list):
        programas_projeto = []

    for programa_id in programas_projeto:

        programas_ids.add(
            str(programa_id)
        )

    # Programas dos projetos relacionados.
    for projeto_relacionado_id in projetos_relacionados_existentes:

        projeto_relacionado = projetos_ispn.find_one(
            {
                "_id": ObjectId(projeto_relacionado_id)
            },
            {
                "programas": 1
            }
        )

        if not projeto_relacionado:
            continue

        programas_relacionados = projeto_relacionado.get(
            "programas",
            []
        )

        if not isinstance(programas_relacionados, list):
            continue

        for programa_id in programas_relacionados:

            programas_ids.add(
                str(programa_id)
            )

    # ----------------------------------------------------------
    # Ações estratégicas dos programas envolvidos
    # ----------------------------------------------------------

    mapa_acoes_programa = {}
    mapa_programa_acao = {}

    for programa in programas.find():

        programa_id = str(programa["_id"])

        if programa_id not in programas_ids:
            continue

        nome_programa = programa.get(
            "nome_programa_area",
            ""
        )

        for acao in programa.get(
            "acoes_estrategicas",
            []
        ):

            acao_id = str(acao["_id"])

            mapa_acoes_programa[acao_id] = acao.get(
                "acao_estrategica",
                ""
            )

            mapa_programa_acao[acao_id] = nome_programa

    # Ordena primeiro pelo programa e depois pela ação.
    acoes_programa_options = sorted(
        mapa_acoes_programa.keys(),
        key=lambda x: (
            mapa_programa_acao.get(x, "").lower(),
            mapa_acoes_programa.get(x, "").lower()
        )
    )

    # ----------------------------------------------------------
    # Valores atualmente cadastrados
    # ----------------------------------------------------------

    responsaveis_existentes = [
        str(r)
        for r in entrega.get(
            "responsaveis",
            []
        )
    ]

    acoes_existentes = [
        str(a)
        for a in entrega.get(
            "acoes_estrat_programa",
            []
        )
    ]

    indicadores_existentes = [
        str(i)
        for i in entrega.get(
            "indicadores_relacionados",
            []
        )
    ]

    # ----------------------------------------------------------
    # Identificação da entrega
    # ----------------------------------------------------------

    st.caption(
        f"Projeto: **{projeto_sigla}**"
    )

    st.write("")



    # ----------------------------------------------------------
    # Formulário de edição
    # ----------------------------------------------------------

    nome_da_entrega = st.text_input(
        "Nome da entrega *",
        value=entrega.get(
            "nome_da_entrega",
            ""
        )
    )

    col1, col2 = st.columns(2)

    # Data de início atual.
    data_inicio_raw = entrega.get(
        "data_inicio"
    )

    data_inicio = None

    if data_inicio_raw:

        data_inicio_convertida = pd.to_datetime(
            data_inicio_raw,
            format="%d/%m/%Y",
            errors="coerce"
        )

        if not pd.isna(data_inicio_convertida):
            data_inicio = data_inicio_convertida.date()

    data_inicio = col1.date_input(
        "Data de início *",
        value=data_inicio,
        format="DD/MM/YYYY"
    )

    # Data de conclusão atual.
    data_fim_raw = entrega.get(
        "previsao_da_conclusao"
    )

    data_fim = None

    if data_fim_raw:

        data_fim_convertida = pd.to_datetime(
            data_fim_raw,
            format="%d/%m/%Y",
            errors="coerce"
        )

        if not pd.isna(data_fim_convertida):
            data_fim = data_fim_convertida.date()

    data_fim = col2.date_input(
        "Previsão de conclusão *",
        value=data_fim,
        format="DD/MM/YYYY"
    )

    col1, col2 = st.columns(2)

    situacao_atual = entrega.get(
        "situacao",
        "Prevista"
    )

    if situacao_atual not in SITUACOES_ENTREGA:
        situacao_atual = "Prevista"

    situacao = col1.selectbox(
        "Situação",
        options=SITUACOES_ENTREGA,
        index=SITUACOES_ENTREGA.index(
            situacao_atual
        )
    )

    opcoes_progresso = [
        0,
        10,
        20,
        30,
        40,
        50,
        60,
        70,
        80,
        90,
        100
    ]

    progresso_atual = entrega.get(
        "progresso",
        0
    )

    try:
        progresso_atual = int(progresso_atual)
    except (TypeError, ValueError):
        progresso_atual = 0

    if progresso_atual not in opcoes_progresso:
        progresso_atual = 0

    progresso = col2.selectbox(
        "Progresso",
        options=opcoes_progresso,
        index=opcoes_progresso.index(
            progresso_atual
        ),
        format_func=lambda x: f"{x}%"
    )

    col1, col2 = st.columns(2)

    with col1:

        responsaveis = st.multiselect(
            "Responsáveis",
            options=list(
                pessoas_dict.keys()
            ),
            default=[
                r
                for r in responsaveis_existentes
                if r in pessoas_dict
            ],
            format_func=lambda x: pessoas_dict.get(
                x,
                "Pessoa não encontrada"
            ),
            placeholder=""
        )

    with col2:

        projetos_relacionados = st.multiselect(
            "Demais projetos relacionados",
            options=projetos_relacionados_options,
            default=[
                p
                for p in projetos_relacionados_existentes
                if p in projetos_relacionados_options
            ],
            format_func=lambda x: projetos_dict.get(
                x,
                "Projeto não encontrado"
            ),
            placeholder=""
        )

    # ----------------------------------------------------------
    # Ações estratégicas
    # ----------------------------------------------------------

    acoes_estrat_programa = st.multiselect(
        "Contribui com quais ações estratégicas do programa/área?",
        options=acoes_programa_options,
        default=[
            a
            for a in acoes_existentes
            if a in acoes_programa_options
        ],
        format_func=lambda x: (
            f"[{mapa_programa_acao.get(x, '')}] "
            f"{mapa_acoes_programa.get(x, '')}"
        ),
        placeholder=""
    )

    # ----------------------------------------------------------
    # Indicadores
    # ----------------------------------------------------------

    indicadores_relacionados = st.multiselect(
        "Contribui com quais indicadores?",
        options=indicadores_options,
        default=[
            i
            for i in indicadores_existentes
            if i in indicadores_options
        ],
        format_func=lambda x: indicadores_dict.get(
            x,
            "Indicador não encontrado"
        ),
        placeholder=""
    )

    st.write("")

    pode_excluir_entrega = usuario_coordena_programa_do_projeto(
        db,
        projeto
    )

    excluir_entrega = False

    with st.container(horizontal=True, horizontal_alignment="distribute"):

        salvar_edicao = st.button(
            "Salvar alterações",
            icon=":material/save:",
            type="primary",
            width=200
        )

        if pode_excluir_entrega:

            excluir_entrega = st.button(
                "Excluir entrega",
                icon=":material/delete:",
                type="secondary",
                width=200
            )

    # ----------------------------------------------------------
    # Exclusão da entrega (somente coordenadores do programa)
    # ----------------------------------------------------------

    chave_confirmacao = f"confirmar_exclusao_entrega_{entrega_id}"

    if excluir_entrega:

        if entrega.get("lancamentos_entregas"):

            st.session_state.pop(chave_confirmacao, None)

            st.warning(
                MSG_ENTREGA_COM_LANCAMENTOS,
                icon=":material/block:"
            )

        else:

            st.session_state[chave_confirmacao] = True

    if pode_excluir_entrega and st.session_state.get(chave_confirmacao):

        st.warning(
            "Tem certeza que deseja excluir esta entrega? Essa ação não pode ser desfeita."
        )

        with st.container(horizontal=True, horizontal_alignment="right"):

            confirmar_exclusao = st.button(
                "Sim, excluir",
                icon=":material/delete:",
                type="primary",
                key=f"btn_confirmar_exclusao_entrega_{entrega_id}"
            )

            cancelar_exclusao = st.button(
                "Cancelar",
                key=f"btn_cancelar_exclusao_entrega_{entrega_id}"
            )

        if cancelar_exclusao:

            st.session_state.pop(chave_confirmacao, None)

            st.rerun(scope="fragment")

        if confirmar_exclusao:

            st.session_state.pop(chave_confirmacao, None)

            # Confere no banco se surgiram lançamentos desde a abertura do diálogo.
            tem_lancamentos = projetos_ispn.count_documents(
                {
                    "_id": projeto_id,
                    "entregas": {
                        "$elemMatch": {
                            "_id": entrega_object_id,
                            "lancamentos_entregas.0": {"$exists": True}
                        }
                    }
                },
                limit=1
            ) > 0

            if tem_lancamentos:

                st.warning(
                    MSG_ENTREGA_COM_LANCAMENTOS,
                    icon=":material/block:"
                )

                return

            resultado = projetos_ispn.update_one(
                {
                    "_id": projeto_id
                },
                {
                    "$pull": {
                        "entregas": {
                            "_id": entrega_object_id
                        }
                    }
                }
            )

            if resultado.modified_count:

                st.success(
                    "Entrega excluída com sucesso!"
                )

                time.sleep(3)

                st.rerun()

            else:

                st.error(
                    "Não foi possível excluir a entrega."
                )

            return





    # ----------------------------------------------------------
    # Salvamento das alterações
    # ----------------------------------------------------------

    if salvar_edicao:

        if not nome_da_entrega.strip():
            st.warning(
                "Informe o nome da entrega."
            )
            return

        if not data_inicio:
            st.warning(
                "Informe a data de início da entrega."
            )
            return

        if not data_fim:
            st.warning(
                "Informe a previsão de conclusão da entrega."
            )
            return

        if data_fim < data_inicio:
            st.warning(
                "A previsão de conclusão não pode ser anterior à data de início."
            )
            return

        # Mantém o formato de datas utilizado nos documentos existentes.
        data_inicio_salvar = data_inicio.strftime("%d/%m/%Y")
        data_fim_salvar = data_fim.strftime("%d/%m/%Y")

        # Atualiza somente os campos editáveis da entrega.
        campos_atualizacao = {
            "entregas.$.nome_da_entrega": nome_da_entrega.strip(),
            "entregas.$.data_inicio": data_inicio_salvar,
            "entregas.$.previsao_da_conclusao": data_fim_salvar,
            "entregas.$.responsaveis": [
                ObjectId(r)
                for r in responsaveis
            ],
            "entregas.$.situacao": situacao,
            "entregas.$.progresso": int(progresso),
            "entregas.$.projetos_relacionados": [
                ObjectId(p)
                for p in projetos_relacionados
            ],
            "entregas.$.acoes_estrat_programa": [
                ObjectId(a)
                for a in acoes_estrat_programa
            ],
            "entregas.$.indicadores_relacionados": [
                ObjectId(i)
                for i in indicadores_relacionados
            ]
        }

        resultado = projetos_ispn.update_one(
            {
                "_id": projeto_id,
                "entregas._id": entrega_object_id
            },
            {
                "$set": campos_atualizacao
            }
        )

        if resultado.modified_count:

            st.success(
                "Entrega atualizada com sucesso!"
            )

            time.sleep(3)

            st.rerun()

        else:

            st.info(
                "Nenhuma alteração foi realizada."
            )








def atualizar_entrega_no_projeto(
    projeto_origem_id,
    entrega_editada
):
    """
    Atualiza uma entrega específica
    dentro do projeto de origem.
    """

    db = conectar_mongo_portal_ispn()
    projetos_ispn = db["projetos_ispn"]

    projeto = projetos_ispn.find_one(
        {"_id": ObjectId(projeto_origem_id)}
    )

    if not projeto:
        return

    entregas = projeto.get("entregas", [])

    for idx, ent in enumerate(entregas):

        if ent.get("_id") == entrega_editada.get("_id"):

            # Remove campos auxiliares
            entrega_limpa = {
                k: v
                for k, v in entrega_editada.items()
                if not k.startswith("_projeto_origem")
            }

            entregas[idx] = entrega_limpa
            break

    projetos_ispn.update_one(
        {"_id": ObjectId(projeto_origem_id)},
        {"$set": {"entregas": entregas}}
    )





###########################################################################################################
# CONEXÃO COM GOOGLE DRIVE
###########################################################################################################

# Escopo mínimo necessário para Drive
ESCOPO_DRIVE = ["https://www.googleapis.com/auth/drive"]


@st.cache_resource
def obter_servico_drive():
    """
    Retorna o cliente autenticado do Google Drive,
    usando as credenciais armazenadas em st.secrets.

    IMPORTANTE:
    - Não cria conexão automaticamente
    - Só executa quando chamada
    - Cache evita recriar o cliente
    """
    credenciais = Credentials.from_service_account_info(
        st.secrets["gcp_service_account_drive"],
        scopes=ESCOPO_DRIVE
    )
    return build("drive", "v3", credentials=credenciais)




def obter_ou_criar_pasta(servico, nome_pasta, id_pasta_pai):
    """
    Busca uma pasta com o nome especificado dentro da pasta pai no Google Drive.
    Se não existir, cria a pasta.

    Retorna o ID da pasta.
    """

    consulta = (
        f"name='{nome_pasta}' and "
        f"'{id_pasta_pai}' in parents and "
        f"mimeType='application/vnd.google-apps.folder' and trashed=false"
    )

    resultado = servico.files().list(
        q=consulta,
        fields="files(id)",
        includeItemsFromAllDrives=True,
        supportsAllDrives=True
    ).execute()

    arquivos = resultado.get("files", [])

    if arquivos:
        return arquivos[0]["id"]

    pasta = servico.files().create(
        body={
            "name": nome_pasta,
            "parents": [id_pasta_pai],
            "mimeType": "application/vnd.google-apps.folder"
        },
        fields="id",
        supportsAllDrives=True
    ).execute()

    return pasta["id"]






def obter_pasta_rede(servico, id_rede, nome_rede):
    """
    Retorna o ID da pasta da rede no Google Drive.
    Cria se não existir.

    Utiliza session_state para evitar recriação desnecessária.
    """

    # Chave única para cache da pasta da rede na sessão
    chave = f"pasta_rede_{id_rede}"

    # Retorna do cache caso já exista na sessão
    if chave in st.session_state:
        return st.session_state[chave]

    # Nome da pasta padronizado para redes
    nome_pasta = nome_rede

    # Cria ou recupera a pasta dentro da pasta raiz definida no secrets
    pasta_id = obter_ou_criar_pasta(
        servico,
        nome_pasta,
        st.secrets["drive"]["pasta_drive_redes"]
    )

    # Armazena no session_state para evitar chamadas repetidas
    st.session_state[chave] = pasta_id

    return pasta_id





def enviar_arquivo_drive(servico, id_pasta, arquivo):
    """
    Faz upload seguro de um arquivo do Streamlit para o Google Drive.

    - Usa upload resumable (mais estável)
    - Trata erros de rede/SSL
    - NÃO propaga exceção para a UI
    - Retorna None em caso de erro
    """

    try:
        # Garante que o ponteiro do arquivo está no início
        arquivo.seek(0)

        media = MediaIoBaseUpload(
            arquivo,
            mimetype=arquivo.type,
            resumable=True
        )

        arq = servico.files().create(
            body={
                "name": arquivo.name,
                "parents": [id_pasta]
            },
            media_body=media,
            fields="id",
            supportsAllDrives=True
        ).execute()

        return arq["id"]

    except Exception as e:
        st.error("Erro temporário ao enviar arquivo. Tente novamente mais tarde.")

        # Retorna None para a camada de UI decidir o que fazer
        return None






def gerar_link_drive(id_arquivo):
    """
    Gera o link público padrão de visualização do Google Drive.
    """
    return f"https://drive.google.com/file/d/{id_arquivo}/view"
import streamlit as st
import pandas as pd
from datetime import datetime
from bson import ObjectId
from funcoes_auxiliares import (
    conectar_mongo_portal_ispn, 
    mostrar_detalhes_registro_entrega, 
    dialog_editar_entrega, 
    mostrar_detalhes_entrega,
    cadastrar_entrega,
    cadastrar_registro_entrega,
    editar_registro_entrega,
)
import plotly.express as px
from streamlit_scroll_to_top import scroll_to_here
from streamlit_calendar import calendar
from io import BytesIO


###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS E CARREGAMENTO
###########################################################################################################


db = conectar_mongo_portal_ispn()
# estrategia = db["estrategia"]  
programas = db["programas_areas"]
projetos_ispn = db["projetos_ispn"]  
indicadores = db["indicadores"]
estatistica = db["estatistica"] 
colecao_lancamentos = db["lancamentos_indicadores"]




# ==========================================================
# MAPA DE INDICADORES
# ==========================================================
# Carrega o nome e o tipo da variável diretamente da coleção
# de indicadores. O campo "tipo_variavel" define qual widget
# será utilizado no lançamento e também qual tipo Python será
# salvo no MongoDB.
#
# Valores esperados para "tipo_variavel":
#   - "str"   -> texto
#   - "int"   -> número inteiro
#   - "float" -> número decimal
# ==========================================================

df_indicadores = pd.DataFrame(
    list(
        indicadores.find(
            {},
            {
                "nome_indicador": 1,
                "tipo_variavel": 1
            }
        )
    )
)

if not df_indicadores.empty:

    # Converte o ObjectId para string para facilitar o uso
    # como chave nos dicionários e nos componentes Streamlit.
    df_indicadores["_id"] = df_indicadores["_id"].astype(str)

    # Garante que indicadores antigos ou incompletos tenham
    # um tipo padrão. O padrão utilizado será "str", evitando
    # conversões numéricas indevidas.
    df_indicadores["tipo_variavel"] = (
        df_indicadores["tipo_variavel"]
        .fillna("str")
        .astype(str)
        .str.lower()
        .str.strip()
    )

    # Mapa completo:
    # id_indicador -> nome e tipo da variável.
    mapa_indicadores = {
        row["_id"]: {
            "nome": row.get("nome_indicador", "Indicador não encontrado"),
            "tipo_variavel": row.get("tipo_variavel", "str")
        }
        for _, row in df_indicadores.iterrows()
    }

else:
    mapa_indicadores = {}


# Mapa de pessoas
pessoas = {
    p["_id"]: p["nome_completo"]
    for p in db["pessoas"].find({}, {"nome_completo": 1})
}



###########################################################################################################
# CONTADOR DE ACESSOS À PÁGINA
###########################################################################################################


PAGINA_ID = "pagina_entregas"
nome_pagina = "Entregas"
hoje = datetime.now().strftime("%d/%m/%Y")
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


# ##########################################################
# Funções
# ##########################################################



def resolver_responsaveis(lista_ids, pessoas_dict):
    nomes = []
    for rid in lista_ids:
        rid = ObjectId(rid)
        if rid in pessoas_dict:
            nomes.append(pessoas_dict[rid])
    return ", ".join(nomes)


def carregar_entregas():
    """
    Retorna DataFrame com TODAS as entregas,
    já resolvendo responsáveis e programa
    """
    # pessoas = {
    #     p["_id"]: p["nome_completo"]
    #     for p in db["pessoas"].find({}, {"nome_completo": 1})
    # }

    programas_dict = {
        p["_id"]: p.get("nome_programa_area", "")
        for p in programas.find({}, {"nome_programa_area": 1})
    }

    # ==========================================================
    # MAPA DE PROJETOS
    # ==========================================================

    mapa_projetos = {
        str(p["_id"]): p.get("sigla", "")
        for p in projetos_ispn.find({}, {"sigla": 1})
    }

    registros = []

    for projeto in projetos_ispn.find():

        programas_ids = projeto.get("programas", [])

        def mapear_programas(lista_ids):
            """
            Converte lista de ObjectIds em nomes de programas.
            Retorna sempre lista.
            """
            if isinstance(lista_ids, list):
                return [programas_dict.get(i, "") for i in lista_ids if i in programas_dict]
            elif lista_ids:
                return [programas_dict.get(lista_ids, "")]
            return []

        programas_nomes = mapear_programas(programas_ids)
        nome_projeto = projeto.get("sigla") or projeto.get("sigla", "")

        for entrega in projeto.get("entregas", []):

            data_inicio_raw = entrega.get("data_inicio")
            data_fim_raw = entrega.get("previsao_da_conclusao")

            data_inicio = None
            data_fim = None

            try:
                if data_inicio_raw:
                    data_inicio = datetime.strptime(data_inicio_raw, "%d/%m/%Y")
            except:
                pass

            try:
                if data_fim_raw:
                    data_fim = datetime.strptime(data_fim_raw, "%d/%m/%Y")
            except:
                pass

            # ==========================================================
            # PROJETOS RELACIONADOS
            # ==========================================================

            projetos_relacionados_ids = entrega.get(
                "projetos_relacionados",
                []
            )

            projetos_relacionados_nomes = [
                mapa_projetos.get(str(pid), "")
                for pid in projetos_relacionados_ids
                if mapa_projetos.get(str(pid), "")
            ]

            # Junta projeto principal + relacionados
            todos_projetos = [nome_projeto]

            for proj in projetos_relacionados_nomes:
                if proj not in todos_projetos:
                    todos_projetos.append(proj)

            projetos_str = ", ".join(todos_projetos)

            registros.append({
                "projeto_id": projeto["_id"],
                
                "nome_da_entrega": entrega.get("nome_da_entrega"),
                "entrega_id": entrega["_id"],
                
                "projetos": todos_projetos,
                "projetos_str": projetos_str,

                "data_inicio": data_inicio,
                "data_inicio_str": data_inicio.strftime("%d/%m/%Y") if data_inicio else "",

                "previsao_da_conclusao": data_fim,
                "previsao_da_conclusao_str": data_fim.strftime("%d/%m/%Y") if data_fim else "",

                "responsaveis": resolver_responsaveis(
                    entrega.get("responsaveis", []),
                    pessoas
                ),
                "situacao": entrega.get("situacao"),
                "programa": programas_nomes,  # lista
                "programa_str": ", ".join(programas_nomes),  # string para exibição
                "responsaveis_ids": [ObjectId(r) for r in entrega.get("responsaveis", [])],

                "lancamentos_entregas": entrega.get("lancamentos_entregas", []),

                "progresso": entrega.get("progresso"),

                "acoes_resultados_medio_prazo": entrega.get("acoes_resultados_medio_prazo", []),
                "resultados_longo_prazo_relacionados": entrega.get("resultados_longo_prazo_relacionados", []),
                "eixos_relacionados": entrega.get("eixos_relacionados", []),
                "acoes_estrat_programa": entrega.get("acoes_estrat_programa", []),
                "metas_resultados_medio_prazo": entrega.get("metas_resultados_medio_prazo", []),
                "indicadores_relacionados": entrega.get("indicadores_relacionados", []),

            })

        COLUNAS_PADRAO = [
            "projeto_id",
            "nome_da_entrega",
            "entrega_id",
            "projetos",
            "projetos_str",
            "previsao_da_conclusao",
            "previsao_da_conclusao_str",
            "responsaveis",
            "situacao",
            "data_inicio",
            "data_inicio_str",
            "programa",
            "programa_str",
            "responsaveis_ids",
            "lancamentos_entregas",
            "progresso",
            "acoes_resultados_medio_prazo",
            "resultados_longo_prazo_relacionados",
            "eixos_relacionados",
            "acoes_estrat_programa",
            "metas_resultados_medio_prazo",
            "indicadores_relacionados",

        ]

    df = pd.DataFrame(registros)
    
    # Converte colunas para datetime (resolve o erro do .dt)
    df["data_inicio"] = pd.to_datetime(df["data_inicio"], errors="coerce")
    df["previsao_da_conclusao"] = pd.to_datetime(df["previsao_da_conclusao"], errors="coerce")

    # GARANTIA DE ESQUEMA
    for col in COLUNAS_PADRAO:
        if col not in df.columns:
            df[col] = None

    if df.empty:
        return df[COLUNAS_PADRAO]

    return (
        df[COLUNAS_PADRAO]
        .sort_values("previsao_da_conclusao", ascending=True)
        .reset_index(drop=True)
    )


# ==========================================================
# EXPORTAÇÃO DAS ENTREGAS (XLSX) — SOMENTE ADMIN
# ==========================================================


def carregar_mapa_acoes_estrategicas():
    """
    Monta o mapa:
        id da ação (str) -> {"acao": texto, "programa": nome do programa/área}
    a partir de programas_areas.acoes_estrategicas[].
    """
    mapa = {}

    for programa in programas.find(
        {"acoes_estrategicas": {"$exists": True}},
        {"nome_programa_area": 1, "acoes_estrategicas._id": 1, "acoes_estrategicas.acao_estrategica": 1}
    ):
        nome_programa = programa.get("nome_programa_area", "")

        for acao in programa.get("acoes_estrategicas", []):
            if "_id" not in acao:
                continue

            mapa[str(acao["_id"])] = {
                "acao": acao.get("acao_estrategica", ""),
                "programa": nome_programa,
            }

    return mapa


def gerar_xlsx_entregas(df):
    """
    Gera o arquivo xlsx (em memória) com todas as entregas,
    o programa a que pertencem e as ações estratégicas do programa/área associadas.
    """
    mapa_acoes = carregar_mapa_acoes_estrategicas()

    def resolver_acoes(lista_ids):
        if not isinstance(lista_ids, list):
            return ""

        textos = []
        for acao_id in lista_ids:
            info = mapa_acoes.get(str(acao_id))

            if info is None:
                textos.append(f"Ação não encontrada ({acao_id})")
            elif info["programa"]:
                textos.append(f"{info['acao']} [{info['programa']}]")
            else:
                textos.append(info["acao"])

        return "\n".join(textos)

    linhas = []
    for _, entrega in df.iterrows():
        lancamentos = entrega.get("lancamentos_entregas", [])
        progresso = entrega.get("progresso")

        linhas.append({
            "Programa/Área": entrega.get("programa_str", ""),
            "Ações estratégicas do programa/área": resolver_acoes(
                                        entrega.get("acoes_estrat_programa", [])
                                    ),
            "Entrega": entrega.get("nome_da_entrega", ""),
            "Responsáveis": entrega.get("responsaveis", ""),
            "Data de início": entrega.get("data_inicio_str", ""),
            "Previsão de conclusão": entrega.get("previsao_da_conclusao_str", ""),
            "Situação": entrega.get("situacao", ""),
            
            # "Progresso (%)": progresso if pd.notna(progresso) else None,
            # "Nº de registros": len(lancamentos) if isinstance(lancamentos, list) else 0,
        })

    df_export = pd.DataFrame(linhas)

    if not df_export.empty:
        df_export = df_export.sort_values(
            ["Programa/Área", "Entrega"]
        )

    buffer = BytesIO()

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_export.to_excel(writer, index=False, sheet_name="Entregas")

        planilha = writer.sheets["Entregas"]

        from openpyxl.styles import Alignment, Font

        larguras = [40, 50, 20, 30, 15, 15, 15]
        for i, largura in enumerate(larguras, start=1):
            planilha.column_dimensions[
                planilha.cell(row=1, column=i).column_letter
            ].width = largura

        for celula in planilha[1]:
            celula.font = Font(bold=True)

        for linha in planilha.iter_rows(min_row=2):
            for celula in linha:
                celula.alignment = Alignment(wrap_text=True, vertical="top")

        planilha.freeze_panes = "A2"
        planilha.auto_filter.ref = planilha.dimensions

    return buffer.getvalue()


def grafico_cronograma(df, titulo):

    # Cria uma cópia para não alterar o DataFrame original.
    df_cronograma = df.copy()

    # Converte as datas para datetime.
    df_cronograma["data_inicio"] = pd.to_datetime(
        df_cronograma["data_inicio"],
        errors="coerce"
    )

    df_cronograma["previsao_da_conclusao"] = pd.to_datetime(
        df_cronograma["previsao_da_conclusao"],
        errors="coerce"
    )

    # Mantém somente entregas com data de início cadastrada.
    df_cronograma = df_cronograma[
        df_cronograma["data_inicio"].notna()
    ].copy()

    if df_cronograma.empty:

        st.info(
            "Não há entregas com data de início cadastrada."
        )

        return

    eventos = []

    for _, entrega in df_cronograma.iterrows():

        data_previsao = entrega["previsao_da_conclusao"]

        # Não cria evento para entregas sem previsão de conclusão.
        if pd.isna(data_previsao):
            continue

        nome_entrega = entrega.get(
            "nome_da_entrega",
            "Entrega sem nome"
        )

        situacao = entrega.get(
            "situacao",
            "Prevista"
        )

        # Define a cor conforme a situação da entrega.
        if situacao == "Concluída":

            cor = "#ADD8E6"

        elif situacao == "Atrasada":

            cor = "#F4CCCC"

        else:

            cor = "#FFF2CC"

        eventos.append({
            "title": nome_entrega,
            "start": data_previsao.strftime("%Y-%m-%d"),
            "backgroundColor": cor,
            "borderColor": cor,
            "textColor": "#262730",
            "allDay": True
        })

    opcoes = {
        "initialView": "dayGridMonth",
        "headerToolbar": {
            "left": "prev,next today",
            "center": "title",
            "right": "dayGridMonth,timeGridWeek,listMonth"
        },
        "locale": "pt-br",
        "height": 700,
        "editable": False,
        "selectable": False,
        "eventDisplay": "block"
    }

    calendar(
        events=eventos,
        options=opcoes
    )





def verificar_entregas_atrasadas():
    hoje = datetime.now().date()

    projetos = projetos_ispn.find({"entregas": {"$exists": True}})

    for projeto in projetos:
        entregas = projeto.get("entregas", [])
        alterou = False

        for entrega in entregas:
            if entrega.get("situacao") == "Prevista":

                data_str = entrega.get("previsao_da_conclusao")

                if not data_str:
                    continue

                try:
                    data_prevista = datetime.strptime(
                        data_str, "%d/%m/%Y"
                    ).date()
                except ValueError:
                    continue

                if hoje > data_prevista:
                    entrega["situacao"] = "Atrasada"
                    alterou = True

        if alterou:
            projetos_ispn.update_one(
                {"_id": projeto["_id"]},
                {"$set": {"entregas": entregas}}
            )



# ABA DE ENTREGAS


@st.fragment
def render_entregas():

    # --------------------------------------------------
    # Estado da entrega selecionada
    # --------------------------------------------------

    if "entrega_selecionada_id" not in st.session_state:
        st.session_state["entrega_selecionada_id"] = None

    if "scroll_registros" not in st.session_state:
        st.session_state["scroll_registros"] = 0

    if "scroll_pendente" not in st.session_state:
        st.session_state["scroll_pendente"] = False


    # --------------------------------------------------
    # Scroll da tela
    # --------------------------------------------------

    if st.session_state.get("scroll_pendente", False):

        scroll_id = st.session_state["scroll_registros"]

        scroll_to_here(
            0,
            key=f"registros_entrega_{scroll_id}"
        )

        # Consome o evento após executar o scroll.
        st.session_state["scroll_pendente"] = False

    # --------------------------------------------------
    # Dados utilizados pelo fragmento
    # --------------------------------------------------

    df = df_entregas_filtrado

    if df.empty:
        st.info("Nenhuma entrega encontrada.")
        return

    # --------------------------------------------------
    # Inicialização dos estados dos checkboxes
    # --------------------------------------------------

    for _, entrega in df.iterrows():

        entrega_id = str(entrega["entrega_id"])
        chave_checkbox = f"checkbox_entrega_{entrega_id}"

        if chave_checkbox not in st.session_state:
            st.session_state[chave_checkbox] = False

    # --------------------------------------------------
    # Callback de seleção
    # --------------------------------------------------

    def alterar_entrega_selecionada(entrega_id):

        entrega_id = str(entrega_id)
        chave_checkbox = f"checkbox_entrega_{entrega_id}"

        selecionada = st.session_state.get(
            chave_checkbox,
            False
        )

        if selecionada:

            # Registra a entrega atualmente selecionada.
            st.session_state["entrega_selecionada_id"] = entrega_id

            # Gera um novo identificador para cada seleção.
            st.session_state["scroll_registros"] += 1

            # Solicita o scroll somente para esta seleção.
            st.session_state["scroll_pendente"] = True

            # Mantém apenas uma entrega selecionada.
            for _, outra_entrega in df.iterrows():

                outro_id = str(outra_entrega["entrega_id"])

                if outro_id != entrega_id:

                    outra_chave = f"checkbox_entrega_{outro_id}"

                    st.session_state[outra_chave] = False

        else:

            # Remove a seleção quando o checkbox ativo é desmarcado.
            if (
                st.session_state.get("entrega_selecionada_id")
                == entrega_id
            ):
                st.session_state["entrega_selecionada_id"] = None

    # --------------------------------------------------
    # Layout principal
    # --------------------------------------------------

    col_entregas, col_registros = st.columns(
        [1, 1],
        gap="medium"
    )

    # ==================================================
    # COLUNA ESQUERDA — ENTREGAS
    # ==================================================

    with col_entregas:

        quantidade_entregas = len(df_entregas_filtrado)

        if quantidade_entregas == 1:
            titulo_entregas = "Entrega planejada"
        else:
            titulo_entregas = "Entregas planejadas"

        st.markdown(f"#### {titulo_entregas} ({quantidade_entregas})")
        if st.button(
            "Cadastrar nova entrega",
            icon=":material/add:",
            type="primary",
            key="nova_entrega"
        ):
            cadastrar_entrega()





        for _, entrega in df.iterrows():

            entrega_id = str(entrega["entrega_id"])
            chave_checkbox = f"checkbox_entrega_{entrega_id}"

            with st.container(border=True):

                # ------------------------------------------
                # Cabeçalho do card
                # ------------------------------------------

                col1, col2 = st.columns([3, 1])

                with col1:

                    nome_entrega = entrega.get(
                        "nome_da_entrega",
                        "Entrega sem nome"
                    )

                    st.markdown(
                        f"**{nome_entrega}**"
                    )

                with col2:

                    # Menu de ações da entrega.
                    with st.container(
                        horizontal=True,
                        horizontal_alignment="right"
                    ):

                        with st.popover(
                            ":material/more_vert:",
                            width="content"
                        ):

                            # Cadastro de novo registro da entrega.
                            novo_registro = st.button(
                                "Novo registro de entrega",
                                icon=":material/add:",
                                type="tertiary",
                                key=f"novo_registro_entrega_{entrega_id}"
                            )

                            if novo_registro:
                                cadastrar_registro_entrega(entrega_id)



                            # Botão de ver detalhes.
                            ver_detalhes_entrega = st.button(
                                "Ver detalhes",
                                icon=":material/menu:",
                                type="tertiary",
                                key=f"ver_detalhes_entrega_{entrega_id}"
                            )

                            if ver_detalhes_entrega:
                                mostrar_detalhes_entrega(entrega_id)




                            # Edição da entrega utiliza o diálogo
                            # específico de gerenciamento já existente.
                            if not usuario_visitante:

                                editar_entrega = st.button(
                                    "Editar entrega",
                                    icon=":material/edit:",
                                    type="tertiary",
                                    key=f"editar_entrega_{entrega_id}"
                                )

                                if editar_entrega:
                                    dialog_editar_entrega(entrega_id)






                # ------------------------------------------
                # Responsáveis e projetos
                # ------------------------------------------

                with st.container(horizontal=True, horizontal_alignment="distribute"):


                    projetos_str = entrega.get(
                        "projetos_str",
                        ""
                    )

                    if projetos_str:

                        st.markdown(
                            f"**{projetos_str}**"
                        )

                    else:

                        st.markdown(
                            "Projeto não informado"
                        )



                    responsaveis = entrega.get(
                        "responsaveis",
                        ""
                    )

                    if responsaveis:

                        st.markdown(
                            f":material/group: {responsaveis}"
                        )

                    else:

                        st.markdown(
                            ":material/group: Não informado"
                        )





                # ------------------------------------------
                # Informações resumidas
                # ------------------------------------------

                with st.container(
                    horizontal=True,
                    horizontal_alignment="distribute"
                ):

                    situacao = entrega.get(
                        "situacao",
                        "Não informada"
                    )

                    st.markdown(
                        f"**Situação:** {situacao}"
                    )

                    previsao = entrega.get(
                        "previsao_da_conclusao_str",
                        ""
                    )

                    data_previsao = entrega.get(
                        "previsao_da_conclusao"
                    )

                    if previsao:

                        # Identifica entregas não concluídas com prazo vencido.
                        prazo_vencido = (
                            situacao != "Concluída"
                            and pd.notna(data_previsao)
                            and pd.to_datetime(data_previsao).date() < datetime.now().date()
                        )

                        if prazo_vencido:

                            st.markdown(
                                f':material/schedule: '
                                f'<span style="color:red;">{previsao}</span>',
                                unsafe_allow_html=True
                            )

                        else:

                            st.markdown(
                                f":material/schedule: {previsao}"
                            )


                    # previsao = entrega.get(
                    #     "previsao_da_conclusao_str",
                    #     ""
                    # )

                    # if previsao:

                    #     st.markdown(
                    #         f":material/schedule: {previsao}"
                    #     )

                    # ------------------------------------------
                    # Registros
                    # ------------------------------------------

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

                        st.checkbox(
                            f"**Ver {quantidade_lancamentos} {texto_registros} >>**",
                            key=chave_checkbox,
                            on_change=alterar_entrega_selecionada,
                            args=(entrega_id,)
                        )

                # ------------------------------------------
                # Progresso
                # ------------------------------------------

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

    # ==================================================
    # ENTREGA SELECIONADA
    # ==================================================

    entrega_selecionada_id = st.session_state.get(
        "entrega_selecionada_id"
    )

    entrega_selecionada = None

    if entrega_selecionada_id:

        for _, entrega in df.iterrows():

            if str(entrega["entrega_id"]) == str(
                entrega_selecionada_id
            ):

                entrega_selecionada = entrega
                break


    # ==================================================
    # COLUNA DIREITA — REGISTROS
    # ==================================================

    with col_registros:

        st.markdown("#### Registros de Entrega:")
        
        if filtro_anos_registro:
            st.caption(
                f":material/filter_alt: Mostrando somente registros de: "
                f"**{', '.join(sorted(filtro_anos_registro))}**"
            )

        # Nenhuma entrega selecionada
        # exibindo somente as orientações de seleção e botão de novo registro.
        if entrega_selecionada is None:

            st.caption(
                "Clique em :material/select_check_box: **Ver x registros** na coluna da esquerda ou adicione um novo registro."
            )

            novo_registro = st.button(
                "Novo registro de entrega",
                icon=":material/add:",
                type="primary",
                key="novo_registro_sem_entrega_selecionada"
            )

            if novo_registro:

                cadastrar_registro_entrega(
                    entrega_selecionada=False
                )



        else:

            # Identificação da entrega selecionada.
            nome_entrega = entrega_selecionada.get(
                "nome_da_entrega",
                "Entrega sem nome"
            )

            st.markdown(
                f"##### {nome_entrega}"
            )


            # Identificação da entrega e cadastro de novo registro.

            novo_registro = st.button(
                "Novo registro de entrega",
                icon=":material/add:",
                type="primary",
                key=f"novo_registro_entrega_selecionada_{entrega_selecionada['entrega_id']}"
            )

            if novo_registro:

                cadastrar_registro_entrega(
                    str(entrega_selecionada["entrega_id"])
                )

            # Obtém somente os registros pertencentes à entrega selecionada.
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


                for lancamento in lancamentos:

                    with st.container(border=True):

                        # Cabeçalho do registro.
                        with st.container(
                            horizontal=True,
                            horizontal_alignment="distribute"
                        ):

                            with st.container(
                                horizontal=True
                            ):

                                ano = lancamento.get(
                                    "ano",
                                    "Não informado"
                                )

                                autor = lancamento.get(
                                    "autor",
                                    "Não informado"
                                )

                                st.caption(
                                    f"**{ano}** | Registrado por **{autor}**"
                                )

                            # Menu de ações do registro.
                            with st.popover(
                                ":material/more_vert:",
                                width="content"
                            ):

                                # Botão de mostrar detalhes do registro

                                ver_detalhes_registro = st.button(
                                    "Ver detalhes",
                                    icon=":material/list:",
                                    type="tertiary",
                                    key=f"ver_detalhes_registro_{lancamento['_id']}"
                                )

                                if ver_detalhes_registro:
                                    mostrar_detalhes_registro_entrega(
                                        str(lancamento["_id"]),
                                        str(entrega_selecionada["entrega_id"])
                                    )


                                # Botão de editar o registro
                                editar_registro = st.button(
                                    "Editar registro",
                                    icon=":material/edit:",
                                    type="tertiary",
                                    key=f"editar_registro_{lancamento['_id']}"
                                )

                                if editar_registro:

                                    editar_registro_entrega(
                                        str(lancamento["_id"]),
                                        str(entrega_selecionada["entrega_id"])
                                    )

                        # Anotações do registro.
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








# ##########################################################
# INTERFACE
# ##########################################################


st.logo("images/logo_ISPN_horizontal_ass.png", size='large')


st.header("Entregas")


# ==========================================================
# VERIFICAÇÃO DE ENTREGAS ATRASADAS
# ==========================================================

if "verificacao_entregas_data" not in st.session_state:
    st.session_state["verificacao_entregas_data"] = None

if st.session_state["verificacao_entregas_data"] != hoje:

    verificar_entregas_atrasadas()

    st.session_state["verificacao_entregas_data"] = hoje
    st.session_state["verificacao_entregas_rodou"] = True

else:
    st.session_state["verificacao_entregas_rodou"] = False

# Montagem do df_entregas
df_entregas = carregar_entregas()

# Converter as coluans de id para string
df_entregas["responsaveis_ids"] = df_entregas["responsaveis_ids"].apply(lambda x: [str(i) for i in x])


df_entregas_lista = df_entregas.copy()


st.write("")


# ==========================================================
# FILTROS
# ==========================================================



col1, col2, col3 = st.columns(3)


# -------- Projetos --------
projetos_opcoes = sorted({
    projeto
    for lista in df_entregas["projetos"]
    for projeto in (lista if isinstance(lista, list) else [])
    if projeto
})

with col1:
    filtro_projetos = st.multiselect(
        "Projeto",
        options=projetos_opcoes,
        placeholder=""
    )



# -------- Programas --------
programas_opcoes = sorted({
    prog
    for lista in df_entregas["programa"]
    for prog in (lista if isinstance(lista, list) else [])
    if prog
})

with col2:
    filtro_programas = st.multiselect(
        "Programa",
        options=programas_opcoes,
        placeholder=""
    )



# -------- Status --------
status_opcoes = sorted(
    df_entregas["situacao"]
    .dropna()
    .unique()
    .tolist()
)

with col3:
    filtro_status = st.multiselect(
        "Situação da entrega",
        options=status_opcoes,
        placeholder=""
    )




col1, col2, col3, col4 = st.columns(4)

# -------- Responsáveis --------

responsaveis_opcoes = sorted({
    responsavel.strip()
    for responsaveis in df_entregas["responsaveis"]
    for responsavel in (
        responsaveis.split(",")
        if isinstance(responsaveis, str)
        else []
    )
    if responsavel.strip()
})

with col1:

    filtro_responsaveis = st.multiselect(
        "Responsável",
        options=responsaveis_opcoes,
        placeholder=""
    )

# -------- Ano do registro --------

anos_registro_opcoes = sorted(
    {
        str(lancamento.get("ano")).strip()
        for lista in df_entregas["lancamentos_entregas"]
        for lancamento in (lista if isinstance(lista, list) else [])
        if isinstance(lancamento, dict) and lancamento.get("ano")
    },
    reverse=True
)

with col2:

    filtro_anos_registro = st.multiselect(
        "Ano do registro de entrega",
        options=anos_registro_opcoes,
        placeholder=""
    )

# -------- Data de início --------

with col3:

    filtro_data_inicio = st.date_input(
        "Data de início a partir de",
        value=None,
        format="DD/MM/YYYY"
    )

# -------- Previsão de conclusão --------

with col4:

    filtro_data_fim = st.date_input(
        "Previsão de conclusão até",
        value=None,
        format="DD/MM/YYYY"
    )

# ==========================================================
# APLICAÇÃO DOS FILTROS
# ==========================================================

pessoas_id_por_nome = {
    nome: str(pessoa_id)
    for pessoa_id, nome in pessoas.items()
}

df_filtrado = df_entregas.copy()

if filtro_projetos:
    df_filtrado = df_filtrado[
        df_filtrado["projetos"].apply(
            lambda lista: any(
                projeto in filtro_projetos
                for projeto in (lista if isinstance(lista, list) else [])
            )
        )
    ]

if filtro_status:
    df_filtrado = df_filtrado[
        df_filtrado["situacao"].isin(filtro_status)
    ]

if filtro_programas:
    df_filtrado = df_filtrado[
        df_filtrado["programa"].apply(
            lambda lista: any(
                p in filtro_programas
                for p in (lista if isinstance(lista, list) else [])
            )
        )
    ]


if filtro_responsaveis:

    ids_responsaveis_selecionados = {
        pessoa_id
        for pessoa_id, nome in pessoas.items()
        if nome in filtro_responsaveis
    }

    ids_responsaveis_selecionados = {
        str(pessoa_id)
        for pessoa_id in ids_responsaveis_selecionados
    }

    df_filtrado = df_filtrado[
        df_filtrado["responsaveis_ids"].apply(
            lambda lista: any(
                responsavel_id in ids_responsaveis_selecionados
                for responsavel_id in (
                    lista if isinstance(lista, list) else []
                )
            )
        )
    ]


if filtro_data_inicio:
    df_filtrado = df_filtrado[
        df_filtrado["data_inicio"].notna() &
        (df_filtrado["data_inicio"] >= pd.to_datetime(filtro_data_inicio))
    ]

if filtro_data_fim:
    df_filtrado = df_filtrado[
        df_filtrado["previsao_da_conclusao"].notna() &
        (df_filtrado["previsao_da_conclusao"] <= pd.to_datetime(filtro_data_fim))
    ]
    
if filtro_anos_registro:

    anos_selecionados = set(filtro_anos_registro)

    # Cópia para não alterar df_entregas (usado no xlsx) nem gerar SettingWithCopyWarning.
    df_filtrado = df_filtrado.copy()

    # Mantém em cada entrega somente os registros dos anos selecionados.
    df_filtrado["lancamentos_entregas"] = df_filtrado["lancamentos_entregas"].apply(
        lambda lista: [
            lancamento
            for lancamento in (lista if isinstance(lista, list) else [])
            if isinstance(lancamento, dict)
            and str(lancamento.get("ano", "")).strip() in anos_selecionados
        ]
    )

    # Remove as entregas sem registros nesses anos.
    df_filtrado = df_filtrado[
        df_filtrado["lancamentos_entregas"].apply(len) > 0
    ]

# DataFrame usado nas abas
df_entregas_filtrado = df_filtrado.copy()

st.write("")


# Verifica se o usuário é visitante
usuario_visitante = "visitante" in st.session_state.get("tipo_usuario", [])





# Abas

lista_entregas, cronograma_entregas = st.tabs(["Entregas","Cronograma"])




# --------------------------------------------------
# Interface de entregas e registros
# --------------------------------------------------

with lista_entregas:
    
    st.write("")

    # Verifica se o usuário é admin
    usuario_admin = "admin" in st.session_state.get("tipo_usuario", [])
    
    # Botão de download — somente admin
    if usuario_admin:
        
        with st.container(horizontal=True, horizontal_alignment="right"):

            st.download_button(
                "Baixar todas as entregas (xlsx)",
                data=gerar_xlsx_entregas(df_entregas),
                file_name=f"entregas_{datetime.now().strftime("%d-%m-%Y")}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:",
                type="tertiary",
                key="baixar_entregas_xlsx",
            )
            
        st.write("")

    render_entregas()






with cronograma_entregas:

    st.write(
        "**Calendário da data prevista de conclusão das Entregas.**"
    )

    grafico_cronograma(
        df_entregas_filtrado,
        "Cronograma de Entregas"
    )


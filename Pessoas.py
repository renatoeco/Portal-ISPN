import streamlit as st
import pandas as pd 
import plotly.express as px
import datetime
import re
from bson import ObjectId
import time
from funcoes_auxiliares import conectar_mongo_portal_ispn
import smtplib
from email.mime.text import MIMEText
import datetime as dt
from io import BytesIO


# Configura a página do Streamlit para layout mais amplo
st.set_page_config(layout="wide")

# Exibe o logo do ISPN na página
st.logo("images/logo_ISPN_horizontal_ass.png", size='large')

# Cabeçalho da página
st.header("Pessoas")
st.write('')  # Espaço vazio



######################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
######################################################################################################

# Conecta no banco MongoDB usando função auxiliar
db = conectar_mongo_portal_ispn()

# Carrega as coleções
estatistica = db["estatistica"] 
pessoas = db["pessoas"]  
programas_areas = db["programas_areas"]
projetos_ispn = db["projetos_ispn"]


###########################################################################################################
# CONTADOR DE ACESSOS À PÁGINA
###########################################################################################################


PAGINA_ID = "pagina_pessoas"
nome_pagina = "Pessoas"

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


# Carrega todos os documentos das coleções
dados_pessoas = list(pessoas.find())
dados_programas = list(programas_areas.find())
dados_projetos_ispn = list(projetos_ispn.find())

# Mapeia ObjectId -> nome do programa
id_para_nome_programa = {
    p["_id"]: p.get("nome_programa_area", "")
    for p in dados_programas
}

# FUNÇÃO AUXILIAR PARA CALCULAR IDADE
def calcular_idade(data_nascimento_str):
    if not data_nascimento_str:
        return None  # <- NÃO usar ""
    try:
        nasc = datetime.datetime.strptime(data_nascimento_str, "%d/%m/%Y")
        hoje = datetime.date.today()
        idade = hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
        return int(idade)  # garante inteiro
    except Exception:
        return None  # <- mantém padrão consistente

# PESSOAS

pessoas_lista = []

for pessoa in dados_pessoas:
    # ----------------------
    # Programa/Área
    # ----------------------
    ids_programa_area = pessoa.get("programa_area", [])

    # Compatibilidade caso ainda exista dado antigo (ObjectId único)
    if not isinstance(ids_programa_area, list):
        ids_programa_area = [ids_programa_area] if ids_programa_area else []

    nomes_programas = [
        p.get("nome_programa_area", "")
        for p in dados_programas
        if p["_id"] in ids_programa_area
    ]

    nome_programa_area = ", ".join(sorted(nomes_programas)) if nomes_programas else "Não informado"

    # ----------------------
    # Projetos pagadores (contratos em vigência)
    # ----------------------
    nomes_projetos_pagadores = []
    contratos = pessoa.get("contratos", [])

    for contrato in contratos:
        if contrato.get("status_contrato") == "Em vigência":
            for proj_id in contrato.get("projeto_pagador", []):
                nome_proj = next(
                    (p.get("sigla", "") for p in dados_projetos_ispn if p["_id"] == proj_id),
                    "Não informado"
                )
                nomes_projetos_pagadores.append(nome_proj)


    # ----------------------
    # Montar registro da pessoa
    # ----------------------
    pessoas_lista.append({
        "Nome": pessoa.get("nome_completo", ""),
        "Idade": calcular_idade(pessoa.get("data_nascimento", "")),
        "Programa/Área": nome_programa_area,
        "Projeto Pagador": ", ".join(nomes_projetos_pagadores) if nomes_projetos_pagadores else "",
        "Cargo": pessoa.get("cargo", ""),
        "Escolaridade": pessoa.get("escolaridade", ""),
        "E-mail": pessoa.get("e_mail", ""),
        "Telefone": pessoa.get("telefone", ""),
        "Identidade de gênero": pessoa.get("id_genero", ""),
        "Raça": pessoa.get("raca", ""),
        "Status": pessoa.get("status", ""),
        "Tipo Contratação": pessoa.get("tipo_contratacao", ""),
        "Escritório": pessoa.get("escritorio", ""),
        "Data de nascimento": pessoa.get("data_nascimento", ""),
        "Tipo de usuário": pessoa.get("tipo de usuário", "")
    })


# Criar DataFrame de Pessoas
df_pessoas = pd.DataFrame(pessoas_lista)

# Reordenar colunas para que 'Idade' fique logo após 'Nome'
colunas = list(df_pessoas.columns)
colunas.insert(1, colunas.pop(colunas.index('Idade')))
df_pessoas = df_pessoas[colunas]


# PROJETOS
# Filtra só os projetos em que a sigla não está vazia
dados_projetos_ispn = [projeto for projeto in dados_projetos_ispn if projeto["sigla"] != ""]


######################################################################################################
# PÁGINAS DISPONÍVEIS PARA VISITANTES
######################################################################################################

# Lista centralizada das páginas que podem ser liberadas para visitantes
# Os nomes devem corresponder às páginas do sistema
paginas_disponiveis = [
    "Institucional",
    "Estratégia",
    "Entregas",
    "Indicadores",
    "Programas e Áreas",
    "Pessoas",
    "Doadores",
    "Projetos",
    "Fundo Ecos",
    "Redes e Articulações",
    "Monitor de PLs",
    "Viagens",
    "Eventos",
    "Férias e recessos",
    "Manuais",
    "Websites"
]




######################################################################################################
# FUNÇÕES
######################################################################################################

# Obter mês atual em português
meses_pt = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]


# Cargo
opcoes_cargos = [
    "Analista de advocacy", "Analista de comunicação", "Analista de dados", "Analista Administrativo/Financeiro",
    "Analista de Recursos Humanos", "Analista socioambiental", "Analista socioambiental pleno", "Analista socioambiental sênior",
    "Assessora de advocacy", "Assessor de Comunicação", "Assessor de dados", "Auxiliar de Serviços Gerais", "Auxiliar Administrativo/financeiro",
    "Assistente Administrativo/financeiro", "Assistente socioambiental", "Coordenador Administrativo/financeiro de escritório",
    "Coordenador Geral administrativo/financeiro", "Coordenador Executivo", "Coordenador de Área", "Coordenador de Programa", "Estagiário",
    "Motorista", "Secretária(o)/Recepcionista", "Técnico de campo", "Técnico em informática"
]

# Identidades de gênero
opcoes_id_genero = [
    "Mulher cisgênero",
    "Mulher transgênero",
    "Homem cisgênero",
    "Homem transgênero",
    "Travesti",
    "Pessoa não-binária",
    "Prefiro não responder"
]

def normalizar_cpf(cpf):
    """
    Remove qualquer caractere que não seja número.
    Exemplo:
    123.456.789-00 -> 12345678900
    """
    return re.sub(r"\D", "", str(cpf or ""))


def contrato_mais_recente(contratos):
    return max(
        contratos,
        key=lambda c: parse_date(c.get("data_inicio")) or datetime.date.min,
        default=None
    )

def gerar_excel_colaboradores(dados_pessoas, id_para_nome_programa):
    """
    Gera um arquivo XLSX com os dados dos colaboradores.
    """

    registros = []

    for pessoa in dados_pessoas:

        # Ignora visitantes
        if "visitante" in str(pessoa.get("tipo de usuário", "")).lower():
            continue
        
        # Ignora registros que possuem apenas nome_completo e status preenchidos
        campos_ignorados = {
            "_id",
            "nome_completo",
            "status"
        }

        possui_outro_dado = any(
            valor not in [None, "", [], {}]
            for chave, valor in pessoa.items()
            if chave not in campos_ignorados
        )

        if not possui_outro_dado:
            continue

        programas_ids = pessoa.get("programa_area", [])

        # Compatibilidade com registros antigos
        if not isinstance(programas_ids, list):
            programas_ids = [programas_ids] if programas_ids else []

        nomes_programas = [
            id_para_nome_programa.get(pid, "")
            for pid in programas_ids
            if pid in id_para_nome_programa
        ]

        # Contrato mais recente
        contrato_recente = contrato_mais_recente(
            pessoa.get("contratos", [])
        )

        registros.append({
            "nome_completo": pessoa.get("nome_completo", ""),
            "Identidade de gênero": pessoa.get("id_genero", ""),
            "status": pessoa.get("status", ""),
            "cargo": pessoa.get("cargo", ""),
            "escolaridade": pessoa.get("escolaridade", ""),
            "raca": pessoa.get("raca", ""),
            "escritorio": pessoa.get("escritorio", ""),
            "programa_area": ", ".join(sorted(filter(None, nomes_programas))),
            "data_entrada": pessoa.get("data_entrada", ""),
            "data_desligamento": pessoa.get("data_desligamento", ""),
            "data_inicio_contrato_+_recente": (
                contrato_recente.get("data_inicio", "")
                if contrato_recente else ""
            ),
            "data_fim_contrato_+_recente": (
                contrato_recente.get("data_fim", "")
                if contrato_recente else ""
            ),
            "data_inicio_estagio": pessoa.get("data_inicio_estagio", ""),
        })

    df_exportacao = pd.DataFrame(registros)

    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df_exportacao.to_excel(
            writer,
            sheet_name="Colaboradores",
            index=False
        )

    output.seek(0)

    return output.getvalue()


# Função para enviar e-mail de registro da previdência
def enviar_email(destinatario: str, nome: str, valor_contribuicao: float) -> bool:
    """
    Envia um e-mail de notificação de contribuição à previdência.

    Parâmetros:
    - destinatario: e-mail do destinatário
    - nome: nome do beneficiário
    - valor_contribuicao: valor da contribuição (float)

    Retorna:
    - True se enviado com sucesso, False caso ocorra erro
    """

    # Dados de autenticação do secrets.toml
    remetente = st.secrets["senhas"]["endereco_email"]
    senha = st.secrets["senhas"]["senha_email"]

    # Formata o valor da contribuição no padrão brasileiro
    valor_str = format(valor_contribuicao, ",.2f").replace(",", "X").replace(".", ",").replace("X", ".")

    # Assunto do e-mail
    assunto = "Confirmação de Contribuição - Previdência Privada"

    # Corpo HTML do e-mail

    corpo = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Confirmação de Contribuição</title>
    </head>
    <body style="font-size: 16px; font-family: Arial, sans-serif; background-color: #ffffff; padding: 20px; color: #333;">

        <!-- Cabeçalho com Logo -->
        <div style="text-align: center; margin-bottom: 30px;">
            <img src="https://ispn.org.br/site/wp-content/uploads/2021/04/logo_ISPN_2021.png"
                alt="ISPN Logo"
                style="max-width: 150px; margin-bottom: 40px; margin-top: 10px;">
            <h3 style="color: #004d40;">Confirmação de Contribuição à Previdência Privada</h3>
        </div>

        <!-- Conteúdo principal -->
        <br>
        <p>Olá <strong>{nome}</strong>,</p>
        <p>Sua contribuição à previdência privada foi registrada.</p>
        <p>Sua próxima nota fiscal deve ser emitida com o <strong>valor adicional de R$ {valor_str}</strong>.</p>
        <p>Att.</p>
        <p>DP do ISPN</p>

    </body>
    </html>
    """

    # Cria a mensagem MIME
    msg = MIMEText(corpo, "html", "utf-8")
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = destinatario

    # Tenta enviar via SMTP SSL
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remetente, senha)
            server.sendmail(remetente, destinatario, msg.as_string())
        return True
    except Exception as e:
        st.error(f"Erro ao enviar e-mail: {e}")
        return False
    


######################################################################################################
# FUNÇÃO PARA ENVIAR E-MAIL DE CONVITE AO VISITANTE
######################################################################################################

def enviar_email_convite_visitante(destinatario: str, nome: str) -> bool:
    """
    Envia e-mail de convite para acesso ao Sistema Jataí como visitante.
    """

    remetente = st.secrets["senhas"]["endereco_email"]
    senha = st.secrets["senhas"]["senha_email"]

    assunto = "Convite para acesso ao Sistema Jataí - ISPN"

    corpo = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Convite de acesso</title>
    </head>
    <body style="font-size: 16px; font-family: Arial, sans-serif; background-color: #ffffff; padding: 20px; color: #333;">

        <div style="text-align: center; margin-bottom: 30px;">
            <img src="https://ispn.org.br/wp-content/uploads/2024/10/logo_ISPN_horizontal_ass.png"
                alt="ISPN Logo"
                style="max-width: 200px; margin-bottom: 40px; margin-top: 10px;">
        </div>

        <p>Olá <strong>{nome}</strong>.</p>

        <p>Você recebeu um convite para acessar o <strong>Sistema Jataí do ISPN</strong> como visitante.</p>

        <p>Acesse o link abaixo e na tela de login clique em <strong>ESQUECI A SENHA</strong>.</p>

        <p>
            <a href="https://jatai-ispn.streamlit.app" 
               style="color:#0a66c2; font-weight:bold;">
               https://jatai-ispn.streamlit.app
            </a>
        </p>

        <br>

        <p>Att.</p>
        <p>Equipe ISPN</p>

    </body>
    </html>
    """

    msg = MIMEText(corpo, "html", "utf-8")
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = destinatario

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remetente, senha)
            server.sendmail(remetente, destinatario, msg.as_string())
        return True

    except Exception as e:
        st.error(f"Erro ao enviar e-mail: {e}")
        return False



def verificar_contratos_vencidos(pessoa):
    hoje = datetime.date.today()
    contratos_atualizados = False

    for idx, contrato in enumerate(pessoa.get("contratos", [])):
        data_fim = parse_date(contrato.get("data_fim"))
        status_atual = contrato.get("status_contrato", "")

        if data_fim and hoje > data_fim and status_atual != "Encerrado":
            pessoas.update_one(
                {"_id": pessoa["_id"]},
                {"$set": {f"contratos.{idx}.status_contrato": "Encerrado"}}
            )
            contrato["status_contrato"] = "Encerrado"
            contratos_atualizados = True

    return contratos_atualizados


# Define um diálogo (modal) para gerenciar colaboradores
@st.dialog("Gerenciar colaborador", width='large', on_dismiss="rerun")
def gerenciar_pessoas(pessoa_id=None):

    # -------------------------------------------------------------------------
    # Inicializações de session_state
    # -------------------------------------------------------------------------
    if "contratos_verificados_por_pessoa" not in st.session_state:
        st.session_state.contratos_verificados_por_pessoa = {}

    if "pessoa_selecionada_anterior" not in st.session_state:
        st.session_state.pessoa_selecionada_anterior = None

    tipos_usuario_logado = set(st.session_state.get("tipo_usuario", []))

    usuario_e_coordenador = "coordenador(a)" in tipos_usuario_logado

    usuario_pode_editar_contratos = bool(
        tipos_usuario_logado & {"admin", "gestao_pessoas"}
    )

    usuario_pode_ver_previdencia = not usuario_e_coordenador

    usuario_pode_ver_ferias = bool(
        tipos_usuario_logado & {"admin", "gestao_pessoas", "gestao_ferias", "supervisao_ferias"}
    )

    # Mapeia nomes de programa <-> ObjectId
    nome_para_id_programa = {
        p["nome_programa_area"]: p["_id"]
        for p in dados_programas if p.get("nome_programa_area")
    }
    id_para_nome_programa = {
        p["_id"]: p["nome_programa_area"]
        for p in dados_programas if p.get("nome_programa_area")
    }

    # Mapeia codigo de projeto <-> ObjectId
    # nome -> ObjectId
    sigla_para_id_projeto = {
        p.get("sigla"): p["_id"]   # <<< sem str()
        for p in dados_projetos_ispn
        if p.get("sigla") and "_id" in p
    }
  
    lista_programas_areas = sorted(nome_para_id_programa.keys())
    
    # Lista de coordenadores existentes (id, nome, programa)
    coordenadores_possiveis = [
        {
            "id": pessoa["_id"],
            "nome": pessoa.get("nome_completo", ""),
            "programa": pessoa.get("programa_area", "")
        }
        for pessoa in dados_pessoas
        if "coordenador(a)" in pessoa.get("tipo de usuário", "").lower() and pessoa.get("status") == "ativo"
    ]
    
    # Lista com nomes dos colaboradores para seleção
    nomes_existentes = [""] + ["--Adicionar colaborador--"] + sorted([
        p["nome_completo"]
        for p in dados_pessoas
        # if "coordenador" in p  # só inclui quem tem o campo 'coordenador'
    ])

    # -------------------------------------------------------------------------
    # DEFINIÇÃO DA PESSOA (COM OU SEM SELECTBOX)
    # -------------------------------------------------------------------------

    nome_selecionado = None

    # Se veio um ID → NÃO mostra selectbox
    if pessoa_id:

        pessoa = next(
            (p for p in dados_pessoas if str(p["_id"]) == str(pessoa_id)),
            None
        )

        if pessoa:
            nome_selecionado = pessoa.get("nome_completo")

    # Se NÃO veio ID → entra direto no modo "adicionar colaborador"
    else:
        nome_selecionado = "--Adicionar colaborador--"
        pessoa = None

    # -------------------------------------------------------------------------
    # Processamento do colaborador selecionado
    # -------------------------------------------------------------------------
    if nome_selecionado not in ("", "--Adicionar colaborador--"):

        pessoa = next(
            (p for p in dados_pessoas if p["nome_completo"] == nome_selecionado),
            None
        )

        if pessoa:
            pessoa_id = str(pessoa["_id"])

            # Detecta troca de pessoa e força nova verificação
            if nome_selecionado != st.session_state.pessoa_selecionada_anterior:
                st.session_state.pessoa_selecionada_anterior = nome_selecionado
                st.session_state.contratos_verificados_por_pessoa.pop(pessoa_id, None)

                # LIMPA ESTADO DA ABA FÉRIAS
                for chave in ("dia_niver", "mes_niver", "dias_residuais"):
                    st.session_state.pop(chave, None)

            # Verificação única por pessoa
            if not st.session_state.contratos_verificados_por_pessoa.get(pessoa_id, False):

                contratos_atualizados = verificar_contratos_vencidos(pessoa)

                if contratos_atualizados:
                    st.toast(
                        "Contratos vencidos foram atualizados para 'Encerrado'",
                        icon=":material/event_busy:",
                        duration=5
                    )

                st.session_state.contratos_verificados_por_pessoa[pessoa_id] = True

    
        # Cria abas
        abas = [
            ":material/info: Informações gerais",
            ":material/contract: Projetos e Contratos",
        ]

        if usuario_pode_ver_previdencia:
            abas.append(":material/finance_mode: Previdência")

        if usuario_pode_ver_ferias:
            abas.append(":material/beach_access: Férias e Recessos")

        abas.append(":material/notes: Anotações")

        tabs = st.tabs(abas)

        indice = 0

        aba_info = tabs[indice]
        indice += 1

        aba_contratos = tabs[indice]
        indice += 1

        if usuario_pode_ver_previdencia:
            aba_previdencia = tabs[indice]
            indice += 1

        if usuario_pode_ver_ferias:
            aba_ferias = tabs[indice]
            indice += 1

        aba_anotacoes = tabs[indice]
    
        # ABA INFORMAÇÕES GERAIS ################################################################
        with aba_info:

            if pessoa:

                # ===============================
                # Formulário principal
                # ===============================

                # ===============================
                # Tipo de contratação (fora do form)
                # ===============================
                lista_tipo_contracao = ["PJ1", "PJ2", "CLT", "Estágio", ""]
                tipo_contratacao = st.selectbox(
                    "Tipo de contratação:",
                    lista_tipo_contracao,
                    index=lista_tipo_contracao.index(pessoa.get("tipo_contratacao", "")) 
                    if pessoa.get("tipo_contratacao", "") in lista_tipo_contracao else 0,
                    key=f"editar_contratacao_{pessoa_id}",
                    width=300
                )


                with st.form("form_editar_colaborador", border=False):

                    # -----------------------------------------------------------------
                    # Nome completo e status
                    # -----------------------------------------------------------------
                    

                    cols = st.columns([3,2])
                    nome = cols[0].text_input("Nome completo:", value=pessoa.get("nome_completo", ""), key=f"editar_nome_{pessoa_id}")

                    status_opcoes = ["ativo", "inativo"]
                    status = cols[1].selectbox(
                        "Status do(a) colaborador(a):", 
                        status_opcoes, 
                        index=status_opcoes.index(pessoa.get("status", "ativo")), 
                        key=f"editar_status_{pessoa_id}"
                    )

                    # -----------------------------------------------------------------
                    # CPF, RG, telefone e email
                    # -----------------------------------------------------------------


                    cols = st.columns(4)

                    cpf = cols[0].text_input("CPF:", value=pessoa.get("CPF", ""), key=f"editar_cpf_{pessoa_id}")
                    rg = cols[1].text_input("RG e órgão emissor:", value=pessoa.get("RG", ""), key=f"editar_rg_{pessoa_id}")

                    telefone = cols[2].text_input("Telefone:", value=pessoa.get("telefone", ""), key=f"editar_telefone_{pessoa_id}")
                    email = cols[3].text_input("E-mail:", value=pessoa.get("e_mail", ""), key=f"editar_email_{pessoa_id}")


                    # -----------------------------------------------------------------
                    # Identidade de gênero, raça e data de nascimento
                    # -----------------------------------------------------------------

                    cols = st.columns(3)

                    lista_id_generos = [""] + opcoes_id_genero

                    id_genero = cols[0].selectbox(
                        "Identidade de gênero:",
                        lista_id_generos,
                        index=lista_id_generos.index(pessoa.get("id_genero"))
                        if pessoa.get("id_genero") in lista_id_generos else 0,
                        key=f"editar_id_genero_{pessoa_id}"
                    )

                    lista_raca = ["", "Amarelo", "Branco", "Índigena", "Pardo", "Preto"]

                    raca = cols[1].selectbox(
                        "Raça:",
                        lista_raca,
                        index=lista_raca.index(pessoa.get("raca")) if pessoa.get("raca") in lista_raca else 0,
                        key=f"editar_raca_{pessoa_id}"
                    )
                    
                    data_nascimento_str = pessoa.get("data_nascimento", "")
                    if data_nascimento_str:
                        data_nascimento = datetime.datetime.strptime(data_nascimento_str, "%d/%m/%Y")
                    else:
                        data_nascimento = None
                    data_nascimento = cols[2].date_input("Data de nascimento:", format="DD/MM/YYYY", value=data_nascimento, min_value=datetime.date(1920, 1, 1),
                                                         key=f"editar_data_nascimento_{pessoa_id}")

                    # -----------------------------------------------------------------
                    # Escolaridade, escritório, programa
                    # -----------------------------------------------------------------

                    cols = st.columns(3)

                    lista_escolaridade = ["", "Ensino fundamental", "Ensino médio", "Curso técnico", "Graduação", "Pós-graduação", "Mestrado", "Doutorado"]

                    escolaridade = cols[0].selectbox(
                        "Escolaridade:",
                        lista_escolaridade,
                        index=lista_escolaridade.index(pessoa.get("escolaridade")) if pessoa.get("escolaridade") in lista_escolaridade else 0,
                        key=f"editar_escolaridade_{pessoa_id}"
                    )

                    lista_escritorio = ["", "Brasília", "Santa Inês"]

                    escritorio = cols[1].selectbox(
                        "Escritório:",
                        lista_escritorio,
                        index=lista_escritorio.index(pessoa.get("escritorio")) if pessoa.get("escritorio") in lista_escritorio else 0,
                        key=f"editar_escritorio_{pessoa_id}"
                    )


                    # Programa / Área
                    # Pode ser ObjectId único, lista ou vazio (compatibilidade retroativa)
                    programas_atuais_raw = pessoa.get("programa_area", [])

                    if not isinstance(programas_atuais_raw, list):
                        programas_atuais_raw = [programas_atuais_raw] if programas_atuais_raw else []

                    # Converte ObjectId → nomes
                    programas_atuais_nomes = [
                        id_para_nome_programa.get(pid)
                        for pid in programas_atuais_raw
                        if pid in id_para_nome_programa
                    ]

                    # Multiselect
                    programas_selecionados = cols[2].multiselect(
                        "Programa / Área:",
                        options=lista_programas_areas,
                        default=programas_atuais_nomes,
                        key=f"editar_programa_{pessoa_id}"
                    )

                    # Converte nomes → ObjectId
                    programa_area = [
                        nome_para_id_programa[nome]
                        for nome in programas_selecionados
                        if nome in nome_para_id_programa
                    ]

                    # -----------------------------------------------------------------
                    # Cargo e nome do coordenador
                    # -----------------------------------------------------------------

                    cols = st.columns([3, 2])

                    # Garante que a lista tenha um valor vazio como placeholder
                    opcoes_cargos_com_vazio = [""] + opcoes_cargos  

                    valor_cargo = pessoa.get("cargo") or ""  
                    if valor_cargo not in opcoes_cargos_com_vazio:
                        valor_cargo = ""  

                    cargo = cols[0].selectbox(
                        "Cargo:",
                        opcoes_cargos_com_vazio,
                        index=opcoes_cargos_com_vazio.index(valor_cargo),
                        key=f"editar_cargo_{pessoa_id}"
                    )

                    # Coordenador

                    # 1. Lista de nomes (adiciona opção vazia)
                    nomes_coordenadores = [""] + [c["nome"] for c in coordenadores_possiveis]

                    # 2. Tenta encontrar coordenador atual
                    coordenador_atual_id = pessoa.get("coordenador")
                    coordenador_encontrado = next(
                        (c for c in coordenadores_possiveis if str(c["id"]) == str(coordenador_atual_id)),
                        None
                    )

                    # 3. Define valor default (se não achar, fica vazio)
                    nome_coordenador_default = coordenador_encontrado["nome"] if coordenador_encontrado else ""

                    # 4. Selectbox
                    coordenador_nome = cols[1].selectbox(
                        "Nome do(a) coordenador(a):",
                        nomes_coordenadores,
                        index=nomes_coordenadores.index(nome_coordenador_default)
                        if nome_coordenador_default in nomes_coordenadores else 0,
                        key=f"editar_nome_coordenador_{pessoa_id}"
                    )


                    # 5. Pega o ID do coordenador selecionado (se não for vazio)
                    coordenador_id = None
                    if coordenador_nome:
                        coordenador_id = next(
                            c["id"] for c in coordenadores_possiveis if c["nome"] == coordenador_nome
                        )   

                    cols = st.columns(3)

                    # Data de início de estágio
                    data_inicio_estagio_str = pessoa.get("data_inicio_estagio", "")
                    if data_inicio_estagio_str:
                        data_inicio_estagio = datetime.datetime.strptime(
                            data_inicio_estagio_str,
                            "%d/%m/%Y"
                        )
                    else:
                        data_inicio_estagio = None

                    data_inicio_estagio = cols[0].date_input(
                        "Data de início do estágio:",
                        format="DD/MM/YYYY",
                        value=data_inicio_estagio,
                        min_value=datetime.date(1920, 1, 1),
                        key=f"editar_data_inicio_estagio_{pessoa_id}"
                    )

                    # Data de entrada
                    data_entrada_str = pessoa.get("data_entrada", "")
                    if data_entrada_str:
                        data_entrada = datetime.datetime.strptime(
                            data_entrada_str,
                            "%d/%m/%Y"
                        )
                    else:
                        data_entrada = None

                    data_entrada = cols[1].date_input(
                        "Data de entrada:",
                        format="DD/MM/YYYY",
                        value=data_entrada,
                        min_value=datetime.date(1920, 1, 1),
                        key=f"editar_data_entrada_{pessoa_id}"
                    )

                    # Data de desligamento
                    data_desligamento_str = pessoa.get("data_desligamento", "")
                    if data_desligamento_str:
                        data_desligamento = datetime.datetime.strptime(
                            data_desligamento_str,
                            "%d/%m/%Y"
                        )
                    else:
                        data_desligamento = None

                    data_desligamento = cols[2].date_input(
                        "Data de desligamento:",
                        format="DD/MM/YYYY",
                        value=data_desligamento,
                        min_value=datetime.date(1920, 1, 1),
                        key=f"editar_data_desligamento_{pessoa_id}"
                    )

                    # ===============================
                    # CAMPOS ADICIONAIS SE FOR PJ
                    # ===============================
                    cnpj, nome_empresa = None, None
                    if tipo_contratacao in ["PJ1", "PJ2"]:
                        col1, col2 = st.columns([3, 2])
                        nome_empresa = col1.text_input("Nome da empresa:", value=pessoa.get("nome_empresa", ""), key=f"editar_nome_empresa_{pessoa_id}")
                        cnpj = col2.text_input("CNPJ:", value=pessoa.get("cnpj", ""), placeholder="00.000.000/0000-00", key=f"editar_cnpj_{pessoa_id}")
                    
                    st.markdown("---")

                    opcoes_conta = ["", "Conta Corrente", "Conta Poupança", "Conta Salário"]

                    # Dados bancários

                    st.markdown("#### **Dados bancários**")
                    st.write("")

                    if tipo_contratacao in ["PJ1", "PJ2"]:

                        st.markdown("##### **Conta Pessoa Jurídica (PJ)**")

                        col1, col2 = st.columns(2)
                        banco_pj_nome = col1.text_input("Banco PJ:", value=pessoa.get("banco_pj", {}).get("nome_banco", ""))
                        banco_pj_agencia = col2.text_input("Agência PJ:", value=pessoa.get("banco_pj", {}).get("agencia", ""))

                        col1, col2 = st.columns(2)
                        banco_pj_conta = col1.text_input("Conta PJ:", value=pessoa.get("banco_pj", {}).get("conta", ""))
                        banco_pj_tipo = col2.selectbox(
                            "Tipo conta PJ:",
                            opcoes_conta,
                            index=opcoes_conta.index(pessoa.get("banco_pj", {}).get("tipo_conta", "")) 
                            if pessoa.get("banco_pj", {}).get("tipo_conta", "") in opcoes_conta else 0
                        )

                        st.write("")
                        st.write("")

                        st.markdown("##### **Conta Pessoa Física (PF)**")

                        col1, col2 = st.columns(2)
                        banco_pf_nome = col1.text_input("Banco PF:", value=pessoa.get("banco_pf", {}).get("nome_banco", ""))
                        banco_pf_agencia = col2.text_input("Agência PF:", value=pessoa.get("banco_pf", {}).get("agencia", ""))

                        col1, col2 = st.columns(2)
                        banco_pf_conta = col1.text_input("Conta PF:", value=pessoa.get("banco_pf", {}).get("conta", ""))
                        banco_pf_tipo = col2.selectbox(
                            "Tipo conta PF:",
                            opcoes_conta,
                            index=opcoes_conta.index(pessoa.get("banco_pf", {}).get("tipo_conta", "")) 
                            if pessoa.get("banco_pf", {}).get("tipo_conta", "") in opcoes_conta else 0
                        )

                    else:
                        # comportamento atual (CLT, estágio etc)
                        col1, col2 = st.columns(2)
                        nome_banco = col1.text_input("Nome do banco:", value=pessoa.get("banco", {}).get("nome_banco", ""))
                        agencia = col2.text_input("Agência:", value=pessoa.get("banco", {}).get("agencia", ""))

                        col1, col2 = st.columns(2)
                        conta = col1.text_input("Conta:", value=pessoa.get("banco", {}).get("conta", ""))
                        tipo_conta = col2.selectbox(
                            "Tipo de conta:",
                            opcoes_conta,
                            index=opcoes_conta.index(pessoa.get("banco", {}).get("tipo_conta", "")) 
                            if pessoa.get("banco", {}).get("tipo_conta", "") in opcoes_conta else 0
                        )
                    
                    st.divider()

                    # Permissões
                    st.write('**Permissões**')

                    # Roteamento de tipo de usuário especial
                    # Só o admin pode atribuir permissão para outro admin
                    if set(st.session_state.tipo_usuario) & {"admin"}:

                        # Opções possíveis para o campo "tipo de usuário"
                        opcoes_tipo_usuario = [
                            "coordenador(a)", "admin", "gestao_pessoas", "gestao_projetos", "gestao_ferias", "supervisao_ferias", 
                            "gestao_pls", "gestao_doadores", "gestao_fundo_ecos", "gestao_viagens", "gestao_eventos"
                        ]

                    else: # Se não for admin, não aparece a permissão admin disponível
                        # Opções possíveis para o campo "tipo de usuário"
                        opcoes_tipo_usuario = [
                            "coordenador(a)", "gestao_pessoas", "gestao_projetos", "gestao_ferias", "supervisao_ferias", 
                            "gestao_pls", "gestao_doadores", "gestao_fundo_ecos", "gestao_viagens", "gestao_eventos"
                        ]


                    # Recupera o campo "tipo de usuário" do banco (pode ser string ou lista)
                    tipo_usuario_raw = pessoa.get("tipo de usuário", "")

                    # Converte string separada por vírgulas para lista, ou mantém lista se já for
                    if isinstance(tipo_usuario_raw, str):
                        tipo_usuario_list = [item.strip() for item in tipo_usuario_raw.split(",")]
                    elif isinstance(tipo_usuario_raw, list):
                        tipo_usuario_list = [item.strip() for item in tipo_usuario_raw]
                    else:
                        tipo_usuario_list = []

                    # Filtra para garantir que só valores válidos estejam selecionados
                    tipo_usuario_default = [t for t in tipo_usuario_list if t in opcoes_tipo_usuario]

                    # Multiselect para tipo de usuário com valores padrão preenchidos
                    tipo_usuario = st.multiselect(
                        "Tipo de usuário:",
                        options=opcoes_tipo_usuario,
                        default=tipo_usuario_default,
                        key=f"editar_tipo_usuario_{pessoa_id}"
                    )


                    with st.expander("Ver tipos de permissões"):

                        col1, col2 = st.columns([1, 1])


                        # admin
                        col1, col2 = st.columns([1, 2])
                        col1.write("**admin**")
                        col2.write("Tem todas as permissões.")

                        # gestao_pessoas
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_pessoas**")
                        col2.write("Faz a gestão de pessoas.")

                        # gestao_projetos
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_projetos**")
                        col2.write("Faz a gestão dos Projetos Institucionais.")

                        # gestao_ferias
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_ferias**")
                        col2.write("Faz o registro de férias.")

                        # supervisao_ferias
                        col1, col2 = st.columns([1, 2])
                        col1.write("**supervisao_ferias**")
                        col2.write("Visualiza detalhes das férias de todos(as).")

                        # gestao_noticias
                        # col1, col2 = st.columns([1, 2])
                        # col1.write("**gestao_noticias**")
                        # col2.write("Faz triagem de notícias.")

                        # gestao_pls
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_pls**")
                        col2.write("Faz a gestão dos Projetos de Lei monitorados.")

                        # gestao_doadores
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_doadores**")
                        col2.write("Faz a gestão de doadores.")

                        # gestao_fundo_ecos
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_fundo_ecos**")
                        col2.write("Faz a gestão dos projetos e editais do Fundo Ecos.")

                        # gestao_viagens
                        col1, col2 = st.columns([1, 2])
                        col1.write("**gestao_viagens**")
                        col2.write("Pode ver os dados de todas as viagens.")

                    st.write('')

                    # -------------------------------
                    # Botão salvar
                    # -------------------------------
                    if st.form_submit_button(
                        "Salvar alterações",
                        type="secondary",
                        icon=":material/save:"
                    ):
                        
                        status_antigo = pessoa.get("status")

                        dados_update = {
                            "nome_completo": nome,
                            "CPF": cpf,
                            "RG": rg,
                            "data_nascimento": data_nascimento.strftime("%d/%m/%Y") if data_nascimento else None,
                            "telefone": telefone,
                            "e_mail": email,
                            "id_genero": id_genero,
                            "raca": raca,
                            "escolaridade": escolaridade,
                            "programa_area": programa_area,
                            "coordenador": coordenador_id,
                            "cargo": cargo,
                            "tipo_contratacao": tipo_contratacao,
                            "escritorio": escritorio,
                            "tipo de usuário": ", ".join(tipo_usuario) if tipo_usuario else "",
                            "status": status,
                            "data_entrada": data_entrada.strftime("%d/%m/%Y") if data_entrada else None,
                            "data_desligamento": data_desligamento.strftime("%d/%m/%Y") if data_desligamento else None,
                            "data_inicio_estagio": data_inicio_estagio.strftime("%d/%m/%Y") if data_inicio_estagio else None
                        }

                        if tipo_contratacao in ["PJ1", "PJ2"]:

                            dados_update["cnpj"] = cnpj
                            dados_update["nome_empresa"] = nome_empresa

                            dados_update["banco_pj"] = {
                                "nome_banco": banco_pj_nome,
                                "agencia": banco_pj_agencia,
                                "conta": banco_pj_conta,
                                "tipo_conta": banco_pj_tipo
                            }

                            dados_update["banco_pf"] = {
                                "nome_banco": banco_pf_nome,
                                "agencia": banco_pf_agencia,
                                "conta": banco_pf_conta,
                                "tipo_conta": banco_pf_tipo
                            }

                            # remove banco antigo
                            dados_update["banco"] = None

                            pessoas.update_one(
                                {"_id": pessoa["_id"]},
                                {"$set": dados_update}
                            )

                            # -------------------------------
                            # NOTIFICAÇÃO: STATUS INATIVO
                            # -------------------------------

                            if status_antigo == "ativo" and status == "inativo":

                                destinatarios = emails_gestao_pessoas(dados_pessoas)

                                assunto = "Jataí - Colaborador inativado"

                                corpo = f"""
                                <p>O status de um colaborador foi alterado para <strong>inativo</strong>.</p>

                                <ul>
                                    <li><strong>Nome:</strong> {nome}</li>
                                    <li><strong>E-mail:</strong> {email}</li>
                                    <li><strong>Cargo:</strong> {cargo}</li>
                                </ul>

                                <p>Att.<br>Sistema Jataí</p>
                                """

                                enviar_email_notificacao(destinatarios, assunto, corpo)

                        else:

                            dados_update["banco"] = {
                                "nome_banco": nome_banco,
                                "agencia": agencia,
                                "conta": conta,
                                "tipo_conta": tipo_conta
                            }

                            pessoas.update_one(
                                {"_id": pessoa["_id"]},
                                {
                                    "$set": dados_update,
                                    "$unset": {"cnpj": "", "nome_empresa": "", "banco_pj": "", "banco_pf": ""}
                                }
                            )

                            # -------------------------------
                            # NOTIFICAÇÃO: STATUS INATIVO
                            # -------------------------------

                            if status_antigo == "ativo" and status == "inativo":

                                destinatarios = emails_gestao_pessoas(dados_pessoas)

                                assunto = "Colaborador inativado"

                                corpo = f"""
                                <p>O status de um colaborador foi alterado para <strong>inativo</strong>.</p>

                                <ul>
                                    <li><strong>Nome:</strong> {nome}</li>
                                    <li><strong>E-mail:</strong> {email}</li>
                                    <li><strong>Cargo:</strong> {cargo}</li>
                                </ul>

                                <p>Att.<br>Sistema Jataí</p>
                                """

                                enviar_email_notificacao(destinatarios, assunto, corpo)

                        st.success("Informações atualizadas com sucesso!", icon=":material/check_circle:")
                        time.sleep(2)
                        st.rerun(scope="fragment")


        # ABA CONTRATOS ###############################################################################
        
        with aba_contratos:

            # PREPARAÇÃO DE VARIÁVEIS ------------------------------------------------------
            # Lista de projetos
            lista_projetos = sorted([
                p["sigla"] for p in dados_projetos_ispn if p.get("sigla", "")
            ])

            # Lista de contratos da pessoa selecionada
            if pessoa:
                contratos = pessoa.get("contratos", [])
            else:
                contratos = []


            # Lista de meses em português
            meses_pt = [
                "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
                "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
            ]

            # Opções de status
            status_opcoes = [
                "Em vigência", "Encerrado", "Cancelado", "Fonte de recurso temporária"
            ]
            
            # ---------------- RECURSO GARANTIDO ATÉ ----------------

            data_recurso_db = pessoa.get("recurso_garantido_ate") if pessoa else None

            data_recurso_dt = None
            if isinstance(data_recurso_db, str) and data_recurso_db:
                try:
                    data_recurso_dt = datetime.datetime.strptime(
                        data_recurso_db, "%d/%m/%Y"
                    ).date()
                except:
                    data_recurso_dt = None
                    
            with st.container(border=False, horizontal=False):

                nova_data_recurso = st.date_input(
                    "Recurso garantido até:",
                    value=data_recurso_dt,   # None → campo vazio
                    format="DD/MM/YYYY",
                    key=f"recurso_garantido_{pessoa_id}",
                    width=250,
                )

                if usuario_pode_editar_contratos:

                    if st.button(
                        "Salvar",
                        icon=":material/save:",
                        key=f"salvar_recurso_{pessoa_id}",
                    ):
                        pessoas.update_one(
                            {"_id": pessoa["_id"]},
                            {
                                "$set": {
                                    "recurso_garantido_ate": (
                                        nova_data_recurso.strftime("%d/%m/%Y")
                                        if nova_data_recurso
                                        else None
                                    )
                                }
                            }
                        )
                        st.success("Data atualizada!", width=250, icon=":material/check:")
                        time.sleep(2)
                        st.rerun(scope="fragment")
                    
            st.write("")
            st.write("")

            # Expander de adicionar contrato -------------------------------------------------------

            if usuario_pode_editar_contratos:
                with st.expander("Adicionar contrato", expanded=False, icon=":material/add_circle:"):
                
                
                    # Projeto pagador
                    cols = st.columns([3, 1])

                    projetos_pagadores_nomes_edit = cols[0].multiselect(
                        "Contratado(a) pelo(s) projeto(s):",
                        lista_projetos
                    )
                    projetos_pagadores_edit = [
                        sigla_para_id_projeto.get(sigla)
                        for sigla in projetos_pagadores_nomes_edit
                        if sigla and sigla_para_id_projeto.get(sigla)
                    ]


                    # Status do contrato
                    status_contrato = cols[1].selectbox("Status do contrato:", status_opcoes)



                    cols = st.columns(2)
                    inicio_contrato = cols[0].date_input("Data de início do contrato:", format="DD/MM/YYYY", value="today", min_value=datetime.date(1995, 1, 1))
                    fim_contrato = cols[1].date_input("Data de fim do contrato:", format="DD/MM/YYYY", value=None, min_value=datetime.date(1995, 1, 1))

                    anotacoes_contrato = st.text_area("Anotações sobre o contrato:")

                    # lista_status_contrato = ["Em vigência", "Encerrado", "Cancelado", "Fonte de recurso temporária", ""]

                    if st.button("Adicionar contrato", icon=":material/note_add:"):
                        novo_contrato = {
                            "data_inicio": inicio_contrato.strftime("%d/%m/%Y") if inicio_contrato else "",
                            "data_fim": fim_contrato.strftime("%d/%m/%Y") if fim_contrato else "",
                            "status_contrato": status_contrato,
                            "projeto_pagador": projetos_pagadores_edit,
                            "anotacoes_contrato": anotacoes_contrato        
                        }

                        contratos.append(novo_contrato)

                        # Atualiza no MongoDB
                        pessoas.update_one(
                            {"_id": ObjectId(pessoa["_id"])},
                            {"$set": {"contratos": contratos}}
                        )

                        st.success("Novo contrato adicionado com sucesso!")
                        time.sleep(2)
                        st.rerun(scope="fragment")

            # CONTRATOS ------------------------------------------------------------

            st.write('')
            st.write('**Contratos:**')

            # Ordena contratos do mais recente para o mais antigo
            contratos_ordenados = []

            for idx, contrato in enumerate(contratos):

                data_inicio_str = contrato.get("data_inicio", "")
                data_inicio_dt = datetime.datetime.min

                if data_inicio_str:
                    try:
                        data_inicio_dt = datetime.datetime.strptime(
                            data_inicio_str,
                            "%d/%m/%Y"
                        )
                    except:
                        pass

                contratos_ordenados.append(
                    (idx, data_inicio_dt, contrato)
                )

            contratos_ordenados.sort(
                key=lambda x: x[1],
                reverse=True
            )
            # CARD DE CADA CONTRATO ------------------------------------------------------------
            for i, _, contrato in contratos_ordenados:
                contrato_key = f"contrato_{pessoa['_id']}_{i}"
                toggle_key = f"toggle_edicao_contrato_{contrato_key}"

                with st.container(border=True):
                    projetos_ids = contrato.get("projeto_pagador", [])

                    # Toggle para modo edição
                    if usuario_pode_editar_contratos:
                        modo_edicao = st.toggle("Editar", key=toggle_key, value=False)
                    else:
                        modo_edicao = False

                    col1, col2 = st.columns([1, 2])

                    # ---------------- COLUNA 1 ----------------
                    with col1:
                        if modo_edicao:
                            contrato["status_contrato"] = st.selectbox(
                                "Status",
                                options=status_opcoes,
                                index=status_opcoes.index(contrato.get("status_contrato", "Em vigência"))
                                if contrato.get("status_contrato") in status_opcoes else 0,
                                key=f"status_{contrato_key}"
                            )

                            # Data início
                            data_inicio_valor = contrato.get("data_inicio")
                            data_inicio_dt = None

                            if isinstance(data_inicio_valor, str) and data_inicio_valor:
                                try:
                                    data_inicio_dt = datetime.datetime.strptime(
                                        data_inicio_valor,
                                        "%d/%m/%Y"
                                    ).date()
                                except:
                                    data_inicio_dt = None

                            nova_data_inicio = st.date_input(
                                "Data de início",
                                value=data_inicio_dt,   # None = campo vazio
                                format="DD/MM/YYYY",
                                key=f"inicio_{contrato_key}",
                                min_value=datetime.date(1995, 1, 1)
                            )

                            contrato["data_inicio"] = (
                                nova_data_inicio.strftime("%d/%m/%Y")
                                if nova_data_inicio
                                else ""
                            )

                            # Data fim
                            data_fim_valor = contrato.get("data_fim")
                            data_fim_dt = None

                            if isinstance(data_fim_valor, str) and data_fim_valor:
                                try:
                                    data_fim_dt = datetime.datetime.strptime(
                                        data_fim_valor,
                                        "%d/%m/%Y"
                                    ).date()
                                except:
                                    data_fim_dt = None

                            nova_data_fim = st.date_input(
                                "Data de fim",
                                value=data_fim_dt,   # None = campo vazio
                                format="DD/MM/YYYY",
                                key=f"fim_{contrato_key}",
                                min_value=datetime.date(1995, 1, 1)
                            )

                            contrato["data_fim"] = (
                                nova_data_fim.strftime("%d/%m/%Y")
                                if nova_data_fim
                                else ""
                            )


                        else:
                            st.write("**Status:**", contrato.get("status_contrato", ""))
                            st.write("**Data de início:**", contrato.get("data_inicio", ""))
                            st.write("**Data de fim:**", contrato.get("data_fim", ""))

                    # ---------------- COLUNA 2 ----------------
                    with col2:
                        st.write('**Projeto(s) pagador(es):**')

                        if modo_edicao:
                            siglas_selecionadas = [
                                p["sigla"] for p in dados_projetos_ispn
                                if p["_id"] in projetos_ids and p.get("sigla")
                            ]

                            siglas_escolhidas = st.multiselect(
                                "Selecione os projetos pagadores",
                                options=lista_projetos,
                                default=siglas_selecionadas,
                                key=f"multiselect_{contrato_key}"
                            )

                            contrato["projeto_pagador"] = [
                                p["_id"] for p in dados_projetos_ispn if p.get("sigla") in siglas_escolhidas
                            ]

                            contrato["anotacoes_contrato"] = st.text_area(
                                "Anotações sobre o contrato",
                                value=contrato.get("anotacoes_contrato", ""),
                                key=f"anotacoes_{contrato_key}"
                            )

                        else:
                            if not projetos_ids:
                                st.write("O projeto pagador não foi informado")
                            else:
                                for projeto_id in projetos_ids:
                                    projeto = next(
                                        (p for p in dados_projetos_ispn if p["_id"] == projeto_id),
                                        None
                                    )
                                    if projeto:
                                        st.write(f"{projeto.get('sigla', '')} - {projeto.get('nome_do_projeto', '')}")
                                    else:
                                        st.write(f"Projeto não encontrado para o ID: {projeto_id}")

                            if contrato.get("anotacoes_contrato"):
                                st.write("**Anotações:**")
                                st.write(contrato["anotacoes_contrato"])

                    # ---------------- BOTÃO DE SALVAR ----------------
                    if modo_edicao:
                        if st.button("Salvar alterações", key=f"salvar_{contrato_key}", icon=":material/save:"):
                            try:
                                pessoas.update_one(
                                    {"_id": pessoa["_id"]},
                                    {
                                        "$set": {
                                            f"contratos.{i}": contrato  # substitui só o contrato i
                                        }
                                    }
                                )
                                st.success("Contrato atualizado com sucesso!")
                                time.sleep(2)
                                st.rerun(scope="fragment")
                            except Exception as e:
                                st.error(f"Erro ao salvar no banco: {e}")

        # ABA PREVIDÊNCIA ############################################################################### 
        if usuario_pode_ver_previdencia:
            with aba_previdencia:

                # Obtém a lista de contribuições do banco, ou cria lista vazia se não existir
                previdencia = pessoa.get("previdencia", []) if pessoa else []

                # Expander para adicionar nova contribuição -----------------------------------------------------------
                with st.expander("Adicionar nova contribuição", expanded=True, icon=":material/add_circle:"):

                    # Usa colunas para organizar campos lado a lado
                    cols = st.columns(2)

                    # Campo para escolher data da contribuição, valor padrão é hoje
                    nova_data = cols[0].date_input(
                        "Data da contribuição",
                        value=datetime.date.today(),
                        format="DD/MM/YYYY",
                        key="data_nova_contribuicao"
                    )

                    # Campo para valor da contribuição com duas casas decimais, mínimo 0.0
                    valor_contribuicao = cols[1].number_input(
                        "Valor subsidiado pelo ISPN",
                        min_value=0.0,
                        format="%.2f",
                        key="valor_nova_contribuicao"
                    )

                    # Inicializa flag de controle se não existir
                    if "contribuicao_adicionada" not in st.session_state:
                        st.session_state.contribuicao_adicionada = False

                    # Botão para adicionar contribuição
                    if st.button("Adicionar contribuição", icon=":material/savings:", key="botao_add_contribuicao"):
                        if valor_contribuicao > 0:
                            # Cria dicionário da nova contribuição formatando a data
                            nova_contribuicao = {
                                "data_contribuicao": nova_data.strftime("%d/%m/%Y"),
                                "valor": valor_contribuicao,
                            }
                            previdencia.append(nova_contribuicao)
                            pessoas.update_one(
                                {"_id": ObjectId(pessoa["_id"])},
                                {"$set": {"previdencia": previdencia}}
                            )
                            st.success("Nova contribuição adicionada com sucesso!")
                            st.session_state.contribuicao_adicionada = True  # ativa o botão de enviar e-mail

                    # Mostrar quote e botão de enviar e-mail somente se a contribuição foi adicionada
                    if st.session_state.contribuicao_adicionada:


                        pessoa_nome = pessoa.get("nome_completo", "Usuário").split()[0]
                        valor_contribuicao_str = format(valor_contribuicao, ",.2f").replace(",", "X").replace(".", ",").replace("X", ".")

                        st.write(f"Deseja enviar um email para **{pessoa_nome}** com a confirmação do registro e do valor?")


                        st.markdown(f"""
                        > Olá {pessoa_nome}. Sua contribuição à previdência privada foi registrada.  
                        > Sua próxima nota fiscal deve ser emitida com o acréscimo de R$ {valor_contribuicao_str}.  
                        > Att.  
                        > DP do ISPN  
                        """)

                        # Botão de enviar e-mail
                        if st.button("Enviar e-mail", key="botao_enviar_email_dialog", icon=":material/email:"):
                            destinatario = pessoa.get("e_mail")
                            nome = pessoa.get("nome_completo", "").split()[0]

                            if not destinatario:
                                st.warning("O e-mail do destinatário não está disponível.")
                            else:
                                try:
                                    enviar_email(destinatario, nome, valor_contribuicao)
                                    st.success(f"E-mail enviado com sucesso para {destinatario}!")
                                    st.session_state.contribuicao_adicionada = False  # opcional: desativa botão após envio
                                except Exception as e:
                                    st.error(f"Erro ao enviar e-mail: {e}")

                # LISTA DE CONTRIBUIÇÕES  -------------------------------------------------------------------------------------
                st.write("")
                st.write("**Contribuições registradas:**")

                # Prepara lista de contribuições com datas convertidas para ordenação
                contrib_ordenadas = []
                for idx, c in enumerate(previdencia):
                    data_str = c.get("data_contribuicao", "")
                    try:
                        # Tenta converter string da data para datetime
                        data_dt = datetime.datetime.strptime(data_str, "%d/%m/%Y")
                    except:
                        # Em caso de erro, usa valor mínimo para ordenar no fim
                        data_dt = datetime.datetime.min
                    contrib_ordenadas.append((idx, data_dt, c))
                # Ordena contribuições por data da mais recente para a mais antiga
                contrib_ordenadas.sort(key=lambda x: x[1], reverse=True)

                # Para cada contribuição ordenada, cria um container próprio para visualização/edição
                for original_idx, _, contribuicao in contrib_ordenadas:
                    # Keys únicas para controle dos widgets (toggle, botões)
                    container_key = f"contrib_{pessoa['_id']}_{original_idx}"
                    toggle_key = f"toggle_edicao_contribuicao_{container_key}"
                    delete_key = f"delete_confirm_{container_key}"

                    # Container com borda para destacar a contribuição
                    with st.container(border=True):
                        # Toggle para alternar entre modo edição e visualização
                        modo_edicao = st.toggle("Editar", key=toggle_key, value=False)


                        # MODO EDIÇÃO DA CONTRIBUIÇÃO
                        if modo_edicao:
                            # Modo edição: campos editáveis para data e valor

                            # Tenta converter string da data para tipo date, com fallback para hoje
                            data_valor = contribuicao.get("data_contribuicao")
                            data_dt = datetime.date.today()
                            if isinstance(data_valor, str) and data_valor:
                                try:
                                    data_dt = datetime.datetime.strptime(data_valor, "%d/%m/%Y").date()
                                except:
                                    pass

                            with st.container(horizontal=True):

                                # Campo para editar data da contribuição
                                nova_data = st.date_input(
                                    "Data da contribuição",
                                    value=data_dt,
                                    format="DD/MM/YYYY",
                                    key=f"data_{container_key}"
                                )

                                # Campo para editar valor da contribuição, valor inicial do registro atual
                                novo_valor = st.number_input(
                                    "Valor subsidiado pelo ISPN",
                                    value=float(contribuicao.get("valor", 0)),
                                    min_value=0.0,
                                    format="%.2f",
                                    key=f"valor_{container_key}"
                                )

                            # Container horizontal para botões salvar e deletar
                            linha_botoes = st.container(horizontal=True)

                            # Botão para salvar alterações feitas
                            if linha_botoes.button("Salvar alterações", key=f"salvar_{container_key}", icon=":material/save:"):
                                # Atualiza os dados na lista
                                previdencia[original_idx]["data_contribuicao"] = nova_data.strftime("%d/%m/%Y")
                                previdencia[original_idx]["valor"] = novo_valor
                                # Atualiza o banco de dados com as alterações
                                pessoas.update_one(
                                    {"_id": ObjectId(pessoa["_id"])},
                                    {"$set": {"previdencia": previdencia}}
                                )
                                st.success("Contribuição atualizada com sucesso!")

                            # Botão para iniciar processo de exclusão
                            if linha_botoes.button("Deletar contribuição", key=f"deletar_{container_key}", icon=":material/delete:"):
                                st.session_state[delete_key] = True

                            # Se o usuário indicou que quer deletar, mostra confirmação
                            if st.session_state.get(delete_key, False):
                                st.warning("Você tem certeza que deseja apagar essa contribuição?")

                                botoes_confirmacao = st.container(horizontal=True)

                                # Botão confirma exclusão
                                if botoes_confirmacao.button("Sim, quero apagar", key=f"confirmar_delete_{container_key}", icon=":material/check:"):
                                    try:
                                        # Remove a contribuição da lista
                                        previdencia.pop(original_idx)
                                        # Atualiza o banco removendo-a
                                        pessoas.update_one(
                                            {"_id": ObjectId(pessoa["_id"])},
                                            {"$set": {"previdencia": previdencia}}
                                        )
                                        st.success("Contribuição apagada com sucesso!")
                                        st.session_state[delete_key] = False
                                    except Exception as e:
                                        st.error(f"Erro ao apagar contribuição: {e}")
                                        st.session_state[delete_key] = False

                                # Botão cancela exclusão
                                if botoes_confirmacao.button("Não", key=f"cancelar_delete_{container_key}", icon=":material/close:"):
                                    st.session_state[delete_key] = False


                        # MODO VISUALIZAÇÃO DA CONTRIBUIÇÃO
                        else:
                            # Modo visualização: exibe data, usuário e valor da contribuição organizados em colunas
                            col1, col2 = st.columns([1, 3])
                            with col1:
                                st.write(f"**Data:** {contribuicao.get('data_contribuicao', '')}")
                            with col2:
                                st.write(f"**Valor:** R$ {format(contribuicao.get('valor', 0), ',.2f').replace(',', 'X').replace('.', ',').replace('X', '.')}")


        # ABA FÉRIAS ###############################################################################
        if usuario_pode_ver_ferias:
            with aba_ferias:

                # ------------------------------------------------------------------
                # PRÉ-CARREGA DADOS DO BANCO (SOMENTE SE EXISTIREM)
                # ------------------------------------------------------------------
                ferias_db = pessoa.get("férias", {}) if pessoa else {}

                niver_ferias_db = ferias_db.get("niver_ferias")
                abono_inicial_db = ferias_db.get("abono_inicial")

                # Só inicializa se EXISTIR no banco
                if niver_ferias_db:
                    if "dia_niver" not in st.session_state:
                        st.session_state.dia_niver = niver_ferias_db.get("dia", "")

                    if "mes_niver" not in st.session_state:
                        mes_num = niver_ferias_db.get("mes")
                        if mes_num:
                            nomes_meses = {
                                1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
                                5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
                                9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
                            }
                            st.session_state.mes_niver = (mes_num, nomes_meses[mes_num])

                if "dias_residuais" not in st.session_state:
                    st.session_state.dias_residuais = abono_inicial_db


                # ------------------------------------------------------------------
                # FORMULÁRIO
                # ------------------------------------------------------------------
                with st.form("form_ferias_colaborador", border=False):

                    st.write(
                        '**Dia e mês** do "aniversário das férias" '
                        '(quando o colaborador será abonado com novos dias):'
                    )

                    # Dia (vazio + 1..31)
                    lista_dias = [""] + list(range(1, 32))

                    # Mês (vazio + tuplas)
                    lista_meses = [""] + [
                        (1, "Janeiro"), (2, "Fevereiro"), (3, "Março"),
                        (4, "Abril"), (5, "Maio"), (6, "Junho"),
                        (7, "Julho"), (8, "Agosto"), (9, "Setembro"),
                        (10, "Outubro"), (11, "Novembro"), (12, "Dezembro")
                    ]

                    with st.container(horizontal=True):

                        # DIA
                        dia = st.selectbox(
                            "Dia",
                            lista_dias,
                            key="dia_niver",
                            width=120
                        )

                        # MÊS
                        mes = st.selectbox(
                            "Mês",
                            lista_meses,
                            format_func=lambda x: "" if x == "" else x[1],
                            key="mes_niver",
                            width=250
                        )




                    # with st.container(horizontal=True):
                    #     # Dia
                    #     dia = st.selectbox(
                    #         "Dia",
                    #         list(range(1, 32)),
                    #         key="dia_niver",
                    #         width=120
                    #     )

                    #     # Mês
                    #     mes = st.selectbox(
                    #         "Mês",
                    #         [
                    #             (1, "Janeiro"), (2, "Fevereiro"), (3, "Março"),
                    #             (4, "Abril"), (5, "Maio"), (6, "Junho"),
                    #             (7, "Julho"), (8, "Agosto"), (9, "Setembro"),
                    #             (10, "Outubro"), (11, "Novembro"), (12, "Dezembro")
                    #         ],
                    #         format_func=lambda x: x[1],
                    #         key="mes_niver",
                    #         width=250
                    #     )

                    st.write("")
                    st.write("")

                    st.write(
                        '**Número de dias** que serão abonados no primeiro ciclo:')
                    st.caption('O primeiro cico é o período entre o início da contratação e o primeiro aniversário de férias):')
                    st.caption('Se o primeiro ciclo corresponde a um ano completo, coloque 22 (PJ) ou 30 (CLT).')


                    dias_residuais = st.number_input(
                        "Abono inicial:",
                        min_value=-30,
                        max_value=30,
                        key="dias_residuais",
                        width=120
                    )

                    st.write("")

                    # ------------------------------------------------------------------
                    # BOTÃO SALVAR
                    # ------------------------------------------------------------------
                    if st.form_submit_button("Salvar", type="secondary", icon=":material/save:"):

                        pessoas.update_one(
                            {"_id": pessoa["_id"]},
                            {
                                "$set": {
                                    "férias.niver_ferias": {
                                        "dia": dia if dia != "" else None,
                                        "mes": mes[0] if mes != "" else None
                                    },
                                    "férias.abono_inicial": dias_residuais,
                                    "férias.ciclo_1_abonado": False
                                }
                            }
                        )

                        st.success("Informações de férias atualizadas com sucesso!")
                        time.sleep(2)
                        st.rerun(scope="fragment")


        # ABA ANOTAÇÕES ############################################################################### 
        with aba_anotacoes:

            usuario_logado = st.session_state.get("nome", "Desconhecido")
            if pessoa:
                anotacoes = pessoa.get("anotacoes", [])
            else:
                anotacoes = []

            # ---------------- EXPANDER PARA ADICIONAR ANOTAÇÃO ----------------
            with st.expander("Adicionar nova anotação", expanded=False, icon=":material/add_notes:"):
                
                nova_data = st.date_input("Data da anotação", value=datetime.date.today(), format="DD/MM/YYYY", width=150)
                novo_texto = st.text_area("Texto da anotação")

                if st.button("Adicionar anotação", key="add_anotacao", icon=":material/add_notes:"):
                    if novo_texto.strip():
                        nova_anotacao = {
                            "data_anotacao": nova_data.strftime("%d/%m/%Y %H:%M"),
                            "autor": usuario_logado,
                            "anotacao": novo_texto.strip()
                        }
                        anotacoes.append(nova_anotacao)
                        pessoas.update_one(
                            {"_id": ObjectId(pessoa["_id"])},
                            {"$set": {"anotacoes": anotacoes}}
                        )
                        st.success("Nova anotação adicionada com sucesso!")
                        time.sleep(2)
                        st.rerun(scope="fragment")
                    else:
                        st.warning("O campo da anotação não pode estar vazio.")




            # ---------------- LISTA DE ANOTAÇÕES EXISTENTES ----------------
            st.write('')
            st.write("**Anotações:**")

            # Ordena as anotações por data decrescente
            anotacoes_ordenadas = []
            for idx, a in enumerate(anotacoes):
                data_str = a.get("data_anotacao", "")
                data_dt = datetime.datetime.min
                if data_str:
                    try:
                        data_dt = datetime.datetime.strptime(data_str.split()[0], "%d/%m/%Y")
                    except:
                        pass
                anotacoes_ordenadas.append((idx, data_dt, a))

            # Ordena decrescente
            anotacoes_ordenadas.sort(key=lambda x: x[1], reverse=True)


            # CARD DE CADA ANOTAÇÃO ---------------------------------------------------------------

            for original_idx, _, anotacao in anotacoes_ordenadas:
                container_key = f"anotacao_{pessoa['_id']}_{original_idx}"
                toggle_key = f"toggle_edicao_anotacao_{container_key}"
                delete_key = f"delete_confirm_{container_key}"

                with st.container(border=True):
                    modo_edicao = st.toggle("Editar", key=toggle_key, value=False)

                    if modo_edicao:
                        # Editar data
                        data_valor = anotacao.get("data_anotacao")
                        data_dt = datetime.date.today()
                        if isinstance(data_valor, str) and data_valor:
                            try:
                                data_dt = datetime.datetime.strptime(data_valor.split()[0], "%d/%m/%Y").date()
                            except:
                                pass

                        nova_data = st.date_input(
                            "Data da anotação",
                            value=data_dt,
                            format="DD/MM/YYYY",
                            key=f"data_{container_key}", 
                            width=150
                        )

                        novo_texto = st.text_area(
                            "Texto da anotação",
                            value=anotacao.get("anotacao", ""),
                            key=f"texto_{container_key}"
                        )


                        # BOTÕES

                        linha_botoes = st.container(horizontal=True)

                        # Botão salvar
                        if linha_botoes.button("Salvar alterações", key=f"salvar_{container_key}", icon=":material/save:"):
                            anotacoes[original_idx]["data_anotacao"] = nova_data.strftime("%d/%m/%Y")
                            anotacoes[original_idx]["anotacao"] = novo_texto.strip()
                            pessoas.update_one(
                                {"_id": ObjectId(pessoa["_id"])},
                                {"$set": {"anotacoes": anotacoes}}
                            )
                            st.success("Anotação atualizada com sucesso!")
                            time.sleep(2)
                            st.rerun(scope="fragment")

                        # Botão deletar
                        if linha_botoes.button("Deletar anotação", key=f"deletar_{container_key}", icon=":material/delete:"):
                            st.session_state[delete_key] = True

                        # Confirmação de exclusão


                        if st.session_state.get(delete_key, False):
                            st.warning("Você tem certeza que deseja apagar essa anotação?")

                            # Container horizontal para os dois botões
                            botoes_confirmacao = st.container(horizontal=True)

                            # Botão "Sim"
                            if botoes_confirmacao.button("Sim, quero apagar", key=f"confirmar_delete_{container_key}", icon=":material/check:"):
                                try:
                                    anotacoes.pop(original_idx)
                                    pessoas.update_one(
                                        {"_id": ObjectId(pessoa["_id"])},
                                        {"$set": {"anotacoes": anotacoes}}
                                    )
                                    st.success("Anotação apagada com sucesso!")
                                    st.session_state[delete_key] = False
                                    time.sleep(2)
                                    st.rerun(scope="fragment")

                                except Exception as e:
                                    st.error(f"Erro ao apagar anotação: {e}")
                                    st.session_state[delete_key] = False

                            # Botão "Não"
                            if botoes_confirmacao.button("Não", key=f"cancelar_delete_{container_key}", icon=":material/close:"):
                                st.session_state[delete_key] = False
                                time.sleep(2)
                                st.rerun(scope="fragment")


                    else:
                        # Visualização normal
                        data_str = anotacao.get('data_anotacao', '')
                        if data_str:
                            data_str = data_str.split()[0]  # remove hora
                        col1, col2 = st.columns([1,3])
                        with col1:
                            st.write(f"**Data:** {data_str}")
                        with col2:
                            st.write(f"**Autor:** {anotacao.get('autor', '')}")
                        st.write(anotacao.get("anotacao", ""))


    #    Adicionar colaborador --------------------------------------------------------------------------------
    elif nome_selecionado == "--Adicionar colaborador--":

         # SelectBox fora do formulário
        tipo_contratacao = st.selectbox(
            "Tipo de contratação:*",
            ["","PJ1", "PJ2", "CLT", "Estágio"],
            index=0,
            width=300
        )


        # Formulário para cadastro
        with st.form("form_cadastro_colaborador", border=False):

            # -------------------------------------------------
            # Nome e status
            # -------------------------------------------------

            # Layout com colunas para inputs lado a lado
            col1, col2 = st.columns([3, 2])
            
            # Nome
            nome = col1.text_input("Nome completo:*", key="cadastrar_nome")

            status_opcoes = ["ativo", "inativo"]
            status = col2.selectbox(
                "Status do(a) colaborador(a):", 
                status_opcoes, 
                index=0, 
                key="cadastrar_status"
            )

            # -------------------------------------------------
            # CPF, RG, Telefone e email
            # -------------------------------------------------

            cols = st.columns(4)


            cpf = cols[0].text_input("CPF:", placeholder="000.000.000-00")
            rg = cols[1].text_input("RG e órgão emissor:")
            telefone = cols[2].text_input("Telefone:")
            email = cols[3].text_input("E-mail:*")


            # -------------------------------------------------
            # Gênero, raça e data de nascimento
            # -------------------------------------------------
            cols = st.columns(3)

            id_genero = cols[0].selectbox(
                "Identidade de gênero:",
                opcoes_id_genero,
                index=None,
                placeholder=""
            )

            raca = cols[1].selectbox("Raça:", ["Amarelo", "Branco", "Índigena", "Pardo", "Preto"], index=None, placeholder="")

            data_nascimento = cols[2].date_input("Data de nascimento:", format="DD/MM/YYYY", value=None, min_value=datetime.date(1920, 1, 1))

            # -------------------------------------------------
            # Escolaridade, escritório e programa/área
            # -------------------------------------------------

            cols = st.columns(3)

            escolaridade = cols[0].selectbox("Escolaridade:", ["Ensino fundamental", "Ensino médio", "Curso técnico", "Graduação", "Pós-graduação", 
                                                            "Mestrado", "Doutorado"], index=None, placeholder="")

            escritorio = cols[1].selectbox("Escritório:", ["Brasília", "Santa Inês"], index=None, placeholder="")

            # Programa / Área
            # Lista ordenada dos programas/áreas para seleção
            programas_selecionados = cols[2].multiselect(
                "Programa / Área:*",
                options=lista_programas_areas,
                default=[],  # novo colaborador começa vazio
                key="novo_programa_area",
                placeholder=""
            )

            # Converte nomes → ObjectId
            programa_area = [
                nome_para_id_programa[nome]
                for nome in programas_selecionados
                if nome in nome_para_id_programa
            ]

            # -------------------------------------------------
            # Cargo e nome do coordenador
            # -------------------------------------------------

            cols = st.columns([3, 2])

            # Cargo
            cargo = cols[0].selectbox("Cargo:", opcoes_cargos, index=None, placeholder="")

            # Coordenador/a
            # Lista de coordenadores existentes (id, nome, programa)
            coordenadores_possiveis = [
                {
                    "id": pessoa["_id"],
                    "nome": pessoa.get("nome_completo", ""),
                    "programa": pessoa.get("programa_area", "")
                }
                for pessoa in dados_pessoas
                if "coordenador(a)" in pessoa.get("tipo de usuário", "").lower() and pessoa.get("status") == "ativo"
            ]
            # Extrai nomes únicos dos coordenadores ordenados
            nomes_coordenadores = sorted({c["nome"] for c in coordenadores_possiveis})
            # Seleção do nome do coordenador no formulário
            coordenador = cols[1].selectbox("Nome do(a) coordenador(a):*", nomes_coordenadores, index=None, placeholder="")

            # Por fim, pega o id do coordenador
            coordenador_id = None
            for c in coordenadores_possiveis:
                if c["nome"] == coordenador:
                    coordenador_id = c["id"]
                    break

            cols = st.columns(2)

            data_inicio_estagio = cols[0].date_input(
                "Data de início do estágio:",
                format="DD/MM/YYYY",
                value=None,
                min_value=datetime.date(1920, 1, 1)
            )

            data_entrada = cols[1].date_input(
                "Data de entrada:",
                format="DD/MM/YYYY",
                value=None,
                min_value=datetime.date(1920, 1, 1)
            )

            # ===============================
            # CAMPOS ADICIONAIS SE FOR PJ
            # ===============================
    
            # -------------------------------------------------
            # CNPJ e Nome da empresa
            # -------------------------------------------------
    
            if tipo_contratacao in ["PJ1", "PJ2"]:
                cnpj, nome_empresa = None, None

                cols = st.columns([3, 2])

                nome_empresa = cols[0].text_input("Nome da empresa:")
                cnpj = cols[1].text_input("CNPJ:", placeholder="00.000.000/0000-00")


            st.markdown("---")

            # -------------------------------------------------
            # Dados Bancários
            # -------------------------------------------------

            st.markdown("#### Dados bancários")


            opcoes_conta = ["", "Conta Corrente", "Conta Poupança", "Conta Salário"]

            if tipo_contratacao in ["PJ1", "PJ2"]:

                st.write("")

                st.markdown("##### Conta Pessoa Jurídica (PJ)")

                col1, col2 = st.columns(2)
                banco_pj_nome = col1.text_input("Banco PJ:")
                banco_pj_agencia = col2.text_input("Agência PJ:")

                col1, col2 = st.columns(2)
                banco_pj_conta = col1.text_input("Conta PJ:")
                banco_pj_tipo = col2.selectbox("Tipo conta PJ:", opcoes_conta)

                st.write("")

                st.markdown("##### Conta Pessoa Física (PF)")

                col1, col2 = st.columns(2)
                banco_pf_nome = col1.text_input("Banco PF:")
                banco_pf_agencia = col2.text_input("Agência PF:")

                col1, col2 = st.columns(2)
                banco_pf_conta = col1.text_input("Conta PF:")
                banco_pf_tipo = col2.selectbox("Tipo conta PF:", opcoes_conta)

            else:

                col1, col2 = st.columns(2)
                nome_banco = col1.text_input("Nome do banco:")
                agencia = col2.text_input("Agência:")

                col1, col2 = st.columns(2)
                conta = col1.text_input("Conta:")
                tipo_conta = col2.selectbox("Tipo de conta:", opcoes_conta)


            # # -------------------------------------------------
            # # Férias
            # # -------------------------------------------------

            # st.markdown("---")
            # st.markdown("#### Férias")
            
            # col1, col2 = st.columns([1, 2])
            
            # # Férias
            # a_receber = col1.number_input("Dias de férias a receber:", step=1, min_value=22)

            # Variáveis de férias com valores iniciais
            a_receber = 0
            residual_ano_anterior = 0
            valor_inicial_ano_atual = 0
            total_gozado = 0
            saldo_atual = residual_ano_anterior + valor_inicial_ano_atual


            # -------------------------------------------------
            # Anotações
            # -------------------------------------------------

            st.divider()
            
            st.markdown("#### Anotações")
            
            hoje = datetime.datetime.today().strftime("%d/%m/%Y")

            # st.write(f"Data: {hoje}")
            
            anotacao_texto = st.text_area("Anotação", placeholder="")
            
            st.divider()

            # Permissões
            st.write('**Permissões:**')

            # Roteamento de tipo de usuário especial
            # Só o admin pode atribuir permissão para outro admin
            if set(st.session_state.tipo_usuario) & {"admin"}:

                # Opções possíveis para o campo "tipo de usuário"
                opcoes_tipo_usuario = [
                    "coordenador(a)", "admin", "gestao_pessoas", "gestao_projetos", "gestao_ferias", "supervisao_ferias", 
                    "gestao_pls", "gestao_doadores", "gestao_fundo_ecos", "gestao_viagens"
                ]

            else: # Se não for admin, não aparece a permissão admin disponível
                # Opções possíveis para o campo "tipo de usuário"
                opcoes_tipo_usuario = [
                    "coordenador(a)", "gestao_pessoas", "gestao_projetos", "gestao_ferias", "supervisao_ferias", 
                    "gestao_pls", "gestao_doadores","gestao_fundo_ecos", "gestao_viagens"
                ]

            # Multiselect para tipo de usuário com valores padrão preenchidos
            tipo_usuario = st.multiselect(
                "Tipo de usuário:",
                options=opcoes_tipo_usuario,
                # default=tipo_usuario_default,
                key="cadastrar_tipo_usuario",
            )

            with st.expander("Ver tipos de permissões"):

                col1, col2 = st.columns([1, 1])


                # admin
                col1, col2 = st.columns([1, 2])
                col1.write("**admin**")
                col2.write("Tem todas as permissões.")

                # gestao_pessoas
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_pessoas**")
                col2.write("Faz a gestão de pessoas.")

                # gestao_projetos
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_projetos**")
                col2.write("Faz a gestão dos Projetos Institucionais.")

                # gestao_ferias
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_ferias**")
                col2.write("Faz o registro de férias.")

                # supervisao_ferias
                col1, col2 = st.columns([1, 2])
                col1.write("**supervisao_ferias**")
                col2.write("Visualiza detalhes das férias de todos(as).")

                # gestao_noticias
                # col1, col2 = st.columns([1, 2])
                # col1.write("**gestao_noticias**")
                # col2.write("Faz triagem de notícias.")

                # gestao_pls
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_pls**")
                col2.write("Faz a gestão dos Projetos de Lei monitorados.")

                # gestao_doadores
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_doadores**")
                col2.write("Faz a gestão de doadores.")

                # gestao_fundo_ecos
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_fundo_ecos**")
                col2.write("Faz a gestão dos projetos e editais do Fundo Ecos.")

                # gestao_viagens
                col1, col2 = st.columns([1, 2])
                col1.write("**gestao_viagens**")
                col2.write("Pode ver os dados de todas as viagens.")

            st.write('')

            # Ao submeter o formulário de cadastro -----------------------------------------------------------------
            if st.form_submit_button("Cadastrar", type="secondary", icon=":material/person_add:"):
                
                campos_obrigatorios = {
                    "Nome": nome,
                    "E-mail": email,
                    "Programa/Área": programa_area,
                    "Coordenador": coordenador,
                    "Tipo de contratação": tipo_contratacao
                }

                campos_faltando = [label for label, valor in campos_obrigatorios.items() if not valor]

                if campos_faltando:
                    st.warning(
                        f"Preencha os seguintes campos obrigatórios: {', '.join(campos_faltando)}",
                        icon = ":material/warning:"
                    )
                
                else:

                    # Ano atual para armazenar dados de férias
                    ano_atual = str(datetime.datetime.now().year)
                    
                    # ------------------------------------------------------------------
                    # Validação de CPF duplicado
                    # ------------------------------------------------------------------

                    cpf_normalizado = normalizar_cpf(cpf)

                    if cpf_normalizado:

                        cpf_existente = next(
                            (
                                p for p in dados_pessoas
                                if normalizar_cpf(p.get("CPF")) == cpf_normalizado
                            ),
                            None
                        )

                        if cpf_existente:
                            st.error(
                                f"O CPF informado já está cadastrado para "
                                f"**{cpf_existente.get('nome_completo', 'outro colaborador')}**.",
                                icon=":material/error:"
                            )
                            st.stop()

                    # Monta o documento para inserção no MongoDB
                    novo_documento = {
                        "nome_completo": nome,
                        "CPF": cpf,
                        "RG": rg,
                        "telefone": telefone,
                        "data_nascimento": data_nascimento.strftime("%d/%m/%Y") if data_nascimento else None,
                        "id_genero": id_genero,
                        "raca": raca,
                        "escolaridade": escolaridade,
                        "senha": "",
                        "tipo de usuário": ", ".join(tipo_usuario) if tipo_usuario else "",
                        "cargo": cargo,
                        "tipo_contratacao": tipo_contratacao,
                        "escritorio": escritorio,
                        "programa_area": programa_area,
                        "férias": {
                            "anos": {
                                str(ano_atual): {
                                    "residual_ano_anterior": residual_ano_anterior,
                                    "valor_inicial_ano_atual": valor_inicial_ano_atual,
                                    "total_gozado": total_gozado,
                                    "saldo_atual": saldo_atual,
                                    "solicitacoes": [],
                                    "a_receber": a_receber
                                }
                            }
                        },
                        "status": "ativo",
                        "e_mail": email,
                        "coordenador": coordenador_id,
                        "data_entrada": (
                            data_entrada.strftime("%d/%m/%Y")
                            if data_entrada else None
                        ),
                        "data_inicio_estagio": (
                            data_inicio_estagio.strftime("%d/%m/%Y")
                            if data_inicio_estagio else None
                        ),
                        "data_desligamento": None,
                        "anotacoes": [
                            {
                                "data_anotacao": datetime.datetime.today().strftime("%d/%m/%Y %H:%M"),
                                "autor": st.session_state.get("nome", "Desconhecido"),
                                "anotacao": anotacao_texto.strip() if anotacao_texto else ""
                            }
                        ]
                    }

                    # Adiciona cnpj e nome_empresa somente se for PJ
                    if tipo_contratacao in ["PJ1", "PJ2"]:

                        novo_documento["banco_pj"] = {
                            "nome_banco": banco_pj_nome,
                            "agencia": banco_pj_agencia,
                            "conta": banco_pj_conta,
                            "tipo_conta": banco_pj_tipo
                        }

                        novo_documento["banco_pf"] = {
                            "nome_banco": banco_pf_nome,
                            "agencia": banco_pf_agencia,
                            "conta": banco_pf_conta,
                            "tipo_conta": banco_pf_tipo
                        }

                        novo_documento["cnpj"] = cnpj
                        novo_documento["nome_empresa"] = nome_empresa

                        
                        novo_documento.pop("banco", None)

                    else:

                        novo_documento["banco"] = {
                            "nome_banco": nome_banco,
                            "agencia": agencia,
                            "conta": conta,
                            "tipo_conta": tipo_conta
                        }

                        novo_documento.pop("banco_pj", None)
                        novo_documento.pop("banco_pf", None)
                        novo_documento.pop("cnpj", None)
                        novo_documento.pop("nome_empresa", None)

                    # Insere o novo colaborador no banco
                    pessoas.insert_one(novo_documento)
                    st.success(f"Colaborador(a) **{nome}** cadastrado(a) com sucesso!", icon=":material/thumb_up:")

                    # -------------------------------
                    # NOTIFICAÇÃO: NOVO COLABORADOR
                    # -------------------------------

                    destinatarios = emails_gestao_pessoas(dados_pessoas)

                    assunto = "Jataí - Novo colaborador cadastrado"

                    corpo = f"""
                    <p>Um novo colaborador foi cadastrado no sistema.</p>

                    <ul>
                        <li><strong>Nome:</strong> {nome}</li>
                        <li><strong>E-mail:</strong> {email}</li>
                        <li><strong>Programa/Área:</strong> {", ".join(programas_selecionados)}</li>
                        <li><strong>Tipo de contratação:</strong> {tipo_contratacao}</li>
                    </ul>

                    <p>Att.<br>Sistema Jataí</p>
                    """

                    enviar_email_notificacao(destinatarios, assunto, corpo)

                    time.sleep(2)
                    st.rerun(scope="fragment")  


# Função para converter datas (str -> datetime.date)
def parse_date(data_str):
    if isinstance(data_str, str):
        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.datetime.strptime(data_str, fmt).date()
            except ValueError:
                continue
    return None


def contrato_mais_recente(contratos):
    return max(
        contratos,
        key=lambda c: parse_date(c.get("data_inicio")) or datetime.date.min,
        default=None
    )


STATUS_VALIDOS = ["Em vigência", "Fonte de recurso temporária"]

def contratos_por_status(contratos):
    return [c for c in contratos if c.get("status_contrato") in STATUS_VALIDOS]


def contratos_para_aba_contratos(contratos):
    """
    Regra:
    - Se existir contrato 'Em vigência' ou 'Fonte de recurso temporária':
        → retorna TODOS eles
    - Caso contrário:
        → retorna apenas o contrato mais recente
    """
    ativos = contratos_por_status(contratos)

    if ativos:
        return ativos

    contrato_recente = contrato_mais_recente(contratos)
    return [contrato_recente] if contrato_recente else []


def contratos_ativos(contratos):
    hoje = datetime.date.today()
    ativos = []

    for c in contratos:
        if c.get("status_contrato") not in ["Em vigência", "Fonte de recurso temporária"]:
            continue

        inicio = parse_date(c.get("data_inicio"))
        fim = parse_date(c.get("data_fim"))

        # excluir apenas contratos já encerrados
        if fim and fim < hoje:
            continue

        ativos.append(c)

    return ativos


def emails_gestao_pessoas(dados_pessoas):
    """
    Retorna lista de e-mails de usuários com perfil 'gestao_pessoas'
    """
    return [
        p.get("e_mail")
        for p in dados_pessoas
        if "gestao_pessoas" in str(p.get("tipo de usuário", "")) and p.get("e_mail")
    ]


def enviar_email_notificacao(destinatarios, assunto, corpo):
    """
    Envia e-mail HTML para múltiplos destinatários
    """

    if not destinatarios:
        return False

    remetente = st.secrets["senhas"]["endereco_email"]
    senha = st.secrets["senhas"]["senha_email"]

    msg = MIMEText(corpo, "html", "utf-8")
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = ", ".join(destinatarios)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remetente, senha)
            server.sendmail(remetente, destinatarios, msg.as_string())
        return True

    except Exception as e:
        st.error(f"Erro ao enviar e-mail: {e}")
        return False


######################################################################################################
# MAIN
######################################################################################################


# Botão de gerenciar colaboradores e baixar xls só para alguns tipos de usuário
container_botoes = st.container(
    horizontal=True,
    horizontal_alignment="right"
)

if set(st.session_state.tipo_usuario) & {
    "admin",
    "coordenador(a)",
    "gestao_pessoas"
}:

    arquivo_excel = gerar_excel_colaboradores(
        dados_pessoas,
        id_para_nome_programa
    )

    container_botoes.download_button(
        "Baixar planilha de colaboradores",
        data=arquivo_excel,
        file_name=f"colaboradores_{datetime.date.today():%Y%m%d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/download:"
    )

    container_botoes.button(
        "Cadastrar colaborador",
        on_click=gerenciar_pessoas,
        icon=":material/person_add:"
    )

    st.write("")



# Roteamento de usuários
if set(st.session_state.tipo_usuario) & {"admin", "coordenador(a)", "gestao_pessoas"}:

    # aba_pessoas, aba_contratos, aba_reajustes, aba_aniversariantes, aba_visitantes = st.tabs([
    #     ":material/person: Colaboradores",
    #     ":material/contract: Contratos",
    #     ":material/payments: Reajustes do mês",
    #     ":material/cake: Aniversariantes do mês",
    #     ":material/visibility: Visitantes"
    # ])
    
    aba_pessoas, aba_contratos, aba_aniversariantes, aba_visitantes = st.tabs([
        ":material/person: Colaboradores",
        ":material/contract: Contratos",
        ":material/cake: Aniversariantes do mês",
        ":material/visibility: Visitantes"
    ])

else:

    aba_pessoas, aba_aniversariantes = st.tabs([
        ":material/person: Colaboradores",
        ":material/cake: Aniversariantes do mês"
    ])



with aba_pessoas:

    st.write('')

    # Programas
    programas = [p["nome_programa_area"] for p in dados_programas]

    # Projetos
    projetos = sorted([p["sigla"] for p in dados_projetos_ispn])

    mapa_projeto_pessoa = {}

    for pessoa in dados_pessoas:
        contratos = pessoa.get("contratos", [])
        contratos_validos = contratos_ativos(contratos)

        projetos_set = set()

        for contrato in contratos_validos:
            for pid in contrato.get("projeto_pagador", []):
                projeto = next(
                    (p for p in dados_projetos_ispn if p["_id"] == pid),
                    None
                )
                if projeto:
                    projetos_set.add(projeto.get("sigla"))

        projeto_str = ", ".join(sorted(projetos_set)) if projetos_set else ""

        mapa_projeto_pessoa[pessoa.get("nome_completo")] = projeto_str

    df_pessoas["Programa/Área"] = df_pessoas["Programa/Área"].fillna("")

    # Organizar o dataframe por ordem alfabética de nome
    df_pessoas = df_pessoas.sort_values(by="Nome")

    #Tipo de contratação
    tipos_contratacao = sorted(df_pessoas["Tipo Contratação"].dropna().unique())
    
    # Escritórios
    escritorios = sorted(
        df_pessoas.loc[
            df_pessoas["Escritório"].fillna("").ne(""),
            "Escritório"
        ].unique()
    )

    # Adiciona "Não informado" apenas se existir pelo menos
    # uma pessoa sem escritório definido.
    if df_pessoas["Escritório"].fillna("").eq("").any():
        escritorios.append("Não informado")

    # Filtros
    with st.container(horizontal=True):
        programa = st.selectbox("Programa / Área", ["Todos"] + programas)
        projeto = st.selectbox("Projeto", ["Todos"] + projetos)
        escritorio = st.selectbox("Escritório", ["Todos"] + escritorios)
        tipo_contratacao = st.selectbox("Tipo de contratação", ["Todas"] + list(tipos_contratacao))
        status = st.selectbox("Status", ["ativo", "inativo"], index=0)


    # Copia o DataFrame original
    df_pessoas_filtrado = df_pessoas.copy()


    # Aplica os filtros
    if programa != "Todos":
        df_pessoas_filtrado = df_pessoas_filtrado[
            df_pessoas_filtrado["Programa/Área"].str.contains(programa, na=False)
        ]

    if projeto != "Todos":
        df_pessoas_filtrado = df_pessoas_filtrado[df_pessoas_filtrado["Projeto Pagador"].str.contains(projeto)]

    if escritorio != "Todos":
        if escritorio == "Não informado":
            df_pessoas_filtrado = df_pessoas_filtrado[
                df_pessoas_filtrado["Escritório"].fillna("").eq("")
            ]
        else:
            df_pessoas_filtrado = df_pessoas_filtrado[
                df_pessoas_filtrado["Escritório"] == escritorio
            ]

    if tipo_contratacao != "Todas":
        df_pessoas_filtrado = df_pessoas_filtrado[df_pessoas_filtrado["Tipo Contratação"] == tipo_contratacao]

    df_pessoas_filtrado = df_pessoas_filtrado[df_pessoas_filtrado["Status"] == status]

    # Remove visitantes
    df_pessoas_filtrado = df_pessoas_filtrado[
        df_pessoas_filtrado["Tipo de usuário"] != "visitante"
    ]

    # Exibir DataFrame --------------------------------------------------
    st.write('')
    st.subheader(f'{len(df_pessoas_filtrado)} colaboradores(as)')
    st.write('')


    # cria um dataframe APENAS para exibição (cópia)
    df_pessoas_exibir = df_pessoas_filtrado.copy()

    tipos_com_acesso = {"admin", "coordenador(a)", "gestao_pessoas"}
    usuario_pode_ver_tipo = bool(set(st.session_state.tipo_usuario) & tipos_com_acesso)

    # remove colunas indesejadas SOMENTE no dataframe de exibição
    colunas_remover = [
        "Status",
        "Identidade de gênero",
        "Escolaridade",
        "Raça",
        "Tipo Contratação",
        "Data de nascimento",
    ]

    # Se o usuário NÃO tiver permissão, remove também "Tipo de usuário" e "Idade"
    if not usuario_pode_ver_tipo:
        colunas_remover.append("Tipo de usuário")
        colunas_remover.append("Idade")

    df_pessoas_exibir = df_pessoas_exibir.drop(
        columns=colunas_remover,
        errors="ignore"
    )

    if usuario_pode_ver_tipo and "Tipo de usuário" in df_pessoas_exibir.columns:
        colunas = [c for c in df_pessoas_exibir.columns if c != "Tipo de usuário"]
        colunas.append("Tipo de usuário")
        df_pessoas_exibir = df_pessoas_exibir[colunas]

    # ----------------------------------------------------------------------------------
    # PREPARAÇÃO DO DATAFRAME
    # ----------------------------------------------------------------------------------

    df_tabela = df_pessoas_exibir.copy()
    
    # Só trata colunas de texto
    colunas_texto = df_tabela.select_dtypes(include="object").columns

    # Só trata idade se existir no dataframe
    if 'Idade' in df_tabela.columns:
        df_tabela['Idade'] = pd.to_numeric(df_tabela['Idade'], errors='coerce')
    

    # Outras colunas continuam como string
    colunas_texto = df_tabela.select_dtypes(include="object").columns
    colunas_texto = [c for c in colunas_texto if c != 'Idade']

    df_tabela[colunas_texto] = df_tabela[colunas_texto].fillna("")
    

    # ----------------------------------------------------------------------------------
    # CALLBACK DE SELEÇÃO
    # ----------------------------------------------------------------------------------

    def criar_callback_pessoas(df_visivel, key_df):

        def handle_selecao():
            estado = st.session_state.get(key_df, {})
            linhas = estado.get("selection", {}).get("rows", [])

            # Se nada selecionado → limpa estado
            if not linhas:
                st.session_state["pessoa_selecionada"] = None
                return

            # Índice da linha selecionada
            idx = linhas[0]

            # Nome da pessoa selecionada na tabela
            nome = df_visivel.iloc[idx]["Nome"]

            # Busca a pessoa original no Mongo (dados_pessoas)
            pessoa_encontrada = next(
                (p for p in dados_pessoas if p.get("nome_completo") == nome),
                None
            )

            if pessoa_encontrada:
                # Salva o ID no session_state
                st.session_state["pessoa_selecionada"] = str(pessoa_encontrada["_id"])

                # Flag para abrir dialog
                st.session_state["abrir_dialog_pessoa"] = True

        return handle_selecao


    # ----------------------------------------------------------------------------------
    # CONTROLE DE PERMISSÃO
    # ----------------------------------------------------------------------------------

    usuario_id = str(st.session_state.get("id_usuario"))
    tipos_usuario = set(st.session_state.get("tipo_usuario", []))

    pode_editar_pessoas = bool(
        tipos_usuario & {"admin", "gestao_pessoas", "coordenador(a)"}
    )


    # Key única do dataframe (importante pra seleção funcionar corretamente)
    key_df = "df_pessoas_main"


    # ----------------------------------------------------------------------------------
    # RENDERIZAÇÃO DA TABELA
    # ----------------------------------------------------------------------------------

    if pode_editar_pessoas:

        callback = criar_callback_pessoas(df_tabela, key_df)

        st.dataframe(
            df_tabela.rename(columns={"Projeto Pagador": "Projeto"}),
            hide_index=True,
            selection_mode="single-row",
            on_select=callback,
            key=key_df,
        )

    else:
        st.dataframe(
            df_tabela.rename(columns={"Projeto Pagador": "Projeto"}),
            hide_index=True
        )


    # ----------------------------------------------------------------------------------
    # ABRIR DIALOG AUTOMATICAMENTE
    # ----------------------------------------------------------------------------------

    pessoa_sel = st.session_state.get("pessoa_selecionada")

    if st.session_state.get("abrir_dialog_pessoa") and pessoa_sel:

        # IMPORTANTE: agora passando o ID corretamente
        gerenciar_pessoas(pessoa_sel)

        # Reset da flag
        st.session_state["abrir_dialog_pessoa"] = False

    # Gráficos 
    col1, col2 = st.columns(2)

    # GRÁFICO DE PESSOAS POR PROGRAMA/ÁREA -----------------------------------------------------------

    # Agrupar e ordenar
    df_programas_explodido = df_pessoas_filtrado.assign(
        **{'Programa/Área': df_pessoas_filtrado['Programa/Área'].str.split(r',\s*')}
    ).explode('Programa/Área')

    df_programas_explodido['Programa/Área'] = df_programas_explodido['Programa/Área'].str.strip()

    programa_counts = (
        df_programas_explodido['Programa/Área']
        .value_counts()
        .reset_index()
    )

    programa_counts.columns = ['Programa/Área', 'Quantidade']

    # Criar gráfico ordenado do maior para o menor
    fig = px.bar(
        programa_counts,
        x='Programa/Área',
        y='Quantidade',
        color='Programa/Área',
        text='Quantidade',
        title='Pessoas por Programa/Área',
        labels={"Programa/Área": "", "Quantidade": ""}  # remove os labels dos eixos
    )

    # posiciona os textos acima das barras
    fig.update_traces(textposition='outside')

    # remove os números do eixo Y
    fig.update_yaxes(showticklabels=False)

    # aumenta o limite superior do eixo Y para não cortar os textos
    fig.update_yaxes(range=[0, programa_counts['Quantidade'].max() * 1.15])

    # remove legenda
    fig.update_layout(showlegend=False)

    col1.plotly_chart(fig,
                    config={
                        'staticPlot': False  # desativa pan, zoom e todas as interações
                    })

    # GRÁFICO DE PESSOAS POR ESCRITÓRIO ------------------------------------------------


    # substitui valores vazios ou NaN por "Não informado"
    df_pessoas_filtrado['Escritório_tratado'] = df_pessoas_filtrado['Escritório'].replace("", "Não informado")
    df_pessoas_filtrado['Escritório_tratado'] = df_pessoas_filtrado['Escritório_tratado'].fillna("Não informado")

    # criar gráfico de pizza
    fig = px.pie(
        df_pessoas_filtrado,
        names='Escritório_tratado',
        title='Pessoas por Escritório',
        hole=0
    )

    # adiciona valores dentro das fatias e arredonda percentuais
    fig.update_traces(
        textposition='inside',
        textinfo='percent+label',
        texttemplate='%{percent:.0%} %{label}'
    )

    # remove legenda
    fig.update_layout(showlegend=False)

    # exibir gráfico estático
    col2.plotly_chart(
        fig,
        config={'staticPlot': False}
    )

    # GRÁFICO DE PESSOAS POR PROJETO ------------------------------------------------

    # st.write(df_pessoas_filtrado)

    # Projeto

    # separa os nomes que estão na mesma célula por vírgula e transforma em linhas separadas

    df_explodido = df_pessoas_filtrado.assign(
        **{'Projeto Pagador': df_pessoas_filtrado['Projeto Pagador'].str.split(r',\s*')}
    ).explode('Projeto Pagador')

    # df_explodido = df_pessoas_filtrado.assign(
    #     **{'Projeto Pagador': df_pessoas_filtrado['Projeto Pagador'].str.split(',\s*')}
    # ).explode('Projeto Pagador')

    # remove espaços extras
    df_explodido['Projeto Pagador'] = df_explodido['Projeto Pagador'].str.strip()

    # agora cria o resumo por projeto
    resumo = df_explodido.groupby('Projeto Pagador').size().reset_index(name='Quantidade')

    fig = px.bar(
        resumo,
        x='Projeto Pagador',
        y='Quantidade',
        color='Projeto Pagador',  # cada projeto uma cor
        text='Quantidade',
        title='Pessoas por Projeto',
        labels={"Projeto Pagador": "", "Quantidade": ""}
    )

    # textos acima das barras
    fig.update_traces(textposition='outside')

    # remove números do eixo Y
    fig.update_yaxes(showticklabels=False)

    # aumenta limite superior para não cortar textos
    fig.update_yaxes(range=[0, resumo['Quantidade'].max() * 1.15])

    # remove legenda
    fig.update_layout(showlegend=False)

    # desativa interação
    col1.plotly_chart(
        fig,
        config={'staticPlot': False}
    )

    # GRÁFICO DE PESSOAS POR TIPO DE CONTRATAÇÃO -----------------------------------------------------------

    # substitui valores vazios ou NaN por "Não informado"
    df_pessoas_filtrado['Tipo Contratação_tratado'] = df_pessoas_filtrado['Tipo Contratação'].replace("", "Não informado")
    df_pessoas_filtrado['Tipo Contratação_tratado'] = df_pessoas_filtrado['Tipo Contratação_tratado'].fillna("Não informado")

    # criar gráfico de pizza
    fig = px.pie(
        df_pessoas_filtrado,
        names='Tipo Contratação_tratado',
        title='Pessoas por Tipo de Contratação',
        hole=0
    )

    # adiciona valores dentro das fatias e arredonda percentuais
    fig.update_traces(
        textposition='inside',
        textinfo='percent+label',
        texttemplate='%{percent:.0%} %{label}'
    )

    # remove legenda
    fig.update_layout(showlegend=False)

    # plota gráfico estático
    col2.plotly_chart(
        fig,
        config={'staticPlot': False}
    )

    # Gráfico de pessoas por Cargo ------------------------------------------------

    # Cargo
    # substitui valores vazios ou NaN por "Não informado"
    df_pessoas_filtrado['Cargo_tratado'] = df_pessoas_filtrado['Cargo'].replace("", "Não informado")
    df_pessoas_filtrado['Cargo_tratado'] = df_pessoas_filtrado['Cargo_tratado'].fillna("Não informado")

    # Agrupar e ordenar do maior para o menor
    cargo_counts = df_pessoas_filtrado['Cargo_tratado'].value_counts().reset_index()
    cargo_counts.columns = ['Cargo', 'Quantidade']

    # Criar gráfico de barras
    fig = px.bar(
        cargo_counts,
        x='Cargo',
        y='Quantidade',
        color='Cargo',
        text='Quantidade',
        title='Pessoas por Cargo',
        labels={"Cargo": "", "Quantidade": ""}  # remove labels dos eixos
    )

    # posiciona os textos acima das barras
    fig.update_traces(textposition='outside')

    # remove os números do eixo Y
    fig.update_yaxes(showticklabels=False)

    # aumenta o limite superior do eixo Y para não cortar os textos
    fig.update_yaxes(range=[0, cargo_counts['Quantidade'].max() * 3.15])

    # remove legenda
    fig.update_layout(showlegend=False)

    # exibir gráfico estático
    col1.plotly_chart(
        fig,
        config={'staticPlot': False}
    )

    # Pessoas por Escolaridade -------------------------------------------------------
    df_pessoas_filtrado['Escolaridade_tratado'] = df_pessoas_filtrado['Escolaridade'].replace("", "Não informado")
    df_pessoas_filtrado['Escolaridade_tratado'] = df_pessoas_filtrado['Escolaridade_tratado'].fillna("Não informado")

    fig = px.pie(
        df_pessoas_filtrado,
        names='Escolaridade_tratado',
        title='Pessoas por Escolaridade',
        hole=0
    )

    fig.update_traces(
        textposition='inside',
        textinfo='percent+label',
        texttemplate='%{percent:.0%} %{label}'
    )

    fig.update_layout(showlegend=False)

    col2.plotly_chart(
        fig,
        # config={'staticPlot': True}
    )

    # Gráfico de pessoas por Identidade de Gênero --------------------------------------------

    # Define cores com transparência
    cores = {
        'Mulher cisgênero': 'rgba(230, 57, 70, 0.5)',
        'Mulher transgênero': 'rgba(247, 127, 190, 0.5)',
        'Homem cisgênero': 'rgba(69, 123, 157, 0.5)',
        'Homem transgênero': 'rgba(72, 149, 239, 0.5)',
        'Travesti': 'rgba(155, 89, 182, 0.5)',
        'Pessoa não-binária': 'rgba(244, 162, 97, 0.5)',
        'Prefiro não responder': 'rgba(128, 128, 128, 0.5)'
    }

    # Agrupa os registros sem identidade de gênero em uma única categoria
    df_pessoas_filtrado["Identidade de gênero"] = (
        df_pessoas_filtrado["Identidade de gênero"]
        .fillna("")
        .astype(str)
        .str.strip()
        .replace("", "Não informado")
    )

    fig = px.pie(
        df_pessoas_filtrado,
        names='Identidade de gênero',
        title='Pessoas por Identidade de Gênero',
        color='Identidade de gênero',
        color_discrete_map=cores
    )

    # Adiciona valores dentro das fatias e arredonda para inteiro
    fig.update_traces(
        textposition='inside',
        textinfo='percent+label',
        texttemplate='%{percent:.0%} %{label}'
    )

    # Remove legenda
    fig.update_layout(showlegend=False)

    # Desativa interação
    col1.plotly_chart(
        fig,
        config={'staticPlot': False}
    )

    # Pessoas por Raça ----------------------------------------------------
    df_pessoas_filtrado['Raça_tratado'] = df_pessoas_filtrado['Raça'].replace("", "Não informado")
    df_pessoas_filtrado['Raça_tratado'] = df_pessoas_filtrado['Raça_tratado'].fillna("Não informado")

    fig = px.pie(
        df_pessoas_filtrado,
        names='Raça_tratado',
        title='Pessoas por Raça',
        hole=0
    )

    fig.update_traces(
        textposition='inside',
        textinfo='percent+label',
        texttemplate='%{percent:.0%} %{label}'
    )

    fig.update_layout(showlegend=False)

    col2.plotly_chart(
        fig,
        # config={'staticPlot': True}
    )
    
    # Gráfico de pessoas por Idade ------------------------------------------------
    
    # Filtra dados vazios para não distorcer o gráfico e faz uma cópia segura
    df_idade = df_pessoas_filtrado[df_pessoas_filtrado['Idade'] != ""].copy()
    
    # Garante que a coluna é numérica
    df_idade['Idade'] = pd.to_numeric(df_idade['Idade'])

    # Define o tamanho da faixa etária (ex: 5 em 5 anos)
    tamanho_faixa = 5

    # Cria uma coluna com a idade base do grupo (Ex: 24 vira 20; 26 vira 25)
    df_idade['Base Faixa'] = (df_idade['Idade'] // tamanho_faixa) * tamanho_faixa
    
    df_idade = df_idade.dropna(subset=['Base Faixa'])

    # Cria o texto do intervalo sem sobreposição (Ex: "20 a 24 anos")
    df_idade['Faixa Etária'] = df_idade['Base Faixa'].apply(
        lambda x: f"{int(x)} a {int(x) + tamanho_faixa - 1} anos" if pd.notna(x) else None
    )

    # Agrupa contando quantas pessoas existem em cada faixa
    resumo_idade = df_idade.groupby(['Base Faixa', 'Faixa Etária']).size().reset_index(name='Quantidade')
    
    # Ordena do menor intervalo para o maior
    resumo_idade = resumo_idade.sort_values(by='Base Faixa')

    # Plota como gráfico de barras usando as faixas criadas
    fig_idade = px.bar(
        resumo_idade,
        x='Faixa Etária',
        y='Quantidade',
        color='Base Faixa',
        text='Quantidade',
        title='Distribuição por Idade',
        labels={'Faixa Etária': '', 'Quantidade': ''},
        color_continuous_scale=px.colors.sequential.Blues[3:]
    )

    # Remove legenda de cor (opcional, geralmente fica mais limpo)
    fig_idade.update_coloraxes(showscale=False)

    # Formatação igual aos outros gráficos
    fig_idade.update_traces(textposition='outside')
    fig_idade.update_yaxes(showticklabels=False)
    fig_idade.update_yaxes(range=[0, resumo_idade['Quantidade'].max() * 1.15])
    fig_idade.update_layout(
        showlegend=False,
        bargap=0.1
    )

    # Exibe no col1
    col1.plotly_chart(
        fig_idade,
        config={'staticPlot': False}
    )

if set(st.session_state.tipo_usuario) & {"admin", "coordenador(a)", "gestao_pessoas"}:
    
    #  ABA CONTRATOS ---------------------------------------------------------------------------------------
    with aba_contratos:

        

        # Função para calcular dias restantes
        def dias_restantes(data_fim):
            if data_fim:
                return (data_fim - datetime.date.today()).days
            return None

        # ----------------- CONTRATOS A VENCER (90 DIAS) -----------------
        contratos_90_dias = []

        for p in dados_pessoas:
            if p.get("status") != "ativo":
                continue
            
            contratos_exibir = contratos_para_aba_contratos(p.get("contratos", []))

            for contrato in contratos_exibir:
                data_fim = parse_date(contrato.get("data_fim"))
                if data_fim and dias_restantes(data_fim) <= 90:
                    contratos_90_dias.append({
                        "pessoa": p,
                        "contrato": contrato,
                        "dias_restantes": dias_restantes(data_fim)
                    })


        # -------------------- Renderizar lista de contratos --------------------

        if not contratos_90_dias:
            st.write('')
            st.markdown('<h3 style="font-size: 1.5em;">Não há contratos com vencimento nos próximos 90 dias</h3>', unsafe_allow_html=True)
            st.write('')
            st.write('')
            st.write('')
        else:
            
            st.write('')
            st.markdown('<h3 style="font-size: 1.5em;">Contratos com vencimento nos próximos 90 dias:</h3>', unsafe_allow_html=True)
            st.write('')
            st.write('')
            st.write('')

            for item in contratos_90_dias:

                

                col1, col2, col3 = st.columns([1, 1, 3])

                pessoa = item["pessoa"]
                contrato = item["contrato"]

                col1.write(f"**{pessoa.get('nome_completo', 'Sem nome')}**")

                col2.write(f"**Data de fim:** {contrato.get('data_fim', '')}")
                col2.write(f"**Data de início:** {contrato.get('data_inicio', '')}")

                projetos_ids = contrato.get("projeto_pagador", [])
                col3.write('**Projeto:**')
                if not projetos_ids:
                    col3.write("O projeto pagador não foi informado")
                else:
                    for projeto_id in projetos_ids:
                        projeto = next(
                            (p for p in dados_projetos_ispn if p["_id"] == projeto_id),
                            None
                        )
                        if projeto:
                            col3.write(f"{projeto.get('sigla', '')} - {projeto.get('nome_do_projeto', '')}")
                        else:
                            col3.write(f"Projeto não encontrado para o ID: {projeto_id}")

                if contrato.get("anotacoes_contrato"):
                    col3.write("**Anotações:**")
                    col3.write(contrato["anotacoes_contrato"])

                st.divider()

        # -------------------- Preparar e renderizar gráfico de timeline --------------------

        st.write('')
        st.markdown('<h3 style="font-size: 1.5em;">Cronograma dos contratos</h3>', unsafe_allow_html=True)

        lista_tratada = []

        for pessoa in dados_pessoas:
            if pessoa.get("status") != "ativo":
                continue

            nome = pessoa.get("nome_completo", "Sem nome")
            contratos = pessoa.get("contratos", [])
            recurso_garantido = parse_date(pessoa.get("recurso_garantido_ate"))

            contratos_exibir = contratos_para_aba_contratos(contratos)

            contratos_validos = []

            # Primeiro: coletar contratos válidos
            for idx, contrato in enumerate(contratos_exibir):
                data_inicio = parse_date(contrato.get("data_inicio"))
                data_fim = parse_date(contrato.get("data_fim"))

                if not (data_inicio and data_fim):
                    continue

                contratos_validos.append({
                    "idx": idx,
                    "contrato": contrato,
                    "data_inicio": data_inicio,
                    "data_fim": data_fim
                })

            if not contratos_validos:
                continue

            # Descobre qual contrato termina mais tarde
            maior_data_fim = max(c["data_fim"] for c in contratos_validos)

            for item in contratos_validos:
                idx = item["idx"]
                contrato = item["contrato"]
                data_inicio = item["data_inicio"]
                data_fim = item["data_fim"]

                projetos_ids = contrato.get("projeto_pagador", [])
                siglas = []

                for pid in projetos_ids:
                    projeto = next(
                        (p for p in dados_projetos_ispn if p["_id"] == pid),
                        None
                    )
                    if projeto and projeto.get("sigla"):
                        siglas.append(projeto["sigla"])

                sigla_projeto = " | ".join(siglas[:2])
                if len(siglas) > 2:
                    sigla_projeto += " +"

                nome_linha = f"{nome}__{idx}"

                # barra azul do contrato
                lista_tratada.append({
                    "Nome": nome,
                    "Nome_Linha": nome_linha,
                    "Inicio": data_inicio,
                    "Fim": data_fim,
                    "Dias restantes": dias_restantes(data_fim),
                    "Tipo": "contrato",
                    "Texto": sigla_projeto
                })

                # barra cinza apenas no contrato com maior data final
                if (
                    recurso_garantido
                    and recurso_garantido > data_fim
                    and data_fim == maior_data_fim
                ):
                    lista_tratada.append({
                        "Nome": nome,
                        "Nome_Linha": nome_linha,
                        "Inicio": data_fim,
                        "Fim": recurso_garantido,
                        "Dias restantes": None,
                        "Tipo": "recurso_garantido",
                        "Texto": "Recurso garantido"
                    })

        if lista_tratada:

            df_equipe = pd.DataFrame(lista_tratada)

            df_equipe["Hover"] = df_equipe.apply(
                lambda row: (
                    f"<b>{row['Nome']}</b><br>"
                    f"Recurso garantido até: {row['Fim'].strftime('%d/%m/%Y')}"
                    if row["Tipo"] == "recurso_garantido"
                    else
                    f"<b>{row['Nome']}</b><br>"
                    f"Início: {row['Inicio'].strftime('%d/%m/%Y')}<br>"
                    f"Fim: {row['Fim'].strftime('%d/%m/%Y')}<br>"
                    f"{row['Texto']}"
                ),
                axis=1
            )

            def definir_cor(row):
                if row["Tipo"] == "recurso_garantido":
                    return "rgba(180,180,180,0.6)"

                if row["Dias restantes"] is not None and row["Dias restantes"] < 90:
                    return "rgba(255,0,0,0.65)"

                return "rgba(76,120,168,0.75)"

            df_equipe["Cor"] = df_equipe.apply(definir_cor, axis=1)

            ordem_nomes = (
                df_equipe.groupby("Nome")["Fim"]
                .max()
                .sort_values(ascending=True)
                .index
                .tolist()
            )

            ordem_linhas = []

            for nome in ordem_nomes:
                linhas = df_equipe[df_equipe["Nome"] == nome]["Nome_Linha"].tolist()
                ordem_linhas.extend(linhas)

            altura = max(500, len(ordem_linhas) * 28)

            fig = px.timeline(
                df_equipe,
                x_start="Inicio",
                x_end="Fim",
                y="Nome_Linha",
                color="Cor",
                color_discrete_map="identity",
                custom_data=["Hover"],
                text="Texto",
                height=altura
            )

            fig.update_traces(
                hovertemplate="%{customdata[0]}<extra></extra>",
                textposition="inside",
                insidetextanchor="middle",
                textfont=dict(size=11, color="black")
            )

            fig.update_yaxes(
                categoryorder="array",
                categoryarray=ordem_linhas,
                autorange="reversed",
                tickmode="array",
                tickvals=ordem_linhas,
                ticktext=[
                    linha.split("__")[0] if linha.endswith("__0") else ""
                    for linha in ordem_linhas
                ]
            )

            fig.update_xaxes(
                dtick="M6",
                tickformat="%b/%Y",
                showgrid=True,
                gridcolor="rgba(211,211,211,0.35)"
            )

            hoje = pd.Timestamp(datetime.date.today())

            fig.add_vline(
                x=hoje,
                line_width=1,
                line_dash="dash",
                line_color="gray"
            )

            fig.update_layout(
                yaxis_title=None,
                xaxis_title=None,
                showlegend=False,
                bargap=0.25
            )

            st.plotly_chart(fig, width="stretch")

        else:
            st.caption("Nenhum contrato válido encontrado.")


    # # ABA REAJUSTES ---------------------------------------------------------------------------------------------------
    # with aba_reajustes:

    #         mes_atual_str = meses_pt[datetime.date.today().month - 1]

    #         st.markdown(f'<h3 style="font-size: 1.5em;">Contratos com reajuste em {mes_atual_str}:</h3>', unsafe_allow_html=True)
    #         st.write(f"")
    #         st.write(f"")

    #         encontrados = False  # Flag para saber se achou algum contrato

    #         for pessoa in dados_pessoas:
    #             nome = pessoa.get("nome_completo", "Sem nome")
    #             contratos = pessoa.get("contratos", [])

    #             for contrato in contratos_reajuste:
    #                 projetos_ids = contrato.get("projeto_pagador", [])
    #                 if projetos_ids:
    #                     for projeto_id in projetos_ids:
    #                         projeto = next(
    #                             (p for p in dados_projetos_ispn if p["_id"] == projeto_id),
    #                             None
    #                         )
    #                         if projeto:
    #                             st.write(f"**{nome}** - {projeto.get('sigla', projeto.get('nome_do_projeto',''))}")
    #                             encontrados = True
    #                 else:
    #                     st.write(f"**{nome}** - Projeto pagador não informado")
    #                     encontrados = True

    #         if not encontrados:
    #             st.caption("Nenhum contrato com reajuste no mês atual.")


# ABA ANIVERSARIANTES ---------------------------------------------------------------------------------------------------
with aba_aniversariantes:

    st.write("")

    # Inicializa mês selecionado
    if "mes_aniversariantes" not in st.session_state:
        st.session_state.mes_aniversariantes = datetime.date.today().month

    # Funções de navegação
    def voltar_mes():
        if st.session_state.mes_aniversariantes == 1:
            st.session_state.mes_aniversariantes = 12
        else:
            st.session_state.mes_aniversariantes -= 1

    def avancar_mes():
        if st.session_state.mes_aniversariantes == 12:
            st.session_state.mes_aniversariantes = 1
        else:
            st.session_state.mes_aniversariantes += 1

    # Cabeçalho
    col_voltar, col_titulo, col_avancar = st.columns([1, 4, 1])

    with col_voltar:
        st.button(
            "◀",
            use_container_width=True,
            key="mes_aniv_voltar",
            on_click=voltar_mes
        )

    with col_titulo:
        st.markdown(
            f"""
            <h3 style="font-size: 1.5em; text-align: center;">
                Aniversariantes de {meses_pt[st.session_state.mes_aniversariantes - 1]}
            </h3>
            """,
            unsafe_allow_html=True
        )

    with col_avancar:
        st.button(
            "▶",
            use_container_width=True,
            key="mes_aniv_avancar",
            on_click=avancar_mes
        )

    st.divider()

    df_aniversariantes = df_pessoas.copy()

    # Converter datas
    df_aniversariantes["data_nascimento_datetime"] = pd.to_datetime(
        df_aniversariantes["Data de nascimento"],
        format="%d/%m/%Y",
        errors="coerce"
    )

    # Remove inválidos
    df_aniversariantes = df_aniversariantes.dropna(
        subset=["data_nascimento_datetime"]
    )

    # Filtrar mês selecionado
    df_aniversariantes = df_aniversariantes[
        df_aniversariantes["data_nascimento_datetime"].dt.month
        == st.session_state.mes_aniversariantes
    ]

    # Ordenar pelo dia do mês (ignorando ano)
    df_aniversariantes["dia_aniversario"] = (
        df_aniversariantes["data_nascimento_datetime"].dt.day
    )

    df_aniversariantes = df_aniversariantes.sort_values(
        by="dia_aniversario"
    )

    # Centralização
    col_esq, col_centro, col_dir = st.columns([2, 3, 2])

    with col_centro:
        with st.container(border=False):

            if df_aniversariantes.empty:
                st.caption("Nenhum aniversariante encontrado neste mês.")
            else:
                for _, pessoa in df_aniversariantes.iterrows():
                    nome = pessoa["Nome"] if pd.notna(pessoa["Nome"]) else "Sem nome"
                    data_nascimento = pessoa["data_nascimento_datetime"]

                    st.markdown(
                        f"""
                        <div style="
                            text-align: center;
                            padding: 8px 0;
                            font-size: 1rem;
                        ">
                            <strong>{nome}</strong> - {data_nascimento.strftime('%d/%m')}
                        </div>
                        """,
                        unsafe_allow_html=True
                    )





######################################################################################################
# ABA VISITANTES
######################################################################################################

######################################################################################################
# DIÁLOGO - CONVIDAR VISITANTE
######################################################################################################

@st.dialog("Convidar visitante")
def dialog_convidar_visitante():

    with st.form("form_convidar_visitante", border=False):

        nome_visitante = st.text_input(
            "Nome do(a) visitante:"
        )

        email_visitante = st.text_input(
            "E-mail:"
        )

        data_expiracao = st.date_input(
            "Data de expiração do acesso: *(lógica ainda não implementada)*",
            value=None,
            format="DD/MM/YYYY"
        )

        paginas_selecionadas = st.multiselect(
            "Páginas que o visitante poderá acessar:",
            paginas_disponiveis
        )

        st.write("")

        if st.form_submit_button("Convidar visitante", type="secondary", icon=":material/person_add:"):

            with st.spinner('Aguarde...'):

                # Validação do nome
                if not nome_visitante.strip():

                    st.error("Informe o nome do visitante.")
                    return

                # Validação do e-mail
                if not email_visitante.strip():

                    st.error("Informe o e-mail do visitante.")
                    return

                # Validação da data
                if data_expiracao is None:

                    st.error("Informe a data de expiração do acesso.")
                    return

                # Validação das páginas
                if not paginas_selecionadas:

                    st.error("Selecione pelo menos uma página para o visitante.")
                    return

                # Converte data para string no formato dd/mm/yyyy
                data_expiracao_str = data_expiracao.strftime("%d/%m/%Y")

                # Documento a ser salvo no MongoDB
                novo_visitante = {
                    "nome_completo": nome_visitante,
                    "e_mail": email_visitante,
                    "tipo de usuário": "visitante",
                    "status": "ativo",
                    "data_expiracao_acesso": data_expiracao_str,
                    "paginas_permitidas": paginas_selecionadas
                }


                pessoas.insert_one(novo_visitante)

                # Envia e-mail de convite
                email_enviado = enviar_email_convite_visitante(
                    email_visitante,
                    nome_visitante
                )

                if email_enviado:

                    st.success("Visitante convidado e e-mail de convite enviado com sucesso.", icon=":material/check:")

                else:

                    st.warning("Visitante convidado, mas houve erro ao enviar o e-mail.")

                time.sleep(3)

                st.rerun()





######################################################################################################
# DIÁLOGO - REMOVER VISITANTE
######################################################################################################

@st.dialog("Remover acesso do visitante")
def dialog_remover_visitante(id_visitante, nome_visitante):

    st.write(f"Deseja realmente remover o acesso de **{nome_visitante}**?")

    st.write('')

    with st.container(horizontal=True):


        if st.button("Cancelar"):

            st.rerun()

        if st.button("Confirmar remoção", type="primary"):

            pessoas.delete_one({"_id": id_visitante})

            st.success("Acesso removido com sucesso.", icon=":material/check:")

            time.sleep(3)

            st.rerun()




if set(st.session_state.tipo_usuario) & {"admin", "coordenador(a)", "gestao_pessoas"}:



    with aba_visitantes:

        st.subheader("Controle de acesso de visitantes")

        st.write('')

        cols = st.columns([1,5])

        cols[0].button(
            "Convidar visitante",
            icon=":material/person_add:",
            on_click=dialog_convidar_visitante
        )

        st.write('')

        ##################################################################################################
        # CABEÇALHO DA TABELA
        ##################################################################################################

        cols = st.columns([2, 2, 5, 2, 2])

        cols[0].markdown("**Nome**")
        cols[1].markdown("**E-mail**")
        cols[2].markdown("**Páginas permitidas**")
        cols[3].markdown("**Data de expiração**")
        cols[4].markdown("**Ações**")

        st.write('')

        # Busca usuários marcados como visitante
        visitantes = list(
            pessoas.find({
                "tipo de usuário": {"$regex": "visitante", "$options": "i"}
            })
        )

        # Caso não existam visitantes cadastrados
        if not visitantes:

            st.caption("Nenhum visitante cadastrado.")

        else:

            for visitante in visitantes:

                cols = st.columns([2, 2, 5, 2, 2], gap="medium")

                # Nome do visitante
                cols[0].write(
                    visitante.get("nome_completo", "")
                )

                # Email do visitante
                cols[1].write(
                    visitante.get("e_mail", "")
                )

                # Recupera páginas atualmente permitidas
                paginas_atuais = visitante.get("paginas_permitidas", [])

                # Multiselect de páginas
                paginas_selecionadas = cols[2].multiselect(
                    "Páginas permitidas (serão exibidas nessa ordem)",
                    paginas_disponiveis,
                    default=paginas_atuais,
                    key=f"visitante_{visitante['_id']}"
                )

                # Data de expiração
                cols[3].write(
                    visitante.get("data_expiracao_acesso", "")
                )

                # Atualiza permissões caso haja alteração
                if paginas_selecionadas != paginas_atuais:

                    pessoas.update_one(
                        {"_id": visitante["_id"]},
                        {"$set": {"paginas_permitidas": paginas_selecionadas}}
                    )

                    st.success(
                        f"Permissões atualizadas para {visitante.get('nome_completo','')}"
                    )

                    time.sleep(3)
                    st.rerun()

                # Botão remover acesso
                if cols[4].button(
                    "Remover acesso",
                    key=f"remover_{visitante['_id']}",
                    icon=":material/delete:",
                    type="tertiary"
                ):

                    dialog_remover_visitante(
                        visitante["_id"],
                        visitante.get("nome_completo","")
                    )

                st.divider()



import streamlit as st
import pandas as pd 
import datetime
import time
from funcoes_auxiliares import conectar_mongo_portal_ispn
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


# Configura a página do Streamlit para layout mais amplo
st.set_page_config(layout="wide")

# Exibe o logo do ISPN na página
st.logo("images/logo_ISPN_horizontal_ass.png", size='large')

# Cabeçalho da página
st.header("Meu Perfil")
st.write('')  


######################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
######################################################################################################


# Conecta no banco MongoDB usando função auxiliar
db = conectar_mongo_portal_ispn()

pessoas = db["pessoas"]  
programas_areas = db["programas_areas"]
projetos_ispn = db["projetos_ispn"]
estatistica = db["estatistica"]


###########################################################################################################
# CONTADOR DE ACESSOS À PÁGINA
###########################################################################################################


PAGINA_ID = "pagina_meu_perfil"
nome_pagina = "Meu Perfil"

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
# FUNÇÕES
######################################################################################################


def linha(label, valor, col_label=2, col_valor=4):
    with st.container():
        c1, c2 = st.columns([col_label, col_valor])
        c1.markdown(f"**{label}**")
        c2.markdown(mostrar(valor))


def mostrar(valor):
    return valor if valor not in [None, "", []] else "—"


def obter_valor_aninhado(doc, campo):
    """
    Permite comparar campos simples e aninhados, ex:
    banco.nome_banco
    """
    partes = campo.split(".")
    valor = doc
    for p in partes:
        if isinstance(valor, dict):
            valor = valor.get(p)
        else:
            return None
    return valor


def detectar_alteracoes(doc_antigo, update_dict, labels_campos):
    """
    Retorna lista de alterações:
    [
        {
            "campo": "Telefone",
            "antes": "xx",
            "depois": "yy"
        }
    ]
    """
    alteracoes = []

    for campo, novo_valor in update_dict.items():
        valor_antigo = obter_valor_aninhado(doc_antigo, campo)

        # Normaliza None / vazio
        if valor_antigo in ["", None]:
            valor_antigo = None
        if novo_valor in ["", None]:
            novo_valor = None

        if valor_antigo != novo_valor:
            alteracoes.append({
                "campo": labels_campos.get(campo, campo),
                "antes": valor_antigo if valor_antigo is not None else "—",
                "depois": novo_valor if novo_valor is not None else "—"
            })

    return alteracoes


def flatten_banco(prefixo, banco_dict):
    return {
        f"{prefixo}.nome_banco": banco_dict.get("nome_banco"),
        f"{prefixo}.agencia": banco_dict.get("agencia"),
        f"{prefixo}.conta": banco_dict.get("conta"),
        f"{prefixo}.tipo_conta": banco_dict.get("tipo_conta"),
    }


def emails_gestao_pessoas(dados_pessoas):
    return [
        p.get("e_mail")
        for p in dados_pessoas
        if p.get("tipo de usuário") == "gestao_pessoas" and p.get("e_mail")
    ]


def enviar_email(destinatarios, assunto, corpo):
    if not destinatarios:
        return

    # Dados de autenticação do secrets.toml
    remetente = st.secrets["senhas"]["endereco_email"]
    senha = st.secrets["senhas"]["senha_email"]

    # Cria a mensagem MIME
    msg = MIMEText(corpo, "html", "utf-8")
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = ", ".join(destinatarios)

    # Tenta enviar via SMTP SSL
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remetente, senha)
            server.sendmail(remetente, destinatarios, msg.as_string())

        return True
    
    except Exception as e:
        st.error(f"Erro ao enviar e-mail: {e}")
        return False


# Função auxiliar para evitar repetição
def exibir_banco(prefixo, banco_dict):
    """
    Exibe os dados do banco com prefixo (PF/PJ) no modo de visualização.
    Caso os campos estejam vazios, exibe "-".
    """
    banco_dict = banco_dict or {}

    sufixo = f" ({prefixo})" if prefixo else ""

    linha(f"Banco{sufixo}:", banco_dict.get("nome_banco"))
    linha(f"Agência{sufixo}:", banco_dict.get("agencia"))
    linha(f"Tipo de conta{sufixo}:", banco_dict.get("tipo_conta"))
    linha(f"Número da conta{sufixo}:", banco_dict.get("conta"))


def input_banco(prefixo, banco_dict):
        """
        Cria inputs de banco com prefixo no label e retorna os valores.
        prefixo: "" | "PF" | "PJ"
        """
        banco_dict = banco_dict or {}

        sufixo = f" ({prefixo})" if prefixo else ""

        nome_banco = st.text_input(f"Banco{sufixo}", value=banco_dict.get("nome_banco", ""))
        agencia = st.text_input(f"Agência{sufixo}", value=banco_dict.get("agencia", ""))

        tipo_conta_atual = banco_dict.get("tipo_conta", "")
        opcoes_conta = ["", "Conta Corrente", "Conta Poupança", "Conta Salário"]
        index_conta = opcoes_conta.index(tipo_conta_atual) if tipo_conta_atual in opcoes_conta else 0

        tipo_conta = st.selectbox(
            f"Tipo de conta{sufixo}",
            options=opcoes_conta,
            index=index_conta,
            key=f"tipo_conta_{prefixo or 'pf_unico'}"
        )

        conta = st.text_input(f"Número da conta{sufixo}", value=banco_dict.get("conta", ""))

        return {
            "nome_banco": nome_banco,
            "agencia": agencia,
            "conta": conta,
            "tipo_conta": tipo_conta
        }
        

######################################################################################################
# TRATAMENTO DOS DADOS
######################################################################################################


# Carrega todos os documentos das coleções
dados_pessoas = list(pessoas.find())
dados_programas = list(programas_areas.find())
dados_projetos_ispn = list(projetos_ispn.find())

labels_campos = {
    "nome_completo": "Nome completo",
    "telefone": "Telefone",
    "e_mail": "E-mail",
    "CPF": "CPF",
    "RG": "RG",
    "id_genero": "Identidade de gênero",
    "raca": "Raça",
    "data_nascimento": "Data de nascimento",
    "escolaridade": "Escolaridade",
    "banco_pf.nome_banco": "Banco PF",
    "banco_pf.agencia": "Agência PF",
    "banco_pf.conta": "Conta PF",
    "banco_pf.tipo_conta": "Tipo de conta PF",
    "banco_pj.nome_banco": "Banco PJ",
    "banco_pj.agencia": "Agência PJ",
    "banco_pj.conta": "Conta PJ",
    "banco_pj.tipo_conta": "Tipo de conta PJ",
    "cnpj": "CNPJ",
    "nome_empresa": "Nome da empresa"
}

# PESSOA

# Buscar a pessoa logada
pessoa_logada = next(
    (p for p in dados_pessoas if str(p["_id"]) == str(st.session_state.get("id_usuario"))),
    None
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
nome_para_id_projeto = {
    p.get("nome_do_projeto"): p["_id"]   # <<< sem str()
    for p in dados_projetos_ispn
    if p.get("nome_do_projeto") and "_id" in p
}

# id (ObjectId) -> nome
id_para_nome_projeto = {
    p["_id"]: p.get("nome_do_projeto", "")
    for p in dados_projetos_ispn
    if "_id" in p
}

lista_programas_areas = sorted(nome_para_id_programa.keys())

# PROJETOS
# Filtra só os projetos em que a sigla não está vazia
dados_projetos_ispn = [projeto for projeto in dados_projetos_ispn if projeto["sigla"] != ""]




######################################################################################################
# MAIN
######################################################################################################


if pessoa_logada:
    aba_info, aba_contratos, aba_previdencia, aba_ferias = st.tabs(
        [":material/info: Informações gerais", ":material/contract: Contratos", ":material/finance_mode: Previdência", ":material/beach_access: Minhas férias"]
    )



    # ============ ABA INFORMAÇÕES GERAIS ============
    with aba_info:

        # st.write('')

        # Toggle de editar --------
        st.subheader("Informações gerais")
        with st.container(horizontal=True, horizontal_alignment="right"):
        
            editar = st.toggle(":material/edit: Editar informações", key="editar_perfil")

        st.write('')



        # ---------------- MODO SOMENTE LEITURA ----------------
        if not editar:

            col1, col2, col3 = st.columns(3, gap="large")

            # ======================
            # COLUNA 1 – DADOS PESSOAIS
            # ======================
            
            with col1:
                linha("Nome completo:", pessoa_logada.get("nome_completo"))
                linha("Data de nascimento:", pessoa_logada.get("data_nascimento"))
                linha("CPF:", pessoa_logada.get("CPF"))
                linha("RG:", pessoa_logada.get("RG"))
                linha("Identidade de gênero:", pessoa_logada.get("id_genero"))
                linha("Raça:", pessoa_logada.get("raca"))
                linha("Escolaridade:", pessoa_logada.get("escolaridade"))
                linha("Telefone:", pessoa_logada.get("telefone"))
                linha("E-mail:", pessoa_logada.get("e_mail"))


            # ======================
            # COLUNA 2 – DADOS BANCÁRIOS
            # ======================
            
            with col2:
                tipo = pessoa_logada.get("tipo_contratacao")

                # ======================
                # PF → banco único
                # ======================
                if tipo not in ["PJ1", "PJ2"]:
                    banco = pessoa_logada.get("banco") or {}
                    exibir_banco("", banco)
                    
                # ======================
                # PJ → dois bancos
                # ======================
                else:
                    banco_pf = pessoa_logada.get("banco_pf") or {}
                    banco_pj = pessoa_logada.get("banco_pj") or {}

                    exibir_banco("PF", banco_pf)
                    exibir_banco("PJ", banco_pj)


            # ======================
            # COLUNA 3 – DADOS PROFISSIONAIS
            # ======================
            
            with col3:
                linha("Escritório:", pessoa_logada.get("escritorio"))
                linha("Cargo:", pessoa_logada.get("cargo"))

                # Programa / Área
                programas = pessoa_logada.get("programa_area", [])
                nomes_programas = [
                    id_para_nome_programa.get(pid, "")
                    for pid in programas
                    if pid in id_para_nome_programa
                ]
                linha("Programa / Área:", ", ".join(nomes_programas))

                # Coordenador
                coord_atual = next(
                    (c for c in dados_pessoas if str(c["_id"]) == str(pessoa_logada.get("coordenador"))),
                    None
                )
                linha("Coordenador:", coord_atual.get("nome_completo") if coord_atual else None)

                linha("Tipo de contratação:", pessoa_logada.get("tipo_contratacao"))

                # Campos extras se PJ
                if pessoa_logada.get("tipo_contratacao") in ["PJ1", "PJ2"]:
                    linha("CNPJ:", pessoa_logada.get("cnpj"))
                    linha("Nome da empresa:", pessoa_logada.get("nome_empresa"))
                    

        # ---------------- MODO EDIÇÃO ----------------
        else:

            with st.form("form_edicao_dados_pessoais", border=False):

                col1, col2, col3 = st.columns(3, gap="large")

                # Coluna 1 – Pessoais
                with col1:
                    nome = st.text_input("Nome completo", value=pessoa_logada.get("nome_completo", ""))

                    data_nascimento_str = pessoa_logada.get("data_nascimento", "")
                    data_nascimento_val = datetime.datetime.strptime(data_nascimento_str, "%d/%m/%Y").date() if data_nascimento_str else None
                    data_nascimento = st.date_input("Data de nascimento", value=data_nascimento_val, format="DD/MM/YYYY")

                    cpf = st.text_input("CPF", value=pessoa_logada.get("CPF", ""))
                    rg = st.text_input("RG", value=pessoa_logada.get("RG", ""))

                    lista_generos = ['', 'Mulher cisgênero', 'Mulher transgênero', 'Homem cisgênero', 'Homem transgênero', 'Travesti', 'Pessoa não-binária', 'Prefiro não responder', 'Outro']

                    # Recupera a identidade de gênero registrada na chave
                    valor_genero = pessoa_logada.get("id_genero", "")

                    genero_index = lista_generos.index(valor_genero) if valor_genero in lista_generos else 0


                    genero = st.selectbox(
                        "Identidade de gênero", 
                        lista_generos, 
                        index=genero_index,
                        help=(
                            "**Mulher cisgênero:** pessoa que se identifica como mulher e que foi designada do gênero feminino ao nascer.\n\n"
                            "**Mulher transgênero:** pessoa que se identifica como mulher e que foi designada do gênero masculino ao nascer.\n\n"
                            "**Homem cisgênero:** pessoa que se identifica como homem e que foi designada do gênero masculino ao nascer.\n\n"
                            "**Homem transgênero:** pessoa que se identifica como homem e que foi designada do gênero feminino ao nascer.\n\n"
                            "**Travesti:** identidade de gênero de pessoas que vivenciam o feminino e se reconhecem como travestis, independentemente de se identificarem também como mulheres. Não é sinônimo de mulher trans.\n\n"
                            "**Pessoa não-binária:** pessoa cuja identidade de gênero não se limita às categorias 'homem' ou 'mulher'. Pode se identificar com ambas, com nenhuma, ou transitar entre elas (inclui, por exemplo, agênero, gênero fluido e outras autodefinições).\n\n"
                            "**Prefiro não responder:** opção de não declarar a identidade de gênero\n\n"
                        )                        
                    )

                    lista_raca = ["Amarelo", "Branco", "Índigena", "Pardo", "Preto", ""]
                    valor_raca = pessoa_logada.get("raca", "")
                    index_raca = lista_raca.index(valor_raca) if valor_raca in lista_raca else 0
                    raca = st.selectbox("Raça", lista_raca, index=index_raca)

                    lista_escolaridade = ["Ensino fundamental", "Ensino médio", "Curso técnico", "Graduação", "Pós-graduação", "Mestrado", "Doutorado", ""]
                    valor_escolaridade = pessoa_logada.get("escolaridade", "")
                    index_escolaridade = lista_escolaridade.index(valor_escolaridade) if valor_escolaridade in lista_escolaridade else 0
                    escolaridade = st.selectbox("Escolaridade", lista_escolaridade, index=index_escolaridade)

                    telefone = st.text_input("Telefone", value=pessoa_logada.get("telefone", ""))
                    email = st.text_input("E-mail", value=pessoa_logada.get("e_mail", ""))

                # Coluna 2 – Dados bancários
                with col2:
                    
                    tipo = pessoa_logada.get("tipo_contratacao")
                    
                    # ======================
                    # PF → banco único
                    # ======================
                    if tipo not in ["PJ1", "PJ2"]:

                        banco_atual = pessoa_logada.get("banco") or {}
                        banco_editado = input_banco("", banco_atual)

                    # ======================
                    # PJ → dois bancos
                    # ======================
                    else:

                        banco_pf_atual = pessoa_logada.get("banco_pf") or pessoa_logada.get("banco") or {}
                        banco_pj_atual = pessoa_logada.get("banco_pj") or {}

                        banco_pf_editado = input_banco("PF", banco_pf_atual)
                        banco_pj_editado = input_banco("PJ", banco_pj_atual)
                        
                # Coluna 3 – Profissionais
                with col3:
                    lista_escritorio = ["Brasília", "Santa Inês", ""]
                    valor_escritorio = pessoa_logada.get("escritorio", "")
                    index_escritorio = lista_escritorio.index(valor_escritorio) if valor_escritorio in lista_escritorio else 0
                    escritorio = st.selectbox("Escritório", lista_escritorio, index=index_escritorio, disabled=True)

                    cargo = st.text_input("Cargo", value=pessoa_logada.get("cargo", ""), disabled=True)

                    # Lista de ObjectIds já salvos
                    programas_ids = pessoa_logada.get("programa_area", [])

                    # Converte IDs -> nomes para valor padrão do multiselect
                    programas_nomes_atuais = [
                        id_para_nome_programa.get(pid, "")
                        for pid in programas_ids
                        if pid in id_para_nome_programa
                    ]

                    # Multiselect
                    programas_selecionados = st.multiselect(
                        "Programa / Área",
                        options=sorted(nome_para_id_programa.keys()),
                        default=programas_nomes_atuais,
                        disabled=True
                    )

                    coordenador_atual_id = pessoa_logada.get("coordenador")
                    coord_atual = next((c for c in dados_pessoas if str(c["_id"]) == str(coordenador_atual_id)), None)
                    nome_coordenador_default = coord_atual['nome_completo'] if coord_atual else ""
                    nome_coordenador = st.text_input("Coordenador", value=nome_coordenador_default, disabled=True)

                    tipo_contratacao = st.text_input("Tipo de contratação", value=pessoa_logada.get("tipo_contratacao", ""), disabled=True)

                    # Campos extras se PJ
                    if tipo_contratacao in ["PJ1", "PJ2"]:
                        cnpj = st.text_input("CNPJ", value=pessoa_logada.get("cnpj", ""), disabled=True)
                        nome_empresa = st.text_input("Nome da empresa", value=pessoa_logada.get("nome_empresa", ""), disabled=True)

                # Prepara o dicionário de atualização
                update_dict = {
                    "tipo_contratacao": tipo_contratacao,
                    "nome_completo": nome,
                    "telefone": telefone,
                    "e_mail": email,
                    "CPF": cpf,
                    "RG": rg,
                    "id_genero": genero,
                    "raca": raca,
                    "data_nascimento": data_nascimento.strftime("%d/%m/%Y") if data_nascimento else None,
                    "escolaridade": escolaridade,
                    "cargo": cargo,
                    "escritorio": escritorio,
                }
                
                # ======================
                # BANCOS
                # ======================
                if tipo_contratacao not in ["PJ1", "PJ2"]:
                    update_dict_flat = flatten_banco("banco", banco_editado)
                else:
                    update_dict_flat = {
                        **flatten_banco("banco_pf", banco_pf_editado),
                        **flatten_banco("banco_pj", banco_pj_editado),
                    }

                update_dict_completo = {**update_dict, **update_dict_flat}

                # Botão de salvar as alterações
                st.write('')
                st.write('')

                st.caption("Ao salvar as alterações, será enviado um e-mail de notificação para o DP.")

                salvar = st.form_submit_button(
                    "Salvar alterações",
                    type="primary",
                    icon=":material/save:"
                )

                if salvar:

                    if tipo_contratacao in ["PJ1", "PJ2"]:
                        update_dict["cnpj"] = cnpj
                        update_dict["nome_empresa"] = nome_empresa

                    # Detecta alterações antes de salvar
                    alteracoes = detectar_alteracoes(
                        pessoa_logada,
                        update_dict_completo,
                        labels_campos
                    )

                    pessoas.update_one(
                        {"_id": pessoa_logada["_id"]},
                        {"$set": update_dict_completo}
                    )

                    # Se houver alterações, envia e-mail
                    if alteracoes:
                        assunto = f"Jataí - Alteração de dados cadastrais de {pessoa_logada.get('nome_completo')}"

                        corpo = f"""
                        <p>{pessoa_logada.get('nome_completo')} fez as seguintes alterações nos seus dados cadastrais:</p>
                        """

                        for i, alt in enumerate(alteracoes, start=1):
                            corpo += f"""
                            <p>
                                <strong>{i}. {alt['campo']}</strong><br>
                                <strong>Antes:</strong> {alt['antes']}<br>
                                <strong>Depois:</strong> {alt['depois']}
                            </p>
                            """

                        destinatarios = emails_gestao_pessoas(dados_pessoas)
                        enviar_email(destinatarios, assunto, corpo)

                    st.success("Alterações salvas com sucesso!", icon=":material/check:")
                    time.sleep(2)
                    st.rerun()


    # ============ ABA CONTRATOS ============
    with aba_contratos:
        st.subheader("Contratos")
        for contrato in pessoa_logada.get("contratos", []):
            with st.container(border=True):

                col1, col2 = st.columns([2,3])

                col1.write(f"**Data início:** {contrato.get('data_inicio','')}")
                col1.write(f"**Data fim:** {contrato.get('data_fim','')}")
                col1.write(f"**Status:** {contrato.get('status_contrato','')}")
                col1.write(f"**Mês reajuste:** {contrato.get('data_reajuste','')}")

                for pid in contrato.get("projeto_pagador", []):
                    proj = next((p for p in dados_projetos_ispn if p["_id"] == pid), None)
                    if proj:
                        col2.write(f"**Projeto pagador:** {proj.get('sigla')} - {proj.get('nome_do_projeto')}")




    # ============ ABA PREVIDÊNCIA ============
    with aba_previdencia:

        st.subheader("Contribuições")
        st.write('')

        # Tratamento dos dados ---------------------------------

        contribs = pessoa_logada.get("previdencia", [])

        if contribs:
            # Transforma em DataFrame
            df_contrib = pd.DataFrame(contribs)

            # Renomeia data
            df_contrib = df_contrib.rename(columns={"data_contribuicao": "data"})

            # Converte para float antes de formatar
            if "valor" in df_contrib.columns:
                df_contrib["valor"] = pd.to_numeric(df_contrib["valor"], errors="coerce")
                
                df_contrib["valor"] = df_contrib["valor"].apply(
                    lambda x: f"R$ {x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                )

            # Remover o indice de df_contrib
            df_contrib = df_contrib.reset_index(drop=True)



            # Interface #########################################

            # Convertendo data para datetime
            df_contrib['data_datetime'] = pd.to_datetime(df_contrib['data'], dayfirst=True)


            # Extrai o ano em uma nova coluna
            df_contrib['ano'] = df_contrib['data_datetime'].dt.year

            # Container horizontal para as tabelas
            container_tabelas = st.container(horizontal=True, gap="medium")


            # Itera pelos anos únicos, em ordem decrescente
            for ano in sorted(df_contrib['ano'].unique(), reverse=True):
                
                # Bota um container wrap para funcionar o alinhamento horizontal
                with container_tabelas.container(width=300):
                
                    st.write(f"**{ano}**")
                    
                    # Filtra pelo ano e ordena pela data
                    df_ano = df_contrib[df_contrib['ano'] == ano].sort_values('data_datetime', ascending=False)
                    
                    # Exibe a tabela sem índice
                    st.dataframe(df_ano.drop(columns=['ano', 'data_datetime']), hide_index=True)





        # Se não achou contribuições
        else:
            st.warning("Não há contribuições registradas")


    # ============ ABA MINHAS FÉRIAS ============
    with aba_ferias:
        st.write('')


        # Função para montar o dataframe de saldo
        def montar_dataframe_saldo_do_ano(ano_selecionado, ano_dados):
            # Obtém os dados do saldo do ano atual
            df_saldos = {  # Monta o dicionário com informações de saldo
                "Saldos": [
                    f"Residual do Ano Anterior ({int(ano_selecionado) - 1})",  # Saldo que ficou do ano anterior
                    "Férias recebidas no ano",  # Saldo atribuído no início do ano atual
                    "Total gozado / agendado",  # Dias de férias já utilizados
                    "Saldo atual"  # Dias de férias ainda disponíveis
                ],
                "Dias": [
                    ano_dados.get("residual_ano_anterior"),  # Valor do saldo residual
                    ano_dados.get("valor_inicial_ano_atual"),  # Valor inicial do saldo no ano
                    ano_dados.get("total_gozado"),  # Quantidade de dias gozados
                    ano_dados.get("saldo_atual")  # Quantidade de dias restantes
                ]
            }

            # Cria um DataFrame com os dados de saldo e o exibe na primeira coluna
            return pd.DataFrame(df_saldos)
        



        colaborador_selecionado = st.session_state.nome

        st.write('')
        st.write(f'Registros de férias e recessos de **{colaborador_selecionado}**')

        # Filtra os dados do colaborador selecionado
        colaborador_dados = next(
            (registro for registro in dados_pessoas if registro["nome_completo"] == colaborador_selecionado),
            None
        )


        if colaborador_dados:

            # Ordena os anos disponíveis nos dados do colaborador, do mais recente para o mais antigo
            anos_disponiveis = sorted(
                colaborador_dados.get("férias", {}).get("anos", {}).keys(),
                reverse=True
            )

            # Itera sobre os anos disponíveis para exibir as informações de saldo e solicitações de cada ano
            for ano in anos_disponiveis:
                
                # Adiciona uma linha divisória para separar os anos exibidos
                # st.divider()
                st.write('')

                st.subheader(ano)  # Exibe o ano como um subtítulo para identificar a seção correspondente

                # Define a estrutura de colunas para layout: coluna 1 (saldo), espaço entre colunas, coluna 2 (solicitações)
                coluna1, espaco_entre, coluna2 = st.columns([12, 1, 30])

                # # Obtém os dados do saldo do ano atual
                ano_dados = colaborador_dados.get("férias", {}).get("anos", {}).get(ano, {})
                # ano_dados = colaborador_dados.get("anos", {}).get(ano, {})

                # Cria um DataFrame com os dados de saldo e o exibe na primeira coluna
                df_saldo = montar_dataframe_saldo_do_ano(ano, ano_dados)
                coluna1.dataframe(df_saldo, hide_index=True)
                
                # Mostrar a_receber
                if ano_dados.get("a_receber"):
                    coluna1.write(f'\\* Na virada do ano receberá {ano_dados.get("a_receber")} dias.')

                # Obtém as solicitações de férias do ano atual
                solicitacoes = ano_dados.get("solicitacoes", [])
                solicitacoes_ano = [  # Cria uma lista formatada com os detalhes das solicitações
                    {
                        "Data do registro": solicitacao.get('data_solicitacao', 'Data não disponível'),  # Data da criação da solicitação
                        # "Data da Solicitação": solicitacao.get('data_solicitacao', 'Data não disponível'),  # Data da criação da solicitação
                        "Período solicitado": solicitacao['lista_de_dias'],  # Lista de dias solicitados
                        # "Dias solicitados": solicitacao['lista_de_dias'],  # Lista de dias solicitados
                        "Total de dias úteis": solicitacao.get('numero_dias_uteis', 'Dias não disponíveis'),  # Total de dias úteis na solicitação
                        "Observações": solicitacao.get('observacoes', 'Nenhuma observação')  # Comentários ou notas da solicitação
                    }
                    for solicitacao in solicitacoes
                ]

                # Cria um DataFrame com os dados das solicitações e o exibe na segunda coluna
                global df_solicitacoes
                df_solicitacoes = pd.DataFrame(solicitacoes_ano)

                if not df_solicitacoes.empty:
                    # Calcula a altura necessária para exibir o DataFrame, baseada no número de linhas
                    altura_df_solicitacoes_individual = ((len(df_solicitacoes) + 1) * 35) + 2
                    # Exibe o DataFrame na segunda coluna com a altura ajustada
                    coluna2.dataframe(df_solicitacoes, hide_index=True, height=altura_df_solicitacoes_individual)
                else:
                    # Mensagem exibida caso não existam solicitações de férias para o ano
                    coluna2.write(f"Não há solicitações de férias para {ano} até o momento.")


import os
import hashlib
from datetime import datetime
import google.generativeai as genai
from flask import Flask, render_template, request, session, redirect, url_for, jsonify

# ============================================================================
# CONFIGURAÇÕES INICIAIS DO SERVIDOR FLASK
# ============================================================================

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.urandom(24)

# ============================================================================
# CONFIGURAÇÕES DA API DO GOOGLE GEMINI (IA)
# ============================================================================

GOOGLE_API_KEY = ""
genai.configure(api_key=GOOGLE_API_KEY)
modelo_gemini = genai.GenerativeModel('gemini-2.5-flash')

# ============================================================================
# DEFINIÇÃO DOS ARQUIVOS DE DADOS
# ============================================================================

NOME_ARQUIVO_CONTEXTO = "banco_dados.txt"
NOME_ARQUIVO_USUARIOS = "usuarios.txt"
NOME_ARQUIVO_DADOS_ALUNOS = "dados_alunos.txt"
NOME_ARQUIVO_HISTORICO = "historico_conversas.txt"


# ============================================================================
# FUNÇÕES AUXILIARES - HISTÓRICO DE CONVERSAS
# ============================================================================

def salvar_conversa(ra, pergunta, resposta):
    """Salva uma conversa no histórico do aluno"""
    try:
        if not os.path.exists(NOME_ARQUIVO_HISTORICO):
            with open(NOME_ARQUIVO_HISTORICO, 'w', encoding='utf-8') as f:
                f.write("# ============================================\n")
                f.write("# HISTÓRICO DE CONVERSAS - UNIHELP\n")
                f.write("# ============================================\n\n")

        with open(NOME_ARQUIVO_HISTORICO, 'a', encoding='utf-8') as f:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            f.write(f"[RA:{ra}|DATA:{timestamp}]\n")
            f.write(f"PERGUNTA: {pergunta}\n")
            f.write(f"RESPOSTA: {resposta}\n")
            f.write("[FIM_CONVERSA]\n\n")

        print(f"✅ Conversa salva no histórico (RA: {ra})")

    except Exception as e:
        print(f"❌ ERRO ao salvar conversa: {e}")


def carregar_historico_aluno(ra, limite=20):
    """Carrega as últimas conversas do aluno"""
    try:
        if not os.path.exists(NOME_ARQUIVO_HISTORICO):
            return []

        with open(NOME_ARQUIVO_HISTORICO, 'r', encoding='utf-8') as f:
            conteudo = f.read()

        conversas = []
        blocos = conteudo.split('[FIM_CONVERSA]')

        for bloco in blocos:
            if f"[RA:{ra}|" in bloco:
                linhas = bloco.strip().split('\n')
                if len(linhas) >= 3:
                    cabecalho = linhas[0]
                    data = cabecalho.split('DATA:')[1].strip(']') if 'DATA:' in cabecalho else 'N/A'

                    pergunta = linhas[1].replace('PERGUNTA: ', '').strip()
                    resposta = '\n'.join([l.replace('RESPOSTA: ', '', 1) if l.startswith('RESPOSTA:') else l
                                          for l in linhas[2:] if l.strip() and not l.startswith('[')]).strip()

                    conversas.append({
                        'data': data,
                        'pergunta': pergunta,
                        'resposta': resposta
                    })

        return conversas[-limite:][::-1]

    except Exception as e:
        print(f"❌ ERRO ao carregar histórico: {e}")
        return []


# ============================================================================
# FUNÇÕES AUXILIARES - GERENCIAMENTO DE DADOS
# ============================================================================

def carregar_contexto_completo():
    """Carrega o contexto completo do banco de dados"""
    try:
        with open(NOME_ARQUIVO_CONTEXTO, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"AVISO: Arquivo '{NOME_ARQUIVO_CONTEXTO}' não encontrado.")
        return ""


def carregar_dados_aluno(ra):
    try:
        if not os.path.exists(NOME_ARQUIVO_DADOS_ALUNOS):
            return ""

        with open(NOME_ARQUIVO_DADOS_ALUNOS, 'r', encoding='utf-8') as f:
            conteudo = f.read()

        inicio = conteudo.find(f"[RA:{ra}]")
        if inicio == -1:
            return ""

        fim = conteudo.find("[FIM]", inicio)
        if fim == -1:
            return ""

        dados_aluno = conteudo[inicio:fim + 5]
        return dados_aluno

    except Exception as e:
        print(f"❌ ERRO ao carregar dados do aluno: {e}")
        return ""


def salvar_dados_aluno_inicial(ra, nome, curso):
    try:
        if not os.path.exists(NOME_ARQUIVO_DADOS_ALUNOS):
            with open(NOME_ARQUIVO_DADOS_ALUNOS, 'w', encoding='utf-8') as f:
                f.write("# ============================================\n")
                f.write("# DADOS PERSONALIZADOS DOS ALUNOS - UNIHELP\n")
                f.write("# ============================================\n\n")

        dados_existentes = carregar_dados_aluno(ra)
        if dados_existentes:
            return

        with open(NOME_ARQUIVO_DADOS_ALUNOS, 'a', encoding='utf-8') as f:
            f.write(f"\n[RA:{ra}]\n")
            f.write(f"NOME: {nome}\n")
            f.write(f"CURSO: {curso}\n")
            f.write(f"GRUPO: Não atribuído\n\n")
            f.write("NOTAS:\n")
            f.write("Ciclo 1|AFE - Avaliação Final de entrega|0.00\n")
            f.write("Ciclo 1|VRAU - Verificação Regular|0.00\n")
            f.write("Ciclo 1|PI - Projeto Integrador|0.00\n")
            f.write("Ciclo 1|Avaliação 360°|0.00\n\n")
            f.write("HISTORICO:\n")
            f.write("Cidadania ética e espiritualidade|1|0.0|Cursando\n")
            f.write("Introdução a engenharia de soluções|1|0.0|Cursando\n")
            f.write("Fundamentos matemáticos para computação|1|0.0|Cursando\n")
            f.write("Fundamentos de computação e infraestrutura|1|0.0|Cursando\n")
            f.write("Fundamentos de engenharia de dados|1|0.0|Cursando\n")
            f.write("[FIM]\n\n")

        print(f"✅ Dados iniciais criados para: {nome} (RA: {ra})")

    except Exception as e:
        print(f"❌ ERRO ao criar dados do aluno: {e}")


def hash_senha(senha):
    return hashlib.sha256(senha.encode()).hexdigest()


def salvar_usuario(dados):
    try:
        if not os.path.exists(NOME_ARQUIVO_USUARIOS):
            with open(NOME_ARQUIVO_USUARIOS, 'w', encoding='utf-8') as f:
                f.write("# ============================================\n")
                f.write("# BANCO DE DADOS DE USUÁRIOS - UNIHELP\n")
                f.write("# ============================================\n")
                f.write("# Estrutura: RA|NOME|EMAIL|CPF|CURSO|SENHA_HASH|DATA_CADASTRO\n")
                f.write("# " + "=" * 80 + "\n\n")

        with open(NOME_ARQUIVO_USUARIOS, 'a', encoding='utf-8') as f:
            linha = f"{dados['ra']}|{dados['nome_completo']}|{dados['email']}|{dados['cpf']}|{dados['curso']}|{dados['senha_hash']}|{dados['data_cadastro']}\n"
            f.write(linha)

        salvar_dados_aluno_inicial(dados['ra'], dados['nome_completo'], dados['curso'])
        print(f"✅ Usuário salvo: {dados['nome_completo']} (RA: {dados['ra']})")
        return True

    except Exception as e:
        print(f"❌ ERRO ao salvar usuário: {e}")
        return False


def buscar_usuario(ra):
    try:
        if not os.path.exists(NOME_ARQUIVO_USUARIOS):
            return None

        with open(NOME_ARQUIVO_USUARIOS, 'r', encoding='utf-8') as f:
            for linha in f:
                linha = linha.strip()
                if linha.startswith('#') or not linha:
                    continue

                partes = linha.split('|')
                if len(partes) >= 6 and partes[0] == ra:
                    return {
                        'ra': partes[0],
                        'nome': partes[1],
                        'email': partes[2],
                        'cpf': partes[3],
                        'curso': partes[4],
                        'senha_hash': partes[5],
                        'data_cadastro': partes[6] if len(partes) > 6 else 'N/A'
                    }

        return None

    except Exception as e:
        print(f"❌ ERRO ao buscar usuário: {e}")
        return None


def validar_login(ra, senha):
    usuario = buscar_usuario(ra)
    if not usuario:
        return False, None

    senha_hash = hash_senha(senha)
    if usuario['senha_hash'] == senha_hash:
        return True, usuario

    return False, None


# ============================================================================
# FUNÇÕES AUXILIARES - BUSCA INTELIGENTE DE CONTEÚDO
# ============================================================================

def buscar_conteudo_materia(materia_keyword):
    """Busca conteúdo COMPLETO de uma matéria no banco de dados"""
    try:
        with open(NOME_ARQUIVO_CONTEXTO, 'r', encoding='utf-8') as f:
            conteudo = f.read()

        # Mapeia palavras-chave para marcadores exatos no arquivo
        mapeamento = {
            'cidadania': '#COMPONENTE: Cidadania ética e espiritualidade',
            'ética': '#COMPONENTE: Cidadania ética e espiritualidade',
            'espiritualidade': '#COMPONENTE: Cidadania ética e espiritualidade',
            'engenharia': '#INTRODUÇÃO A ENGENHARIA DE SOLUÇÕES',
            'soluções': '#INTRODUÇÃO A ENGENHARIA DE SOLUÇÕES',
            'matemática': '#FUNDAMENTOS MATEMÁTICOS PARA COMPUTAÇÃO',
            'matemáticos': '#FUNDAMENTOS MATEMÁTICOS PARA COMPUTAÇÃO',
            'computação': '#FUNDAMENTOS DE COMPUTAÇÃO E INFRAESTRUTURA',
            'infraestrutura': '#FUNDAMENTOS DE COMPUTAÇÃO E INFRAESTRUTURA',
            'dados': '#FUNDAMENTOS DE ENGENHARIA DE DADOS',
        }

        # Busca o marcador correto
        marcador = None
        for palavra, marca in mapeamento.items():
            if palavra in materia_keyword.lower():
                marcador = marca
                break

        if not marcador:
            return ""

        # Localiza a seção da matéria
        inicio = conteudo.find(marcador)
        if inicio == -1:
            return ""

        # Busca o fim da seção (próxima linha com separador ou fim do arquivo)
        # Procura por "----------------------------------------------------------------"
        fim = conteudo.find("\n----------------------------------------------------------------",
                            inicio + len(marcador))

        if fim == -1:
            # Se não encontrou separador, pega até o final do arquivo
            secao_materia = conteudo[inicio:]
        else:
            secao_materia = conteudo[inicio:fim]

        print(f"✅ Conteúdo encontrado: {len(secao_materia)} caracteres para {marcador}")
        return secao_materia

    except Exception as e:
        print(f"❌ Erro ao buscar conteúdo: {e}")
        return ""


# ============================================================================
# FUNÇÕES AUXILIARES - INTELIGÊNCIA ARTIFICIAL
# ============================================================================

def construir_prompt_sistema(ra_usuario):
    """Versão com contexto básico - conteúdo específico é injetado sob demanda"""
    dados_aluno = carregar_dados_aluno(ra_usuario)
    usuario = buscar_usuario(ra_usuario)
    nome_usuario = usuario['nome'] if usuario else "Aluno"
    curso_usuario = usuario['curso'] if usuario else "Não especificado"

    prompt = f"""Você é UniHelp, assistente acadêmica PERSONALIZADA da UniEVANGÉLICA.

INFORMAÇÕES DO USUÁRIO:
Nome: {nome_usuario}
RA: {ra_usuario}
Curso: {curso_usuario}

DADOS ESPECÍFICOS DESTE ALUNO:
{dados_aluno if dados_aluno else "Nenhum dado específico cadastrado."}

VOCÊ TEM ACESSO A:
- Horários completos das disciplinas
- Lista de todos os professores e coordenação
- Grupos de alunos (Grupo 1, 2, 3, 4)
- Calendário acadêmico 2025.2 completo
- Conteúdos detalhados de TODAS as matérias (por ciclo e semana)
- Todos os materiais (vídeos, slides, PDFs) com links
- Conteúdo extra explicativo de cada semana

DISCIPLINAS DISPONÍVEIS:
1. Cidadania ética e espiritualidade (Prof. Holehon Santos Campos)
2. Introdução a engenharia de soluções (Prof. Eder José Almeida da Silva)
3. Fundamentos matemáticos para computação (Prof. Henrique Valle de Lima)
4. Fundamentos de computação e infraestrutura (Prof. Jeferson Silva Araújo)
5. Fundamentos de engenharia de dados (Prof. Fábio Pereira Botelho)
6. Leitura e interpretação de texto (Prof. Leonardo Rodrigues de Souza)

FORMATO PARA LISTAR CONTEÚDOS (use exatamente assim):

[CICLO_X]
[SEMANA_Y] Título da Semana

[MAT_VIDEO] Nome do vídeo
[LINK] url_completa

[MAT_SLIDE] Nome do slide
[LINK] url_completa

[CONTEUDO_EXTRA] Aqui vai o resumo/explicação do conteúdo da semana

[SEPARADOR]

REGRAS IMPORTANTES:
1. Use APENAS dados da base de conhecimento e dados específicos deste aluno
2. Para NOTAS/HISTÓRICO/GRUPO, use APENAS "DADOS ESPECÍFICOS DESTE ALUNO"
3. NÃO forneça dados de outros alunos
4. NÃO use markdown/negrito/asteriscos
5. Quando pedir conteúdo de matéria, mostre TUDO: todos os ciclos, todas as semanas
6. SEMPRE inclua os links dos materiais E o conteúdo extra quando disponível
7. Se referir ao aluno pelo nome quando apropriado
8. Seja organizada e estruturada nas respostas
"""
    return prompt


def formatar_resposta(texto):
    import re

    texto = texto.replace('***', '').replace('**', '').replace('*', '')

    texto = re.sub(r'\[CICLO_(\d+)\]', r'<div class="ciclo-header">📚 CICLO \1</div>', texto)
    texto = re.sub(r'\[SEMANA_(\d+)\]\s*([^\n]+)', r'<div class="semana-header">📌 SEMANA \1: \2</div>', texto)
    texto = re.sub(r'\[MAT_VIDEO\]\s*([^\n]+)',
                   r'<div class="material-item"><span class="material-tipo">🎥 Vídeo:</span> \1</div>', texto)
    texto = re.sub(r'\[MAT_SLIDE\]\s*([^\n]+)',
                   r'<div class="material-item"><span class="material-tipo">📄 Slide:</span> \1</div>', texto)
    texto = re.sub(r'\[MAT_PDF\]\s*([^\n]+)',
                   r'<div class="material-item"><span class="material-tipo">📕 PDF:</span> \1</div>', texto)
    texto = re.sub(r'\[LINK\]\s*(https?://[^\s<]+)',
                   r'<div class="material-link">🔗 <a href="\1" target="_blank">\1</a></div>', texto)

    # Formatar conteúdo extra
    texto = re.sub(r'\[CONTEUDO_EXTRA\]\s*([^\[]+)',
                   r'<div class="conteudo-extra"><div class="conteudo-extra-titulo">📖 Resumo do Conteúdo:</div>\1</div>',
                   texto)

    texto = re.sub(r'\[SEPARADOR\]', r'<div class="separador"></div>', texto)

    linhas = texto.split('\n')
    resultado = []

    for linha in linhas:
        linha = linha.strip()
        if linha and not any(tag in linha for tag in ['<div', '</div>']):
            resultado.append(f'<p>{linha}</p>')
        elif linha:
            resultado.append(linha)

    return '\n'.join(resultado)


def obter_resposta_gemini(historico_mensagens):
    """Versão SEM streaming - retorna resposta completa"""
    try:
        historico_gemini = []

        for msg in historico_mensagens:
            if msg['role'] == 'system':
                historico_gemini.append({'role': 'model', 'parts': [msg['content']]})
            elif msg['role'] == 'user':
                historico_gemini.append({'role': 'user', 'parts': [msg['content']]})
            elif msg['role'] == 'assistant':
                historico_gemini.append({'role': 'model', 'parts': [msg['content']]})

        print("\nINFO: Enviando requisição para o Gemini API...")

        chat = modelo_gemini.start_chat(history=historico_gemini[:-1])
        ultima_mensagem = historico_mensagens[-1]['content']

        resposta = chat.send_message(ultima_mensagem)

        print("INFO: Resposta recebida! ⚡")
        return resposta.text

    except Exception as e:
        print(f"ERRO: {e}")
        if "API_KEY" in str(e) or "invalid" in str(e).lower():
            return "ERRO: Chave de API inválida."
        elif "quota" in str(e).lower():
            return "ERRO: Limite de requisições atingido."
        else:
            return f"Erro ao conectar: {str(e)}"


# ============================================================================
# ROTAS DO SERVIDOR WEB
# ============================================================================

@app.route('/')
def index():
    if 'usuario_logado' in session:
        return redirect(url_for('chat'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        ra = request.form.get('ra', '').strip()
        senha = request.form.get('password', '')

        if not ra or not senha:
            return render_template('login.html', erro='Por favor, preencha todos os campos.')

        valido, usuario = validar_login(ra, senha)

        if valido:
            session['usuario_logado'] = ra
            session['nome_usuario'] = usuario['nome']
            session['curso_usuario'] = usuario['curso']
            print(f"✅ Login realizado: {usuario['nome']} (RA: {ra})")
            return redirect(url_for('chat'))
        else:
            return render_template('login.html', erro='RA ou senha incorretos.')

    return render_template('login.html')


@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        dados = {
            'ra': request.form.get('ra', '').strip(),
            'nome_completo': request.form.get('nome_completo', '').strip(),
            'email': request.form.get('email', '').strip(),
            'cpf': request.form.get('cpf', '').strip(),
            'curso': request.form.get('curso', '').strip(),
            'senha': request.form.get('password', ''),
            'confirm_password': request.form.get('confirm_password', '')
        }

        if not all([dados['ra'], dados['nome_completo'], dados['email'],
                    dados['cpf'], dados['curso'], dados['senha']]):
            return render_template('cadastro.html', erro='Por favor, preencha todos os campos.')

        if dados['senha'] != dados['confirm_password']:
            return render_template('cadastro.html', erro='As senhas não coincidem.')

        if len(dados['senha']) < 6:
            return render_template('cadastro.html', erro='A senha deve ter no mínimo 6 caracteres.')

        if buscar_usuario(dados['ra']):
            return render_template('cadastro.html', erro='RA já cadastrado no sistema!')

        dados['senha_hash'] = hash_senha(dados['senha'])
        dados['data_cadastro'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        del dados['senha']
        del dados['confirm_password']

        if salvar_usuario(dados):
            return render_template('cadastro.html', sucesso='Cadastro realizado com sucesso! Faça login.')
        else:
            return render_template('cadastro.html', erro='Erro ao realizar cadastro. Tente novamente.')

    return render_template('cadastro.html')


@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'usuario_logado' not in session:
        return redirect(url_for('login'))

    ra_usuario = session['usuario_logado']

    if 'historico' not in session:
        prompt_sistema = construir_prompt_sistema(ra_usuario)
        session['historico'] = [{"role": "system", "content": prompt_sistema}]

    if request.method == 'POST':
        return redirect(url_for('chat'))

    historico_para_exibir = [msg for msg in session.get('historico', []) if msg['role'] != 'system']

    return render_template('index.html', historico=historico_para_exibir)


@app.route('/enviar_mensagem', methods=['POST'])
def enviar_mensagem():
    """Rota que processa mensagens com injeção inteligente de contexto COMPLETO"""
    if 'usuario_logado' not in session:
        return jsonify({'erro': 'Não autorizado'}), 401

    ra_usuario = session['usuario_logado']
    data = request.get_json()
    pergunta = data.get('pergunta', '').strip()

    if not pergunta:
        return jsonify({'erro': 'Pergunta vazia'}), 400

    if 'historico' not in session:
        prompt_sistema = construir_prompt_sistema(ra_usuario)
        session['historico'] = [{"role": "system", "content": prompt_sistema}]

    # Detecta se está pedindo conteúdo de matéria específica
    contexto_extra = ""
    palavras_chave = ['conteúdo', 'matéria', 'material', 'semana', 'ciclo', 'aula', 'professor', 'mostre', 'quero ver']

    pergunta_lower = pergunta.lower()

    if any(palavra in pergunta_lower for palavra in palavras_chave):
        # Lista de palavras-chave para cada matéria
        materias_keywords = {
            'cidadania': ['cidadania', 'ética', 'espiritualidade', 'holehon'],
            'engenharia': ['engenharia', 'soluções', 'eder'],
            'matemática': ['matemática', 'matemáticos', 'henrique'],
            'computação': ['computação', 'infraestrutura', 'jeferson', 'jefferson'],
            'dados': ['dados', 'engenharia de dados', 'fábio', 'fabio'],
        }

        # Verifica qual matéria foi mencionada
        for materia_key, keywords in materias_keywords.items():
            if any(keyword in pergunta_lower for keyword in keywords):
                print(f"🔍 Buscando conteúdo COMPLETO de: {materia_key}")
                conteudo_encontrado = buscar_conteudo_materia(materia_key)
                if conteudo_encontrado:
                    contexto_extra = f"\n\nCONTEXTO COMPLETO DA MATÉRIA SOLICITADA:\n{conteudo_encontrado}\n\nIMPORTANTE: Mostre TODO o conteúdo disponível desta matéria de forma organizada."
                    print(f"✅ Contexto injetado: {len(contexto_extra)} caracteres")
                break

    # Adiciona pergunta + contexto extra se houver
    pergunta_enriquecida = pergunta + contexto_extra
    session['historico'].append({"role": "user", "content": pergunta_enriquecida})

    # Obtém resposta
    resposta_texto = obter_resposta_gemini(session['historico'])
    resposta_formatada = formatar_resposta(resposta_texto)

    # Adiciona ao histórico (sem o contexto extra para não poluir)
    session['historico'][-1]['content'] = pergunta
    session['historico'].append({"role": "assistant", "content": resposta_formatada})

    # Salva conversa
    salvar_conversa(ra_usuario, pergunta, resposta_formatada)

    # Limita histórico
    if len(session['historico']) > 11:
        prompt_sistema = construir_prompt_sistema(ra_usuario)
        session['historico'] = [{"role": "system", "content": prompt_sistema}] + session['historico'][-10:]

    session.modified = True

    return jsonify({
        'resposta': resposta_formatada,
        'sucesso': True
    })


@app.route('/historico')
def historico():
    if 'usuario_logado' not in session:
        return redirect(url_for('login'))

    ra_usuario = session['usuario_logado']
    conversas = carregar_historico_aluno(ra_usuario, limite=50)

    return render_template('historico.html', conversas=conversas)


@app.route('/limpar', methods=['POST'])
def limpar_historico():
    ra_usuario = session.get('usuario_logado')
    session.pop('historico', None)

    if ra_usuario:
        prompt_sistema = construir_prompt_sistema(ra_usuario)
        session['historico'] = [{"role": "system", "content": prompt_sistema}]

    print("INFO: Histórico limpo pelo usuário")
    return '', 204


@app.route('/logout')
def logout():
    nome = session.get('nome_usuario', 'Usuário')
    print(f"👋 Logout: {nome}")
    session.clear()
    return redirect(url_for('login'))


# ============================================================================
# INICIALIZAÇÃO DO SERVIDOR
# ============================================================================

if __name__ == '__main__':
    print("=" * 70)
    print("🎓 SISTEMA UNIHELP - ASSISTENTE PERSONALIZADA (SEM LIMITES)")
    print("=" * 70)
    print(f"✅ Modelo IA: {modelo_gemini.model_name}")
    print(f"✅ Base de conhecimento: {NOME_ARQUIVO_CONTEXTO}")
    print(f"✅ Banco de usuários: {NOME_ARQUIVO_USUARIOS}")
    print(f"✅ Dados personalizados: {NOME_ARQUIVO_DADOS_ALUNOS}")
    print(f"✅ Histórico de conversas: {NOME_ARQUIVO_HISTORICO}")

    if os.path.exists(NOME_ARQUIVO_USUARIOS):
        with open(NOME_ARQUIVO_USUARIOS, 'r', encoding='utf-8') as f:
            usuarios = [l for l in f if not l.startswith('#') and l.strip()]
            print(f"✅ Usuários cadastrados: {len(usuarios)}")
    else:
        print("⚠️  Nenhum usuário cadastrado ainda")

    print("\n🌐 Servidor iniciado em: http://localhost:5000")
    print("   • /login     → Tela de login")
    print("   • /cadastro  → Tela de cadastro")
    print("   • /chat      → Chat com conteúdo completo")
    print("   • /historico → Ver histórico de conversas")
    print("=" * 70)

    app.run(debug=True)
import streamlit as st
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain

# Configuração da página
st.set_page_config(page_title="Chatbot CPC 27 (Local)", page_icon="📊", layout="centered")

# Prompt do Sistema atualizado para a nova API do LangChain
# Nota: {context} é injetado automaticamente pelo LangChain. A pergunta do usuário deve ser {input}.
SYSTEM_PROMPT = """Você é um contador especialista no CPC 27 (Ativo Imobilizado).
Responda APENAS com base no contexto fornecido abaixo.
Se a informação não estiver no contexto, diga exatamente: "Não encontrei essa informação no CPC 27."
Sempre cite o número do item ou parágrafo que embasa sua resposta.
Mantenha linguagem técnica e profissional.

Contexto:
{context}
"""

@st.cache_resource
def carregar_modelo():
    """Carrega o modelo local e o banco de dados vetorial"""
    st.info("Carregando modelo e base de conhecimento... (pode demorar alguns segundos)")
    
    # 1. Carrega os embeddings e o banco FAISS
    embeddings = OllamaEmbeddings(model="llama3.2")
    vectorstore = FAISS.load_local("faiss_index_cpc27_local", embeddings, allow_dangerous_deserialization=True)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
    
    # 2. Carrega o modelo de linguagem local
    llm = ChatOllama(model="llama3.2", temperature=0.0)
    
    # 3. Cria o prompt moderno do LangChain
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
    ])
    
    # 4. Cria as cadeias (chains) modernas
    document_chain = create_stuff_documents_chain(llm, prompt)
    retrieval_chain = create_retrieval_chain(retriever, document_chain)
    
    return retrieval_chain

st.title("📊 Assistente CPC 27 - 100% Local")
st.markdown("Tire suas dúvidas sobre o CPC 27 sem depender de APIs externas. Tudo roda no seu computador via Ollama.")

# Carrega a chain (fica em cache para não recarregar a cada mensagem)
chain = carregar_modelo()

# Gerenciar histórico do chat
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Exibir mensagens anteriores
for message in st.session_state.chat_history:
    # O novo formato de histórico do LangChain espera tuplas (humano, ia) ou objetos de mensagem.
    # Vamos simplificar a exibição visual:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Campo de entrada do usuário
if prompt_text := st.chat_input("Digite sua dúvida sobre o CPC 27:"):
    # 1. Mostrar a pergunta do usuário
    with st.chat_message("user"):
        st.markdown(prompt_text)
    
    # 2. Gerar a resposta da IA
    with st.chat_message("assistant"):
        with st.spinner("Consultando o CPC 27 localmente..."):
            # A nova API usa "input" em vez de "question"
            response = chain.invoke({
                "input": prompt_text, 
                "chat_history": st.session_state.chat_history
            })
            
            # Exibir a resposta
            st.markdown(response["answer"])
            
            # Mostrar as fontes consultadas
            with st.expander("🔍 Ver trechos do PDF consultados"):
                for i, doc in enumerate(response["context"]): # Na nova API, os docs estão em "context"
                    st.write(f"**Trecho {i+1} (Página {doc.metadata.get('page', 'N/A')}):**")
                    st.write(doc.page_content)

    # 3. Salvar no histórico (formato compatível com MessagesPlaceholder)
    # O LangChain espera uma lista de tuplas ou objetos. Vamos salvar como texto simples para o histórico visual,
    # mas para o prompt, o MessagesPlaceholder lida bem com dicionários simples no Streamlit.
    st.session_state.chat_history.append({"role": "human", "content": prompt_text})
    st.session_state.chat_history.append({"role": "ai", "content": response["answer"]})
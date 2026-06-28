import os
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import FAISS

def criar_base_de_conhecimento():
    print(" Carregando o PDF do CPC 27...")
    loader = PyPDFLoader("cpc27.pdf")
    documents = loader.load()

    print(" Dividindo o texto em partes menores...")
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    texts = text_splitter.split_documents(documents)

    print(" Gerando vetores com Ollama (isso pode levar alguns minutos na primeira vez)...")
    # Usa o modelo de embeddings do Ollama
    embeddings = OllamaEmbeddings(model="llama3.2")
    
    vectorstore = FAISS.from_documents(texts, embeddings)
    vectorstore.save_local("faiss_index_cpc27_local")
    print(" Base de conhecimento salva com sucesso!")

if __name__ == "__main__":
    criar_base_de_conhecimento()
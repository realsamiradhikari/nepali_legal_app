from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
import os
import PyPDF2

# Define the files to vectorize
pdf_file = "document.pdf"
markdown_file = "content.md"

def extract_text_from_pdf(pdf_path):
    """Extract text from PDF file"""
    text = ""
    with open(pdf_path, 'rb') as file:
        pdf_reader = PyPDF2.PdfReader(file)
        for page_num, page in enumerate(pdf_reader.pages):
            page_text = page.extract_text()
            text += f"\n--- Page {page_num + 1} ---\n{page_text}"
    return text

def extract_text_from_markdown(md_path):
    """Extract text from Markdown file"""
    with open(md_path, 'r', encoding='utf-8') as file:
        content = file.read()
    return content

def chunk_text(text, chunk_size=1000, chunk_overlap=200):
    """Split text into chunks for better vectorization"""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
    )
    chunks = text_splitter.split_text(text)
    return chunks

def process_file(file_path, file_type):
    """Process a file and return its text content"""
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)
    elif file_type == "markdown":
        return extract_text_from_markdown(file_path)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

def create_documents_from_text(text, source_file, file_type):
    """Create Document objects from text chunks"""
    text_chunks = chunk_text(text)
    documents = []
    ids = []
    
    for i, chunk in enumerate(text_chunks):
        doc = Document(
            page_content=chunk,
            metadata={
                "source": source_file,
                "file_type": file_type,
                "chunk_id": i,
                "total_chunks": len(text_chunks)
            }
        )
        documents.append(doc)
        ids.append(f"{source_file}_{file_type}_chunk_{i}")
    
    return documents, ids

embeddings = OllamaEmbeddings(model="mxbai-embed-large")

db_location = "./new_db"
add_document = not os.path.exists(db_location)

# Files to process
files_to_process = [
    (pdf_file, "pdf"),
    (markdown_file, "markdown")
]

if add_document:
    all_documents = []
    all_ids = []
    
    # Process each file
    for file_path, file_type in files_to_process:
        if os.path.exists(file_path):
            print(f"Processing {file_type} file: {file_path}...")
            
            # Extract text from the file
            text_content = process_file(file_path, file_type)
            
            # Create documents from the text
            documents, ids = create_documents_from_text(text_content, file_path, file_type)
            
            # Add to the combined lists
            all_documents.extend(documents)
            all_ids.extend(ids)
            
            print(f"Created {len(documents)} chunks from {file_path}")
        else:
            print(f"Warning: {file_path} not found, skipping...")
    
    print(f"Total documents created: {len(all_documents)}")

vector_store = Chroma(
    collection_name="mixed_documents",
    embedding_function=embeddings,
    persist_directory=db_location,
)

if add_document and all_documents:
    print("Adding documents to vector store...")
    vector_store.add_documents(documents=all_documents, ids=all_ids)
    print("Documents successfully vectorized!")
elif add_document:
    print("No documents found to vectorize!")

retriever = vector_store.as_retriever(
    search_kwargs={"k": 5},
)

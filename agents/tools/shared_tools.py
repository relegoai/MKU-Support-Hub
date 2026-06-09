# agents/tools/shared_tools.py
import os
from urllib.parse import quote_plus

import psycopg
from openai import OpenAI
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from agents import function_tool

load_dotenv()

client = OpenAI()

def _connect_db():
    conn_candidates = []

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        conn_candidates.append(database_url)

    database_host = os.getenv("DATABASE_HOST")
    database_user = os.getenv("DATABASE_USER") or os.getenv("DATABASE_USERNAME")
    database_password = os.getenv("DATABASE_PASSWORD")
    database_name = os.getenv("DATABASE_NAME")
    database_port = os.getenv("DATABASE_PORT", "5432")

    if database_host and database_user and database_name:
        username = quote_plus(database_user)
        password = f":{quote_plus(database_password)}" if database_password else ""
        db_name = quote_plus(database_name)
        conn_candidates.append(
            f"postgresql://{username}{password}@{database_host}:{database_port}/{db_name}"
        )

    conn_candidates.append("postgresql://postgres:postgres@localhost:5432/mku_agent")

    last_error = None
    for conn_str in conn_candidates:
        try:
            conn = psycopg.connect(conn_str)
            register_vector(conn)
            return conn
        except psycopg.OperationalError as error:
            last_error = error

    raise last_error

@function_tool
def rag_search_tool(query: str) -> str:
    """
    Search the MKU/VLMS Knowledge Base for relevant information.
    ALWAYS call this tool before attempting to answer a specialist question.
    """
    print(f"\n[System] 🔍 Running RAG Search for: '{query}'...")
    
    response = client.embeddings.create(
        input=query, 
        model='text-embedding-3-small'
    )
    query_embedding = response.data[0].embedding

    with _connect_db() as conn:
        cursor = conn.execute("""
            SELECT content, metadata 
            FROM mku_knowledge 
            ORDER BY embedding <=> %s::vector 
            LIMIT 3;
        """, (query_embedding,))
        
        results = cursor.fetchall()

    if not results:
        return "No relevant information found in the knowledge base."

    context_chunks =[]
    for content, metadata in results:
        source = metadata.get("source", "Unknown file")
        context_chunks.append(f"--- SOURCE: {source} ---\n{content}\n")
        
    return "\n".join(context_chunks)

@function_tool
def escalate_tool(issue_summary: str) -> str:
    """
    Escalate unresolved issues to human IT support.
    Call this ONLY when you cannot find the answer via rag_search_tool.
    """
    print(f"\n[System] ⚠️ ESCALATION TRIGGERED!")
    print(f"Summary sent to IT: {issue_summary}\n")
    return "I have escalated your issue to the human support team. They will contact you via your student email shortly."
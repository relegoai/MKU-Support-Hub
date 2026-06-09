# pipeline/embedder.py
import os
import json
import argparse
from urllib.parse import quote_plus

import psycopg
from openai import OpenAI
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from pipeline.chunker import process_file

load_dotenv()


client = OpenAI()

def setup_db():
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
            conn = psycopg.connect(conn_str, autocommit=True)
            register_vector(conn)
            return conn
        except psycopg.OperationalError as error:
            last_error = error

    raise last_error

def get_embedding(text: str) -> list[float]:
    response = client.embeddings.create(
        input=text, 
        model='text-embedding-3-small'
    )
    return response.data[0].embedding

def embed_curated_qa(conn):
    """Embeds hand-crafted Q&As with high priority weighting via metadata."""
    qa_dir = "knowledge_base/curated_qa"
    if not os.path.exists(qa_dir): 
        return
    
    for file in os.listdir(qa_dir):
        if not file.endswith(".json"): continue
        
        filepath = os.path.join(qa_dir, file)
        with open(filepath, "r") as f:
            qa_data = json.load(f)

            if isinstance(qa_data, dict):
                qa_list = [qa_data]
            else:
                qa_list = qa_data
            
            for qa in qa_list:
                # Combine Q&A into one context string
                content = f"Question: {qa['question']}\nAnswer: {qa['answer']}"
                emb = get_embedding(content)
                
                metadata = json.dumps({
                    "source": filepath, 
                    "type": "curated_qa", 
                    "category": qa.get("category", ""),
                    "tags": qa.get("tags",[])
                })
                
                conn.execute(
                    'INSERT INTO mku_knowledge (content, embedding, metadata) VALUES (%s, %s, %s)',
                    (content, emb, metadata)
                )
                print(f"✅ Embedded curated QA: {qa['question']}")

def embed_directory(conn, source_dir):
    """Chunks and embeds all markdown files."""
    for root, _, files in os.walk(source_dir):
        if "curated_qa" in root: continue # Handled above
        
        for file in files:
            if not file.endswith(".md"): continue
            filepath = os.path.join(root, file)
            print(f"Processing {filepath}...")
            
            chunks = process_file(filepath)
            for i, chunk in enumerate(chunks):
                emb = get_embedding(chunk)
                metadata = json.dumps({
                    "source": filepath, 
                    "chunk_index": i, 
                    "type": "scraped_md"
                })
                
                conn.execute(
                    'INSERT INTO mku_knowledge (content, embedding, metadata) VALUES (%s, %s, %s)',
                    (chunk, emb, metadata)
                )
            print(f"✅ Embedded {len(chunks)} chunks from {file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="knowledge_base/")
    parser.add_argument("--file", help="Re-embed a specific file")
    parser.add_argument("--legacy-scrape", action="store_true", help="Allow the legacy site/markdown embedding flow")
    args = parser.parse_args()

    if not args.file and not args.legacy_scrape:
        print("Legacy pipeline embedding is disabled by default. Use admin uploads as the global KB source.")
        print("Pass --legacy-scrape only if you intentionally want to rebuild from markdown sources.")
        raise SystemExit(0)
    
    conn = setup_db()
    
    if args.file:
        # Fast path for updating a single modified file
        chunks = process_file(args.file)
        for i, chunk in enumerate(chunks):
            emb = get_embedding(chunk)
            metadata = json.dumps({"source": args.file, "chunk_index": i, "type": "scraped_md_update"})
            conn.execute('INSERT INTO mku_knowledge (content, embedding, metadata) VALUES (%s, %s, %s)', (chunk, emb, metadata))
        print(f"✅ Embedded {args.file}")
    else:
        embed_curated_qa(conn)
        embed_directory(conn, args.source)
    
    conn.close()
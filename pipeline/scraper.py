# pipeline/scraper.py
import asyncio
import json
import os
from urllib.parse import urlparse
from crawl4ai import AsyncWebCrawler
from datetime import datetime

# You can expand these with specific MKU pages
TARGET_URLS = {
    "vlms":["https://vlms.mku.ac.ke/"], 
    "academic":["https://www.mku.ac.ke/academic-programmes/"],
    "ict_support":["https://www.mku.ac.ke/ict-services/"]
}

async def scrape_target(target: str):
    if target not in TARGET_URLS:
        print(f"Unknown target: {target}")
        return
        
    urls = TARGET_URLS[target]
    manifest_path = "pipeline/manifest.json"
    
    # Load existing manifest
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
            
    # Initialize Crawl4AI
    async with AsyncWebCrawler(verbose=True) as crawler:
        for url in urls:
            print(f"Crawling {url}...")
            result = await crawler.arun(url=url)
            
            if result.markdown:
                # Create a clean file name (slug) from the URL
                parsed = urlparse(url)
                slug = parsed.path.strip("/").replace("/", "-") or "home"
                file_path = f"knowledge_base/{target}/{slug}.md"
                
                # Save as raw markdown
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(result.markdown)
                
                # Record to manifest
                manifest[url] = {
                    "file": file_path,
                    "target": target,
                    "timestamp": datetime.utcnow().isoformat(),
                    "word_count": len(result.markdown.split())
                }
                print(f"Saved {file_path}")
                
    # Save updated manifest
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True, choices=["vlms", "academic", "ict_support"])
    parser.add_argument("--legacy-scrape", action="store_true", help="Allow the legacy scraping flow")
    args = parser.parse_args()

    if not args.legacy_scrape:
        print("Legacy scraping is disabled by default. Admin uploads are the active KB source.")
        raise SystemExit(0)
    asyncio.run(scrape_target(args.target))
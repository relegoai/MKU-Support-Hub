#!/usr/bin/env python3
"""Convert README_PROJECT_OVERVIEW.md to a professional PDF document."""

import os
import html
from pathlib import Path

try:
    from md2pdf import md2pdf
except Exception as import_error:
    md2pdf = None
    MD2PDF_IMPORT_ERROR = import_error
else:
    MD2PDF_IMPORT_ERROR = None

# Define paths
project_root = Path(__file__).parent
markdown_file = project_root / "README_PROJECT_OVERVIEW.md"
pdf_output = project_root / "MKU_Support_Hub_Project_Overview.pdf"

# Read markdown content
with open(markdown_file, "r", encoding="utf-8") as f:
    md_content = f.read()

# Convert to PDF
try:
    if md2pdf is None:
        raise RuntimeError(f"md2pdf import failed: {MD2PDF_IMPORT_ERROR}")

    md2pdf(
        pdf=pdf_output,
        raw=md_content,
        md=markdown_file,
        css=None,
        base_url=None,
    )
    print(f"✓ PDF generated successfully: {pdf_output}")
    print(f"✓ File size: {os.path.getsize(pdf_output) / 1024:.1f} KB")
except Exception as e:
    print(f"✗ Error generating PDF: {e}")
    print("Fallback: Creating HTML version instead...")

    def _markdown_to_html(source: str) -> str:
        lines = source.splitlines()
        output: list[str] = []
        in_ul = False
        in_ol = False
        in_code = False

        def close_lists() -> None:
            nonlocal in_ul, in_ol
            if in_ul:
                output.append("</ul>")
                in_ul = False
            if in_ol:
                output.append("</ol>")
                in_ol = False

        for raw_line in lines:
            line = raw_line.rstrip()
            stripped = line.strip()

            if stripped.startswith("```"):
                if in_code:
                    output.append("</code></pre>")
                    in_code = False
                else:
                    close_lists()
                    output.append("<pre><code>")
                    in_code = True
                continue

            if in_code:
                output.append(html.escape(line))
                continue

            if not stripped:
                close_lists()
                continue

            if stripped.startswith("### "):
                close_lists()
                output.append(f"<h3>{html.escape(stripped[4:])}</h3>")
                continue
            if stripped.startswith("## "):
                close_lists()
                output.append(f"<h2>{html.escape(stripped[3:])}</h2>")
                continue
            if stripped.startswith("# "):
                close_lists()
                output.append(f"<h1>{html.escape(stripped[2:])}</h1>")
                continue

            if stripped.startswith("- "):
                if not in_ul:
                    close_lists()
                    output.append("<ul>")
                    in_ul = True
                output.append(f"<li>{html.escape(stripped[2:])}</li>")
                continue

            if stripped[:2].isdigit() and stripped[2:4] == ". ":
                if not in_ol:
                    close_lists()
                    output.append("<ol>")
                    in_ol = True
                output.append(f"<li>{html.escape(stripped[4:])}</li>")
                continue

            close_lists()
            output.append(f"<p>{html.escape(stripped)}</p>")

        close_lists()
        if in_code:
            output.append("</code></pre>")

        return "\n".join(output)

    html_output = project_root / "MKU_Support_Hub_Project_Overview.html"
    
    with open(html_output, "w", encoding="utf-8") as f:
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MKU Support Hub: Project Overview</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            background: #f9f9f9;
        }}
        h1 {{
            color: #245B82;
            border-bottom: 3px solid #245B82;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #245B82;
            margin-top: 30px;
            border-left: 4px solid #245B82;
            padding-left: 10px;
        }}
        h3 {{
            color: #556B82;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
            background: white;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        th {{
            background-color: #245B82;
            color: white;
            font-weight: bold;
        }}
        tr:nth-child(even) {{
            background-color: #f5f5f5;
        }}
        code {{
            background-color: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: "Courier New", monospace;
        }}
        pre {{
            background-color: #2d2d2d;
            color: #f8f8f2;
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
        }}
        pre code {{
            background: none;
            padding: 0;
            color: #f8f8f2;
        }}
        ul, ol {{
            margin: 15px 0;
            padding-left: 30px;
        }}
        li {{
            margin: 8px 0;
        }}
        blockquote {{
            border-left: 4px solid #245B82;
            padding-left: 15px;
            margin: 15px 0;
            font-style: italic;
            color: #666;
        }}
        .metric {{
            background: #e8f1f7;
            padding: 15px;
            border-radius: 5px;
            margin: 10px 0;
        }}
        .highlight {{
            background-color: #fff3cd;
            padding: 15px;
            border-left: 4px solid #ffc107;
            margin: 15px 0;
        }}
    </style>
</head>
<body>
{_markdown_to_html(md_content)}
</body>
</html>
"""
        f.write(html_content)
    print(f"✓ HTML version created: {html_output}")
    print("  To convert to PDF, open in browser and use 'Print to PDF'")

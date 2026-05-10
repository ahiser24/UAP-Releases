# Main driver script that orchestrates the entire process.
# Runs the extractor.py script to extract links from the uap-csv.csv file
# Runs the videos.py script to extract videos from the extracted links.


import os
import sys
import subprocess
from curl_cffi import requests

def download_file(url, output_dir, broken_links_file):
    try:
        # Some links might not have a proper filename, so we extract it from the URL
        filename = url.split('/')[-1]
        if not filename or '?' in filename:
            # Fallback to a hash if filename is not easily extractable
            import hashlib
            filename = hashlib.md5(url.encode()).hexdigest()
            # Try to guess extension
            if 'pdf' in url.lower():
                filename += '.pdf'
            elif any(ext in url.lower() for ext in ['.jpg', '.png', '.jpeg']):
                filename += '.jpg'
                
        output_path = os.path.join(output_dir, filename)
        
        # Use curl_cffi to bypass WAF / anti-bot protection
        response = requests.get(url, impersonate="chrome110", timeout=30)
        response.raise_for_status()
        
        with open(output_path, 'wb') as out_file:
            out_file.write(response.content)
            
        print(f"Successfully downloaded: {filename}")
        
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        with open(broken_links_file, 'a', encoding='utf-8') as f:
            f.write(f"{url} - Error: {e}\n")

def process_links(links_file_path, output_dir, broken_links_file):
    if not os.path.exists(links_file_path):
        print(f"Links file {links_file_path} not found. Skipping.")
        return

    os.makedirs(output_dir, exist_ok=True)
    
    with open(links_file_path, 'r', encoding='utf-8') as f:
        links = [line.strip() for line in f if line.strip()]
        
    if links:
        print(f"Downloading {len(links)} files from {links_file_path} to {output_dir}...")
        for link in links:
            download_file(link, output_dir, broken_links_file)

def main():
    csv_file = "uap-csv.csv"
    if not os.path.exists(csv_file):
        print(f"Error: {csv_file} not found. Stopping process.")
        sys.exit(1)
        
    print("Running extractor.py...")
    try:
        subprocess.run([sys.executable, "extractor.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error running extractor.py: {e}")
        sys.exit(1)
        
    broken_links_file = os.path.join("Links", "broken_links.txt")
    # Clear broken links file if it exists from a previous run
    if os.path.exists(broken_links_file):
        os.remove(broken_links_file)
        
    # Download Images
    image_links = os.path.join("Links", "extracted_image_links.txt")
    image_dir = os.path.join("Downloads", "Images")
    process_links(image_links, image_dir, broken_links_file)
    
    # Download PDFs
    pdf_links = os.path.join("Links", "extracted_pdf_links.txt")
    pdf_dir = os.path.join("Downloads", "PDF")
    process_links(pdf_links, pdf_dir, broken_links_file)
    
    # Run videos.py
    print("Running videos.py...")
    try:
        subprocess.run([sys.executable, "videos.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error running videos.py: {e}")
        
    if os.path.exists(broken_links_file):
        print(f"\nNote: Some links failed to download. Check {broken_links_file} for details.")
    
    print("Main process completed successfully.")

if __name__ == "__main__":
    main()

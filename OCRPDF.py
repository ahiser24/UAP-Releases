# Perform OCR on all PDFs in the Downloads/PDF folder and save the output to the Downloads/ocr_output folder

import os
import ollama
import time
from pdf2image import convert_from_path
from tqdm import tqdm

# --- CONFIGURATION ---
INPUT_DIR = './Downloads/PDF'
OUTPUT_DIR = './Downloads/ocr_output'
MODEL_NAME = 'glm-ocr'
# ---------------------

def run_batch_ocr():
    # Ensure output directory exists
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # Filter for PDF files
    pdf_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"No PDF files found in {INPUT_DIR}")
        return

    print(f"Starting batch OCR for {len(pdf_files)} documents on 3080 Ti...")

    # Primary Progress Bar (Files)
    for filename in tqdm(pdf_files, desc="Total Progress", unit="file"):
        pdf_path = os.path.join(INPUT_DIR, filename)
        output_path = os.path.join(OUTPUT_DIR, f"{os.path.splitext(filename)[0]}.txt")
        
        # Skip if already processed (useful for crashes/restarts)
        if os.path.exists(output_path):
            continue

        try:
            # Convert PDF to images (one page at a time to save RAM)
            # 200 DPI is usually the "sweet spot" for OCR accuracy vs speed
            pages = convert_from_path(pdf_path, dpi=200)
            document_text = []

            # Secondary Progress Bar (Pages)
            for i, page in enumerate(tqdm(pages, desc=f" 📄 {filename[:20]}...", leave=False, unit="page")):
                temp_img = f"temp_page_{i}.jpg"
                page.save(temp_img, 'JPEG')

                # Call Ollama
                try:
                    response = ollama.generate(
                        model=MODEL_NAME,
                        prompt="Please provide a high-accuracy transcription of all text in this image. Maintain the original layout where possible.",
                        images=[temp_img]
                    )
                    document_text.append(f"--- Page {i+1} ---\n{response['response']}")
                except Exception as e:
                    document_text.append(f"--- Page {i+1} ---\n[ERROR PROCESSING PAGE: {e}]")
                
                # Immediate cleanup of the image file
                if os.path.exists(temp_img):
                    os.remove(temp_img)

            # Save the full document result
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("\n\n".join(document_text))

        except Exception as e:
            print(f"\n❌ Failed to process {filename}: {e}")

    print("\n✅ All documents processed. Check the 'ocr_output' folder.")

if __name__ == "__main__":
    run_batch_ocr()
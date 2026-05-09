# Check what files were not OCR'd
import os

pdf_dir = './Downloads/PDF'
ocr_dir = './Downloads/ocr_output'

pdf_files = [f for f in os.listdir(pdf_dir) if f.lower().endswith('.pdf')]
ocr_files = [f for f in os.listdir(ocr_dir) if f.lower().endswith('.txt')]

pdf_basenames = {os.path.splitext(f)[0] for f in pdf_files}
ocr_basenames = {os.path.splitext(f)[0] for f in ocr_files}

missing_basenames = pdf_basenames - ocr_basenames

missing_pdfs = [f for f in pdf_files if os.path.splitext(f)[0] in missing_basenames]

if missing_pdfs:
    print("PDFs still needing to be completed:")
    for pdf in sorted(missing_pdfs):
        print(pdf)
else:
    print("All PDFs have been completed.")

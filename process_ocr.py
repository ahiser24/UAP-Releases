# Runs the OCRPDF.py script and then the timeline.py script
#OCRPDF.py uses the ollama API to perform OCR on all PDFs in the Downloads/PDF folder and save the output to the Downloads/ocr_output folder
#timeline.py uses the ollama API to perform OCR on all PDFs in the Downloads/PDF folder and save the output to the Downloads/ocr_output folder
import subprocess
import sys

def main():
    print("Starting OCR Process...")
    try:
        # Run OCRPDF.py
        print("Running OCRPDF.py (this may take a while)...")
        subprocess.run([sys.executable, "OCRPDF.py"], check=True)
        print("OCRPDF.py completed successfully.")
        
        # Run timeline.py
        print("Running timeline.py...")
        subprocess.run([sys.executable, "timeline.py"], check=True)
        print("timeline.py completed successfully.")
        
        print("OCR and Timeline processing finished.")
    except subprocess.CalledProcessError as e:
        print(f"Error during execution: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

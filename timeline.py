# Build out a timeline of the events with entity detection and summaries

import os
import ollama
import json
import csv
import re
from tqdm import tqdm

TEXT_FOLDER = './Downloads/ocr_output'
OUTPUT_CSV = './Downloads/ufo_timeline_data.csv'
MODEL = 'llama3.1:8b' # or 'qwen2.5'

# UPDATED PROMPT: Now explicitly requests an array of objects to handle multiple incidents per file
PROMPT = """
Role: You are a senior Intelligence Analyst specializing in declassified aerospace phenomena. Your task is to process raw document text and extract structured incident data with high precision.

Extraction Instructions:

Redaction Policy: If a detail is redacted or missing, write "UNKNOWN". Do not attempt to guess or de-mask redacted names.

Entity Extraction: Ensure "key_people" and "military_or_gov_agencies" are returned as arrays of strings.

Date Normalization Protocol (STRICT):
You must format all dates as MM/DD/YYYY. Apply the following logic for uncertainty:

Date Ranges: Format as MM/DD/YYYY - MM/DD/YYYY.

Uncertainty (e.g., "8 or 9 Oct"): Use the first mentioned date.

Missing Day: Use 01 (e.g., "October 1947" becomes 10/01/1947).

Missing Month: Use 01 (e.g., "1947" becomes 01/01/1947).

Missing Year: Use 1900.

Output Format:
Return ONLY a valid JSON array of objects. No conversational filler. Use the following schema:
[
  {
    "date": "MM/DD/YYYY (or range)",
    "incident_name": "Name of the event or operation",
    "location": "City, State, or Coordinates",
    "military_or_gov_agencies": ["Agency 1", "Agency 2"],
    "key_people": ["Witness 1", "Investigator 1"],
    "brief_summary": "A one paragraph summary of the event"
  }
]
"""

def get_chunks(text, chunk_size=6000, overlap=500):
    """Splits text into overlapping chunks to ensure no data is lost at the seams."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap # Move forward, but leave an overlap
    return chunks

def clean_json_response(response_text):
    """Strips markdown formatting that LLMs sometimes hallucinate around JSON."""
    match = re.search(r'\[.*\]', response_text, re.DOTALL)
    if match:
        return match.group(0)
    return response_text

def extract_timeline_data():
    files = [f for f in os.listdir(TEXT_FOLDER) if f.endswith('.txt')]
    all_data = []

    for filename in tqdm(files, desc="Analyzing UFO Reports"):
        file_path = os.path.join(TEXT_FOLDER, filename)
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Split the document into chunks
        chunks = get_chunks(content, chunk_size=6000, overlap=500)
        
        for i, chunk in enumerate(chunks):
            try:
                response = ollama.generate(
                    model=MODEL,
                    prompt=f"{PROMPT}\n\nDOCUMENT TEXT:\n{chunk}",
                    format="json",
                    options={
                        # Force Ollama to allocate memory for a 16k context window
                        "num_ctx": 16384  
                    }
                )
                
                raw_text = clean_json_response(response['response'])
                
                # Handle cases where the model returns nothing or an empty string
                if not raw_text.strip():
                    continue

                chunk_data = json.loads(raw_text)
                
                # Append each extracted incident to our master list
                if isinstance(chunk_data, list):
                    for item in chunk_data:
                        # Skip empty objects if the model hallucinated an empty structure
                        if not item or item.get("date") == "UNKNOWN" and item.get("brief_summary") == "UNKNOWN":
                            continue
                        item['source_file'] = f"{filename} (Chunk {i+1})"
                        all_data.append(item)
                elif isinstance(chunk_data, dict):
                     chunk_data['source_file'] = f"{filename} (Chunk {i+1})"
                     all_data.append(chunk_data)

            except json.JSONDecodeError:
                # Silently skip if the chunk just didn't have valid JSON (often happens if no incident is in that specific chunk)
                pass
            except Exception as e:
                print(f"\nError parsing {filename} (Chunk {i+1}): {e}")

    # Save to CSV for your timeline
    if all_data:
        # Ensure all dictionaries have the exact same keys for the CSV writer
        keys = ["date", "incident_name", "location", "military_or_gov_agencies", "key_people", "brief_summary", "source_file"]
        
        with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(all_data)
        print(f"\n✅ Timeline data saved to {OUTPUT_CSV}. Extracted {len(all_data)} total incidents.")
    else:
        print("\n⚠️ No data extracted.")

if __name__ == "__main__":
    extract_timeline_data()
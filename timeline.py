# Build out a timeline of the events with entity detection and summaries

import os
import ollama
import json
import csv
import difflib
import re
import time
import hashlib
from tqdm import tqdm

TEXT_FOLDER = './Downloads/ocr_output'
OUTPUT_CSV = './Downloads/ufo_timeline_data.csv'
CACHE_FILE = './Downloads/extraction_cache.json'
MODEL = 'gemma3:12b'
MAX_RETRIES = 3
CHUNK_SIZE = 10000   # Increased from 6000 — model has 32K context, use more of it
CHUNK_OVERLAP = 800  # Increased overlap to reduce data loss at seams
MIN_CONTENT_LENGTH = 50  # Files shorter than this (after stripping) are truly empty

def load_cache():
    """Loads the extracted JSON cache from disk to avoid re-running the LLM on identical text."""
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}

def save_cache(cache):
    """Saves the cache to disk atomically to prevent corruption if interrupted."""
    temp_file = CACHE_FILE + '.tmp'
    with open(temp_file, 'w', encoding='utf-8') as f:
        json.dump(cache, f, indent=2)
    os.replace(temp_file, CACHE_FILE)

# ─────────────────────────────────────────────────────────────────────────────
# FEW-SHOT EXAMPLES — Real input/output pairs to anchor the model's behavior
# ─────────────────────────────────────────────────────────────────────────────

FEW_SHOT_EXAMPLES = """
=== EXAMPLE 1: Military mission report with UAP observation ===

INPUT TEXT:
\"\"\"
Narrative
(SECRET\\REL TO USA, FVEY) AT 0246Z, 1.4a TOOK OFF FROM 1.4a
AT 1514Z, 1.4a OBSERVED 1X UAP (SEE OBSERVATION 1).
AT 2036Z, RETURNED TO BASE.
OPERATION
• Operation: INHERENT RESOLVE
• Domain: AIR
• Combatant Command (COCOM): USCENTCOM
OBSERVATION
• Observation DTG: 061514:00ZMAY22
• Observed Activity Description: 1X UAP
• Method of Observation: FMV
GENTEXT/OBSERVATION
• Gentext: (SECRET\\REL TO USA, FVEY) FROM 1514Z to 1934Z, 1.4a OBSERVED 5X UAP FLY ACROSS THE SCREEN. AT 1514Z 1.4a OBSERVED A UAP WITH THE VISRECCE OF A POSSIBLE 1.4a MISSILE FLY ACROSS THE FOV IVO 38SMC531.4a961.4a PROCEEDED TO SEE 4X OTHER UAPS IN THEIR FOV UNTIL 1934Z. ALL 4X REMAINING UAP FIT CLOSER TO THE PROFILE OF POSSIBLE BIRDS.
\"\"\"

OUTPUT:
[
  {
    "date": "05/06/2022",
    "incident_name": "Operation Inherent Resolve UAP Observation",
    "location": "Middle East (USCENTCOM AOR)",
    "military_or_gov_agencies": ["USCENTCOM", "USAF", "609th CAOC"],
    "key_people": ["UNKNOWN"],
    "brief_summary": "During an ISR mission under Operation Inherent Resolve, an aircrew observed 5 UAPs between 1514Z and 1934Z on May 6, 2022. The first UAP had the visual signature of a possible missile flying across the field of view. The remaining 4 UAPs were assessed as closer to the profile of possible birds. Observation was made via Full Motion Video (FMV)."
  }
]

=== EXAMPLE 2: Heavily redacted document with minimal content ===

INPUT TEXT:
\"\"\"
--- Page 1 ---
1.4(a)
--- Page 2 ---
1.4(a)
--- Page 7 ---
• Description: (S/REL) AT 1246Z, 1.4(a) OBSERVED 1X PROB UAP IVO 3SKT4255899519. NO MISSION IMPACT, 1.4(a) CONTINUED ORIGINAL TASKING.
\"\"\"

OUTPUT:
[
  {
    "date": "UNKNOWN",
    "incident_name": "Probable UAP Observation",
    "location": "Grid Reference 3SKT4255899519",
    "military_or_gov_agencies": ["UNKNOWN"],
    "key_people": ["UNKNOWN"],
    "brief_summary": "At 1246Z, a military asset observed 1 probable UAP in the vicinity of grid reference 3SKT4255899519. The observation had no mission impact and the asset continued original tasking. Most details are redacted under exemption 1.4(a)."
  }
]

=== EXAMPLE 3: Historical FBI correspondence about aerial object sightings ===

INPUT TEXT:
\"\"\"
FBI MEMORANDUM
TO: DIRECTOR, FBI
FROM: SAC, DENVER
DATE: August 15, 1952
RE: UNKNOWN AERIAL OBJECTS OBSERVED OVER ROCKY MOUNTAIN ARSENAL

On August 13, 1952, at approximately 2130 hours, Sgt. William R. Patterson, assigned to the 142nd Fighter-Interceptor Wing, Colorado Air National Guard, observed three luminous objects traveling in a V-formation over the Rocky Mountain Arsenal, northeast of Denver. The objects were described as disc-shaped, greenish-white in color, and estimated at 60 feet in diameter. They moved silently at high speed from south to north, made an abrupt 90-degree turn to the east, and disappeared within 8 seconds of initial observation.

Base Operations Officer Capt. Thomas Hendricks confirmed radar contact showing three returns at approximately 11,000 feet altitude traveling at an estimated 1,400 mph. No known military aircraft were operating in the area at that time.

The matter has been referred to ATIC, Wright-Patterson AFB for analysis.
\"\"\"

OUTPUT:
[
  {
    "date": "08/13/1952",
    "incident_name": "Rocky Mountain Arsenal UAP Formation Sighting",
    "location": "Rocky Mountain Arsenal, Denver, Colorado",
    "military_or_gov_agencies": ["FBI", "Colorado Air National Guard", "142nd Fighter-Interceptor Wing", "ATIC"],
    "key_people": ["Sgt. William R. Patterson", "Capt. Thomas Hendricks"],
    "brief_summary": "On August 13, 1952, Sgt. William R. Patterson of the 142nd Fighter-Interceptor Wing observed three disc-shaped, greenish-white luminous objects in V-formation over the Rocky Mountain Arsenal near Denver. The objects were estimated at 60 feet in diameter, moved silently at high speed, and made an abrupt 90-degree turn before disappearing within 8 seconds. Capt. Thomas Hendricks confirmed radar contact at approximately 11,000 feet altitude and an estimated speed of 1,400 mph. No known military aircraft were in the area. The case was referred to ATIC at Wright-Patterson AFB."
  }
]

=== EXAMPLE 4: Non-UAP technical/policy document released in UAP disclosure ===

INPUT TEXT:
\"\"\"
RESEARCH TRIANGLE INSTITUTE
Contract No. FO4703-91-C-0112
September 10, 1996
Modeling Unlikely Space-Booster Failures in Risk Calculations
Final Report
Prepared for Department of the Air Force, 45th Space Wing (AFSPC)
Patrick AFB, FL 32925
AUTHOR(S): James A. Ward, Jr., Robert M. Montgomery
ABSTRACT: Missile and space-vehicle performance histories contain many examples of failures. This report shows how impacts from Mode-5 failures are modeled in program DAMP.
\"\"\"

OUTPUT:
[
  {
    "date": "09/10/1996",
    "incident_name": "Space-Booster Failure Modeling Report (RTI)",
    "location": "Patrick AFB, Florida / Vandenberg AFB, California",
    "military_or_gov_agencies": ["Department of the Air Force", "45th Space Wing (AFSPC)", "30th Space Wing (AFSPC)"],
    "key_people": ["James A. Ward Jr.", "Robert M. Montgomery"],
    "brief_summary": "A final report by Research Triangle Institute for the Air Force Space Command on modeling unlikely space-booster failure modes in risk calculations. The report develops failure probabilities for Atlas, Delta, and Titan launch vehicles and determines shaping constants for impact density functions. Released as part of UAP-related document disclosures."
  }
]
"""

# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT — Includes role, rules, schema, and few-shot examples
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = f"""Role: You are a senior Intelligence Analyst specializing in declassified government documents related to aerospace phenomena, UFOs, and UAPs. Your task is to extract ALL meaningful structured data from raw document text.

WHAT TO EXTRACT:
- UAP/UFO sightings, encounters, and observations
- Military mission reports mentioning UAP/UFO
- Government memos, correspondence, and policy documents about aerial phenomena
- Witness statements and testimonies
- Technical reports released as part of UAP disclosure packages (even if not directly about UAP)
- ANY document with identifiable dates, people, agencies, or events

CRITICAL RULES:
1. ALWAYS return at least one record if the text contains ANY identifiable information (a date, a name, an agency, a location, or a describable event).
2. Return an empty array [] ONLY if the text is completely unreadable garbage or contains zero extractable information.
3. If a detail is redacted (e.g., "1.4(a)", "(b)(6)") or missing, write "UNKNOWN". Never guess redacted content.
4. "key_people" and "military_or_gov_agencies" must be arrays of strings.
5. Extract ONLY information that is explicitly present in the DOCUMENT TEXT below. Do NOT copy or paraphrase details from the examples above. The examples show the output FORMAT only.
6. If the document text describes a different event than the examples, your output must reflect the document text, not the examples.
7. "brief_summary" should capture as much detail as possible from the text — this is the most important field.

DATE NORMALIZATION (STRICT):
- Format: MM/DD/YYYY
- Date Ranges: MM/DD/YYYY - MM/DD/YYYY
- Missing Day: use 01 (e.g., "October 1947" → 10/01/1947)
- Missing Month: use 01 (e.g., "1947" → 01/01/1947)
- Missing Year: use 1900 (e.g., "October 10" → 10/10/1900)
- Military DTG like "061514:00ZMAY22" → 05/06/2022

OUTPUT FORMAT:
Return ONLY a valid JSON array. No markdown, no commentary, no explanation. Schema:
[
  {{
    "date": "MM/DD/YYYY or range",
    "incident_name": "Descriptive name for the event, report, or document",
    "location": "City, State, Country, or Coordinates",
    "military_or_gov_agencies": ["Agency 1", "Agency 2"],
    "key_people": ["Person 1", "Person 2"],
    "brief_summary": "Detailed paragraph summarizing the content"
  }}
]

{FEW_SHOT_EXAMPLES}"""


def get_chunks(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Splits text into overlapping chunks to ensure no data is lost at the seams."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap  # Move forward, but leave an overlap
    return chunks


def extract_json_from_response(response_text):
    """
    Robustly extracts a list of incident dicts from an LLM response.
    Handles: bare arrays, arrays wrapped in an outer object, single objects,
    and markdown code fences the model sometimes hallucinates.
    """
    text = response_text.strip()
    if not text:
        return None

    # Strip markdown code fences if present (```json ... ``` or ``` ... ```)
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    text = text.strip()

    # 1) Try direct parse
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            # Model wrapped the array in an outer object like {"results": [...]}
            # BUT only unwrap if the list contains dicts (not strings like agency names)
            for value in parsed.values():
                if isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict):
                    return value
            # It's a single incident dict, wrap it
            return [parsed]
    except json.JSONDecodeError:
        pass

    # 2) Try to find a JSON array via regex
    match = re.search(r'\[.*\]', text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass

    # 3) Try to find a single JSON object via regex
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return [parsed]
        except json.JSONDecodeError:
            pass

    return None


def is_empty_item(item):
    """
    Returns True only if the item has NO useful data at all.
    Keeps records that have at least a brief_summary with real content,
    even if every other field is UNKNOWN.
    """
    if not item or not isinstance(item, dict):
        return True

    empty_values = {"UNKNOWN", "unknown", "", "N/A", "n/a", "None", "none", None}

    # If brief_summary has real content, always keep the record
    summary = item.get("brief_summary", "")
    if isinstance(summary, str) and summary.strip() and summary.strip() not in empty_values:
        return False

    # Otherwise, check if ANY other field has real content
    for key, value in item.items():
        if key in ("source_file", "brief_summary"):
            continue
        if isinstance(value, str) and value.strip() not in empty_values:
            return False
        if isinstance(value, list) and len(value) > 0:
            if any(str(v).strip() not in empty_values for v in value):
                return False
    return True



def deduplicate_records(records, similarity_threshold=0.85):
    """
    Removes near-duplicate records that arise from:
    - Chunk overlaps within the same file
    - The same incident described across multiple source files

    Strategy:
    1. Group by (date, incident_name) as a cheap first pass.
    2. Within each group, compare brief_summary similarity.
    3. Keep the record with the longest (most detailed) summary.
    4. Merge source_file references so provenance is preserved.
    """
    if not records:
        return records, 0

    def normalize_key(item):
        """Create a grouping key from date + lowercased incident name."""
        date = (item.get("date") or "UNKNOWN").strip().upper()
        name = (item.get("incident_name") or "UNKNOWN").strip().lower()
        # Normalize common variations
        name = re.sub(r'[^a-z0-9\s]', '', name)
        name = re.sub(r'\s+', ' ', name).strip()
        return (date, name)

    def summary_similarity(a, b):
        """Return 0-1 similarity ratio between two summaries."""
        sa = (a.get("brief_summary") or "").strip()
        sb = (b.get("brief_summary") or "").strip()
        if not sa or not sb:
            return 0.0
        return difflib.SequenceMatcher(None, sa, sb).ratio()

    def merge_sources(kept, duplicate):
        """Append the duplicate's source_file to the kept record."""
        kept_src = kept.get("source_file", "")
        dup_src = duplicate.get("source_file", "")
        if dup_src and dup_src not in kept_src:
            kept["source_file"] = f"{kept_src}; {dup_src}"

    # --- Phase 1: Group by (date, incident_name) ---
    from collections import defaultdict
    groups = defaultdict(list)
    for item in records:
        key = normalize_key(item)
        groups[key].append(item)

    deduplicated = []
    total_removed = 0

    for key, group in groups.items():
        if len(group) == 1:
            deduplicated.append(group[0])
            continue

        # --- Phase 2: Within each group, cluster by summary similarity ---
        kept = []
        for item in group:
            merged = False
            for k in kept:
                if summary_similarity(k, item) >= similarity_threshold:
                    # Keep the longer (more detailed) summary
                    if len(item.get("brief_summary", "")) > len(k.get("brief_summary", "")):
                        merge_sources(item, k)
                        src_backup = item["source_file"]
                        k.update(item)
                        k["source_file"] = src_backup
                    else:
                        merge_sources(k, item)
                    merged = True
                    total_removed += 1
                    break
            if not merged:
                kept.append(item)

        deduplicated.extend(kept)

    return deduplicated, total_removed


def parse_filename_metadata(filename):
    """
    Extracts contextual metadata from the filename to help the model.
    Example: 'dow-uap-d10-mission-report-middle-east-may-2022.txt'
    → 'Source: dow-uap-d10, Type: mission report, Region: middle east, Date hint: may 2022'
    """
    name = filename.replace('.txt', '').replace('_', ' ').replace('-', ' ')
    return f"Source filename: {filename}\nFilename decoded: {name}"


def extract_timeline_data():
    files = sorted([f for f in os.listdir(TEXT_FOLDER) if f.endswith('.txt')])
    all_data = []
    files_with_data = set()
    failed_chunks = []       # Track (filename, chunk_index, error) for reporting
    filtered_records = 0     # Count of records dropped by is_empty_item
    skipped_empty_files = [] # Truly empty/too-short files
    no_incident_chunks = 0   # Chunks where model found nothing (not an error)
    cache = load_cache()
    cache_hits = 0

    for filename in tqdm(files, desc="Analyzing Documents"):
        file_path = os.path.join(TEXT_FOLDER, filename)
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Skip truly empty files (< 50 chars of actual content)
        stripped = content.strip()
        if not stripped or len(stripped) < MIN_CONTENT_LENGTH:
            skipped_empty_files.append(filename)
            continue

        # Build filename context for the model
        file_context = parse_filename_metadata(filename)

        # Split the document into chunks
        chunks = get_chunks(content)
        total_chunks = len(chunks)

        # For large documents (>10 chunks), get a document overview from chunk 1
        doc_overview = ""
        if total_chunks > 10:
            doc_overview = f"\n[NOTE: This is a large document ({total_chunks} sections). Focus on extracting specific incidents, dates, people, and events from THIS section only. Do not summarize the entire document.]"

        for i, chunk in enumerate(chunks):
            # ─────────────────────────────────────────────────────────────
            # Cache Check
            # ─────────────────────────────────────────────────────────────
            chunk_hash = hashlib.md5(chunk.encode('utf-8')).hexdigest()
            cache_key = f"{filename}_chunk{i}_{chunk_hash}"
            
            if cache_key in cache:
                raw_text = cache[cache_key]
                chunk_data = extract_json_from_response(raw_text)
                
                if chunk_data is not None:
                    cache_hits += 1
                    # Handle empty array
                    if isinstance(chunk_data, list) and len(chunk_data) == 0:
                        no_incident_chunks += 1
                        continue
                    
                    chunk_had_data = False
                    for item in chunk_data:
                        if is_empty_item(item):
                            filtered_records += 1
                            continue
                        item['source_file'] = f"{filename} (Chunk {i+1}/{total_chunks})"
                        all_data.append(item)
                        chunk_had_data = True

                    if chunk_had_data:
                        files_with_data.add(filename)
                    continue
                # If cached data is somehow invalid, fall through to re-run it

            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    # Build the full prompt with context
                    user_prompt = f"""{file_context}
Chunk {i+1} of {total_chunks}{doc_overview}

DOCUMENT TEXT:
{chunk}"""

                    response = ollama.generate(
                        model=MODEL,
                        system=SYSTEM_PROMPT,
                        prompt=user_prompt,
                        format="json",
                        options={
                            "num_ctx": 32768,
                            "temperature": 0.1,  # Low temperature for consistent extraction
                        }
                    )

                    raw_text = response['response']
                    chunk_data = extract_json_from_response(raw_text)

                    if chunk_data is None:
                        # Model returned something unparseable — retry
                        if attempt < MAX_RETRIES:
                            time.sleep(1)
                            continue
                        else:
                            failed_chunks.append((filename, i+1, "Could not parse JSON after retries"))
                            break

                    # Save valid response to cache
                    cache[cache_key] = raw_text
                    save_cache(cache)

                    # Handle empty array — model found nothing (not an error)
                    if isinstance(chunk_data, list) and len(chunk_data) == 0:
                        no_incident_chunks += 1
                        break

                    # Append each extracted incident to our master list
                    chunk_had_data = False
                    for item in chunk_data:
                        if is_empty_item(item):
                            filtered_records += 1
                            continue
                        item['source_file'] = f"{filename} (Chunk {i+1}/{total_chunks})"
                        all_data.append(item)
                        chunk_had_data = True

                    if chunk_had_data:
                        files_with_data.add(filename)

                    break  # Success, no need to retry

                except json.JSONDecodeError as e:
                    if attempt < MAX_RETRIES:
                        time.sleep(1)
                        continue
                    else:
                        failed_chunks.append((filename, i+1, f"JSONDecodeError: {e}"))
                except Exception as e:
                    failed_chunks.append((filename, i+1, str(e)))
                    break  # Don't retry on non-JSON errors

    # ─────────────────────────────────────────────────────────────────────
    # Deduplicate
    # ─────────────────────────────────────────────────────────────────────
    raw_count = len(all_data)
    all_data, dedup_removed = deduplicate_records(all_data)

    # ─────────────────────────────────────────────────────────────────────
    # Save to CSV
    # ─────────────────────────────────────────────────────────────────────
    if all_data:
        keys = ["date", "incident_name", "location", "military_or_gov_agencies",
                "key_people", "brief_summary", "source_file"]

        with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(all_data)
        print(f"\n✅ Timeline data saved to {OUTPUT_CSV}. Extracted {len(all_data)} unique records ({raw_count} before dedup).")
    else:
        print("\n⚠️ No data extracted.")

    # ─────────────────────────────────────────────────────────────────────
    # End-of-run summary
    # ─────────────────────────────────────────────────────────────────────
    files_without_data = set(f for f in files if f.endswith('.txt')) - files_with_data - set(skipped_empty_files)

    print(f"\n{'='*60}")
    print(f"📊 EXTRACTION SUMMARY")
    print(f"{'='*60}")
    print(f"   Model:                     {MODEL}")
    print(f"   Chunk size:                {CHUNK_SIZE} chars (overlap: {CHUNK_OVERLAP})")
    print(f"   Total .txt files:          {len(files)}")
    print(f"   Skipped (too short):       {len(skipped_empty_files)}")
    print(f"   Files with extracted data: {len(files_with_data)}")
    print(f"   Files with NO data:        {len(files_without_data)}")
    print(f"   Raw records extracted:     {raw_count}")
    print(f"   Duplicates removed:        {dedup_removed}")
    print(f"   Final unique records:      {len(all_data)}")
    print(f"   Records filtered (empty):  {filtered_records}")
    print(f"   Chunks with no incidents:  {no_incident_chunks}")
    print(f"   Chunks that failed parse:  {len(failed_chunks)}")
    print(f"   Cache hits:                {cache_hits}")

    if skipped_empty_files:
        print(f"\n📭 Skipped files (< {MIN_CONTENT_LENGTH} chars):")
        for f in sorted(skipped_empty_files):
            print(f"     - {f}")

    if files_without_data:
        print(f"\n⚠️  Files that produced 0 rows (but had content):")
        for f in sorted(files_without_data):
            fpath = os.path.join(TEXT_FOLDER, f)
            size = os.path.getsize(fpath)
            print(f"     - {f} ({size:,} bytes)")

    if failed_chunks:
        print(f"\n❌ Chunks that failed parsing ({len(failed_chunks)} total):")
        for fname, chunk_num, err in failed_chunks:
            print(f"     - {fname} (Chunk {chunk_num}): {err}")

    print(f"\n{'='*60}")


if __name__ == "__main__":
    extract_timeline_data()
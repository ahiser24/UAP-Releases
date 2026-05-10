# Extracts links from the uap-csv.csv file
# Creates the links directory and populates it with links from the uap-csv.csv file

import csv
import os

def extract_links_from_csv(input_csv="uap-csv.csv"):
    """
    Reads a CSV file, extracts PDF and Image links, and constructs Video links.
    Outputs the results into cleanly organized text files.
    """
    # Output file names
    pdf_links_file = 'Links/extracted_pdf_links.txt'
    image_links_file = 'Links/extracted_image_links.txt'
    video_links_file = 'Links/extracted_video_links.txt'

    # Sets are used to automatically prevent duplicate links
    pdf_links = set()
    image_links = set()
    video_links = set()

    # Check if the input file exists
    if not os.path.exists(input_csv):
        print(f"Error: Could not find the file '{input_csv}' in the current directory.")
        print("Please ensure the script is running in the same folder as your CSV.")
        return

    print(f"Reading '{input_csv}'...")

    try:
        # Use utf-8-sig to handle files saved with a Byte Order Mark (BOM) from Excel
        with open(input_csv, mode='r', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            
            # Clean up header names (removes any accidental leading/trailing spaces)
            if reader.fieldnames:
                reader.fieldnames = [name.strip() if name else name for name in reader.fieldnames]

            for row in reader:
                # 1. Process PDF & Image Links (Column M)
                pdf_image_link = row.get('PDF | Image Link', '').strip()

                if pdf_image_link and pdf_image_link.lower() != 'n/a':
                    # Check the extension to categorize as PDF or Image
                    lower_link = pdf_image_link.lower()
                    if lower_link.endswith('.pdf'):
                        pdf_links.add(pdf_image_link)
                    elif lower_link.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')):
                        image_links.add(pdf_image_link)
                    else:
                        # Fallback for unrecognized extensions
                        pdf_links.add(pdf_image_link)

                # 2. Process DVIDS Video ID to create Video Links (Column H)
                video_id = row.get('DVIDS Video ID', '').strip()

                if video_id and video_id.lower() != 'n/a':
                    # Construct the URL as requested
                    video_link = f"https://www.dvidshub.net/video/{video_id}"
                    video_links.add(video_link)

        # Helper function to write our sets to text files
        def write_to_file(filepath, links_set):
            # Only create the file if there are links to write
            if links_set:
                with open(filepath, 'w', encoding='utf-8') as f:
                    for link in sorted(list(links_set)):
                        f.write(link + '\n')

        # Write out the categorized links
        write_to_file(pdf_links_file, pdf_links)
        write_to_file(image_links_file, image_links)
        write_to_file(video_links_file, video_links)

        # Print a friendly summary to the console
        print("\n--- Extraction Complete ---")
        print(f"Found {len(pdf_links)} unique PDF links  -> Saved to {pdf_links_file}")
        print(f"Found {len(image_links)} unique Image links -> Saved to {image_links_file}")
        print(f"Found {len(video_links)} unique Video links -> Saved to {video_links_file}")

    except KeyError as e:
        print(f"Error: Missing expected column in the CSV. {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

if __name__ == '__main__':
    # You can change 'uap-csv.csv' to a different filename if needed
    extract_links_from_csv("uap-csv.csv")
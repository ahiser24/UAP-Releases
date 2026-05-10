# Downloads videos from the extracted video links

import subprocess
import os

def download_videos():
    print("Starting video downloads via yt-dlp...")
    links_file = "./Links/extracted_video_links.txt"
    output_dir = "./Downloads/Videos"
    
    if not os.path.exists(links_file):
        print(f"Error: Video links file not found at {links_file}")
        return
        
    os.makedirs(output_dir, exist_ok=True)
    
    command = ["yt-dlp", "-a", links_file, "-P", output_dir]
    try:
        subprocess.run(command, check=True)
        print("Video downloads completed successfully.")
    except subprocess.CalledProcessError as e:
        print(f"Error during video download: {e}")
    except FileNotFoundError:
        print("Error: yt-dlp is not installed or not in PATH.")

if __name__ == '__main__':
    download_videos()
import os
import subprocess
import imageio_ffmpeg
import speech_recognition as sr
import glob
import json
import shutil

ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
directory = r"C:\Users\piryt\Desktop\ktojestsynemkogo"
temp_dir = os.path.join(directory, "temp_chunks")

files = [
    "voice-message.ogg",
    "voice-message (1).ogg",
    "voice-message (2).ogg",
    "voice-message (3).ogg",
    "voice-message (4).ogg",
    "voice-message (5).ogg"
]

results = {}

recognizer = sr.Recognizer()

for f in files:
    path = os.path.join(directory, f)
    if not os.path.exists(path):
        print(f"File {f} not found, skipping...")
        continue
    
    print(f"\nProcessing {f}...")
    
    # 1. Get duration
    cmd = [ffmpeg_exe, "-i", path]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    duration_str = "Unknown"
    for line in res.stderr.split("\n"):
        if "Duration" in line:
            duration_str = line.split("Duration:")[1].split(",")[0].strip()
            break
    
    print(f"Duration: {duration_str}")
    
    # 2. Re-create temp_chunks directory
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)
    os.makedirs(temp_dir, exist_ok=True)
    
    # 3. Split to 30s wav chunks
    print("Splitting into 30s wav chunks...")
    split_cmd = [
        ffmpeg_exe, "-y", "-i", path,
        "-f", "segment", "-segment_time", "30",
        "-c:a", "pcm_s16le", "-ar", "16000",
        os.path.join(temp_dir, "chunk_%03d.wav")
    ]
    res = subprocess.run(split_cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    if res.returncode != 0:
        print(f"Error splitting {f}: {res.stderr}")
        continue
        
    chunks = sorted(glob.glob(os.path.join(temp_dir, "chunk_*.wav")))
    print(f"Created {len(chunks)} chunks.")
    
    # 4. Transcribe chunks
    transcript_parts = []
    for i, chunk in enumerate(chunks):
        print(f"  Transcribing chunk {i+1}/{len(chunks)} ({os.path.basename(chunk)})...")
        with sr.AudioFile(chunk) as source:
            audio_data = recognizer.record(source)
        
        # Retry up to 3 times in case of request errors
        retries = 3
        text = ""
        while retries > 0:
            try:
                text = recognizer.recognize_google(audio_data, language="pl-PL")
                break
            except sr.UnknownValueError:
                # Speech unintelligible, treat as empty or ignore
                break
            except sr.RequestError as e:
                print(f"    Request error: {e}. Retrying ({retries} left)...")
                retries -= 1
        
        if text:
            transcript_parts.append(text)
            
    full_transcript = " ".join(transcript_parts)
    print(f"Finished {f}. Transcript length: {len(full_transcript)} chars.")
    
    results[f] = {
        "filename": f,
        "duration": duration_str,
        "transcript": full_transcript
    }

# Cleanup temp chunks
if os.path.exists(temp_dir):
    shutil.rmtree(temp_dir)

# Save results to json
output_json = os.path.join(directory, "transcripts.json")
with open(output_json, "w", encoding="utf-8") as out:
    json.dump(results, out, ensure_ascii=False, indent=2)

print("\nAll files processed successfully! Output saved to transcripts.json.")

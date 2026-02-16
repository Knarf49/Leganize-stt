from os import walk
import os
import sys
try:
        # link = sys.argv[1]
        link="https://youtu.be/p3vRvFwtTvQ?si=uPpVHTkdUQRZH8i5"
except IndexError:
        scriptName = sys.argv[0]
        print("Usage: python " + scriptName + " linkOfVideo")
        exit()
#Change this path with yours.
#Also make sure that yt-dlp and ffmpeg installed.
#https://github.com/yt-dlp/yt-dlp
mypath = "output"
if not os.path.exists(mypath):
    os.makedirs(mypath)
os.chdir(mypath)
# Download audio and convert to WAV directly
os.system("yt-dlp --extract-audio --audio-format wav " + link)

print("✅ Audio downloaded and converted to WAV format")
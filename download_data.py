
"""Try to download the US Accidents dataset automatically.
Checked 2026-12-02: smoosavi.org/datasets/us_accidents has no direct file link -
it points to Kaggle. So this script tries the Kaggle API (needs your free
Kaggle token in ~/.kaggle/kaggle.json) and otherwise prints the manual steps."""
import os, subprocess, sys
os.makedirs("data", exist_ok=True)
print("Trying Kaggle API: kaggle datasets download -d sobhanmoosavi/us-accidents -p data --unzip")
r = subprocess.run([sys.executable, "-m", "kaggle", "datasets", "download", "-d",
                    "sobhanmoosavi/us-accidents", "-p", "data", "--unzip"])
if r.returncode != 0 or not any(f.startswith("US_Accidents") for f in os.listdir("data")):
    print("""
AUTOMATIC DOWNLOAD DID NOT WORK. Do it manually (free, 2 minutes):
1. Go to https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents and sign in (free account).
2. Click Download and unzip the file.
3. Copy US_Accidents_March23.csv into this project's data/ folder.
4. Run START.bat and open the Training Lab.
""")
else:
    print("Done. Dataset is in the data/ folder.")

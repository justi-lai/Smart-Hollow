import shutil
import os

# The pristine backup we'll create right now
ORIGINAL = "/home/justin/Projects/Hackathons/IBM_2026/example_project/complex_demo.py"
BACKUP = "/home/justin/Projects/Hackathons/IBM_2026/example_project/complex_demo.py.bak"

def setup():
    if not os.path.exists(BACKUP):
        shutil.copy2(ORIGINAL, BACKUP)
        print(f"✅ Created backup at {BACKUP}")

def reset():
    if os.path.exists(BACKUP):
        shutil.copy2(BACKUP, ORIGINAL)
        print("🔄 complex_demo.py has been reset to pristine state!")
    else:
        print("❌ No backup found. Run this script once to initialize.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "reset":
        reset()
    else:
        setup()

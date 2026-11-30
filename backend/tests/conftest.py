import os
import sys
import tempfile
from pathlib import Path

# Isolated database and offline mode for every test run (set before the app is imported).
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["LLM_API_KEY"] = ""
os.environ["EMBEDDER"] = "local"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

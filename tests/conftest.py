import os
import sys
import tempfile
from pathlib import Path

# Must run before asha_sathi.config is imported (settings are read at import time).
_tmp = tempfile.mkdtemp(prefix="asha_test_")
os.environ["DB_PATH"] = str(Path(_tmp) / "test.db")
os.environ["TG_WEBHOOK_SECRET"] = "test-secret"
os.environ["ALLOWED_TG_IDS"] = "123456789"
os.environ["LLM_PROVIDER"] = "gemini"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

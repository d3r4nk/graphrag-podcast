import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
GEN_MODEL = os.getenv("GEN_MODEL", "qwen2.5:3b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
NUM_CTX = int(os.getenv("NUM_CTX", "8192"))
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7688")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
DATA_RAW_DIR = Path(os.getenv("DATA_RAW_DIR", "data/raw/podcast"))
if not DATA_RAW_DIR.is_absolute():
    DATA_RAW_DIR = ROOT_DIR / DATA_RAW_DIR
MAX_CHUNKS = int(os.getenv("MAX_CHUNKS", "300"))
SEED = int(os.getenv("SEED", "42"))
ENABLE_TS = os.getenv("ENABLE_TS", "0") == "1"
USE_FAKE_SERVICE = os.getenv("USE_FAKE_SERVICE", "0") == "1"
MAX_LEVELS = int(os.getenv("MAX_LEVELS", "4"))
PORT = int(os.getenv("PORT", "5000"))

DATA_DIR = ROOT_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
EDA_DIR = DATA_DIR / "eda"
CHUNK_EVAL_DIR = DATA_DIR / "chunk_eval"
EVALUATE_DIR = ROOT_DIR / "evaluate"

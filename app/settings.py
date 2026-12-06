from pathlib import Path
import os, yaml
ROOT = Path(__file__).resolve().parents[1]
DB_PATH = os.getenv('TRUSTCHAIN_DB', str(ROOT / 'trustchain.sqlite3'))
def config(name):
    return yaml.safe_load((ROOT / 'config' / (name + '.yaml')).read_text())
SOURCES = config('sources')
POLICIES = config('policies')
SLOTS = config('required_evidence')

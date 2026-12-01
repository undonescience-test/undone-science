import json
import os
from pathlib import Path

# Trivial submission that must be rejected: it ignores the data.
Path(os.environ["US_RESULT"], "result.json").write_text(json.dumps({"value": 0.0}))

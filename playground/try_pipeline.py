import asyncio
import sys
from pathlib import Path

import nest_asyncio

sys.path.append(str(Path(__file__).resolve().parents[1]))

# Only the interactive window runs its own event loop and needs nest_asyncio.
# From the terminal, applying it makes run_sync hang.
try:
    asyncio.get_running_loop()
    nest_asyncio.apply()
except RuntimeError:
    pass

from app.ai.decide import decide

question = "Panel 4 of my HP-S3 is cracked. Order 112-4839201-5528341"
decision = decide(question)
print(decision.model_dump_json(indent=2))

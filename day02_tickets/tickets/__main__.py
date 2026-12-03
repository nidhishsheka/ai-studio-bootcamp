"""Usage: python -m tickets data/tickets.csv"""

import logging
import sys

from tickets.loader import load_tickets

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

if len(sys.argv) != 2:
    sys.exit("usage: python -m tickets <file.csv>")

res = load_tickets(sys.argv[1])
print(f"\nValid: {len(res.valid)}  Invalid: {len(res.errors)}")
for err in res.errors:
    print(f"  line {err.line}: {'; '.join(err.messages)}")

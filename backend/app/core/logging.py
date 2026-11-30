import json
import logging
import sys
from datetime import datetime, timezone


class EventFormatter(logging.Formatter):
    def format(self, record):
        # Only application-owned event names and numeric HTTP codes reach stdout.
        event = {"time": datetime.now(timezone.utc).isoformat(), "level": record.levelname,
                 "event": record.getMessage()}
        if hasattr(record, "status"):
            event["status"] = record.status
        return json.dumps(event)


logger = logging.getLogger("vaani")
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(EventFormatter())
logger.handlers = [handler]
logger.propagate = False
logger.setLevel(logging.INFO)

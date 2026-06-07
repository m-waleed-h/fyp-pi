import json
import logging
from typing import Tuple, Optional, Dict, Any


def classify_serial_data(data: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Parses JSON string from serial and extracts message type and data.

    Returns:
        (type, data_dict) or (None, None) on failure
    """
    try:
        if not isinstance(data, str):
            logging.error("Serial data is not a string")
            return None, None

        message = json.loads(data)

        if not isinstance(message, dict):
            logging.error("Parsed JSON is not an object")
            return None, None

        data_type = message.get("type")
        data_content = message.get("data")

        if not isinstance(data_type, str):
            logging.error("Missing or invalid 'type' field")
            return None, None

        if not isinstance(data_content, dict):
            logging.error("Missing or invalid 'data' field")
            return None, None

        return data_type, data_content

    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON from serial: {e}")
        return None, None

    except Exception as e:
        logging.error(f"Unexpected error parsing serial data: {e}", exc_info=True)
        return None, None

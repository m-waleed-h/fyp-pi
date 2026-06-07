from __future__ import annotations

import logging
import time
from typing import Optional

import mqtt
import serial_control

logging.basicConfig(level=logging.INFO)


def hello(name: Optional[str] = None) -> None:
    """Print a greeting message."""
    if name:
        print(f"Hello, {name}!")
    else:
        print("Hello, World!")


def main() -> None:
    hello("Waleed")


    # Start MQTT client & Serial communication thread
    mqtt.run_mqtt()

    
    try:
        while True:
            # Additional periodic tasks can be added here
            # For now, just keep the app alive
            if mqtt.is_mqtt_connected():
                # mqtt.send_microcontroller_health_check(client)
                
                pass
            
            time.sleep(1)

    except KeyboardInterrupt:
        logging.info("Shutting down application...")




if __name__ == "__main__":
    main()

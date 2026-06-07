from serial import Serial
import json
import logging
import time
import threading
from dotenv import load_dotenv
import os
import mqtt


# ---------- GLOBAL VARIABLES --------------

SERIAL_CONNECTED = False
RESTART_DELAY = 2  # seconds

# ---------- SERIAL PORT VARIABLES ----------
load_dotenv()

port = os.getenv("SERIAL_PORT", "/dev/ttyUSB0")
baudrate = int(os.getenv("SERIAL_BAUDRATE", "9600"))
timeout = float(os.getenv("SERIAL_TIMEOUT", "1"))  # seconds
parity = os.getenv("SERIAL_PARITY", "N")
stopbits = int(os.getenv("SERIAL_STOPBITS", "1"))
bytesize = int(os.getenv("SERIAL_BYTESIZE", "8"))

# ---------- LOGGING CONFIGURATION ----------

logging.basicConfig(level=logging.INFO)


# ---------- SERIAL CONNECTION SETUP ----------

def create_serial_connection():
    try:
        ser = Serial(
            port=port,
            baudrate=baudrate,
            timeout=timeout,
            parity=parity,
            stopbits=stopbits,
            bytesize=bytesize
        )
        logging.info(f"Serial connection established on {port} at {baudrate} baud.")
        return ser
    except Exception as e:
        logging.error(f"Failed to establish serial connection: {e}")
        return None
    
    
def close_serial_connection(ser: Serial):
    try:
        if ser and ser.is_open:
            ser.close()
            logging.info("Serial connection closed.")
    except Exception as e:
        logging.error(f"Failed to close serial connection: {e}")
        
def is_serial_connected(ser: Serial) -> bool:
    return ser is not None and ser.is_open



# ---------- SERIAL READ/WRITE OPERATIONS ----------

def read_from_serial(ser: Serial, num_bytes: int = 1024) -> str:
    try:
        if is_serial_connected(ser):
            return ser.readline().decode("utf-8", errors="ignore").strip()
        return ""
    except Exception as e:
        logging.error(f"Error reading from serial: {e}")
        return ""
    
def write_to_serial(ser: Serial, data: str) -> bool:
    try:
        if is_serial_connected(ser):
            ser.write(data.encode('utf-8'))
            logging.info(f"Wrote data to serial: {data}")
            return True
        else:
            logging.warning("Attempted to write to a closed serial connection.")
            return False
    except Exception as e:
        logging.error(f"Error writing to serial: {e}")
        return False
    

 # constant thread to receive data from serial asynchronously
def serial_read_thread(ser, callback):
    def supervisor():
        logging.info("Serial supervisor thread started")

        while True:
            try:
                logging.info("Starting serial read loop")

                while ser and ser.is_open:
                    line = ser.readline().decode("utf-8", errors="ignore").strip()
                    if line:
                        callback(line)

            except Exception as e:
                logging.error(f"Serial thread crashed: {e}", exc_info=True)

                # Attempt recovery
                try:
                    if ser and ser.is_open:
                        ser.close()
                except Exception:
                    pass

                logging.info(f"Restarting serial thread in {RESTART_DELAY}s...")
                time.sleep(RESTART_DELAY)

                # Try reopening the serial port
                try:
                    ser.open()
                except Exception as e:
                    logging.error(f"Failed to reopen serial port: {e}")
                    time.sleep(RESTART_DELAY)

    thread = threading.Thread(
        target=supervisor,
        daemon=True
    )
    thread.start()

# Example callback function to process received serial data
def process_serial_data(data: str):
    logging.info(f"Received data from serial: {data}")
    
    
# thread implementation can be started like this:
# ser = create_serial_connection()
# serial_thread = serial_read_thread(ser, process_serial_data)


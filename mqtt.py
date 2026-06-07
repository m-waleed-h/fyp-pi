from paho.mqtt import client as mqtt_client
import random
import logging
import time
import sys
import os
import json
from dotenv import load_dotenv
from utils import *
from serial_control import *
from traffic_light import *


# ---------- GLOBAL VARIABLES --------------

MQTT_CONNECTED = False
SERIAL_CONNECTED = False

# ---------- LOAD ENV VARIABLES --------------

load_dotenv()

broker = os.getenv("MQTT_BROKER")
port = int(os.getenv("MQTT_PORT", 8883))
username = os.getenv("MQTT_USER")
password = os.getenv("MQTT_PASSWORD")
client_id = os.getenv("CLIENT_ID")
ssl_enabled = os.getenv("MQTT_SSL", "false").lower() == "true"


logging.basicConfig(level=logging.INFO)

# load topics

COMPUTE_BOARD_TOPIC = os.getenv("COMPUTE_BOARD_TOPIC")
MICROCONTROLLER_TOPIC = os.getenv("MICROCONTROLLER_TOPIC")
TRAFFIC_LIGHT_TOPIC = os.getenv("TRAFFIC_LIGHT_TOPIC")
JUNCTION_TOPIC = os.getenv("JUNCTION_TOPIC")
TRAFFIC_LIGHT_CONFIG_TOPIC = os.getenv("TRAFFIC_LIGHT_CONFIG_TOPIC")
JUNCTION_CONFIG_TOPIC = os.getenv("JUNCTION_CONFIG_TOPIC")
LOG_TOPIC = os.getenv("LOG_TOPIC")
INFORM_TOPIC = os.getenv("INFORM_TOPIC")
MAIN_CONFIG_TOPIC = os.getenv("MAIN_CONFIG_TOPIC")


# ---------- CALLBACKS ---------------------

def on_connect(client, userdata, flags, reason_code, properties):
    global MQTT_CONNECTED
    if reason_code == 0:
        MQTT_CONNECTED = True
        logging.info("Connected to MQTT Broker")
        subscribe_topics(client) ## Subscribe to topics upon successful connection
    elif reason_code == 5:
        MQTT_CONNECTED = False
        logging.error("MQTT authentication failed (wrong username/password)")
        client.disconnect()
    else:
        MQTT_CONNECTED = False
        logging.error(f"MQTT connection failed, reason code: {reason_code}")

def on_disconnect(client, userdata, reason_code, properties=None, *args):
    """Handles all disconnects safely, even auth failures"""
    global MQTT_CONNECTED
    if reason_code == 5:
        MQTT_CONNECTED = False
        logging.error("Disconnected due to authentication failure.")
    else:
        MQTT_CONNECTED = False
        logging.warning(f"Disconnected from MQTT (reason: {reason_code})")

def on_log(client, userdata, level, buf):
    logging.debug(f"MQTT log: {buf}")
    
def handle_serial_message(client, raw_data: str):
    
    logging.info(f"Received data from serial: {raw_data}")
    
    data_type, payload = classify_serial_data(raw_data)

    if not data_type:
        return

    if data_type == "light-status-update":
        send_Light_Status_Update(client, payload)
    elif data_type == "junction_status_update":
        send_junction_status_update(client, payload)
    elif data_type == 'junction_config_update':
        send_junction_config_update(client, payload)
            
    elif data_type == 'traffic_light_config_update':
        send_traffic_light_config_update(client, payload)
    elif data_type == 'inform_message':
        send_inform_message(client, payload)
            
    elif data_type == 'microcontroller_health_update':
        send_microcontroller_health_check(client, payload)
    elif data_type == 'error_report':
        send_error_report(client, payload)
    else:
        logging.warning(f"Unknown serial data type: {data_type}")




# ---------- MQTT SETUP --------------------

def connect_mqtt():
    client = mqtt_client.Client(
        client_id=client_id,
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2,
        protocol=mqtt_client.MQTTv311
    )

    client.username_pw_set(username, password)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_log = on_log

    client.reconnect_delay_set(min_delay=1, max_delay=30)

    client.connect(broker, port, keepalive=60)

    return client

def is_mqtt_connected() -> bool:
    return MQTT_CONNECTED

# ---------- PUBLISH FUNCTION ----------
def publish(client: mqtt_client.Client, topic: str, payload: dict, qos: int = 1):
    """
    Publishes a JSON payload to the given topic.
    """
    if not is_mqtt_connected():
        logging.error("Cannot publish message: MQTT client is not connected.")
        return
    
    try:
        message = json.dumps(payload)
        result = client.publish(topic, message, qos=qos)
        status = result[0]
        if status == 0:
            logging.info(f"Sent `{message}` to topic `{topic}`")
        else:
            logging.error(f"Failed to send message to topic {topic}")
    except Exception as e:
        logging.error(f"Exception during publish: {e}")


# ---------- SUBSCRIBE FUNCTION ----------
def subscribe(client: mqtt_client.Client, topic: str, qos: int = 1):
    """
    Subscribes to a topic and logs incoming messages.
    """

    def on_message(client, userdata, msg):
        logging.info(f"Received `{msg.payload.decode()}` from `{msg.topic}` topic")
    

    client.subscribe(topic, qos=qos)
    client.on_message = on_message
    logging.info(f"Subscribed to topic `{topic}`")
    
    

# ------------ WORK FUNCTIONS --------------

def subscribe_topics(client: mqtt_client.Client):
    
    subscribe(client, LOG_TOPIC)
    subscribe(client, JUNCTION_CONFIG_TOPIC)
    subscribe(client, TRAFFIC_LIGHT_CONFIG_TOPIC)
    subscribe(client, MAIN_CONFIG_TOPIC)
    subscribe(client, INFORM_TOPIC)
    
    

def send_microcontroller_health_check(client: mqtt_client.Client,mcu_health_data: any):
    
    # pull data from mcu_health_data in json or load default values
    
    device_serial = mcu_health_data["device-serial"] if "device-serial" in mcu_health_data else "unknown-serial"
    status = mcu_health_data["status"] if "status" in mcu_health_data else "unknown-status"
    rtc_time = mcu_health_data["rtc-time"] if "rtc-time" in mcu_health_data else {}
    rtc_status = mcu_health_data["rtc-status"] if "rtc-status" in mcu_health_data else "unknown-rtc-status"
    oled_status = mcu_health_data["oled-status"] if "oled-status" in mcu_health_data else "unknown-oled-status"
    serial_status = mcu_health_data["serial-status"] if "serial-status" in mcu_health_data else "disconnected"
    number_of_lights_connected = mcu_health_data["number-of-lights-connected"] if "number-of-lights-connected" in mcu_health_data else 0
    
    payload = {
        "timestamp": int(time.time()),
        "device-serial" : device_serial,
        "status": status,
        "rtc-time" : rtc_time,
        "rtc-status" : rtc_status,
        "oled-status" : oled_status,
        "serial-status" : serial_status,
        "number-of-lights-connected" : number_of_lights_connected
    }
    publish(client, MICROCONTROLLER_TOPIC, payload)
    

def send_compute_board_health_check(client: mqtt_client.Client, ser: Serial = None):
    
    #get network info
    
    net_info = get_host_network_info()
    
    # get mqtt connection status
    
    broker_status = "connected" if is_mqtt_connected() else "disconnected"
    ssl_enabled_str = "true" if ssl_enabled else "false"
    
    # get serial connection status
    is_serial_connected_str = "connected" if is_serial_connected(ser) else "disconnected"
    # is_serial_connected_str = "connected" 
    
    
    payload = {
        "timestamp" : int(time.time()),
        "device-name" : net_info["device-name"],
        "mac-address" : net_info["mac-address"],
        "network": {
            "ip-address" : net_info["network"]["ip-address"],
            "subnet-mask" : net_info["network"]["subnet-mask"],
            "gateway" : net_info["network"]["gateway"],
            "dns" : net_info["network"]["dns"],
        },
        "broker": {
            "status" : broker_status,
            "url" : broker,
            "port" : port,
            "ssl" : ssl_enabled_str,
            "username" : username,
            "client-id" : client_id
            
        },
        
        "important-topics" : {
            "logs": LOG_TOPIC,
            "inform": INFORM_TOPIC,
            "config": MAIN_CONFIG_TOPIC
            
        },
        
        "serial-coms" :{
            "status" : is_serial_connected_str,
            "port" : os.getenv("SERIAL_PORT"),
            "baudrate" : int(os.getenv("SERIAL_BAUDRATE", "115200")),
            "stop-bits" : int(os.getenv("SERIAL_STOPBITS", "1")),
            "parity" : os.getenv("SERIAL_PARITY", "N"),
            "start-bits" : int(os.getenv("SERIAL_STARTBITS", "1")),
        },
        
        "number-of-junctions-connected" : int(os.getenv("NUMBER_OF_JUNCTIONS", "0")),
        
    }
    publish(client, COMPUTE_BOARD_TOPIC, payload)
    

def send_Light_Status_Update(client: mqtt_client.Client, light_data: dict):
    logging.info(f"Preparing to send Light Status Update: {light_data}")
    try:
        light_num = light_data.get("light-num")
        junction_num = light_data.get("junction-num")
        
        # Access nested status data
        status = light_data.get("status", {})
        red = status.get('red', "OFF")
        yellow = status.get('yellow', "OFF")
        green = status.get('green', "OFF")
        
        # Access nested timings data
        timings = light_data.get("timings", {})
        red_time = str(timings.get('red-time', "None"))
        yellow_time = str(timings.get('yellow-time', "None"))
        green_time = str(timings.get('green-time', "None"))
        
        # Get current_time from light_data or use system time
        current_time_data = light_data.get("current-time", {})
        
        payload = {
            "timestamp": light_data.get("timestamp", int(time.time())),
            "junction-num": junction_num,
            "light-num": light_num,
            "status": {
                "red": red,
                "yellow": yellow,
                "green": green
            },
            "timings": {
                "red-time": red_time,
                "yellow-time": yellow_time,
                "green-time": green_time
            },
            "current-time": {
                "day": current_time_data.get("day", int(time.strftime("%d"))),
                "month": current_time_data.get("month", int(time.strftime("%m"))),
                "year": current_time_data.get("year", int(time.strftime("%Y"))),
                "hour": current_time_data.get("hour", int(time.strftime("%H"))),
                "minute": current_time_data.get("minute", int(time.strftime("%M"))),
                "second": current_time_data.get("second", int(time.strftime("%S")))
            }
        }
        
        publish(client, TRAFFIC_LIGHT_TOPIC, payload)
        
    except json.JSONDecodeError:
        logging.error("Failed to decode Light Status Update JSON.")
        return
    
def send_junction_status_update(client, junction_data: dict):
   try:
    junction_num = junction_data.get("junction-num")
    junction_num = junction_data.get("junction-num")
    # 16 lights
    
    light_num_1 = junction_data.get("light-num-1") if "light-num-1" in junction_data else "No"
    light_num_2 = junction_data.get("light-num-2") if "light-num-2" in junction_data else "No"
    light_num_3 = junction_data.get("light-num-3") if "light-num-3" in junction_data else "No"
    light_num_4 = junction_data.get("light-num-4") if "light-num-4" in junction_data else "No"
    light_num_5 = junction_data.get("light-num-5") if "light-num-5" in junction_data else "No"
    light_num_6 = junction_data.get("light-num-6") if "light-num-6" in junction_data else "No"
    light_num_7 = junction_data.get("light-num-7") if "light-num-7" in junction_data else "No"
    light_num_8 = junction_data.get("light-num-8") if "light-num-8" in junction_data else "No"
    light_num_9 = junction_data.get("light-num-9") if "light-num-9" in junction_data else "No"
    light_num_10 = junction_data.get("light-num-10") if "light-num-10" in junction_data else "No"
    light_num_11 = junction_data.get("light-num-11") if "light-num-11" in junction_data else "No"
    light_num_12 = junction_data.get("light-num-12") if "light-num-12" in junction_data else "No"
    light_num_13 = junction_data.get("light-num-13") if "light-num-13" in junction_data else "No"
    light_num_14 = junction_data.get("light-num-14") if "light-num-14" in junction_data else "No"
    light_num_15 = junction_data.get("light-num-15") if "light-num-15" in junction_data else "No"
    light_num_16 = junction_data.get("light-num-16") if "light-num-16" in junction_data else "No"
    
    
    payload = {
        "timestamp": int(time.time()),
        "junction-num": junction_num,
        "light_num_1": light_num_1,
        "light_num_2": light_num_2,
        "light_num_3": light_num_3,
        "light_num_4": light_num_4,
        "light_num_5": light_num_5,
        "light_num_6": light_num_6,
        "light_num_7": light_num_7,
        "light_num_8": light_num_8,
        "light_num_9": light_num_9,
        "light_num_10": light_num_10,
        "light_num_11": light_num_11,
        "light_num_12": light_num_12,
        "light_num_13": light_num_13,
        "light_num_14": light_num_14,
        "light_num_15": light_num_15,
        "light_num_16": light_num_16,
        
    }
    
    publish(client, JUNCTION_TOPIC, payload)
    
   except json.JSONDecodeError:
       logging.error("Failed to decode Junction Status Update JSON.")
       return

def send_junction_config_update(client, junction_config_data: dict):
    
    try:
        junction_num = junction_config_data.get("junction-num")
        command_accepted = junction_config_data.get("command-accepted") if "command-accepted" in junction_config_data else False
        error_code = junction_config_data.get("error-code") if "error-code" in junction_config_data else None
        
        payload = {
            "timestamp": int(time.time()),
            "junction-num": junction_num,
            "command-accepted": command_accepted,
            "error-code": error_code
        }
        
        publish(client, JUNCTION_CONFIG_TOPIC, payload)
        
    except json.JSONDecodeError:
        logging.error("Failed to decode Junction Config Update JSON.")
        return



def send_traffic_light_config_update(client, traffic_light_config_data: dict):
    try:
        light_num = traffic_light_config_data.get("light-num")
        command_accepted = traffic_light_config_data.get("command-accepted") if "command-accepted" in traffic_light_config_data else False
        error_code = traffic_light_config_data.get("error-code") if "error-code" in traffic_light_config_data else None
        
        payload = {
            "timestamp": int(time.time()),
            "light-num": light_num,
            "command-accepted": command_accepted,
            "error-code": error_code
        }
        
        publish(client, TRAFFIC_LIGHT_CONFIG_TOPIC, payload)
        
    except json.JSONDecodeError:
        logging.error("Failed to decode Traffic Light Config Update JSON.")
        return
    
    
def send_inform_message(client, inform_data: dict):
    
    try:
        
        command_accepted = inform_data.get("command-accepted") if "command-accepted" in inform_data else False
        error_code = inform_data.get("error-code") if "error-code" in inform_data else None
        
        payload = {
            "timestamp": int(time.time()),
            "command-accepted": command_accepted,
            "error-code": error_code
        }
        
        publish(client, JUNCTION_CONFIG_TOPIC, payload)
        
    except json.JSONDecodeError:
        logging.error("Failed to decode Junction Config Update JSON.")
        return

def send_error_report(client, error_report_data: dict):
    try:
        error_code = error_report_data.get("error-code") if "error-code" in error_report_data else None
        
        payload = {
            "timestamp": int(time.time()),
            "error-code": error_code
        }
        
        publish(client, JUNCTION_CONFIG_TOPIC, payload)
        
    except json.JSONDecodeError:
        logging.error("Failed to decode Junction Config Update JSON.")
        return

        
    


# ---------- MAIN LOOP ---------------------

def run_mqtt():
    client = connect_mqtt()
    client.loop_start()

    ser = create_serial_connection()

    if ser:
        logging.info("Starting serial read thread...")
        serial_read_thread(
            ser,
            lambda data: handle_serial_message(client, data)
        )

    try:
        while True:
            if ser:
                send_compute_board_health_check(client, ser)
                pass
            time.sleep(1)

    except KeyboardInterrupt:
        logging.info("Shutting down system...")

    finally:
        try:
            if ser:
                close_serial_connection(ser)
        except Exception:
            pass

        try:
            client.loop_stop()
            client.disconnect()
        except Exception:
            pass

        sys.exit(0)



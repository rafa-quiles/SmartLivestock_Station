# #weigth calibration program used to set up the stations
# from hx711 import HX711
# import time

# DOUT_PIN = 19
# SCK_PIN = 18

# scale = HX711(dout=DOUT_PIN, pd_sck=SCK_PIN, gain=128)

# def get_average_reading(samples=20):
#     readings = []

#     for i in range(samples):
#         readings.append(scale.read())
#         time.sleep_ms(100)

#     return sum(readings) / len(readings)


# print("Remove all weight from the platform.")
# time.sleep(3)

# zero_offset = get_average_reading()

# print("ZERO OFFSET:", zero_offset)

# input("Place a known weight on the platform and press Enter...")

# loaded_reading = get_average_reading()

# print("LOADED READING:", loaded_reading)

# known_weight = float(input("Enter known weight in pounds (lb): "))

# calibration_factor = (
#     loaded_reading - zero_offset
# ) / known_weight

# print("ZERO OFFSET:", zero_offset)
# print("CALIBRATION FACTOR:", calibration_factor)

# print("Testing measurements in pounds...")

# while True:
#     raw = get_average_reading(5)

#     weight = (raw - zero_offset) / calibration_factor

#     print("Raw:", raw, "| Weight:", round(weight, 3), "lb")

#     time.sleep(1)

#main program, the stations will run this automatically after being manually calibrated
import network
import time
import json
import ntptime
from machine import Pin
from umqtt.simple import MQTTClient
from hx711 import HX711

# Wi-Fi configuration
# -----------------------------
#manually add the wifi and its password
WIFI_SSID = "wifi_network"
WIFI_PASSWORD = "wifi_password"


# MQTT configuration
# -----------------------------
MQTT_BROKER = "000.000.00.00"
MQTT_PORT = 8883
MQTT_TOPIC = b"livestock/water"
MQTT_STATUS_TOPIC = b"livestock/status"

MQTT_USERNAME = "esp32-water-user-1"
MQTT_PASSWORD = "password" # change to mqtt pasword

CLIENT_ID = "esp32-water-station-00001"

# Station configuration
# -----------------------------
STATION_ID = "00001"#change based on station number

# HX711 configuration
# -----------------------------
DOUT_PIN = 19
SCK_PIN = 18

scale = HX711(
    dout=DOUT_PIN,
    pd_sck=SCK_PIN,
    gain=128
)

# Replace these after calibrating your load cell.
ZERO_OFFSET = 70203.3
CALIBRATION_FACTOR = -45144.56

# Measurement configuration
# -----------------------------
SEND_INTERVAL = 1200 #20 minutes in seconds
# Placeholder until battery voltage measurement
# is implemented using an ESP32 ADC voltage divider.
BATTERY_PERCENT = 100.0


# Wi-Fi connection
# -----------------------------
wifi = network.WLAN(network.STA_IF)


def connect_wifi():
    wifi.active(True)

    if wifi.isconnected():
        return True

    print("Connecting to Wi-Fi...")
    wifi.connect(WIFI_SSID, WIFI_PASSWORD)

    timeout = 20
    start = time.time()

    while not wifi.isconnected():
        if time.time() - start > timeout:
            print("Wi-Fi connection failed.")
            return False

        time.sleep(1)

    print("Wi-Fi connected!")
    print("ESP32 IP:", wifi.ifconfig()[0])

    return True


# Time synchronization
# -----------------------------
def synchronize_time():
    try:
        ntptime.settime()
        print("Time synchronized.")
        return True

    except Exception as error:
        print("NTP synchronization failed:", error)
        return False


def get_timestamp():
    current = time.localtime()

    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
        current[0],
        current[1],
        current[2],
        current[3],
        current[4],
        current[5]
    )


# Read load cell
# -----------------------------
def read_measurement():
    readings = []

    for _ in range(5):
        readings.append(scale.read())
        time.sleep_ms(100)

    raw_value = sum(readings) / len(readings)

    weight = (raw_value - ZERO_OFFSET) / CALIBRATION_FACTOR

    return round(weight, 3)


# MQTT connection
# -----------------------------
mqtt = None
import ssl

def connect_mqtt():
    global mqtt

    print("Step 1: Reading certificate")

    with open("ca.crt", "r") as cert_file:
        ca_cert = cert_file.read()

    print("Step 2: Certificate loaded")

    print("Step 3: Creating SSL context")

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_verify_locations(cadata=ca_cert)

    print("Step 4: Creating MQTT client")

    mqtt = MQTTClient(
        client_id=CLIENT_ID,
        server=MQTT_BROKER,
        port=MQTT_PORT,
        user=MQTT_USERNAME,
        password=MQTT_PASSWORD,
        keepalive=60,
        ssl=True,
        ssl_params={
            "server_hostname": "water-pi.local",
#             "context": context
        }
    )

    print("Step 5: Connecting to broker")

    mqtt.connect()

    print("Connected to MQTT broker!")
    
# Publish measurement
# -----------------------------
def send_measurement():
    measurement = read_measurement()

    data = {
        "station_id": STATION_ID,
        "measurement": measurement,
        "battery": float(BATTERY_PERCENT),
        "t": get_timestamp()
    }

    payload = json.dumps(data)

    print("Sending measurement:")
    print(payload)

    mqtt.publish(
        MQTT_TOPIC,
        payload.encode("utf-8"),
        qos=0
    )

    print("Measurement published successfully.")

# Main program
# -----------------------------
def main():
    global mqtt

    while not connect_wifi():
        time.sleep(5)
        
    synchronize_time()
    
    while True:
        try:
            if not wifi.isconnected():
                print("Wi-Fi disconnected. Reconnecting...")
                if not connect_wifi():
                    time.sleep(5)
                    continue

            if mqtt is None:
                connect_mqtt()

            send_measurement()

        except Exception as error:
            print("Communication error:", repr(error))

            try:
                if mqtt is not None:
                    mqtt.disconnect()
            except Exception:
                pass

            mqtt = None
            time.sleep(2)
            continue
        time.sleep(SEND_INTERVAL)

main()
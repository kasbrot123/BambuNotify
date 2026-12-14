#!/usr/bin/python3


import json
import ssl
import time
import urllib.parse
import urllib.request
import paho.mqtt.client as mqtt
import os

"""

Script for notification via telegram bot when print job is finished. It catches
the mqtt communication of the printer and sends a message when the printer is
finished or fails. Add bot token and chat id for a telegram message. Adjust the
pin code of the printer since some mad men always change the code.

-> Run the script and it will show you if you have a connection.

python bambu_printjob_notify.py

>> Verbunden mit Drucker (Code: Success)
>> Statuswechsel: None -> FINISH
>> Statuswechsel: FINISH -> RUNNING
>> Statuswechsel: RUNNING -> FINISH (notification is sent)

>> Statuswechsel: IDLE -> PREPARE
>> Statuswechsel: PREPARE -> RUNNING



requirements:

    pip install paho-mqtt


"""


ACCESS_CODE = "12345678"



# this is the ip and serial number of the printer
PRINTER_IP = "192.168.1.50"
SERIAL = "01P00A000000000"

# this is the bot token
BOT_TOKEN = "123456:ABC-DEF..."
CHAT_ID = "123456789"


################################################################################
# code

last_state = None
NAME_NOT_FOUND = "Unbekanntes Modell"
job_name = NAME_NOT_FOUND


def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


def send_notification(text: str):
    send_telegram(text)
    # or any other messenger implementation
    # webex, email, ...


def on_connect(client, userdata, flags, reason_code, properties=None):
    print(f"Verbunden mit Drucker (Code: {reason_code})", flush=True)
    client.subscribe(f"device/{SERIAL}/report")


def on_message(client, userdata, msg):
    global last_state, job_name
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        print_data = payload.get("print", {})
        state = print_data.get("gcode_state")

        print_job_name = print_data.get("subtask_name")
        if print_job_name is not None:
            job_name = print_job_name


        if state and state != last_state:
            print(f"Statuswechsel: {last_state} -> {state}", flush=True)
            # print('print_data:', print_data)
            # job_name = print_data.get("subtask_name") or NAME_NOT_FOUND


            if state == "FINISH" and last_state in ("RUNNING", "PAUSE"):
                # job_name = print_data.get("subtask_name") or NAME_NOT_FOUND
                send_notification(f"3D-Druck fertig: {job_name}")
                job_name = NAME_NOT_FOUND

            elif state == "FAILED" and last_state in ("RUNNING", "PAUSE"):
                # job_name = print_data.get("subtask_name") or NAME_NOT_FOUND
                send_notification(f"3D-Druck fehlgeschlagen/abgebrochen: {job_name}")
                job_name = NAME_NOT_FOUND

            elif state == "RUNNING" and last_state in ("IDLE", "PREPARE"):
                # job_name = print_data.get("subtask_name") or NAME_NOT_FOUND
                send_notification(f"3D-Druck gestartet: {job_name}")

            elif state == "PAUSE" and last_state == "RUNNING":
                # job_name = print_data.get("subtask_name") or NAME_NOT_FOUND
                send_notification(f"3D-Druck hat pausiert, vielleicht ein Problem: {job_name}")

            last_state = state
    except Exception as e:
        print(f"Fehler beim Verarbeiten: {e}", flush=True)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set("bblp", ACCESS_CODE)

context = ssl.create_default_context()
context.check_hostname = False
context.verify_mode = ssl.CERT_NONE
client.tls_set_context(context)

client.on_connect = on_connect
client.on_message = on_message

while True:
    try:
        client.connect(PRINTER_IP, 8883, 60)
        client.loop_forever()
    except Exception as e:
        print(f"Verbindung verloren ({e}), neuer Versuch in 10 Sekunden...", flush=True)
        time.sleep(10)

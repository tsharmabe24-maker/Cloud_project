
import json
import os
import random
import time
from pathlib import Path

from dotenv import load_dotenv
from awsiot import mqtt_connection_builder
from awscrt import mqtt


# Load project environment variables
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


# AWS IoT configuration
ENDPOINT = os.getenv("AWS_IOT_ENDPOINT")
CLIENT_ID = os.getenv(
    "AWS_IOT_CLIENT_ID",
    "EnvironmentalSensor01"
)
TOPIC = os.getenv(
    "AWS_IOT_TOPIC",
    "environment/sensors"
)


# Certificate paths
CERT_DIR = PROJECT_ROOT / "certificates"

CERTIFICATE_PATH = CERT_DIR / "device-certificate.pem.crt"
PRIVATE_KEY_PATH = CERT_DIR / "private-key.pem.key"
ROOT_CA_PATH = CERT_DIR / "AmazonRootCA1.pem"


def check_configuration():

    if not ENDPOINT:
        raise ValueError(
            "AWS_IOT_ENDPOINT is missing from .env"
        )

    required_files = [
        CERTIFICATE_PATH,
        PRIVATE_KEY_PATH,
        ROOT_CA_PATH
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Certificate file not found: {file_path}"
            )


def generate_sensor_data():

    temperature = round(
        random.uniform(25.0, 40.0), 2
    )

    humidity = round(
        random.uniform(30.0, 90.0), 2
    )

    air_quality = random.randint(
        50, 200
    )

    return {
        "deviceId": CLIENT_ID,
        "temperature": temperature,
        "humidity": humidity,
        "airQuality": air_quality,
        "timestamp": int(time.time())
    }


def main():

    check_configuration()

    print("Connecting to AWS IoT Core...")
    print("Endpoint:", ENDPOINT)
    print("Client ID:", CLIENT_ID)
    print("Topic:", TOPIC)

    mqtt_connection = mqtt_connection_builder.mtls_from_path(
        endpoint=ENDPOINT,
        cert_filepath=str(CERTIFICATE_PATH),
        pri_key_filepath=str(PRIVATE_KEY_PATH),
        ca_filepath=str(ROOT_CA_PATH),
        client_id=CLIENT_ID,
        clean_session=True,
        keep_alive_secs=30
    )

    try:

        connect_future = mqtt_connection.connect()
        connect_future.result(timeout=15)

        print("Connected to AWS IoT Core!")
        print("Publishing sensor readings every 5 seconds.")

        while True:

            sensor_data = generate_sensor_data()

            payload = json.dumps(sensor_data)

            publish_future, packet_id = (
                mqtt_connection.publish(
                    topic=TOPIC,
                    payload=payload,
                    qos=mqtt.QoS.AT_LEAST_ONCE
                )
            )

            publish_future.result(timeout=10)

            print("Published:", payload)

            time.sleep(5)

    except KeyboardInterrupt:

        print("\nStopping sensor simulator...")

    finally:

        disconnect_future = mqtt_connection.disconnect()
        disconnect_future.result(timeout=10)

        print("Disconnected from AWS IoT Core.")


if __name__ == "__main__":
    main()

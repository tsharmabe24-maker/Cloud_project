# Server Room Environmental Monitoring System

A cloud-based environmental monitoring dashboard using AWS IoT, Lambda, DynamoDB, SNS, API Gateway, Cognito, and a Flask web application.

## Project overview

The system monitors temperature, humidity, and air quality in a server room. A sensor or Python simulator publishes readings to AWS IoT Core using MQTT. The cloud backend processes and stores readings, checks configured thresholds, generates incidents/notifications, and provides APIs for a technician dashboard.

Technicians sign in through Amazon Cognito, view incidents, acknowledge them, submit maintenance reports, and record resolution notes.

## Architecture and workflow

```text
Sensor / Python simulator
    | MQTT publish to environment/sensors
    v
AWS IoT Core
    | IoT Rule
    v
Lambda: ProcessSensorData
    |------------------> DynamoDB: EnvironmentalReadings
    |------------------> Amazon SNS (threshold alerts)

Flask dashboard <---- Cognito (technician authentication)
    |
    | HTTPS requests
    v
Amazon API Gateway
    | GET /readings ----------------> GetSensorReadings Lambda
    | GET /incidents ---------------> GetIncidents Lambda
    | POST /incidents/update -------> UpdateIncident Lambda
                                          |
                                          v
                               DynamoDB: EnvironmentalIncidents
```

### Workflow details

1. The simulator in `simulator/aws_mqtt_sensor.py` generates sensor readings and publishes them to MQTT topic `environment/sensors`.
2. AWS IoT Core receives the message. An IoT Rule forwards matching messages to `ProcessSensorData`.
3. `ProcessSensorData` processes the reading, stores it in `EnvironmentalReadings`, checks thresholds, and sends an SNS notification when a threshold is exceeded.
4. `GetSensorReadings` reads `EnvironmentalReadings` and returns readings through `GET /readings`.
5. `GetIncidents` checks readings against thresholds and returns incident details through `GET /incidents`. It should also merge saved technician action fields from `EnvironmentalIncidents` so acknowledgement/report status remains visible after refresh.
6. The technician signs in using Cognito and uses the Flask dashboard.
7. When the technician acknowledges, submits a report, or resolves an incident, Flask sends a JSON request to `POST /incidents/update`.
8. API Gateway invokes `UpdateIncident`, which saves technician action data in `EnvironmentalIncidents`.

## Thresholds

Current example thresholds configured in the project:

| Parameter | Alert condition |
|---|---:|
| Temperature | Above 35°C |
| Humidity | Above 80% |
| Air quality | Above 150 |

Update the Lambda configuration/code if you change these values.

## AWS Lambda functions

| Function | Responsibility |
|---|---|
| `ProcessSensorData` | Process MQTT readings, store them, check thresholds, and send SNS alerts |
| `GetSensorReadings` | Read sensor data from DynamoDB for the dashboard |
| `GetIncidents` | Derive incidents from readings and include saved technician action details |
| `UpdateIncident` | Save acknowledge, maintenance report, and resolve actions |

## DynamoDB tables

- **EnvironmentalReadings**: sensor readings received from IoT Core.
- **EnvironmentalIncidents**: technician action details such as last action, acknowledgement time, maintenance report, and resolution note.

Important: `UpdateIncident` must use the exact key schema of `EnvironmentalIncidents`. The current code uses `device_id` as the partition key. If the table has a sort key or a different partition key, update the Lambda `Key` accordingly. For a production design, a unique incident ID is preferable to using only a device ID, because one device can generate multiple incidents.

## API routes

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/readings` | Retrieve sensor readings |
| `GET` | `/incidents` | Retrieve environmental incidents |
| `POST` | `/incidents/update` | Save a technician action |

Current API Gateway base URL (Mumbai / `ap-south-1`):

```text
https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com
```

Example readings endpoint:

```text
https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com/readings
```

## Technologies and why they are used

| Technology | Purpose |
|---|---|
| Python | Simulator and backend programming language |
| MQTT | Lightweight sensor-to-cloud messaging protocol |
| AWS IoT Core | Securely receives device messages |
| AWS IoT Rule | Routes topic messages to Lambda |
| AWS Lambda | Runs backend processing without managing servers |
| DynamoDB | Stores readings and technician actions |
| Amazon SNS | Sends threshold notifications |
| API Gateway | Exposes backend functions as HTTP API routes |
| Amazon Cognito | Technician authentication |
| Flask | Web dashboard and session handling |
| CloudWatch | Lambda logs and troubleshooting |

## Local setup

### Requirements

- Python 3
- AWS resources configured in Mumbai (`ap-south-1`)
- IoT device certificate/private key for the simulator
- Cognito user and app client
- Python packages used by the project (typically Flask, boto3, requests, and python-dotenv)

Install dependencies from the project root if a requirements file exists:

```bash
pip install -r requirements.txt
```

### Environment configuration

Create a `.env` file in the project root. Use the exact variable names expected by your `dashboard/app.py`; do not add duplicate keys. Example values/placeholders:

```env
FLASK_SECRET_KEY=replace_with_a_new_random_secret
COGNITO_USER_POOL_ID=your_user_pool_id
COGNITO_CLIENT_ID=your_app_client_id
COGNITO_CLIENT_SECRET=your_app_client_secret
COGNITO_DOMAIN=https://your-cognito-domain.auth.ap-south-1.amazoncognito.com
COGNITO_REDIRECT_URI=http://localhost:5000/callback
READINGS_API_URL=https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com/readings
INCIDENTS_API_URL=https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com/incidents
UPDATE_INCIDENT_API_URL=https://sbvbfbmm16.execute-api.ap-south-1.amazonaws.com/incidents/update
```

Never commit `.env`, AWS credentials, Cognito secrets, IoT private keys, or certificates to a public repository. Rotate any secret that was exposed.

### Run the Flask dashboard

From the project root:

```bash
python dashboard/app.py
```

Open `http://localhost:5000` in a browser.

The Flask dashboard is currently run locally for development. The AWS backend and API Gateway are cloud-based. To make the website publicly accessible, host Flask on a service such as AWS App Runner, Elastic Beanstalk, or EC2, then update Cognito callback/logout URLs and application API configuration accordingly.

## Sensor simulator

Simulator script:

```text
simulator/aws_mqtt_sensor.py
```

Certificate directory:

```text
certificates/
```

The simulator publishes to `environment/sensors`. Run it using the options/configuration defined in the script.

## Security

- Keep account credentials, Cognito client secret, Flask secret, and IoT private key private.
- Use least-privilege IAM policies for Lambda functions.
- Ensure Cognito callback/logout URLs exactly match the app URL.
- Use HTTPS when hosting the dashboard publicly.
- Do not commit `.env` or certificate/private-key files.

## Troubleshooting

**No sensor data:** Confirm the simulator is running, MQTT topic is `environment/sensors`, IoT Rule is enabled, Lambda permission is present, and `EnvironmentalReadings` exists in `ap-south-1`.

**API error:** Check API Gateway route/integration, API URL, Lambda logs, environment variables, and IAM permissions.

**Technician action fails:** Confirm `POST /incidents/update` exists and invokes `UpdateIncident`; `TABLE_NAME` is exactly `EnvironmentalIncidents` with no leading/trailing spaces; the table is in Mumbai; and the Lambda key matches the table key schema.

**Action saves but UI returns Pending:** Ensure `GetIncidents` merges action records from `EnvironmentalIncidents` with incidents derived from sensor readings.

## Project outcome

This project demonstrates an end-to-end cloud monitoring workflow: MQTT-based data collection, serverless processing, DynamoDB storage, threshold-based SNS alerts, HTTP APIs, Cognito authentication, and technician incident management.

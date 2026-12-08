# Battery Management System (BMS) Telemetry Backend

A RESTful backend service and telemetry ingestion pipeline built to monitor real-time battery pack health, state of charge (SoC), state of health (SoH), voltage, temperature, and cycle counts. Developed as a Final-Year Major Project by a three-person engineering team, it bridges hardware/simulated battery loops with a cloud database and live monitoring dashboard.

## Tech Stack
* **Backend Framework:** Python, Django, Django REST Framework (DRF)
* **Database & Cloud:** PostgreSQL, Supabase (transaction pooling)
* **Simulation & Hardware Integration:** Python (`simulate_bms.py`), ESP32 sensor telemetry
* **Frontend & Visualization:** HTML/CSS/JavaScript Dashboard (`dashboard.html`)

## Key Features & My Contributions
* **Telemetry Ingestion & REST API:** Engineered RESTful endpoints to receive, validate, and serve real-time battery metrics and online/offline device status.
* **Database Architecture & Migrations:** Configured relational schemas and managed migrations between local PostgreSQL development environments and Supabase cloud hosting.
* **Battery Loop Simulation:** Integrated `simulate_bms.py` to test single- and multi-battery telemetry streams, threshold alerts, and fault recovery workflows.

## Visual Demo
![BMS Live Dashboard](battery_monitoring/screenshots/dashboard.png)
*Live telemetry dashboard displaying battery SoC, cell voltages, and system status.*

![API Telemetry Response](battery_monitoring/screenshots/api_response.png)
*Sample JSON payload served by the Django REST API.*

## Setup & Usage

1. **Clone the repository and create a virtual environment:**
   ```bash
   git clone [https://github.com/](https://github.com/)<your-username>/bms_backend.git
   cd bms_backend
   python -m venv venv
   venv\Scripts\activate

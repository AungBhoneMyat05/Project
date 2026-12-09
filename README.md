# My Projects
**Jump to Project:** [RideNow Car Rental System](#ridenow) | [Battery Management System](#bms)

---

## RideNow
*(Paste RideNow description, tech stack, screenshots, and setup here)*
# RideNow — Transport Booking & Vehicle Rental System

A full-stack web application built with ASP.NET Core and C# that connects customers with drivers and rental vehicles through role-based portals. Developed as a Full-Stack Development project at Temasek Polytechnic, RideNow streamlines vehicle selection, automated ride/rental approvals, live trip tracking, and post-trip payment processing.

## Tech Stack
* **Backend & Web Framework:** C#, ASP.NET Core (Razor Pages), Entity Framework Core
* **Authentication & Security:** ASP.NET Core Identity (Role-Based Access Control for Admin, Driver, and Customer)
* **Database:** Microsoft SQL Server (3NF normalized relational schema with database seeding)
* **Frontend:** HTML5, CSS3, Bootstrap, JavaScript

## Project Architecture & Modules
* **`AdminPages/` & `VehicleTypePages/`:** Administrative portal to manage vehicle categories, pricing tiers, driver approvals, and platform bookings.
* **`Customer/`:** Customer-facing booking flow featuring vehicle type browsing, automated booking approval, live trip tracking redirection, and post-trip payment checkout.
* **`Driver/` & `DriverDetailsPages/`:** Driver portal for managing profiles, vehicle assignments, and active trip statuses.
* **`Domain/` & `Data/`:** Normalized 3NF entity models (`ApplicationUser`, bookings, vehicles, payments), `ApplicationDbContext`, EF Core migrations, and automated database seeders (`Program.cs`).
* **`Services/`:** Business logic layer handling booking workflows, status transitions, and payment validation.

## Visual Demo
![Customer Booking Interface](screenshots/booking_page.png)
*Customer vehicle selection and booking interface.*

![Admin Vehicle & Trip Management](screenshots/admin_dashboard.png)
*Admin portal for managing vehicle types, drivers, and active bookings.*

## Setup & Usage

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/](https://github.com/)<your-username>/ridenow-transport-system.git
   cd ridenow-transport-system
---

## BMS
*(Paste BMS description, tech stack, screenshots, and setup here)*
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
![BMS Live Dashboard](screenshots/dashboard.png)
*Live telemetry dashboard displaying battery SoC, cell voltages, and system status.*

![API Telemetry Response](screenshots/api_response.png)
*Sample JSON payload served by the Django REST API.*

## Setup & Usage

1. **Clone the repository and create a virtual environment:**
   ```bash
   git clone [https://github.com/](https://github.com/)<your-username>/bms_backend.git
   cd bms_backend
   python -m venv venv
   venv\Scripts\activate
